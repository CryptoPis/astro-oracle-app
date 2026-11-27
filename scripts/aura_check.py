"""The aura selfie: the live camera only, a head-turn check (static/chamber/liveness.js), end to end in a real browser.

    python -m scripts.build_frontend
    python -m scripts.aura_check      # 360x780 FULL (Chrome's fake camera); exit code 1 on a failure

1. the aura parchment offers the camera and nothing else (no gallery button, no <input type=file>);
2. success (a fake detector: face turns left, then right): ONE request to /api/vision/aura with source=live, liveness=ok, one frame;
3. failure (a face that never turns / no face ever / only one side): "I cannot see you clearly yet..." with a retry button,
   no request, nothing charged; the retry works;
4. the library cannot load (fake loadFails): one frame of the live camera, source=live, liveness=unavailable;
5. the real library (self-hosted BlazeFace + TensorFlow.js) loads lazily in the aura station only, over at most ~2 MB, runs on the
   fake camera without an error and ends in the no-face verdict (a test pattern has no face); nothing was loaded before.
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.pwrun import guard
from scripts.devserver import serve
from scripts.room_flows import tap

VP = {"width": 360, "height": 780}
CAM_ARGS = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
# the fake detector: a schedule of (milliseconds, yaw) after the first look; yaw in eye distances (+ the person's left)
TURN = "[[0, 0], [500, 0], [600, .32], [1200, .32], [1300, 0], [1900, -.32], [2500, -.32], [2600, 0]]"
FAKE = """window.__astroLiveFake = %s; window.__t0 = 0;
window.__astroLiveFake.detect = async () => { if (!window.__t0) window.__t0 = performance.now(); const t = performance.now() - window.__t0, sched = window.__astroLiveFake.sched;
  if (!sched) return []; let r = null; for (const [ms, y] of sched) if (t >= ms) r = y; if (window.__astroLiveFake.stay != null) r = window.__astroLiveFake.stay;
  return [{ landmarks: [[100, 100], [160, 100], [130 + 60 * r, 130]], width: .4, prob: .99 }]; };"""
LANG = "try { localStorage.setItem('astro.lang', 'en'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}"


def aura_calls(page):
    return page.evaluate("(window.__apiLog || []).filter((c) => c.path === '/api/vision/aura')")


def open_camera(page):
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    page.evaluate("window.__chamber.stationScene('aura')")   # made on demand (only the likely stations are made while the room idles)
    page.wait_for_function("window.__chamber.scenes.aura && window.__chamber.scenes.aura.living.json", timeout=30000)
    page.evaluate("window.__chamber.roomView.tap('aura')")
    page.wait_for_function("window.__chamber.scenes.aura.state === 'face'", timeout=20000)
    page.wait_for_timeout(600)
    page.locator("#chAura2 .x2-pick").first.click()
    page.wait_for_selector("#cam.on.auto", timeout=8000)


def scenario(browser, base, name, fake_js, fn):
    ctx = browser.new_context(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2, permissions=["camera"])
    ctx.add_init_script(LANG + fake_js)
    page = ctx.new_page(); errors, reqs, sizes = [], [], {}
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("request", lambda r: reqs.append(r.url))
    cdp = ctx.new_cdp_session(page); cdp.send("Network.enable")
    urls = {}
    cdp.on("Network.requestWillBeSent", lambda e: urls.__setitem__(e["requestId"], e["request"]["url"]))
    cdp.on("Network.loadingFinished", lambda e: sizes.__setitem__(urls.get(e["requestId"], "?"), e.get("encodedDataLength", 0)))
    page.goto(f"{base}&tier=full")
    fails = fn(page, reqs, sizes)
    if errors:
        fails.append(f"{name}: console errors {errors[:3]}")
    ctx.close()
    return [f"{name}: {f}" if not f.startswith(name) else f for f in fails]


def f_absent(page, reqs, sizes):
    fails = []
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    if any("vendor/liveness" in u for u in reqs):
        fails.append("the library was requested before the aura station")
    page.evaluate("window.__chamber.stationScene('aura')")   # made on demand (only the likely stations are made while the room idles)
    page.wait_for_function("window.__chamber.scenes.aura && window.__chamber.scenes.aura.living.json", timeout=30000)
    page.evaluate("window.__chamber.roomView.tap('aura')")
    page.wait_for_function("window.__chamber.scenes.aura.state === 'face'", timeout=20000)
    page.wait_for_timeout(600)
    n = page.evaluate("document.querySelectorAll('#chAura2 .x2-photo .x2-pick').length"), page.evaluate("document.querySelectorAll('#chAura2 input[type=file]').length")
    if n != (1, 0):
        fails.append(f"the aura parchment offers {n[0]} pick buttons and {n[1]} file inputs (want 1 and 0)")
    if any("vendor/liveness" in u for u in reqs):
        fails.append("the library was requested before the camera opened")
    return fails


def f_success(page, reqs, sizes):
    fails = []
    page.evaluate(f"window.__astroLiveFake.sched = {TURN}")
    open_camera(page)
    page.wait_for_function("(window.__apiLog || []).some((c) => c.path === '/api/vision/aura')", timeout=15000)
    calls = aura_calls(page)
    if len(calls) != 1:
        fails.append(f"{len(calls)} requests, want 1")
    else:
        f = calls[0]["form"]
        if f.get("source") != "live" or f.get("liveness") != "ok" or not str(f.get("file", "")).startswith("blob:"):
            fails.append(f"the request carries {f}")
    if any("vendor/liveness" in u for u in reqs):
        fails.append("a fake detector still loaded the library")
    return fails


def f_noturn(page, reqs, sizes):
    fails = []
    page.evaluate("window.__astroLiveFake.sched = [[0, 0]]")
    open_camera(page)
    page.wait_for_selector("#camErr:not([hidden])", timeout=15000)
    txt = page.inner_text("#camErrText")
    if "I cannot see you clearly yet. Face the light and turn slowly, left, then right." not in txt:
        fails.append(f"the verdict is {txt!r}")
    if page.evaluate("document.getElementById('camRetry').hidden") or page.is_visible("#camNative") or page.is_visible("#camGallery"):
        fails.append("the retry button is missing or a phone-camera/gallery path is offered")
    if aura_calls(page):
        fails.append("a failed check sent a request")
    # the retry: now a person who turns
    page.evaluate(f"window.__t0 = 0; window.__astroLiveFake.sched = {TURN}")
    page.click("#camRetry")
    page.wait_for_function("(window.__apiLog || []).filter((c) => c.path === '/api/vision/aura').length === 1", timeout=15000)
    return fails


def f_noface(page, reqs, sizes):
    fails = []
    page.evaluate("window.__astroLiveFake.sched = null")   # no face ever
    open_camera(page)
    page.wait_for_selector("#camErr:not([hidden])", timeout=20000)
    if aura_calls(page):
        fails.append("no face: a request was sent")
    return fails


def f_oneside(page, reqs, sizes):
    fails = []
    page.evaluate("window.__astroLiveFake.sched = [[0, 0], [400, .32], [900, .32], [1000, 0]]")   # only the left
    open_camera(page)
    page.wait_for_selector("#camErr:not([hidden])", timeout=15000)
    if aura_calls(page):
        fails.append("one side only: a request was sent")
    return fails


def f_loadfails(page, reqs, sizes):
    fails = []
    page.evaluate("window.__astroLiveFake.loadFails = true")
    open_camera(page)
    page.wait_for_function("(window.__apiLog || []).some((c) => c.path === '/api/vision/aura')", timeout=15000)
    calls = aura_calls(page)
    f = calls[0]["form"] if calls else {}
    if len(calls) != 1 or f.get("source") != "live" or f.get("liveness") != "unavailable":
        fails.append(f"the fallback request is {calls}")
    return fails


def f_real(page, reqs, sizes):
    fails = []
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    before = [u for u in reqs if "vendor/liveness" in u]
    open_camera(page)
    if before:
        fails.append("the library was requested before the aura station")
    page.wait_for_selector("#camErr:not([hidden])", timeout=40000)   # a test pattern has no face: the no-face verdict, after the real model ran
    vend = {u: n for u, n in sizes.items() if "vendor/liveness" in u}
    total = sum(vend.values())
    names = sorted(u.split("/")[-1].split("?")[0] for u in vend)
    if len(names) < 7:
        fails.append(f"the library did not load fully: {names}")
    if total > 2 * 1024 * 1024:
        fails.append(f"the library cost {total / 1048576:.2f} MB over the wire (limit 2 MB)")
    if not page.evaluate("!!(window.tf && window.blazeface)"):
        fails.append("tf / blazeface are not defined")
    if aura_calls(page):
        fails.append("the fake camera's test pattern was sent")
    print(f"real library: {len(vend)} files, {total / 1048576:.2f} MB over the wire (gzip), backend {page.evaluate('window.tf && window.tf.getBackend()')}", flush=True)
    return fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    fails = []
    fake = FAKE % "{}"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=[*ARGS, *CAM_ARGS])
        for name, js, fn in (("no gallery", fake, f_absent), ("success", fake, f_success), ("no turn + retry", fake, f_noturn), ("no face", fake, f_noface),
                             ("one side", fake, f_oneside), ("library fails", fake, f_loadfails), ("real library", "", f_real)):
            f = scenario(browser, base, name, js, fn)
            print(f"{name}: {'ok' if not f else f}", flush=True)
            fails += f
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or "the aura selfie: live camera only, head-turn check, nothing sent on a failure")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    guard(main)

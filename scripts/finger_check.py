"""The finger guide (tour.js), checked and photographed on three phones, FULL and LITE.

    python -m scripts.build_frontend
    python -m scripts.finger_check    # 360x780, 358x800, 412x915; shots in dist/motion/room2/finger/; exit code 1 on a failure

Per phone and mode: the first-visit tour stops at each station with the hand and the bubble inside the safe area and clear of
the station's key area (its middle half); a tap ends the tour at once and sets astro.ghTour. Also: a tap on a station during
the tour opens it; the idle nudge visits one unopened station and a touch ends it. Shots: the room at rest (no outlines), the
finger at three stations, a nudge.
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import DIST, serve

OUT = DIST / "motion" / "room2" / "finger"
PHONES = ({"width": 360, "height": 780}, {"width": 358, "height": 800}, {"width": 412, "height": 915})
SHOT_AT = ("tarot", "gift", "moon")
STOPS = ["tarot", "sphere", "gift", "coffee", "moon"]
READY = ("window.__chamber && document.getElementById('splash').hidden && window.__chamber.roomView "
         "&& window.__chamber.roomView.living.json && window.__chamber.state.room")
INIT = "try { localStorage.setItem('astro.lang', 'en'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.r2Seen', '1'); %s } catch (e) {}"
STATE = """(sid) => { const r = window.__chamber.roomView, lv = r.living, t = r.tour, q = (s) => { const e = document.querySelector(s); if (!e) return null;
    const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
  const hs = lv.json.hotspots.find((h) => h.station === sid), o = {};
  if (hs) { const a = lv.toScreen(hs.x, hs.y), b = lv.toScreen(hs.x + hs.w, hs.y + hs.h); o.box = [a.x, a.y, b.x, b.y]; }
  return { mode: t.mode, step: t.step, hand: q('.tr-pose'), bubble: q('.tr-say.on'), box: o.box, ghTour: localStorage.getItem('astro.ghTour') }; }"""


def hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def page_for(browser, vp, extra, errors):
    ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script(INIT % extra)
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    return ctx, page


def run(browser, base, vp, mode, fails, errors):
    tag = f"{vp['width']}x{vp['height']} {mode}"
    ctx, page = page_for(browser, vp, "", errors)
    page.goto(f"{base}&tier={mode}")
    page.wait_for_function(READY, timeout=30000)
    page.wait_for_function("window.__chamber.roomView.tour.mode === 'tour'", timeout=15000)
    W, H = vp["width"], vp["height"]
    for i, sid in enumerate(STOPS):
        page.wait_for_function(f"window.__chamber.roomView.tour.step === {i} && document.querySelector('.tr-say.on')", timeout=15000)
        page.wait_for_timeout(500)
        s = page.evaluate(STATE, sid)
        h, b, k = s["hand"], s["bubble"], s["box"]
        if not (h and b and k):
            fails.append(f"{tag} {sid}: no hand/bubble/box {s}")
            continue
        for name, r in (("hand", h), ("bubble", b)):
            if r[0] < 15 or r[2] > W - 15 or r[3] > H - 20 or r[1] < 60:
                fails.append(f"{tag} {sid}: {name} outside the safe area {[round(v) for v in r]}")
        w, hh = k[2] - k[0], k[3] - k[1]
        key = [k[0] + w / 4, k[1] + hh / 4, k[2] - w / 4, k[3] - hh / 4]
        for name, r in (("hand", h), ("bubble", b)):
            if hit(r, key):
                fails.append(f"{tag} {sid}: {name} {[round(v) for v in r]} covers the key area {[round(v) for v in key]}")
        if sid in SHOT_AT:
            page.screenshot(path=str(OUT / f"finger-{W}x{H}-{mode}-{sid}.png"))
    page.mouse.click(W / 2, 40)
    page.wait_for_timeout(200)
    s = page.evaluate(STATE, "moon")
    if s["mode"] not in ("out", "idle") or s["ghTour"] != "1":
        fails.append(f"{tag}: a tap did not end the tour {s['mode']} {s['ghTour']}")
    page.wait_for_timeout(1200)
    if mode == "full":
        page.screenshot(path=str(OUT / f"rest-{W}x{H}.png"))
    ctx.close()


def run_tap_station(browser, base, fails, errors):
    ctx, page = page_for(browser, PHONES[0], "", errors)
    page.goto(f"{base}&tier=full")
    page.wait_for_function(READY, timeout=30000)
    page.wait_for_function("window.__chamber.roomView.tour.mode === 'tour'", timeout=15000)
    xy = page.evaluate("() => { const lv = window.__chamber.roomView.living, h = lv.json.hotspots.find((x) => x.station === 'sphere'); const p = lv.toScreen(h.x + h.w / 2, h.y + h.h / 2); return [p.x, p.y]; }")
    page.mouse.click(*xy)
    try:
        page.wait_for_function("window.__chamber.state.sphere || window.__chamber.state.scene === 'sphere' || !window.__chamber.state.room", timeout=8000)
    except Exception:
        fails.append("a tap on a station during the tour did not open it")
    ctx.close()


def run_nudge(browser, base, fails, errors):
    ctx, page = page_for(browser, PHONES[0], "localStorage.setItem('astro.ghTour', '1');", errors)
    page.goto(f"{base}&tier=full")
    page.wait_for_function(READY, timeout=30000)
    page.wait_for_function("window.__chamber.roomView.tour.mode === 'idle'", timeout=10000)
    page.wait_for_function("window.__chamber.roomView.tour.mode === 'nudge'", timeout=40000)
    page.wait_for_timeout(2600)
    page.screenshot(path=str(OUT / "nudge-360x780.png"))
    page.mouse.click(180, 400)
    page.wait_for_timeout(300)
    if page.evaluate("window.__chamber.roomView.tour.mode") == "nudge":
        fails.append("a touch did not end the nudge")
    ctx.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    fails, errors = [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for vp in PHONES:
            for mode in ("full", "lite"):
                run(browser, base, vp, mode, fails, errors)
                print(f"{vp['width']}x{vp['height']} {mode} done", flush=True)
        run_tap_station(browser, base, fails, errors)
        run_nudge(browser, base, fails, errors)
        browser.close()
    httpd.shutdown()
    if errors:
        fails.append(f"console errors {errors[:3]}")
    print("\n".join(fails) or "the finger guide stays in the safe area, off every station's middle, and a tap ends it")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

"""Astro Room smoke test (dev tool, the demo build).

    python -m scripts.build_frontend
    python -m scripts.chamber_check            # FULL and LITE, 390x844, Georgian

Per tier: the Room shows (FULL: its video plays, LITE: its still poster); the list of practices opens over it, every
station opens from it and comes back with the app's Back (the same handler as Telegram's BackButton) into the Room; the
profile opens over the Room and closes; no console or page errors. After 10 rounds of visits: the heap (after a garbage
collection), the DOM and the event listeners do not grow, no more than one station's video is still loaded, and no
timers or animation loops are left running. Without network every station still lets you out (Back into the Room),
and on FULL a question's parchment rises above a 330 px keyboard. Exit code 1 if anything fails.
"""
import json
import sys

from playwright.sync_api import sync_playwright

from scripts.devserver import serve

VP = {"width": 390, "height": 844}
ARGS = ["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=d3d11", "--enable-unsafe-swiftshader",
        "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]   # a test pattern as the camera (the aura selfie is live only)
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
ROUNDS = 10


def flag(sid):
    return "state.tarot" if sid == "tarot" else "state.sphere" if sid == "sphere" else f"state.scene === '{sid}'"


def back_to_room(page):
    for _ in range(6):
        if page.evaluate("window.__chamber.state.room && !window.__chamber.state.panel"):
            return
        page.evaluate("window.__astro.back()"); page.wait_for_timeout(450)
    page.wait_for_function("window.__chamber.state.room && !window.__chamber.state.panel", timeout=6000)


def visit(page, sid, from_list=False):
    if from_list:
        page.evaluate("window.__chamber.compass()")
        page.wait_for_function("window.__chamber.state.compass", timeout=4000)
        page.evaluate(f"document.querySelector('#chList .ch-item[data-id=\"{sid}\"]').click()")
    else:
        page.evaluate(f"window.__chamber.open('{sid}')")
    page.wait_for_function(f"window.__chamber.{flag(sid)} && !window.__chamber.state.room", timeout=15000)
    page.wait_for_timeout(600)
    back_to_room(page)


KB = """(() => { const t = new EventTarget(); let h = null;
  const vv = { offsetTop: 0, offsetLeft: 0, scale: 1, get width() { return innerWidth; }, get height() { return h == null ? innerHeight : h; },
    addEventListener: (...a) => t.addEventListener(...a), removeEventListener: (...a) => t.removeEventListener(...a) };
  Object.defineProperty(window, "visualViewport", { value: vv, configurable: true });
  window.__kb = (px) => { h = px ? innerHeight - px : null; t.dispatchEvent(new Event("resize")); }; })();"""


def keyboard(page):
    """A 330 px keyboard over the page (a stand-in visualViewport): the parchment of the focused question rises above it."""
    for sid in ("advisor", "dream", "sphere", "tarot"):
        page.evaluate(f"window.__chamber.open('{sid}')")
        page.wait_for_function(f"window.__chamber.{flag(sid)}", timeout=15000)
        try:   # a question's parchment fully on screen (risen, not still unrolling)
            page.wait_for_function("""[...document.querySelectorAll('#ch textarea')].some((e) => { const b = e.closest('.t2-ask, .x2-parch') || e, r = b.getBoundingClientRect();
              return e.offsetParent && r.height && r.bottom <= innerHeight; })""", timeout=5000)
        except Exception:  # noqa: BLE001 - this station asks nothing yet
            back_to_room(page); continue
        page.wait_for_timeout(900)
        got = page.evaluate("""(() => { const f = [...document.querySelectorAll('#ch textarea')].find((e) => { const b = e.closest('.t2-ask, .x2-parch') || e;
          return e.offsetParent && b.getBoundingClientRect().bottom <= innerHeight; }); if (!f) return null; f.focus(); window.__kb(330); return true; })()""")
        if not got:
            back_to_room(page); continue
        page.wait_for_timeout(400)
        r = page.evaluate("""(() => { const f = document.activeElement, b = f.closest('.t2-ask, .x2-parch') || f, r = b.getBoundingClientRect();
          return { bottom: r.bottom, visible: innerHeight - 330, top: r.top }; })()""")
        page.evaluate("window.__kb(0)"); page.wait_for_timeout(300)   # the keyboard closes, the field still focused: back down
        rest = page.evaluate("(() => { const b = document.activeElement.closest('.t2-ask, .x2-parch'); return b ? b.style.translate : ''; })()")
        page.evaluate("document.activeElement.blur()")
        back_to_room(page)
        if r["bottom"] > r["visible"] + 1:
            return f"keyboard: the {sid} parchment stays under the keyboard ({r})"
        if rest:
            return f"keyboard: the {sid} parchment stays lifted after the keyboard closed ({rest})"
        return None
    return "keyboard: no station showed a question field"


def check(browser, base, tier):
    from scripts.measure_room import LIVE   # the timers' and videos' census
    ctx = browser.new_context(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
    ctx.add_init_script(LIVE); ctx.add_init_script(KB)
    page = ctx.new_page(); cdp = ctx.new_cdp_session(page)
    errors, fails = [], []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    page.wait_for_timeout(3000)
    got = page.evaluate("window.__chamber.tier()")
    if got != tier:
        fails.append(f"tier {got}, asked {tier}")
    # play-once: the room's intro (5.4 s, part of it under the splash) ends ~3.3 s after the splash, then its last frame holds
    vid = page.evaluate("(() => { const v = document.querySelector('#chRoom video.lv-base'), lv = window.__chamber.roomView.living; return v ? { playing: !v.paused, ready: v.readyState } : { held: !!(lv && lv.ended && lv.el.querySelector('.lv-last.on')) }; })()")
    if tier == "full" and not (vid and (vid.get("playing") or vid.get("held"))):
        fails.append(f"the room's video does not play: {vid}")
    if tier == "lite" and "ready" in vid:   # a <video> there
        fails.append("LITE loads the room's video")

    def snap():
        cdp.send("HeapProfiler.enable"); cdp.send("HeapProfiler.collectGarbage"); page.wait_for_timeout(500)
        cdp.send("Performance.enable")
        m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        return {"heap": m["JSHeapUsedSize"] / 2**20, "nodes": int(m["Nodes"]), "listeners": int(m["JSEventListeners"]), **page.evaluate("window.__live()")}

    for sid in STATIONS:   # every station from the list of practices, Back into the Room
        try:
            visit(page, sid, from_list=True)
        except Exception as e:  # noqa: BLE001
            fails.append(f"{sid} from the list: {str(e).splitlines()[0][:120]}")
    try:   # the profile over the Room, then closed
        page.evaluate("window.__chamber.open('profile')")
        page.wait_for_function("window.__chamber.state.panel && !document.getElementById('v-profile').hidden", timeout=6000)
        back_to_room(page)
    except Exception as e:  # noqa: BLE001
        fails.append(f"profile: {str(e).splitlines()[0][:120]}")
    one = snap()
    for _ in range(ROUNDS - 1):
        for sid in STATIONS:
            try:
                visit(page, sid)
            except Exception as e:  # noqa: BLE001
                fails.append(f"{sid}: {str(e).splitlines()[0][:120]}"); break
    page.wait_for_timeout(2500)
    end = snap()
    page.evaluate("window.__astro.offline(true)")   # no network: every station still lets you out
    for sid in STATIONS:
        try:
            page.evaluate(f"window.__chamber.open('{sid}')")
            page.wait_for_function(f"window.__chamber.{flag(sid)} && !window.__chamber.state.room", timeout=15000)
            page.wait_for_timeout(900); page.mouse.click(VP["width"] / 2, VP["height"] * .45); page.wait_for_timeout(1800)
            back_to_room(page)
        except Exception as e:  # noqa: BLE001
            fails.append(f"offline, {sid} stuck: {str(e).splitlines()[0][:120]}")
    page.evaluate("window.__astro.offline(false)")
    errors[:] = [e for e in errors if e.startswith("pageerror")]   # a failed request may log; a script error may not
    if tier == "full":
        kb = keyboard(page)
        if kb:
            fails.append(kb)
    if end["heap"] - one["heap"] > 3: fails.append(f"heap grew {one['heap']:.1f} -> {end['heap']:.1f} MB")
    if end["nodes"] - one["nodes"] > 300: fails.append(f"DOM grew {one['nodes']} -> {end['nodes']}")
    if end["listeners"] - one["listeners"] > 30: fails.append(f"listeners grew {one['listeners']} -> {end['listeners']}")
    if end["loaded"] > 1 + (tier == "full"): fails.append(f"{end['loaded']} videos still loaded in the Room")
    if end["intervals"] > one["intervals"] or end["frames"] > max(1, one["frames"]): fails.append(f"timers left running: {one} -> {end}")
    fails += [f"console: {e}" for e in errors]
    print(f"{tier}: {'ok' if not fails else 'FAIL'} · heap {one['heap']:.1f} -> {end['heap']:.1f} MB · nodes {one['nodes']} -> {end['nodes']}"
          f" · listeners {one['listeners']} -> {end['listeners']} · videos loaded {end['loaded']} · timers {end['timeouts']}/{end['intervals']}/{end['frames']}")
    for f in fails:
        print("   ", f)
    ctx.close()
    return not fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ok = all([check(b, base, "full"), check(b, base, "lite")])
        b.close()
    httpd.shutdown()
    print("\nall chamber checks passed" if ok else "\nchamber check FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

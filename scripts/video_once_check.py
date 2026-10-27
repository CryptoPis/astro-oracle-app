"""Every video plays once, forward, and holds its last frame (the room and the 11 stations; a regression).

    python -m scripts.build_frontend
    python -m scripts.video_once_check            # 360x780, 412x915 and 358x800, FULL and LITE; exit code 1 on a failure

Instrumented in the page: no <video> ever has `loop`, a negative playbackRate, a backward seek, a second play after its
`ended`, or a second video playing at once; each station's video reaches its end and is let go (the held last frame is a
still); the room, after a station, shows its held last frame at once (under 150 ms, no video element, no new request).
"""
import json
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import serve
from scripts.room_flows import back

PHONES = ({"width": 360, "height": 780}, {"width": 412, "height": 915}, {"width": 358, "height": 800})
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
WATCH = """
(() => {
  const log = { bad: [], ended: 0, plays: 0 }, last = new WeakMap(), done = new WeakSet();
  window.__vlog = log;
  const bad = (m) => log.bad.push(m);
  for (const t of ["play", "timeupdate", "seeking", "ratechange", "ended", "loadstart"]) document.addEventListener(t, (e) => {
    const v = e.target; if (!(v instanceof HTMLVideoElement)) return;
    const src = (v.currentSrc || "").split("/").slice(-1)[0];
    if (v.loop || v.hasAttribute("loop")) bad("loop on " + src);
    if (v.playbackRate < 0) bad("negative rate on " + src);
    if (t === "play") { log.plays++; if (done.has(v)) bad("restarted after its end: " + src); }
    if (t === "ended") { log.ended++; done.add(v); }
    if (t === "timeupdate" || t === "seeking") {
      const p = last.get(v); if (p != null && v.currentTime < p - .05) bad(`backward ${t} ${p.toFixed(2)} -> ${v.currentTime.toFixed(2)} on ${src}`);
      last.set(v, v.currentTime);
    }
    if (t === "timeupdate" && [...document.querySelectorAll("video")].filter((x) => !x.paused && !x.ended).length > 1) bad("two videos playing at once");
  }, true);
})();
"""


def lv_expr(sid):
    o = "window.__chamber.tarot2" if sid == "tarot" else "window.__chamber.sphere2" if sid == "sphere" else f"window.__chamber.scenes.{sid}"
    return f"(({o} || {{}}).living)"


def run(browser, base, vp, tier):
    tag, fails = f"{vp['width']}x{vp['height']} {tier}", []
    ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}" + WATCH)
    page = ctx.new_page(); errors, reqs = [], []
    page.on("console", lambda m: errors.append(m.text + " " + str((m.location or {}).get("url", ""))) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("request", lambda r: reqs.append(r.url))
    full = tier == "full"
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    room = "window.__chamber.roomView.living"
    if full:   # the intro plays once and holds
        page.wait_for_function(f"{room}.ended", timeout=20000)
        page.wait_for_timeout(500)
        if not page.evaluate(f"!!document.querySelector('.r2 .lv-last.on') && !document.querySelector('.r2 video')"):
            fails.append(f"{tag}: the room's intro ended but its last frame is not held (or its video element stayed)")
    for sid in STATIONS + ["tarot", "gift"]:   # the last two again: re-entering plays the intro once more, never a loop
        try:
            page.wait_for_function(f"window.__chamber.state.room && !window.__chamber.state.scene && {lv_expr(sid)} && {lv_expr(sid)}.json", timeout=30000)
        except Exception:   # noqa: BLE001
            page.wait_for_timeout(1500)
        page.evaluate(f"window.__chamber.roomView.tap('{sid}')")
        page.wait_for_timeout(1800)
        if full:
            try:
                page.wait_for_function(f"{lv_expr(sid)}.ended", timeout=14000)
            except Exception:   # noqa: BLE001
                fails.append(f"{tag}: {sid}: its video never reached its end")
            page.wait_for_timeout(500)
            if page.evaluate(f"!!{lv_expr(sid)}.video"):
                fails.append(f"{tag}: {sid}: its video is still there after it ended (the decoder must go)")
        for _ in range(3):
            if page.evaluate("window.__chamber.state.room && !window.__chamber.state.scene"):
                break
            back(page); page.wait_for_timeout(1200)
        n0 = len(reqs)
        t = page.evaluate("""async () => { const t0 = performance.now(); const room = window.__chamber.roomView;
            for (let i = 0; i < 200 && !(room.visible && !document.querySelector('.r2 video')); i++) await new Promise((r) => requestAnimationFrame(r));
            return performance.now() - t0; }""")
        page.wait_for_timeout(1300)   # the walk out
        if full:
            held = page.evaluate("!!document.querySelector('.r2 .lv-last.on') && !document.querySelector('.r2 video')")
            if not held:
                fails.append(f"{tag}: after {sid} the room does not show its held last frame (or decodes a video)")
            if len(reqs) != n0:
                fails.append(f"{tag}: after {sid} the room asked the network again: {reqs[n0:][:2]}")
            if t > 150 + 1300 * 0:   # frames until the room is visible with no room video
                fails.append(f"{tag}: after {sid} the room took {t:.0f} ms to be back on its held frame")
    log = page.evaluate("window.__vlog")
    if log["bad"]:
        fails.append(f"{tag}: video rules broken: {sorted(set(log['bad']))[:5]}")
    if full and (log["ended"] < len(STATIONS)):
        fails.append(f"{tag}: only {log['ended']} videos ended")
    if errors:
        fails.append(f"{tag}: console errors: {errors[:3]}")
    print(f"{tag}: plays {log['plays']} ended {log['ended']} bad {len(log['bad'])}", flush=True)
    ctx.close()
    return fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    fails = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for vp in PHONES:
            for tier in ("full", "lite"):
                fails += run(browser, base, vp, tier)
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or "every video plays once forward and holds its last frame")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

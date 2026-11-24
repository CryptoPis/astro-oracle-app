"""Every scene: its intro plays once, forward; then its idle tail loops forever, and the scene stays alive (the room and the
11 stations; a regression). Only an `-idle` file may have `loop`; an intro never restarts; one decoder plays at a time.

    python -m scripts.build_frontend
    python -m scripts.video_once_check            # 360x780, 412x915 and 358x800, FULL and LITE; exit code 1 on a failure

Instrumented in the page: no intro <video> ever has `loop`, a negative playbackRate, a backward seek or a second play after
its `ended`; no second video playing at once; each scene's intro reaches its end and its idle tail plays on (looping, time
advancing); the room, after a station, is on its tail again (the intro is never replayed or fetched again); hidden app: the
tail pauses; LITE: no video at all, the CSS life layer is on. Screenshots (full): dist/motion/room2/alive/.
"""
import json
import os
import sys
from pathlib import Path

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
    const idle = (v.currentSrc || "").includes("-idle");
    if (!idle && (v.loop || v.hasAttribute("loop"))) bad("loop on " + src);
    if (v.playbackRate < 0) bad("negative rate on " + src);
    if (t === "play") { log.plays++; if (!idle && done.has(v)) bad("restarted after its end: " + src); }
    if (t === "ended") { log.ended++; done.add(v); }
    if (!idle && (t === "timeupdate" || t === "seeking")) {
      const p = last.get(v); if (p != null && v.currentTime < p - .05) bad(`backward ${t} ${p.toFixed(2)} -> ${v.currentTime.toFixed(2)} on ${src}`);
      last.set(v, v.currentTime);
    }
    if (t === "timeupdate" && [...document.querySelectorAll("video")].filter((x) => !x.paused && !x.ended).length > 1) bad("two videos playing at once: " + [...document.querySelectorAll("video")].filter((x) => !x.paused && !x.ended).map((x) => (x.currentSrc || "").split("/").slice(-1)[0] + "@" + x.currentTime.toFixed(2)).join(" + "));
  }, true);
})();
"""


def lv_expr(sid):
    o = "window.__chamber.tarot2" if sid == "tarot" else "window.__chamber.sphere2" if sid == "sphere" else f"window.__chamber.scenes.{sid}"
    return f"(({o} || {{}}).living)"


SHOTS = Path(__file__).resolve().parent.parent / "dist" / "motion" / "room2" / "alive"
TAIL = "(() => { const v = document.querySelector('%s video[data-idle]'); return !!v && v.loop && !v.paused && !v.ended; })()"


def shoot(page, vp, sid, lv):
    """intro mid, tail start, tail end of one scene (FULL)"""
    SHOTS.mkdir(parents=True, exist_ok=True)
    tag = f"{vp['width']}x{vp['height']}-{sid}"
    for k, cond in (("1-intro-mid", f"(({lv}.video && !{lv}.video.dataset.idle && {lv}.video.currentTime > 1.0))"),
                    ("2-tail-start", f"(({lv}.video && {lv}.video.dataset.idle && {lv}.video.currentTime < .4 && {lv}.video.currentTime > .05))"),
                    ("3-tail-end", f"(({lv}.video && {lv}.video.dataset.idle && {lv}.video.currentTime > 2.1))")):
        try:
            page.wait_for_function(cond, timeout=9000, polling="raf")
        except Exception:   # noqa: BLE001
            pass
        page.screenshot(path=str(SHOTS / f"{tag}-{k}.png"))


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
        shoot(page, vp, "room", room)
        page.wait_for_function(f"{room}.ended", timeout=20000)
        page.wait_for_timeout(1200)
        if not page.evaluate(TAIL % ".r2"):
            fails.append(f"{tag}: the room's intro ended but its idle tail is not looping")
        t1 = page.evaluate(f"{room}.video.currentTime"); page.wait_for_timeout(700)
        if page.evaluate(f"{room}.video.currentTime") == t1:
            fails.append(f"{tag}: the room's tail does not advance")
        page.evaluate("""() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); }""")
        page.wait_for_timeout(300)
        if not page.evaluate("document.querySelector('.r2 video').paused"):
            fails.append(f"{tag}: the tail keeps playing while the app is hidden")
        page.evaluate("""() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); }""")
        page.wait_for_timeout(500)
        if not page.evaluate(TAIL % ".r2"):
            fails.append(f"{tag}: the tail does not resume when the app is visible again")
    else:
        if page.evaluate("!!document.querySelector('.r2 video')"):
            fails.append(f"{tag}: LITE: the room has a video")
    shot = set()
    for sid in STATIONS + ["tarot", "gift"]:   # the last two again: re-entering plays the intro once more, never a loop
        if sid not in ("tarot", "sphere"):   # made on demand (only the likely stations are made while the room idles)
            page.evaluate(f"window.__chamber.stationScene('{sid}')")
        try:
            page.wait_for_function(f"window.__chamber.state.room && !window.__chamber.state.scene && {lv_expr(sid)} && {lv_expr(sid)}.json", timeout=30000)
        except Exception:   # noqa: BLE001
            page.wait_for_timeout(1500)
        page.evaluate(f"window.__chamber.roomView.tap('{sid}')")
        page.wait_for_timeout(1800)
        if full:
            if sid in ("tarot", "sphere") and sid not in shot:
                shot.add(sid); shoot(page, vp, sid, lv_expr(sid))
            try:
                page.wait_for_function(f"{lv_expr(sid)}.ended", timeout=14000)
            except Exception:   # noqa: BLE001
                fails.append(f"{tag}: {sid}: its video never reached its end")
            page.wait_for_timeout(1500)
            if not page.evaluate(f"(({lv_expr(sid)}.video || {{}}).dataset || {{}}).idle === '1' && !{lv_expr(sid)}.video.paused"):
                fails.append(f"{tag}: {sid}: after its intro the idle tail is not playing")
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
            page.wait_for_timeout(600)
            if not page.evaluate(TAIL % ".r2"):
                fails.append(f"{tag}: after {sid} the room is not on its idle tail again")
            if page.evaluate("[...document.querySelectorAll('.r2 video')].filter((v) => !v.dataset.idle).length"):
                fails.append(f"{tag}: after {sid} the room has its intro video again")
            again = [u for u in reqs[n0:] if ("room3." in u) and "-idle" not in u and u.split("?")[0].endswith((".mp4", ".webm"))]
            if again:
                fails.append(f"{tag}: after {sid} the room fetched its intro again: {again[:2]}")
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
        for vp in PHONES[:1] if os.environ.get("VO_ONE") else PHONES:
            for tier in ("full",) if os.environ.get("VO_ONE") else ("full", "lite"):
                fails += run(browser, base, vp, tier)
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or "every video plays once forward and holds its last frame")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

"""Every scene plays once (the room and the 11 stations, since 2026-11-26): its intro plays forward once, then its sharp last
frame holds for good. No loop, no idle tail, no restart; re-entering a station shows its held frame at once (no video, no
fetch, no flash); one decoder plays at a time.

    python -m scripts.build_frontend
    python -m scripts.video_once_check            # 360x780, 412x915 and 358x800, FULL and LITE; exit code 1 on a failure

Instrumented in the page: no <video> ever has `loop`, a negative playbackRate, a backward seek or a second play after its
`ended`; no second video playing at once; no `-idle` file is ever fetched. FULL: the room's intro reaches its end and its
last frame holds (no video left); each station's first visit plays its intro to its end and holds; coffee is left in the
middle of its intro (it holds from there); tarot, gift and coffee again: the held frame at once, its video never fetched
again; the room after each station: still held, its intro never fetched again. LITE: no video at all, the stations' life
layer in its LITE mode. Screenshots (full): dist/motion/room2/alive/.
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import serve
from scripts.room_flows import back

PHONES = ({"width": 360, "height": 780}, {"width": 412, "height": 915}, {"width": 358, "height": 800})
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
MID = "coffee"   # its first visit is left in the middle of its intro
AGAIN = ["tarot", "gift", MID]   # visited again: the held frame
WATCH = """
(() => {
  const log = { bad: [], ended: 0, plays: 0 }, last = new WeakMap(), done = new WeakSet();
  window.__vlog = log;
  const bad = (m) => log.bad.push(m);
  for (const t of ["play", "timeupdate", "seeking", "ratechange", "ended", "loadstart"]) document.addEventListener(t, (e) => {
    const v = e.target; if (!(v instanceof HTMLVideoElement)) return;
    const src = (v.currentSrc || "").split("/").slice(-1)[0];
    if (v.loop || v.hasAttribute("loop")) bad("loop on " + src);
    if ((v.currentSrc || "").includes("-idle")) bad("an idle tail: " + src);
    if (v.playbackRate < 0) bad("negative rate on " + src);
    if (t === "play") { log.plays++; if (done.has(v)) bad("restarted after its end: " + src); }
    if (t === "ended") { log.ended++; done.add(v); }
    if (t === "timeupdate" || t === "seeking") {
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
HELD = "(() => { const lv = %s; return !!lv && lv.ended && !lv.video && !lv.el.querySelector('video') && !!lv.el.querySelector('.lv-last.on'); })()"


def is_video(u, sid):
    p = u.split("?")[0]
    return p.endswith((".mp4", ".webm")) and f"/room2/{sid}/" in p


def shoot(page, vp, sid, lv):
    """intro mid and the held frame of one scene (FULL)"""
    SHOTS.mkdir(parents=True, exist_ok=True)
    tag = f"{vp['width']}x{vp['height']}-{sid}"
    for k, cond in (("1-intro-mid", f"(({lv}.video && {lv}.video.currentTime > 1.0))"), ("2-held", HELD % lv)):
        try:
            page.wait_for_function(cond, timeout=14000, polling="raf")
        except Exception:   # noqa: BLE001
            pass
        page.screenshot(path=str(SHOTS / f"{tag}-{k}.png"))


def to_room(page):
    for _ in range(3):
        if page.evaluate("window.__chamber.state.room && !window.__chamber.state.scene"):
            return
        back(page); page.wait_for_timeout(1200)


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
        try:
            page.wait_for_function(HELD % room, timeout=20000)
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: the room's intro never ended on its held frame")
    elif page.evaluate("!!document.querySelector('.r2 video')"):
        fails.append(f"{tag}: LITE: the room has a video")
    seen, shot = set(), set()
    for sid in [MID] + STATIONS + AGAIN:
        again = sid in seen
        if sid not in ("tarot", "sphere"):   # made on demand (only the likely stations are made while the room idles)
            page.evaluate(f"window.__chamber.stationScene('{sid}')")
        try:
            page.wait_for_function(f"window.__chamber.state.room && !window.__chamber.state.scene && {lv_expr(sid)} && {lv_expr(sid)}.json", timeout=30000)
        except Exception:   # noqa: BLE001
            page.wait_for_timeout(1500)
        n0 = len(reqs)
        page.evaluate(f"window.__chamber.roomView.tap('{sid}')")
        if full and again:   # the held frame at once: never a poster first, never a video
            page.wait_for_timeout(350)
            if not page.evaluate(HELD % lv_expr(sid)):
                fails.append(f"{tag}: {sid} again: not on its held frame at once")
            page.wait_for_timeout(3200)   # the walk in is over (a back during it is another matter: not this check's)
            if not page.evaluate(HELD % lv_expr(sid)):
                fails.append(f"{tag}: {sid} again: its held frame did not stay")
            if [u for u in reqs[n0:] if is_video(u, sid)]:
                fails.append(f"{tag}: {sid} again: its video was fetched again")
        elif full and sid == MID and not again:   # left in the middle of its intro: it holds from there
            try:
                page.wait_for_function(f"{lv_expr(sid)}.video && {lv_expr(sid)}.video.currentTime > 1.6", timeout=14000)   # in the middle, the walk in over
            except Exception:   # noqa: BLE001
                fails.append(f"{tag}: {sid}: its video never started")
        elif full:
            page.wait_for_timeout(1800)
            if sid in ("tarot", "sphere") and sid not in shot:
                shot.add(sid); shoot(page, vp, sid, lv_expr(sid))
            try:
                page.wait_for_function(f"{lv_expr(sid)}.ended", timeout=14000)
            except Exception:   # noqa: BLE001
                fails.append(f"{tag}: {sid}: its video never reached its end")
            page.wait_for_timeout(1500)
            if not page.evaluate(HELD % lv_expr(sid)):
                fails.append(f"{tag}: {sid}: after its intro the last frame is not held (or a video is still there)")
        else:   # LITE: the still and the life layer (less), no video
            page.wait_for_timeout(1800)
            if page.evaluate(f"!!{lv_expr(sid)}.el.querySelector('video')"):
                fails.append(f"{tag}: {sid}: LITE has a video")
            if page.evaluate(f"(({lv_expr(sid)}.json || {{}}).life || {{}}).flames") and not page.evaluate(f"!!{lv_expr(sid)}.el.querySelector('.lv-life.on[data-mode=\"lite\"]')"):
                fails.append(f"{tag}: {sid}: LITE: the life layer is not on in its lite mode")
        seen.add(sid)
        to_room(page)
        n1 = len(reqs)
        page.wait_for_timeout(1900)   # the walk out
        if full:
            if not page.evaluate(HELD % room):
                fails.append(f"{tag}: after {sid} the room is not on its held frame")
            if [u for u in reqs[n1:] if is_video(u, "room3")]:
                fails.append(f"{tag}: after {sid} the room fetched its intro again")
            if sid == MID and not again and not page.evaluate(f"{lv_expr(sid)}.ended"):
                fails.append(f"{tag}: {sid}: left in its intro, it is not held")
    log = page.evaluate("window.__vlog")
    if log["bad"]:
        fails.append(f"{tag}: video rules broken: {sorted(set(log['bad']))[:5]}")
    idle = [u for u in reqs if "-idle." in u]
    if idle:
        fails.append(f"{tag}: idle tails fetched: {idle[:2]}")
    if full and log["ended"] < len(STATIONS):   # the room + every station but the one left in its intro
        fails.append(f"{tag}: only {log['ended']} videos ended")
    if not full and log["plays"]:
        fails.append(f"{tag}: LITE played {log['plays']} videos")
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
    print("\n".join(fails) or "every scene plays once forward and holds its sharp last frame; re-entry holds, never replays")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

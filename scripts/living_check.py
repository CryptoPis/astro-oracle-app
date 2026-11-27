"""The living room (2026-11-27, replaces video_once_check): the room and every station never look stopped.

    python -m scripts.build_frontend
    py -3.13 -m scripts.living_check                 # every part, each on a fresh Chrome (scripts/pwrun.py)
    py -3.13 -m scripts.living_check 412 full scenes # words pick parts: a width, a tier, scenes / actors / door / frozen

scenes (360x780, 412x915; FULL and LITE): the room, then each of the 11 stations, on its rest picture (FULL: after its
  intro). Screenshots every second (the room 20 s, a station 6 s), the screen cut into a 6 x 12 grid: no run of 2 s with
  no change anywhere, and every cell with a flame (the candle light) changes. The room's rare events forced once each
  (a candle snuffed: its dark spot shows, then goes; a shadow past the window).
actors (412x915 FULL): a test-only actor routed into room3.json (its idle and "act" behaviours: the raven's tilt and
  preen clips, which start and end on the rest picture) - its scheduler swaps (>= 3 in 25 s), every swap's first frame and every clip's
  last frame within SEAM RMS of the rest picture (measured in the page: window.__lvMeasure), at most 3 patches at once,
  a tap queues "act", the page hidden pauses everything (no life time, no patch playing), shown again it goes on.
door (360x780 FULL and LITE): the first entry - the language picker, then the door (FULL: its clip plays while the
  room's intro waits, then the room's intro plays; LITE: a fade from black, no video).
frozen (no browser): every rest picture (last.webp where hd does not cover it) against its plate - no white veil (smoke,
  steam, mist the plate has not) over scripts/frozen_rest.py AREA px outside the json `steady` boxes (2026-11-27: a smoke
  cloud stood still above the crystal ball on the owner's phone).
mobile (the owner's phone, 2026-11-27): android = Chrome as a Pixel 7 (touch, 4x CPU, Fast 3G, and preload forced to
  "none": iOS and Android on cellular / Data Saver may load nothing for a paused video); iphone = WebKit as an iPhone 13.
  Fresh storage: the picker shows (nothing covers it, no door before the choice) -> the door -> the room (20 s) -> every
  station (10 s each, Back) -> the room; then a returning visit (no picker, no door). LV_WALK=tarot: the tarot only. Videos recorded to check-videos/<engine>-<LV_LABEL>-*.webm;
  no 2 s with no change on screen after the choice (measured on the recording: scripts/vstill.py, OpenCV), each intro
  hands over to its living rest picture within 15 s, an actor moves (android), and window.__mon in the page: at most 2
  videos playing, none playing offscreen, no actor patch shown before a real frame, blank, black or stalled on screen.
  LV_DIST=<dist dir> runs it against another build (e.g. a worktree of an older commit).
Every part: no console error. Exit code 1 on a failure.
"""
import io
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

from scripts.devserver import serve
from scripts.pwrun import finish, parts, picked
from scripts.room_flows import back

PHONES = ({"width": 360, "height": 780}, {"width": 412, "height": 915}, {"width": 358, "height": 800})
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
ROOM = "window.__chamber.roomView.living"
# the intro over, its last frame on, no intro video left (actors' patches may play)
HELD = "(() => { const lv = %s; return !!lv && lv.ended && !lv.video && !lv.el.querySelector('video.lv-base') && !!lv.el.querySelector('.lv-last.on'); })()"
COLS, ROWS, CELL, T = 6, 12, 20, .12   # the grid; a cell "moves" when its mean grey changes by more than T (0-255)
SEAM = 12.0
RAVEN = {"box": [0.7139, 0.1453, 0.2611, 0.1391], "dur": 7.92, "w": 1, "blend": 3, "rms": [6.4, 6.8]}   # room3.json's raven (actor_patch)
FIXTURE = {"test": {"tap": "act", "b": {"idle": {"file": "actors/raven-tilt", **RAVEN}, "act": {"file": "actors/raven-preen", **RAVEN}}}}
INIT = "try { localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); localStorage.setItem('astro.r2Seen', '1'); } catch (e) {} window.__lvMeasure = true;"


def lv_expr(sid):
    o = "window.__chamber.tarot2" if sid == "tarot" else "window.__chamber.sphere2" if sid == "sphere" else f"window.__chamber.scenes.{sid}"
    return f"(({o} || {{}}).living)"


def shot(page):
    im = Image.open(io.BytesIO(page.screenshot(type="jpeg", quality=90, scale="css"))).convert("L")
    return np.asarray(im.resize((COLS * CELL, ROWS * CELL), Image.BILINEAR), np.float32)


def sample(page, secs, poke=None):
    out = []
    for i in range(secs + 1):
        if poke:
            poke(i)
        out.append(shot(page)); page.wait_for_timeout(1000)
    return out


def alive(shots, cells):
    """the longest run of seconds with no change anywhere, the share of cells that moved, the flame cells that never did"""
    d = [np.abs(b - a).reshape(ROWS, CELL, COLS, CELL).mean((1, 3)) for a, b in zip(shots, shots[1:])]
    run = best = 0
    for x in d:
        run = 0 if x.max() > T else run + 1; best = max(best, run)
    moved = np.max(d, axis=0) > T
    dead = sorted({c for c in cells if 0 <= c[0] < ROWS and 0 <= c[1] < COLS and not moved[c]})
    return best, float(moved.mean()), dead


def flame_cells(page, lv, vp):
    pts = page.evaluate(f"(() => {{ const lv = {lv}; return (lv.flames || []).slice(0, 6).map((f) => {{ const p = lv.toScreen(f.x, f.y); return [p.x, p.y]; }}); }})()")
    return [(int(y / vp["height"] * ROWS), int(x / vp["width"] * COLS)) for x, y in pts if 0 <= x < vp["width"] and 0 <= y < vp["height"]]


def new_page(browser, vp, init=INIT):
    ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script(init)
    page = ctx.new_page(); errors = []
    page.on("console", lambda m: errors.append(m.text + " " + str((m.location or {}).get("url", ""))) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    return ctx, page, errors


def boot(page, base, tier):
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)


def to_room(page):
    for _ in range(3):
        if page.evaluate("window.__chamber.state.room && !window.__chamber.state.scene && !window.__chamber.state.tarot && !window.__chamber.state.sphere"):
            return
        back(page); page.wait_for_timeout(1200)


def judge(tag, what, shots, cells, fails, full):
    run, cover, dead = alive(shots, cells)
    print(f"{tag} {what}: still run {run} s, cells moving {cover:.0%}, flame cells {len(cells)} dead {len(dead)}", flush=True)
    if run >= 2:
        fails.append(f"{tag}: {what}: {run} s with nothing moving")
    if dead:
        fails.append(f"{tag}: {what}: flame cells never moved {dead}")
    if full and cover < .05:
        fails.append(f"{tag}: {what}: only {cover:.0%} of the screen ever moved")


def scenes(browser, base, vp, tier):
    tag, fails, full = f"{vp['width']}x{vp['height']} {tier}", [], tier == "full"
    ctx, page, errors = new_page(browser, vp, "try { localStorage.setItem('astro.lang', 'ka'); } catch (e) {}" + INIT)
    boot(page, base, tier)
    if full:
        page.wait_for_function(HELD % ROOM, timeout=20000)
    page.wait_for_timeout(600)
    cells = flame_cells(page, ROOM, vp)

    def poke(i):
        if i == 4:
            page.evaluate(f"{ROOM}.spook('candle')")
        if i == 5:
            op = page.evaluate("(() => { const o = document.querySelector('.r2 .lv-out'); return o ? +getComputedStyle(o).opacity : -1; })()")
            if op < .5:
                fails.append(f"{tag}: room: a snuffed candle shows no dark ({op})")
        if i == 12:
            page.evaluate(f"{ROOM}.spook('shadow')")
    judge(tag, "room", sample(page, 20, poke), cells, fails, full)
    if page.evaluate("+getComputedStyle(document.querySelector('.r2 .lv-out')).opacity") > .05:
        fails.append(f"{tag}: room: the snuffed candle never relit")
    ev = page.evaluate(f"{ROOM}.stats.events")
    if full and ev[:2] != ["candle", "shadow"]:
        fails.append(f"{tag}: room: events {ev}")
    for sid in STATIONS:
        if sid not in ("tarot", "sphere"):
            page.evaluate(f"window.__chamber.stationScene('{sid}')")
        try:
            page.wait_for_function(f"{lv_expr(sid)} && {lv_expr(sid)}.json", timeout=30000)
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: {sid}: its scene was never made"); continue
        page.evaluate(f"window.__chamber.roomView.tap('{sid}')")
        page.wait_for_timeout(1500)
        if full:
            try:
                page.wait_for_function(f"{lv_expr(sid)}.ended && !{lv_expr(sid)}.video", timeout=16000)
            except Exception:   # noqa: BLE001
                fails.append(f"{tag}: {sid}: its intro never handed over to its rest picture")
            page.wait_for_timeout(500)
        judge(tag, sid, sample(page, 6), flame_cells(page, lv_expr(sid), vp), fails, full)
        to_room(page); page.wait_for_timeout(900)
    if errors:
        fails.append(f"{tag}: console errors: {errors[:3]}")
    ctx.close()
    return fails


def actors(browser, base, vp, tier):
    tag, fails = f"{vp['width']}x{vp['height']} {tier} actors", []
    ctx, page, errors = new_page(browser, vp, "try { localStorage.setItem('astro.lang', 'ka'); } catch (e) {}" + INIT)

    def fixture(route):
        r = route.fetch(); j = r.json(); j["actors"] = FIXTURE
        route.fulfill(response=r, body=json.dumps(j), headers={**r.headers, "content-type": "application/json"})
    page.route("**/room2/room3.json*", fixture)
    boot(page, base, tier)
    page.wait_for_function(HELD % ROOM, timeout=20000)
    most = 0
    for i in range(25):
        most = max(most, page.evaluate("document.querySelectorAll('.r2 .lv-act').length"))
        if i == 12 and not page.evaluate(f"{ROOM}.actor('test', 'act')"):
            fails.append(f"{tag}: the tap's behaviour was refused")
        page.wait_for_timeout(1000)
    st = page.evaluate(f"{ROOM}.stats")
    sw, ends = st["swaps"], st["ends"]
    print(f"{tag}: swaps {len(sw)} {[(s['k'], s['from'], s['rms']) for s in sw][:8]} ends {[e['rms'] for e in ends][:8]} most patches {most}", flush=True)
    if len(sw) < 3:
        fails.append(f"{tag}: only {len(sw)} swaps in 25 s")
    if not any(s["k"] == "act" for s in sw):
        fails.append(f"{tag}: the tapped behaviour never played")
    bad = [s for s in sw + ends if not (0 <= s["rms"] <= SEAM)]
    if bad:
        fails.append(f"{tag}: seam jumps (RMS > {SEAM}): {bad[:4]}")
    if most > 3:
        fails.append(f"{tag}: {most} patches at once (a leak)")
    # hidden: everything pauses; shown: it goes on
    page.evaluate("Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(400)
    a = page.evaluate(f"{ROOM}.stats"); page.wait_for_timeout(2500); b = page.evaluate(f"{ROOM}.stats")
    playing = page.evaluate("[...document.querySelectorAll('.r2 .lv-act')].filter((v) => !v.paused).length")
    if b["lt"] != a["lt"] or playing:
        fails.append(f"{tag}: hidden, the life went on (life time {a['lt']:.2f} -> {b['lt']:.2f}, {playing} patches playing)")
    page.evaluate("Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange'))")
    n = len(b["swaps"]); page.wait_for_timeout(9000)
    if len(page.evaluate(f"{ROOM}.stats.swaps")) <= n:
        fails.append(f"{tag}: shown again, the actor never moved on")
    if errors:
        fails.append(f"{tag}: console errors: {errors[:3]}")
    ctx.close()
    return fails


def door(browser, base, vp, tier):
    tag, fails, full = f"{vp['width']}x{vp['height']} {tier} door", [], tier == "full"
    ctx, page, errors = new_page(browser, vp)
    page.goto(f"{base}&tier={tier}")
    page.wait_for_selector("#langPick.on", timeout=30000)
    page.wait_for_timeout(1500)
    page.click("#langPick .lp-opt")
    page.wait_for_selector(".r2 .lv-door", state="attached", timeout=30000)
    if full:
        try:
            page.wait_for_selector(".r2 .lv-door video.on", timeout=8000)
            page.wait_for_timeout(1500)
            t = page.evaluate(f"(() => {{ const v = {ROOM}.video; return v ? v.currentTime : -1; }})()")
            if t > .4:
                fails.append(f"{tag}: the room's intro played behind the door ({t:.2f} s)")
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: the door clip never played")
    page.wait_for_selector(".r2 .lv-door", state="detached", timeout=16000 if full else 3000)
    if full:
        try:
            page.wait_for_function(f"{ROOM}.ended || ({ROOM}.video && {ROOM}.video.currentTime > .5)", timeout=12000)
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: after the door the room's intro never played")
    elif page.evaluate("!!document.querySelector('.r2 video')"):
        fails.append(f"{tag}: LITE: a video")
    print(f"{tag}: ok" if not fails else f"{tag}: {len(fails)} failure(s)", flush=True)
    if errors:
        fails.append(f"{tag}: console errors: {errors[:3]}")
    ctx.close()
    return fails


# ── mobile (2026-11-27, the owner's phone): Android Chrome (Pixel 7, touch, 4x CPU, Fast 3G) and WebKit (iPhone 13) ──
# from fresh storage: the picker -> the door -> the room -> the tarot -> Back -> the room; then a returning visit.
# window.__mon (below) samples every 100 ms in the page; screenshots every ~250 ms give the still stretches.
MON = r"""(() => { const M = window.__mon = { ev: [], maxPlay: 0, bad: [] }, t = () => Math.round(performance.now());
  const c = document.createElement('canvas'); c.width = c.height = 8; let x = null; const last = new WeakMap();
  const name = (v) => (v.className || 'video') + ':' + String(v.currentSrc || '').split('/').pop().split('?')[0];
  const seen = {}; const once = (k) => { if (!seen[k]) { seen[k] = 1; M.ev.push([t(), k]); } };
  new MutationObserver((ms) => { for (const m of ms) { const v = m.target; if (!(v instanceof HTMLVideoElement) || !v.classList.contains('lv-act') || !v.classList.contains('on') || String(m.oldValue).includes('on')) continue;
    const q = v.getVideoPlaybackQuality ? v.getVideoPlaybackQuality().totalVideoFrames : 1;
    if (v.readyState < 2 || (v.currentTime === 0 && q === 0)) M.bad.push([t(), 'shown before a frame', name(v), v.readyState, v.currentTime]); } })
    .observe(document, { attributes: true, attributeFilter: ['class'], attributeOldValue: true, subtree: true });
  setInterval(() => {
    if (document.querySelector('#langPick.on')) once('picker'); if (document.querySelector('.lv-door')) once('door'); if (document.querySelector('.lv-door video.on')) once('door video');
    if (seen.door && !document.querySelector('.lv-door')) once('door gone');
    const C = window.__chamber; try { once('tier ' + C.roomView.living.life); if (C.roomView.living.ended) once('room alive'); const s = C.state, o = s.tarot ? 'tarot' : s.sphere ? 'sphere' : s.scene; if (o) once(o + ' open');
      for (const [k, v] of Object.entries({ tarot: C.tarot2, sphere: C.sphere2, ...C.scenes })) if (v && v.living && v.living.ended) once(k + ' alive'); } catch (e) {} if (document.querySelector('video.lv-act.on')) once('patch on');
    const vs = [...document.querySelectorAll('video')], pl = vs.filter((v) => !v.paused && !v.ended && v.readyState >= 2);
    if (pl.length > M.maxPlay) { M.maxPlay = pl.length; M.ev.push([t(), 'playing ' + pl.length, pl.map(name)]); }
    for (const v of pl) { const r = v.getBoundingClientRect(), vis = (!v.checkVisibility || v.checkVisibility()) && r.width > 0 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
      if (!vis) M.bad.push([t(), 'playing offscreen', name(v)]); }
    for (const v of document.querySelectorAll('video.lv-act.on')) {
      if (+getComputedStyle(v).opacity < .5 || v.closest('[hidden]') || document.hidden) continue;
      if (v.readyState < 2 || !v.videoWidth) { M.bad.push([t(), 'blank patch', name(v), v.readyState]); continue; }
      try { x = x || c.getContext('2d', { willReadFrequently: true }); x.clearRect(0, 0, 8, 8); x.drawImage(v, 0, 0, 8, 8); const d = x.getImageData(0, 0, 8, 8).data; let a = 0, l = 0;
        for (let i = 0; i < d.length; i += 4) { a += d[i + 3]; l += d[i] + d[i + 1] + d[i + 2]; }
        if (a / 64 < 128) M.bad.push([t(), 'empty patch frame', name(v)]); else if (l / 192 < 3) M.bad.push([t(), 'black patch frame', name(v)]); } catch (e) {}
      const p = last.get(v); if (!v.paused && !v.ended && p && p[0] === v.currentTime && t() - p[1] > 700) M.bad.push([t(), 'patch stalled on screen', name(v), v.currentTime]);
      if (!p || p[0] !== v.currentTime) last.set(v, [v.currentTime, t()]); }
  }, 100); })();"""
VIDEOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "check-videos")


def mobile(browser, base, eng):
    import time
    from scripts import pwrun
    tag, fails, label = f"{eng} mobile", [], os.environ.get("LV_LABEL", "build")
    tap, novid = None, False
    os.makedirs(VIDEOS, exist_ok=True)
    pw = pwrun._pw
    dev = dict(pw.devices["Pixel 7" if eng == "android" else "iPhone 13"]); dev.pop("default_browser_type", None)
    if eng == "iphone":
        browser = pw.webkit.launch()
    vp = dev["viewport"]
    ctx = browser.new_context(**dev, record_video_dir=VIDEOS, record_video_size=vp)
    ctx.add_init_script(MON)
    if eng == "android":   # a paused video loads nothing until play(): iOS, and Android on cellular / Data Saver, may ignore preload=auto
        ctx.add_init_script("Object.defineProperty(HTMLMediaElement.prototype, 'preload', { configurable: true, get() { return 'none'; }, set() { this.setAttribute('preload', 'none'); } });")
    errors = []

    def page_open():
        p = ctx.new_page(); p._t0 = time.time(); marks.clear()
        p.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
        p.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        if eng == "android":
            cdp = ctx.new_cdp_session(p)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            cdp.send("Network.enable")
            cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 562.5, "downloadThroughput": 180000, "uploadThroughput": 84375, "connectionType": "cellular3g"})
        return p

    marks = []

    def visit(p, sid):
        """a finger on the station's hotspot (roomView.tap if the finger missed), 10 s there, Back, the room again"""
        is_open = {"tarot": "window.__chamber.state.tarot", "sphere": "window.__chamber.state.sphere"}.get(sid, f"window.__chamber.state.scene === '{sid}'")
        tp = p.evaluate(f"(() => {{ const r = window.__chamber.roomView.living, h = r.json.hotspots.find((x) => x.id === '{sid}'); return r.toScreen(h.x + h.w / 2, h.y + h.h / 2); }})()")
        p.touchscreen.tap(tp["x"], tp["y"])
        try:
            p.wait_for_function(is_open, timeout=6000)
        except Exception:   # noqa: BLE001
            p.evaluate(f"window.__chamber.roomView.tap('{sid}')")
        try:
            p.wait_for_function(is_open, timeout=30000)
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: fresh: {sid} never opened"); return
        phase(p, 10, f"fresh: {sid}")
        marks.append((time.time() - p._t0, f"fresh: {sid} Back")); back(p)
        try:
            p.wait_for_function("window.__chamber.state.room && !window.__chamber.state.scene && !window.__chamber.state.tarot && !window.__chamber.state.sphere", timeout=8000)
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: fresh: Back from {sid} never reached the room"); to_room(p)
        phase(p, 2, f"fresh: room after {sid}")

    def phase(p, secs, what):
        marks.append((time.time() - p._t0, what)); p.wait_for_timeout(secs * 1000)

    def stills(path, t0, since, novid=False):
        """the recording's still stretches after `since` (s from the page's start), each named by its phase"""
        try:
            from scripts.vstill import runs
            import cv2  # noqa: F401
            rs = runs(path, since)
        except ImportError:
            py = os.environ.get("LV_CV", r"D:/AST/tools/sr-venv/Scripts/python.exe")
            if not os.path.exists(py):
                fails.append(f"{tag}: no OpenCV to measure the recording (set LV_CV to a Python with cv2)"); return
            rs = json.loads(subprocess.run([py, os.path.join(os.path.dirname(__file__), "vstill.py"), path, str(since)], capture_output=True, text=True, check=True).stdout)
        name = lambda t: ([w for s, w in marks if s <= t] or ["load"])[-1]
        lim = 3 if novid else 2   # an engine that decodes no video here (WebKit on Windows): only the code life moves
        print(f"{tag}: still stretches {[(s, d, name(s)) for s, d in rs]}" + (" (no video in this engine: limit 3 s)" if novid else ""), flush=True)
        for s, d in rs:
            if d < lim:
                continue
            fails.append(f"{tag}: {d:.1f} s with no change on screen at {s:.1f} s ({name(s)})")

    def save(p, name):
        try:
            v = p.video
            p.close()
            dst = os.path.join(VIDEOS, f"{eng}-{label}-{name}.webm")
            if os.path.exists(dst):
                os.remove(dst)
            v.save_as(dst); v.delete()
            print(f"{tag}: video {dst}", flush=True)
            return dst
        except Exception as e:   # noqa: BLE001
            print(f"{tag}: no video ({e})", flush=True)

    def mon(p, what):
        m = p.evaluate("window.__mon")
        print(f"{tag} {what}: events {m['ev']}", flush=True)
        if m["maxPlay"] > 2:
            fails.append(f"{tag}: {what}: {m['maxPlay']} videos playing at once")
        if m["bad"]:
            fails.append(f"{tag}: {what}: {len(m['bad'])} bad actor/video frames, first {m['bad'][:3]}")
        return m

    url = f"{base}&tier=full"
    # a fresh visitor
    p = page_open()
    p.goto(url, wait_until="commit")
    try:
        p.wait_for_selector("#langPick.on", timeout=120000)
    except Exception:   # noqa: BLE001
        fails.append(f"{tag}: fresh: the language picker never appeared")
    else:
        p.wait_for_timeout(1500)
        top = p.evaluate("(() => { const b = document.querySelector('#langPick .lp-opt').getBoundingClientRect(), e = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return !!(e && e.closest('#langPick')); })()")
        if not top:
            fails.append(f"{tag}: fresh: something covers the language picker")
        if p.evaluate("!!document.querySelector('.lv-door')"):
            fails.append(f"{tag}: fresh: the door is there before the choice")
        p.tap("#langPick .lp-opt"); tap = time.time() - p._t0
        phase(p, 22, "fresh: choice -> door -> room")
        try:
            p.wait_for_function("window.__chamber && window.__chamber.state.room && !document.querySelector('.lv-door') && document.getElementById('splash').hidden", timeout=60000)
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: fresh: the room never opened after the choice")
        phase(p, 20, "fresh: room (actors)")
        walk = ["tarot"] if os.environ.get("LV_WALK") == "tarot" else STATIONS
        for sid in walk:
            visit(p, sid)
        phase(p, 10, "fresh: room after the walk")
        m = mon(p, "fresh"); novid = m["maxPlay"] == 0
        ev = {k: t for t, k, *_ in m["ev"]}
        for a, b in [("door gone", "room alive")] + [(f"{x} open", f"{x} alive") for x in walk]:   # each intro hands over to its living rest picture
            if a in ev and not (b in ev and ev[b] - ev[a] < 15000):
                fails.append(f"{tag}: fresh: {b.split()[0]}: its intro never handed over within 15 s of '{a}' (events {m['ev']})")
        if eng == "android" and "patch on" not in ev:   # (WebKit on Windows plays no video)
            fails.append(f"{tag}: fresh: no actor ever moved")
        if "door" in ev and ev["door"] < ev.get("picker", 0):
            fails.append(f"{tag}: fresh: the door came before the picker")
    v = save(p, "fresh")
    if v and tap is not None:
        stills(v, 0, tap, novid)
    # a returning visitor (the same storage: the language is stored)
    p = page_open()
    p.goto(url, wait_until="commit")
    try:
        p.wait_for_function("window.__chamber && window.__chamber.state.room && document.getElementById('splash').hidden", timeout=120000)
    except Exception:   # noqa: BLE001
        fails.append(f"{tag}: returning: the room never opened")
    since = time.time() - p._t0
    phase(p, 12, "returning: room")
    m = mon(p, "returning")
    ks = [k for _, k, *_ in m["ev"]]
    if "picker" in ks:
        fails.append(f"{tag}: returning: the language picker came again")
    if "door" in ks:
        fails.append(f"{tag}: returning: the door played again")
    if "tier full" in ks and "room alive" not in ks:
        fails.append(f"{tag}: returning: the room's intro never handed over to its living rest picture")
    v = save(p, "returning")
    if v:
        stills(v, 0, since, m["maxPlay"] == 0)
    if errors:
        fails.append(f"{tag}: console errors: {errors[:3]}")
    ctx.close()
    if eng == "iphone":
        browser.close()
    return fails


KINDS = {"scenes": scenes, "actors": actors, "door": door, "mobile": lambda b, base, vp, tier: mobile(b, base, vp)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve(os.environ.get("LV_DIST"))
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    items = [(vp, tier, "scenes") for vp in PHONES[:2] for tier in ("full", "lite")]
    items += [(PHONES[1], "full", "actors"), (PHONES[0], "full", "door"), (PHONES[0], "lite", "door")]
    items += [("android", "full", "mobile"), ("iphone", "full", "mobile")]
    if os.environ.get("LV_ONE"):
        items = items[:1]
    fails = []
    if picked("rest frozen"):   # no browser: the rest pictures themselves
        from scripts.frozen_rest import SCENES, frozen
        for sid in SCENES:
            f = frozen(sid)
            print(f"rest frozen {sid}: {'FROZEN ' + str(f[:3]) if f else 'ok'}", flush=True)
            if f:
                fails.append(f"rest frozen: {sid}: a white veil the plate has not (smoke/steam held still; blobs px, x, y, w, h at 720x1280): {f[:3]}")
    fails += parts(items, lambda b, it: KINDS[it[2]](b, base, it[0], it[1]), name=lambda it: f"{it[0]} {it[2]}" if isinstance(it[0], str) else f"{it[0]['width']}x{it[0]['height']} {it[1]} {it[2]}", limit=900)
    finish(fails, "the room and every station live: nothing stops, actors swap on their pose, events come and go, the door opens the room")


if __name__ == "__main__":
    main()

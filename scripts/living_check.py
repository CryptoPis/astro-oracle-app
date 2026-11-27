"""The living room (2026-11-27, replaces video_once_check): the room and every station never look stopped.

    python -m scripts.build_frontend
    py -3.13 -m scripts.living_check                 # every part, each on a fresh Chrome (scripts/pwrun.py)
    py -3.13 -m scripts.living_check 412 full scenes # words pick parts: a width, a tier, scenes / actors / door

scenes (360x780, 412x915; FULL and LITE): the room, then each of the 11 stations, on its rest picture (FULL: after its
  intro). Screenshots every second (the room 20 s, a station 6 s), the screen cut into a 6 x 12 grid: no run of 2 s with
  no change anywhere, and every cell with a flame (the candle light) changes. The room's rare events forced once each
  (a candle snuffed: its dark spot shows, then goes; a shadow past the window).
actors (412x915 FULL): a test-only actor routed into room3.json (its idle and "act" behaviours: room3-idle, which starts
  and ends on the intro's last frame) - its scheduler swaps (>= 3 in 25 s), every swap's first frame and every clip's
  last frame within SEAM RMS of the rest picture (measured in the page: window.__lvMeasure), at most 3 patches at once,
  a tap queues "act", the page hidden pauses everything (no life time, no patch playing), shown again it goes on.
door (360x780 FULL and LITE): the first entry - the language picker, then the door (FULL: its clip plays while the
  room's intro waits, then the room's intro plays; LITE: a fade from black, no video).
Every part: no console error. Exit code 1 on a failure.
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image

from scripts.devserver import serve
from scripts.pwrun import finish, parts
from scripts.room_flows import back

PHONES = ({"width": 360, "height": 780}, {"width": 412, "height": 915}, {"width": 358, "height": 800})
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
ROOM = "window.__chamber.roomView.living"
# the intro over, its last frame on, no intro video left (actors' patches may play)
HELD = "(() => { const lv = %s; return !!lv && lv.ended && !lv.video && !lv.el.querySelector('video.lv-base') && !!lv.el.querySelector('.lv-last.on'); })()"
COLS, ROWS, CELL, T = 6, 12, 20, .12   # the grid; a cell "moves" when its mean grey changes by more than T (0-255)
SEAM = 12.0
FIXTURE = {"test": {"tap": "act", "b": {
    "idle": {"file": "room3-idle", "box": [0, 0, 1, 1], "dur": 2.5, "w": 1, "blend": 0},
    "act": {"file": "room3-idle", "box": [0, 0, 1, 1], "dur": 2.5, "w": 1, "blend": 0}}}}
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


KINDS = {"scenes": scenes, "actors": actors, "door": door}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    items = [(vp, tier, "scenes") for vp in PHONES[:2] for tier in ("full", "lite")]
    items += [(PHONES[1], "full", "actors"), (PHONES[0], "full", "door"), (PHONES[0], "lite", "door")]
    if os.environ.get("LV_ONE"):
        items = items[:1]
    fails = parts(items, lambda b, it: KINDS[it[2]](b, base, it[0], it[1]), name=lambda it: f"{it[0]['width']}x{it[0]['height']} {it[1]} {it[2]}", limit=600)
    finish(fails, "the room and every station live: nothing stops, actors swap on their pose, events come and go, the door opens the room")


if __name__ == "__main__":
    main()

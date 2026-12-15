"""The finger guide (tour.js), checked and photographed on three phones, FULL and LITE.

    python -m scripts.build_frontend
    python -m scripts.finger_check    # 360x780, 358x800, 412x915; shots in dist/motion/room2/finger/; exit code 1 on a failure

Per phone and mode: the first-visit tour stops at each station with the hand and the bubble inside the safe area and clear of
the station's key area (its middle half); a tap ends the tour at once and sets astro.ghTour. Also: a tap on a station during
the tour opens it; the idle nudge visits one unopened station and a touch ends it. Each stop: the fingertip is inside its own station's hit area and inside no other, and the hand stays off the other
stations' middles. All 11 stations are checked: the tour's three stops (STEPS read from tour.js) and the rest with tour.peek; shots at 412x915 FULL.
"""
import json
import re
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import DIST, serve

OUT = DIST / "motion" / "room2" / "finger"
PHONES = ({"width": 360, "height": 780}, {"width": 358, "height": 800}, {"width": 412, "height": 915})
STOPS = json.loads(re.search(r"const STEPS = (\[[^\]]*\]);", (DIST.parent / "static" / "chamber" / "tour.js").read_text(encoding="utf-8")).group(1))   # the first-visit tour: three stops
ALL = [h["station"] for h in json.loads((DIST.parent / "static" / "chamber" / "room2" / "room3.json").read_text(encoding="utf-8"))["hotspots"] if h.get("station")]
OTHERS = [s for s in ALL if s not in STOPS]   # the stations the short tour leaves out (the idle nudges point at them): shown with tour.peek
READY = ("window.__chamber && document.getElementById('splash').hidden && window.__chamber.roomView "
         "&& window.__chamber.roomView.living.json && window.__chamber.state.room")
INIT = "try { localStorage.setItem('astro.lang', 'en'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.r2Seen', '1'); %s } catch (e) {}"
STATE = """(sid) => { const r = window.__chamber.roomView, lv = r.living, t = r.tour, q = (s) => { const e = document.querySelector(s); if (!e) return null;
    const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
  const sc = (h) => { const a = lv.toScreen(h.x, h.y), b = lv.toScreen(h.x + h.w, h.y + h.h); return [a.x, a.y, b.x, b.y]; };
  const inside = (h, px, py) => { const [l, tp, rr, bb] = sc(h), u = (px - l) / (rr - l), v = (py - tp) / (bb - tp);
    if (h.shape === "ellipse") return ((u - .5) / .5) ** 2 + ((v - .5) / .5) ** 2 <= 1;
    if (!Array.isArray(h.shape)) return u >= 0 && u <= 1 && v >= 0 && v <= 1;
    let c = false; const P = h.shape; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [xi, yi] = P[i], [xj, yj] = P[j];
      if ((yi > v) !== (yj > v) && u < (xj - xi) * (v - yi) / (yj - yi) + xi) c = !c; } return c; };
  const hot = lv.json.hotspots.filter((h) => h.station), hs = hot.find((h) => h.station === sid), o = {}, hand = q('.tr-pose');
  if (hs) o.box = sc(hs);
  let tip = null, inn = [], keys = {};
  if (hand) { const up = document.querySelector('.tr-pose.up'); tip = [(hand[0] + hand[2]) / 2, up ? hand[3] : hand[1]];
    inn = hot.filter((h) => inside(h, tip[0], tip[1])).map((h) => h.station); }
  hot.forEach((h) => { const k = sc(h), w = k[2] - k[0], hh = k[3] - k[1]; keys[h.station] = [k[0] + w / 4, k[1] + hh / 4, k[2] - w / 4, k[3] - hh / 4]; });
  return { mode: t.mode, step: t.step, hand, bubble: q('.tr-say.on'), box: o.box, tip, inn, keys, ghTour: localStorage.getItem('astro.ghTour') }; }"""


def hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def page_for(browser, vp, extra, errors):
    ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script(INIT % extra)
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    return ctx, page


def judge(page, tag, sid, W, H, fails, shot=None):
    s = page.evaluate(STATE, sid)
    h, b, k = s["hand"], s["bubble"], s["box"]
    if not (h and b and k):
        fails.append(f"{tag} {sid}: no hand/bubble/box {s}")
        return
    for name, r in (("hand", h), ("bubble", b)):
        if r[0] < 15 or r[2] > W - 15 or r[3] > H - 20 or r[1] < 60:
            fails.append(f"{tag} {sid}: {name} outside the safe area {[round(v) for v in r]}")
    if sid not in s["inn"]:
        fails.append(f"{tag} {sid}: the fingertip {[round(v) for v in s['tip']]} is not inside its own area")
    if [x for x in s["inn"] if x != sid]:
        fails.append(f"{tag} {sid}: the fingertip is inside another station's hit area {s['inn']}")
    for other, key in s["keys"].items():
        if other == sid:
            continue
        if hit(h, key):   # the hand never covers another station's middle (the bubble only prefers the side away from them)
            fails.append(f"{tag} {sid}: hand {[round(v) for v in h]} covers {other}'s middle {[round(v) for v in key]}")
    if shot:
        page.screenshot(path=str(OUT / shot))


def run(browser, base, vp, mode, fails, errors):
    tag = f"{vp['width']}x{vp['height']} {mode}"
    ctx, page = page_for(browser, vp, "", errors)
    page.goto(f"{base}&tier={mode}")
    page.wait_for_function(READY, timeout=30000)
    page.wait_for_function("window.__chamber.roomView.tour.mode === 'tour'", timeout=15000)
    W, H = vp["width"], vp["height"]
    shots = (W, H, mode) == (412, 915, "full")
    for i, sid in enumerate(STOPS):
        page.wait_for_function(f"window.__chamber.roomView.tour.step === {i} && document.querySelector('.tr-say.on')", timeout=15000)
        page.wait_for_timeout(500)
        judge(page, tag, sid, W, H, fails, f"finger-{W}x{H}-full-{sid}.png" if shots else None)
    page.mouse.click(W / 2, 40)
    page.wait_for_timeout(200)
    s = page.evaluate(STATE, "moon")
    if s["mode"] not in ("out", "idle") or s["ghTour"] != "1":
        fails.append(f"{tag}: a tap did not end the tour {s['mode']} {s['ghTour']}")
    page.wait_for_timeout(1200)
    if mode == "full":
        page.screenshot(path=str(OUT / f"rest-{W}x{H}.png"))
    for sid in OTHERS:
        page.evaluate(f"window.__chamber.roomView.tour.peek('{sid}')")
        page.wait_for_function("document.querySelector('.tr-say.on')", timeout=8000)
        page.wait_for_timeout(500)
        judge(page, tag, sid, W, H, fails, f"finger-{W}x{H}-full-{sid}.png" if shots else None)
        page.evaluate("window.__chamber.roomView.tour.stop()")
        page.wait_for_timeout(200)
        page.evaluate("window.__chamber.roomView.tour.start()")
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

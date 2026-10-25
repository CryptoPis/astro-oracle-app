"""Room v2, the wider room (room3): its framing on three phones (dev tool, demo build).

    python -m scripts.build_frontend
    python -m scripts.room3_check      # 360x780, 390x844, 412x915: a shot each (dist/motion/room2/shots/room3-*.png);
                                       #   every object on screen, the chest, the cup and the scroll whole and clear of
                                       #   the corner icons, a finger's size each (44 px), and every ghost peek clear of
                                       #   every object; exit code 1 on a failure
"""
import json
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import DIST, serve

SHOTS = DIST / "motion" / "room2" / "shots"
PHONES = ({"width": 360, "height": 780}, {"width": 390, "height": 844}, {"width": 412, "height": 915})
WHOLE = ("gift", "coffee", "chart")   # the low corners: the chest, the cup, the scroll

RECTS = """() => { const r = window.__chamber.roomView, lv = r.living, out = {};
  for (const h of lv.json.hotspots) { const a = lv.toScreen(h.x, h.y), b = lv.toScreen(h.x + h.w, h.y + h.h); out[h.id] = [a.x, a.y, b.x, b.y]; }
  const u = document.querySelector('.r2-ui').getBoundingClientRect(); out._ui = [u.left, u.top, u.right, u.bottom]; return out; }"""


def hit(a, b, pad=0):
    return a[0] < b[2] - pad and b[0] < a[2] - pad and a[1] < b[3] - pad and b[1] < a[3] - pad


def check(page, vp, fails):
    tag = f"{vp['width']}x{vp['height']}"
    R = page.evaluate(RECTS)
    ui = R.pop("_ui")
    for k, (x0, y0, x1, y1) in R.items():
        if x1 - x0 < 44 or y1 - y0 < 44:
            fails.append(f"{tag}: {k} is {x1 - x0:.0f} x {y1 - y0:.0f} px (under 44)")
        if k in WHOLE and (x0 < -1 or y0 < -1 or x1 > vp["width"] + 1 or y1 > vp["height"] + 1):
            fails.append(f"{tag}: {k} is cut by the screen's edge {[round(v) for v in (x0, y0, x1, y1)]}")
        if hit((x0, y0, x1, y1), ui):
            fails.append(f"{tag}: {k} lies under the corner icons")
    n = page.evaluate("window.__chamber.roomView.ghost.peeks.length")
    for i in range(n):
        page.evaluate(f"window.__chamber.roomView.ghost.peek({i})")
        page.wait_for_timeout(2000)
        g = page.evaluate("(() => { const b = window.__chamber.roomView.ghost.box; return [b.x0, b.y0, b.x1, b.y1]; })()")
        spot = json.dumps(page.evaluate(f"window.__chamber.roomView.ghost.peeks[{i}]"))
        host = page.evaluate(f"window.__chamber.roomView.ghost.peeks[{i}]")
        over = [k for k, r in R.items() if hit(g, r, 2) and k != host]   # its own object: the one it rises from behind
        if g[2] - g[0] < 8 or g[3] - g[1] < 8:
            fails.append(f"{tag}: peek {spot}: the ghost is not seen {g}")
        if over:
            fails.append(f"{tag}: peek {spot} covers {over}")
        if i == 0:
            page.screenshot(path=str(SHOTS / f"room3-{tag}-peek.png"))
        page.wait_for_timeout(2600)   # it sinks or floats away
        page.wait_for_function("window.__chamber.roomView.ghost.mode === 'idle'", timeout=6000)
    print(tag, "objects", len(R), "peeks", n, flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    SHOTS.mkdir(parents=True, exist_ok=True)
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    fails = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for vp in PHONES:
            ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)
            ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); "
                                "localStorage.setItem('astro.ghTour', '1'); localStorage.setItem('astro.r2Seen', '1'); } catch (e) {}")
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
            page.goto(f"{base}&tier=full")
            page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.roomView "
                                   "&& window.__chamber.roomView.living.json && window.__chamber.state.room", timeout=30000)
            page.wait_for_timeout(2500)
            page.screenshot(path=str(SHOTS / f"room3-{vp['width']}x{vp['height']}.png"))
            check(page, vp, fails)
            fails += [f"{vp['width']}: pageerror {e}" for e in errors]
            ctx.close()
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or "room3: all clear")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

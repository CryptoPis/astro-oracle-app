"""The guide raven's places against the painted raven and cat (dev tool, the demo build).

    python -m scripts.build_frontend
    python -m scripts.ghost_spots           # 360x780 and 412x915, FULL: every peek of the room's list and every tour stop

The room's painting already has a black raven (on the beam above the moon window) and a black cat (in the window): the
guide, a black raven too, must never crowd them. Per place: the gap between what is seen of the guide (its shown pose's
own box) and the painted raven's / cat's tap box (the boxes cover the animals, room3.json), in guide-raven widths (the
width of the guide's own perched sprite on that screen, ghost.unit). The guide is only ever in the room: the raven on
the sphere scene's shelf is in a station, where the guide is never shown. Exit code 1 if any gap is under one raven width.
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import serve

PHONES = [{"width": 360, "height": 780}, {"width": 412, "height": 915}]
ANIMALS = ("raven", "cat")

PROBE = """() => {
  const rv = window.__chamber.roomView, lv = rv.living, g = rv.ghost, r = document.querySelector('.lv').getBoundingClientRect();
  const animals = {};
  for (const h of lv.json.hotspots) if (h.id === 'raven' || h.id === 'cat') {
    const a = lv.toScreen(h.x, h.y), b = lv.toScreen(h.x + h.w, h.y + h.h);
    animals[h.id] = { x0: a.x, y0: a.y, x1: b.x, y1: b.y };
  }
  return { animals, box: g.box, unit: g.unit };
}"""


def gap(a, b):
    dx = max(b["x0"] - a["x1"], a["x0"] - b["x1"], 0)
    dy = max(b["y0"] - a["y1"], a["y0"] - b["y1"], 0)
    return (dx * dx + dy * dy) ** .5


def check(browser, base, vp):
    fails, rows = [], []

    def measure(page, label):
        m = page.evaluate(PROBE)
        rw = m["unit"]
        for name in ANIMALS:
            g = gap(m["box"], m["animals"][name]) / rw
            rows.append((label, name, round(g, 2)))
            if g < 1:
                fails.append(f"{vp['width']}x{vp['height']} {label}: {g:.2f} raven widths from the painted {name}")

    def fresh(tour):
        ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)
        ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); "
                            + ("" if tour else "localStorage.setItem('astro.ghTour', '1'); ") + "} catch (e) {}")
        page = ctx.new_page(); page.goto(f"{base}&tier=full")
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
        return ctx, page

    ctx, page = fresh(False)   # a returning person: the peeks
    page.wait_for_timeout(1500)
    for i in range(page.evaluate("window.__chamber.roomView.ghost.peeks.length")):
        page.evaluate(f"window.__chamber.roomView.ghost.peek({i})")
        page.wait_for_timeout(2000)   # risen to its highest, 2.6 s hold
        measure(page, f"peek {i} {page.evaluate(f'JSON.stringify(window.__chamber.roomView.ghost.peeks[{i}])')}")
        page.wait_for_timeout(3600)   # hidden again
    ctx.close()
    ctx, page = fresh(True)    # the first visit: the tour (the chest, the table, the ball, the chest)
    page.wait_for_timeout(500)
    for step in range(4):
        page.wait_for_timeout(3200 if step == 0 else 2400)
        measure(page, f"tour {step}")
        page.evaluate("window.__chamber.roomView.ghost.next()")
    ctx.close()
    return fails, rows


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    bad = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for vp in PHONES:
            fails, rows = check(browser, base, vp)
            print(f"{vp['width']}x{vp['height']}")
            for r in rows:
                print(f"  {r[0]:40s} {r[1]:6s} {r[2]:5.2f} raven widths")
            bad += fails
        browser.close()
    httpd.shutdown()
    for f in bad:
        print("FAIL", f)
    print("ghost places ok" if not bad else f"{len(bad)} too close")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

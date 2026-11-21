"""The star dome after a sign is chosen (regression for "the top is cut off and I cannot choose another sign").

    python -m scripts.build_frontend
    python -m scripts.horo_check      # 358x800, 360x780, 412x915 and a short phone (358x640: a browser toolbar), FULL + LITE;
                                      #   three different signs in a row: after each, all 12 medallions are on the screen and
                                      #   the topmost element at each one's centre is that medallion (tappable); shots in
                                      #   dist/motion/room2/horo/; exit code 1 on a failure
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import DIST, serve
from scripts.room_flows import back, tap

OUT = DIST / "motion" / "room2" / "horo"
PHONES = ({"width": 358, "height": 800}, {"width": 360, "height": 780}, {"width": 412, "height": 915}, {"width": 358, "height": 640},
          {"width": 360, "height": 560}, {"width": 360, "height": 600}, {"width": 360, "height": 680}, {"width": 393, "height": 700},
          {"width": 412, "height": 760}, {"width": 320, "height": 568})
SIGNS = ["Libra", "Leo", "Pisces"]
PROBE = """() => { const out = [], tg = [...document.querySelectorAll('.h2-star, .h2-medal')].filter((n) => !n.hidden);
  const nearest = (x, y, own) => { let best = own, bd = Infinity;
    for (const n of tg) { const r = n.getBoundingClientRect(), rad = r.width / 2, d = Math.hypot(x - (r.x + rad), y - (r.y + rad)); if (d <= rad * 1.15 && d / rad < bd) { bd = d / rad; best = n; } }
    return best; };
  for (const b of document.querySelectorAll('.h2-medal')) { if (b.hidden) continue; const r = b.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
    const vis = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)) * Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0)) / (r.width * r.height);
    const top = document.elementFromPoint(x, y), mine = top && top.closest('.h2-star, .h2-medal');   // what takes a tap at its centre, as horo2.js resolves it
    out.push({ sign: b.dataset.sign, x, y, w: r.width, h: r.height, inside: x > 0 && y > 0 && x < innerWidth && y < innerHeight && vis >= .75,   // the centre on screen and at least 75% of the button (the painted ring touches the screen's right edge by a few px on every phone)
      hit: !!mine && nearest(x, y, mine) === b, cover: top && (typeof top.className === 'string' ? top.className : top.tagName) }); }
  return out; }"""


def run(browser, base, vp, tier):
    tag, fails = f"{vp['width']}x{vp['height']} {tier}", []
    ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
    page = ctx.new_page(); errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    page.wait_for_function("window.__chamber.scenes.horo && window.__chamber.scenes.horo.living.json", timeout=30000)
    page.evaluate("window.__chamber.roomView.tap('horo')")
    page.wait_for_function("window.__chamber.scenes.horo.state === 'period'", timeout=20000)
    page.wait_for_timeout(1500)
    OUT.mkdir(parents=True, exist_ok=True)
    for i, sign in enumerate(["(start)"] + SIGNS):
        if i:
            m = next(m for m in page.evaluate(PROBE) if m["sign"] == sign)
            tap(page, m["x"], m["y"]); page.wait_for_timeout(1800)
        page.screenshot(path=str(OUT / f"{vp['width']}x{vp['height']}-{tier}-{i}-{sign}.png"))
        probe = page.evaluate(PROBE)
        if len(probe) != 12:
            fails.append(f"{tag} after {sign}: {len(probe)} medallions, not 12")
        for m in probe:
            if not m["inside"]:
                fails.append(f"{tag} after {sign}: {m['sign']} is off the screen ({m['x']:.0f},{m['y']:.0f})")
            elif not m["hit"]:
                fails.append(f"{tag} after {sign}: {m['sign']} is covered by {m["cover"]} at ({m["x"]:.0f},{m["y"]:.0f})")
        if i:
            chosen = page.evaluate("window.__chamber.scenes.horo.sign")
            if chosen != sign:
                fails.append(f"{tag}: tapped {sign}, the dome has {chosen}")
        top = page.evaluate("(() => { const r = document.querySelector('#chHoro2 .lv') && document.querySelector('#chHoro2 .lv').getBoundingClientRect(); return r ? r.top : null; })()")
        if top is not None and top < -1:
            fails.append(f"{tag} after {sign}: the scene's top is cut off ({top:.0f} px)")
    # a reading open on the scroll: the ring above it stays whole and tappable, and a medallion closes it and chooses
    st = page.evaluate("(() => { const r = document.querySelector('.h2-star[data-p=week]').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
    tap(page, st[0], st[1])
    try:
        page.wait_for_function("window.__chamber.scenes.horo.state === 'reading'", timeout=15000)
        page.wait_for_timeout(1500)
        page.screenshot(path=str(OUT / f"{vp['width']}x{vp['height']}-{tier}-reading.png"))
        for m in page.evaluate(PROBE):
            if not m["inside"] or not m["hit"]:
                fails.append(f"{tag} with a reading open: {m['sign']} is not tappable (covered by {m['cover']})")
        m = next(m for m in page.evaluate(PROBE) if m["sign"] == "Aries")
        tap(page, m["x"], m["y"]); page.wait_for_timeout(1500)
        if page.evaluate("window.__chamber.scenes.horo.sign") != "Aries" or page.evaluate("window.__chamber.scenes.horo.state") == "reading":
            fails.append(f"{tag}: a medallion did not close the reading and choose its sign")
    except Exception as e:   # noqa: BLE001
        fails.append(f"{tag}: the reading did not open or close: {str(e).splitlines()[0]}")
    if errors:
        fails.append(f"{tag}: console errors {errors[:3]}")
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
                f = run(browser, base, vp, tier); fails += f
                print(f"{vp['width']}x{vp['height']} {tier}: {'ok' if not f else str(len(f)) + ' problems'}", flush=True)
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or "the dome: any sign can be chosen again, all 12 medallions stay on screen and tappable")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

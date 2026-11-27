"""The room shows nothing over a station at rest (room2.js makeHint), checked and photographed.

    python -m scripts.build_frontend
    python -m scripts.hints_check     # 360x780 FULL, LITE and reduced motion; shots of every station at rest and pressed in
                                      #   dist/motion/room2/hints/; exit code 1 on a failure

Per station: its glow is fully transparent at rest, has no border, outline, shadow or child element, takes no taps, and is
visible (soft glow) while the finger is down; no console errors.
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.pwrun import guard
from scripts.devserver import DIST, serve

OUT = DIST / "motion" / "room2" / "hints"
VP = {"width": 360, "height": 780}
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
PROBE = """(sid) => { const g = document.querySelector(`.r2-glow[data-k="${sid}"]`); if (!g) return null;
  const r = g.getBoundingClientRect(), cs = getComputedStyle(g);
  return { opacity: parseFloat(cs.opacity), pe: cs.pointerEvents, kids: g.querySelectorAll('*').length, border: cs.borderTopWidth, outline: cs.outlineStyle,
    shadow: cs.boxShadow, box: [r.x, r.y, r.width, r.height] }; }"""


def run(browser, base, mode):
    fails, errors = [], []
    kw = dict(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2)
    if mode == "reduced":
        kw["reduced_motion"] = "reduce"
    ctx = browser.new_context(**kw)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); localStorage.setItem('astro.r2Seen', '1'); } catch (e) {}")
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.goto(f"{base}&tier={'lite' if mode == 'lite' else 'full'}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    page.wait_for_timeout(2500)
    OUT.mkdir(parents=True, exist_ok=True)
    for sid in STATIONS:
        tag = f"{mode} {sid}"
        p = page.evaluate(f"({PROBE})('{sid}')")
        if not p:
            fails.append(f"{tag}: no hint"); continue
        if p["opacity"] != 0:
            fails.append(f"{tag}: {p['opacity']:.2f} opaque at rest (must be 0)")
        if p["pe"] != "none":
            fails.append(f"{tag}: the hint takes taps")
        if p["kids"] or p["border"] != "0px" or p["outline"] != "none" or p["shadow"] != "none":
            fails.append(f"{tag}: a shape on the glow {p}")
        x, y, w, h = p["box"]; pad = 24
        clip = {"x": max(0, x - pad), "y": max(0, y - pad), "width": min(VP["width"] - max(0, x - pad), w + 2 * pad), "height": min(VP["height"] - max(0, y - pad), h + 2 * pad)}
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / f"{sid}-{mode}-rest.png"), clip=clip)
        # the finger down on the object: stronger
        page.mouse.move(x + w / 2, y + h / 2); page.mouse.down(); page.wait_for_timeout(450)
        q = page.evaluate(f"({PROBE})('{sid}')")
        page.screenshot(path=str(OUT / f"{sid}-{mode}-pressed.png"), clip=clip)
        page.mouse.move(2, 2); page.mouse.up(); page.wait_for_timeout(500)
        if q and q["opacity"] < .5:
            fails.append(f"{tag}: pressed glow is only {q['opacity']:.2f}")
        page.wait_for_function("window.__chamber.state.room && !window.__chamber.state.scene", timeout=8000)
        print(f"{tag}: rest {p['opacity']:.2f}, pressed {q['opacity'] if q else None}", flush=True)
    if errors:
        fails.append(f"{mode}: console errors {errors[:3]}")
    ctx.close()
    return fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    fails = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for mode in ("full", "lite", "reduced"):
            fails += run(browser, base, mode)
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or "stations are clean at rest; a soft glow only under the finger")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    guard(main)

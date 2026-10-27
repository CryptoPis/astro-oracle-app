"""The room's station hints: each object its own magic (room2.js makeHint), checked and photographed.

    python -m scripts.build_frontend
    python -m scripts.hints_check     # 360x780 FULL, LITE and reduced motion; shots of every hint at rest and pressed in
                                      #   dist/motion/room2/hints/; exit code 1 on a failure

Per hint: 2-4 particles in FULL (none in LITE / reduced motion), at most 8 child elements, its box no larger than its object's
tap box, no flat fill on the outline (fill: none), at rest at most .3 opaque and brighter when the finger is down (.on),
pointer-events: none, no console errors. The cues' keyframes use transform and opacity only (tests/test_room2_stations.py).
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import DIST, serve

OUT = DIST / "motion" / "room2" / "hints"
VP = {"width": 360, "height": 780}
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
PROBE = """(sid) => { const g = document.querySelector(`.r2-glow[data-k="${sid}"]`); if (!g) return null;
  const r = g.getBoundingClientRect(), cs = getComputedStyle(g), rr = window.__chamber.roomView.living, h = rr.json.hotspots.find((x) => x.station === sid);
  const a = rr.toScreen(h.x, h.y), b = rr.toScreen(h.x + h.w, h.y + h.h);
  const edges = [...g.querySelectorAll('svg > *')].map((n) => getComputedStyle(n).fill);
  const pts = g.querySelectorAll('.pt'), shown = [...pts].filter((p) => getComputedStyle(p).display !== 'none').length;
  return { opacity: parseFloat(cs.opacity), pe: cs.pointerEvents, kids: g.querySelectorAll('*').length, pts: pts.length, shown, edges,
    area: r.width * r.height, tap: (b.x - a.x) * (b.y - a.y), box: [r.x, r.y, r.width, r.height], cls: g.className }; }"""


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
        if p["opacity"] > .31:
            fails.append(f"{tag}: {p['opacity']:.2f} opaque at rest (max .3)")
        if p["pe"] != "none":
            fails.append(f"{tag}: the hint takes taps")
        if any(f not in ("none", "rgba(0, 0, 0, 0)") for f in p["edges"]):
            fails.append(f"{tag}: a flat fill on the outline {p['edges']}")
        if p["kids"] > 8:
            fails.append(f"{tag}: {p['kids']} child elements (max 8)")
        if p["area"] > p["tap"] * 1.05:
            fails.append(f"{tag}: its box is larger than its object's tap box")
        if mode == "full" and not 2 <= p["shown"] <= 4:
            fails.append(f"{tag}: {p['shown']} particles (2-4)")
        if mode != "full" and p["shown"]:
            fails.append(f"{tag}: particles shown in {mode}")
        x, y, w, h = p["box"]; pad = 24
        clip = {"x": max(0, x - pad), "y": max(0, y - pad), "width": min(VP["width"] - max(0, x - pad), w + 2 * pad), "height": min(VP["height"] - max(0, y - pad), h + 2 * pad)}
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / f"{sid}-{mode}-rest.png"), clip=clip)
        # the finger down on the object: stronger
        page.mouse.move(x + w / 2, y + h / 2); page.mouse.down(); page.wait_for_timeout(450)
        q = page.evaluate(f"({PROBE})('{sid}')")
        page.screenshot(path=str(OUT / f"{sid}-{mode}-pressed.png"), clip=clip)
        page.mouse.move(2, 2); page.mouse.up(); page.wait_for_timeout(500)
        if q and q["opacity"] <= p["opacity"] + .3:
            fails.append(f"{tag}: pressed is {q['opacity']:.2f}, not stronger than rest {p['opacity']:.2f}")
        page.wait_for_function("window.__chamber.state.room && !window.__chamber.state.scene", timeout=8000)
        print(f"{tag}: rest {p['opacity']:.2f}, particles {p['shown']}, children {p['kids']}", flush=True)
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
    print("\n".join(fails) or "every station has its own hint: capped, no fill, no tap taken")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

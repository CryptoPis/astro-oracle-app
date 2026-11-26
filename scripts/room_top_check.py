"""The room's framing in Telegram full screen (dev tool, the demo build): how much blurred fill shows above and below
the painting, and whether every hotspot of the room stays whole on screen.

    python -m scripts.build_frontend
    python -m scripts.room_top_check before     # screenshots -> dist/audit/room-top/before-*.png
    python -m scripts.room_top_check after      # exit code 1 if a hotspot box leaves the screen

A stand-in Telegram.WebApp (the one of tg_insets_check: safeAreaInset top 24, contentSafeAreaInset top 48 or 90) at
360x716, 360x800, 393x852 and 412x915. Per size: px of fill above and below the painting, px of the painting cut at
each side, and each hotspot box's part outside the screen (in px). "Below" counts the room's floor (json floor, the
outpainted still under the painting) as painting: only the blurred fill past it is fill. Exit code 1 also when any fill
shows above or below, or when the corner icons (.r2-ui) cover a hotspot box (the raven under Telegram's header).
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import DIST, serve
from scripts.tg_insets_check import FAKE_TG, LS, SAFE, UA

SIZES = [(360, 716), (360, 800), (393, 852), (412, 915)]
CONTENT = [48, 90]

MEASURE = """() => {
  const lv = window.__chamber.roomView.living, J = lv.json, W = innerWidth, H = innerHeight;
  const a = lv.toScreen(0, 0), b = lv.toScreen(1, 1 + lv.ground), u = document.querySelector('.r2-ui').getBoundingClientRect();
  const spots = J.hotspots.map((h) => { const p = lv.toScreen(h.x, h.y), q = lv.toScreen(h.x + h.w, h.y + h.h);
    return { id: h.id, out: Math.max(0, -p.x, q.x - W, -p.y, q.y - H),
      ui: p.x < u.right && u.left < q.x && p.y < u.bottom && u.top < q.y }; });
  return { W, H, top: Math.max(0, a.y), bottom: Math.max(0, H - b.y), left: Math.max(0, -a.x), right: Math.max(0, b.x - W), artH: lv.toScreen(0, 1).y - a.y,
    ground: lv.ground, low: document.querySelector('.r2-ui').classList.contains('low'), ui: [u.left, u.top, u.right, u.bottom].map(Math.round), spots };
}"""


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "now"
    out = DIST / "audit" / "room-top"; out.mkdir(parents=True, exist_ok=True)
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1&tier=full"
    fails = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        try:
            for w, h in SIZES:
                for c in CONTENT:
                    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
                    ctx.add_init_script(LS); ctx.add_init_script(FAKE_TG % (SAFE, c))
                    page = ctx.new_page()
                    ctx.new_cdp_session(page).send("Emulation.setSafeAreaInsetsOverride", {"insets": {"top": SAFE, "bottom": 0, "left": 0, "right": 0}})
                    page.goto(base)
                    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
                    page.wait_for_function("Telegram.WebApp.isFullscreen && document.documentElement.dataset.tgback === '1'", timeout=5000)
                    page.wait_for_timeout(1800)
                    m = page.evaluate(MEASURE)
                    page.screenshot(path=str(out / f"{tag}-{w}x{h}-c{c}.png"))
                    cut = [f"{s['id']} {s['out']:.0f}px" for s in m["spots"] if s["out"] > 0.5]
                    under = [s["id"] for s in m["spots"] if s["ui"]]
                    print(f"{w}x{h} top {SAFE + c}: fill above {m['top']:.0f} below {m['bottom']:.0f}, sides cut {m['left']:.0f}/{m['right']:.0f}, art h {m['artH']:.0f}"
                          f", floor {m['ground']}, icons {'low' if m['low'] else 'top'} {m['ui']}"
                          + (f", OUT: {', '.join(cut)}" if cut else "") + (f", UNDER ICONS: {', '.join(under)}" if under else ""), flush=True)
                    fails += [f"{w}x{h} c{c}: {x}" for x in cut] + [f"{w}x{h} c{c}: {x} under the icons" for x in under]
                    fails += [f"{w}x{h} c{c}: fill {k} {m[k]:.0f}px" for k in ("top", "bottom") if m[k] > 0.5]
                    ctx.close()
        finally:
            browser.close(); httpd.shutdown()
    for f in fails:
        print("FAIL", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

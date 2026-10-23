"""Before/after screenshots of every station of Astro Room (dev tool, uses the demo build; local only).

    python -m scripts.build_frontend
    python -m scripts.station_shots --label before                  # -> dist/screens/phase2/before-<station>-{room,open}.png
    python -m scripts.station_shots --label after --only tarot sphere
    python -m scripts.station_shots --label after --services        # also the list of practices (the compass)
    python -m scripts.station_shots --label lite --tier lite          # the light version

Per station: the room turned toward it, then the station opened (its stage or its panel) after the painted scene and
the hero object have arrived. 390x844 at device pixel ratio 3, English, FULL tier at the automatic graphics level.
"""
import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import serve

ROOT = Path(__file__).resolve().parent.parent
RING = ["tarot", "sphere", "moon", "advisor", "dream", "num", "chart", "aura", "coffee", "gift"]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--services", action="store_true")
    ap.add_argument("--gfx", default=None)
    ap.add_argument("--tier", default="full", choices=("full", "lite"))
    ap.add_argument("--lang", default="en", choices=("ka", "en", "ru"))
    ap.add_argument("--dist", type=Path, default=ROOT / "dist")
    ap.add_argument("--out", type=Path, default=ROOT / "dist" / "screens" / "phase2")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    httpd = serve(args.dist)
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?tier={args.tier}" + (f"&gfx={args.gfx}" if args.gfx else "")
    names = [n for n in RING + ["horo"] if not args.only or n in args.only]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=3)
        ctx.add_init_script(f"try {{ localStorage.setItem('astro.lang', '{args.lang}'); localStorage.setItem('astro.chIntro', '1') }} catch (e) {{}}")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text and "404" not in m.text else None)
        page.goto(base)
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
        page.evaluate("""async () => { const e = window.__chamber.engine;
          if (e.texReady) await Promise.race([e.texReady, new Promise((r) => setTimeout(r, 20000))]); }""")
        page.wait_for_timeout(1500)
        for name in names:
            if name == "horo":
                page.evaluate("window.__chamber.up(true)")
            else:
                page.evaluate(f"window.__chamber.turn({RING.index(name)})")
            page.wait_for_timeout(2200)
            page.screenshot(path=str(args.out / f"{args.label}-{name}-room.png"))
            page.evaluate(f"window.__chamber.open('{name}')")
            # the painted scene (when the build has one) and the glide; then a moment for the crossfade
            page.evaluate("""async () => { const e = window.__chamber.engine;
              if (e.sceneReady) await Promise.race([e.sceneReady(), new Promise((r) => setTimeout(r, 8000))]); }""")
            page.wait_for_timeout(2600)
            page.screenshot(path=str(args.out / f"{args.label}-{name}-open.png"))
            page.evaluate("window.__chamber.close()")
            page.wait_for_timeout(1400)
            if name == "horo":
                page.evaluate("window.__chamber.up(false)")
                page.wait_for_timeout(900)
        if args.services:
            page.evaluate("document.getElementById('chCompassBtn').click()")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(args.out / f"{args.label}-services.png"))
        if errors:
            print("console errors:", errors[:6])
        ctx.close()
        browser.close()
    httpd.shutdown()
    print("saved", len(names), "stations to", args.out)


if __name__ == "__main__":
    main()

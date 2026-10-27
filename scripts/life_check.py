"""The held frames' "life" layer (living.js lifeBuild): caps, CSS-only, never a tap target, calm on LITE; screenshots for the owner.

    python -m scripts.build_frontend
    python -m scripts.life_check       # 360x780 FULL + LITE: every station held, shots in dist/motion/room2/life/; exit 1 on a failure

Per scene: at most 8 flames, 3 glows, 10 motes; every element pointer-events: none and animated by transform/opacity only
(no canvas added); FULL: alive once the video is done; LITE / reduced motion: calm (no animation, no motes, one flame glow).
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import DIST, serve
from scripts.room_flows import back

OUT = DIST / "motion" / "room2" / "life"
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
VP = {"width": 360, "height": 780}


def lv(sid):
    o = "window.__chamber.tarot2" if sid == "tarot" else "window.__chamber.sphere2" if sid == "sphere" else f"window.__chamber.scenes.{sid}"
    return f"(({o} || {{}}).living)"


COUNT = """(sid) => { const root = document.querySelector('.lv-life'); const all = [...document.querySelectorAll('.lv-life')];
  const L = all.filter((n) => n.getBoundingClientRect().width > 0).pop() || all.pop(); if (!L) return null;
  const q = (s) => L.querySelectorAll(s).length, cs = (n) => getComputedStyle(n);
  const kids = [...L.querySelectorAll('i')];
  return { flames: q('.lf'), glows: q('.lg'), motes: q('.lm'), mode: L.dataset.mode, on: L.classList.contains('on'), canvas: L.querySelectorAll('canvas').length,
    taps: kids.some((n) => cs(n).pointerEvents !== 'none') || cs(L).pointerEvents !== 'none',
    animated: kids.filter((n) => cs(n).animationName !== 'none').length, motesShown: kids.filter((n) => n.classList.contains('lm') && cs(n).display !== 'none').length }; }"""


def run(browser, base, tier):
    fails = []
    ctx = browser.new_context(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
    page = ctx.new_page(); errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    for sid in STATIONS:
        tag = f"{tier} {sid}"
        try:
            page.wait_for_function(f"{lv(sid)} && {lv(sid)}.json", timeout=30000)
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: its scene was not made"); continue
        page.evaluate(f"window.__chamber.roomView.tap('{sid}')")
        page.wait_for_timeout(2200)
        if tier == "full":
            try:
                page.wait_for_function(f"{lv(sid)}.ended", timeout=14000)
            except Exception:   # noqa: BLE001
                fails.append(f"{tag}: its video never ended")
        page.wait_for_timeout(1400)
        c = page.evaluate(f"({COUNT})('{sid}')")
        if c is None:
            fails.append(f"{tag}: no life layer")
        else:
            if c["flames"] > 8 or c["glows"] > 3 or c["motes"] > 10:
                fails.append(f"{tag}: over the caps {c}")
            if c["canvas"] or c["taps"]:
                fails.append(f"{tag}: a canvas or a tap-taking element {c}")
            if not c["on"]:
                fails.append(f"{tag}: the layer is not shown {c}")
            if tier == "full" and (c["mode"] != "alive" or not c["animated"]):
                fails.append(f"{tag}: FULL should be alive and animated {c}")
            if tier == "lite" and (c["mode"] != "calm" or c["animated"] or c["motesShown"]):
                fails.append(f"{tag}: LITE should be calm, still, no motes {c}")
        OUT.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(OUT / f"{sid}-{tier}.png"))
        for _ in range(3):
            if page.evaluate("window.__chamber.state.room && !window.__chamber.state.scene"):
                break
            back(page); page.wait_for_timeout(1200)
        print(f"{tag}: {c}", flush=True)
    if errors:
        fails.append(f"{tier}: console errors {errors[:3]}")
    ctx.close()
    return fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    fails = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for tier in ("full", "lite"):
            fails += run(browser, base, tier)
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or "the life layer: caps, calm LITE, no taps taken")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

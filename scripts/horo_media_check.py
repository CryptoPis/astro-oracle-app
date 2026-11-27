"""The star dome at a real phone's size (360x716, dpr 3, mobile, touch): is the PAINTED media (poster / video / last frame)
laid out on the same rect as .lv-art, the rect the 12 medallion hotspots are placed on?

    python -m scripts.build_frontend
    python -m scripts.horo_media_check     # FULL + LITE; shots + numbers in dist/motion/room2/horo/; exit 1 when a media
                                           #   rect differs from the art rect by more than 1 px, or a medallion is off its sign,
                                           #   or a sign's hotspot is not on a sign medallion (painted or re-carved), or is on a moon
"""
import json
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.pwrun import guard
from scripts.devserver import DIST, serve

OUT = DIST / "motion" / "room2" / "horo"
DUR = json.loads((DIST.parent / "static" / "chamber" / "room2" / "horo.json").read_text(encoding="utf-8"))["video"]["dur"]
# the ring's discs on the 720 x 1280 plate (px, measured on plate.webp): the six painted signs and the six moon phases
# left uncovered (the full moon under taurus is re-carved: horo.json `carved`, the medals.webp layer)
PAINTED = {"aries": (184, 507), "taurus": (165, 577), "sagittarius": (539, 700), "libra": (573, 637), "scorpio": (576, 561), "cancer": (549, 487)}
MOONS = [(205, 698), (252, 735), (307, 761), (366, 771), (423, 764), (476, 747)]
MOON_R = 18
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
PROBE = """() => { const host = document.querySelector('#chHoro2'), lv = host.querySelector('.lv'), art = lv.querySelector('.lv-art');
  const R = (n) => { const r = n.getBoundingClientRect(); return [+r.left.toFixed(1), +r.top.toFixed(1), +r.width.toFixed(1), +r.height.toFixed(1)]; };
  const cs = (n) => { const c = getComputedStyle(n); return { fit: c.objectFit, pos: c.objectPosition, tf: c.transform, op: c.opacity, disp: c.display, vis: c.visibility }; };
  const media = [...art.querySelectorAll('img, video, canvas')].map((n) => ({ tag: n.tagName, cls: n.className, src: (n.currentSrc || n.src || '').split('/').slice(-2).join('/').split('?')[0],
    nat: n.videoWidth ? [n.videoWidth, n.videoHeight] : n.naturalWidth ? [n.naturalWidth, n.naturalHeight] : [n.width, n.height], rect: R(n), ...cs(n) }));
  const outside = [...lv.children].filter((n) => n !== art).map((n) => ({ tag: n.tagName, cls: n.className, rect: R(n), ...cs(n) }));
  const J = window.__chamber.scenes.horo.living.json, a = art.getBoundingClientRect();
  const medals = [...host.querySelectorAll('.h2-medal')].filter((n) => !n.hidden).map((n) => { const r = n.getBoundingClientRect(), s = n.dataset.sign.toLowerCase(), p = J.signs[s];
    return { sign: n.dataset.sign, top: +r.top.toFixed(1), cx: +(r.x + r.width / 2).toFixed(1), cy: +(r.y + r.height / 2).toFixed(1),
      paintX: +(a.left + p[0] * a.width).toFixed(1), paintY: +(a.top + p[1] * a.height).toFixed(1) }; });
  const order = [...art.querySelector('.lv-g').children].map((n) => n.className.split(' ')[0] || n.tagName);   // the plate group, bottom to top
  return { inner: [innerWidth, innerHeight], dpr: devicePixelRatio, lv: R(lv), art: R(art), artTf: getComputedStyle(art).transform, media, outside, medals, order }; }"""


def shoot(browser, base, tier):
    ctx = browser.new_context(viewport={"width": 360, "height": 716}, screen={"width": 360, "height": 804}, device_scale_factor=3,
                              is_mobile=True, has_touch=True, user_agent=UA)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
    page = ctx.new_page()
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    page.evaluate("window.__chamber.stationScene('horo')")   # made on demand (only the likely stations are made while the room idles)
    page.wait_for_function("window.__chamber.scenes.horo && window.__chamber.scenes.horo.living.json", timeout=30000)
    page.evaluate("window.__chamber.roomView.tap('horo')")
    page.wait_for_function("window.__chamber.scenes.horo.state === 'period'", timeout=20000)
    page.wait_for_timeout(int(DUR * 1000) + 1500)   # the intro played once to its end: the held last frame / the idle tail is the scene
    shot = OUT / f"phone-360x716-dpr3-{tier}.png"
    page.screenshot(path=str(shot))
    g = page.evaluate(PROBE)
    ctx.close()
    return shot, g


def ring_fails(J):
    """Every sign's hotspot on a sign medallion (its painted disc, or the disc re-carved for it), one sign each, none on a moon."""
    W, H = J["size"]
    carved = {s: (c[0] * W, c[1] * H, c[2] * W) for s, c in J.get("carved", {}).items()}
    fails, seen = [], {}
    for s, (x, y) in J["signs"].items():
        px, py = x * W, y * H
        disc = PAINTED.get(s) or carved.get(s)
        if not disc:
            fails.append(f"{s}: no sign medallion (neither painted nor re-carved)")
            continue
        off = ((px - disc[0]) ** 2 + (py - disc[1]) ** 2) ** .5
        if off > 4:
            fails.append(f"{s}: hotspot ({px:.0f},{py:.0f}) is {off:.1f} px off its medallion ({disc[0]:.0f},{disc[1]:.0f})")
        for mx, my in MOONS:
            if ((px - mx) ** 2 + (py - my) ** 2) ** .5 < MOON_R + 4:
                fails.append(f"{s}: hotspot ({px:.0f},{py:.0f}) is on the moon at ({mx},{my})")
        seen.setdefault((round(disc[0]), round(disc[1])), []).append(s)
    fails += [f"{'/'.join(v)} share one medallion" for v in seen.values() if len(v) > 1]
    for s in carved:
        if s in PAINTED:
            fails.append(f"{s}: re-carved over a painted sign")
    if len(J["signs"]) != 12:
        fails.append(f"{len(J['signs'])} signs, not 12")
    return fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    J = json.loads((DIST.parent / "static" / "chamber" / "room2" / "horo.json").read_text(encoding="utf-8"))
    fails = ring_fails(J)
    print("ring:", "; ".join(fails) or f"12 signs on sign medallions ({len(PAINTED)} painted + {len(J.get('carved', {}))} re-carved), none on a moon")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for tier in ("full", "lite"):
            shot, g = shoot(browser, base, tier)
            (OUT / f"phone-360x716-dpr3-{tier}.json").write_text(json.dumps(g, indent=1), encoding="utf-8")
            print(f"{tier}: {shot}\n  inner {g['inner']} dpr {g['dpr']} lv {g['lv']} art {g['art']} artTransform {g['artTf']}")
            for m in g["media"]:
                same = all(abs(p - q) <= 1 for p, q in zip(m["rect"], g["art"]))
                print(f"  {m['tag']:6} {m['cls']:<22} {m['src']:<22} nat {m['nat']} rect {m['rect']} fit {m['fit']} tf {m['tf']} op {m['op']} {'== art' if same else 'DIFFERS'}")
                if not same and m["disp"] != "none" and m["cls"] not in ("lv-g",):
                    fails.append(f"{tier}: {m['cls']} {m['rect']} != art {g['art']}")
            for l in J["layers"]:   # the re-carved medallions: shown on this tier, on the art rect, over the painting
                m = next((m for m in g["media"] if m["src"].endswith(l["file"])), None)
                if not m or m["disp"] == "none" or m["vis"] == "hidden" or float(m["op"]) < .99 or m["nat"][0] < 2:
                    fails.append(f"{tier}: layer {l['file']} not shown ({m and (m['disp'], m['op'], m['nat'])})")
            o = g["order"]
            if "lv-layer" not in o or any(k in ("lv-base", "lv-last", "lv-plate") for k in o[o.index("lv-layer"):]):
                fails.append(f"{tier}: the medals layer is not above the poster / video / last frame: {o}")
            print("  plate group (bottom -> top):", " ".join(o))
            for m in g["outside"]:
                print(f"  (outside art) {m['tag']:6} {m['cls']:<14} rect {m['rect']} op {m['op']}")
            for m in g["medals"]:
                off = ((m["cx"] - m["paintX"]) ** 2 + (m["cy"] - m["paintY"]) ** 2) ** .5
                if off > 2:
                    fails.append(f"{tier}: {m['sign']} hotspot ({m['cx']},{m['cy']}) is {off:.1f} px off its painted sign ({m['paintX']},{m['paintY']})")
            print("  medallion tops:", ", ".join(f"{m['sign']} {m['top']}" for m in sorted(g["medals"], key=lambda m: m["top"])[:4]))
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or "media rect == art rect; every hotspot on its painted sign")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    guard(main)

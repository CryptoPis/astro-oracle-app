"""Every station's top as sharp as the room's (dev tool, the demo build): Telegram full screen, 3 phones.

    python -m scripts.build_frontend
    python -m scripts.station_top_check [--tag=before] [360 ...]    # exit code 1 on a failure; words pick phones

A stand-in Telegram (tg_insets_check: safe top 24, content top 48) in full screen, FULL tier. Each station opened from
the room, its intro over (the held frame), then:
- the painting starts at the screen's top (no band above it: that band was a mirrored copy of the art, blurred and
  darkened, `.lv-ext`), nothing wide and blurred over the top fifth (filter / backdrop-filter);
- the top shade (the vignette's top, behind Telegram's Back and menu) is light: alpha <= .45, gone by 90 px;
- reported, not judged: the top fifth's sharpness against the middle's (Laplacian variance of the screenshot), and how
  many source pixels the top layer has per device pixel at dpr 3 (< 1: upscaled, low-res: a 720 px held frame).
Screenshots: dist/audit/station-top/<tag>-<phone>-<station>.png
"""
import sys

import numpy as np
from PIL import Image

from scripts.chamber_check import STATIONS, flag
from scripts.devserver import DIST, serve
from scripts.pwrun import finish, parts
from scripts.tg_insets_check import FAKE_TG, LS, SAFE, UA
from scripts.video_once_check import PHONES, lv_expr

CONTENT = 48
OUT = DIST / "audit" / "station-top"
PROBE = """(sid) => { const c = window.__chamber, s = sid === 'tarot' ? c.tarot2 : sid === 'sphere' ? c.sphere2 : c.scenes[sid], lv = s.living, b = lv.box, H = innerHeight, W = innerWidth;
  const band = H * .2, blur = [];
  const shown = (n) => { for (let p = n; p && p !== document.body; p = p.parentElement) { const cs = getComputedStyle(p); if (p.hidden || cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < .05) return false; } return true; };
  for (const n of s.el.querySelectorAll('*')) {
    const cs = getComputedStyle(n), f = (cs.filter || '') + ' ' + (cs.backdropFilter || cs.webkitBackdropFilter || ''); if (!/blur/.test(f)) continue;
    const r = n.getBoundingClientRect(); if (r.width < W * .5 || r.top > band || r.bottom < 0 || !shown(n)) continue;
    if (n.classList.contains('lv-ext') && !(b.ay > .5)) continue;           // the extension: masked out where the art covers
    if ((n.classList.contains('lv-bg') || n.classList.contains('lv-lq')) && b.ay <= .5 && b.ax <= .5) continue;   // under the art
    blur.push(n.className + ' ' + f.trim()); }
  const vig = s.el.querySelector('.lv-vig'), g = vig ? (vig.style.background.match(/linear-gradient\\((?:to bottom, )?(.*?)\\), radial/) || [])[1] : null;
  let shade = null;
  if (g) { const stops = g.split(/,(?![^(]*\\))/).map((x) => x.trim()).map((x) => { const m = x.match(/rgba\\([^)]*,\\s*([\\d.]+)\\)\\s*([\\d.]+)px/); return m ? { a: +m[1], px: +m[2] } : null; }).filter(Boolean);
    const z = stops.find((x, i) => i > 0 && x.a === 0); shade = { a: stops.length ? stops[0].a : 0, px: z ? z.px : null }; }
  const vis = (n) => n && n.isConnected && n.classList.contains('on') && n.naturalWidth;
  const hd = s.el.querySelector('.lv-hd'), last = s.el.querySelector('.lv-last'), plate = s.el.querySelector('.lv-plate');
  const over = !!(lv.json.hd && lv.json.hd.over), top = vis(hd) && over ? hd : vis(last) ? last : vis(hd) ? hd : plate;
  return { ay: b.ay, ax: b.ax, aw: b.aw, ah: b.ah, blur, shade, ended: !!lv.ended, src: top ? top.className.replace(/\\s*on\\b/, '') + ' ' + top.naturalWidth : '',
    ppx3: top ? top.naturalWidth / (b.aw * 3) : 0 }; }"""


def sharp(path, h):
    """the top fifth's sharpness / the middle's (Laplacian variance of the screenshot's luminance)"""
    g = np.asarray(Image.open(path).convert("L"), dtype=np.float32)
    k = g.shape[0] / h   # device pixels per css pixel
    lap = (np.roll(g, 1, 0) + np.roll(g, -1, 0) + np.roll(g, 1, 1) + np.roll(g, -1, 1) - 4 * g)[2:-2, 2:-2]
    top = lap[int((SAFE + CONTENT) * k): int(h * .2 * k)].var(); mid = lap[int(h * .4 * k): int(h * .6 * k)].var()
    return top / mid if mid else 0


def run(browser, base, vp, tag):
    w, h = vp["width"], vp["height"]
    fails, rows = [], []
    ctx = browser.new_context(viewport=vp, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
    ctx.add_init_script(LS); ctx.add_init_script(FAKE_TG % (SAFE, CONTENT))
    page = ctx.new_page()
    ctx.new_cdp_session(page).send("Emulation.setSafeAreaInsetsOverride", {"insets": {"top": SAFE, "bottom": 0, "left": 0, "right": 0}})
    page.goto(base)
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    page.wait_for_function("Telegram.WebApp.isFullscreen && document.documentElement.dataset.tgback === '1'", timeout=5000)
    for sid in STATIONS:
        page.evaluate(f"window.__chamber.open('{sid}')")
        page.wait_for_function(f"window.__chamber.{flag(sid)} && !window.__chamber.state.room", timeout=20000)
        try:   # the intro over: the held frame
            page.wait_for_function(f"{lv_expr(sid)} && {lv_expr(sid)}.ended", timeout=12000)
        except Exception:   # noqa: BLE001
            pass
        page.wait_for_timeout(900)
        m = page.evaluate(PROBE, sid)
        shot = OUT / f"{tag}-{w}x{h}-{sid}.png"
        page.screenshot(path=str(shot))
        sh = m["shade"] or {"a": 0, "px": 0}
        s = sharp(shot, h)
        rows.append(f"  {w}x{h} {sid:8s} art top {m['ay']:6.1f}  shade {sh['a']:.2f}/{sh['px'] if sh['px'] is not None else '-'}px  sharp top/mid {s:4.2f}"
                    f"  top layer {m['src']} ({m['ppx3']:.2f} src px per device px at dpr 3){'' if m['ended'] else '  (intro not over)'}")
        if m["ay"] > .5:
            fails.append(f"{w}x{h} {sid}: a band of {m['ay']:.0f} px above the painting (the blurred, darkened extension)")
        for b in m["blur"]:
            fails.append(f"{w}x{h} {sid}: blurred over the top: {b}")
        if sh["a"] > .45 or sh["px"] is None or sh["px"] > 90:
            fails.append(f"{w}x{h} {sid}: top shade too dark or too tall: alpha {sh['a']}, to {sh['px']} px")
        for _ in range(4):
            if page.evaluate("window.__chamber.state.room"):
                break
            page.evaluate("window.__tgBack()"); page.wait_for_timeout(500)
        page.wait_for_function("window.__chamber.state.room", timeout=6000)
        page.wait_for_timeout(1300)
    print("\n".join(rows), flush=True)
    ctx.close()
    return fails


def main():
    tag = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--tag=")), "now")
    words = [a for a in sys.argv[1:] if not a.startswith("--")]
    OUT.mkdir(parents=True, exist_ok=True)
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1&tier=full"
    fails = parts(PHONES, lambda b, vp: run(b, base, vp, tag), name=lambda vp: f"{vp['width']}x{vp['height']}", words=words)
    finish(fails, "every station's top is as sharp as the room's: the painting from the screen's top, no blur, a light shade")


if __name__ == "__main__":
    main()

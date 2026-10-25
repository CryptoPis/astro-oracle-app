"""The guide raven (Medea's raven): six sprites cut from one painted sheet (build time only, never an app dependency).
    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.raven_assets            # sprites + manifest
    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.raven_assets --proof    # + composites on #0b0714 and on the room poster
The sheet (../art-reference/raven/raven_1_perched.png, override with ASTRO_ART; 1254 x 1254, flat magenta, 2 x 3 poses)
stays outside the repository. Outputs (static/chamber/guide/): raven-<pose>.webp (FULL, <= 256 px tall) and
raven-<pose>-lite.webp (LITE, half the size), and raven.json (the shared canvas, the feet anchor and each pose's own
box in the canvas, the numbers ghost.js carries).
How: the key is the magenta's strength t = min(R, B) - G (about 247 on the background, 0..60 on a violet-blue feather);
a pixel's alpha follows from t against the feather's own t, which is read from the nearest solid feather, so a feather
sheen is never mistaken for the key. Edge colours are replaced by the nearest solid colours (no pink fringe), the
tone is matched to the room (saturation -10 %, blacks kept, no glow). The six poses are told apart by connected
components; all share one scale, one canvas and one anchor: the feet (the same baseline for the standing poses).
"""
import json
import os
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SHEET = Path(os.environ.get("ASTRO_ART", ROOT.parent / "art-reference")) / "raven" / "raven_1_perched.png"
OUT = ROOT / "static" / "chamber" / "guide"
POSTER = ROOT / "static" / "chamber" / "room2" / "room3" / "plate.webp"
POSES = ["perched", "tilt", "half", "up", "down", "lean"]   # the sheet, row by row
FLIP = {"tilt"}                                             # faces left on the sheet; every pose faces right
FEET = {"up": (950, 832), "down": (325, 1182)}              # flight: where the tucked feet are (the lowest alpha is a wing or the tail)
KEY_T, FULL_H, LITE_H = 247.0, 256, 128
SAT = .9
BAND = 5.0   # px of the sheet: the rim of mixed (feather + key) pixels
HALO = 48.0  # px: out to here the key's pink still tints a thin feather tip; there the pink is capped to the solid feather's own
WEBP = dict(full=dict(quality=70, alpha_quality=80), lite=dict(quality=64, alpha_quality=74))


def alpha_and_colour(img):
    """alpha 0..1 and the clean (despilled) colour, both full size. img: BGR uint8."""
    c = img.astype(np.float32)
    t = np.minimum(c[..., 2], c[..., 0]) - c[..., 1]
    dist = cv2.distanceTransform((t < 170).astype(np.uint8), cv2.DIST_L2, 3)   # px from the key background
    core = ((dist > BAND) & (t < 80)).astype(np.float32)   # solid feather: clear of the rim, where the key is mixed in
    inflated = np.where(core[..., None] > 0, c, 0).astype(np.float32)   # known colours: the solid feather, then what was grown from it
    known = core.copy()
    for s in (2, 4, 8, 16, 32):   # the nearest solid colour, grown outward in widening steps
        w = cv2.GaussianBlur(known, (0, 0), s)
        col = cv2.GaussianBlur(inflated * known[..., None], (0, 0), s) / np.maximum(w, 1e-4)[..., None]
        fill = (known < .5) & (w > 1e-3)
        inflated[fill] = col[fill]
        known = np.maximum(known, fill.astype(np.float32))
    tf = np.clip(np.minimum(inflated[..., 2], inflated[..., 0]) - inflated[..., 1], 0, 120)
    a = np.clip((KEY_T - t) / (KEY_T - tf), 0, 1)
    a = np.where(a < .04, 0, a)
    out = np.where((dist > BAND)[..., None] & (t < 120)[..., None], c, inflated)   # the rim takes the solid feather's colour, never the mixed one
    over = np.where(dist < HALO, np.maximum(0, np.minimum(out[..., 2], out[..., 0]) - out[..., 1] - np.minimum(tf + 10, 30)), 0)   # pink beyond the feather's own + 10 (30 at most)
    out[..., 0] -= over; out[..., 2] -= over
    out[..., 2] = np.where(dist < HALO, np.minimum(out[..., 2], out[..., 0] + 12), out[..., 2])   # BGR: a rose tint (red over blue) is the key's, the sheen is violet-blue
    return a, out


def tone(rgb):
    """The room's light: saturation -10 %, the blacks (value) untouched, no glow."""
    hsv = cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[..., 1] *= SAT
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def split(a):
    """Six pose masks by connected components, found on the mask grown by 12 px: if two poses came within 25 px of each
    each other they would merge and the count would not be six, so six components is the 'they do not touch' check."""
    m = (a > .5).astype(np.uint8)
    joined = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
    big = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 20000]
    if len(big) != 6:
        sys.exit(f"expected 6 poses, found {len(big)} (areas {sorted(stats[1:, cv2.CC_STAT_AREA])[-8:]})")
    big.sort(key=lambda i: (round(stats[i, cv2.CC_STAT_TOP] / 400), stats[i, cv2.CC_STAT_LEFT] > 627))   # row, then column
    return [(lab == i) for i in big]


def main():
    proof = "--proof" in sys.argv
    sheet = cv2.imread(str(SHEET), cv2.IMREAD_COLOR)
    if sheet is None:
        sys.exit(f"the sheet is not at {SHEET}")
    a, bgr = alpha_and_colour(sheet)
    rgb = tone(bgr[..., ::-1])
    masks = split(a)
    parts = []   # per pose: its crop (RGBA float, premultiplied later), its feet anchor in the crop
    for name, mk in zip(POSES, masks):
        ys, xs = np.where(mk)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        al = np.where(mk, a, 0)[y0:y1, x0:x1]
        col = rgb[y0:y1, x0:x1].astype(np.float32)
        if name in FEET:
            ax, ay = FEET[name][0] - x0, FEET[name][1] - y0
        else:
            low = np.where(al > .5)
            band = low[0] > low[0].max() - 26
            ax, ay = int(np.median(low[1][band])), int(low[0].max()) + 1
        if name in FLIP:
            al, col, ax = al[:, ::-1], col[:, ::-1], al.shape[1] - ax
        parts.append((name, al, col, ax, ay))
    L = max(p[3] for p in parts); R = max(p[1].shape[1] - p[3] for p in parts)
    U = max(p[4] for p in parts); D = max(p[1].shape[0] - p[4] for p in parts)
    cw, ch = L + R, U + D
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("raven-*.webp"):
        f.unlink()
    man = {"poses": {}}
    total = {"full": 0, "lite": 0}
    for level, height in (("full", FULL_H), ("lite", LITE_H)):
        k = height / ch
        w, h = round(cw * k), round(ch * k)
        for name, al, col, ax, ay in parts:
            canvas = np.zeros((ch, cw, 4), np.float32)
            ox, oy = L - ax, U - ay
            canvas[oy:oy + al.shape[0], ox:ox + al.shape[1], :3] = col * al[..., None]   # premultiplied: no key colour creeps in when it is scaled
            canvas[oy:oy + al.shape[0], ox:ox + al.shape[1], 3] = al
            small = cv2.resize(canvas, (w, h), interpolation=cv2.INTER_AREA)
            sa = small[..., 3]
            srgb = np.clip(small[..., :3] / np.maximum(sa, 1e-3)[..., None], 0, 255)
            img = np.dstack([srgb, sa * 255]).astype(np.uint8)
            path = OUT / (f"raven-{name}.webp" if level == "full" else f"raven-{name}-lite.webp")
            Image.fromarray(img, "RGBA").save(path, "WEBP", method=6, exact=False, **WEBP[level])
            total[level] += path.stat().st_size
            if level == "full":
                ys, xs = np.where(sa > .08)
                man["poses"][name] = {"box": [round(xs.min() / w, 4), round(ys.min() / h, 4), round((xs.max() + 1) / w, 4), round((ys.max() + 1) / h, 4)]}
        if level == "full":
            man.update(canvas=[w, h], anchor=[round(L / cw, 4), round(U / ch, 4)])
    man["perched_w"] = round((man["poses"]["perched"]["box"][2] - man["poses"]["perched"]["box"][0]), 4)   # the perched raven's width, as a fraction of the canvas
    (OUT / "raven.json").write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    print(f"canvas {cw}x{ch} (sheet px) -> FULL {man['canvas']} ; anchor {man['anchor']} ; perched is {man['perched_w']:.3f} of the canvas wide")
    print(f"FULL {total['full'] / 1024:.1f} KB, LITE {total['lite'] / 1024:.1f} KB, together {(total['full'] + total['lite']) / 1024:.1f} KB")
    if proof:
        make_proof()


def make_proof():
    """Each sprite over #0b0714 and over the room poster, 3x on the poster's brightest edge-rich part, for the eye."""
    proof = ROOT / "dist" / "motion" / "raven"
    proof.mkdir(parents=True, exist_ok=True)
    tiles = {"flat": Image.new("RGB", (1, 1), (11, 7, 20)), "poster": Image.open(POSTER).convert("RGB")}
    for bg, base in tiles.items():
        sheet = None
        for i, name in enumerate(POSES):
            s = Image.open(OUT / f"raven-{name}.webp").convert("RGBA")
            if sheet is None:
                sheet = Image.new("RGB", (s.width * 3, s.height * 2))
                b = base.resize(sheet.size) if base.size != (1, 1) else Image.new("RGB", sheet.size, base.getpixel((0, 0)))
                sheet.paste(b)
            sheet.paste(s, ((i % 3) * s.width, (i // 3) * s.height), s)
        sheet.save(proof / f"proof-{bg}.png")
    print("proofs in", proof)


if __name__ == "__main__":
    main()

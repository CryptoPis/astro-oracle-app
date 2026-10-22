"""Builds Astro Room's painted station scenes (static/chamber/scene/*.webp + scenes.json) from the art references.

    python -m scripts.scene_assets --art D:/AST/art-reference            # every plate
    python -m scripts.scene_assets --art D:/AST/art-reference --only tarot

The originals never enter the repository: this writes portrait plates (aspect 0.6, the phone's frame with room to spare)
at two sizes, 1536 px tall for High and 1024 px for Medium, as WebP. Per plate:
- crop: the part of the painting the phone shows; a painting wider than the frame is extended above and below with its
  own edge rows, mirrored, more and more blurred and darkened into the room's night (#0b0710), so the frame fills;
- erase: where a real 3D object takes the painted one's place, the painted one is removed (a smooth fill from its
  surroundings, darkened): what is left reads as the 3D object's soft contact shadow, never as a double;
- light: how much candlelight falls on each part of the plate (the flames found by brightness and warmth, spread out),
  a tiny grey image inside scenes.json, which the room's shader uses to flicker the light on nearby surfaces (kept out
  of the plate's alpha: Safari premultiplies decoded images and lossy WebP drops the colour under transparent pixels).
scenes.json gives each plate's files and sizes, and where its hero object sits (anchor, plate UV) and how big it is
(size, a fraction of the plate's height): the room fits its 3D object and camera to that.
"""
import argparse
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "chamber" / "scene"
PREFIX = "ChatGPT Image Oct 21, 2026, "
ASPECT = 0.6                 # plate width / height
HEIGHTS = {"high": 1536, "medium": 1024}
NIGHT = np.array([11, 7, 16], np.float32) / 255

# Coordinates are UV of the original painting (0..1, y down). crop: [x0, y0, x1, y1]; erase: polygons; anchor: the hero's
# centre; size: the hero's painted extent as a fraction of the ORIGINAL painting's height (converted to the plate below).
PLATES = {
    "tarot": {"src": "03_34_26 PM.png", "crop": [0.08, 0, 0.80, 1], "top": 0.42,
              "erase": [[(0.262, 0.458), (0.458, 0.427), (0.628, 0.625), (0.628, 0.70), (0.446, 0.785), (0.262, 0.568)]],
              "anchor": (0.445, 0.61), "size": 0.52},
    # the painted ball stays (the 3D glass is a living layer over it); size = its diameter
    "sphere": {"src": "03_38_02 PM.png", "crop": [0.12, 0, 0.88, 1], "top": 0.45, "anchor": (0.498, 0.405), "size": 0.63},
    # no 3D object: the room's shader shades tonight's real phase on the painted moon (moon: centre x, y, diameter / H)
    "moon": {"src": "03_33_18 PM.png", "crop": [0.12, 0, 0.88, 1], "top": 0.3, "anchor": (0.505, 0.42), "size": 0.5,
             "moon": (0.653, 0.255, 0.24)},
    # paintings alone (no 3D object): the anchor only places the plate
    "advisor": {"src": "03_57_39 PM.png", "crop": [0.1, 0, 1.0, 1], "anchor": (0.6, 0.42), "size": 0.5},
    "dream": {"src": "03_52_57 PM.png", "crop": [0.05, 0, 0.95, 1], "anchor": (0.5, 0.45), "size": 0.3},
    "chart": {"src": "03_56_13 PM.png", "crop": [0.05, 0, 0.95, 1], "anchor": (0.48, 0.52), "size": 0.3},
    # the aura mirror: its glass (corners TL, TR, BR, BL) gets the living aura and the candles' reflections in the shader
    "aura": {"src": "03_52_05 PM.png", "crop": [0.15, 0, 1.0, 1], "q": 74, "anchor": (0.59, 0.47), "size": 0.7,
             "glass": [(0.468, 0.152), (0.788, 0.132), (0.738, 0.818), (0.388, 0.808)]},
    # the astrolabe: the painted armillary stays; 3D rings orbit just outside it (size = their diameter)
    "num": {"src": "03_54_54 PM.png", "crop": [0.05, 0, 0.95, 1], "anchor": (0.505, 0.32), "size": 0.47},
    # the coffee cup turned over on its saucer stays painted; the stage brings the real cup
    "coffee": {"src": "03_51_16 PM.png", "crop": [0.04, 0, 0.94, 1], "anchor": (0.53, 0.55), "size": 0.4},
    # the painted chest, open and glowing, stays; the stage brings a real CC0 chest to open
    "gift": {"src": "03_39_05 PM.png", "crop": [0.04, 0, 0.88, 1], "top": 0.5, "anchor": (0.46, 0.5), "size": 0.66},
    # the star dome, seen straight up: the room's own camera looks up at it, the zodiac wheel and the labels over it
    "horo": {"src": "03_39_51 PM.png", "crop": [0.17, 0, 0.83, 1], "top": 0.5, "anchor": (0.5, 0.5), "size": 0.9},
}


def load(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), np.float32) / 255


def blur(x: np.ndarray, r: float) -> np.ndarray:
    """Gaussian blur of an HxW or HxWxC array (PIL, per channel, 8-bit is plenty for these uses)."""
    if r <= 0.3:
        return x
    from PIL import ImageFilter
    chans = x[..., None] if x.ndim == 2 else x
    out = [np.asarray(Image.fromarray((np.clip(chans[..., i], 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255
           for i in range(chans.shape[2])]
    o = np.stack(out, -1)
    return o[..., 0] if x.ndim == 2 else o


def push_pull(img: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Fills unknown pixels smoothly from the known ones (mask-weighted pyramid down, then back up)."""
    levels = [(img * known[..., None], known)]
    while min(levels[-1][1].shape) > 4:
        c, m = levels[-1]
        h, w = (m.shape[0] // 2) * 2, (m.shape[1] // 2) * 2
        c, m = c[:h, :w], m[:h, :w]
        c2 = c.reshape(h // 2, 2, w // 2, 2, 3).sum((1, 3))
        m2 = m.reshape(h // 2, 2, w // 2, 2).sum((1, 3))
        levels.append((c2, m2))
    est = levels[-1][0] / np.maximum(levels[-1][1], 1e-6)[..., None]
    for c, m in reversed(levels[:-1]):
        up = np.repeat(np.repeat(est, 2, 0), 2, 1)
        up = np.pad(up, ((0, c.shape[0] - up.shape[0]), (0, c.shape[1] - up.shape[1]), (0, 0)), mode="edge")
        up = blur(up, 1.2)
        avg = c / np.maximum(m, 1e-6)[..., None]
        w = np.clip(m, 0, 1)[..., None]
        est = avg * w + up * (1 - w)
    return est


def erase(a: np.ndarray, polys, dark: float = 0.5) -> np.ndarray:
    h, w = a.shape[:2]
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    for p in polys:
        d.polygon([(x * w, y * h) for x, y in p], fill=255)
    hard = np.asarray(m, np.float32) / 255
    grow = blur(hard, w * 0.006) > 0.02                       # a little wider than the painted edge
    filled = push_pull(a, (~grow).astype(np.float32))
    soft = blur(grow.astype(np.float32), w * 0.008)           # feathered edge
    shade = 1 - dark * blur(grow.astype(np.float32), w * 0.02)  # the contact shadow, wider and softer
    out = a * (1 - soft[..., None]) + filled * soft[..., None]
    return out * shade[..., None]


def extend(a: np.ndarray, top: int, bottom: int) -> np.ndarray:
    """Adds rows above and below: the edge rows mirrored, more blurred and darker the further out."""
    h, w = a.shape[:2]
    parts = []
    for n, edge in ((top, "top"), (bottom, "bottom")):
        if n <= 0:
            parts.append(None)
            continue
        src = a[:n][::-1] if edge == "top" else a[h - n:][::-1]
        if src.shape[0] < n:   # a short painting: repeat the mirror
            src = np.concatenate([src, src[::-1]] * (n // max(1, src.shape[0]) + 1))[:n]
        rows = np.empty_like(src)
        bands = 8
        for b in range(bands):
            r0, r1 = b * n // bands, (b + 1) * n // bands
            rows[r0:r1] = blur(src, 2 + b * w * 0.006)[r0:r1]
        t = (np.arange(n, dtype=np.float32) + 0.5) / n
        fade = (t ** 0.5)[:, None, None]
        ext = rows * (1 - fade) * 0.7 + NIGHT * fade
        if edge == "top":
            ext = ext[::-1]
        parts.append(ext)
    out = np.concatenate([p for p in (parts[0], a, parts[1]) if p is not None], 0)
    # the seams: the painting's sharp edge row meets an already blurred mirror; a band either side is eased into a blur
    soft = blur(out, 5)
    y = np.arange(out.shape[0], dtype=np.float32)
    wgt = np.zeros_like(y)
    for at in ((top,) if top > 0 else ()) + ((top + h,) if bottom > 0 else ()):
        wgt = np.maximum(wgt, np.exp(-((y - at) / (w * 0.03)) ** 2))
    return out * (1 - wgt[:, None, None]) + soft * wgt[:, None, None]


def light_mask(a: np.ndarray) -> np.ndarray:
    """Where candlelight falls: the flames (bright and warm) spread out, 0..1."""
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    flame = (lum > 0.78) & (a[..., 0] > a[..., 2] * 1.25)
    f = flame.astype(np.float32)
    w = a.shape[1]
    near = blur(f, w * 0.03)
    far = blur(f, w * 0.09)
    m = near / max(near.max(), 1e-6) * 0.6 + far / max(far.max(), 1e-6) * 0.7
    return np.clip(m, 0, 1) ** 0.8


def build(name: str, cfg: dict, art: Path) -> dict:
    a = load(art / (PREFIX + cfg["src"]))
    H0, W0 = a.shape[:2]
    lite = None
    if cfg.get("erase"):   # the light version has no 3D object: it gets the painting whole (Medium size)
        lite = build(name + "-whole", {**cfg, "erase": None}, art)["files"]["medium"]
        a = erase(a, cfg["erase"], cfg.get("dark", 0.5))
    x0, y0, x1, y1 = cfg["crop"]
    px0, py0, px1, py1 = int(x0 * W0), int(y0 * H0), int(x1 * W0), int(y1 * H0)
    a = a[py0:py1, px0:px1]
    h, w = a.shape[:2]
    need = int(round(w / ASPECT))
    if need > h:   # extend: `top` is the share of the extra rows that go above
        extra = need - h
        top = int(extra * cfg.get("top", 0.5))
        a = extend(a, top, extra - top)
    else:          # crop the height around the anchor
        top = -int(np.clip(cfg["anchor"][1] * H0 - py0 - need * cfg.get("fy", 0.55), 0, h - need))
        a = a[-top:-top + need]
    ph, pw = a.shape[:2]
    ax = (cfg["anchor"][0] * W0 - px0) / pw
    ay = (cfg["anchor"][1] * H0 - py0 + top) / ph
    size = cfg["size"] * H0 / ph
    light = Image.fromarray((light_mask(a) * 255 + 0.5).astype(np.uint8), "L").resize((60, 100), Image.LANCZOS)
    buf = io.BytesIO(); light.save(buf, "PNG", optimize=True)
    img = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    files = {}
    for level, H in HEIGHTS.items():
        W = int(round(H * ASPECT))
        out = img.resize((W, H), Image.LANCZOS) if (W, H) != img.size else img
        fn = f"{name}-{H}.webp"
        out.save(OUT / fn, "WEBP", quality=cfg.get("q", 80), method=6)
        files[level] = {"path": fn, "w": W, "h": H, "bytes": (OUT / fn).stat().st_size}
    extra = {}
    if cfg.get("moon"):   # the painted moon's disc on the plate: centre (UV) and radius (a fraction of the plate's height)
        mx, my, md = cfg["moon"]
        extra["moon"] = [round((mx * W0 - px0) / pw, 4), round((my * H0 - py0 + top) / ph, 4), round(md * H0 / 2 / ph, 4)]
    if cfg.get("glass"):   # a painted glass: its corners on the plate (UV)
        extra["glass"] = [[round((x * W0 - px0) / pw, 4), round((y * H0 - py0 + top) / ph, 4)] for x, y in cfg["glass"]]
    if lite:
        files["lite"] = lite
        (OUT / f"{name}-whole-{HEIGHTS['high']}.webp").unlink(missing_ok=True)   # only the Medium size of the whole painting is kept
    return {**extra, "files": files, "anchor": [round(ax, 4), round(ay, 4)], "size": round(size, 4), "src_px": [pw, ph],
            "light": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--art", type=Path, required=True)
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    mf_path = OUT / "scenes.json"
    manifest = json.loads(mf_path.read_text("utf-8")) if mf_path.exists() else {}
    manifest["note"] = "Built by scripts/scene_assets.py from the project's own art references (runtime copies only). No text in any image."
    plates = manifest.setdefault("plates", {})
    for name, cfg in PLATES.items():
        if args.only and name not in args.only:
            continue
        plates[name] = build(name, cfg, args.art)
        f = plates[name]["files"]
        print(f"{name}: src {plates[name]['src_px']}, anchor {plates[name]['anchor']}, size {plates[name]['size']},"
              f" high {f['high']['bytes'] // 1024} KB, medium {f['medium']['bytes'] // 1024} KB")
    manifest["plates"] = dict(sorted(plates.items()))
    mf_path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", "utf-8")


if __name__ == "__main__":
    main()

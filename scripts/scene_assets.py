"""Builds Astro Room's painted station scenes (static/chamber/scene/*.webp + scenes.json) from the art references.

    python -m scripts.scene_assets --art D:/AST/art-reference            # every plate
    python -m scripts.scene_assets --art D:/AST/art-reference --only tarot

The originals never enter the repository: this writes portrait plates (aspect 0.6, the phone's frame with room to spare)
as WebP at the painting's own resolution, never upscaled: High is the crop's own height (at most 1920 px), Medium 1024 px.
Per plate:
- crop: the part of the painting the phone shows. A painting wider than the frame needs rows above and below: `fill`
  "night" (the default) keeps every painted pixel sharp and lets the edge fade into the room's night (#0b0710) over a
  short band; "mirror" (the sphere, the window, the dome) extends with its own edge rows mirrored, blurred and darkened;
- the painting itself is the object: nothing is erased, no 3D object stands in front of it;
- light: how much candlelight falls on each part of the plate (the flames found by brightness and warmth, spread out),
  a tiny grey image inside scenes.json, which the room's shader uses to flicker the light on nearby surfaces (kept out
  of the plate's alpha: Safari premultiplies decoded images and lossy WebP drops the colour under transparent pixels).
- life: one small lossless WebP per plate (<name>-life.webp), three tiles side by side, each the plate at 162 x 270 (32 levels):
  tile 0 = depth (R, 0 far .. 1 near; Depth Anything V2 when installed, see depth_model.py), flames (G), gilt (B);
  tile 1 = water (R), stars (G: only small bright points twinkle), smoke (B); tile 2 = nebula (R), velvet (G), the sky's whole zone (B). The living painting
  shader (static/chamber/scenes.js) reads it for the parallax and for what moves where. Flames, gilt and velvet are
  found from the colours; water, sky, smoke and nebula are drawn by hand below (`regions`, original painting UV);
- rays: where the strongest light sits on the plate (UV), the origin of the soft light rays;
- video: optional short loops per station (static/chamber/video/<name>-<state>.webm + .mp4, see docs/ASSET_REQUESTS.md),
  listed when present; the room plays them over the plate, never on Data Saver or 2G.
scenes.json gives each plate's files and sizes, and where its object sits (anchor, plate UV) and how big it is (size, a
fraction of the plate's height): the room fits its camera to that.

    python -m scripts.scene_assets --art D:/AST/art-reference --kit dist/asset-kit   # also the first frames for videos
"""
import argparse
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from scripts import depth_model

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "chamber" / "scene"
PREFIX = "ChatGPT Image Oct 21, 2026, "
ASPECT = 0.6                 # plate width / height
HEIGHTS = {"high": 1920, "medium": 1024}   # the most each level gets; never more than the painting's own pixels
LIFE = (162, 270)                            # one tile of the life atlas (w, h)
LEVELS = 32                                  # its values in 32 steps: plenty for masks and a gentle parallax, half the bytes
VIDEO = ROOT / "static" / "chamber" / "video"
STATES = ("idle", "action", "after")         # a loop at rest, the clip of the gesture, the loop after it
NIGHT = np.array([11, 7, 16], np.float32) / 255

# Coordinates are UV of the original painting (0..1, y down). crop: [x0, y0, x1, y1]; erase: polygons; anchor: the hero's
# centre; size: the hero's painted extent as a fraction of the ORIGINAL painting's height (converted to the plate below).
PLATES = {
    # the painted deck is the deck: the cards of the stage are laid over it (HTML), nothing erased
    "tarot": {"src": "03_34_26 PM.png", "crop": [0.215, 0, 0.675, 1], "top": 0.5, "anchor": (0.445, 0.61), "size": 0.52,
              "regions": {"velvet": [("rect", 0, 0.52, 1, 1)]}},
    # the painted ball stays (the 3D glass is a living layer over it); size = its diameter
    "sphere": {"src": "03_38_02 PM.png", "crop": [0.12, 0, 0.88, 1], "top": 0.45, "fill": "mirror", "anchor": (0.498, 0.405), "size": 0.63,
               "regions": {"nebula": [("ellipse", 0.498, 0.405, 0.19, 0.29)], "water": [("rect", 0, 0.87, 1, 1)],
                           "sky": [("ellipse", 0.9, 0.07, 0.07, 0.1)]}},
    # no 3D object: the room's shader shades tonight's real phase on the painted moon (moon: centre x, y, diameter / H)
    "moon": {"src": "03_33_18 PM.png", "crop": [0.12, 0, 0.88, 1], "top": 0.3, "fill": "mirror", "anchor": (0.505, 0.42), "size": 0.5,
             "moon": (0.653, 0.255, 0.24),
             "regions": {"sky": [("rect", 0.33, 0.06, 0.76, 0.74)], "water": [("rect", 0.22, 0.78, 0.97, 0.95)],
                         "velvet": [("rect", 0, 0, 0.23, 1), ("rect", 0.84, 0, 1, 1)]}},
    # paintings alone (no 3D object): the anchor only places the plate
    "advisor": {"src": "03_57_39 PM.png", "crop": [0.1, 0, 1.0, 1], "anchor": (0.6, 0.42), "size": 0.5,
                "regions": {"smoke": [("ellipse", 0.9, 0.12, 0.12, 0.14), ("ellipse", 0.6, 0.05, 0.1, 0.07)]}},
    "dream": {"src": "03_52_57 PM.png", "crop": [0.05, 0, 0.95, 1], "anchor": (0.5, 0.45), "size": 0.3,
              "regions": {"velvet": [("rect", 0, 0.7, 1, 1)], "sky": [("rect", 0.74, 0, 1, 0.3)], "smoke": [("ellipse", 0.5, 0.33, 0.3, 0.06)]}},
    "chart": {"src": "03_56_13 PM.png", "crop": [0.05, 0, 0.95, 1], "anchor": (0.48, 0.52), "size": 0.3,
              "regions": {"velvet": [("rect", 0, 0.64, 1, 1)], "sky": [("rect", 0.64, 0, 1, 0.36)]}},
    # the aura mirror: its glass (corners TL, TR, BR, BL) gets the living aura and the candles' reflections in the shader
    "aura": {"src": "03_52_05 PM.png", "crop": [0.15, 0, 1.0, 1], "q": 74, "anchor": (0.59, 0.47), "size": 0.7,
             "glass": [(0.468, 0.152), (0.788, 0.132), (0.738, 0.818), (0.388, 0.808)],
             "regions": {"velvet": [("rect", 0, 0.88, 1, 1)], "sky": [("rect", 0, 0, 0.22, 0.36)]}},
    # the astrolabe: the painted armillary is the object (its gilt glints, its sphere's light pulses)
    "num": {"src": "03_54_54 PM.png", "crop": [0.05, 0, 0.95, 1], "anchor": (0.505, 0.32), "size": 0.47,
            "regions": {"sky": [("rect", 0, 0.08, 0.26, 0.56)], "nebula": [("ellipse", 0.505, 0.32, 0.07, 0.05)]}},
    # the coffee cup turned over on its saucer: the grounds swirl in the shader (or a video), no 3D cup
    "coffee": {"src": "03_51_16 PM.png", "crop": [0.04, 0, 0.94, 1], "anchor": (0.53, 0.55), "size": 0.4,
               "regions": {"velvet": [("rect", 0, 0.62, 1, 1)], "smoke": [("ellipse", 0.53, 0.3, 0.2, 0.1)]}},
    # the painted chest is the chest: its glow blooms when it opens (or a video, or a painted "open" frame)
    "gift": {"src": "03_39_05 PM.png", "crop": [0.21, 0, 0.71, 1], "top": 0.5, "anchor": (0.46, 0.5), "size": 0.66,
             "regions": {"water": [("rect", 0, 0.8, 1, 1)]}},
    # the star dome, seen straight up: the room's own camera looks up at it, the zodiac wheel and the labels over it
    "horo": {"src": "03_39_51 PM.png", "crop": [0.17, 0, 0.83, 1], "top": 0.5, "fill": "mirror", "anchor": (0.5, 0.5), "size": 0.9,
             "regions": {"sky": [("ellipse", 0.5, 0.5, 0.3, 0.44)]}},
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


def night_fill(a: np.ndarray, top: int, bottom: int) -> np.ndarray:
    """Adds rows of the room's night above and below; the painting stays sharp, only its last rows fade into the night."""
    h, w = a.shape[:2]
    out = np.concatenate([np.broadcast_to(NIGHT, (top, w, 3)), a, np.broadcast_to(NIGHT, (bottom, w, 3))], 0).copy()
    band = max(8, int(h * 0.07))
    t = (np.arange(band, dtype=np.float32) + 0.5) / band
    ease = (t * t * (3 - 2 * t))[:, None, None]
    if top > 0:
        out[top:top + band] = NIGHT + (out[top:top + band] - NIGHT) * ease
    if bottom > 0:
        out[top + h - band:top + h] = NIGHT + (out[top + h - band:top + h] - NIGHT) * ease[::-1]
    return out


def shapes(cfg_regions, key: str, W0: int, H0: int) -> np.ndarray:
    """A hand-drawn region (original painting UV) as a soft 0..1 mask of the whole painting."""
    m = Image.new("L", (W0, H0), 0)
    d = ImageDraw.Draw(m)
    for sh in (cfg_regions or {}).get(key, []):
        if sh[0] == "rect":
            d.rectangle([sh[1] * W0, sh[2] * H0, sh[3] * W0, sh[4] * H0], fill=255)
        elif sh[0] == "ellipse":
            cx, cy, rx, ry = sh[1] * W0, sh[2] * H0, sh[3] * W0, sh[4] * H0
            d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
        elif sh[0] == "poly":
            d.polygon([(x * W0, y * H0) for x, y in sh[1]], fill=255)
    return blur(np.asarray(m, np.float32) / 255, W0 * 0.01)


def flames(a: np.ndarray) -> np.ndarray:
    """The flames: bright, warm AND much brighter than their surroundings (a lit page or a candle's wax is bright and
    warm too, but it is a large bright area: it is not a light source and must never glow or spark), 0/1."""
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    w = a.shape[1]
    around = blur(lum, w * 0.05)
    return ((lum > 0.8) & (a[..., 0] > a[..., 2] * 1.3) & (lum - around > 0.2)).astype(np.float32)


def stars(a: np.ndarray, region: np.ndarray) -> np.ndarray:
    """The sky's twinkling points: small bright dots above their neighbourhood, inside the sky region; a big bright disc
    (the moon) and lit panes are not stars and stay still."""
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    w = a.shape[1]
    peak = np.clip((lum - blur(lum, w * 0.004) - 0.04) / 0.12, 0, 1) * (lum > 0.35)
    big = blur((lum > 0.55).astype(np.float32), w * 0.012) > 0.45        # a wide bright area: the moon, a lit cloud
    return np.clip(blur(peak * ~big, w * 0.0015) * 1.6, 0, 1) * region


def colour_masks(a: np.ndarray) -> dict:
    """Flames (bright, warm cores of light), gilt (warm, saturated, mid-bright) and velvet (deep purple) from the colours."""
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    sat = a.max(-1) - a.min(-1)
    w = a.shape[1]
    flame = np.clip(blur(flames(a), w * 0.004) * 2.2, 0, 1)
    sm = lambda x, e0, e1: np.clip((x - e0) / (e1 - e0), 0, 1)
    gold = sm(lum, 0.22, 0.5) * sm(sat, 0.16, 0.36) * (g < r * 1.02) * (b * 1.35 < g) * (1 - flame) * (1 - sm(lum, 0.62, 0.8))   # not the bright pages
    velvet = sm(b - g, 0.02, 0.1) * sm(r - g, -0.02, 0.06) * (1 - sm(lum, 0.3, 0.5))
    return {"flame": flame, "gold": np.clip(blur(gold, w * 0.003) * 1.2, 0, 1), "velvet": np.clip(blur(velvet, w * 0.006) * 1.4, 0, 1)}


def life_atlas(plate: np.ndarray, layers: dict) -> Image.Image:
    """The three tiles side by side (see the module's doc)."""
    tw, th = LIFE
    small = lambda x: np.asarray(Image.fromarray((np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8), "L").resize((tw, th), Image.LANCZOS))
    tiles = [
        np.stack([small(layers["depth"]), small(layers["flame"]), small(layers["gold"])], -1),
        np.stack([small(layers["water"]), small(layers["sky"]), small(layers["smoke"])], -1),
        np.stack([small(layers["nebula"]), small(layers["velvet"]), small(layers["skyzone"])], -1),
    ]
    x = np.concatenate(tiles, 1).astype(np.float32)
    x = np.round(x / 255 * (LEVELS - 1)) * (255 / (LEVELS - 1))
    return Image.fromarray(np.clip(x + 0.5, 0, 255).astype(np.uint8), "RGB")


def rays_origin(light: np.ndarray):
    """The strongest light on the plate (UV), where the soft rays come from; None in a plate without flames."""
    if light.max() < 0.3:
        return None
    y, x = np.unravel_index(int(np.argmax(blur(light, light.shape[1] * 0.04))), light.shape)
    return [round(x / light.shape[1], 4), round(y / light.shape[0], 4)]


def videos(name: str) -> dict:
    """The station's optional loops in static/chamber/video/: {state: {webm, mp4, bytes}} for the states present."""
    out = {}
    for st in STATES:
        webm, mp4 = VIDEO / f"{name}-{st}.webm", VIDEO / f"{name}-{st}.mp4"
        if webm.exists() or mp4.exists():
            out[st] = {k: f.name for k, f in (("webm", webm), ("mp4", mp4)) if f.exists()}
            out[st]["bytes"] = max(f.stat().st_size for f in (webm, mp4) if f.exists())
    still = VIDEO / f"{name}-open.webp"   # a painted frame of the state after the gesture (the chest open)
    if still.exists():
        out["still"] = {"path": still.name, "bytes": still.stat().st_size}
    return out


def light_mask(a: np.ndarray) -> np.ndarray:
    """Where candlelight falls: the flames (bright and warm) spread out, 0..1."""
    f = flames(a)
    w = a.shape[1]
    near = blur(f, w * 0.03)
    far = blur(f, w * 0.09)
    m = near / max(near.max(), 1e-6) * 0.6 + far / max(far.max(), 1e-6) * 0.7
    return np.clip(m, 0, 1) ** 0.8


def build(name: str, cfg: dict, art: Path, kit: Path | None = None) -> dict:
    a = load(art / (PREFIX + cfg["src"]))
    H0, W0 = a.shape[:2]
    # the whole painting's depth and masks, cropped and filled with the plate below
    dep, how = depth_model.depth(a, cfg["anchor"], cfg["size"])
    if cfg.get("moon"):   # the painted moon moves as one rigid disc: its depth is made flat (no warping, no tearing)
        mx, my, md = cfg["moon"]
        yy, xx = np.mgrid[0:H0, 0:W0].astype(np.float32)
        disc = blur((((xx - mx * W0) ** 2 + (yy - my * H0) ** 2) < (md * H0 * 0.62) ** 2).astype(np.float32), W0 * 0.01)
        dep = dep * (1 - disc) + float((dep * disc).sum() / max(disc.sum(), 1)) * disc
    layers = {"depth": blur(dep, W0 * 0.012), **colour_masks(a)}   # a smooth depth: the parallax bends, never tears
    reg = cfg.get("regions") or {}
    for k in ("water", "sky", "smoke", "nebula"):
        layers[k] = shapes(reg, k, W0, H0)
    if "velvet" in reg:   # velvet only where the hand says (the colour alone finds purple shadows everywhere)
        layers["velvet"] = layers["velvet"] * shapes(reg, "velvet", W0, H0)
    else:
        layers["velvet"] = layers["velvet"] * 0
    layers["skyzone"] = layers["sky"]                        # the whole sky: where star motes drift
    layers["sky"] = stars(a, layers["sky"] * (1 - layers["gold"]))   # only the stars twinkle (not the moon, the bars, the ring)
    x0, y0, x1, y1 = cfg["crop"]
    px0, py0, px1, py1 = int(x0 * W0), int(y0 * H0), int(x1 * W0), int(y1 * H0)
    a = a[py0:py1, px0:px1]
    layers = {k: v[py0:py1, px0:px1] for k, v in layers.items()}
    h, w = a.shape[:2]
    need = int(round(w / ASPECT))
    if need > h:   # extend: `top` is the share of the extra rows that go above
        extra = need - h
        top = int(extra * cfg.get("top", 0.5))
        a = extend(a, top, extra - top) if cfg.get("fill") == "mirror" else night_fill(a, top, extra - top)
        pad = lambda x: np.concatenate([np.full((top, w), x[:1].mean() if x is layers["depth"] else 0, np.float32), x,
                                        np.full((extra - top, w), x[-1:].mean() if x is layers["depth"] else 0, np.float32)], 0)
        layers = {k: pad(v) for k, v in layers.items()}
    else:          # crop the height around the anchor
        top = -int(np.clip(cfg["anchor"][1] * H0 - py0 - need * cfg.get("fy", 0.55), 0, h - need))
        a = a[-top:-top + need]
        layers = {k: v[-top:-top + need] for k, v in layers.items()}
    ph, pw = a.shape[:2]
    ax = (cfg["anchor"][0] * W0 - px0) / pw
    ay = (cfg["anchor"][1] * H0 - py0 + top) / ph
    size = cfg["size"] * H0 / ph
    lm = light_mask(a)
    light = Image.fromarray((lm * 255 + 0.5).astype(np.uint8), "L").resize((60, 100), Image.LANCZOS)
    buf = io.BytesIO(); light.save(buf, "PNG", optimize=True)
    img = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    if kit:   # the exact first frame of any video of this station (never in the repository)
        kit.mkdir(parents=True, exist_ok=True)
        img.save(kit / f"{name}-first-frame.png")
    files = {}
    for f in OUT.glob(f"{name}-*.webp"):   # sizes from an earlier build (other heights) go
        if f.stem.split("-")[-1].isdigit():
            f.unlink()
    for level, cap in HEIGHTS.items():
        H = min(cap, ph)                       # never upscaled: the painting's own pixels at most
        H -= H % 5                             # a height that makes an exact 0.6 width
        W = int(round(H * ASPECT))
        out = img.resize((W, H), Image.LANCZOS) if (W, H) != img.size else img
        fn = f"{name}-{H}.webp"
        out.save(OUT / fn, "WEBP", quality=cfg.get("q", 80), method=6)
        files[level] = {"path": fn, "w": W, "h": H, "bytes": (OUT / fn).stat().st_size}
    life = life_atlas(a, layers)
    life_fn = f"{name}-life.webp"
    life.save(OUT / life_fn, "WEBP", lossless=True, quality=100, method=6)   # lossless: the tiles' channels never bleed
    extra = {}
    if cfg.get("moon"):   # the painted moon's disc on the plate: centre (UV) and radius (a fraction of the plate's height)
        mx, my, md = cfg["moon"]
        extra["moon"] = [round((mx * W0 - px0) / pw, 4), round((my * H0 - py0 + top) / ph, 4), round(md * H0 / 2 / ph, 4)]
    if cfg.get("glass"):   # a painted glass: its corners on the plate (UV)
        extra["glass"] = [[round((x * W0 - px0) / pw, 4), round((y * H0 - py0 + top) / ph, 4)] for x, y in cfg["glass"]]
    ro = rays_origin(lm)
    if ro:
        extra["rays"] = ro
    vid = videos(name)
    if vid:
        extra["video"] = vid
    return {**extra, "files": files, "anchor": [round(ax, 4), round(ay, 4)], "size": round(size, 4), "src_px": [pw, ph],
            "life": {"path": life_fn, "bytes": (OUT / life_fn).stat().st_size, "depth": how},
            "light": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--art", type=Path, required=True)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--kit", type=Path, default=None, help="also write each plate's full first frame here (for videos)")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    mf_path = OUT / "scenes.json"
    manifest = json.loads(mf_path.read_text("utf-8")) if mf_path.exists() else {}
    manifest["note"] = "Built by scripts/scene_assets.py from the project's own art references (runtime copies only). No text in any image."
    plates = manifest.setdefault("plates", {})
    for name, cfg in PLATES.items():
        if args.only and name not in args.only:
            continue
        plates[name] = build(name, cfg, args.art, args.kit)
        f = plates[name]["files"]
        print(f"{name}: src {plates[name]['src_px']}, anchor {plates[name]['anchor']}, size {plates[name]['size']},"
              f" high {f['high']['h']} px {f['high']['bytes'] // 1024} KB, medium {f['medium']['bytes'] // 1024} KB,"
              f" life {plates[name]['life']['bytes'] // 1024} KB ({plates[name]['life']['depth']})")
    manifest["plates"] = dict(sorted(plates.items()))
    mf_path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", "utf-8")


if __name__ == "__main__":
    main()

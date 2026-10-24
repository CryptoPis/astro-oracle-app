"""Room v2 (the witch's tower room and the tarot ritual): layers, light, sound and video loops from the art references.
    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.room2_assets              # everything
    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.room2_assets images       # or: audio, video
Build time only, in a separate tool environment (never an app dependency):
    python -m venv %LOCALAPPDATA%\\astro-tools && %LOCALAPPDATA%\\astro-tools\\Scripts\\pip install numpy pillow opencv-python-headless imageio-ffmpeg
The originals stay outside the repository (../art-reference, override with ASTRO_ART). Outputs (static/chamber/room2/):
- room/plate.webp (+ plate-lq.webp for the first paint) and one alpha WebP per object, cut by differencing the "full"
  painting against the "empty" one inside a hand-set box, refined with GrabCut, eroded a pixel and feathered (the layer's
  colours are the full painting's own, kept inside the object: no halo). The plate is the empty painting under and
  around the objects and the full painting elsewhere, so the room at rest is the full painting.
- tarot/plate.webp, woman.webp, raven.webp, the same way.
- room.json / tarot.json: each layer's box and depth group, the tap areas (hotspots, from the cut layers) and a tiny hit
  map (hit.png: the object under each point, nearest first), the candle flames (small bright warm blobs), the dome's
  stars, the cat's eyes, the moon and the crystal ball (positions in the painting's 0..1 units).
- audio (static/chamber/audio/): AAC .m4a, loudness-normalised; the music and the ambience loops seamless (the seam is
  crossfaded), the music 90-150 s; audio.json lists them. Video (static/chamber/room2/video/): short seamless loops on
  black, VP9 WebM + H.264 MP4, muted, under 600 KB each. Sources and licences: docs/ASSETS.md.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART = Path(os.environ.get("ASTRO_ART", ROOT.parent / "art-reference"))
OUT = ROOT / "static" / "chamber" / "room2"
AUDIO = ROOT / "static" / "chamber" / "audio"
GROUPS = ("far", "mid", "near", "fg")   # depth: the plate is behind "far"

# the objects: a box around each (x0, y0, x1, y1 in the painting's units) and its depth group; `station` = what a tap opens
ROOM = {
    "aura": dict(box=(.235, .21, .435, .51), group="far"),      # the mirror
    "raven": dict(box=(.735, .08, .905, .175), group="mid", station=None),
    "cat": dict(box=(.055, .29, .185, .385), group="mid", station=None),
    "num": dict(box=(.755, .185, .975, .375), group="mid"),     # the armillary sphere
    "dream": dict(box=(.68, .36, .995, .625), group="mid",      # the book on its lectern
                  bg=[(.66, .485, .765, .64), (.875, .485, 1, .64)]),
    "sphere": dict(box=(.415, .395, .635, .66), group="mid",    # the crystal ball on its pedestal
                   fg=[(.47, .53, .595, .56), (.495, .56, .57, .64)]),
    "tarot": dict(box=(.025, .545, .505, .845), group="near",   # the tarot table (not the door's ring, not the floor at its right)
                  bg=[(.051, .62, .09, .78), (.425, .655, .52, .85)]),
    "advisor": dict(box=(.515, .685, .645, .895), group="near"),  # the black candle
    "coffee": dict(box=(.795, .615, .99, .705), group="near"),  # the coffee cup
    "gift": dict(box=(.695, .695, .995, .995), group="near"),   # the chest
    "chart": dict(box=(0, .765, .535, 1), group="fg",           # the scroll table (not the tablecloth's fringe behind it)
                  bg=[(.25, .765, .52, .835), (.12, .765, .25, .79)]),
}
# objects painted in both pictures (part of the plate): a tap area only
ROOM_RECTS = {
    "horo": (.30, 0, .80, .115),     # the star dome
    "moon": (.04, .14, .20, .36),    # the moon window
    "shelf": (.50, .235, .70, .43),  # the shelves (open the list of practices)
}
# the door frame's edges: the nearest layer, cut by hand (both pictures have them)
DOOR = ((0, .052), (.962, 1))
TAROT = {   # in a group, the first listed claims its pixels first
    "raven": dict(box=(.705, .06, .945, .225), group="mid", station=None),
    "woman": dict(box=(.165, .105, .975, .625), group="mid", station=None, fg=[(.20, .34, .30, .49)]),
}


def load(name):
    return np.asarray(Image.open(ART / name).convert("RGB")).astype(np.float32)


def px(box, W, H):
    return int(box[0] * W), int(box[1] * H), int(round(box[2] * W)), int(round(box[3] * H))


def cut(full, empty, box, claimed, fg=(), bg=()):
    """The object's alpha (HxW float 0..1) inside `box`: strong differences seed GrabCut, `claimed` (nearer objects) is
    never taken."""
    H, W = full.shape[:2]
    d = np.abs(cv2.GaussianBlur(full, (0, 0), 2) - cv2.GaussianBlur(empty, (0, 0), 2)).max(2)
    x0, y0, x1, y1 = px(box, W, H)
    m = int(.03 * W)
    cx0, cy0, cx1, cy1 = max(0, x0 - m), max(0, y0 - m), min(W, x1 + m), min(H, y1 + m)
    crop = full[cy0:cy1, cx0:cx1].astype(np.uint8)
    dc = d[cy0:cy1, cx0:cx1]
    mask = np.full(dc.shape, cv2.GC_BGD, np.uint8)
    ix0, iy0, ix1, iy1 = x0 - cx0, y0 - cy0, x1 - cx0, y1 - cy0
    inner = np.zeros(dc.shape, bool); inner[iy0:iy1, ix0:ix1] = True
    mask[inner] = cv2.GC_PR_BGD
    mask[inner & (dc > 26)] = cv2.GC_PR_FGD
    strong = cv2.erode((inner & (dc > 55)).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    mask[strong] = cv2.GC_FGD
    for hints, v in ((bg, cv2.GC_BGD), (fg, cv2.GC_FGD)):   # hand hints where the two paintings look alike
        for r in hints:
            a0, b0, a1, b1 = px(r, W, H)
            mask[max(0, b0 - cy0):max(0, b1 - cy0), max(0, a0 - cx0):max(0, a1 - cx0)] = v
    mask[claimed[cy0:cy1, cx0:cx1] > .5] = cv2.GC_BGD
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), mask, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
    fg = ((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    # keep the pieces that hold a strong difference (the object), drop the stray texture changes
    n, lab, stats, _ = cv2.connectedComponentsWithStats(fg, 8)
    keep = np.zeros_like(fg)
    big = stats[1:, cv2.CC_STAT_AREA].max() if n > 1 else 0
    hard = mask == cv2.GC_FGD
    for i in range(1, n):
        a = stats[i, cv2.CC_STAT_AREA]
        if (hard[lab == i].any() and a > 60) or a > .25 * big:
            keep[lab == i] = 1
    # fill the holes (a hole = background not reachable from the crop's border)
    inv = (1 - keep).astype(np.uint8)
    n2, lab2 = cv2.connectedComponents(inv, 4)
    border = set(np.unique(np.concatenate([lab2[0], lab2[-1], lab2[:, 0], lab2[:, -1]])))
    for i in range(1, n2):
        if i not in border:
            keep[lab2 == i] = 1
    keep = cv2.erode(keep, np.ones((3, 3), np.uint8))   # inside the object: the edge's colour is its own, never the room's
    a = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.1)
    a[a < .03] = 0
    out = np.zeros((H, W), np.float32)
    out[cy0:cy1, cx0:cx1] = a
    return out


def door_alpha(W, H):
    a = np.zeros((H, W), np.float32)
    for x0, x1 in DOOR:
        a[:, int(x0 * W):int(round(x1 * W))] = 1
    return cv2.GaussianBlur(a, (0, 0), 2.5)


def save_webp(arr, path, q=80, alpha=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    rgb = np.clip(arr, 0, 255).astype(np.uint8)
    if alpha is None:
        Image.fromarray(rgb).save(path, "WEBP", quality=q, method=6)
    else:
        Image.fromarray(np.dstack([rgb, np.clip(alpha * 255, 0, 255).astype(np.uint8)])).save(path, "WEBP", quality=q, alpha_quality=88, method=6)
    return path.stat().st_size


def bbox(a, W, H):
    ys, xs = np.nonzero(a > .02)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def r4(v):
    return round(float(v), 4)


def flames(full, W, H, skip=()):
    """Candle flames: a small white-hot core (taller than wide) in a warm halo; gilt glints are too small or too cold.
    (x, y) = the flame's heart, s = its core's height in the painting's units (the visible flame is about twice that)."""
    r, g = full[..., 0], full[..., 1]
    core = ((r > 245) & (g > 215) & (full.mean(2) > 225)).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(core, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if area < 8 or area > 400 or h < 5 or h < .7 * w:
            continue
        ring = full[max(0, y - 8):y + h + 8, max(0, x - 8):x + w + 8].reshape(-1, 3).mean(0)
        if ring[0] - ring[2] < 85:
            continue
        cx, cy = cen[i]
        if any(s[0] <= cx / W <= s[2] and s[1] <= cy / H <= s[3] for s in skip):
            continue
        out.append(dict(x=r4(cx / W), y=r4(cy / H), s=r4(max(h, w * 1.6) / H)))
    out.sort(key=lambda f: -f["s"])
    merged = []
    for f in out:   # one flame per candle (its tip and its heart can fall apart)
        if all(abs(f["x"] - m["x"]) * W > 10 or abs(f["y"] - m["y"]) * H > 18 for m in merged):
            merged.append(f)
    return merged[:24]


def stars(full, W, H, box):
    x0, y0, x1, y1 = px(box, W, H)
    c = full[y0:y1, x0:x1]
    lum = c.mean(2)
    loc = lum - cv2.GaussianBlur(lum, (0, 0), 3)
    pts = (loc > 30) & (lum > 120) & (c[..., 2] >= c[..., 0] - 10)
    n, lab, st, cen = cv2.connectedComponentsWithStats(pts.astype(np.uint8), 8)
    out = [dict(x=r4((x0 + cx) / W), y=r4((y0 + cy) / H), b=r4(min(1, lum[int(cy), int(cx)] / 255)))
           for (cx, cy), s in zip(cen[1:], st[1:]) if s[4] <= 12]
    out.sort(key=lambda s: -s["b"])
    return out[:48]


def blobs(full, W, H, box, test, k=1):
    x0, y0, x1, y1 = px(box, W, H)
    c = full[y0:y1, x0:x1]
    m = test(c[..., 0], c[..., 1], c[..., 2]).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(m, 8)
    idx = sorted(range(1, n), key=lambda i: -st[i][4])[:k]
    return [dict(x=r4((x0 + cen[i][0]) / W), y=r4((y0 + cen[i][1]) / H), r=r4(np.sqrt(st[i][4] / np.pi) / W)) for i in idx]


def build_scene(name, full_f, empty_f, objs, rects=None, door=False):
    full, empty = load(full_f), load(empty_f)
    H, W = full.shape[:2]
    out = OUT / name
    order = sorted(objs, key=lambda k: -GROUPS.index(objs[k]["group"]))   # nearest first (stable): it claims its pixels
    claimed = np.zeros((H, W), np.float32)
    alphas = {}
    if door:
        alphas["door"] = door_alpha(W, H)
        claimed = np.maximum(claimed, alphas["door"])
    for k in order:
        alphas[k] = cut(full, empty, objs[k]["box"], claimed, objs[k].get("fg", ()), objs[k].get("bg", ()))
        claimed = np.maximum(claimed, alphas[k])
    # the plate: the empty painting under and around the objects, the full one elsewhere
    objs_only = np.max([a for k, a in alphas.items() if k != "door"], axis=0)
    band = cv2.GaussianBlur(cv2.dilate((objs_only > .02).astype(np.uint8), np.ones((13, 13), np.uint8)).astype(np.float32), (0, 0), 3)
    plate = full * (1 - band[..., None]) + empty * band[..., None]
    sizes = {"plate.webp": save_webp(plate, out / "plate.webp", 80)}
    Image.fromarray(np.clip(plate, 0, 255).astype(np.uint8)).resize((48, round(48 * H / W)), Image.LANCZOS).save(out / "plate-lq.webp", "WEBP", quality=50)
    layers = []
    for k, a in alphas.items():
        x0, y0, x1, y1 = bbox(a, W, H)
        f = f"{k}.webp"
        sizes[f] = save_webp(full[y0:y1, x0:x1], out / f, 82, a[y0:y1, x0:x1])
        layers.append(dict(id=k, file=f, group="fg" if k == "door" else objs[k]["group"],
                           x=r4(x0 / W), y=r4(y0 / H), w=r4((x1 - x0) / W), h=r4((y1 - y0) / H)))
    layers.sort(key=lambda l: GROUPS.index(l["group"]))
    # the tap areas: the cut layers' boxes, plus the objects painted into the plate
    hot = [dict(id=k, x=l["x"], y=l["y"], w=l["w"], h=l["h"], layer=k, station=objs[k].get("station", k))
           for l in layers for k in [l["id"]] if k in objs]
    for k, (x0, y0, x1, y1) in (rects or {}).items():
        hot.append(dict(id=k, x=x0, y=y0, w=r4(x1 - x0), h=r4(y1 - y0), layer=None, station="compass" if k == "shelf" else k))
    # the hit map: which object is under each point (index + 1, x 16: robust to any gamma; the plate's rects first, then the layers far to near), a little
    # grown so a finger finds a thin object
    S = 4   # one hit pixel = 4 painting pixels
    hit = np.zeros((H // S, W // S), np.uint8)
    for i, h in enumerate(hot):
        if h["layer"] is None:
            x0, y0, x1, y1 = px((h["x"], h["y"], h["x"] + h["w"], h["y"] + h["h"]), W // S, H // S)
            hit[y0:y1, x0:x1] = (i + 1) * 16
    for l in layers:
        if l["id"] not in objs:
            continue
        i = next(j for j, h in enumerate(hot) if h["id"] == l["id"])
        a = cv2.resize(alphas[l["id"]], (W // S, H // S), interpolation=cv2.INTER_AREA) > .25
        a = cv2.dilate(a.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        hit[a] = (i + 1) * 16
    Image.fromarray(hit, "L").save(out / "hit.png", optimize=True)
    return dict(size=[W, H], plate="plate.webp", lq="plate-lq.webp", hit=dict(file="hit.png", scale=S), layers=layers, hotspots=hot), full, sizes, alphas


def images():
    OUT.mkdir(parents=True, exist_ok=True)
    room, full, sizes, alphas = build_scene("room", "room2-full.png", "room2-empty.png", ROOM, ROOM_RECTS, door=True)
    W, H = room["size"]
    fl = flames(full, W, H, skip=[(.30, 0, .80, .12), (.04, .14, .20, .29)])   # not the dome's stars, not the moon
    for f in fl:   # which layer carries the flame (it moves with it)
        f["layer"] = next((l["id"] for l in reversed(room["layers"]) if l["id"] != "door" and alphas[l["id"]][int(f["y"] * H), int(f["x"] * W)] > .5), None)
    room["flames"] = fl
    room["stars"] = stars(full, W, H, (.40, 0, .66, .10))
    room["eyes"] = sorted(blobs(full, W, H, (.12, .305, .175, .33), lambda r, g, b: (r > 140) & (g > 100) & (b < 90), 2), key=lambda e: e["x"])   # in the cat's head
    room["moon"] = blobs(full, W, H, ROOM_RECTS["moon"], lambda r, g, b: (r > 200) & (g > 200) & (b > 200), 1)[0]
    room["ball"] = blobs(full, W, H, ROOM["sphere"]["box"], lambda r, g, b: (b > 140) & (r > 90) & (g < 150) & (b - g > 40), 1)[0]
    (OUT / "room.json").write_text(json.dumps(room, separators=(",", ":")), encoding="utf-8")
    print("room", {k: f"{v // 1024} KB" for k, v in sizes.items()}, "flames", len(fl), "stars", len(room["stars"]), "eyes", room["eyes"])

    tarot, full, sizes, alphas = build_scene("tarot", "tarot2-full.png", "tarot2-empty.png", TAROT)
    W, H = tarot["size"]
    fl = flames(full, W, H)
    for f in fl:
        f["layer"] = next((l["id"] for l in reversed(tarot["layers"]) if alphas[l["id"]][int(f["y"] * H), int(f["x"] * W)] > .5), None)
    tarot["flames"] = fl
    tarot["moon"] = blobs(full, W, H, (.1, 0, .35, .2), lambda r, g, b: (r > 200) & (g > 200) & (b > 200), 1)[0]
    (OUT / "tarot.json").write_text(json.dumps(tarot, separators=(",", ":")), encoding="utf-8")
    print("tarot", {k: f"{v // 1024} KB" for k, v in sizes.items()}, "flames", len(fl))


# ───────────────────────── audio ─────────────────────────
def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


SR = 44100


def decode(src, ch, start=0.0, dur=None, filt=None):
    cmd = [ffmpeg(), "-v", "error", "-ss", str(start)] + (["-t", str(dur)] if dur else []) + ["-i", str(src)]
    if filt:
        cmd += ["-af", filt]
    cmd += ["-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, ch).copy()


def encode(x, path, kbps):
    ch = x.shape[1]
    cmd = [ffmpeg(), "-v", "error", "-y", "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-i", "-",
           "-c:a", "aac", "-b:a", f"{kbps}k", "-movflags", "+faststart", str(path)]
    subprocess.run(cmd, input=np.ascontiguousarray(x, np.float32).tobytes(), check=True)
    return path.stat().st_size


def loop(x, fade_s):
    """A seamless loop of len(x) - fade: the tail crossfades (equal power) into the head."""
    F = int(fade_s * SR)
    body, tail = x[:-F].copy(), x[-F:]
    t = np.linspace(0, 1, F, dtype=np.float32)[:, None]
    body[:F] = body[:F] * np.sin(t * np.pi / 2) + tail * np.cos(t * np.pi / 2)
    return body


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


def level(x, target_db, peak=.89):
    """Loudness to `target_db` RMS (the long, steady files) with a soft ceiling on the peaks."""
    g = 10 ** ((target_db - rms_db(x)) / 20)
    y = x * g
    p = np.abs(y).max()
    if p > peak:
        y = np.tanh(y / peak * 1.0) * peak if p < 1.6 * peak else y * (peak / p)
    return y.astype(np.float32)


def fades(x, a=.01, b=.08):
    A, B = int(a * SR), int(b * SR)
    x[:A] *= np.linspace(0, 1, A, dtype=np.float32)[:, None]
    x[-B:] *= np.linspace(1, 0, B, dtype=np.float32)[:, None]
    return x


def loudest(x, dur):
    """The start (s) of the loudest `dur`-second window."""
    e = (x ** 2).mean(1)
    n = int(dur * SR)
    c = np.convolve(e, np.ones(n, np.float32), "valid")
    return int(np.argmax(c[::256]) * 256) / SR


A_SRC = ART / "audio"
AUDIO_FILES = {
    # name: (source, channels, kbps, start s, length s, kind)
    "music": ("gregoryallenbrown-creeping-dark-ambience-189391.mp3", 2, 128, 8, 112, "loop"),
    "amb-fire": ("capaholiczsfx-crackle-fireplace-campfire-402289.mp3", 1, 96, 30, 22, "loop"),
    "amb-rain": ("freesound_community-rain-on-window-29606.mp3", 1, 96, 5, 22, "loop"),
    "amb-wind": ("liecio-howling-wind-109590.mp3", 1, 96, None, 9, "gust"),
    "sfx-raven": ("freesound_community-ravenflyby-77929.mp3", 1, 96, None, 2.6, "shot"),
    "sfx-purr": ("universfield-purring-cat-156459.mp3", 1, 96, 0, 6.5, "loop"),
    "sfx-shuffle": ("freesound_community-riffle-card-shuffle-104313.mp3", 1, 96, None, 2.4, "loop"),
    "sfx-flip": ("freesound_community-flipcard-91468.mp3", 1, 96, None, .9, "shot"),
}
TARGET = {"music": -21, "amb-fire": -27, "amb-rain": -29, "amb-wind": -26}


def audio():
    AUDIO.mkdir(parents=True, exist_ok=True)
    meta, total = {}, 0
    for name, (src, ch, kbps, start, dur, kind) in AUDIO_FILES.items():
        whole = decode(A_SRC / src, ch)
        if start is None:   # the loudest stretch (the caw, the gust, the riffle)
            start = max(0, loudest(whole, dur) - .05)
        fade = {"music": 6, "amb-fire": 2, "amb-rain": 2, "sfx-purr": .8, "sfx-shuffle": .35}.get(name, 0)
        x = whole[int(start * SR):int((start + dur + fade) * SR)]
        if kind == "loop":
            x = loop(x, fade)
        x = level(x, TARGET.get(name, -16))
        if kind == "gust":
            x = fades(x, 1.8, 2.5)
        elif kind == "shot":
            x = fades(x)
        f = AUDIO / f"{name}.m4a"
        total += encode(x, f, kbps)
        meta[name] = dict(file=f.name, dur=round(len(x) / SR, 3), loop=kind == "loop")
        print(f"{name}: {src} @{start:.1f}s {len(x) / SR:.1f}s {f.stat().st_size // 1024} KB")
    for old in AUDIO.glob("*"):
        if old.suffix in (".mp3", ".ogg") or (old.suffix == ".m4a" and old.stem not in meta):
            old.unlink()
    manifest = {"note": "written by scripts/room2_assets.py: decoded and looped by static/chamber/sound.js (effects not "
                        "listed here are synthesised); sources and licences in docs/ASSETS.md",
                "music": meta.pop("music"), "amb": {k[4:]: v for k, v in meta.items() if k.startswith("amb-")},
                "sfx": {k[4:]: v for k, v in meta.items() if k.startswith("sfx-")}}
    (AUDIO / "audio.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"audio total {total // 1024} KB")


# ───────────────────────── video ─────────────────────────
V_SRC = ART / "video"
# name: (source, what it is (seen in sampled frames), output width, start s, loop length s, crop (x0, y0, x1, y1) or None)
VIDEOS = {
    "flame": ("43424-436041748_medium.mp4", "candle flame", 96, 2, 4, (.40, .04, .60, .58)),
    "smoke": ("247797_medium.mp4", "smoke", 480, 4, 6, None),
    "fog": ("36098-410587726_medium.mp4", "fog", 640, 10, 8, None),
    "clouds": ("2106-154902020_medium.mp4", "clouds (fog)", 480, 6, 10, None),
    "dust": ("7955-205810628_medium.mp4", "dust", 540, 3, 6, None),
}
# inspected and not used: 7957-205810637 (dust again), 9552-220312331 (dense fog, not on black); istockphoto-*: skipped
MAX_VIDEO = 600 * 1024


def read_frames(src, start, dur, w, crop):
    import imageio_ffmpeg
    vf = []
    if crop:
        x0, y0, x1, y1 = crop
        vf.append(f"crop=iw*{x1 - x0}:ih*{y1 - y0}:iw*{x0}:ih*{y0}")
    vf.append(f"scale={w}:-2:flags=lanczos")
    gen = imageio_ffmpeg.read_frames(str(src), input_params=["-ss", str(start), "-t", str(dur)], output_params=["-vf", ",".join(vf), "-r", "24"])
    meta = next(gen)
    W, H = meta["size"]
    return [np.frombuffer(f, np.uint8).reshape(H, W, 3).astype(np.float32) for f in gen], (W, H)


def grade(fr, name):
    """On black: the floor crushed to 0, a little contrast; the flame keeps its colour and loses the candle below it."""
    if name == "flame":
        h = fr.shape[0]
        ramp = np.clip((np.arange(h) / h - .86) / .12, 0, 1)[:, None, None]   # the wax at the bottom fades to black
        fr = fr * (1 - ramp)
        return np.clip((fr - 18) * 1.08, 0, 255)
    g = fr.mean(2, keepdims=True)
    fr = g + (fr - g) * .35   # nearly grey: the room tints it
    lo, gain = {"smoke": (20, 1.8), "fog": (8, 1.7), "clouds": (20, 1.3), "dust": (10, 2.0)}[name]
    return np.clip((fr - lo) * gain, 0, 255)


def write(frames, size, path, codec, q):
    import imageio_ffmpeg
    W, H = size
    if codec == "vp9":
        params = ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", str(q), "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-an"]
    else:
        params = ["-c:v", "libx264", "-crf", str(q), "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an"]
    w = imageio_ffmpeg.write_frames(str(path), (W, H), fps=24, codec=None, quality=None, macro_block_size=2,
                                    output_params=params, pix_fmt_out="yuv420p")
    w.send(None)
    for f in frames:
        w.send(np.ascontiguousarray(f.astype(np.uint8)))
    w.close()
    return path.stat().st_size


def video():
    out = OUT / "video"
    out.mkdir(parents=True, exist_ok=True)
    meta = {}
    for name, (src, what, w, start, dur, crop) in VIDEOS.items():
        fade = .8
        frames, size = read_frames(V_SRC / src, start, dur + fade, w, crop)
        F = int(fade * 24)
        n = len(frames) - F
        frames = [grade(f, name) for f in frames]
        loopd = frames[:n]
        for i in range(F):   # the tail crossfades into the head: a seamless loop
            t = (i + .5) / F
            loopd[i] = frames[i] * t + frames[n + i] * (1 - t)
        sizes = {}
        for codec, ext, qs in (("vp9", "webm", (31, 36, 42)), ("h264", "mp4", (21, 25, 29))):
            for q in qs:
                sizes[ext] = write(loopd, size, out / f"{name}.{ext}", codec, q)
                if sizes[ext] <= MAX_VIDEO * (.5 if name == "flame" else 1):
                    break
        meta[name] = dict(w=size[0], h=size[1], dur=round(n / 24, 3), what=what)
        print(f"{name} ({what}): {src} {size} {n / 24:.1f}s webm {sizes['webm'] // 1024} KB, mp4 {sizes['mp4'] // 1024} KB")
    (OUT / "video.json").write_text(json.dumps(meta, separators=(",", ":")), encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    what = sys.argv[1:] or ["images", "audio", "video"]
    for w in what:
        {"images": images, "audio": audio, "video": video}[w]()


if __name__ == "__main__":
    main()

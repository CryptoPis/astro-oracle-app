"""Frozen elements in the rest pictures (owner, 2026-11-27: "a white smoke cloud stuck in the air above the crystal ball").

A scene's rest picture is its intro's last frame (last.webp; the cinemagraph hd.webp over it where nothing moved). Some
intros end mid-motion: smoke, steam, a raven mid-wingbeat. Held, those look frozen. This tool finds them and rebuilds
last.webp from the clean plate (the intro's first frame: same size, same framing) where they are; living.js then
cross-fades the intro's end into the clean rest (json video.fade, seconds).

    <astro-tools venv>\\Scripts\\python -m scripts.frozen_rest            # report: each scene's veil (no write)
    <astro-tools venv>\\Scripts\\python -m scripts.frozen_rest fix [scene] # rebuild last.webp per FIX, crops to check-videos/frozen/

veil(rest, plate) = where the rest picture is BRIGHTER and GREYER than the plate (smoke, steam, mist: a white veil the
plate does not have), 0..1. Steady end-states (a lit book, a glowing orb, a mirror nebula, a lit ring) are coloured
glows and are kept; json `steady` boxes [x, y, w, h] (fractions) whitelist the rest. living_check's `frozen` part fails
on any veil blob over AREA px (720x1280) outside them. Needs numpy + Pillow only (no OpenCV), so the check runs anywhere.
"""
import io
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
R2 = ROOT / "static" / "chamber" / "room2"
OUT = ROOT / "check-videos" / "frozen"
SCENES = "room3 tarot moon horo num chart aura dream coffee sphere advisor gift".split()
AREA = 900          # a veil blob this big (px at 720x1280) is a frozen element
FADE = 0.8          # s: the intro's end -> the clean rest

# scene -> (mode, box x0, y0, x1, y1 in 720x1280 px). veil: the plate replaces the rest where veil() says so (inside the
# box); swap: the plate replaces the rest over the box's ellipse (a pose: num's raven mid-wingbeat back on its perch);
# keep: nothing replaced inside (a face or an animal that moved between the plate and the last frame: no ghost).
FIX = {
    "room3": [("veil", 215, 120, 500, 585)],
    "tarot": [("veil", 40, 150, 330, 520), ("veil", 280, 0, 720, 260)],
    "advisor": [("veil", 0, 120, 420, 700), ("keep", 315, 370, 460, 560)],
    "coffee": [("veil", 230, 60, 720, 760)],
    "dream": [("veil", 330, 40, 720, 370), ("veil", 530, 370, 720, 490), ("keep", 575, 470, 720, 720), ("keep", 430, 360, 530, 640)],
    "num": [("swap", 470, -90, 770, 300)],
}


def fblur(m, r):
    """~Gaussian blur of a 2-D float map (sigma ~ r): three box passes per axis (cumulative sums, edges clamped)"""
    k = max(1, int(round(r * 1.15)))
    m = m.astype(np.float32)
    for ax in (0, 1):
        for _ in range(3):
            p = np.pad(m, [(k + 1, k) if a == ax else (0, 0) for a in (0, 1)], mode="edge")
            c = np.cumsum(p, axis=ax, dtype=np.float64)
            hi = np.take(c, np.arange(2 * k + 1, c.shape[ax]), axis=ax); lo = np.take(c, np.arange(0, c.shape[ax] - 2 * k - 1), axis=ax)
            m = ((hi - lo) / (2 * k + 1)).astype(np.float32)
    return m


def load(scene):
    j = json.loads((R2 / f"{scene}.json").read_text(encoding="utf-8")); W, H = j["size"]; d = R2 / scene
    rgb = lambda f: np.asarray(Image.open(d / f).convert("RGB").resize((W, H), Image.LANCZOS), np.float32)
    last, plate = rgb(j["video"]["last"]), rgb(j["plate"])
    a = np.zeros((H, W), np.float32)
    hd = j.get("hd")
    if hd and hd.get("over") and (d / hd["file"]).exists():   # where hd covers, the held frame does not show
        a = np.asarray(Image.open(d / hd["file"]).convert("RGBA").resize((W, H), Image.LANCZOS), np.float32)[..., 3] / 255
    return j, last, plate, a


def veil(rest, plate, fine=False):
    """0..1: the rest brighter and greyer than the plate, and light itself (a pose that moved leaves a +/- pair that a
    6 px blur of the difference cancels; smoke stays +; dark cloth and hair are never smoke). fine (the fix, inside its
    hand-set boxes only): thin threads too (no 6 px blur, lower thresholds)"""
    r, p = (np.stack([fblur(x[..., c], 2) for c in range(3)], -1) for x in (rest, plate))
    lr = r.mean(2)
    if fine:
        return np.clip((lr - p.mean(2) - 3) / 8, 0, 1) * np.clip((85 - (r.max(2) - r.min(2))) / 35, 0, 1) * np.clip((lr - 28) / 20, 0, 1)
    lum = fblur(lr - p.mean(2), 6)
    chroma = r.max(2) - r.min(2)
    return np.clip((lum - 8) / 12, 0, 1) * np.clip((75 - chroma) / 35, 0, 1) * np.clip((lr - 45) / 30, 0, 1)


def blobs(m, area=AREA):
    """connected blobs of m > .5 (4-neighbour flood, numpy only): [(px, x, y, w, h)] over area"""
    b = m > .5
    H, W = b.shape
    lab = np.zeros((H, W), np.int32); out = []; n = 0
    ys, xs = np.nonzero(b)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]:
            continue
        n += 1; st = [(y0, x0)]; lab[y0, x0] = n; pts = []
        while st:
            y, x = st.pop(); pts.append((y, x))
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < H and 0 <= xx < W and b[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = n; st.append((yy, xx))
        if len(pts) >= area:
            p = np.array(pts); out.append((len(pts), int(p[:, 1].min()), int(p[:, 0].min()), int(np.ptp(p[:, 1]) + 1), int(np.ptp(p[:, 0]) + 1)))
    return sorted(out, reverse=True)


def frozen(scene):
    """veil blobs of the shown rest picture (the held frame where hd does not cover it) outside the json steady boxes"""
    j, last, plate, a = load(scene)
    H, W = a.shape
    v = veil(last, plate) * (1 - a)
    for x, y, w, h in j.get("steady", []):
        v[int(y * H):int((y + h) * H), int(x * W):int((x + w) * W)] = 0
    small = v[::2, ::2]   # the blobs on a half grid: fast, and AREA / 4 there
    return [(px * 4, x * 2, y * 2, w * 2, h * 2) for px, x, y, w, h in blobs(small, AREA // 4)]


def fix(scene):
    j, last, plate, a = load(scene)
    H, W = a.shape
    d = R2 / scene
    OUT.mkdir(parents=True, exist_ok=True)
    orig = OUT / f"{scene}-last-orig.webp"
    if not orig.exists():
        shutil.copy(d / j["video"]["last"], orig)   # the intro's real last frame, kept for the record (gitignored)
    last = np.asarray(Image.open(orig).convert("RGB").resize((W, H), Image.LANCZOS), np.float32)
    w = np.zeros((H, W), np.float32)
    keep = np.ones((H, W), np.float32)
    for mode, x0, y0, x1, y1 in FIX[scene]:
        if mode == "keep":
            k = np.zeros((H, W), np.float32); k[max(0, y0):y1, max(0, x0):x1] = 1; keep = np.minimum(keep, 1 - np.clip(fblur(k, 10) * 2, 0, 1)); continue
        box = np.zeros((H, W), np.float32)
        if mode == "veil":
            box[max(0, y0):y1, max(0, x0):x1] = 1
            m = veil(last, plate, fine=True) * fblur(box, 12)
            m = np.clip(fblur(np.clip(m * 2.5, 0, 1), 6) * 1.6, 0, 1)   # grown and feathered: no thin rim of smoke left
        else:
            yy, xx = np.mgrid[0:H, 0:W]; cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
            m = np.clip((1 - np.hypot((xx - cx) / rx, (yy - cy) / ry)) * 4, 0, 1)
        w = np.maximum(w, m * box if mode == "veil" else m)
    w *= keep
    new = last * (1 - w[..., None]) + plate * w[..., None]
    im = Image.fromarray(np.clip(new + .5, 0, 255).astype(np.uint8))
    for q in range(92, 60, -2):   # the best quality no bigger than the intro's own last frame (the slice budget)
        buf = io.BytesIO(); im.save(buf, "WEBP", quality=q, method=6)
        if buf.tell() <= orig.stat().st_size:
            break
    (d / j["video"]["last"]).write_bytes(buf.getvalue())
    # before / after crops (the shown rest picture: hd over where it covers)
    ys, xs = np.nonzero(w > .05)
    x0, x1, y0, y1 = max(0, xs.min() - 30), min(W, xs.max() + 30), max(0, ys.min() - 30), min(H, ys.max() + 30)
    shown = lambda im: im * (1 - a[..., None]) + np.asarray(Image.open(d / j["hd"]["file"]).convert("RGB").resize((W, H), Image.LANCZOS), np.float32) * a[..., None] \
        if j.get("hd", {}).get("over") else im
    pair = np.concatenate([shown(last)[y0:y1, x0:x1], np.full((y1 - y0, 6, 3), 255, np.float32), shown(new)[y0:y1, x0:x1]], 1)
    Image.fromarray(np.clip(pair, 0, 255).astype(np.uint8)).save(OUT / f"{scene}-before-after.jpg", quality=88)
    j["video"]["fade"] = FADE
    (R2 / f"{scene}.json").write_text(json.dumps(j, separators=(",", ":")), encoding="utf-8")
    print(f"{scene}: last.webp (q{q}) rebuilt over {float((w > .5).mean()) * 100:.1f}% of the frame; fade {FADE} s; {OUT / (scene + '-before-after.jpg')}")


def main(argv):
    if argv and argv[0] == "fix":
        for s in argv[1:] or list(FIX):
            fix(s)
        return 0
    bad = 0
    for s in argv or SCENES:
        f = frozen(s); bad += bool(f)
        print(s, "FROZEN " + str(f) if f else "ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

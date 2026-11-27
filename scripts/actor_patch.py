"""An actor's behaviour patch for the living painting (living.js actors): a small cropped video that starts and ends on
the scene's rest picture (its plate pose), shown over the plate only where the actor moves.

    <astro-tools venv>\\Scripts\\python -m scripts.actor_patch <scene> <actor> <behaviour> <clip> [options]
      --plate P      the rest picture to match (default: the scene's held last.webp with its sharp hd.webp over it)
      --box x,y,w,h  where the actor is, in the picture's fractions (default: the hotspot named <actor>, grown by half)
      --weight W     how often the scheduler picks it (default 1; "idle" plays between the other behaviours)
      --tap          a tap on the actor plays this behaviour
      --max-rms R    reject when the first or last frame differs from the plate more than this (default 12)
      --scale S      encode the patch at S x its size (default 1; CSS stretches it over its box: big glows and sparks)
      --crf C        the VP9 CRF (default 34; the MP4 gets C - 11)
      --dry          measure and report only

Steps: the clip is scaled to the scene's size and aligned to the plate (phase correlation); its first and last frames are
compared with the plate inside the actor's region (RMS of the 1 px blurred RGB, 0-255): over --max-rms it is rejected,
over BLEND_RMS the json asks for a 3-frame blend at the swaps (else a hard cut). The moving region is the mask of
D:/AST/tools/sprint1/phaseb_mask2.py (tone spread OR band-pass shape change, grown, smoothstep feather), limited to the
box. Out: room2/<scene>/actors/<actor>-<behaviour>.webm|mp4 (the crop) and -m.webp (white, alpha = the mask, half size), and the
scene json's `actors` entry:
    "actors": {"cat": {"tap": "look", "b": {"idle": {"file": "actors/cat-idle", "box": [x, y, w, h], "dur": 7.92,
                                                     "w": 1, "blend": 0, "rms": [3.1, 3.4]}}}}
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
R2 = ROOT / "static" / "chamber" / "room2"
TT, TS, GROW, FEATHER, MIN = 12, 7, 8, 32, 60   # phaseb_mask2's mask (at the full 720 size)
BLEND_RMS = 5.0


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def frames_of(clip, W, H):
    raw = subprocess.run([ffmpeg(), "-v", "error", "-i", str(clip), "-vf", f"scale={W}:{H}:flags=lanczos", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)


def fps_of(clip):
    err = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(clip)], capture_output=True, text=True, errors="replace").stderr
    import re
    m = re.search(r"([\d.]+) fps", err)
    return float(m.group(1)) if m else 24.0


def rest_picture(scene, j, W, H):
    """what the scene shows at rest: its held last frame, the cinemagraph's sharp still (hd over) on top"""
    d = R2 / scene
    base = Image.open(d / (j.get("video", {}).get("last") or j["plate"])).convert("RGB").resize((W, H), Image.LANCZOS)
    hd = j.get("hd")
    if hd and hd.get("over") and (d / hd["file"]).exists():
        top = Image.open(d / hd["file"]).convert("RGBA").resize((W, H), Image.LANCZOS)
        base = Image.alpha_composite(base.convert("RGBA"), top).convert("RGB")
    return np.asarray(base)


# ── phaseb_mask2's mask ──
def masks(fr):
    g = np.stack([cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (0, 0), 1.5) for f in fr]).astype(np.float32)
    b = np.stack([x - cv2.GaussianBlur(x, (0, 0), 6) for x in g])
    tone = np.percentile(g, 99, axis=0) - np.percentile(g, 1, axis=0)
    shape = np.abs(b - b[0]).max(0)
    return tone, shape


def alpha_of(tone, shape, tt=TT, ts=TS, grow=GROW, feather=FEATHER, keep_in=None):
    m = ((tone > tt) | (shape > ts)).astype(np.uint8)
    if keep_in is not None:
        m &= keep_in
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    k, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = np.isin(lab, [i for i in range(1, k) if st[i, cv2.CC_STAT_AREA] >= MIN]).astype(np.uint8)
    keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    core = cv2.dilate(keep, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1)))
    dist = cv2.distanceTransform(1 - core, cv2.DIST_L2, 5)
    t = np.clip(1 - dist / feather, 0, 1)
    return (t * t * (3 - 2 * t)).astype(np.float32)


def rms(a, b, w):
    d = cv2.GaussianBlur(a.astype(np.float32), (0, 0), 1) - cv2.GaussianBlur(b.astype(np.float32), (0, 0), 1)
    return float(np.sqrt((d * d).sum(2).__truediv__(3).__mul__(w).sum() / max(w.sum(), 1e-6)))


def align(fr, plate):
    """the clip's shift against the plate (phase correlation on the luma): applied to every frame when over 0.5 px"""
    g0 = cv2.cvtColor(fr[0], cv2.COLOR_RGB2GRAY).astype(np.float32); gp = cv2.cvtColor(plate, cv2.COLOR_RGB2GRAY).astype(np.float32)
    (dx, dy), _ = cv2.phaseCorrelate(gp, g0)
    if abs(dx) < .5 and abs(dy) < .5:
        return fr, (0.0, 0.0)
    M = np.float32([[1, 0, -dx], [0, 1, -dy]]); H, W = plate.shape[:2]
    return np.stack([cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for f in fr]), (dx, dy)


def write(frames, path, codec, fps, crf=34):
    import imageio_ffmpeg
    H, W = frames[0].shape[:2]
    params = (["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", str(crf), "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-an"] if codec == "vp9"
              else ["-c:v", "libx264", "-crf", str(crf - 11), "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an"])
    w = imageio_ffmpeg.write_frames(str(path), (W, H), fps=fps, codec=None, quality=None, macro_block_size=2, output_params=params, pix_fmt_out="yuv420p")
    w.send(None)
    for f in frames:
        w.send(np.ascontiguousarray(f))
    w.close()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("scene"); ap.add_argument("actor"); ap.add_argument("behaviour"); ap.add_argument("clip")
    ap.add_argument("--plate"); ap.add_argument("--box"); ap.add_argument("--weight", type=float, default=1.0)
    ap.add_argument("--tap", action="store_true"); ap.add_argument("--max-rms", type=float, default=12.0); ap.add_argument("--dry", action="store_true")
    ap.add_argument("--scale", type=float, default=1.0); ap.add_argument("--crf", type=int, default=34)
    a = ap.parse_args(argv)
    jp = R2 / f"{a.scene}.json"; j = json.loads(jp.read_text(encoding="utf-8")); W, H = j["size"]
    plate = np.asarray(Image.open(a.plate).convert("RGB").resize((W, H), Image.LANCZOS)) if a.plate else rest_picture(a.scene, j, W, H)
    fps = fps_of(a.clip); fr = frames_of(a.clip, W, H)
    fr, shift = align(fr, plate)
    if a.box:
        bx, by, bw, bh = map(float, a.box.split(","))
    else:
        h = next((h for h in j.get("hotspots", []) if h["id"] == a.actor), None)
        if not h:
            sys.exit(f"no hotspot named {a.actor!r} in {jp.name}: give --box x,y,w,h")
        bx, by, bw, bh = h["x"] - h["w"] / 4, h["y"] - h["h"] / 4, h["w"] * 1.5, h["h"] * 1.5
    X0, Y0, X1, Y1 = max(0, int(bx * W)), max(0, int(by * H)), min(W, int((bx + bw) * W)), min(H, int((by + bh) * H))
    inside = np.zeros((H, W), np.uint8); inside[Y0:Y1, X0:X1] = 1
    tone, shape = masks(fr[::2])
    al = alpha_of(tone, shape, keep_in=inside) * inside
    if al.max() < .5:
        sys.exit("nothing moves inside the actor's box: wrong clip, box or plate?")
    ys, xs = np.nonzero(al > .01)
    x0, x1 = max(0, xs.min() - 2) // 2 * 2, min(W, (xs.max() + 4) // 2 * 2)
    y0, y1 = max(0, ys.min() - 2) // 2 * 2, min(H, (ys.max() + 4) // 2 * 2)
    wreg = (al > .01).astype(np.float32)
    r0, r1 = rms(fr[0], plate, wreg), rms(fr[-1], plate, wreg)
    whole = rms(fr[0], plate, np.ones((H, W), np.float32))
    dur = round(len(fr) / fps, 2)
    rep = dict(frames=len(fr), fps=fps, dur=dur, shift_px=[round(shift[0], 2), round(shift[1], 2)], rms_first=round(r0, 2), rms_last=round(r1, 2),
               rms_whole_first=round(whole, 2), crop=[int(x0), int(y0), int(x1 - x0), int(y1 - y0)], cover=round(float((al > .01).mean()) * 100, 2))
    print(json.dumps(rep))
    if max(r0, r1) > a.max_rms:
        print(f"REJECTED: the first/last frame is {max(r0, r1):.1f} RMS from the plate in the actor's region (max {a.max_rms})")
        return 2
    blend = 3 if max(r0, r1) > BLEND_RMS else 0
    if a.dry:
        print(f"ok (dry): blend {blend}"); return 0
    out = R2 / a.scene / "actors"; out.mkdir(exist_ok=True)
    stem = f"{a.actor}-{a.behaviour}"
    crop = np.ascontiguousarray(fr[:, y0:y1, x0:x1])
    if a.scale != 1:
        sw, sh = max(2, round((x1 - x0) * a.scale / 2) * 2), max(2, round((y1 - y0) * a.scale / 2) * 2)
        crop = np.stack([cv2.resize(f, (sw, sh), interpolation=cv2.INTER_AREA) for f in crop])
    write(crop, out / f"{stem}.webm", "vp9", fps, a.crf); write(crop, out / f"{stem}.mp4", "h264", fps, a.crf)
    m = np.zeros((y1 - y0, x1 - x0, 4), np.uint8); m[..., :3] = 255; m[..., 3] = np.round(al[y0:y1, x0:x1] * 255)
    mi = Image.fromarray(m, "RGBA")   # half size: a smooth feather, stretched over the box by the CSS (mask-size 100%)
    mi.resize((max(1, mi.width // 2), max(1, mi.height // 2)), Image.LANCZOS).save(out / f"{stem}-m.webp", quality=80, method=6)
    r4 = lambda v: round(float(v), 4)
    act = j.setdefault("actors", {}).setdefault(a.actor, {"b": {}})
    act["b"][a.behaviour] = {"file": f"actors/{stem}", "box": [r4(x0 / W), r4(y0 / H), r4((x1 - x0) / W), r4((y1 - y0) / H)], "dur": dur,
                             "w": a.weight, "blend": blend, "rms": [round(r0, 1), round(r1, 1)]}
    if a.tap:
        act["tap"] = a.behaviour
    jp.write_text(json.dumps(j, separators=(",", ":")), encoding="utf-8")
    sz = {e: (out / f"{stem}.{e}").stat().st_size // 1024 for e in ("webm", "mp4")}
    print(f"wrote actors/{stem}.webm {sz['webm']} KB, .mp4 {sz['mp4']} KB, -m.webp; {jp.name} actors.{a.actor}.b.{a.behaviour} (blend {blend})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

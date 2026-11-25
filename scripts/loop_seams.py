"""Idle loops at the clip's own best loop point (2026-11-25), every scene moving freely.

alive_tails cut the last 4 s of each clip and cross-dissolved its end into its start for 1.5 s. Where a creature moves
(the room's cat turning its head, the moon's cat, the gift's raven), that long dissolve shows two poses at once. Here,
per scene:

  1. the loop point: every frame pair (i, j) of the clip (j - i = the idle's length, >= LMIN) is scored by a weighted
     difference, the creature / face regions (json hotspots cat, raven, owl, woman) weighing far more than the rest;
     the pair with the lowest score over the few frames of its seam wins (alive_tails' pair is scored the same way)
  2. the dissolve: per scene, the SHORTEST that does not show a hard cut (D = DMIN..DMAX frames, 0.25-0.8 s): the blend
     may add per frame no more than the clip's own brisk frame-to-frame change (p90 of its weighted steps)
  intro = clip[0:i]; idle = clip[i:j-D] + xfade(clip[j-D:j] -> clip[i-D:i])   (its last frame flows into its first,
  and its first frame is the one after the intro's last: no jump at the swap)

Nothing is masked or frozen: every creature moves through the whole idle (an earlier version held "ghosting" creatures
still; on the phone that froze the cat and cut the raven's flight at the patch's border). A seam that still blends two
poses needs a clip whose last frame equals its first (docs/REGEN_LIST.md).

Cinemagraph scenes (json hd.over, Sprint 1): every pixel outside the motion mask (1 - hd.webp's alpha) is frozen to
frame 0, as phaseb_cine did (the mask covers all that ever moves); their last.webp = the sharp still over the intro's
last frame.

    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.loop_seams --dry        # the scores only, all 12 scenes
    ... -m scripts.loop_seams [names]                                              # rebuild intro + idle + json + last.webp
Report: scripts/seam_check.py (ghosting at each loop seam, before / after; warns, never fails).
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from scripts.alive_tails import NAMES, FPS, enc, ffmpeg, source

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "chamber" / "room2"
AW = 180                         # analysis width (px)
CREATURES = {"cat": 1.0, "raven": 1.0, "owl": 1.0, "woman": .6}   # weight of each hotspot kind (x K over the background)
K = 12
PAD = .03                        # a hotspot box grown by this (of the width) on each side
IMIN, LMIN = 49, 60              # intro > 2 s (the tests; an arrival, not a blink), idle >= 2.5 s
DMIN, DMAX = 6, 19               # dissolve 0.25 .. 0.8 s
SEAM = 4                         # the frames around the seam scored for the pick
STEP_Q = 90                      # the clip's brisk frame-to-frame change: this percentile of its weighted steps
OLD = dict(src=96, diss=36)      # alive_tails' cut


def decode(path):
    import imageio_ffmpeg
    gen = imageio_ffmpeg.read_frames(str(path), output_params=["-map", "0:v:0", "-an"])
    meta = next(gen); W, H = meta["size"]
    return np.stack([np.frombuffer(b, np.uint8).reshape(H, W, 3) for b in gen])


def small(fr):
    h = round(AW * fr.shape[1] / fr.shape[2])
    return np.stack([cv2.GaussianBlur(cv2.resize(cv2.cvtColor(np.ascontiguousarray(f), cv2.COLOR_RGB2GRAY), (AW, h), interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), .8) for f in fr])


def regions(j, h, w):
    """[(id, weight, box mask h x w)] from the scene's hotspots"""
    out = []
    for s in j.get("hotspots", []):
        kind = s["id"].rstrip("0123456789")
        if kind not in CREATURES: continue
        x0, y0 = max(0, s["x"] - PAD), max(0, s["y"] - PAD * w / h)
        x1, y1 = min(1, s["x"] + s["w"] + PAD), min(1, s["y"] + s["h"] + PAD * w / h)
        m = np.zeros((h, w), np.float32); m[round(y0 * h):round(y1 * h), round(x0 * w):round(x1 * w)] = 1
        out.append((s["id"], CREATURES[kind], m))
    return out


TOP = .10                        # a region's score: the mean of its worst 10 % of pixels (a cat's eyes and ears, not its window)


def top(d):
    """d: (..., pixels) |differences| -> the mean of the worst TOP share of them"""
    k = max(1, round(d.shape[-1] * TOP))
    return np.partition(d, d.shape[-1] - k, axis=-1)[..., -k:].mean(-1)


def errors(g, regs):
    """E[a, b]: mean |g_a - g_b| over the frame; R[r, a, b]: the worst 10 % of it inside region r"""
    N = len(g); P = g.reshape(N, -1)
    sel = [m.ravel() > 0 for _, _, m in regs]
    E = np.zeros((N, N), np.float32); R = np.zeros((len(regs), N, N), np.float32)
    for a in range(N):
        d = np.abs(P - P[a])
        E[a] = d.mean(1)
        for r, s in enumerate(sel): R[r, a] = top(d[:, s])
    return E, R


def weighted(E, R, regs):
    w = np.array([wt for _, wt, _ in regs], np.float32) * K
    return (E + (R * w[:, None, None]).sum(0)) / (1 + w.sum())


def seam_cost(Ew, i, j, D):
    """the worst weighted difference of the pairs blended at the seam (clip[j-D+t] with clip[i-D+t])"""
    t = np.arange(D)
    return float(Ew[i - D + t, j - D + t].max())


def dissolve(Ew, i, j):
    """the shortest D (DMIN..DMAX) whose blend adds per frame no more than the clip's brisk step: no hard cut"""
    step = float(np.percentile(np.diag(Ew, 1), STEP_Q))
    for D in range(DMIN, min(DMAX, i) + 1):
        if seam_cost(Ew, i, j, D) / (D + 1) <= step: return D, step
    return min(DMAX, i), step


def pick(E, R, regs, n):
    Ew = weighted(E, R, regs)
    best = None
    for i in range(max(IMIN, SEAM), n - LMIN + 1):
        for j in range(i + LMIN, n + 1):
            c = seam_cost(Ew, i, j, SEAM)
            if best is None or c < best[0] - 1e-6: best = (c, i, j)
    _, i, j = best
    D, step = dissolve(Ew, i, j)
    return i, j, D, Ew, step


def report(E, R, regs, Ew, i, j, D):
    t = np.arange(D)
    r = {nm: round(float(R[k][i - D + t, j - D + t].max()), 2) for k, (nm, _, _) in enumerate(regs)}
    return dict(i=i, j=j, D=D, w=round(seam_cost(Ew, i, j, D), 2), bg=round(float(E[i - D + t, j - D + t].max()), 2), regions=r)


def write(frames, path, codec):
    H, W = frames.shape[1:3]
    p = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          *enc(codec), "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    p.stdin.write(np.ascontiguousarray(frames).tobytes()); p.stdin.close(); p.wait()
    assert p.returncode == 0, path
    return path.stat().st_size


def frames(name, fr, i, j, D, j_json):
    """intro, idle, last (float32)"""
    H, W = fr.shape[1:3]
    t = ((np.arange(D, dtype=np.float32) + 1) / (D + 1))[:, None, None, None]
    blend = fr[j - D:j].astype(np.float32) * (1 - t) + fr[i - D:i].astype(np.float32) * t
    idle = np.concatenate([fr[i:j - D].astype(np.float32), blend])
    intro = fr[:i].astype(np.float32)
    hd = j_json.get("hd") or {}
    last = intro[-1]
    if hd.get("over"):   # a cinemagraph: outside the motion mask, frame 0 (hidden under the sharp still)
        im = Image.open(OUT / name / hd["file"]); im.load()
        rgba = np.asarray(im.convert("RGBA").resize((W, H), Image.LANCZOS)).astype(np.float32)
        a = 1 - rgba[..., 3] / 255                                     # the motion mask
        wv = np.clip(a * 20, 0, 1)[..., None]; f0 = fr[0].astype(np.float32)
        intro = intro * wv + f0 * (1 - wv); idle = idle * wv + f0 * (1 - wv)
        A = a[..., None]; last = rgba[..., :3] * (1 - A) + intro[-1] * A
    return intro, idle, last


def build(name, fr, i, j, D, j_json):
    intro, idle, last = frames(name, fr, i, j, D, j_json)
    q = lambda x: np.clip(x + .5, 0, 255).astype(np.uint8)
    o = OUT / name; sizes = {}
    for codec, ext in (("h264", "mp4"), ("vp9", "webm")):
        sizes[f"{name}.{ext}"] = write(q(intro), o / f"{name}.{ext}", codec)
        sizes[f"{name}-idle.{ext}"] = write(q(idle), o / f"{name}-idle.{ext}", codec)
    Image.fromarray(q(last)).save(o / "last.webp", "WEBP", quality=82, method=6)
    sizes["last.webp"] = (o / "last.webp").stat().st_size
    j_json["video"].update(dur=round(i / FPS, 3), idle={"file": f"{name}-idle", "dur": round((j - i) / FPS, 3), "mid": round((j - D - i) / FPS, 3),
                                                         "blend": round(D / FPS, 3), "out": round((j - D) / FPS, 3), "in": round((i - D) / FPS, 3)})
    (OUT / f"{name}.json").write_text(json.dumps(j_json, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return dict(sizes=sizes)


def run(name, tmp, dry):
    jf = OUT / f"{name}.json"; jj = json.loads(jf.read_text(encoding="utf-8"))
    fr = decode(source(name, tmp)); n = len(fr)
    g = small(fr)
    regs = regions(jj, *g.shape[1:])
    E, R = errors(g, regs)
    i, j, D, Ew, step = pick(E, R, regs, n)
    old = report(E, R, regs, Ew, n - OLD["src"] + OLD["diss"], n, OLD["diss"])
    new = report(E, R, regs, Ew, i, j, D)
    new["step"] = round(step, 2)
    print(name, f"{n} frames", "old", old, "\n   new", new, flush=True)
    if not dry:
        new.update(build(name, fr, i, j, D, jj))
        print("   built", {k: v // 1024 for k, v in new["sizes"].items()}, flush=True)
    return dict(old=old, new=new)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry" in sys.argv
    res = {}
    with tempfile.TemporaryDirectory() as t:
        for nm in args or NAMES:
            res[nm] = run(nm, Path(t), dry)
    out = ROOT / "dist" / "motion" / "loop_seams.json"; out.parent.mkdir(parents=True, exist_ok=True)
    prev = json.loads(out.read_text()) if out.exists() else {}
    prev.update(res); out.write_text(json.dumps(prev, indent=1), encoding="utf-8")

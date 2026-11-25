"""Idle loops without ghosts (2026-11-25): every scene's idle tail is cut at the clip's own best loop point.

alive_tails cut the last 4 s of each clip and cross-dissolved its end into its start for 1.5 s. Where a creature moves
(the room's cat turning its head, the moon's cat, the gift's raven), that dissolve shows two poses at once: the old eyes
stay visible while the new head is already there. Here, per scene:

  1. the loop point: every frame pair (i, j) of the clip (j - i = the idle's length, >= LMIN) is scored by a weighted
     difference, the creature / face regions (json hotspots cat, raven, owl, woman) weighing far more than the rest;
     the pair with the lowest score over the few frames of its seam wins, plus REST x the creatures' own motion at
     frame i (a creature held still stops there: better at rest than mid-turn); alive_tails' pair is scored the same way
  2. the dissolve: as short as hides the cut (D = DMIN..DMAX frames, 0.17-0.5 s): the blend may add per frame no more
     than the clip's own median frame-to-frame change
  3. a creature region whose two poses still differ in the dissolve (> GHOST) is not blended: it stays still for the
     whole idle (the intro's last pose, a feathered patch), so it can never be doubled
  intro = clip[0:i]; idle = clip[i:j-D] + xfade(clip[j-D:j] -> clip[i-D:i])   (its last frame flows into its first,
  and its first frame is the one after the intro's last: no jump at the swap)

Cinemagraph scenes (json hd.over, Sprint 1): every pixel outside the motion mask (1 - hd.webp's alpha) is frozen to
frame 0, as phaseb_cine did; their last.webp = the sharp still over the intro's last frame.

    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.loop_seams --dry        # the scores only, all 12 scenes
    ... -m scripts.loop_seams [names]                                              # rebuild intro + idle + json + last.webp
Check: scripts/seam_check.py (ghosting at each loop seam, before / after).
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
DMIN, DMAX = 6, 12               # dissolve 0.25 .. 0.5 s
SEAM = 4                         # the frames around the seam scored for the pick
REST = 10                        # the pick also wants the creatures at rest at frame i (a held one stops there)
GHOST = 4.5                      # a region whose dissolve frames stray this far from every real frame (seam_check's measure,
                                 # before the codec; the check fails above 6): kept still
FEATHER = 10                     # px at 720: a still patch's soft edge
EASE = 6                         # frames: a held creature settles into its pose (no dead stop mid-turn)
OLD = dict(src=96, diss=36)      # alive_tails' cut


def decode(path):
    import imageio_ffmpeg
    gen = imageio_ffmpeg.read_frames(str(path), output_params=["-map", "0:v:0", "-an"])
    meta = next(gen); W, H = meta["size"]
    return np.stack([np.frombuffer(b, np.uint8).reshape(H, W, 3) for b in gen])


def small(fr):
    h = round(AW * fr.shape[1] / fr.shape[2])
    return np.stack([cv2.GaussianBlur(cv2.resize(cv2.cvtColor(np.ascontiguousarray(f), cv2.COLOR_RGB2GRAY), (AW, h), interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), .8) for f in fr])


def cameras(fr, regs):
    """a drifting camera (tarot's slow push-in): T[f] maps frame f onto frame 0 (similarity from SIFT on the half-size
    frame, the creature regions masked out, then a smooth cubic path through them: no jitter); None when the camera is
    locked (< 2 px at the corners over the clip)"""
    H, W = fr.shape[1:3]; h, w = H // 2, W // 2
    mask = np.full((h, w), 255, np.uint8)
    for _, _, m in regs: mask[cv2.resize(m, (w, h), interpolation=cv2.INTER_NEAREST) > 0] = 0
    sift = cv2.SIFT_create(3000); gray = lambda f: cv2.cvtColor(cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    k0, d0 = sift.detectAndCompute(gray(fr[0]), mask)
    def to0(f):
        k1, d1 = sift.detectAndCompute(gray(f), mask)
        m = cv2.BFMatcher().knnMatch(d1, d0, k=2); gd = [a for a, b in m if a.distance < .75 * b.distance]
        M, _ = cv2.estimateAffinePartial2D(np.float32([k1[a.queryIdx].pt for a in gd]), np.float32([k0[a.trainIdx].pt for a in gd]),
                                           method=cv2.RANSAC, ransacReprojThreshold=1.0, maxIters=5000)
        M = M.copy(); M[:, 2] *= 2; return np.vstack([M, [0, 0, 1]])
    corners = np.float32([[0, 0, 1], [W, 0, 1], [0, H, 1], [W, H, 1]]).T
    moved = lambda T: float(np.abs((T @ corners)[:2] - corners[:2]).max())
    if max(moved(to0(fr[len(fr) // 2])), moved(to0(fr[-1]))) < 2: return None
    raw = np.stack([to0(f) for f in fr]); x = np.arange(len(fr))
    par = [np.polyval(np.polyfit(x, raw[:, r, c], 3), x) for r, c in ((0, 0), (1, 0), (0, 2), (1, 2))]   # s cos, s sin, tx, ty
    T = np.zeros_like(raw); T[:, 2, 2] = 1
    T[:, 0, 0], T[:, 1, 0], T[:, 0, 2], T[:, 1, 2] = par; T[:, 1, 1] = T[:, 0, 0]; T[:, 0, 1] = -T[:, 1, 0]
    return T


def onto(f, T):
    """frame f warped by the 3x3 similarity T (edges: the nearest pixels, a few px at most)"""
    return cv2.warpAffine(np.ascontiguousarray(f), T[:2], (f.shape[1], f.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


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


def pick(E, R, regs, n):
    Ew = weighted(E, R, regs)
    best = None
    for i in range(max(IMIN, SEAM), n - LMIN + 1):
        for j in range(i + LMIN, n + 1):
            c = seam_cost(Ew, i, j, SEAM) + REST * max(Ew[i - 2, i - 1], Ew[i - 1, i])   # + where the creatures stop (a held one holds frame i)
            if best is None or c < best[0] - 1e-6: best = (c, i, j)
    _, i, j = best
    step = float(np.median(np.diag(E, 1)))           # the clip's own frame-to-frame change
    bg = float(max(E[i - SEAM + t, j - SEAM + t] for t in range(SEAM)))
    D = int(np.clip(np.ceil(bg / max(step, .3)), DMIN, min(DMAX, i)))
    return i, j, D, Ew, step


def report(E, R, regs, Ew, i, j, D):
    t = np.arange(D)
    r = {nm: round(float(R[k][i - D + t, j - D + t].max()), 2) for k, (nm, _, _) in enumerate(regs)}
    return dict(i=i, j=j, D=D, w=round(seam_cost(Ew, i, j, D), 2), bg=round(float(E[i - D + t, j - D + t].max()), 2), regions=r)


def still_mask(regs, still, H, W):
    """the regions kept still, at full size, feathered"""
    m = np.zeros((H, W), np.float32)
    for nm, _, b in regs:
        if nm in still: m = np.maximum(m, b if b.shape == (H, W) else cv2.resize(b, (W, H), interpolation=cv2.INTER_NEAREST))
    if not m.any(): return None
    d = cv2.distanceTransform((m < .5).astype(np.uint8), cv2.DIST_L2, 5)
    t = np.clip(1 - d / FEATHER, 0, 1)
    return (t * t * (3 - 2 * t))[..., None].astype(np.float32)


def write(frames, path, codec):
    H, W = frames.shape[1:3]
    p = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          *enc(codec), "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    p.stdin.write(np.ascontiguousarray(frames).tobytes()); p.stdin.close(); p.wait()
    assert p.returncode == 0, path
    return path.stat().st_size


def ghost(intro, idle, m, sel):
    """the worst of the idle's dissolve frames (idle[m:]) against its nearest real frame (the intro, idle[:m]), in one region
    (sel: its pixels): small grey frames (small()); the measure of seam_check"""
    R = np.concatenate([intro, idle[:m]])[:, sel]
    return max(float(top(np.abs(R - t)).min()) for t in idle[m:, sel])


def frames(name, fr, i, j, D, still, regs, j_json, raw):
    """intro, idle, last (float32): fr: the idle's source frames (camera-locked when the clip drifts); raw: the clip as it is"""
    H, W = fr.shape[1:3]
    t = ((np.arange(D, dtype=np.float32) + 1) / (D + 1))[:, None, None, None]
    blend = fr[j - D:j].astype(np.float32) * (1 - t) + fr[i - D:i].astype(np.float32) * t
    idle = np.concatenate([fr[i:j - D].astype(np.float32), blend])
    sm = still_mask(regs, still, H, W)
    if sm is not None:   # the creature settles (EASE frames) into the pose of the idle's first frame and holds it
        e = np.clip(np.arange(len(idle), dtype=np.float32) / EASE, 0, 1); e = (e * e * (3 - 2 * e))[:, None, None, None]
        idle = idle * (1 - sm * e) + fr[i].astype(np.float32) * (sm * e)
    intro = raw[:i].astype(np.float32)
    hd = j_json.get("hd") or {}
    last = intro[-1]
    if hd.get("over"):   # a cinemagraph: outside the motion mask, frame 0 (hidden under the sharp still)
        im = Image.open(OUT / name / hd["file"]); im.load()
        rgba = np.asarray(im.convert("RGBA").resize((W, H), Image.LANCZOS)).astype(np.float32)
        a = 1 - rgba[..., 3] / 255                                     # the motion mask
        wv = np.clip(a * 20, 0, 1)[..., None]; f0 = raw[0].astype(np.float32)
        intro = intro * wv + f0 * (1 - wv); idle = idle * wv + f0 * (1 - wv)
        A = a[..., None]; last = rgba[..., :3] * (1 - A) + intro[-1] * A
    return intro, idle, last


def build(name, fr, i, j, D, regs, j_json, raw):
    """the idle without still patches first; a region whose seam would ghost (> GHOST) is then held still"""
    intro, idle, last = frames(name, fr, i, j, D, set(), regs, j_json, raw)
    si, sd = small(intro), small(idle)
    m = j - D - i; h, w = sd.shape[1:]
    gh = {nm: round(ghost(si, sd, m, cv2.resize(b, (w, h), interpolation=cv2.INTER_NEAREST).ravel().reshape(h, w) > 0), 2) for nm, _, b in regs}
    still = {nm for nm, v in gh.items() if v > GHOST}
    if still: intro, idle, last = frames(name, fr, i, j, D, still, regs, j_json, raw)
    q = lambda x: np.clip(x + .5, 0, 255).astype(np.uint8)
    o = OUT / name; sizes = {}
    for codec, ext in (("h264", "mp4"), ("vp9", "webm")):
        sizes[f"{name}.{ext}"] = write(q(intro), o / f"{name}.{ext}", codec)
        sizes[f"{name}-idle.{ext}"] = write(q(idle), o / f"{name}-idle.{ext}", codec)
    Image.fromarray(q(last)).save(o / "last.webp", "WEBP", quality=82, method=6)
    sizes["last.webp"] = (o / "last.webp").stat().st_size
    j_json["video"].update(dur=round(i / FPS, 3), idle={"file": f"{name}-idle", "dur": round((j - i) / FPS, 3), "mid": round((j - D - i) / FPS, 3),
                                                         "blend": round(D / FPS, 3), "out": round((j - D) / FPS, 3), "in": round((i - D) / FPS, 3),
                                                         **({"still": sorted(still)} if still else {})})
    (OUT / f"{name}.json").write_text(json.dumps(j_json, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return dict(sizes=sizes, ghost_unheld=gh, still=sorted(still))


def run(name, tmp, dry):
    jf = OUT / f"{name}.json"; jj = json.loads(jf.read_text(encoding="utf-8"))
    fr = decode(source(name, tmp)); n = len(fr)
    T = cameras(fr, regions(jj, *fr.shape[1:3]))
    g = small(fr if T is None else np.stack([onto(f, t) for f, t in zip(fr, T)]))   # scored as if the camera were locked
    regs = regions(jj, *g.shape[1:])
    E, R = errors(g, regs)
    i, j, D, Ew, step = pick(E, R, regs, n)
    old = report(E, R, regs, Ew, n - OLD["src"] + OLD["diss"], n, OLD["diss"])
    new = report(E, R, regs, Ew, i, j, D)
    new["step"] = round(step, 2); new["locked"] = T is not None
    print(name, f"{n} frames", "old", old, "\n   new", new, flush=True)
    if not dry:
        idle_src = fr
        if T is not None:   # the idle with the camera held where the intro ends (frame i): its loop and its still patches line up
            Ti = np.linalg.inv(T[i])
            idle_src = np.concatenate([fr[:i - D], np.stack([onto(f, Ti @ t) for f, t in zip(fr[i - D:], T[i - D:])])])
        new.update(build(name, idle_src, i, j, D, regions(jj, *fr.shape[1:3]), jj, fr))
        print("   built", {k: v for k, v in new.items() if k in ("ghost_unheld", "still")}, {k: v // 1024 for k, v in new["sizes"].items()}, flush=True)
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

"""A rescued "delta" clip on top of a scene's CURRENT rest picture (from D:/AST/art-reference/_tmp/delta/delta.py, 2026-11-27).

    <astro-tools venv>\\Scripts\\python -m scripts.delta_clip <clip> <scene> [out.mp4]
      clip: D:/AST/art-reference/video2/<clip>-loop.mp4.mp4 (a Veo loop made from the scene's rest picture)
      out:  default D:/AST/art-reference/video2/delta/<clip>-d-loop.mp4.mp4

The clip is ECC-aligned (affine) to room2/<scene>/last.webp; baseline B = mean of its first 3 and last 3 frames; motion
mask M from max |frame - B|; out = rest + M * ramp * (frame - B), ramp 0 -> 1 -> 0 over 12 frames at each end, so the
clip starts and ends exactly on the rest picture (then scripts/actor_patch.py crops it to a patch).
Where frozen_rest.py cleaned the rest picture (check-videos/frozen/<scene>-last-orig.webp differs from last.webp) the
clip's baseline still holds the old smoke: there only what the clip ADDS is kept (no dark "anti-smoke" ghost).
"""
import subprocess
import sys
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
R2 = ROOT / "static" / "chamber" / "room2"
ART = Path(r"D:/AST/art-reference/video2")
W, H = 720, 1280
FF = imageio_ffmpeg.get_ffmpeg_exe()


def frames(path):
    p = subprocess.Popen([FF, "-v", "error", "-i", str(path), "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.wait()


def estimate_warp(f0, R):
    g = lambda a: cv2.GaussianBlur(cv2.cvtColor(a, cv2.COLOR_RGB2GRAY), (0, 0), 2).astype(np.float32)
    a = cv2.resize(g(f0), (W // 2, H // 2)); b = cv2.resize(g(R), (W // 2, H // 2))
    warp = np.eye(2, 3, dtype=np.float32)
    try:
        _, warp = cv2.findTransformECC(b, a, warp, cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-6), None, 5)
    except cv2.error as e:
        print("ECC failed", e)
    warp = warp.copy(); warp[:, 2] *= 2
    return warp


def run(clip, scene, out, tau1=10, tau2=26, ramp=12):
    R = np.asarray(Image.open(R2 / scene / "last.webp").convert("RGB").resize((W, H), Image.LANCZOS))
    src = ART / f"{clip}-loop.mp4.mp4"
    warp = estimate_warp(next(frames(src)), R)
    al = lambda f: cv2.warpAffine(f, warp, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    allf = [al(f) for f in frames(src)]
    N = len(allf)
    B = (np.mean(allf[:3], axis=0) + np.mean(allf[-3:], axis=0)) / 2
    mx = np.zeros((H, W), np.float32)
    for f in allf:
        mx = np.maximum(mx, cv2.GaussianBlur(np.abs(f.astype(np.float32) - B).max(axis=2), (0, 0), 2.5))
    M = cv2.GaussianBlur(np.clip((mx - tau1) / (tau2 - tau1), 0, 1), (0, 0), 5)[:, :, None]
    orig = ROOT / "check-videos" / "frozen" / f"{scene}-last-orig.webp"
    C = None
    if orig.exists():   # the cleaned region: where the rest picture lost smoke
        O = np.asarray(Image.open(orig).convert("RGB").resize((W, H), Image.LANCZOS), np.float32)
        C = cv2.GaussianBlur(np.clip((np.abs(O - R.astype(np.float32)).max(2) - 3) / 10, 0, 1), (0, 0), 6)[:, :, None]
    Rf = R.astype(np.float32)
    enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-c:v", "libx264", "-crf", "14",
                            "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    for t, f in enumerate(allf):
        r = min(1.0, t / ramp, (N - 1 - t) / ramp)
        d = f.astype(np.float32) - B
        if C is not None:
            d = d * (1 - C) + np.maximum(d, 0) * C
        enc.stdin.write(np.clip(Rf + M * r * d, 0, 255).astype(np.uint8).tobytes())
    enc.stdin.close(); enc.wait()
    print(f"{clip}: warp {np.round(warp, 3).tolist()} frames {N} motion-area {float((M > .5).mean()) * 100:.1f}%"
          f"{' cleaned-region guard on' if C is not None else ''} -> {out}")


if __name__ == "__main__":
    c, s = sys.argv[1], sys.argv[2]
    run(c, s, Path(sys.argv[3]) if len(sys.argv) > 3 else ART / "delta" / f"{c}-d-loop.mp4.mp4")

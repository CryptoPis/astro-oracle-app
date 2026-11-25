r"""Idle tails: real motion, and the jump at the loop point and at the intro->tail swap (mean |dY| per pixel, 0..255).

    %LOCALAPPDATA%\astro-tools\Scripts\python -m scripts.alive_measure
"""
import json
import cv2
import numpy as np
from scripts.alive_tails import NAMES, OUT


def frames(p):
    c = cv2.VideoCapture(str(p)); out = []
    while True:
        ok, f = c.read()
        if not ok: break
        out.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32))
    return out


def d(a, b): return float(np.abs(a - b).mean())


if __name__ == "__main__":
    worst = 0
    for n in NAMES:
        for ext in ("mp4", "webm"):
            t, i = frames(OUT / n / f"{n}-idle.{ext}"), frames(OUT / n / f"{n}.{ext}")
            step = [d(t[k], t[k + 1]) for k in range(len(t) - 1)]
            loop, seam = d(t[-1], t[0]), d(i[-1], t[0])
            mot = d(t[0], t[len(t) // 2])
            if ext == "mp4": worst = max(worst, loop)
            print(f"{n:7s}{ext:5s} frames {len(t)} step med {np.median(step):.2f} max {max(step):.2f} | loop {loop:.2f} | swap {seam:.2f} | motion(0 vs mid) {mot:.2f}")
    print("max loop-point diff (mp4):", round(worst, 2))

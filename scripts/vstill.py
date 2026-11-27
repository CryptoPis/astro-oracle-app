"""Still stretches in a recorded check video (living_check mobile): every run of >= 2 s in which no cell of a 6 x 12 grid
changes its mean grey by more than T (0-255) against the last frame that changed.

    python scripts/vstill.py a.webm        # prints JSON [[start_s, seconds], ...]

Needs OpenCV (cv2). living_check imports it when its Python has cv2, else runs this file with $LV_CV (default: the
dev PC's D:/AST/tools/sr-venv Python, which has it).
"""
import json
import sys

T, COLS, ROWS, MIN = 0.12, 6, 12, 2.0


def runs(path, since=0.0):
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    ref, ref_i, i, out = None, 0, 0, []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        g = cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (COLS * 20, ROWS * 20), interpolation=cv2.INTER_AREA).astype(np.float32)
        g = g.reshape(ROWS, 20, COLS, 20).mean((1, 3))
        if i / fps < since:
            ref, ref_i = g, i
        elif np.abs(g - ref).max() > T:
            if (i - ref_i) / fps >= MIN:
                out.append([round(ref_i / fps, 1), round((i - ref_i) / fps, 1)])
            ref, ref_i = g, i
        i += 1
    if ref is not None and (i - ref_i) / fps >= MIN:
        out.append([round(ref_i / fps, 1), round((i - ref_i) / fps, 1)])
    return out


if __name__ == "__main__":
    print(json.dumps(runs(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.0)))

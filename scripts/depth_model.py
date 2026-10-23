"""Depth of a painting, for the living paintings' 2.5D parallax (build time only; nothing of this runs in the app).

Depth Anything V2 Small (Apache-2.0), quantized ONNX, run on the CPU with onnxruntime. Neither the model nor the runtime is a
dependency of the app: install them in a separate tool environment and point the build at the model file:

    python -m venv .depthenv && .depthenv\\Scripts\\pip install onnxruntime==1.20.1 numpy pillow
    curl -L -o %LOCALAPPDATA%\\astro-depth\\depth_anything_v2_small_q.onnx ^
      https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model_quantized.onnx
    .depthenv\\Scripts\\python -m scripts.scene_assets --art D:/AST/art-reference

Without them the build falls back to a coarse hand-made depth (`coarse`): far at the top and in the dark, near at the
bottom and in the light, the hero object pulled forward. Output: HxW float32, 0 = far, 1 = near.
"""
import os
from pathlib import Path

import numpy as np
from PIL import Image

MODEL = Path(os.environ.get("ASTRO_DEPTH_MODEL", Path(os.environ.get("LOCALAPPDATA", Path.home())) / "astro-depth" / "depth_anything_v2_small_q.onnx"))
SIDE = 518                                    # the model's input side (a multiple of its 14 px patches)
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)
_session = None


def available() -> bool:
    try:
        import onnxruntime  # noqa: F401
    except Exception:
        return False
    return MODEL.exists()


def _run(a: np.ndarray) -> np.ndarray:
    global _session
    import onnxruntime as ort
    if _session is None:
        _session = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    h, w = a.shape[:2]
    k = SIDE / max(h, w)
    ih, iw = max(14, round(h * k / 14) * 14), max(14, round(w * k / 14) * 14)
    x = np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((iw, ih), Image.BICUBIC), np.float32) / 255
    x = ((x - MEAN) / STD).transpose(2, 0, 1)[None].astype(np.float32)
    name = _session.get_inputs()[0].name
    d = _session.run(None, {name: x})[0][0]          # relative inverse depth: larger = nearer
    d = np.asarray(Image.fromarray(d.astype(np.float32), "F").resize((w, h), Image.BICUBIC), np.float32)
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    return np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)


def coarse(a: np.ndarray, anchor=(0.5, 0.5), size=0.4) -> np.ndarray:
    """A hand-made stand-in: a vertical ramp, the light a little nearer, an ellipse round the hero object nearest."""
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    ramp = 0.25 + 0.55 * (y / h)
    lum = (a[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32))
    ex, ey = anchor[0] * w, anchor[1] * h
    r = ((x - ex) / (size * h * 0.6)) ** 2 + ((y - ey) / (size * h * 0.55)) ** 2
    hero = np.clip(1.2 - r, 0, 1) * 0.35
    return np.clip(ramp + 0.12 * (lum - 0.3) + hero, 0, 1)


def depth(a: np.ndarray, anchor=(0.5, 0.5), size=0.4) -> tuple[np.ndarray, str]:
    """(depth, how): the model's when it is installed, the coarse one otherwise."""
    if available():
        try:
            return _run(a), "depth-anything-v2-small"
        except Exception as e:   # a broken runtime must not stop the build
            print("depth model failed, using the coarse depth:", e)
    return coarse(a, anchor, size), "coarse"

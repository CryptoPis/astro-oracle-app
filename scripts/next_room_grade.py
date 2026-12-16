"""The live room (/next, the white-owl set) without its door, in the polished colours (owner, 2026-12-16, option A).

    python -m scripts.next_room_grade          # then: python -m scripts.build_next

No new footage and no Flow credits: the clips the room already plays, re-encoded.
- colour: one 3D LUT (grade()) on the poster and every room loop alike, so they still meet frame for frame: warm browns
  a little calmer, indigo in the mid shadows (black stays black), soft gold in the lights, a gentle S-curve
- the door: its iron ring hung into the room over the tarot table; a still patch of the tablecloth behind it (the
  poster's own pixels, mirrored, feathered) covers it on every frame. The jambs themselves go off screen in the
  layout (room3.json `zoom`, living.js layout)
- writes static/next/media/<name>-a.<sha10>.<ext> and points scripts/next_media.json's room (loops, poster, lq, speed,
  baked) at them; the old files stay until nothing points at them
"""
import base64
import hashlib
import io
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "static" / "next" / "media"
CFG = ROOT / "scripts" / "next_media.json"
RING = ((52, 880), (40, 112))   # the iron ring in the 720 x 1280 frame: centre, half axes (px)


def grade(a):
    """a: float RGB in 0..1 (any shape ... x 3) -> the room's colours."""
    lum = a @ np.array([.299, .587, .114], np.float32)
    mx, mn = a.max(-1), a.min(-1)
    d = np.where(mx - mn > 1e-6, mx - mn, 1)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    hue = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    hue = np.where(mx - mn > 1e-6, hue, 0)
    orange = np.clip(1 - np.abs(hue - 28) / 25, 0, 1)
    gray = lum[..., None]
    a = gray + (a - gray) * (1 - .28 * orange)[..., None]
    sh = (np.clip(1 - lum / .45, 0, 1) * np.clip(lum / .1, 0, 1))[..., None]   # the mid shadows: black stays black
    hi = np.clip((lum - .55) / .45, 0, 1)[..., None]
    a = a + sh * np.array([.019, -.0076, .0855]) + hi * np.array([.03, .015, -.02])
    a = np.clip(a, 0, 1)
    a = a + .1 * (a - .5) * (1 - np.abs(2 * a - 1))
    return np.clip(a, 0, 1) ** 1.06


def cube(path, n=33):
    v = np.linspace(0, 1, n, dtype=np.float32)
    b, g, r = np.meshgrid(v, v, v, indexing="ij")   # .cube: red changes fastest
    out = grade(np.stack([r, g, b], -1).reshape(-1, 3))
    path.write_text(f"LUT_3D_SIZE {n}\n" + "\n".join(f"{x:.6f} {y:.6f} {z:.6f}" for x, y, z in out), encoding="ascii")


def patch(poster, path):
    """The tablecloth right of the ring, mirrored over it (inpainting pulled the door post's brown in), feathered."""
    a = np.asarray(poster.convert("RGB")).copy()
    (cx, cy), (rx, ry) = RING
    x1, y0, y1 = cx + rx, cy - ry, cy + ry
    a[y0:y1, :x1] = a[y0:y1, x1:2 * x1][:, ::-1]
    m = Image.new("L", poster.size, 0)
    ImageDraw.Draw(m).rectangle((0, y0 + 10, x1 - 10, y1 - 10), fill=255)
    al = m.filter(ImageFilter.GaussianBlur(8))
    rgba = Image.fromarray(a).convert("RGBA"); rgba.putalpha(al)
    rgba.save(path)
    return Image.alpha_composite(poster.convert("RGBA"), rgba).convert("RGB")


def hashed(tmp_file, stem, ext):
    data = tmp_file.read_bytes()
    out = MEDIA / f"{stem}-a.{hashlib.sha256(data).hexdigest()[:10]}.{ext}"
    out.write_bytes(data)
    return "/static/next/media/" + out.name


def main():
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    room = cfg["room"]
    if any("-a." in u for u in room["loops"] + [room["poster"]]):
        raise SystemExit("the room is graded already (next_media.json room points at -a. files)")
    path = lambda u: MEDIA / u.rsplit("/", 1)[1]
    stem = lambda u: u.rsplit("/", 1)[1].split(".")[0]
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        cube(tmp / "room.cube")
        poster = patch(Image.open(path(room["poster"])), tmp / "ring.png")
        p = Image.fromarray((grade(np.asarray(poster).astype(np.float32) / 255) * 255).round().astype(np.uint8))
        p.save(tmp / "poster.webp", "WEBP", quality=82)
        new = {room["poster"]: hashed(tmp / "poster.webp", stem(room["poster"]), "webp")}
        buf = io.BytesIO(); p.resize((36, 64), Image.LANCZOS).save(buf, "WEBP", quality=50)
        cfg["lq"]["room"] = "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()
        vf = f"[0:v][1:v]overlay=0:0,lut3d=file={tmp / 'room.cube'}:interp=tetrahedral,format=yuv420p"
        for u in dict.fromkeys(room["loops"]):
            out = tmp / "clip.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path(u)), "-i", str(tmp / "ring.png"), "-filter_complex", vf,
                            "-an", "-c:v", "libx264", "-profile:v", "high", "-crf", "28", "-preset", "slow", "-maxrate", "1200k",
                            "-bufsize", "2400k", "-movflags", "+faststart", str(out)], check=True)
            new[u] = hashed(out, stem(u), "mp4")
    room["loops"] = [new[u] for u in room["loops"]]
    room["poster"] = new[room["poster"]]
    cfg["speed"] = {new.get(k, k): v for k, v in cfg["speed"].items()}
    cfg["baked"] = [new.get(k, k) for k in cfg["baked"]]
    CFG.write_text(json.dumps(cfg, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for old, u in new.items():
        print(f"{old.rsplit('/', 1)[1]} {path(old).stat().st_size // 1024} KB -> {u.rsplit('/', 1)[1]} {path(u).stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()

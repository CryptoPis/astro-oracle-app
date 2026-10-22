"""Photo practices (aura, coffee): the phone-side preparation of a photo (frontend/app.html, PHOTO_PREP), run by Node
on JPEGs written by Pillow, and the camera flow's wiring.

- exifOrientation reads the EXIF orientation of real JPEGs (both byte orders), and 1 for none / not a JPEG / truncated;
- orient() draws every one of the eight orientations upright: each stored pixel lands where the upright image has it;
- fitSize never enlarges and keeps the long side at most 1280;
- every photo practice offers "Take photo" (live camera, else the phone's camera through <input capture>, facing the
  right way) and "From gallery", then Retake / Use photo; the camera is released when closed or hidden.
"""
import io
import json
import shutil
import struct
import subprocess
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "frontend" / "app.html"
NODE = shutil.which("node")
INVERSE = {1: None, 2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180, 4: Image.Transpose.FLIP_TOP_BOTTOM,
           5: Image.Transpose.TRANSPOSE, 6: Image.Transpose.ROTATE_90, 7: Image.Transpose.TRANSVERSE, 8: Image.Transpose.ROTATE_270}


def prep_src() -> str:
    s = APP.read_text(encoding="utf-8")
    return s[s.index("/* PHOTO_PREP"):s.index("/* /PHOTO_PREP */")]


def node(js: str):
    if not NODE:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, "--input-type=module"], input=prep_src() + "\n" + js, capture_output=True, text=True, timeout=30, encoding="utf-8")
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def jpeg(o: int, size=(4, 2), img=None) -> bytes:
    im = img or Image.new("RGB", size, (200, 30, 30))
    buf = io.BytesIO()
    if o:
        ex = im.getexif(); ex[0x0112] = o; im.save(buf, "JPEG", exif=ex.tobytes())
    else:
        im.save(buf, "JPEG")
    return buf.getvalue()


def other_order(data: bytes) -> bytes:
    """the same JPEG with its EXIF block rewritten in the other byte order (Pillow writes Motorola, many phones Intel)"""
    i = data.index(b"Exif\x00\x00") + 6
    tiff = data[i:]
    src = "<" if tiff[:2] == b"II" else ">"
    dst, mark = (">", b"MM") if src == "<" else ("<", b"II")
    n = struct.unpack_from(src + "H", tiff, 8)[0]
    out = mark + struct.pack(dst + "HI", 42, 8) + struct.pack(dst + "H", n)
    for k in range(n):
        tag, typ, cnt = struct.unpack_from(src + "HHI", tiff, 10 + 12 * k)
        if typ == 3 and cnt == 1:   # a SHORT is stored left-aligned in the 4-byte value
            out += struct.pack(dst + "HHI", tag, typ, cnt) + struct.pack(dst + "HH", struct.unpack_from(src + "H", tiff, 18 + 12 * k)[0], 0)
        else:
            out += struct.pack(dst + "HHI", tag, typ, cnt) + struct.pack(dst + "I", struct.unpack_from(src + "I", tiff, 18 + 12 * k)[0])
    out += struct.pack(dst + "I", 0)
    seg = data.rindex(b"\xff\xe1", 0, i)
    seg_len = struct.unpack_from(">H", data, seg + 2)[0]
    return data[:seg] + b"\xff\xe1" + struct.pack(">H", 2 + 6 + len(out)) + b"Exif\x00\x00" + out + data[seg + 2 + seg_len:]


def test_exif_orientation_of_real_jpegs():
    cases = {f"pil{o}": list(jpeg(o)) for o in range(1, 9)}
    cases.update({f"other{o}": list(other_order(jpeg(o))) for o in (3, 6, 8)})   # both byte orders
    cases.update({"none": list(jpeg(0)), "png": list(b"\x89PNG\r\n\x1a\n" + bytes(40)), "short": list(jpeg(6)[:30]), "empty": []})
    r = node(f"const C = {json.dumps(cases)}; const out = {{}}; for (const k in C) out[k] = exifOrientation(new Uint8Array(C[k])); console.log(JSON.stringify(out));")
    for o in range(1, 9):
        assert r[f"pil{o}"] == o
    assert r["other3"] == 3 and r["other6"] == 6 and r["other8"] == 8
    assert r["none"] == 1 and r["png"] == 1 and r["short"] == 1 and r["empty"] == 1


def test_every_orientation_is_drawn_upright():
    """an upright 5x3 picture with four marked pixels is stored the way a camera would for each orientation; drawing the
    stored pixels with orient()'s transform must put every marked pixel back where the upright picture has it"""
    up = Image.new("RGB", (5, 3), (0, 0, 0))
    marks = {(255, 0, 0): (0, 0), (0, 255, 0): (4, 0), (0, 0, 255): (0, 2), (255, 255, 0): (3, 1)}
    for col, xy in marks.items():
        up.putpixel(xy, col)
    cases = {}
    for o, inv in INVERSE.items():
        stored = up if inv is None else up.transpose(inv)
        found = {col: next(((x, y) for x in range(stored.width) for y in range(stored.height) if stored.getpixel((x, y)) == col)) for col in marks}
        cases[o] = {"sw": stored.width, "sh": stored.height, "pts": [[*found[c], *marks[c]] for c in marks]}
    r = node(f"""const C = {json.dumps(cases)}, out = {{}};
      for (const o in C) {{ const {{ sw, sh, pts }} = C[o], t = orient(+o, sw, sh), [a, b, c, d, e, f] = t.m;
        out[o] = {{ w: t.w, h: t.h, ok: pts.every(([x, y, ux, uy]) => {{ const px = x + .5, py = y + .5;
          return Math.abs(a * px + c * py + e - (ux + .5)) < 1e-9 && Math.abs(b * px + d * py + f - (uy + .5)) < 1e-9; }}) }}; }}
      console.log(JSON.stringify(out));""")
    for o in range(1, 9):
        assert r[str(o)] == {"w": 5, "h": 3, "ok": True}, (o, r[str(o)])


def test_fit_size():
    r = node("console.log(JSON.stringify([fitSize(4032, 3024, 1280), fitSize(3024, 4032, 1280), fitSize(800, 600, 1280), fitSize(1280, 1, 1280), fitSize(1, 99999, 1280)]))")
    assert r == [[1280, 960], [960, 1280], [800, 600], [1280, 1], [1, 1280]]


def test_photo_practices_offer_camera_and_gallery():
    s = APP.read_text(encoding="utf-8")
    flow = s[s.index("function setupPhoto(kind)"):s.index("function auraView(a)")]
    for k in ('t("takePhoto")', 't("fromGallery")', 't("retake")', 't("usePhoto")', 't("photoPrivacy")'):
        assert k in flow, k
    assert 'face: ["user", "camHintFace"], palm: ["environment", "camHintPalm"]' in flow and 'cup: ["environment", "camHintCup"]' in flow
    assert 'camIn.setAttribute("capture", MODES[mode][0])' in flow   # the fallback opens the phone's camera, facing the right way
    assert "galIn" in flow and "galIn.setAttribute" not in flow       # the gallery never forces the camera
    assert "if (!Cam.supported()) return native();" in flow and "await prepPhoto(file)" in flow
    cam = s[s.index("const Cam = (() => {"):s.index("function setupPhoto(kind)")]
    assert '["NotAllowedError", "SecurityError", "PermissionDeniedError"].includes(e.name)' in cam and 't(denied ? "camDenied" : "camFail")' in cam
    assert "if (document.hidden) stop()" in cam and "stream.getTracks().forEach((tr) => tr.stop())" in cam
    assert "if (S.camOpen) Cam.close();" in s   # Telegram's Back closes the camera first
    assert 'id="camVideo" playsinline muted autoplay' in s   # iOS plays the preview inline

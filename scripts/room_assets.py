"""The Room, the start screen: one portrait painting of the whole room, served as a WebP plus a tiny first paint.

    python -m scripts.room_assets [path/to/room-master.png]

The original stays outside the repo (default: ../art-reference/room-master.png). Outputs:
  static/chamber/scene/room.webp     at most 1080x1920 (never upscaled), quality ~80, under ~350 KB
  static/chamber/scene/room-lq.webp  a 48 px wide copy for the first paint (blurred by the browser, a few hundred bytes)
"""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT.parent / "art-reference" / "room-master.png"
OUT = ROOT / "static" / "chamber" / "scene"
MAX_W, MAX_H, MAX_BYTES = 1080, 1920, 350_000


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else SRC
    im = Image.open(src).convert("RGB")
    im.thumbnail((MAX_W, MAX_H), Image.LANCZOS)   # only ever shrinks
    full = OUT / "room.webp"
    for q in (80, 76, 72, 68, 64):   # the first quality under the budget
        im.save(full, "WEBP", quality=q, method=6)
        if full.stat().st_size <= MAX_BYTES:
            break
    lq = OUT / "room-lq.webp"
    im.resize((48, round(48 * im.height / im.width)), Image.LANCZOS).save(lq, "WEBP", quality=50, method=6)
    print(f"room.webp {im.width}x{im.height} q{q} {full.stat().st_size // 1024} KB; room-lq.webp {lq.stat().st_size} B")


if __name__ == "__main__":
    main()

"""The entry door (room2.js door()): the door scene played once after the first-entry language choice, then the room.

    <astro-tools venv>\\Scripts\\python -m scripts.door_clip [clip]     (default D:/AST/art-reference/video2/door-loop.mp4.mp4)

Out: static/chamber/room2/door/door.webm|mp4 (720 x 1280, its own fps, a bitrate cap: the largest video budget is 2 MB)
and room3.json `door` {file, dur}. Without the clip (or on LITE, Data Saver, reduced motion) the room fades in from black.
"""
import json
import sys
from pathlib import Path

from scripts.actor_patch import R2, fps_of, frames_of
from scripts.room2_assets import write

SRC = Path(r"D:\AST\art-reference\video2\door-loop.mp4.mp4")
KBPS = 1700


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    clip = Path(argv[0]) if argv else SRC
    jp = R2 / "room3.json"; j = json.loads(jp.read_text(encoding="utf-8")); W, H = j["size"]
    fps = fps_of(clip); fr = frames_of(clip, W, H)
    out = R2 / "door"; out.mkdir(exist_ok=True)
    write(fr, (W, H), out / "door.webm", "vp9", 36, fps=round(fps), kbps=KBPS)
    write(fr, (W, H), out / "door.mp4", "h264", 25, fps=round(fps), kbps=KBPS)
    j["door"] = {"file": "door/door", "dur": round(len(fr) / fps, 2)}
    jp.write_text(json.dumps(j, separators=(",", ":")), encoding="utf-8")
    print({e: (out / f"door.{e}").stat().st_size // 1024 for e in ("webm", "mp4")}, "KB;", j["door"])


if __name__ == "__main__":
    main()

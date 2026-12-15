"""Turns a room object's Flow clip (720x1280, 8 s, with sound) into the /next station media.

    python -m scripts.object_clip <source.mp4> <name> [--xfade 0.5] [--crf 27]

Writes into static/next/media/ (names carry the first 10 hex of the file's sha256, as every /next clip):
  <name>-loop.<hash>.mp4     silent, H.264 High yuv420p, +faststart. Its last frame flows into its first: the clip's
                             last `--xfade` seconds dissolve into its first ones (Veo's start = end frame is never exact,
                             so a plain loop shows a small jump at the seam). The result is `--xfade` seconds shorter.
  <name>-poster.<hash>.webp  the loop's first frame (the poster, shown until the clip plays; the still scene on Data Saver)
and prints the scripts/next_media.json `stations_add` entry and the 36x64 inline `lq` picture to paste there.
Needs ffmpeg (libx264, libwebp) and Pillow.
"""
import base64
import hashlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "next" / "media"


def run(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def duration(src: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                         check=True, capture_output=True, text=True).stdout
    return float(out.strip())


def hashed(tmp: Path, stem: str, ext: str) -> Path:
    h = hashlib.sha256(tmp.read_bytes()).hexdigest()[:10]
    dst = OUT / f"{stem}.{h}.{ext}"
    dst.write_bytes(tmp.read_bytes())
    return dst


def main() -> None:
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    src, name = Path(args[0]), args[1]
    xf = float(args[args.index("--xfade") + 1]) if "--xfade" in args else 0.5
    crf = args[args.index("--crf") + 1] if "--crf" in args else "27"
    T = duration(src)
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        clip, still = d / "loop.mp4", d / "poster.webp"
        # A = [xf, T] then dissolves into B = [0, xf]: the result ends on the frame at xf, where it starts
        graph = (f"[0:v]split[a][b];[a]trim=start={xf},setpts=PTS-STARTPTS[A];[b]trim=end={xf},setpts=PTS-STARTPTS[B];"
                 f"[A][B]xfade=transition=fade:duration={xf}:offset={T - 2 * xf:.4f},format=yuv420p[v]") if xf > 0 else "[0:v]format=yuv420p[v]"
        run("-i", str(src), "-filter_complex", graph, "-map", "[v]", "-an", "-c:v", "libx264", "-profile:v", "high",
            "-preset", "slow", "-crf", crf, "-r", "24", "-movflags", "+faststart", str(clip))
        run("-i", str(clip), "-vframes", "1", "-c:v", "libwebp", "-quality", "82", str(still))
        mp4, webp = hashed(clip, f"{name}-loop", "mp4"), hashed(still, f"{name}-poster", "webp")
        buf = io.BytesIO()
        Image.open(webp).convert("RGB").resize((36, 64), Image.LANCZOS).save(buf, "WEBP", quality=40)
        lq = "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()
    rel = lambda p: "/" + p.relative_to(ROOT).as_posix()
    print(f"{rel(mp4)}  {mp4.stat().st_size // 1024} KB, {duration(mp4):.3f} s")
    print(f"{rel(webp)}  {webp.stat().st_size // 1024} KB")
    print(json.dumps({"stations_add": {name: {"poster": rel(webp), "clips": [rel(mp4)]}}, "lq": {name: lq}}, indent=1))


if __name__ == "__main__":
    main()

"""Alive scenes: every clip becomes a one-shot intro + a seamless idle tail (no new footage, no reverse, no ping-pong).

    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.alive_tails          # all 12 scenes
    ... -m scripts.alive_tails room3 tarot                                       # some

Source = the clips as they were before this step (git tag backup-before-alive). For a clip of N frames at 24 fps:
  tail source S = its last 96 frames (4 s), D = 36 frames (1.5 s) of cross-dissolve,
  idle   = S[D:96-D] then xfade(S[96-D:96] -> S[0:D])   (60 frames = 2.5 s; its last frame flows into its first)
  intro  = clip[0 : N-96+D]                              (so the intro's end is exactly the idle's first frame: no jump at the swap)
Writes <name>/<name>.webm|mp4 (the intro) and <name>/<name>-idle.webm|mp4 (the tail), and video.idle in <name>.json.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "chamber" / "room2"
TAG = "backup-before-alive"
FPS, SRC, DISS = 24, 96, 36
NAMES = ["room3", "tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
CRF = {"h264": 28, "vp9": 40}
ART = ROOT.parent / "art-reference"
FRESH = {"horo": ART / "horo-outpaint" / "horo_new.mp4"}   # scripts/room2_assets.py HORO_SRC


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


REBUILT = ("tarot", "advisor", "dream", "coffee", "moon", "gift", "sphere")   # the Veo clips (2026-11-26/27): room2_assets <name> first, then this


def source(name, tmp):
    if name in FRESH:   # a clip remade after the tag: its own source (720 x 1280, 24 fps, no mark), cut as it is
        return FRESH[name]
    if name in REBUILT:   # the whole clip room2_assets just built (its frames exactly: phaseb_cine asserts the same cut)
        j = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))
        if "idle" in j["video"]:
            sys.exit(f"{name}: already cut (video.idle in its json): run room2_assets {name} first")
        p = tmp / f"{name}.mp4"
        p.write_bytes((OUT / name / f"{name}.mp4").read_bytes())
        return p
    p = tmp / f"{name}.mp4"
    data = subprocess.run(["git", "show", f"{TAG}:static/chamber/room2/{name}/{name}.mp4"], cwd=ROOT, check=True, capture_output=True).stdout
    p.write_bytes(data)
    return p


def enc(codec):
    if codec == "vp9":
        return ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", str(CRF["vp9"]), "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-g", "96", "-an"]
    return ["-c:v", "libx264", "-crf", str(CRF["h264"]), "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-g", "96", "-an"]


def frames_of(path):
    r = subprocess.run([ffmpeg(), "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "null", "-"], capture_output=True, text=True)
    n = [l for l in r.stderr.splitlines() if "frame=" in l][-1]
    return int(n.split("frame=")[1].split()[0])


def run(name, tmp):
    src = source(name, tmp)
    n = frames_of(src)
    a = n - SRC                       # S starts at clip frame a
    k = a + DISS                      # the intro ends / the idle begins at clip frame k
    S = f"trim=start_frame={a}:end_frame={n},setpts=PTS-STARTPTS"
    fc = (f"[0:v]{S},split=3[s1][s2][s3];"
          f"[s1]trim=start_frame={DISS}:end_frame={SRC - DISS},setpts=PTS-STARTPTS,fps=24,settb=1/24[mid];"
          f"[s2]trim=start_frame={SRC - DISS}:end_frame={SRC},setpts=PTS-STARTPTS,fps=24,settb=1/24[outg];"
          f"[s3]trim=start_frame=0:end_frame={DISS},setpts=PTS-STARTPTS,fps=24,settb=1/24[inc];"
          f"[outg][inc]xfade=transition=fade:duration={DISS / FPS}:offset=0,settb=1/24,fps=24[bl];"
          f"[mid][bl]concat=n=2:v=1:a=0[o]")
    for codec, ext in (("h264", "mp4"), ("vp9", "webm")):
        d = OUT / name
        subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", str(src), "-vf", f"trim=end_frame={k},setpts=PTS-STARTPTS", "-r", str(FPS)] + enc(codec) + [str(d / f"{name}.{ext}")], check=True)
        subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", str(src), "-filter_complex", fc, "-map", "[o]", "-r", str(FPS)] + enc(codec) + [str(d / f"{name}-idle.{ext}")], check=True)
    jf = OUT / f"{name}.json"
    j = json.loads(jf.read_text(encoding="utf-8"))
    j["video"].update(dur=round(k / FPS, 3), idle={"file": f"{name}-idle", "dur": round((SRC - DISS) / FPS, 3), "mid": (SRC - 2 * DISS) / FPS, "blend": DISS / FPS, "out": round((n - DISS) / FPS, 3), "in": round(a / FPS, 3)})
    jf.write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    sz = {p.name: p.stat().st_size // 1024 for p in (OUT / name).glob(f"{name}*.*") if p.suffix in (".mp4", ".webm")}
    print(name, f"{n} frames, intro {k}, idle 60;", sz)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        for nm in sys.argv[1:] or NAMES:
            run(nm, Path(t))

"""Every station of the live app (/next) in the room's polished colours (owner, 2026-12-16: "the same system as the room").

    python -m scripts.next_stations_grade      # then: python -m scripts.build_next

No new footage and no Flow credits: each station's own clip(s) and poster, re-encoded through the room's LUT
(next_room_grade.grade(): calmer browns, indigo in the mid shadows with black kept black, soft gold lights, a gentle
S-curve), so a station and the room it opens from look like one painting. Nothing is painted over (the ravens stay).
- writes static/next/media/<name>-a.<sha10>.<ext> and points scripts/next_media.json at them: `replace` (canary file ->
  graded file), `stations_add` (the /next-only stations), `lq` (a new 36x64 first frame), `speed` and `baked` (renamed)
- the old files stay until nothing points at them; refuses to run twice
"""
import base64
import io
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from scripts.build_next import ROOT
from scripts.next_room_grade import CFG, MEDIA, cube, grade, hashed

CANARY = ROOT / "static" / "canary" / "media"


def canary_stations():
    import re
    page = (ROOT / "static" / "canary" / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="media">(.*?)</script>', page, re.S)
    return json.loads(m.group(1))["stations"]


def main():
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    rep = cfg["replace"]
    if any("-a." in v for v in rep.values()):
        raise SystemExit("the stations are graded already (next_media.json replace points at -a. files)")
    rp = lambda f: rep.get(f, f)
    path = lambda u: MEDIA / u.rsplit("/", 1)[1] if u.startswith("/") else CANARY / u
    stem = lambda u: u.rsplit("/", 1)[-1].split(".")[0]
    jobs = {}   # station -> (source keys of its clips, of its poster, where they live: "replace" | "add")
    for k, sc in canary_stations().items():
        clips = [c for c in [sc.get("clip"), *sc.get("clips", [])] if c]
        jobs[k] = (clips, sc.get("poster"), "replace")
    for k, sc in cfg.get("stations_add", {}).items():
        jobs[k] = (list(sc.get("clips", [])), sc.get("poster"), "add")
    new = {}   # resolved url/file -> graded url
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        cube(tmp / "room.cube")
        vf = f"lut3d=file={tmp / 'room.cube'}:interp=tetrahedral,format=yuv420p"
        for k, (clips, poster, where) in jobs.items():
            if poster:
                src = rp(poster) if where == "replace" else poster
                if src not in new:
                    im = Image.open(path(src)).convert("RGB")
                    p = Image.fromarray((grade(np.asarray(im).astype(np.float32) / 255) * 255).round().astype(np.uint8))
                    p.save(tmp / "poster.webp", "WEBP", quality=82)
                    new[src] = hashed(tmp / "poster.webp", stem(src), "webp")
                    buf = io.BytesIO(); p.resize((36, 64), Image.LANCZOS).save(buf, "WEBP", quality=50)
                    cfg["lq"][k] = "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()
            for c in clips:
                src = rp(c) if where == "replace" else c
                if src in new: continue
                out = tmp / "clip.mp4"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path(src)), "-vf", vf,
                                "-an", "-c:v", "libx264", "-profile:v", "high", "-crf", "28", "-preset", "slow", "-maxrate", "1200k",
                                "-bufsize", "2400k", "-movflags", "+faststart", str(out)], check=True)
                new[src] = hashed(out, stem(src), "mp4")
            for f in ([poster] if poster else []) + clips:
                if where == "replace": rep[f] = new[rp(f)]
            if where == "add":
                sc = cfg["stations_add"][k]
                if poster: sc["poster"] = new[poster]
                sc["clips"] = [new[c] for c in clips]
            print(k, "ok")
    cfg["speed"] = {new.get(k, k): v for k, v in cfg["speed"].items()}
    cfg["baked"] = [new.get(k, k) for k in cfg["baked"]]
    CFG.write_text(json.dumps(cfg, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for old, u in new.items():
        print(f"{old.rsplit('/', 1)[-1]} {path(old).stat().st_size // 1024} KB -> {u.rsplit('/', 1)[1]} {path(u).stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()

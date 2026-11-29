"""Room v2 (the witch's tower room and the tarot ritual): layers, light, sound and video loops from the art references.
    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.room2_assets              # everything
    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.room2_assets room3        # or: room3map, tarot, sphere, stations, <station>, <station>map, horomedals, audio
Build time only, in a separate tool environment (never an app dependency):
    python -m venv %LOCALAPPDATA%\\astro-tools && %LOCALAPPDATA%\\astro-tools\\Scripts\\pip install numpy pillow opencv-python-headless imageio-ffmpeg
The originals stay outside the repository (../art-reference, override with ASTRO_ART). Outputs (static/chamber/room2/):
- room3/room3.webm + .mp4 + plate.webp, room3.json: the wider room (the start screen; video2/room3-loop.mp4, Kling,
  720 x 1280, no mark: played once, forward, under 2 MB), its tap areas ROOM3_HOT, the ball set by hand.
- tarot/tarot.webm + .mp4 + plate.webp, the same way from the tarot loop (video2/tarot2-loop.mp4: Medea at her table,
  400 x 736 scaled up to 720 wide), played once forward and held on its last frame (last.webp); tarot.json: her tap areas, the zone of her spoken lines, the velvet's plane (the
  cards lie on it in perspective) and the deck's place.
- sphere/sphere.webm + .mp4 + plate.webp, the same way (played once) from the crystal ball loop (video2/sphere-loop.mp4:
  Medea behind the glowing ball); sphere.json: her tap areas, the zone of her lines, the ball's circle, the advice's place.
- audio (static/chamber/audio/): AAC .m4a, loudness-normalised as a phone's speaker plays it (above 250 Hz; the rumble
  under the drone, the fire and the purr cut); the music and the ambience loops seamless (the seam is
  crossfaded), the music 90-150 s; audio.json lists them. Sources and licences: docs/ASSETS.md.
Sources in ../art-reference/video2 are named <stem>.mp4 (a raw download, <stem>.mp4.mp4, is still found; rename it once).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART = Path(os.environ.get("ASTRO_ART", ROOT.parent / "art-reference"))
OUT = ROOT / "static" / "chamber" / "room2"
AUDIO = ROOT / "static" / "chamber" / "audio"

ARCH = [(0, .2), (.18, .05), (.5, 0), (.82, .05), (1, .2), (1, 1), (0, 1)]

# the wider room (room3, Kling: video2/room3-loop.mp4, 720 x 1280, no mark): the room2.js default since 2026-10-25;
# the old room (room2/room + room.json) stays built and untouched for a rollback (room2.js ROOM). Set by hand over its
# first frame (room3/plate.webp); a smoke cloud rises from the ball mid-clip and the raven flies off its beam and back
ROOM3_HOT = {
    "horo": ((.30, 0, .76, .23), "horo", "ellipse"),                      # the star dome (its zodiac ring round the opening)
    "raven": ((.76, .17, .93, .26), None, "ellipse"),                     # on the beam (it lands a little further left)
    "moon": ((.06, .215, .235, .35), "moon", ARCH),                       # the arched moon window
    "cat": ((.10, .35, .225, .43), None, "ellipse"),                      # on its sill
    "aura": ((.265, .285, .435, .52), "aura", ARCH),                      # the gilt mirror
    "num": ((.74, .28, .90, .415), "num", "ellipse"),                     # the armillary sphere on the shelf
    "dream": ((.695, .42, .935, .53), "dream", [(0, .25), (.5, .05), (1, 0), (1, .7), (.5, .85), (0, .95)]),   # the open book on its lectern
    "sphere": ((.445, .45, .61, .655), "sphere", [(.5, 0), (.88, .12), (.97, .32), (.8, .6), (.85, 1), (.15, 1), (.2, .6), (.03, .32), (.12, .12)]),   # the ball on its pedestal
    "tarot": ((.04, .565, .44, .765), "tarot", "ellipse"),                # the round tarot table
    "coffee": ((.79, .595, .96, .67), "coffee", "ellipse"),               # the cup on its little table
    "advisor": ((.445, .67, .575, .82), "advisor", "ellipse"),            # the black candle on the floor
    "gift": ((.73, .68, .965, .885), "gift", [(.02, .04), (1, 0), (1, 1), (0, .97)]),   # the chest
    "chart": ((.04, .765, .42, .87), "chart", "ellipse"),                 # the scroll on the bench
}
ROOM3_FLAMES = [dict(x=.507, y=.684, s=.016)]   # the black candle's (thin, in its dark surround)
ROOM3_EYES = [dict(x=.1788, y=.3652, r=.0016), dict(x=.1917, y=.3658, r=.0016)]
ROOM3_SKIP = [(.07, .57, .33, .61), (.76, .29, .84, .36)]   # the cards on the table; the armillary's gilt glint
# set by hand: the ball's glass (the detector finds only its brightest swirl)
ROOM3_EXTRA = dict(ball=dict(x=.524, y=.491, r=.07))
ROOMS = {"room3": (ROOM3_HOT, ROOM3_FLAMES, ROOM3_EYES, ROOM3_SKIP)}


def px(box, W, H):
    return int(box[0] * W), int(box[1] * H), int(round(box[2] * W)), int(round(box[3] * H))


def save_webp(arr, path, q=80, alpha=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    rgb = np.clip(arr, 0, 255).astype(np.uint8)
    if alpha is None:
        Image.fromarray(rgb).save(path, "WEBP", quality=q, method=6)
    else:
        Image.fromarray(np.dstack([rgb, np.clip(alpha * 255, 0, 255).astype(np.uint8)])).save(path, "WEBP", quality=q, alpha_quality=88, method=6)
    return path.stat().st_size


def r4(v):
    return round(float(v), 4)


def flames(full, W, H, skip=(), hot=(245, 215, 225), warm=85):
    """Candle flames: a small white-hot core (taller than wide) in a warm halo; gilt glints are too small or too cold.
    (x, y) = the flame's heart, s = its core's height in the painting's units (the visible flame is about twice that)."""
    r, g = full[..., 0], full[..., 1]
    core = ((r > hot[0]) & (g > hot[1]) & (full.mean(2) > hot[2])).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(core, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if area < 8 or area > 400 or h < 5 or h < .7 * w:
            continue
        ring = full[max(0, y - 8):y + h + 8, max(0, x - 8):x + w + 8].reshape(-1, 3).mean(0)
        if ring[0] - ring[2] < warm:
            continue
        cx, cy = cen[i]
        if any(s[0] <= cx / W <= s[2] and s[1] <= cy / H <= s[3] for s in skip):
            continue
        out.append(dict(x=r4(cx / W), y=r4(cy / H), s=r4(max(h, w * 1.6) / H)))
    out.sort(key=lambda f: -f["s"])
    merged = []
    for f in out:   # one flame per candle (its tip and its heart can fall apart)
        if all(abs(f["x"] - m["x"]) * W > 10 or abs(f["y"] - m["y"]) * H > 18 for m in merged):
            merged.append(f)
    return merged[:24]


def blobs(full, W, H, box, test, k=1):
    x0, y0, x1, y1 = px(box, W, H)
    c = full[y0:y1, x0:x1]
    m = test(c[..., 0], c[..., 1], c[..., 2]).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(m, 8)
    idx = sorted(range(1, n), key=lambda i: -st[i][4])[:k]
    return [dict(x=r4((x0 + cen[i][0]) / W), y=r4((y0 + cen[i][1]) / H), r=r4(np.sqrt(st[i][4] / np.pi) / W)) for i in idx]


# ───────────────────────── audio ─────────────────────────
def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


SR = 44100


def decode(src, ch, start=0.0, dur=None, filt=None):
    cmd = [ffmpeg(), "-v", "error", "-ss", str(start)] + (["-t", str(dur)] if dur else []) + ["-i", str(src)]
    if filt:
        cmd += ["-af", filt]
    cmd += ["-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, ch).copy()


def encode(x, path, kbps):
    ch = x.shape[1]
    cmd = [ffmpeg(), "-v", "error", "-y", "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-i", "-",
           "-c:a", "aac", "-b:a", f"{kbps}k", "-movflags", "+faststart", str(path)]
    subprocess.run(cmd, input=np.ascontiguousarray(x, np.float32).tobytes(), check=True)
    return path.stat().st_size


def loop(x, fade_s):
    """A seamless loop of len(x) - fade: the tail crossfades (equal power) into the head."""
    F = int(fade_s * SR)
    body, tail = x[:-F].copy(), x[-F:]
    t = np.linspace(0, 1, F, dtype=np.float32)[:, None]
    body[:F] = body[:F] * np.sin(t * np.pi / 2) + tail * np.cos(t * np.pi / 2)
    return body


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


SPEAKER_HZ = 250   # a phone's speaker plays next to nothing below this


def speaker_db(x):
    """RMS of what a phone's speaker plays (above SPEAKER_HZ). Plain RMS is ruled by the sub-bass: a dark drone or a
    fire's rumble measured "loud" yet came out of a phone silent, and only the rain was heard."""
    X = np.fft.rfft(x, axis=0)
    X[np.fft.rfftfreq(len(x), 1 / SR) < SPEAKER_HZ] = 0
    return rms_db(np.fft.irfft(X, len(x), axis=0))


def level(x, target_db, peak=.89):
    """Loudness to `target_db` as a phone's speaker plays it (the long, steady files), with a soft ceiling on the peaks."""
    g = 10 ** ((target_db - speaker_db(x)) / 20)
    y = x * g
    p = np.abs(y).max()
    if p > peak:
        y = np.tanh(y / peak * 1.0) * peak if p < 1.6 * peak else y * (peak / p)
    return y.astype(np.float32)


def fades(x, a=.01, b=.08):
    A, B = int(a * SR), int(b * SR)
    x[:A] *= np.linspace(0, 1, A, dtype=np.float32)[:, None]
    x[-B:] *= np.linspace(1, 0, B, dtype=np.float32)[:, None]
    return x


def loudest(x, dur):
    """The start (s) of the loudest `dur`-second window."""
    e = (x ** 2).mean(1)
    n = int(dur * SR)
    c = np.convolve(e, np.ones(n, np.float32), "valid")
    return int(np.argmax(c[::256]) * 256) / SR


A_SRC = ART / "audio"
AUDIO_FILES = {
    # name: (source, channels, kbps, start s, length s, kind)
    "music": ("gregoryallenbrown-creeping-dark-ambience-189391.mp3", 2, 128, 8, 112, "loop"),
    "amb-fire": ("capaholiczsfx-crackle-fireplace-campfire-402289.mp3", 1, 96, 30, 22, "loop"),
    "amb-rain": ("freesound_community-rain-on-window-29606.mp3", 1, 96, 5, 22, "loop"),
    "amb-wind": ("liecio-howling-wind-109590.mp3", 1, 96, None, 9, "gust"),
    "sfx-raven": ("freesound_community-ravenflyby-77929.mp3", 1, 96, None, 2.6, "shot"),
    "sfx-purr": ("universfield-purring-cat-156459.mp3", 1, 96, 0, 6.5, "loop"),
    "sfx-shuffle": ("freesound_community-riffle-card-shuffle-104313.mp3", 1, 96, None, 2.4, "loop"),
    "sfx-flip": ("freesound_community-flipcard-91468.mp3", 1, 96, None, .9, "shot"),
}
TARGET = {"music": -22, "amb-fire": -29, "amb-rain": -42, "amb-wind": -28, "sfx-purr": -24}   # dB above SPEAKER_HZ (speaker_db)
# the rumble under the dark drone, the fire and the purr: cut (headphones keep some bass), so the peaks leave room to
# lift what a phone can play
TAME = "highpass=f=55:poles=2,lowshelf=f=180:g=-10"


def audio():
    AUDIO.mkdir(parents=True, exist_ok=True)
    meta, total = {}, 0
    for name, (src, ch, kbps, start, dur, kind) in AUDIO_FILES.items():
        whole = decode(A_SRC / src, ch, filt=TAME if name in ("music", "amb-fire", "sfx-purr") else None)
        if start is None:   # the loudest stretch (the caw, the gust, the riffle)
            start = max(0, loudest(whole, dur) - .05)
        fade = {"music": 6, "amb-fire": 2, "amb-rain": 2, "sfx-purr": .8, "sfx-shuffle": .35}.get(name, 0)
        x = whole[int(start * SR):int((start + dur + fade) * SR)]
        if kind == "loop":
            x = loop(x, fade)
        x = level(x, TARGET.get(name, -16))
        if kind == "gust":
            x = fades(x, 1.8, 2.5)
        elif kind == "shot":
            x = fades(x)
        f = AUDIO / f"{name}.m4a"
        total += encode(x, f, kbps)
        meta[name] = dict(file=f.name, dur=round(len(x) / SR, 3), loop=kind == "loop")
        print(f"{name}: {src} @{start:.1f}s {len(x) / SR:.1f}s {f.stat().st_size // 1024} KB, {rms_db(x):.1f} dB, speaker {speaker_db(x):.1f} dB, peak {np.abs(x).max():.2f}")
    # /next's recorded owl (owl-*.m4a and the manifest's "owl" list) is made by canary-tools/next_owl_audio.py, /next's
    # music bed (music-next.m4a, "music_next") by canary-tools/next_music_audio.py: both kept as is
    prev = json.loads((AUDIO / "audio.json").read_text(encoding="utf-8")) if (AUDIO / "audio.json").exists() else {}
    for old in AUDIO.glob("*"):
        if old.suffix in (".mp3", ".ogg") or (old.suffix == ".m4a" and old.stem not in meta and not old.stem.startswith("owl-") and old.stem != "music-next"):
            old.unlink()
    manifest = {"note": "written by scripts/room2_assets.py: decoded and looped by static/chamber/sound.js (effects not "
                        "listed here are synthesised); sources and licences in docs/ASSETS.md",
                "music": meta.pop("music"), "amb": {k[4:]: v for k, v in meta.items() if k.startswith("amb-")},
                "sfx": {k[4:]: v for k, v in meta.items() if k.startswith("sfx-")}}
    for k in ("owl", "music_next"):
        if k in prev:
            manifest[k] = prev[k]
    (AUDIO / "audio.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"audio total {total // 1024} KB")


def write(frames, size, path, codec, q, fps=24, gop=None, kbps=None):
    """kbps: a ceiling on the average bitrate (VP9 constrained quality, x264 a VBV cap); the CRF still decides below it."""
    import imageio_ffmpeg
    W, H = size
    if codec == "vp9":
        params = ["-c:v", "libvpx-vp9", "-b:v", f"{kbps}k" if kbps else "0", "-crf", str(q), "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-an"]
        if kbps:   # two-pass spends ~200 KB on the first keyframe of a 4 s GOP: the loop could not start before it arrived
            params += ["-max-intra-rate", "1000"]   # (a keyframe at most 10x the average frame: first frame after ~100 KB, same SSIM)
    else:
        params = ["-c:v", "libx264", "-crf", str(q), "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an"]
        if kbps:
            params += ["-maxrate", f"{kbps}k", "-bufsize", f"{2 * kbps}k"]
    if gop:
        params += ["-g", str(gop)]

    def run(out, extra):
        w = imageio_ffmpeg.write_frames(str(out), (W, H), fps=fps, codec=None, quality=None, macro_block_size=2,
                                        output_params=params + extra, pix_fmt_out="yuv420p")
        w.send(None)
        for f in frames:
            w.send(np.ascontiguousarray(f.astype(np.uint8)))
        w.close()
    if codec == "vp9" and kbps:   # one pass overshoots a VP9 ceiling by up to 50%; two passes hold it
        log = path.with_name(path.stem + "-2pass")
        run(path, ["-pass", "1", "-passlogfile", str(log)])
        run(path, ["-pass", "2", "-passlogfile", str(log)])
        for f in path.parent.glob(log.name + "*"):
            f.unlink()
    else:
        run(path, [])
    return path.stat().st_size


# ───────────────────────── the room: the living painting (one AI-animated video loop) ─────────────────────────
# the scenes' videos (AI-animated clips): name -> source, ffmpeg filters (to 720 wide, its shape kept), (unused), the size
# cap per file, "once": each plays forward once and holds its last frame (nothing loops, nothing runs backwards)
# - the room: its marks are "AI" in the top-left corner and "Dreamina AI" in the bottom-right one, each within 4% of its
#   edge: 5% comes off the top, the bottom and the right, nothing off the left (the moon window and the cat stay whole)
# - the tarot table (Medea): 400 x 736, no mark: scaled up (lanczos, a light unsharp, a fine film grain over the
#   upscale's smoothness)
# - the crystal ball (Medea, Google Veo): 720 x 1280 already, no mark; its sound track is dropped (every scene is muted)
def src2(stem):
    """A video2 source by its stem: <stem>.mp4 (a raw download still ending in .mp4.mp4 is found too)."""
    for name in (f"{stem}.mp4", f"{stem}.mp4.mp4"):
        if (ART / "video2" / name).exists():
            return ART / "video2" / name
    return ART / "video2" / f"{stem}.mp4"


# - the stations (Grok, 480 x 832, no mark): upscaled to 720 x 1248 the tarot's way (no AI upscaler in the tool venv:
#   lanczos, a light unsharp, a fine film grain over the upscale's smoothness)
# - the mirror and the dome (Vidu, HEVC): a small "Vidu AI" mark in the bottom-right corner (inside the bottom 4% and
#   the right 16%): 6% off the bottom and 6% off the right, the top and the left kept; their first and last frames are
#   (the clip as made, forward only)
UP = "scale=720:-2:flags=lanczos,unsharp=5:5:.55:5:5:0,noise=c0s=3:c0f=t"
VIDU = "crop=iw*.94:ih*.94:0:0,scale=720:-2:flags=lanczos"
CAP = int(2.5 * 1024 * 1024)
HORO_SRC = ART / "horo-outpaint" / "horo_new.mp4"   # the star dome remade from horo_clean.png: the whole zodiac ring in view
SCENE_VIDEOS = {
    "room3": (src2("room3-loop"), "scale=720:-2:flags=lanczos", .8, 2 * 1024 * 1024, "once"),   # Kling, 720 x 1280, no mark
    "tarot": (src2("tarot2-loop"), UP, .8, CAP, "once"),
    "sphere": (src2("sphere-loop"), "scale=720:-2:flags=lanczos", .8, CAP, "once"),
    "gift": (src2("gift-loop"), UP, .8, CAP, "once"),
    "coffee": (src2("coffee-loop"), UP, .8, CAP, "once"),
    "advisor": (src2("advisor-loop"), UP, .8, CAP, "once"),
    "dream": (src2("dream-loop"), UP, .8, CAP, "once"),
    "moon": (src2("moon-loop"), UP, .8, CAP, "once"),
    "aura": (src2("aura-loop"), VIDU, 1.0, CAP, "once"),
    "horo": (HORO_SRC, "scale=720:-2:flags=lanczos", .8, CAP, "once"),   # Firefly, 720 x 1280, 8 s, no mark (the outpainted dome)
    "num": (src2("num-loop"), "scale=720:-2:flags=lanczos", .8, CAP, "once"),     # Kling, 720 x 1280, no mark
    "chart": (src2("chart-loop"), "scale=720:-2:flags=lanczos", .8, CAP, "once"), # Kling, 720 x 1280, no mark
}
SCENE_FPS = 24   # both sources' real frame rate (the room's 121 distinct frames in 5 s are stamped 60): more would only repeat
# the encode (perf report fix 1): ~0.8 Mbit/s, about half the old 1.5-2 Mbit/s, so a station's loop arrives 1-3 s sooner
# over a slow link. A scene in SCENE_KBPS gets a higher ceiling: one that showed banding, blocky smoke or lost candle
# glow at the default in the old-vs-new frame check (dist/motion/room2/compare/)
VP9_CRF, H264_CRF, VIDEO_KBPS = 40, 28, 800
VIDEO_GOP = 4 * SCENE_FPS   # a keyframe every 4 s, not every 1 s: nothing seeks inside a loop (it only restarts at frame 0)
SCENE_KBPS = {}


def scene_frames(src, vf):
    import imageio_ffmpeg
    gen = imageio_ffmpeg.read_frames(str(src), output_params=["-map", "0:v:0", "-vf", f"{vf},fps={SCENE_FPS}", "-an"])
    meta = next(gen)
    W, H = meta["size"]
    return np.stack([np.frombuffer(f, np.uint8).reshape(H, W, 3) for f in gen]), (W, H)


def seam(a, b):
    return float(np.abs(a.astype(np.float32) - b.astype(np.float32)).mean())


# per-video trim: the last good frame (exclusive end index) when an AI clip ends in a blur, a glitch or a drift; the
# contact sheets (python -m scripts.room2_assets endframes -> dist/motion/room2/endframes/) show first vs last frames
TRIM = {}


def sharp(f):
    return float(cv2.Laplacian(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), cv2.CV_32F).var())


def endframes():
    """First vs last frame of every video as a contact sheet, with a sharpness curve and the suggested trim: the last
    frame whose sharpness is at least 70% of the clip's median and which does not follow a frame-to-frame jump."""
    d = ROOT / "dist" / "motion" / "room2" / "endframes"
    d.mkdir(parents=True, exist_ok=True)
    for name, (src, vf, *_rest) in SCENE_VIDEOS.items():
        fr, size = scene_frames(src, vf)
        sh = np.array([sharp(f) for f in fr]); med = float(np.median(sh))
        steps = np.array([seam(fr[i], fr[i + 1]) for i in range(len(fr) - 1)]); st = float(np.median(steps)) or 1.0
        good = len(fr)
        while good > 8 and (sh[good - 1] < .7 * med or (good > 1 and steps[good - 2] > 4 * st)):
            good -= 1
        k = TRIM.get(name, len(fr))
        print(f"{name}: {len(fr)} frames, sharp first {sh[0]:.0f} last {sh[-1]:.0f} median {med:.0f}, last step {steps[-1]:.2f} (median {st:.2f}); suggested end {good}; used {k}")
        w = 240; h = round(w * size[1] / size[0])
        tiles = [fr[0], fr[max(0, k - 12)], fr[k - 1], fr[-1]]
        sheet = np.concatenate([np.array(Image.fromarray(t).resize((w, h), Image.LANCZOS)) for t in tiles], axis=1)
        Image.fromarray(sheet).save(d / f"{name}.png")


def scene_video(name):
    """name/name.webm (VP9) + .mp4 (H.264), muted, played ONCE forward (the clip as made, trimmed at TRIM's last good frame)
    and held on its last frame: name/last.webp is that held frame (the app shows it after the video, no decoder);
    name/plate.webp (+ plate-lq.webp): the first frame, the poster (the first paint, and the whole scene when the video
    cannot play). The scene's old files (cut-out layers, hit map) go: they no longer match the video."""
    src, vf, _fade, cap, _mode = SCENE_VIDEOS[name]
    out = OUT / name
    out.mkdir(parents=True, exist_ok=True)
    fr, size = scene_frames(src, vf)
    loopd = fr[:TRIM.get(name, len(fr))]
    n = len(loopd)
    print(f"{name}: {len(fr)} frames {size} at {SCENE_FPS} fps; forward once, {n} frames kept")
    sizes = {}
    kbps = SCENE_KBPS.get(name, VIDEO_KBPS)
    for codec, ext, q in (("vp9", "webm", VP9_CRF), ("h264", "mp4", H264_CRF)):
        sizes[ext] = write(loopd, size, out / f"{name}.{ext}", codec, q, fps=SCENE_FPS, gop=VIDEO_GOP, kbps=kbps)
        print(f"{name}.{ext}: crf {q}, <= {kbps} kbit/s: {sizes[ext] // 1024} KB ({sizes[ext] * 8 / 1000 / (n / SCENE_FPS):.0f} kbit/s)")
        if sizes[ext] > cap:
            print(f"WARNING {name}.{ext} is over its {cap // 1024} KB cap")
    save_webp(loopd[0].astype(np.float32), out / "plate.webp", 82)
    save_webp(loopd[-1].astype(np.float32), out / "last.webp", 82)
    Image.fromarray(loopd[0]).resize((48, round(48 * size[1] / size[0])), Image.LANCZOS).save(out / "plate-lq.webp", "WEBP", quality=50)
    for old in out.glob("*"):
        if old.name not in ("plate.webp", "plate-lq.webp", "last.webp", f"{name}.webm", f"{name}.mp4"):
            old.unlink()
    return dict(file=name, w=size[0], h=size[1], fps=SCENE_FPS, dur=round(n / SCENE_FPS, 3), loop="once", last="last.webp")


def room_map(vid=None, name="room3"):
    """<name>.json from the poster: the tap areas (hand-set over the first frame), their glow shapes, the candle flames
    (small bright warm blobs: the light flickers round them), the cat's eyes, the moon and the crystal ball."""
    HOT, FL, EYES, SKIP = ROOMS[name]
    full = load_any(OUT / name / "plate.webp")
    H, W = full.shape[:2]
    old = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8")) if (OUT / f"{name}.json").exists() else {}
    hot = []
    for k, (box, station, shape) in HOT.items():
        x0, y0, x1, y1 = box
        hot.append(dict(id=k, x=x0, y=y0, w=r4(x1 - x0), h=r4(y1 - y0), station=station, shape=shape))
    # a video frame is softer than a painting: its white-hot cores are a little cooler
    skip = [HOT[k][0] for k in ("horo", "moon", "coffee")] + SKIP   # the stars, the moon, the cup, the cards
    fl = flames(full, W, H, skip=skip, hot=(232, 190, 200), warm=60)
    fl += [f for f in FL if all(abs(f["x"] - g["x"]) * W > 10 or abs(f["y"] - g["y"]) * H > 18 for g in fl)]   # the missed ones
    for f in fl:
        f["s"] = min(f["s"], .02)
    room = dict(size=[W, H], plate="plate.webp", lq="plate-lq.webp", video=vid or old.get("video"), layers=[], hotspots=hot, flames=fl)
    room["eyes"] = EYES
    room["moon"] = blobs(full, W, H, HOT["moon"][0], lambda r, g, b: (r > 200) & (g > 200) & (b > 190), 1)[0]
    room["ball"] = blobs(full, W, H, HOT["sphere"][0], lambda r, g, b: (b > 140) & (r > 90) & (g < 150) & (b - g > 40), 1)[0]
    if name == "room3":
        room.update(ROOM3_EXTRA)
    (OUT / f"{name}.json").write_text(json.dumps(room, separators=(",", ":")), encoding="utf-8")
    print(name, ": flames", len(fl), "eyes", room["eyes"], "moon", room["moon"], "ball", room["ball"])


def load_any(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32)


# ───────────────────────── the held frame's "life" (living.js: CSS flicker, glow breath, dust motes) ─────────────────────
LIFE_SCENES = ("tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart")   # not the room: its canvas light pools already live
LIFE_MAX = dict(flames=8, glows=3, motes=10)


def life_data(name):
    """Where a station's held last frame (last.webp) can breathe: its candle flames (small white-hot warm cores: the
    flames() detector), its lit windows / the moon (large cold bright blobs) and a crystal's glow (violet), and a few dust
    motes seeded round the flames. Positions in the painting's units; sizes and phases are set in living.js."""
    full = load_any(OUT / name / "last.webp")
    H, W = full.shape[:2]
    fl = sorted(flames(full, W, H, hot=(232, 190, 200), warm=60), key=lambda f: -f["s"])
    keep = []
    for f in fl:   # spaced: no two flames on one wick
        if all(abs(f["x"] - g["x"]) * W > 22 or abs(f["y"] - g["y"]) * H > 30 for g in keep):
            keep.append(f)
    keep = keep[:LIFE_MAX["flames"]]
    r, g, b = full[..., 0], full[..., 1], full[..., 2]
    glows = []
    for kind, m in (("window", (full.mean(2) > 205) & (b >= r - 8)), ("crystal", (b > 150) & (r > 95) & (g < 150) & (b - g > 45))):
        n, lab, st, cen = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
        for i in sorted(range(1, n), key=lambda i: -st[i][4])[:2]:
            a = st[i][4]
            if 500 <= a <= 14000:
                glows.append(dict(x=r4(cen[i][0] / W), y=r4(cen[i][1] / H), r=r4(np.sqrt(a / np.pi) / W), kind=kind))
    glows = sorted(glows, key=lambda q: -q["r"])[:LIFE_MAX["glows"]]
    rng = np.random.default_rng(sum(map(ord, name)))
    motes = []
    for i in range(LIFE_MAX["motes"]):
        c = keep[i % len(keep)] if keep else dict(x=.5, y=.7)
        motes.append(dict(x=r4(float(np.clip(c["x"] + rng.normal(0, .07), .04, .96))), y=r4(float(np.clip(c["y"] + rng.normal(0, .05), .12, .96))),
                          dx=r4(float(rng.normal(0, .02))), dy=r4(float(.04 + rng.random() * .06)), t=r4(float(9 + rng.random() * 7)), d=r4(float(rng.random() * 9))))
    return dict(flames=[dict(x=f["x"], y=f["y"], s=f["s"]) for f in keep], glows=glows, motes=motes)


def life():
    """Writes `life` into each station's json (run after the stations are built: their json is written whole)."""
    for name in LIFE_SCENES:
        f = OUT / f"{name}.json"
        j = json.loads(f.read_text(encoding="utf-8"))
        j["life"] = life_data(name)
        f.write_text(json.dumps(j, separators=(",", ":")), encoding="utf-8")
        print(f"{name}: life {len(j['life']['flames'])} flames, {len(j['life']['glows'])} glows, {len(j['life']['motes'])} motes")


def life_sheets():
    """dist/motion/room2/life/<name>-detected.png: the held frame with the detected flames (orange rings), glows (blue) marked, for review."""
    d = ROOT / "dist" / "motion" / "room2" / "life"
    d.mkdir(parents=True, exist_ok=True)
    for name in LIFE_SCENES:
        full = load_any(OUT / name / "last.webp").astype(np.uint8).copy()
        H, W = full.shape[:2]
        L = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))["life"]
        for f in L["flames"]:
            cv2.circle(full, (int(f["x"] * W), int(f["y"] * H)), 12, (255, 120, 0), 2)
        for q in L["glows"]:
            cv2.circle(full, (int(q["x"] * W), int(q["y"] * H)), max(14, int(q["r"] * W)), (0, 160, 255), 2)
        Image.fromarray(full).save(d / f"{name}-detected.png")


def room3():
    room_map(scene_video("room3"), "room3")


# the tarot table (Medea), set by hand over its loop's first frame (tarot/plate.webp, 0..1 units of the frame):
TAROT_HOT = {"woman": (.28, .12, .71, .60), "raven": (.72, .09, .96, .22)}   # a tap: she whispers; the raven caws
TAROT_SAY = dict(x=.05, y=.06, w=.36)   # her spoken lines: the dark window at her right (our left), never over her face
# the velvet: a CSS 3D plane (tarot2.js) whose near edge lies on the table's front edge (y .875) and far edge on its back
# edge under her hands (y .615), seen from 40% of the frame's height, 3 frame-widths away, tilted 80 degrees: a card lies
# as flat as the real deck at her left (its top about half as tall as wide)
TAROT_TABLE = dict(front=.875, tilt=80, h=.857, w=1.5, persp=3, oy=.4)
TAROT_DECK = dict(u=.5, v=.45)   # where the deck rests, the shuffle and the cut start (y ~.71, in front of her hands)


def tarot():
    vid = scene_video("tarot")
    W, H = vid["w"], vid["h"]
    hot = [dict(id=k, x=b[0], y=b[1], w=r4(b[2] - b[0]), h=r4(b[3] - b[1]), station=None) for k, b in TAROT_HOT.items()]
    j = dict(size=[W, H], plate="plate.webp", lq="plate-lq.webp", video=vid, layers=[], hotspots=hot, flames=[],   # no light pools: its candles are real
             say=TAROT_SAY, table=TAROT_TABLE, deck=TAROT_DECK)
    (OUT / "tarot.json").write_text(json.dumps(j, separators=(",", ":")), encoding="utf-8")
    print("tarot.json", j["size"])


# the crystal ball (Medea behind it), set by hand over its loop's first frame (sphere/plate.webp, 0..1 units of the frame)
SPHERE_HOT = {"woman": (.21, .20, .78, .50), "raven": (.79, .10, .97, .20)}   # a tap: she whispers; the raven caws
SPHERE_SAY = dict(x=.03, y=.21, w=.33)    # her lines: the window at her right (our left), under the moon, never over her hood
SPHERE_BALL = dict(x=.507, y=.652, r=.178)   # the glass (x 235-495, y 714-958 px of 720 x 1280); r in frame widths
SPHERE_ANSWER = dict(y=.855, w=.74)       # under the ball and its stand: the advice's parchment (top edge, width)


def sphere():
    vid = scene_video("sphere")
    W, H = vid["w"], vid["h"]
    hot = [dict(id=k, x=b[0], y=b[1], w=r4(b[2] - b[0]), h=r4(b[3] - b[1]), station=None) for k, b in SPHERE_HOT.items()]
    j = dict(size=[W, H], plate="plate.webp", lq="plate-lq.webp", video=vid, layers=[], hotspots=hot, flames=[],   # its candles are real
             say=SPHERE_SAY, ball=SPHERE_BALL, answer=SPHERE_ANSWER)
    (OUT / "sphere.json").write_text(json.dumps(j, separators=(",", ":")), encoding="utf-8")
    print("sphere.json", j["size"])


# the star dome's ring has 11 medallions that are no moon phase (6 painted signs + the 5 letter-like ones at its top) and
# the full moon under taurus. Those 6 are re-carved as clean zodiac medallions on ONE static overlay (horo/medals.webp:
# the plate's own 720 x 1280 frame, so it sits on the poster, the video and the held last frame alike; the camera never
# moves): a dark carved stone disc, a thin bronze rim, the sign's glyph in gold relief lit from the opening, soft edges.
# Read round the ring from aries the way taurus follows it: aries, taurus, gemini, (the moons), sagittarius, libra,
# scorpio, cancer (painted), then leo, virgo, capricorn, aquarius, pisces over the top back to aries.
# sign: (centre x, y, disc radius) in plate px, measured on plate.webp / last.webp (the cells' letters and moon covered)
HORO_MEDALS = {"gemini": (176, 642, 20), "leo": (498, 430, 22), "virgo": (438, 402, 24),
               "capricorn": (364, 390, 23), "aquarius": (288, 415, 27), "pisces": (232, 447, 28)}
HORO_GLYPH = dict(gemini="\u264a", leo="\u264c", virgo="\u264d", capricorn="\u2651", aquarius="\u2652", pisces="\u2653")
HORO_LIGHT = (372, 573)   # the opening's centre (the ring fitted through the painted signs): the ring's glow comes from it

# Medea's other stations (Room v2), each set by hand over its loop's first frame (<name>/plate.webp, 0..1 units of the
# frame): `hot` her tap areas (a tap: she whispers; a creature: its sound), `say` the zone of her whispers (never over her
# face or hood), and the station's own places (the object the ritual happens on, the text zones)
STATIONS2 = {
    # the chest (x 100-360, y 350-545 of 360 x 624) and the glowing seam under its lid; the amount rises over the lid
    "gift": dict(hot={"woman": (.30, .14, .75, .50), "raven": (.78, .41, 1, .56)}, say=dict(x=.03, y=.06, w=.3),
                 chest=dict(x=.28, y=.565, w=.72, h=.31), lid=dict(x=.33, y=.675, w=.66, h=.04), amount=dict(x=.64, y=.6)),
    # the cup on its saucer under her hand (the turk's own steam at the right is the video's)
    "coffee": dict(hot={"woman": (.28, .14, .78, .52), "raven": (.82, .22, 1, .37)}, say=dict(x=.03, y=.06, w=.3),
                   cup=dict(x=.53, y=.705, r=.07), saucer=dict(x=.515, y=.741, rx=.16, ry=.026)),
    # the tall black candle's flame at her right (our left); the answer's panel over the star charts on the table
    "advisor": dict(hot={"woman": (.22, .26, .72, .62), "raven": (.62, .08, .88, .25)}, say=dict(x=.03, y=.06, w=.3),
                    flame=dict(x=.112, y=.497, r=.045), answer=dict(y=.55, w=.9)),
    # the glowing book on its lectern; the white owl at its right
    "dream": dict(hot={"woman": (.12, .15, .52, .53), "owl": (.79, .39, .98, .58)}, say=dict(x=.02, y=.06, w=.26),
                  book=dict(x=.3, y=.54, w=.66, h=.18)),
    # the full moon over the castle; the black cat on the sill
    "moon": dict(hot={"woman": (.47, .17, .9, .95), "cat": (.17, .43, .35, .66)}, say=dict(x=.45, y=.005, w=.52),   # her lines: top right, above her head, clear of the moon
                 moon=dict(x=.356, y=.184, r=.062), sky=dict(x=.355, y=.3),    # the phase's name under the moon, clear of her hair
                 # the painted moon's pan through the video ([time s, dx, dy], painting units; measured on its frames
                 # by matching the poster's moon): tonight's shadow and the glow follow it
                 track=[[0.0, 0.0, 0.0], [0.5, 0.0021, 0.0], [1.0, 0.0062, 0.0], [1.5, 0.0105, 0.0], [2.0, 0.0147, 0.0], [2.5, 0.0196, 0.0], [3.0, 0.0246, 0.0], [3.5, 0.029, 0.0], [4.0, 0.0335, 0.0006], [4.5, 0.0373, 0.0008], [5.0, 0.0409, 0.0008], [5.25, 0.0417, 0.0008], [5.5, 0.0409, 0.0008], [6.0, 0.0373, 0.0008], [6.5, 0.0335, 0.0003], [7.0, 0.029, 0.0], [7.5, 0.0246, 0.0], [8.0, 0.0196, 0.0], [8.5, 0.0147, 0.0], [9.0, 0.0105, 0.0], [9.5, 0.0062, 0.0], [10.0, 0.0024, 0.0], [10.5, 0.0, 0.0]]),
    # the mirror's glass (arched at its top), her coloured silhouette inside it
    "aura": dict(hot={"woman": (.12, .24, .5, .95), "raven": (.74, 0, .92, .08)}, say=dict(x=.03, y=.06, w=.3),
                 glass=dict(x=.545, y=.15, w=.4, h=.665)),
    # the stone zodiac ring round the opening (Firefly remake, 720 x 1280): 18 medallions; six painted signs (aries, taurus,
    # cancer, scorpio, libra, sagittarius), the 5 letter-like ones at the top and the full moon under taurus re-carved as
    # gemini, leo, virgo, capricorn, aquarius, pisces (HORO_MEDALS, the medals.webp layer), six moon phases left along the
    # bottom (never a sign). Painted centres hand-set on the discs of plate.webp (= last.webp, no camera drift)
    "horo": dict(hot={"woman": (.27, .65, .72, .99)}, say=dict(x=.69, y=.66, w=.29),   # her lines at the right windows, beside her
                 sky=dict(x=.521, y=.385), opening=dict(x=.521, y=.457, r=.222),       # the sky line on the Milky Way
                 stars=[(.425, .528), (.521, .538), (.617, .528)],                     # day, week, month: three stars low in the opening
                 layers=[dict(id="medals", file="medals.webp", x=0, y=0, w=1, h=1, group="plate")],   # over the poster, the video and the held frame
                 signs=dict(aries=(.2556, .3961), taurus=(.2292, .4508), sagittarius=(.7486, .5469), libra=(.7958, .4977),
                            scorpio=(.8, .4383), cancer=(.7625, .3805),
                            **{s: (r4(x / 720), r4(y / 1280)) for s, (x, y, _) in HORO_MEDALS.items()}),
                 carved={s: (r4(x / 720), r4(y / 1280), r4(r / 720)) for s, (x, y, r) in HORO_MEDALS.items()},   # the re-carved discs (horo_media_check)
                 medal=.04, pin="top", ringTop=.27,   # pin: the ring's top (its glowing rim, y 345 px) is never cut
                 pinClear=48,                         # and the topmost sign medallion stays under the period moons (.t2-moons: --ch-top + 42 px)
                 ringLow=.6023),                      # the ring's lowest medallion (a moon at the bottom): the reading's scroll opens below it
    # the armillary sphere (Medea from behind turning its rings, the raven on top): its rings' circle, the glowing heart
    # where the life path number is born, the personal year's place beside it, the slip with the birth date (on the stand)
    "num": dict(hot={"woman": (.2, .16, .48, .62), "raven": (.75, .06, .97, .18)}, say=dict(x=.02, y=.03, w=.27),
                sphere=dict(x=.743, y=.295, r=.25), heart=dict(x=.725, y=.32), year=dict(x=.875, y=.405), slip=dict(x=.7, y=.56, w=.42)),
    # the star chart on the table (veiled Medea tracing it, the raven at its corner, the cat on the sill): the wheel is a
    # flat circle (centre x, y; r in frame widths) laid on the parchment with CSS 3D: tilted 66 degrees, seen from 2.18
    # frame widths (fitted to the painted rings: 93 px to the far rim, 127 px to the near one, 265 px across, at 720 wide);
    # the D1/D9 switch on the dark velvet of her sleeve
    "chart": dict(hot={"woman": (.22, .19, .7, .55), "raven": (.8, .41, 1, .57), "cat": (.12, .2, .215, .31)}, say=dict(x=.03, y=.03, w=.36),
                  wheel=dict(x=.677, y=.656, r=.31, tilt=66, persp=2.18), switch=dict(x=.13, y=.585)),
}




def horo_medals(out=None):
    """horo/medals.webp: the six re-carved medallions on a transparent frame (see HORO_MEDALS)."""
    from PIL import ImageDraw, ImageFont
    W, H, K = 720, 1280, 4   # drawn 4x and averaged down: smooth edges at the plate's own scale
    font = ImageFont.truetype(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "seguisym.ttf"), 480)
    rng = np.random.default_rng(12)
    rgba = np.zeros((H, W, 4), np.float32)
    stone, gold, rimc = np.array([27, 43, 69], np.float32), np.array([86, 156, 214], np.float32), np.array([46, 80, 120], np.float32)   # BGR, between the dark poster and the lit ring
    sstep = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))
    for sign, (x, y, r) in HORO_MEDALS.items():
        P = r + 5; n = 2 * P * K
        yy, xx = (np.mgrid[0:n, 0:n].astype(np.float32) + .5) / K - P   # plate px from the disc's centre
        d = np.hypot(xx, yy)
        L = np.array([HORO_LIGHT[0] - x, HORO_LIGHT[1] - y], np.float32); L /= np.linalg.norm(L)
        # the glyph (Segoe UI Symbol's monochrome outline), 66% of the disc's width, centred, its strokes thickened to the painted signs' weight
        im = Image.new("L", (900, 900)); ImageDraw.Draw(im).text((450, 450), HORO_GLYPH[sign], font=font, fill=255, anchor="mm")
        g = np.asarray(im, np.float32) / 255; ys, xs = np.nonzero(g > .04); g = g[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        s = 1.32 * r * K / max(g.shape); g = cv2.resize(g, (max(1, round(g.shape[1] * s)), max(1, round(g.shape[0] * s))), interpolation=cv2.INTER_AREA)
        m = np.zeros((n, n), np.float32); oy, ox = (n - g.shape[0]) // 2, (n - g.shape[1]) // 2; m[oy:oy + g.shape[0], ox:ox + g.shape[1]] = g
        m = cv2.GaussianBlur(cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * K + 1, 2 * K + 1))), (0, 0), .35 * K)
        rim = sstep(r - 3.4, r - 2.4, d) * (1 - sstep(r - 1.2, r - .2, d))   # a thin raised rim just inside the edge
        hgt = cv2.GaussianBlur(m * 1.0 + rim * .8, (0, 0), .9 * K)            # the relief's height: the glyph and the rim stand up
        gy, gx = np.gradient(hgt * K * 3.2)
        lit = -(gx * L[0] + gy * L[1])                                        # a face turned to the opening catches its glow
        bowl = .78 + .22 * (1 - np.clip(d / r, 0, 1) ** 2) + .16 * (xx * L[0] + yy * L[1]) / r   # a shallow carved dish, lighter toward the light
        grain = cv2.GaussianBlur(rng.normal(0, 1, (n, n)).astype(np.float32), (0, 0), .7 * K) * 9 + cv2.GaussianBlur(rng.normal(0, 1, (n, n)).astype(np.float32), (0, 0), 3 * K) * 26
        col = stone[None, None] * bowl[..., None] + grain[..., None] * .5
        col = col * (1 - rim[..., None]) + rimc * (1 + .5 * lit[..., None]) * rim[..., None]
        shadow = cv2.GaussianBlur(np.roll(m, (round(-L[1] * 1.2 * K), round(-L[0] * 1.2 * K)), (0, 1)), (0, 0), 1.0 * K)   # its shadow falls away from the light
        col *= (1 - .45 * shadow * (1 - m))[..., None]
        gm = np.clip(m * 1.15, 0, 1)[..., None]
        col = col * (1 - gm) + gold * np.clip(.82 + .9 * lit[..., None], .45, 1.5) * gm
        col = np.clip(col, 0, 255)
        a = .95 * (1 - sstep(r - .6, r + 1.8, d))                            # a soft edge: the cell's frame and the ring's glow stay the video's
        pre = cv2.resize(np.dstack([col * a[..., None], a]), (2 * P, 2 * P), interpolation=cv2.INTER_AREA)
        rgba[y - P:y + P, x - P:x + P] = pre
    al = rgba[..., 3:]
    bgr = np.where(al > 1e-4, rgba[..., :3] / np.maximum(al, 1e-4), 0)
    img = np.dstack([bgr[..., ::-1], al * 255]).round().clip(0, 255).astype(np.uint8)
    f = out or OUT / "horo" / "medals.webp"
    Image.fromarray(img, "RGBA").save(f, "WEBP", quality=92, alpha_quality=100, method=6)
    print(f.name, f.stat().st_size, "bytes")
    return f


def station(name, encode=True):
    """<name>/ video + poster (scene_video) and <name>.json: its tap areas, the zone of her lines, its own places.
    encode=False: only the json again (the video's facts kept from the last one)."""
    f = OUT / f"{name}.json"
    old = {} if encode else json.loads(f.read_text(encoding="utf-8"))
    vid = scene_video(name) if encode else old["video"]   # (its idle tail too)
    d = dict(STATIONS2[name])
    hot = [dict(id=k, x=b[0], y=b[1], w=r4(b[2] - b[0]), h=r4(b[3] - b[1]), station=None) for k, b in d.pop("hot").items()]
    j = dict(size=[vid["w"], vid["h"]], plate="plate.webp", lq="plate-lq.webp", video=vid, layers=d.pop("layers", []), hotspots=hot, flames=[], **d)
    if "life" in old:
        j["life"] = old["life"]   # the held frame's life (life_data) stays when only the json is written again
    f.write_text(json.dumps(j, separators=(",", ":")), encoding="utf-8")
    print(f"{name}.json", j["size"], vid["loop"])


def stations():
    for n in STATIONS2:
        station(n)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    what = sys.argv[1:] or ["room3", "tarot", "sphere", "stations", "audio"]
    for w in what:
        if w in STATIONS2:
            station(w)
        elif w.endswith("map") and w[:-3] in STATIONS2:
            station(w[:-3], encode=False)
        else:
            {"room3": room3, "room3map": lambda: room_map(name="room3"), "tarot": tarot, "sphere": sphere, "stations": stations, "audio": audio, "endframes": endframes, "life": life, "lifesheets": life_sheets, "horomedals": horo_medals}[w]()


if __name__ == "__main__":
    main()

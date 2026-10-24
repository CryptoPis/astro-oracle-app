"""Room v2 (the witch's tower room and the tarot ritual): layers, light, sound and video loops from the art references.
    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.room2_assets              # everything
    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.room2_assets room         # or: roommap, tarot, sphere, audio, video
Build time only, in a separate tool environment (never an app dependency):
    python -m venv %LOCALAPPDATA%\\astro-tools && %LOCALAPPDATA%\\astro-tools\\Scripts\\pip install numpy pillow opencv-python-headless imageio-ffmpeg
The originals stay outside the repository (../art-reference, override with ASTRO_ART). Outputs (static/chamber/room2/):
- room/room.webm (VP9) + room.mp4 (H.264): the room, an AI-animated loop (video2/room2-loop.mp4.mp4): no sound, its
  marks cropped off (5% of every side, then back to 720 x 1280), the last 0.7 s crossfaded into the first frames (a
  seamless loop), each under 3 MB; room/plate.webp (+ plate-lq.webp): its first frame, the poster.
- room.json: the tap areas (ROOM_HOT: boxes set by hand over the first frame, never overlapping, with their glow's
  shape), the candle flames (small bright warm blobs: the light flickers round them), the cat's eyes, the moon, the ball.
- tarot/tarot.webm + .mp4 + plate.webp, the same way from the tarot loop (video2/tarot2-loop.mp4.mp4: Medea at her table,
  400 x 736 scaled up to 720 wide), but as a ping-pong (forward, then back, eased at both turns: her pose never jumps); tarot.json: her tap areas, the zone of her spoken lines, the velvet's plane (the
  cards lie on it in perspective) and the deck's place.
- sphere/sphere.webm + .mp4 + plate.webp, the same way (a ping-pong) from the crystal ball loop (video2/sphere-loop.mp4.mp4:
  Medea behind the glowing ball); sphere.json: her tap areas, the zone of her lines, the ball's circle, the advice's place.
- audio (static/chamber/audio/): AAC .m4a, loudness-normalised as a phone's speaker plays it (above 250 Hz; the rumble
  under the drone, the fire and the purr cut); the music and the ambience loops seamless (the seam is
  crossfaded), the music 90-150 s; audio.json lists them. Video (static/chamber/room2/video/): short seamless loops on
  black, VP9 WebM + H.264 MP4, muted, under 600 KB each. Sources and licences: docs/ASSETS.md.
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

# the room's tap areas, set by hand over the video loop's first frame (room/plate.webp): id -> (box (x0, y0, x1, y1 in
# the frame's 0..1 units, never overlapping), the station a tap opens (None: a creature), the rim glow's shape: an
# "ellipse" in the box or a polygon in the box's own 0..1 units)
ARCH = [(0, .2), (.18, .05), (.5, 0), (.82, .05), (1, .2), (1, 1), (0, 1)]
ROOM_HOT = {
    "horo": ((.31, 0, .77, .11), "horo", "ellipse"),                     # the star dome
    "raven": ((.78, .045, .97, .13), None, "ellipse"),
    "moon": ((0, .10, .20, .27), "moon", ARCH),                          # the moon window (the cat sits on its sill)
    "cat": ((0, .27, .19, .37), None, "ellipse"),
    "aura": ((.24, .17, .46, .51), "aura", ARCH),                        # the mirror
    "num": ((.81, .165, 1, .345), "num", "ellipse"),                     # the armillary sphere
    "dream": ((.73, .35, 1, .50), "dream", [(0, .3), (.15, .08), (1, 0), (1, .55), (.2, .8), (0, .75)]),   # the book on its lectern
    "sphere": ((.46, .40, .67, .69), "sphere", [(.5, 0), (.85, .1), (.97, .4), (.8, .9), (.5, 1), (.2, .9), (.03, .4), (.15, .1)]),   # the crystal ball on its pedestal
    "tarot": ((0, .56, .45, .82), "tarot", "ellipse"),                   # the tarot table
    "coffee": ((.83, .645, 1, .725), "coffee", "ellipse"),               # the coffee cup
    "advisor": ((.555, .72, .665, .94), "advisor", "ellipse"),           # the black candle
    "gift": ((.745, .735, 1, 1), "gift", [(.04, .02), (1, 0), (1, 1), (0, 1)]),   # the chest
    "chart": ((0, .835, .51, 1), "chart", "ellipse"),                    # the scroll on its table
}
# flames the detector misses (the black candle's, in its dark surround; the one at the left edge)
ROOM_FLAMES = [dict(x=.612, y=.734, s=.016), dict(x=.073, y=.5, s=.012)]
ROOM_EYES = [dict(x=.1666, y=.2958, r=.0016), dict(x=.1814, y=.2958, r=.0016)]   # the cat's eyes (pale gold: set by hand)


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
    for old in AUDIO.glob("*"):
        if old.suffix in (".mp3", ".ogg") or (old.suffix == ".m4a" and old.stem not in meta):
            old.unlink()
    manifest = {"note": "written by scripts/room2_assets.py: decoded and looped by static/chamber/sound.js (effects not "
                        "listed here are synthesised); sources and licences in docs/ASSETS.md",
                "music": meta.pop("music"), "amb": {k[4:]: v for k, v in meta.items() if k.startswith("amb-")},
                "sfx": {k[4:]: v for k, v in meta.items() if k.startswith("sfx-")}}
    (AUDIO / "audio.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"audio total {total // 1024} KB")


# ───────────────────────── video ─────────────────────────
V_SRC = ART / "video"
# name: (source, what it is (seen in sampled frames), output width, start s, loop length s, crop (x0, y0, x1, y1) or None)
VIDEOS = {
    "flame": ("43424-436041748_medium.mp4", "candle flame", 96, 2, 4, (.40, .04, .60, .58)),
    "smoke": ("247797_medium.mp4", "smoke", 480, 4, 6, None),
    "fog": ("36098-410587726_medium.mp4", "fog", 640, 10, 8, None),
    "clouds": ("2106-154902020_medium.mp4", "clouds (fog)", 480, 6, 10, None),
    "dust": ("7955-205810628_medium.mp4", "dust", 540, 3, 6, None),
}
# inspected and not used: 7957-205810637 (dust again), 9552-220312331 (dense fog, not on black); istockphoto-*: skipped
MAX_VIDEO = 600 * 1024


def read_frames(src, start, dur, w, crop):
    import imageio_ffmpeg
    vf = []
    if crop:
        x0, y0, x1, y1 = crop
        vf.append(f"crop=iw*{x1 - x0}:ih*{y1 - y0}:iw*{x0}:ih*{y0}")
    vf.append(f"scale={w}:-2:flags=lanczos")
    gen = imageio_ffmpeg.read_frames(str(src), input_params=["-ss", str(start), "-t", str(dur)], output_params=["-vf", ",".join(vf), "-r", "24"])
    meta = next(gen)
    W, H = meta["size"]
    return [np.frombuffer(f, np.uint8).reshape(H, W, 3).astype(np.float32) for f in gen], (W, H)


def grade(fr, name):
    """On black: the floor crushed to 0, a little contrast; the flame keeps its colour and loses the candle below it."""
    if name == "flame":
        h = fr.shape[0]
        ramp = np.clip((np.arange(h) / h - .86) / .12, 0, 1)[:, None, None]   # the wax at the bottom fades to black
        fr = fr * (1 - ramp)
        return np.clip((fr - 18) * 1.08, 0, 255)
    g = fr.mean(2, keepdims=True)
    fr = g + (fr - g) * .35   # nearly grey: the room tints it
    lo, gain = {"smoke": (20, 1.8), "fog": (8, 1.7), "clouds": (20, 1.3), "dust": (10, 2.0)}[name]
    return np.clip((fr - lo) * gain, 0, 255)


def write(frames, size, path, codec, q, fps=24, gop=None):
    import imageio_ffmpeg
    W, H = size
    if codec == "vp9":
        params = ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", str(q), "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-an"]
    else:
        params = ["-c:v", "libx264", "-crf", str(q), "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an"]
    if gop:
        params += ["-g", str(gop)]
    w = imageio_ffmpeg.write_frames(str(path), (W, H), fps=fps, codec=None, quality=None, macro_block_size=2,
                                    output_params=params, pix_fmt_out="yuv420p")
    w.send(None)
    for f in frames:
        w.send(np.ascontiguousarray(f.astype(np.uint8)))
    w.close()
    return path.stat().st_size


def video():
    out = OUT / "video"
    out.mkdir(parents=True, exist_ok=True)
    meta = {}
    for name, (src, what, w, start, dur, crop) in VIDEOS.items():
        fade = .8
        frames, size = read_frames(V_SRC / src, start, dur + fade, w, crop)
        F = int(fade * 24)
        n = len(frames) - F
        frames = [grade(f, name) for f in frames]
        loopd = frames[:n]
        for i in range(F):   # the tail crossfades into the head: a seamless loop
            t = (i + .5) / F
            loopd[i] = frames[i] * t + frames[n + i] * (1 - t)
        sizes = {}
        for codec, ext, qs in (("vp9", "webm", (31, 36, 42)), ("h264", "mp4", (21, 25, 29))):
            for q in qs:
                sizes[ext] = write(loopd, size, out / f"{name}.{ext}", codec, q)
                if sizes[ext] <= MAX_VIDEO * (.5 if name == "flame" else 1):
                    break
        meta[name] = dict(w=size[0], h=size[1], dur=round(n / 24, 3), what=what)
        print(f"{name} ({what}): {src} {size} {n / 24:.1f}s webm {sizes['webm'] // 1024} KB, mp4 {sizes['mp4'] // 1024} KB")
    (OUT / "video.json").write_text(json.dumps(meta, separators=(",", ":")), encoding="utf-8")


# ───────────────────────── the room: the living painting (one AI-animated video loop) ─────────────────────────
# the scenes' videos (AI-animated loops): name -> source, ffmpeg filters (to 720 wide, its shape kept), the crossfade (s),
# the size cap per file, the loop: "pingpong" (forward, then back; the default: an AI clip's last frame never matches its
# first, and a crossfade between two poses still reads as a jump) or "crossfade" (only for a clip that ends where it began)
# - the room: its marks are "AI" in the top-left corner and "Dreamina AI" in the bottom-right one, each within 4% of its
#   edge: 5% comes off the top, the bottom and the right, nothing off the left (the moon window and the cat stay whole)
# - the tarot table (Medea): 400 x 736, no mark: scaled up (lanczos, a light unsharp, a fine film grain over the
#   upscale's smoothness)
# - the crystal ball (Medea, Google Veo): 720 x 1280 already, no mark; its sound track is dropped (every scene is muted)
SCENE_VIDEOS = {
    "room": (ART / "video2" / "room2-loop.mp4.mp4", "crop=iw*.95:ih*.9:0:ih*.05,scale=720:-2:flags=lanczos", .7, 3 * 1024 * 1024, "crossfade"),
    "tarot": (ART / "video2" / "tarot2-loop.mp4.mp4", "scale=720:-2:flags=lanczos,unsharp=5:5:.55:5:5:0,noise=c0s=3:c0f=t", .8, int(2.5 * 1024 * 1024), "pingpong"),
    "sphere": (ART / "video2" / "sphere-loop.mp4.mp4", "scale=720:-2:flags=lanczos", .8, int(2.5 * 1024 * 1024), "pingpong"),
}
SCENE_FPS = 24   # both sources' real frame rate (the room's 121 distinct frames in 5 s are stamped 60): more would only repeat
TURN_EASE = 4    # pingpong: frames over which the playhead slows to a stop at each end, and sets off again


def scene_frames(src, vf):
    import imageio_ffmpeg
    gen = imageio_ffmpeg.read_frames(str(src), output_params=["-map", "0:v:0", "-vf", f"{vf},fps={SCENE_FPS}", "-an"])
    meta = next(gen)
    W, H = meta["size"]
    return np.stack([np.frombuffer(f, np.uint8).reshape(H, W, 3) for f in gen]), (W, H)


def seam(a, b):
    return float(np.abs(a.astype(np.float32) - b.astype(np.float32)).mean())


def crossfade(fr, F):
    """A loop of len(fr) - F frames: the tail crossfades into the head."""
    n = len(fr) - F
    loopd = fr[:n].copy()
    for i in range(F):
        t = (i + .5) / F
        loopd[i] = np.clip(fr[i].astype(np.float32) * t + fr[n + i].astype(np.float32) * (1 - t) + .5, 0, 255).astype(np.uint8)
    return loopd


def pingpong(fr, E=TURN_EASE):
    """Forward, then back: no seam at all (each turn is the same frame). The playhead's speed ramps linearly from 1 to 0
    over the last E frames before a turn and back up over the first E after it, so the motion settles and sets off
    rather than bouncing. Fractional times blend their two neighbours. One way: E ramping up + the middle + E ramping
    down covers the clip's D = N - 1 steps in L = D + E frames; the loop is 2L frames."""
    N = len(fr); D = N - 1; L = D + E
    v = np.ones(L); r = (np.arange(E) + .5) / E; v[:E] = r; v[-E:] = r[::-1]
    t = np.concatenate([[0.], np.cumsum(v)[:-1]])   # t[0] = 0 ... t[L-1] = D - v[-1]: the turn frame itself is t = D
    times = np.concatenate([t, D - t])
    out = np.empty((len(times),) + fr.shape[1:], np.uint8)
    for k, x in enumerate(times):
        i = min(int(x), D - 1); a = x - i
        out[k] = fr[i] if a < 1e-3 else np.clip(fr[i].astype(np.float32) * (1 - a) + fr[i + 1].astype(np.float32) * a + .5, 0, 255).astype(np.uint8)
    return out


def scene_video(name):
    """name/name.webm (VP9) + .mp4 (H.264), muted, a seamless loop (pingpong or crossfade, SCENE_VIDEOS), under the cap;
    name/plate.webp (+ plate-lq.webp): the loop's first frame, the poster (the first paint, and the whole scene when the
    video cannot play). The scene's old files (cut-out layers, hit map) go: they no longer match the video."""
    src, vf, fade, cap, mode = SCENE_VIDEOS[name]
    out = OUT / name
    out.mkdir(parents=True, exist_ok=True)
    fr, size = scene_frames(src, vf)
    N, F = len(fr), int(round(fade * SCENE_FPS))
    step = np.mean([seam(fr[i], fr[i + 1]) for i in range(0, N - 1, 6)])
    print(f"{name}: {N} frames {size} at {SCENE_FPS} fps; first/last differ by {seam(fr[0], fr[-1]):.2f} (a frame step: {step:.2f})")
    loopd = pingpong(fr) if mode == "pingpong" else crossfade(fr, F)
    n = len(loopd)
    print(f"{name}: {mode} loop of {n} frames; its seam (last -> first) differs by {seam(loopd[-1], loopd[0]):.2f}")
    sizes = {}
    for codec, ext, qs in (("vp9", "webm", (34, 38, 42, 46, 50)), ("h264", "mp4", (23, 26, 29, 32))):
        for q in qs:
            sizes[ext] = write(loopd, size, out / f"{name}.{ext}", codec, q, fps=SCENE_FPS, gop=SCENE_FPS)
            if sizes[ext] <= cap:
                break
        print(f"{name}.{ext}: q {q}, {sizes[ext] // 1024} KB")
    save_webp(loopd[0].astype(np.float32), out / "plate.webp", 82)
    Image.fromarray(loopd[0]).resize((48, round(48 * size[1] / size[0])), Image.LANCZOS).save(out / "plate-lq.webp", "WEBP", quality=50)
    for old in out.glob("*"):
        if old.name not in ("plate.webp", "plate-lq.webp", f"{name}.webm", f"{name}.mp4"):
            old.unlink()
    return dict(file=name, w=size[0], h=size[1], fps=SCENE_FPS, dur=round(n / SCENE_FPS, 3), loop=mode)


def room_video():
    return scene_video("room")


def room_map(vid=None):
    """room.json from the poster: the tap areas (hand-set over the first frame), their glow shapes, the candle flames
    (small bright warm blobs: the light flickers round them), the cat's eyes, the moon and the crystal ball."""
    full = load_any(OUT / "room" / "plate.webp")
    H, W = full.shape[:2]
    old = json.loads((OUT / "room.json").read_text(encoding="utf-8")) if (OUT / "room.json").exists() else {}
    hot = []
    for k, (box, station, shape) in ROOM_HOT.items():
        x0, y0, x1, y1 = box
        hot.append(dict(id=k, x=x0, y=y0, w=r4(x1 - x0), h=r4(y1 - y0), station=station, shape=shape))
    # a video frame is softer than a painting: its white-hot cores are a little cooler
    skip = [ROOM_HOT[k][0] for k in ("horo", "moon", "coffee")] + [(.10, .58, .38, .64)]   # the stars, the moon, the cup, the cards
    fl = flames(full, W, H, skip=skip, hot=(232, 190, 200), warm=60) + ROOM_FLAMES
    for f in fl:
        f["s"] = min(f["s"], .02)
    room = dict(size=[W, H], plate="plate.webp", lq="plate-lq.webp", video=vid or old.get("video"), layers=[], hotspots=hot, flames=fl)
    room["eyes"] = ROOM_EYES
    room["moon"] = blobs(full, W, H, ROOM_HOT["moon"][0], lambda r, g, b: (r > 200) & (g > 200) & (b > 190), 1)[0]
    room["ball"] = blobs(full, W, H, ROOM_HOT["sphere"][0], lambda r, g, b: (b > 140) & (r > 90) & (g < 150) & (b - g > 40), 1)[0]
    (OUT / "room.json").write_text(json.dumps(room, separators=(",", ":")), encoding="utf-8")
    print("room: flames", len(fl), "eyes", room["eyes"], "moon", room["moon"], "ball", room["ball"])


def load_any(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32)


def room():
    room_map(room_video())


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


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    what = sys.argv[1:] or ["room", "tarot", "sphere", "audio", "video"]
    for w in what:
        {"room": room, "roommap": room_map, "tarot": tarot, "sphere": sphere, "audio": audio, "video": video}[w]()


if __name__ == "__main__":
    main()

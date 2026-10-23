"""Lists the recorded sound of Astro Room (static/chamber/audio/) in audio.json, and checks the budget.

    python -m scripts.audio_assets

Files (see docs/ASSET_REQUESTS.md; sources and licences in docs/ASSETS.md, CC0 or Pixabay licence only):
- ambient.ogg (Opus, ~96 kbps) and ambient.m4a (AAC fallback): the music loop, 60-120 s, seamless;
- sfx-<name>.mp3, one per effect (<= 30 KB each), name one of: tap, whoosh, shuffle, pick, flip, page, candle, shimmer,
  chest, coin, wipe, reveal. An effect without a file is synthesised by static/chamber/sound.js.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "static" / "chamber" / "audio"
NAMES = ("tap", "whoosh", "shuffle", "pick", "flip", "page", "candle", "shimmer", "chest", "coin", "wipe", "reveal")
SFX_MAX = 30 * 1024
MUSIC_MAX = 1600 * 1024   # 120 s at ~96 kbps


def build() -> dict:
    music = {k: f.name for k, f in (("ogg", AUDIO / "ambient.ogg"), ("m4a", AUDIO / "ambient.m4a")) if f.exists()}
    sfx = {n: f"sfx-{n}.mp3" for n in NAMES if (AUDIO / f"sfx-{n}.mp3").exists()}
    return {"note": "written by scripts/audio_assets.py: the recorded music loop and effects present in this folder"
                    " (any missing one is synthesised by the room)", "music": music or None, "sfx": sfx}


def problems(m: dict) -> list[str]:
    out = []
    for f in (m["music"] or {}).values():
        if (AUDIO / f).stat().st_size > MUSIC_MAX:
            out.append(f"{f} is over {MUSIC_MAX // 1024} KB")
    for f in m["sfx"].values():
        if (AUDIO / f).stat().st_size > SFX_MAX:
            out.append(f"{f} is over {SFX_MAX // 1024} KB")
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    m = build()
    (AUDIO / "audio.json").write_text(json.dumps(m, indent=1) + "\n", "utf-8")
    print(f"music: {m['music']}, effects: {sorted(m['sfx'])}")
    for p in problems(m):
        print("TOO BIG:", p)


if __name__ == "__main__":
    main()

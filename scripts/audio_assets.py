"""Checks the recorded sound of Astro Room (static/chamber/audio/) against audio.json and the budget.
    python -m scripts.audio_assets
The files and audio.json are made by scripts/room2_assets.py (AAC .m4a: the music loop, the ambience loops - fire, rain -
the wind's gusts and the recorded effects; sources and licences in docs/ASSETS.md, Pixabay licence only). Effects that are
not listed are synthesised by static/chamber/sound.js. Exit code 1 when a listed file is missing or the budget is broken.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "static" / "chamber" / "audio"
TOTAL_MAX = 3 * 1024 * 1024        # what one page fetches ("/" or /next)
MUSIC_SECONDS = (90, 150)


def entries(m: dict) -> list[tuple[str, dict]]:
    return [("music", m["music"])] + [(f"amb-{k}", v) for k, v in m.get("amb", {}).items()] + [(f"sfx-{k}", v) for k, v in m.get("sfx", {}).items()] + \
        [(e["file"].rsplit(".", 1)[0], e) for e in m.get("owl", [])] + \
        ([("music-next", m["music_next"])] if "music_next" in m else [])   # /next's own: the recorded owl (CC BY 3.0) and music bed


def page(name: str, nxt: bool) -> bool:
    """what one page fetches: "/" the music, fire, rain, wind and effects; /next its own music bed, the wind, the effects
    and the owl (no fire, no rain, never music.m4a)"""
    own = name.startswith("owl-") or name == "music-next"
    return own or name.startswith(("sfx-", "amb-wind")) if nxt else not own


def problems(m: dict) -> list[str]:
    out, total = [], {False: 0, True: 0}
    for name, e in entries(m):
        f = AUDIO / e["file"]
        if not f.exists():
            out.append(f"{name}: {e['file']} is missing")
            continue
        for nxt in total:
            total[nxt] += f.stat().st_size if page(name, nxt) else 0
    for nxt, t in total.items():
        if t > TOTAL_MAX:
            out.append(f"{'/next' if nxt else '/'}'s sound is {t // 1024} KB, over {TOTAL_MAX // 1024} KB")
    for k in ("music", "music_next"):
        if k in m and not MUSIC_SECONDS[0] <= m[k]["dur"] <= MUSIC_SECONDS[1]:
            out.append(f"the {k} loop is {m[k]['dur']} s")
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    m = json.loads((AUDIO / "audio.json").read_text(encoding="utf-8"))
    for name, e in entries(m):
        f = AUDIO / e["file"]
        print(f"{name}: {e['file']} {e['dur']} s{' loop' if e.get('loop') else ''} {f.stat().st_size // 1024 if f.exists() else '-'} KB")
    bad = problems(m)
    for p in bad:
        print("PROBLEM:", p)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

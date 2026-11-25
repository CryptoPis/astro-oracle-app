"""The new tarot deck: art-reference/tarot-deck/*.png -> static/img/tarot2/*.webp + deck.json.

    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.tarot_deck_assets

Build time only (Pillow, in the tool environment; never an app dependency). The originals stay outside the repository
(../art-reference/tarot-deck, override with ASTRO_ART). Each PNG named after a card (back.png, fool.png ... world.png)
becomes a WebP fitted inside 600 x 1000 (its own shape kept: the app crops to the card's frame), its quality lowered
step by step until it is under 90 KB. The images carry no text: the app writes the card's name in HTML.
deck.json lists the cards the new deck holds ({"cards": [...], "back": true|false}); the app (frontend/app.html,
DECK2) uses them in place of the old faces and keeps the old (aged, in the tarot ritual) face for every card missing.
Without the folder, deck.json lists nothing and the old deck stays.
"""
import json
import os
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART = Path(os.environ.get("ASTRO_ART", ROOT.parent / "art-reference"))
SRC = ART / "tarot-deck"
OUT = ROOT / "static" / "img" / "tarot2"
CARDS = ("fool", "magician", "high_priestess", "empress", "emperor", "hierophant", "lovers", "chariot", "strength", "hermit",
         "wheel_of_fortune", "justice", "hanged_man", "death", "temperance", "devil", "tower", "star", "moon", "sun",
         "judgement", "world")
SIZE = (600, 1000)
CAP = 90 * 1024


def convert(src, dest):
    im = Image.open(src).convert("RGB")
    im.thumbnail(SIZE, Image.LANCZOS)   # fitted inside, never upscaled
    for q in (86, 80, 74, 68, 62, 56, 50, 44, 38):
        im.save(dest, "WEBP", quality=q, method=6)
        if dest.stat().st_size <= CAP:
            break
    return im.size, q, dest.stat().st_size


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    have = []
    for name in ("back",) + CARDS:
        src = SRC / f"{name}.png"
        dest = OUT / f"{name}.webp"
        if not src.exists():
            dest.unlink(missing_ok=True)   # a card taken out of the folder falls back to the old face
            continue
        size, q, n = convert(src, dest)
        have.append(name)
        print(f"{name}: {size[0]}x{size[1]} q {q} {n // 1024} KB" + ("  (over the cap)" if n > CAP else ""))
    cards = [c for c in CARDS if c in have]
    (OUT / "deck.json").write_text(json.dumps({"cards": cards, "back": "back" in have}, separators=(",", ":")), encoding="utf-8")
    print(f"deck.json: {len(cards)} of {len(CARDS)} faces, back {'yes' if 'back' in have else 'no'}" + ("" if SRC.exists() else f"  ({SRC} not found)"))


if __name__ == "__main__":
    main()

"""Astro Room's painted scenes (static/chamber/scene/, scenes.js): every painted station has its plate at both levels,
the plates stay within budget, their anchors lie on the plate, and no art original slips into the repository."""
import base64
import json
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SC = ROOT / "static" / "chamber" / "scene"
MANIFEST = json.loads((SC / "scenes.json").read_text("utf-8"))
PLATES = MANIFEST["plates"]
CONF_IDS = re.findall(r"^  (\w+): \{ el:", (ROOT / "static" / "chamber" / "scenes.js").read_text("utf-8"), re.M)
STATIONS = re.findall(r'\{ id: "(\w+)", view:', (ROOT / "static" / "chamber" / "stations.js").read_text("utf-8"))
BUDGET = {"high": 260 * 1024, "medium": 140 * 1024, "lite": 140 * 1024}   # one plate, bytes


def test_every_configured_station_has_a_plate():
    assert CONF_IDS, "no painted station configured"
    for sid in CONF_IDS:
        assert sid in PLATES, sid
        assert sid in STATIONS or sid == "horo", sid


def test_plate_files_sizes_and_budget():
    for sid, p in PLATES.items():
        for level, f in p["files"].items():
            path = SC / f["path"]
            assert path.exists(), path
            with Image.open(path) as im:
                assert im.format == "WEBP" and im.mode == "RGB", (path, im.mode)   # no alpha: Safari premultiplies it
                assert im.size == (f["w"], f["h"]), path
            assert abs(f["w"] / f["h"] - 0.6) < 0.01, path
            assert path.stat().st_size == f["bytes"] <= BUDGET[level], (path, f["bytes"])


def test_anchor_size_and_light_map():
    for sid, p in PLATES.items():
        ax, ay = p["anchor"]
        assert 0.15 < ax < 0.85 and 0.2 < ay < 0.85, (sid, p["anchor"])   # the object stays clear of the bars and the plaque
        assert 0.05 < p["size"] < 0.8, sid
        head, data = p["light"].split(",", 1)
        assert head == "data:image/png;base64"
        assert len(base64.b64decode(data)) < 6000, sid


def test_no_original_art_in_the_repository():
    for path in (ROOT / "static").rglob("*.png"):
        assert "ChatGPT" not in path.name, path
    for path in SC.iterdir():
        assert path.suffix in (".webp", ".json"), path

"""Astro Room: the connection classes (static/chamber/budget.js, run in Node) and the weight of the way in.

- Data Saver / 2G keep the paintings still, 3G is "slow"
- the first paint (the page, the room's CSS and the modules main.js loads before the Room shows) stays under 200 KB gzip
- the old 3D room never comes back into the runtime: no three.js, no engine modules, no hero models or old scene art
"""
import gzip
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
NODE = shutil.which("node")
BOOT = ["main", "stations", "budget", "room2", "living", "ghost", "magic"]   # what main.js loads before the Room shows
GONE = ["room", "full", "shell", "post", "tex", "fx", "hero", "adapt", "lite", "scenes", "labels", "reflect", "tier",
        "stage-tarot", "stage-sphere", "stage-gift", "stage-horo", "stage-moon", "stage-coffee"]


def run(js: str):
    if not NODE:
        pytest.skip("node is not installed")
    src = f"import * as G from {json.dumps((CH / 'budget.js').as_uri())};\n{js}"
    out = subprocess.run([NODE, "--input-type=module", "-e", src], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def gz(p: Path) -> int:
    return len(gzip.compress(p.read_bytes(), 9))


def test_connection_classes():
    r = run("""console.log(JSON.stringify([G.connection(null), G.connection({ saveData: true, effectiveType: "4g" }), G.connection({ effectiveType: "2g" }),
      G.connection({ effectiveType: "slow-2g" }), G.connection({ effectiveType: "3g" }), G.connection({ effectiveType: "4g", downlink: .8 }), G.connection({ effectiveType: "4g", downlink: 10 })]));""")
    assert r == ["ok", "save", "save", "save", "slow", "slow", "ok"]


def test_first_paint_is_light():
    files = [ROOT / "static" / "index.html", CH / "chamber.css"] + [CH / f"{m}.js" for m in BOOT]
    assert sum(gz(f) for f in files) < 200_000


def test_the_old_3d_room_is_gone_from_the_runtime():
    for m in GONE:
        assert not (CH / f"{m}.js").exists(), m
    for d in ("hero", "scene", "img", "room2/room", "room2/video"):
        assert not (CH / d).exists(), d
    assert not (ROOT / "static" / "vendor").exists()
    src = "".join(p.read_text(encoding="utf-8") for p in CH.glob("*.js")) + (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert "three-0.160" not in src and ".glb" not in src
    loads = set(re.findall(r'load\("([\w-]+)"\)', (CH / "main.js").read_text(encoding="utf-8")))
    assert not loads & set(GONE) and loads <= {p.stem for p in CH.glob("*.js")}, loads

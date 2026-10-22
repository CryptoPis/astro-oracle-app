"""Astro Room (FULL): the room's own reflections and the fixed objects (bugs 3c-3f, 2026-10-22).

- reflect.js decodes what the materials write (the colour finish in full.js) back to linear light, so the reflections
  carry the room's real brightness: decode(finish(x)) must give x back, and its constants must be full.js's.
- the mirror's glass reflects a capture of the room made from its own place (it was an empty dark hole);
- gold, brass and glaze get the room's reflections and candle glints (they read as matte paint);
- the coffee table's top is the room's photographed oak (it was blurry stretched stripes), the saucer has a real well;
- the dream book's pages have a texture made for the page (they tiled a small detail map: blurry, low-res);
- the astrolabe is a turned object with depth that leans off the wall (it read as a flat sticker).
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
HERO = ROOT / "scripts" / "hero" / "assets"
NODE = shutil.which("node")


def node(js: str):
    if not NODE:
        pytest.skip("node is not installed")
    src = f"import * as R from {json.dumps((CH / 'reflect.js').as_uri())};\n{js}"
    out = subprocess.run([NODE, "--input-type=module", "-e", src], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_decode_undoes_the_colour_finish():
    samples = [[0, 0, 0], [.01, .02, .005], [.1, .08, .05], [.3, .2, .1], [.47, .4, .3], [.6, .5, .2], [1.2, .9, .4], [1.8, 1.2, .5]]
    back = node(f"console.log(JSON.stringify({json.dumps(samples)}.map((c) => R.decodeJS(R.finishJS(c)))))")
    for s, b in zip(samples, back):
        for x, y in zip(s, b):
            assert abs(x - y) <= max(.004, x * .03), (s, b)
    # a flame's core (far over white) comes back capped near 2.4 (the roll-off leaves it no more precision), hue kept
    (r, g, b), = node("console.log(JSON.stringify([R.decodeJS(R.finishJS([3, 2, 1]))]))")
    assert 2.3 < r < 2.6 and abs(g / r - 2 / 3) < .01 and abs(b / r - 1 / 3) < .01


def test_reflections_use_the_finish_constants_of_full_js():
    full = (CH / "full.js").read_text(encoding="utf-8")
    fin = node("console.log(JSON.stringify(R.FINISH))")
    assert f"gl_FragColor.rgb * {fin['exposure']}" in full and f"const float K = {fin['K']}" in full
    assert "vec3(" + ", ".join(str(x) for x in fin["black"]) + ")" in full


def test_the_room_is_captured_and_used():
    full = (CH / "full.js").read_text(encoding="utf-8")
    assert "await captureReflections();" in full and "recapture: () => captureReflections()" in full
    assert full.index("await captureReflections();") < full.index("warm = 11; await new Promise")   # captured before the warm-up compiles
    room = (CH / "room.js").read_text(encoding="utf-8")
    assert "uniform samplerCube uEnv" in room and "reflect(I, normalize(vN))" in room   # the mirror reflects for real
    assert "function setReflections(envTex, mirrorTex)" in room and "const envFor = () =>" in room
    hero = (CH / "hero.js").read_text(encoding="utf-8")
    assert "o.envMap = room.envFor()" in hero and "room.reflective.add(out[name])" in hero and "await engine.recapture()" in hero
    shell = (CH / "shell.js").read_text(encoding="utf-8")
    assert "vec3 chGlint(" in shell and "reflectedLight.directSpecular += min(gl, vec3(8.0))" in shell


def test_the_fixed_objects():
    coffee = (HERO / "coffee.mjs").read_text(encoding="utf-8")
    assert '{ mat: "tabletop", geo: top }' in coffee and "1 / .9);" in coffee
    saucer = re.search(r"porc\.push\(lathe\(\[(.*?)\], 96\)", coffee, re.S).group(1)
    assert saucer.count("[") >= 30   # many rings: the bake draws the cup's shadow and the slope's light
    hero = (CH / "hero.js").read_text(encoding="utf-8")
    assert '"tabletop", "pages"' in hero and "if (L.page) { o.map = X.page(" in hero and "if (L.floorPhoto)" in hero
    assert "function page(size = 1024" in (CH / "tex.js").read_text(encoding="utf-8")
    num = (HERO / "num.mjs").read_text(encoding="utf-8")
    assert '{ name: "lean", pos: [0, .67, 0], rot: [-.085, 0, 0]' in num and 'parent: "mater"' in num
    manifest = json.loads((CH / "hero" / "manifest.json").read_text(encoding="utf-8"))
    sizes = {a["name"]: a["high"]["gzip"] for a in manifest["assets"]}
    assert sizes["num"] < 170_000 and sizes["coffee"] < 110_000, sizes

"""Oracle chamber: adaptive quality inside a graphics level (static/chamber/adapt.js) and the colour finish's roll-off
(static/chamber/full.js), run in Node.

- a slow window lowers the render scale one step, never below the level's floor, and not twice inside the cooldown
- only several calm windows in a row raise it again, never above 1
- the particle share: Medium draws half of High, less again when the scale has dropped
- the highlight roll-off leaves colours below the knee untouched and never reaches flat white
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
NODE = shutil.which("node")


def run(js: str):
    if not NODE:
        pytest.skip("node is not installed")
    src = f"import * as A from {json.dumps((CH / 'adapt.js').as_uri())};\n{js}"
    out = subprocess.run([NODE, "--input-type=module", "-e", src], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_slow_window_steps_the_scale_down_to_the_floor_with_a_cooldown():
    r = run("""let s = { scale: 1, calm: 0, last: -1e9 }; const out = [];
      s = A.adapt(s, 25, 0, "high"); out.push(s.scale);          // slow: one step down
      s = A.adapt(s, 25, 500, "high"); out.push(s.scale);        // inside the cooldown: unchanged
      for (let t = 2000; t <= 20000; t += 2000) s = A.adapt(s, 30, t, "high");
      out.push(s.scale);                                         // many slow windows: the floor, not below
      let m = { scale: 1, calm: 0, last: -1e9 }; for (let t = 0; t <= 20000; t += 2000) m = A.adapt(m, 30, t, "medium");
      out.push(m.scale);
      console.log(JSON.stringify(out));""")
    assert r == [0.9, 0.9, 0.7, 0.75]


def test_only_calm_windows_in_a_row_raise_the_scale_and_never_above_one():
    r = run("""let s = { scale: .8, calm: 0, last: -1e9 }; const out = [];
      s = A.adapt(s, 10, 0, "high"); s = A.adapt(s, 10, 100, "high"); out.push(s.scale);   // two calm windows: not yet
      s = A.adapt(s, 16, 200, "high"); out.push([s.scale, s.calm]);                        // an ordinary window resets the run
      for (let i = 0; i < 3; i++) s = A.adapt(s, 10, 300 + i * 100, "high"); out.push(s.scale);   // three calm in a row: +0.05
      let u = { scale: .98, calm: 0, last: -1e9 }; for (let i = 0; i < 3; i++) u = A.adapt(u, 10, i * 3000, "high"); out.push(u.scale);
      console.log(JSON.stringify(out));""")
    assert r == [0.8, [0.8, 0], 0.85, 1]


def test_particle_share_follows_level_and_scale():
    r = run("""console.log(JSON.stringify([A.particleShare("high", 1), A.particleShare("medium", 1), A.particleShare("high", .8), A.particleShare("high", .7), A.particleShare("medium", .75)]));""")
    assert r == [1, 0.5, 0.75, 0.55, 0.275]


def test_highlight_rolloff_keeps_midtones_and_never_clips():
    if not NODE:
        pytest.skip("node is not installed")
    src = (CH / "full.js").read_text(encoding="utf-8")
    glsl = re.search(r'export const SHOULDER = "(.*?)"\s*\n\s*\+ "(.*?)";', src, re.S)
    assert glsl, "SHOULDER not found"
    body = glsl.group(1) + glsl.group(2)
    # the GLSL is simple enough to run as JS: float/vec3 maths on one channel triple
    js = body.replace("vec3 chShoulder(vec3 c) {", "function sh(c) {").replace("float m = max(c.r, max(c.g, c.b));", "const m = Math.max(...c);")
    js = js.replace("const float K = 0.62;", "const K = 0.62;").replace("float r = ", "const r = ").replace("exp(", "Math.exp(")
    js = js.replace("return c * (r / m);", "return c.map((x) => x * (r / m));")
    out = subprocess.run([NODE, "--input-type=module", "-e", js + "\nconsole.log(JSON.stringify([sh([.3, .2, .1]), sh([.62, .5, .1]), sh([1.3, .9, .4]), sh([8, 6, 3]), sh([40, 40, 40])]));"],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    a, b, c, d, e = json.loads(out.stdout)
    assert a == [0.3, 0.2, 0.1] and b == [0.62, 0.5, 0.1]          # below the knee: untouched
    assert max(c) < 1 and max(d) < 1 and max(e) <= 1                 # bright: rolled off towards 1, never past it
    assert abs(c[1] / c[0] - 0.9 / 1.3) < 1e-9                        # the hue (channel ratios) is kept

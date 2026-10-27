"""The aura selfie: the live camera only, a head-turn check on the phone (static/chamber/liveness.js, vendor/liveness/)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
V = CH / "vendor" / "liveness"


def node(js: str):
    exe = shutil.which("node")
    if not exe:
        pytest.skip("node is not installed")
    r = subprocess.run([exe, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_the_tracker_needs_both_sides_in_time_with_a_face_throughout():
    uri = json.dumps((CH / "liveness.js").as_uri())
    js = f"""import({uri}).then(({{ createTracker, yawOf }}) => {{
      const face = (r) => ({{ landmarks: [[100, 100], [160, 100], [130 + 60 * r, 130]] }});   // eyes 60 apart, the nose offset r eye distances
      const run = (seq, step = 100) => {{ const t = createTracker(); let st; seq.forEach((r, i) => {{ st = t.feed(r === null ? null : face(r), i * step); }}); return st.status; }};
      const out = {{}};
      out.yaw = [yawOf(face(0)), yawOf(face(.5)), yawOf(face(-.5))];
      out.both = run([0, .1, .3, .35, .1, 0, -.3, -.35, 0]);                        // left, then right
      out.bothRev = run([0, -.3, -.3, 0, .3, .3, 0]);                               // right, then left
      out.oneSide = run([0, .3, .3, .1, 0, .1, .05, 0, .1, 0], 700);                // only one side, until the 6 s run out
      out.jitter = run([0, .3, 0, .3, 0, -.3, 0, -.3, 0]);                          // single noisy frames never count
      out.gone = run([0, .1, null, null, null, null, null, null, null, null, null], 200);   // the face left for over 0.8 s
      out.wait = run([null, null, null]);                                          // no face yet: still waiting, never a verdict
      out.late = run([0, .3, .3, 0, 0, 0, 0, 0, 0, 0, 0, 0, -.3, -.3], 600);      // the second side after 6 s: too late
      console.log(JSON.stringify(out));
    }})"""
    o = node(js)
    assert o["yaw"] == [0, .5, -.5]
    assert o["both"] == "ok" and o["bothRev"] == "ok"
    assert o["oneSide"] == "timeout" and o["jitter"] != "ok" and o["gone"] == "no_face" and o["wait"] == "wait" and o["late"] == "timeout"


def test_the_flow_sends_only_a_verified_frame_and_falls_back_to_one_live_frame():
    src = (CH / "liveness.js").read_text(encoding="utf-8")
    assert "export const YAW_T = .22, FRONT = .12, TURN_MS = 6000" in src
    assert 'c.fail("camLiveFail")' in src and 'return c.done(b, { liveness: "unavailable" })' in src and 'return c.done(r.frame, { liveness: "ok" })' in src
    # nothing leaves the phone for the check: no fetch/XHR/beacon, only our own library files as <script>s
    assert not re.search(r"\bfetch\(|XMLHttpRequest|sendBeacon|WebSocket", src)
    assert "vendor/liveness/" in src and "cdn" not in src.lower()


def test_the_aura_station_is_live_camera_only():
    st = (CH / "station2.js").read_text(encoding="utf-8")
    a = (CH / "aura2.js").read_text(encoding="utf-8")
    flow = st[st.index("function photoParch("):st.index("/* ── her, and the creatures")]
    assert "if (live) row.append(take); else row.append(take, gal);" in flow and "if (!live) p.append(camIn, galIn);" in flow   # no gallery, no file picker
    assert 'if (!B.Cam || !B.Cam.supported()) return void oops({ code: "live_only" });' in flow and "run: live" in flow
    assert "live: async (c) =>" in a and 'fd.append("source", "live")' in a and 'fd.append("liveness"' in a
    options = a[a.index("photo = S.photoParch("):a.index("glassBtn = el(")]
    assert "gallery" not in options and "native" not in options   # its photo parchment carries no gallery and no file picker
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert ".cam.auto #camShot, .cam.auto #camFlip, .cam.auto .cam-err-row { display: none; }" in app   # the auto mode hides every other way in
    assert 'id="camRetry"' in app and "runHook(apiFor(++runId))" in app


def test_the_library_is_self_hosted_small_and_licensed():
    files = {p.name: p.stat().st_size for p in V.iterdir()}
    assert {"tf-core.min.js", "tf-converter.min.js", "tf-backend-cpu.min.js", "tf-backend-webgl.min.js", "blazeface.min.js", "model.json",
            "group1-shard1of1.bin", "LICENSE-Apache-2.0.txt", "README.md"} <= set(files)
    assert sum(files.values()) < 2.2 * 1024 * 1024   # about 1.6 MB raw; gzip makes the JavaScript about a quarter of it
    assert "Apache License" in (V / "LICENSE-Apache-2.0.txt").read_text(encoding="utf-8")
    html = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    main = (CH / "main.js").read_text(encoding="utf-8")
    assert "vendor/liveness" not in html and "vendor/liveness" not in main   # loaded by liveness.js only, i.e. only inside the aura station
    srv = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    assert '"/static/chamber/vendor/"' in srv and "immutable" in srv   # cached for a year by its ?v=


def test_the_camera_words_exist_in_three_languages():
    html = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    for key in ("camLiveHint", "camLiveHold", "camLiveOk", "camLiveFail", "camLiveOnly", "camRetry", "photoPrivacyLive"):
        assert len(re.findall(rf'\b{key}:"[^"]+"', html)) == 3, key
    st = (CH / "stations.js").read_text(encoding="utf-8")
    assert st.count("u2_e_live:") == 3
    assert 'camLiveOk:"I see you."' in html and "I cannot see you clearly yet. Face the light and turn slowly, left, then right." in html

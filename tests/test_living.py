"""The living room (2026-11-27): the rest picture never looks stopped. Actors (json `actors`, scripts/actor_patch.py),
the code life and rare events in living.js, the entry door (room2.js door(), scripts/door_clip.py)."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
R2 = CH / "room2"
LIV = (CH / "living.js").read_text(encoding="utf-8")


def scenes():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in R2.glob("*.json")}


def test_actor_manifests_are_valid():
    """every registered behaviour: its patch (webm + mp4), its mask when actor_patch measured one, a box inside the
    picture, a duration, a weight; a tap names one of its behaviours"""
    for name, j in scenes().items():
        for aid, a in (j.get("actors") or {}).items():
            assert a["b"], (name, aid)
            if "tap" in a:
                assert a["tap"] in a["b"], (name, aid)
            for k, b in a["b"].items():
                x, y, w, h = b["box"]
                assert 0 <= x and 0 <= y and 0 < w and 0 < h and x + w <= 1.0001 and y + h <= 1.0001, (name, aid, k)
                assert 0 < b["dur"] < 20 and b["w"] > 0 and b["blend"] in (0, 3), (name, aid, k)
                for ext in ("webm", "mp4"):
                    assert (R2 / name / f"{b['file']}.{ext}").stat().st_size < 1_000_000, (name, aid, k)
                if b.get("rms"):
                    assert (R2 / name / f"{b['file']}-m.webp").exists() and max(b["rms"]) <= 12


def test_the_entry_door():
    j = scenes()["room3"]
    d = j["door"]
    assert d["file"] == "door/door" and 2 < d["dur"] < 12
    assert (R2 / "door" / "door.webm").stat().st_size <= 2_000_000 and (R2 / "door" / "door.mp4").exists()
    room = (CH / "room2.js").read_text(encoding="utf-8")
    assert "door() {" in room and "lv.hold();" in room and "lv.go();" in room   # the room's intro waits behind the door
    assert "setTimeout(() => { if (!v.classList.contains(\"on\")) end(); }, 3000);" in room   # never stuck behind it
    assert 'lv.life === "full" && conn !== "save" && !B.reduced' in room   # else a fade from black
    assert "if (B.S.entryDoor) { B.S.entryDoor = false; rview.door(); }" in (CH / "main.js").read_text(encoding="utf-8")
    assert "S.entryDoor = true;" in (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")   # only after the language choice


def test_the_code_life_and_the_tilt():
    assert "function phaseShade(" in LIV and "B.moonNow()" in LIV   # tonight's phase in the room's window
    assert "evAt = lt + rnd(60, 120)" in LIV and "sndAt = lt + rnd(45, 100)" in LIV   # rare events and sounds
    assert "lt += dt" in LIV and "dt = Math.min(.1" in LIV   # life time stops while hidden (no rAF)
    assert 'sound.play(Math.random() < .55 ? "creak" : "whisper")' in LIV
    assert "D.requestPermission()" in LIV and "if (asked ||" in LIV   # iOS: asked once, inside a touch
    assert "L.askTilt(B)" in (CH / "room2.js").read_text(encoding="utf-8")
    assert "Math.min(6, aw * .009" in LIV   # 6 px at most
    snd = (CH / "sound.js").read_text(encoding="utf-8")
    for n in ("creak()", "whisper()", "puff()"):
        assert n in snd
    assert "creak: 15000, whisper: 15000" in snd
    for f in ("station2.js", "tarot2.js", "sphere2.js", "moon2.js"):
        assert "pin(" in (CH / f).read_text(encoding="utf-8"), f   # things on the painting ride its tilt


def test_actor_patch_measures():
    np = pytest.importorskip("numpy")   # the asset venv (astro-tools): numpy, opencv
    pytest.importorskip("cv2")
    ap = pytest.importorskip("scripts.actor_patch")
    a = np.random.default_rng(1).integers(0, 255, (64, 64, 3), dtype=np.uint8)
    w = np.ones((64, 64), np.float32)
    assert ap.rms(a, a, w) == 0
    assert ap.rms(a, np.clip(a.astype(int) + 10, 0, 255).astype(np.uint8), w) > 5
    tone = np.zeros((100, 100), np.float32); tone[40:60, 40:60] = 50
    inside = np.zeros((100, 100), np.uint8); inside[:, :50] = 1
    al = ap.alpha_of(tone, np.zeros_like(tone), keep_in=inside, feather=4, grow=1)
    assert al[50, 45] > .9 and al[50, 58] < .01   # only what moves inside the actor's box

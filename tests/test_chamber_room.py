"""The Room v2 (the start screen) and the tarot ritual: living paintings cut into depth layers by scripts/room2_assets.py
(static/chamber/room2/), the tap areas, the light, the sound and video budget, and the ritual's flow."""
import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
R2 = CH / "room2"
STATIONS = {"horo", "moon", "num", "aura", "sphere", "dream", "tarot", "advisor", "coffee", "chart", "gift"}


def scene(name):
    return json.loads((R2 / f"{name}.json").read_text(encoding="utf-8"))


def test_every_layer_exists_and_sits_inside_the_painting():
    for name, ids in (("room", STATIONS - {"horo", "moon"} | {"cat", "raven", "door"}), ("tarot", {"woman", "raven"})):
        j = scene(name)
        W, H = j["size"]
        with Image.open(R2 / name / j["plate"]) as im:
            assert im.size == (W, H) and im.mode == "RGB"
        assert (R2 / name / j["lq"]).stat().st_size < 4000
        assert {l["id"] for l in j["layers"]} == ids
        groups = [l["group"] for l in j["layers"]]
        assert groups == sorted(groups, key=("far", "mid", "near", "fg").index)   # drawn back to front
        for l in j["layers"]:
            assert 0 <= l["x"] and 0 <= l["y"] and l["x"] + l["w"] <= 1.0001 and l["y"] + l["h"] <= 1.0001, l
            with Image.open(R2 / name / l["file"]) as im:
                assert im.mode == "RGBA" and abs(im.width - l["w"] * W) <= 1 and abs(im.height - l["h"] * H) <= 1, l
                assert im.getchannel("A").getextrema()[1] >= 250   # a real cut, never empty


def test_hotspots_cover_every_station_and_the_hit_map_finds_them():
    j = scene("room")
    hot = j["hotspots"]
    assert len({h["id"] for h in hot}) == len(hot) <= 15   # the hit map holds (index + 1) x 16 in one byte
    assert {h["station"] for h in hot if h["station"] not in (None, "compass")} == STATIONS
    assert {h["id"] for h in hot if h["station"] is None} == {"cat", "raven"}
    for h in hot:
        assert 0 <= h["x"] < 1 and 0 <= h["y"] < 1 and h["w"] > .02 and h["h"] > .02 and h["x"] + h["w"] <= 1.0001 and h["y"] + h["h"] <= 1.0001, h
    W, H = j["size"]
    with Image.open(R2 / "room" / j["hit"]["file"]) as im:
        assert im.mode == "L" and im.size == (W // j["hit"]["scale"], H // j["hit"]["scale"])
        a = im.load()
        found = {a[x, y] for x in range(im.width) for y in range(im.height)}
    assert all(v % 16 == 0 for v in found)
    assert {v // 16 - 1 for v in found if v} == set(range(len(hot)))   # every object can be tapped
    # each object's own centre (or most of it) answers with that object
    for i, h in enumerate(hot):
        cx, cy = int((h["x"] + h["w"] / 2) * im.width), int((h["y"] + h["h"] / 2) * im.height)
        box = [a[x, y] for x in range(int(h["x"] * im.width), int((h["x"] + h["w"]) * im.width)) for y in range(int(h["y"] * im.height), int((h["y"] + h["h"]) * im.height))]
        assert box.count((i + 1) * 16) > .2 * len(box) or a[cx, cy] == (i + 1) * 16, h["id"]


def test_flames_stars_and_creatures_are_in_the_painting():
    room, tarot = scene("room"), scene("tarot")
    assert len(room["flames"]) >= 12 and len(tarot["flames"]) >= 6
    for f in room["flames"] + tarot["flames"]:
        assert 0 < f["x"] < 1 and 0 < f["y"] < 1 and 0 < f["s"] < .05
    layers = {l["id"] for l in room["layers"]}
    assert all(f["layer"] in layers | {None} for f in room["flames"])
    assert any(f["layer"] == "advisor" for f in room["flames"])   # the black candle's flame rides on its layer
    assert len(room["stars"]) >= 20 and all(s["y"] < .12 for s in room["stars"])
    cat = next(l for l in room["layers"] if l["id"] == "cat")
    assert len(room["eyes"]) == 2 and all(cat["x"] < e["x"] < cat["x"] + cat["w"] and cat["y"] < e["y"] < cat["y"] + cat["h"] for e in room["eyes"])
    assert {"x", "y", "r"} <= set(room["ball"]) and {"x", "y", "r"} <= set(room["moon"])


def test_the_slice_downloads_under_5_mb_and_the_originals_stay_outside():
    images = sum(f.stat().st_size for f in R2.rglob("*") if f.suffix in (".webp", ".png", ".json"))
    videos = {ext: sum(f.stat().st_size for f in (R2 / "video").glob(f"*.{ext}")) for ext in ("webm", "mp4")}
    audio = sum(f.stat().st_size for f in (CH / "audio").glob("*.m4a"))
    assert images < 900_000 and audio < 3 * 1024 * 1024
    assert images + max(videos.values()) + audio < 5 * 1024 * 1024
    meta = json.loads((R2 / "video.json").read_text(encoding="utf-8"))
    assert set(meta) == {"flame", "smoke", "fog", "clouds", "dust"}
    for n in meta:
        for ext in ("webm", "mp4"):
            f = R2 / "video" / f"{n}.{ext}"
            assert f.exists() and f.stat().st_size < 600 * 1024, f
        assert meta[n]["w"] <= 1280 and meta[n]["h"] <= 720
    src = (ROOT / "scripts" / "room2_assets.py").read_text(encoding="utf-8")
    videos_block = src[src.index("VIDEOS = {"):src.index("MAX_VIDEO")]
    assert "istockphoto" not in videos_block.split("# inspected")[0]   # paid previews are never used
    assert not [p for n in ("room2-full", "room2-empty", "tarot2-full", "tarot2-empty") for p in ROOT.rglob(n + ".png")]   # the originals never enter the repo
    assert "Pixabay" in (ROOT / "docs" / "ASSETS.md").read_text(encoding="utf-8")


def test_room_ui_is_minimal_and_names_are_html():
    room = (CH / "room2.js").read_text(encoding="utf-8")
    assert "fillText" not in room and "name.textContent = T(NAME(h))" in room   # names are HTML, never drawn into the image
    assert 'el("button", "r2-ic")' in room and room.count('"r2-ic"') == 2   # only the menu and the sound icon
    assert "HOLD_MS = 520" in room and 'B.store.get("astro.r2Seen")' in room   # a long press names, the first visit pulses
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert ".room-on .ch-top, .room-on .ch-top > * { opacity: 0; pointer-events: none; }" in css
    living = (CH / "living.js").read_text(encoding="utf-8")
    assert "DeviceOrientation.start" in living and '"deviceorientation"' in living   # Telegram's gyroscope, then the browser's
    assert 'level === "full" && conn !== "save"' in living and 'level !== "static" && conn !== "save"' in living   # no video on LITE veils / Data Saver
    assert '"visibilitychange"' in living and "playVideos(false)" in living


def test_back_goes_tarot_scroll_then_room_and_a_missing_painting_falls_back():
    main = (CH / "main.js").read_text(encoding="utf-8")
    assert "if (state.tarot) { if (!(tarot2 && tarot2.back())) closeTarot(); return true; }" in main
    assert 'if (id === "tarot") return openTarot();' in main and 'if (id === "tarot") { state.room = false;' in main
    assert "if (rview && !state.room && !state.panel && !state.stage && !engine.focused) { goRoom(); return true; }" in main
    assert "const show = state.tarot || state.panel" in main
    assert "if (r === false) { rview.dispose(); rview = null; }" in main and "function dropRoom()" in main
    assert '.catch((e) => { console.warn("room view", e); return null; })' in main
    assert 'conn === "save"' in main and '"static"' in main   # Data Saver, weak phones and reduced motion: the still painting


def test_tarot_ritual_flow_and_daily_rule():
    t = (CH / "tarot2.js").read_text(encoding="utf-8")
    flow = ["choose", "ask", "hold", "cut", "piles", "fan", "wait", "flip", "read"]
    for s in flow:
        assert f'"{s}"' in t, s
    assert t.index('setState("ask")') < t.index('setState("cut")') < t.index('setState("piles")') < t.index('setState("fan")') < t.index('setState("wait")') < t.index('setState("flip")') < t.index('setState("read")')
    assert 'B.api("POST", "/api/tarot/draw", { spread, question: spread === "three" && q ? q : null })' in t
    assert 'speak(r.repeated ? "t2_again" : "t2_flip")' in t   # the card of the day is the same card all day
    assert 'd.from === "cut"' in t   # the press that finished the shuffle never cuts the deck
    assert 'sound.hold("shuffle")' in t and "selectionChanged" in t and "B.renderTarotText(out, reading)" in t
    assert "rewardToast" not in t and "reward.coins_earned" in t   # the reward glints softly; no badge of its own


def test_room2_texts_in_three_languages():
    src = (CH / "stations.js").read_text(encoding="utf-8")
    keys = {}
    for lang in ("ka", "en", "ru"):
        i = src.index(f"\n  {lang}: {{")
        j = src.index("\n  },", i)
        keys[lang] = dict(re.findall(r'((?:t2|obj)_\w+|sound(?:On|Off)): "([^"]+)"', src[i:j]))
    assert keys["ka"].keys() == keys["en"].keys() == keys["ru"].keys() and len(keys["en"]) >= 28
    used = set(re.findall(r'"((?:t2|obj)_\w+)"', (CH / "tarot2.js").read_text(encoding="utf-8") + (CH / "room2.js").read_text(encoding="utf-8")))
    used |= {f"t2_whisper{i}" for i in (1, 2, 3)} | {"obj_cat", "obj_raven", "obj_shelf"}
    assert used - {"t2_whisper"} <= set(keys["en"]), used - set(keys["en"])
    assert all(re.search("[Ⴀ-ჿ]", v) for v in keys["ka"].values()) and all(re.search("[Ѐ-ӿ]", v) for v in keys["ru"].values())


def test_modules_load_in_node():
    node = shutil.which("node")
    if not node:
        return
    for m in ("living", "room2", "tarot2", "sound"):
        js = f"import({json.dumps((CH / f'{m}.js').as_uri())}).then((x) => console.log(Object.keys(x).join(',')))"
        r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        assert {"living": "createLiving", "room2": "createRoom2", "tarot2": "createTarot2", "sound": "createSound"}[m] in r.stdout

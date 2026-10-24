"""The Room v2 (the start screen: a seamless video loop over its poster) and the tarot ritual (a painting cut into depth
layers), both built by scripts/room2_assets.py (static/chamber/room2/): the tap areas, the light, the sound and video
budget, and the ritual's flow."""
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


def box(h):
    return h["x"], h["y"], h["x"] + h["w"], h["y"] + h["h"]


def inside(p, h):
    x0, y0, x1, y1 = box(h)
    return x0 < p["x"] < x1 and y0 < p["y"] < y1


def test_tarot_layers_exist_and_sit_inside_the_painting():
    j = scene("tarot")
    W, H = j["size"]
    with Image.open(R2 / "tarot" / j["plate"]) as im:
        assert im.size == (W, H) and im.mode == "RGB"
    assert (R2 / "tarot" / j["lq"]).stat().st_size < 4000
    assert {l["id"] for l in j["layers"]} == {"woman", "raven"}
    groups = [l["group"] for l in j["layers"]]
    assert groups == sorted(groups, key=("far", "mid", "near", "fg").index)   # drawn back to front
    for l in j["layers"]:
        assert 0 <= l["x"] and 0 <= l["y"] and l["x"] + l["w"] <= 1.0001 and l["y"] + l["h"] <= 1.0001, l
        with Image.open(R2 / "tarot" / l["file"]) as im:
            assert im.mode == "RGBA" and abs(im.width - l["w"] * W) <= 1 and abs(im.height - l["h"] * H) <= 1, l
            assert im.getchannel("A").getextrema()[1] >= 250   # a real cut, never empty


def test_the_room_is_a_video_loop_over_its_poster():
    j = scene("room")
    assert j["size"] == [720, 1280] and j["layers"] == [] and "hit" not in j
    v = j["video"]
    assert v["file"] == "room" and (v["w"], v["h"]) == (720, 1280) and v["fps"] <= 30 and 3 < v["dur"] < 6
    for ext in ("webm", "mp4"):
        f = R2 / "room" / f"room.{ext}"
        assert f.exists() and 100_000 < f.stat().st_size <= 3 * 1024 * 1024, f
    with Image.open(R2 / "room" / j["plate"]) as im:   # the poster: the loop's first frame
        assert im.size == (720, 1280) and im.mode == "RGB"
    assert (R2 / "room" / j["lq"]).stat().st_size < 4000
    # the old cut-out layers (the still painting) are gone: they no longer match the video
    assert sorted(f.name for f in (R2 / "room").iterdir()) == ["plate-lq.webp", "plate.webp", "room.mp4", "room.webm"]


def test_hotspots_are_valid_and_never_overlap():
    hot = scene("room")["hotspots"]
    assert len({h["id"] for h in hot}) == len(hot)
    assert {h["station"] for h in hot if h["station"]} == STATIONS
    assert {h["id"] for h in hot if h["station"] is None} == {"cat", "raven"}
    for h in hot:
        assert 0 <= h["x"] < 1 and 0 <= h["y"] < 1 and h["w"] > .04 and h["h"] > .04 and h["x"] + h["w"] <= 1.0001 and h["y"] + h["h"] <= 1.0001, h
        assert h["shape"] == "ellipse" or (len(h["shape"]) >= 3 and all(0 <= c <= 1 for pt in h["shape"] for c in pt)), h["id"]
    for i, a in enumerate(hot):   # a tap finds one object only
        for b in hot[i + 1:]:
            ax0, ay0, ax1, ay1 = box(a)
            bx0, by0, bx1, by1 = box(b)
            assert ax1 <= bx0 + 1e-6 or bx1 <= ax0 + 1e-6 or ay1 <= by0 + 1e-6 or by1 <= ay0 + 1e-6, (a["id"], b["id"])
    living = (CH / "living.js").read_text(encoding="utf-8")
    assert "if (!hit) return J.hotspots.find((h) => x >= h.x && x < h.x + h.w && y >= h.y && y < h.y + h.h) || null;" in living


def test_flames_and_creatures_are_in_the_painting():
    room, tarot = scene("room"), scene("tarot")
    hot = {h["id"]: h for h in room["hotspots"]}
    assert len(room["flames"]) >= 12 and len(tarot["flames"]) >= 6
    for f in room["flames"] + tarot["flames"]:
        assert 0 < f["x"] < 1 and 0 < f["y"] < 1 and 0 < f["s"] < .05
    assert any(inside(f, hot["advisor"]) for f in room["flames"])   # the black candle burns
    assert not any(inside(f, hot[k]) for f in room["flames"] for k in ("horo", "moon", "coffee"))   # not a star, the moon, the cup
    layers = {l["id"] for l in tarot["layers"]}
    assert all(f["layer"] in layers | {None} for f in tarot["flames"])
    assert len(room["eyes"]) == 2 and all(inside(e, hot["cat"]) for e in room["eyes"])
    assert inside(room["ball"], hot["sphere"]) and inside(room["moon"], hot["moon"])


def test_the_slice_downloads_under_5_mb_and_the_originals_stay_outside():
    images = sum(f.stat().st_size for f in R2.rglob("*") if f.suffix in (".webp", ".png", ".json"))
    videos = {ext: sum(f.stat().st_size for f in (R2 / "video").glob(f"*.{ext}")) + (R2 / "room" / f"room.{ext}").stat().st_size for ext in ("webm", "mp4")}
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
    originals = ("room2-full.png", "room2-empty.png", "tarot2-full.png", "tarot2-empty.png", "room2-loop.mp4.mp4")
    assert not [p for n in originals for p in ROOT.rglob(n)]   # the originals never enter the repo
    assert "Pixabay" in (ROOT / "docs" / "ASSETS.md").read_text(encoding="utf-8")


def test_the_room_video_falls_back_to_its_poster():
    living = (CH / "living.js").read_text(encoding="utf-8")
    assert 'baseVideo(level === "full" && conn !== "save" && !B.reduced);' in living   # LITE, Data Saver, reduced motion: the poster
    assert 'base.addEventListener("playing", () => base && base.classList.add("on"), { once: true });' in living   # shown once it really plays
    assert "...(base ? [base] : [])" in living   # paused with the rest when hidden
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert ".lv-base { position: absolute;" in css and "opacity: 0;" in css and ".lv-base.on { opacity: 1; }" in css


def test_the_room_video_fits_the_width_and_extends_seamlessly():
    living = (CH / "living.js").read_text(encoding="utf-8")
    # fitted to the screen's width with 1.5% spare (never the sides cropped like a cover), the poster in the same frame
    assert "if (J && J.video) s = Math.min(W / IW, H / IH * 1.1) * 1.015;" in living
    # the look around: horizontal only, never wider than the spare margin (minus the breath)
    assert "vA = Math.max(0, Math.min(aw * .009, (aw - W) / 2 - aw * .0027));" in living
    assert "const A = J && J.video ? vA : aw * .012, ky = J && J.video ? 0 : .6" in living
    # above and below: its own edges mirrored, blurred (CSS), masked to melt into the picture, under a vignette
    assert "function drawExt()" in living and "c.scale(1, -1)" in living and "ext.style.maskImage" in living and "vig.style.background" in living
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert ".lv-ext {" in css and "filter: blur(" in css and ".lv-vig {" in css
    # the tap areas, the glows and the dolly all live in the art box (the real video rectangle)
    assert "toArt(cx, cy) { const r = root.getBoundingClientRect(); return { x: (cx - r.left - box.ax) / box.aw" in living


def test_sound_is_versioned_heard_on_a_phone_and_debuggable():
    snd = (CH / "sound.js").read_text(encoding="utf-8")
    assert "url = (f) => new URL(`./audio/${f}${new URL(import.meta.url).search}`, import.meta.url).href;" in snd
    assert "debug() {" in snd
    main = (CH / "main.js").read_text(encoding="utf-8")
    assert "debug=sound" in main and "soundMod.debug()" in main
    src = (ROOT / "scripts" / "room2_assets.py").read_text(encoding="utf-8")
    assert "g = 10 ** ((target_db - speaker_db(x)) / 20)" in src   # loudness as a phone's speaker plays it
    app = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    assert 'path.startswith("/static/chamber/") and path.endswith((".js", ".css", ".json"))' in app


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
    assert keys["ka"].keys() == keys["en"].keys() == keys["ru"].keys() and len(keys["en"]) >= 27
    used = set(re.findall(r'"((?:t2|obj)_\w+)"', (CH / "tarot2.js").read_text(encoding="utf-8") + (CH / "room2.js").read_text(encoding="utf-8")))
    used |= {f"t2_whisper{i}" for i in (1, 2, 3)} | {"obj_cat", "obj_raven"}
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

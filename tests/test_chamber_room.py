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
LIVE = "room3"   # the room room2.js shows (room2.js ROOM); "room" is the first one, kept for a rollback
STATIONS = {"horo", "moon", "num", "aura", "sphere", "dream", "tarot", "advisor", "coffee", "chart", "gift"}


def scene(name):
    return json.loads((R2 / f"{name}.json").read_text(encoding="utf-8"))


def box(h):
    return h["x"], h["y"], h["x"] + h["w"], h["y"] + h["h"]


def inside(p, h):
    x0, y0, x1, y1 = box(h)
    return x0 < p["x"] < x1 and y0 < p["y"] < y1


def test_both_scenes_are_video_loops_over_their_posters():
    for name, size, cap in (("room3", [720, 1280], 3 * 1024 * 1024), ("tarot", [720, 1280], 2.5 * 1024 * 1024), ("sphere", [720, 1280], 2.5 * 1024 * 1024)):
        j = scene(name)
        assert j["size"] == size and j["layers"] == [] and "hit" not in j, name
        v = j["video"]
        assert v["file"] == name and [v["w"], v["h"]] == size and v["fps"] <= 30 and 2 < v["dur"] < 9 and v.get("loop") == "once" and v["last"] == "last.webp"
        assert "idle" not in v and 2 < v["cut"]["dur"] < 3   # the idle tail no longer ships (nothing plays it: the rest picture lives)
        for ext in ("webm", "mp4"):
            f = R2 / name / f"{name}.{ext}"
            assert f.exists() and 100_000 < f.stat().st_size <= cap, f
            assert not (R2 / name / f"{name}-idle.{ext}").exists(), name
        with Image.open(R2 / name / j["plate"]) as im:   # the poster: the loop's first frame
            assert list(im.size) == size and im.mode == "RGB"
        assert (R2 / name / j["lq"]).stat().st_size < 4000
        # the old cut-out layers (the still paintings) are gone: they no longer match the videos
        assert sorted(f.name for f in (R2 / name).iterdir()) == sorted(["last.webp", "plate-lq.webp", "plate.webp", "hd.webp", f"{name}.mp4", f"{name}.webm"]
                                                                     + (["floor.webp"] if name == "room3" else []) + (["actors"] if j.get("actors") else []))
        # the sharp plate (Sprint 1): the room's and the tarot's (Veo, 2026-11-26) a cinemagraph still layer over the video (RGBA), the sphere's an x4v3 plate under it
        hd = j["hd"]
        assert hd["file"] == "hd.webp" and hd["over"] == (name in ("room3", "tarot", "sphere")) and (R2 / name / "hd.webp").stat().st_size <= 200_000
        with Image.open(R2 / name / "hd.webp") as im:
            assert list(im.size) == [hd["w"], hd["h"]] and im.size[0] >= 720 and abs(im.size[1] / im.size[0] - size[1] / size[0]) < .002
            assert im.mode == ("RGBA" if hd["over"] else "RGB")


def test_the_tarot_table_is_set_over_the_video():
    j = scene("tarot")
    hot = {h["id"]: h for h in j["hotspots"]}
    assert set(hot) == {"woman", "raven"} and all(h["station"] is None for h in hot.values())
    assert j["flames"] == []   # no light pools drawn over her: the video's candlelight is real
    say, face = j["say"], (.45, .62)   # her face spans x .45-.62 of the frame: her lines never cover it
    assert say["x"] + say["w"] <= face[0] and say["y"] < .2
    t, d = j["table"], j["deck"]
    assert .8 < t["front"] < .95 and 70 <= t["tilt"] <= 85 and t["persp"] >= 2 and 0 < t["oy"] < .5
    assert 0 < d["u"] < 1 and 0 < d["v"] < 1
    tar = (CH / "tarot2.js").read_text(encoding="utf-8")
    assert 'L.createLiving({ B, V, name: "tarot", life, host: t2, conn, camera: false, lazy: true, sound });' in tar   # no veils, no drift
    assert "if (J.table) PLANE = { ...PLANE, ...J.table }; if (J.deck) DECK = { ...DECK, ...J.deck };" in tar
    assert "t2-warm" not in tar and "t2-veil" not in tar and "lv.imgs.get(" not in tar   # the cut-out layers' life is gone
    assert "lift(" not in tar and "flip(c)" not in tar   # no manual turning any more: the cards turn over in the air
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert "t2-warm" not in css and ".t2-big.open .t2-bin { transform: rotateY(180deg); }" in css
    sc = css[css.index(".t2-scroll {"):css.index(".t2-scroll.on {")]
    assert "box-shadow" not in sc and "feTurbulence" in sc and "mask:" in sc and "#3b2412" in sc   # aged parchment, torn edges, brown ink
    assert ".t2-scroll .chip { display: inline; padding: 0; border: 0; border-radius: 0; background: none;" in css   # no pills


def test_medea_is_named_in_three_languages():
    src = (CH / "stations.js").read_text(encoding="utf-8")
    for name in ("მედეა", "Medea", "Медея"):
        assert f't2_name: "{name}"' in src
    assert "I am Medea" in src and "მე მედეა ვარ" in src and "Я — Медея" in src
    assert 't2.setAttribute("aria-label", T("t2_name"))' in (CH / "tarot2.js").read_text(encoding="utf-8")


def test_the_rain_is_soft_and_the_music_present():
    src = (ROOT / "scripts" / "room2_assets.py").read_text(encoding="utf-8")
    t = dict(re.findall(r'"(music|amb-fire|amb-rain)": (-\d+)', src[src.index("TARGET = {"):]))
    assert int(t["amb-rain"]) <= int(t["amb-fire"]) - 10 and int(t["music"]) >= int(t["amb-fire"]) + 5


def test_hotspots_are_valid_and_never_overlap():
    room = (CH / "room2.js").read_text(encoding="utf-8")
    assert f'name: "{LIVE}", life' in room
    hot = scene(LIVE)["hotspots"]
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
    for h in hot:   # a finger's size (44 px) on the narrowest phone (360 wide: the frame 1.5% wider than the screen)
        aw = 360 * 1.015
        assert h["w"] * aw >= 44 and h["h"] * aw * 1280 / 720 >= 44, h["id"]
    living = (CH / "living.js").read_text(encoding="utf-8")
    assert "return J.hotspots.find((h) => x >= h.x && x < h.x + h.w && y >= h.y && y < h.y + h.h) || null;" in living


def test_flames_and_creatures_are_in_the_painting():
    room = scene(LIVE)
    hot = {h["id"]: h for h in room["hotspots"]}
    assert len(room["flames"]) >= 12
    for f in room["flames"]:
        assert 0 < f["x"] < 1 and 0 < f["y"] < 1 and 0 < f["s"] < .05
    assert any(inside(f, hot["advisor"]) for f in room["flames"])   # the black candle burns
    assert not any(inside(f, hot[k]) for f in room["flames"] for k in ("horo", "moon", "coffee"))   # not a star, the moon, the cup
    assert len(room["eyes"]) == 2 and all(inside(e, hot["cat"]) for e in room["eyes"])
    assert inside(room["ball"], hot["sphere"]) and inside(room["moon"], hot["moon"])


def test_the_slice_downloads_under_5_mb_and_the_originals_stay_outside():
    images = sum(f.stat().st_size for f in R2.rglob("*") if f.suffix in (".webp", ".png", ".json") and f.name not in ("last.webp", "hd.webp") and f.parent.name != "actors")   # a last frame, a sharp plate and an actor's mask come with the video, not while the room idles
    assert sum(f.stat().st_size for f in R2.rglob("last.webp")) < 1_800_000
    hds = [f.stat().st_size for f in R2.rglob("hd.webp")]
    assert len(hds) == 12 and max(hds) <= 200_000 and sum(hds) < 2_300_000   # one sharp plate per scene (Sprint 1; advisor and moon since their locked-camera retakes, 2026-11-27), each under the picture budget
    room = max((R2 / LIVE / f"{LIVE}.{ext}").stat().st_size for ext in ("webm", "mp4")) + (R2 / LIVE / "hd.webp").stat().st_size   # the room's own comes on the first visit
    audio = sum(f.stat().st_size for f in (CH / "audio").glob("*.m4a"))
    assert images < 1_700_000 and audio < 3 * 1024 * 1024   # all eleven stations' posters come while the room idles (lazy videos); 1.5 -> 1.7 MB for the Veo posters (2026-11-26, q82: richer detail)
    assert images + room + audio < 6 * 1024 * 1024   # the first visit: the room (room3: a 12 s ping-pong, under 2 MB) and the posters (a station's loop comes when it opens)
    assert not (R2 / "video").exists() and not (R2 / "room").exists()   # the veils and the first room are gone
    originals = ("room2-full.png", "room2-empty.png", "tarot2-full.png", "tarot2-empty.png", "room3-loop.mp4", "tarot2-loop.mp4", "sphere-loop.mp4")
    assert not [p for n in originals for p in ROOT.rglob(n)]   # the originals never enter the repo
    assert "Pixabay" in (ROOT / "docs" / "ASSETS.md").read_text(encoding="utf-8")


def test_the_room_video_falls_back_to_its_poster():
    living = (CH / "living.js").read_text(encoding="utf-8")
    assert 'if (!(painted && life === "full" && conn !== "save" && !B.reduced)) return false;' in living and "return !done && (!lazy || shown || warmed);" in living   # LITE, Data Saver, reduced motion: the poster; no video before the poster is painted
    assert "v.requestVideoFrameCallback(on1)" in living and 'v.classList.add("on")' in living   # shown once its first frame is presented
    assert "else { base.pause();" in living   # paused when hidden
    assert "if (lazy && shown) { shown = false; if (base && base.classList.contains(\"on\")) finish(base); else baseVideo(false); }" in living   # a station lets its video go when it hides (its rest picture from where it was)
    assert "if (done) { if (!base) holdLast(); }" in living   # coming back: its rest picture, alive (the intro never replays)
    assert "aGo();" in living and "aStop();" in living and "function spook(kind)" in living   # the rest picture lives: actors and events, paused when hidden
    assert 'v.querySelectorAll("source").forEach((x) => x.remove()); v.removeAttribute("src"); v.load();' in living   # the decoder goes now
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert ".lv-base { position: absolute;" in css and "opacity: 0;" in css and ".lv-base.on { opacity: 1; }" in css


def test_the_room_video_fits_the_width_and_extends_seamlessly():
    living = (CH / "living.js").read_text(encoding="utf-8")
    # fitted to the screen's width with 1.5% spare (never the sides cropped like a cover), the poster in the same frame
    assert "if (J && J.video) s = Math.min(W / IW, H / IH * 1.1) * 1.015;" in living
    # the room alone covers the height: sides cropped only as far as every hotspot box stays whole (4 px of air), under
    # Telegram's header (no fill above), the rest a short fill at the bottom
    assert 'name: "room3", life, host: rv, conn, cover: true' in (CH / "room2.js").read_text(encoding="utf-8")
    assert "Math.min(H / IH, (W - 8) / ((x1 - x0) * IW))" in living and "return { ax, ay: 0, aw, ah };" in living
    # the look around: horizontal only, never wider than the narrower side margin (minus the breath)
    assert "vA = Math.max(0, Math.min(6, aw * .009, Math.min(-box.ax, box.ax + aw - W) - aw * .0027));" in living   # 6 px at most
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
    assert 'life === "full" && conn !== "save"' in living   # no video on LITE / Data Saver
    assert '"visibilitychange"' in living and "playVideos(false)" in living


def test_back_goes_tarot_scroll_then_room_and_a_missing_painting_falls_back():
    main = (CH / "main.js").read_text(encoding="utf-8")
    assert "if (state.tarot) { if (!(tarot2 && tarot2.back())) closeTarot(); return true; }" in main
    assert 'if (id === "tarot") return openTarot();' in main and main.count('if (id === "tarot") return openTarot();') == 2
    assert "if (rview && !state.room && !state.panel) { goRoom(); return true; }" in main
    assert "if (!rview) openCompass();" in main   # no Room at all: the list of practices is the way in
    assert "const show = state.tarot || state.sphere || !!state.scene || state.panel" in main
    assert "if (r === false) { rview.dispose(); rview = null; }" in main and "function dropRoom()" in main
    assert '.catch((e) => { console.warn("room view", e); return null; })' in main
    assert 'conn === "save"' in main and '"static"' in main   # Data Saver, weak phones and reduced motion: the still painting


def test_tarot_ritual_flow_and_daily_rule():
    """Three steps (phone feedback: too many before the card was seen): choose, hold the deck, the reveal. The cut, the fan, the
    manual draw and the manual turning are gone; the daily-card rule and the server's draw are the same."""
    t = (CH / "tarot2.js").read_text(encoding="utf-8")
    for s in ("choose", "hold", "wait", "reveal", "shown", "rest"):
        assert f'"{s}"' in t, s
    assert t.index('setState("hold")') < t.index('setState("wait")') < t.index('setState("reveal")') < t.index('setState("shown")') < t.index('setState("rest")')
    for gone in ('"cut"', '"piles"', '"fan"', "function pull(", "takePile", "t2-pile", "function lift(", 'setState("flip")', "t2_pick"):
        assert gone not in t, gone
    assert 'B.api("POST", "/api/tarot/draw", { spread, question: spread === "three" && q ? q : null })' in t
    assert 'speak(reading.repeated ? "t2_again" : "t2_shown")' in t   # the card of the day is the same card all day
    assert "HOLD_NEED = 1500" in t and 'sound.hold("shuffle")' in t and "selectionChanged" in t and "B.renderTarotText(out, reading)" in t
    # let go too soon: nothing happens (the ring empties), the hand shows the hold again
    assert 'ring.style.setProperty("--p", 0);\n    if (done) { B.haptic.flip(); play("whoosh"); draw(); }\n    else { speak("t2_holdMore"); hideHint(); hintLater(700); }' in t
    assert "rewardToast" not in t and "spent(reading.charge)" in t   # a paid reading: a quiet ink mark; no badge of its own
    assert 'tag.set(s === "hold" ? item() : null)' in t and 'e.code === "not_enough_coins"' in t   # the price at the start; her parchment
    # the question: a quill on the table's corner, never a step
    assert 'el("button", "t2-qbtn")' in t and '.t2[data-state="choose"] .t2-qbtn, .t2[data-state="hold"][data-spread="three"] .t2-qbtn' in (CH / "chamber.css").read_text(encoding="utf-8")


def test_room2_texts_in_three_languages():
    src = (CH / "stations.js").read_text(encoding="utf-8")
    keys = {}
    for lang in ("ka", "en", "ru"):
        i = src.index(f"\n  {lang}: {{")
        j = src.index("\n  },", i)
        keys[lang] = dict(re.findall(r'((?:t2|s2|obj|tour)_\w+|sound(?:On|Off)): "([^"]+)"', src[i:j]))
    assert keys["ka"].keys() == keys["en"].keys() == keys["ru"].keys() and len(keys["en"]) >= 27 + 24
    used = set(re.findall(r'"((?:t2|s2|obj|tour)_\w+)"', "".join((CH / f).read_text(encoding="utf-8") for f in ("tarot2.js", "room2.js", "sphere2.js", "tour.js"))))
    used |= {f"t2_whisper{i}" for i in (1, 2, 3)} | {"obj_cat", "obj_raven"} | {f"t2_s_{k}" for k in ("choose", "hold", "flip")}
    used |= {f"tour_{k}" for k in ("tarot", "sphere", "gift", "coffee", "moon", "dream", "aura", "horo", "num", "chart", "advisor", "replay")}
    used |= {f"s2_whisper{i}" for i in (1, 2, 3)} | {f"s2_s_{k}" for k in ("ask", "hold", "answer")} | {f"s2_t_{k}" for k in ("yes", "wait", "no")}
    assert used - {"t2_whisper", "t2_s_", "s2_whisper", "s2_s_", "s2_t_", "tour_"} <= set(keys["en"]), used - set(keys["en"])
    assert all(re.search("[Ⴀ-ჿ]", v) for v in keys["ka"].values()) and all(re.search("[Ѐ-ӿ]", v) for v in keys["ru"].values())


def test_modules_load_in_node():
    node = shutil.which("node")
    if not node:
        return
    for m in ("living", "room2", "tarot2", "sphere2", "sound", "tour"):
        js = f"import({json.dumps((CH / f'{m}.js').as_uri())}).then((x) => console.log(Object.keys(x).join(',')))"
        r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        assert {"living": "createLiving", "room2": "createRoom2", "tarot2": "createTarot2", "sphere2": "createSphere2", "sound": "createSound", "tour": "createTour"}[m] in r.stdout


def test_tarot_plays_once_and_the_cards_lie_still():
    src = (ROOT / "scripts" / "room2_assets.py").read_text(encoding="utf-8")
    assert '"once"),' in src and "pingpong" not in src and "def crossfade" not in src
    vid = json.loads((CH / "room2" / "tarot.json").read_text(encoding="utf-8"))["video"]
    assert vid["loop"] == "once" and 2 < vid["dur"] < 9   # the intro as made, forward once (then its idle tail)
    for ext in ("webm", "mp4"):
        assert (CH / "room2" / "tarot" / f"tarot.{ext}").stat().st_size <= 2.5 * 1024 * 1024
    liv = (CH / "living.js").read_text(encoding="utf-8")
    assert 'camera = true, lazy = false, cover = false, sound = null }' in liv and "fixed = still || !camera" in liv and "br = fixed ? 0" in liv
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    t2css = css[css.index("/* ── the tarot ritual (tarot2.js)"):]
    # nothing on the table moves by itself: the only endless animation is the riffle, while the deck is held
    assert re.findall(r"\.t2[^{]*\{[^}]*infinite", t2css) == [".t2.riffle .t2-card .t2-cin { animation: t2-riffle 260ms ease-in-out infinite"]
    assert ".t2-card.lift" not in css and ".t2-card.laid .t2-face { box-shadow:" in css


def test_tarot_choice_lies_on_the_table():
    t = (CH / "tarot2.js").read_text(encoding="utf-8")
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert "t2-token" not in t and "t2-token" not in css and "ICON.one" not in t and "ICON.three" not in t and '"one":' not in t   # no gold tokens
    assert 'el("button", "t2-choice")' in t and 'v === "three" ? 3 : 1' in t   # one face-down card, three fanned
    assert "(DECK.u + (k ? .235 : -.215)) * PW" in t   # left of the deck the one, right of it the three
    assert 'showTip(b, T(v === "three" ? "t2_three" : "t2_one"))' in t and "480)" in t   # a long press names it
    assert '.t2[data-state="choose"] .t2-choice .t2-bk { animation: t2-call 1.8s var(--ease) 1.2s both; }' in css   # a glow, once
    src = (CH / "stations.js").read_text(encoding="utf-8")
    for line in ('t2_choose: "ერთი კარტი,|თუ სამი?"', 't2_choose: "One card,|or three?"', 't2_choose: "Одна карта —|или три?"'):
        assert line in src


def test_room_walks_straight_into_medea():
    """The table's tap (2026-11-26: no walk, no zoom): her scene (made while the room idled, primed at the finger's touch)
    fades in over the room in 180 ms once its picture is decoded, the room goes only once she is there; back: she is gone
    and the room is there on its held frame in the same frame"""
    room = (CH / "room2.js").read_text(encoding="utf-8")
    main = (CH / "main.js").read_text(encoding="utf-8")
    liv = (CH / "living.js").read_text(encoding="utf-8")
    t = (CH / "tarot2.js").read_text(encoding="utf-8")
    st = (CH / "station2.js").read_text(encoding="utf-8")
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert "if (SCENES.has(h.station)) return into(h, g);" in room and "const ok = await onPick(h.station)" in room
    assert "lv.dolly(" not in room   # no zoom into the object
    assert "onWarm(h.station); onPrep(h.station); onDown(h.station);" in room   # the poster laid out and decoded at the finger's touch
    assert "decoded() {" in liv and "last.decode ? last.decode()" in liv
    assert 'if (id === "tarot") return openTarot();' in main and "setTimeout(() => tarotScene()" in main
    assert main.index("if (state.tarot && n === opens) await t.show();") < main.index('if (state.room) { state.room = false; root.classList.remove("room-on"); rview.hide(); }')
    assert "showRoom({ instant: true })" in main and 'rv.style.transition = "none"' in room
    assert "await lv.decoded(); if (n !== seq) return;" in t and "await St.fadeIn(t2, B, () => n === seq);" in t and "St.gone(t2); lv.hide();" in t
    assert "export async function fadeIn(host, B, live)" in st and "export function gone(host)" in st and 'setTimeout(r, B.reduced ? 0 : 200)' in st
    assert ".t2, .s2 { position: fixed; inset: 0; z-index: 28; background: #050308; opacity: 0; transition: opacity 180ms ease-out; }" in css


def test_tarot_hints_moons_and_whispers():
    t = (CH / "tarot2.js").read_text(encoding="utf-8")
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    src = (CH / "stations.js").read_text(encoding="utf-8")
    for st in ("choose", "hold", "shown"):   # a ghost hand for every step: choose, hold the deck, swipe between the cards / touch to read
        assert f"    {st}: () =>" in t, st
    for g in ("tap", "hold", "swipe"):
        assert f'g: "{g}"' in t and f".t2-hand.g-{g} {{" in css
    assert "g-pull" not in css and 'g: "pull"' not in t
    assert 'k: "t2_h_swipe"' in t and 'k: "t2_h_read"' in t
    assert '"astro.t2Rituals", teaching = () => (+B.store.get(RITUALS) || 0) < 3' in t and "teaching() ? 1500 : 5000" in t
    assert 't2.addEventListener("pointerdown", () => { finger = true; hideHint(); }, true);' in t   # any touch hides it at once
    assert "h.at.length * 3" in t and "infinite" not in css[css.index(".t2-hint {"):css.index(".t2 .lv-plate")]   # it rests
    assert 'STEPS = ["choose", "hold", "flip"]' in t and 'T("t2_s_" + m.dataset.k)' in t   # three moons: choose, shuffle, reveal
    assert 'T(key, vars).split("|")' in t and 'say.querySelector(".t2-line:not(.off)")' in t   # line by line, two at most
    assert "font: 400 1rem/1.36 var(--oracle)" in css and "@keyframes t2-line { from { opacity: 0; filter: blur(6px)" in css
    words = {"ka": ["აირჩიე", "დააჭირე და გეჭიროს", "გადაფურცლე კარტები", "შეეხე, რომ წაიკითხო"],
             "en": ["Choose", "Press and hold", "Swipe between cards", "Touch to read"],
             "ru": ["Выбери", "Нажми и держи", "Листай карты", "Коснись, чтобы прочитать"]}
    for lang, ws in words.items():
        i = src.index(f"\n  {lang}: {{"); block = src[i:src.index("\n  },", i)]
        for w in ws:
            assert f'"{w}"' in block, (lang, w)
        for k in ("t2_cut", "t2_pile", "t2_flip", "t2_h_draw1", "t2_s_cut", "t2_pileN"):   # the old steps' words are gone
            assert f"{k}:" not in block, (lang, k)


def test_tarot_big_reveal():
    """The card(s) fly from the deck to the centre, big (~80% of the width, the card's ratio), turning over in the air; the name,
    three keywords, "reversed" softly; three cards one at a time (the position over it, a swipe, three dots); a touch or a swipe up:
    the scroll; closing it lays the cards down on the table and she says her last line."""
    t = (CH / "tarot2.js").read_text(encoding="utf-8")
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert "RATIO = 1.47" in t and "Math.min(W * .8 * RATIO, bottom - top)" in t and "BW = BH / RATIO" in t
    assert "perspective(1600px)" in t and '{ transform: "rotateY(180deg)" }' in t and 'play("flip")' in t and 'play("breath")' in t
    assert ".t2-big.lit::before { animation: t2-breath 1.5s" in css and ".t2-big.rev .t2-face img" in css
    assert "T(c.position)" in t and "(c.keywords || []).slice(0, 3)" in t and 'T("reversed")' in t and "B.cardName(c.id)" in t
    assert "go(cur + (dx < 0 ? 1 : -1))" in t and "dy < -60 || Math.hypot(dx, dy) < 12" in t and 'el("div", "t2-dots")' in t
    assert 'speak("t2_bye")' in t and 'setState("rest")' in t and ".t2-card.laid .t2-cin { transform: translate3d(0, 0, 1px) rotateY(180deg)" in css
    assert 'if (["wait", "reveal", "shown", "rest"].includes(state)) reset();' in t   # a fresh table next time
    src = (CH / "stations.js").read_text(encoding="utf-8")
    for k in ("t2_shown", "t2_bye", "t2_quill", "t2_s_choose"):
        assert src.count(f"    {k}: ") == 3, k


def test_tarot_deck_dark_antique_and_new_deck_support():
    t = (CH / "tarot2.js").read_text(encoding="utf-8")
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert 'viewBox="0 0 68 100"' not in t and "const src = (d && d.back) || B.BACK_IMG;" in t   # every back is the deck's image, never drawn
    assert t.count("backNode()") == 3 and ".t2-bk svg" not in css   # one back node for the choices, the 22 cards (deck, laid down) and the big ones
    assert 'aged = !(src && src.includes("/tarot2/"))' in t and 'x.face.classList.toggle("aged", aged)' in t
    assert ".t2-face.aged img { filter: saturate(.45) sepia(" in css and "feTurbulence" in css[css.index(".t2-face.aged::after"):]
    assert "nm.textContent = B.cardName(c.id)" in t   # the name in HTML under the big card (the new deck's images carry no text)
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert 'DECK2_DIR = "static/img/tarot2/"' in app and 'fetch(DECK2_DIR + "deck.json")' in app and "TAROT_IMG[id] = `${DECK2_DIR}${id}.webp`" in app and "BACK_IMG, DECK2," in app
    deck = json.loads((ROOT / "static" / "img" / "tarot2" / "deck.json").read_text(encoding="utf-8"))
    names = ["back"] + deck["cards"]
    for n in names[0 if deck["back"] else 1:]:
        f = ROOT / "static" / "img" / "tarot2" / f"{n}.webp"
        assert f.exists() and f.stat().st_size <= 100 * 1024, n
    script = (ROOT / "scripts" / "tarot_deck_assets.py").read_text(encoding="utf-8")
    assert "SIZE = (600, 1000)" in script and "CAP = 90 * 1024" in script and '"wheel_of_fortune"' in script and '"hanged_man"' in script


def test_the_crystal_ball_is_set_over_its_video():
    j = scene("sphere")
    assert j["video"]["loop"] == "once" and j["flames"] == []   # its candles are real
    b, hot = j["ball"], {h["id"]: h for h in j["hotspots"]}
    assert abs(b["x"] - .507) < .02 and abs(b["y"] - .652) < .02 and .15 < b["r"] < .2   # the glass, measured on the first frame
    assert set(hot) == {"woman", "raven"} and not inside({"x": b["x"], "y": b["y"]}, hot["woman"])   # the glass is its own button
    assert box(hot["raven"])[1] < box(hot["woman"])[1] and box(hot["raven"])[3] <= box(hot["woman"])[1] + .001   # never overlapping
    say = j["say"]; face = (.40, .27, .62, .45)   # her lines: in the window beside her, never over her hood or face
    assert say["x"] + say["w"] <= face[0] and say["y"] > .19 and j["answer"]["y"] > b["y"] + b["r"] * 720 / 1280 + .02   # the advice under the glass
    src = (ROOT / "scripts" / "room2_assets.py").read_text(encoding="utf-8")
    assert '"sphere": (src2("sphere-loop"), VEO, .8, CAP, "once")' in src and "CAP = int(2.5 * 1024 * 1024)" in src
    assert '"-an"' in src   # every scene is muted: the source's sound track is dropped


def test_the_room_walks_into_the_ball():
    room = (CH / "room2.js").read_text(encoding="utf-8")
    main = (CH / "main.js").read_text(encoding="utf-8")
    assert 'const SCENES = new Set(["tarot", "sphere",' in room and "if (SCENES.has(h.station)) return into(h, g);" in room
    assert "lv.dolly(" not in room   # no walk (2026-11-26): her scene fades in over the room
    assert 'if (id === "sphere") return openSphere();' in main and main.count('return openSphere();') == 2   # from the room and from the list
    assert main.index("if (state.sphere && n === opens) await s.show();") < main.index('if (state.room) { state.room = false; root.classList.remove("room-on"); rview.hide(); }   // only now')
    assert "setTimeout(() => sphereScene().catch(() => { sphereP = null; }), 3400)" in main   # made while the room idles
    assert "if (state.sphere) { closeSphere(); return true; }" in main and "state.tarot || state.sphere || !!state.scene || state.panel" in main
    assert "if (state.tarot) closeTarot(false); if (state.sphere) closeSphere(false);" in main


def test_the_sphere_ritual_states_limit_and_sound():
    s = (CH / "sphere2.js").read_text(encoding="utf-8")
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    snd = (CH / "sound.js").read_text(encoding="utf-8")
    assert 'L.createLiving({ B, V, name: "sphere", life, host: s2, conn, camera: false, lazy: true, sound });' in s
    assert 'const STEPS = ["ask", "hold", "answer"], DONE = { ask: 0, hold: 1, reveal: 2, limit: 2, answer: 3 };' in s   # three moons
    for st in ("ask", "hold", "reveal", "answer", "limit"):
        assert f'setState("{st}")' in s, st
    assert 'B.api("POST", "/api/sphere", { question })' in s and 'e.code === "daily_quota"' in s and 'B.store.set("astro.s2Limit", B.todayKey())' in s
    assert "fingers.size >= 2 ? 1.5 : 1" in s and "orb.setPointerCapture(e.pointerId)" in s   # one finger or two
    assert "c.clip()" in s and "spin += dt * (.18 + 4.2 * energy * energy)" in s   # the mist turns inside the glass, faster as it warms
    assert 'play("chime")' in s and "sound.hum()" in s and "hum.set(p)" in s
    assert 'yes: ["255,226,160", "255,176,70"]' in s and '.s2-ans[data-tone="no"] { color: #ffe4e4; --g1: rgba(230,60,70,.9)' in css
    assert 'g: "hold", at: [orb], k: "s2_h_hold"' in s and 'g: "tap", at: [parch], k: "s2_h_ask"' in s   # the ghost hand
    assert ".s2.dim .s2-dim { opacity: 1; }" in css and "@keyframes s2-rise" in css
    assert "sphere: { fire: .32, rain: .5 }" in snd and "chime() {" in snd and "hum() {" in snd
    assert "if (!on || !sfxOn) return { set() {}, stop() {} };" in snd   # the effects switch silences the hum


def test_the_tour_visits_every_station():
    """The first-visit tour's STEPS name every station of the room (room3.json hotspots), once each, and each has its own
    whisper (tour_<id>) in ka, en and ru; the finger's points come from those same hotspots (lv.json, lv.toScreen)."""
    g = (CH / "tour.js").read_text(encoding="utf-8")
    steps = json.loads(re.search(r"const STEPS = (\[[^\]]*\]);", g).group(1))
    room = json.loads((CH / "room2" / "room3.json").read_text(encoding="utf-8"))
    ids = [h["station"] for h in room["hotspots"] if h.get("station")]
    assert len(ids) == 11 and sorted(steps) == sorted(set(ids)) and len(steps) == len(set(steps)), (steps, ids)
    assert "lv.json.hotspots" in g and "lv.toScreen(h.x, h.y)" in g and "const spot = (s) => lv.json && lv.json.hotspots.find(" in g
    st = (CH / "stations.js").read_text(encoding="utf-8")
    for s in steps:
        assert st.count(f"tour_{s}:") == 3, s

def test_the_tour_is_a_finger_guide():
    """The tour (tour.js): a small pointing hand (inline SVG, CSS transitions) that stops beside each station with a whispered line, in
    the room only. No image, video, canvas or rAF loop; the end is kept in astro.ghTour; any tap ends it; at most 3 idle nudges."""
    g = (CH / "tour.js").read_text(encoding="utf-8")
    room = (CH / "room2.js").read_text(encoding="utf-8")
    main = (CH / "main.js").read_text(encoding="utf-8")
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert "<video" not in g and "<canvas" not in g and 'createElement("canvas")' not in g and "requestAnimationFrame" not in g and "<img" not in g
    assert 'B.store.set("astro.ghTour", "1")' in g and "plan = stops();" in g and "visit(plan[step]," in g
    assert "IDLE_MS = 25000" in g and "MAX_NUDGES = 3" in g and 'veil.addEventListener("click"' in g and "openAt(e.clientX, e.clientY)" in g
    assert 'document.addEventListener("visibilitychange"' in g and "clearAll()" in g
    assert "TR.createTour({ host: rv," in room and "tour.stop(); }" in room and 'load("tour")' in main and "replayTour" in main
    assert "const canTour = () => state.room && !state.tarot && !state.sphere && !state.scene && !state.panel && !state.stage && !state.compass" in main
    assert ".tr-hand" in css and ".tr-layer.soft .tr-hand" in css and "@media (prefers-reduced-motion: reduce) { .tr-hand" in css
    assert css.index("/* ── the tour (tour.js)") < css.index("/* ── the tarot ritual (tarot2.js)")
    assert "pointer-events: none" in css[css.index(".tr-hand {"):css.index(".tr-hand {") + 300]
    assert not (CH / "ghost.js").exists() and not (CH / "guide").exists()
    st = (CH / "stations.js").read_text(encoding="utf-8")
    assert not re.search(r"gh_\w+:|tour_hi|tour_last|tour_skip", st) and st.count("tour_replay:") == 3 and st.count("tour_chart:") == 3
    for tour_text in ("The star dome reads your sign: today, this week, this month.", "ვარსკვლავების გუმბათი შენს ნიშანს კითხულობს: დღეს, კვირას, თვეს.",
                      "Купол звёзд читает твой знак: на день, неделю, месяц."):   # each line says what the station gives
        assert tour_text in st


def test_the_room_has_a_static_floor_under_its_painting():
    """the outpainted floor (D:/AST/tools/room_outpaint): the painting's width, 30% of its height under its bottom edge,
    in the plate group (moves with it); the corner icons go low when the top corner covers a hotspot (Telegram's header)"""
    j = scene("room3")
    fl = j["floor"]
    assert fl["file"] == "floor.webp" and abs(fl["h"] - .3) < 1e-9 and (R2 / "room3" / "floor.webp").stat().st_size <= 60_000
    with Image.open(R2 / "room3" / "floor.webp") as im:
        assert list(im.size) == [fl["w"], fl["hpx"]] and abs(im.size[1] / im.size[0] - fl["h"] * j["size"][1] / j["size"][0]) < .003 and im.mode == "RGB"
    lv = (CH / "living.js").read_text(encoding="utf-8")
    assert 'el("img", "lv-ground")' in lv and "groups.plate.append(ground)" in lv and "H - ay - ah - gh" in lv
    room = (CH / "room2.js").read_text(encoding="utf-8")
    assert 'ui.classList.add("low")' in room and "placeUi();" in room
    assert ".r2-ui.low {" in (CH / "chamber.css").read_text(encoding="utf-8")

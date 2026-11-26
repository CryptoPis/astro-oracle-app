"""Room v2: Medea's other stations (static/chamber/station2.js + one module each, scripts/room2_assets.py STATIONS2): their
video loops and posters, the tap areas and places laid over each first frame, the way in from the room and the list,
their texts in three languages, and each ritual's states as the API answers them."""
import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
R2 = CH / "room2"
MAIN = (CH / "main.js").read_text(encoding="utf-8")
CAP = 2.5 * 1024 * 1024
# where her face (or the back of her head) is in each first frame: her whispers never go over it
FACE = {"gift": (.42, .2, .62, .36), "coffee": (.42, .22, .62, .4), "advisor": (.38, .2, .62, .44), "dream": (.3, .18, .52, .4),
        "moon": (.55, .17, .78, .32), "aura": (.3, .24, .52, .4), "horo": (.43, .38, .63, .55), "num": (.3, .17, .48, .3),
        "chart": (.45, .25, .62, .42)}


def built():
    """The stations main.js opens as scenes (SCENE2: id -> module), task by task."""
    m = re.search(r"const SCENE2 = \{([^}]*)\}", MAIN)
    return dict(re.findall(r'(\w+): "(\w+)"', m.group(1)))


def scene(name):
    return json.loads((R2 / f"{name}.json").read_text(encoding="utf-8"))


def box(h):
    return h["x"], h["y"], h["x"] + h["w"], h["y"] + h["h"]


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


NOHD = ("advisor", "moon")   # Veo clips with a camera push (2026-11-26): no still area, so no sharp layer

def test_every_station_is_a_muted_loop_over_its_poster():
    for sid in built():
        j, d = scene(sid), R2 / sid
        v = j["video"]
        assert j["size"] == [v["w"], v["h"]] and v["w"] == 720 and 1240 <= v["h"] <= 1290, sid   # upscaled to 720 wide, the shape kept
        assert v["loop"] == "once" and v["last"] == "last.webp" and v["fps"] == 24 and 2 < v["dur"] < 16 and v["idle"]["file"] == f"{sid}-idle", sid
        for f in (f"{sid}.webm", f"{sid}.mp4"):
            assert (d / f).stat().st_size <= CAP, f
        assert (d / "plate.webp").stat().st_size < 200 * 1024 and (d / "plate-lq.webp").stat().st_size < 4 * 1024
        assert sorted(p.name for p in d.iterdir()) == sorted(["plate.webp", "plate-lq.webp", "last.webp", *(["hd.webp"] if sid not in NOHD else []), f"{sid}.webm", f"{sid}.mp4", f"{sid}-idle.webm", f"{sid}-idle.mp4"]
                                                             + [l["file"] for l in j["layers"]])   # its static overlay layers (the dome's re-carved medallions)
        # the sharp plate (Sprint 1): num, chart and the Veo coffee and dream are cinemagraphs (the art original, RGBA, over the
        # video), the rest an x4v3 plate under it; advisor and moon (Veo, a slow camera push: nothing still) none
        if sid in NOHD:
            assert "hd" not in j, sid
            continue
        hd = j["hd"]
        assert hd["file"] == "hd.webp" and hd["over"] == (sid in ("num", "chart", "coffee", "dream")) and (d / "hd.webp").stat().st_size <= 200_000, sid
        with Image.open(d / "hd.webp") as im:
            assert list(im.size) == [hd["w"], hd["h"]] and im.size[0] >= 720 and im.mode == ("RGBA" if hd["over"] else "RGB"), sid
            assert abs(im.size[1] / im.size[0] - v["h"] / v["w"]) < .002, sid   # the video's own frame


def test_the_sources_are_processed_as_asked():
    src = (ROOT / "scripts" / "room2_assets.py").read_text(encoding="utf-8")
    assert 'UP = "scale=720:-2:flags=lanczos,unsharp=5:5:.55:5:5:0,noise=c0s=3:c0f=t"' in src   # Grok: lanczos, unsharp, grain
    assert 'VIDU = "crop=iw*.94:ih*.94:0:0,scale=720:-2:flags=lanczos"' in src                # Vidu: its mark cropped off
    assert '"gift": (src2("gift-loop"), UP, .8, CAP, "once")' in src
    assert 'VEO = "scale=720:-2:flags=lanczos"' in src   # Google Flow (Veo 3.1 Lite): native 720, no upscale, no grain
    for sid, stem in (("tarot", "tarot2"), ("coffee", "coffee"), ("advisor", "advisor"), ("dream", "dream"), ("moon", "moon")):
        assert f'"{sid}": (src2("{stem}-loop"), VEO, .8, CAP, "once")' in src
    assert re.search(r'"aura": \(src2\("aura-loop"\), VIDU[^)]*, "once"\)', src)
    assert '"horo": (HORO_SRC, "scale=720:-2:flags=lanczos", .8, CAP, "once")' in src   # Firefly remake: 720 x 1280, no mark
    assert 'for name in (f"{stem}.mp4", f"{stem}.mp4.mp4")' in src and '"-an"' in src


def test_tap_areas_and_her_whispers_sit_on_the_painting():
    for sid in built():
        j = scene(sid)
        hot = {h["id"]: h for h in j["hotspots"]}
        assert "woman" in hot, sid
        for h in hot.values():
            x0, y0, x1, y1 = box(h)
            assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1, (sid, h)
        hs = list(hot.values())
        for i, a in enumerate(hs):
            for b in hs[i + 1:]:
                assert not overlap(box(a), box(b)), (sid, a["id"], b["id"])
        z = j["say"]
        assert not overlap((z["x"], z["y"], z["x"] + z["w"], z["y"] + .16), FACE[sid]), sid   # three short lines at most


def test_room_and_list_walk_into_the_stations():
    room = (CH / "room2.js").read_text(encoding="utf-8")
    scenes = set(re.search(r"const SCENES = new Set\(\[([^\]]*)\]\)", room).group(1).replace('"', "").replace(" ", "").split(","))
    j = scene("room3")   # the live room (room2.js ROOM)
    for sid, mod in built().items():
        assert sid in scenes, sid                                                  # the walk crossfades straight in
        assert any(h["station"] == sid for h in j["hotspots"]), sid
        assert (CH / f"{mod}.js").exists()
    assert MAIN.count("if (SCENE2[id]) return openScene(id);") == 2               # from the room and from the list
    assert MAIN.index('if (SCENE2[id]) return openScene(id);   // and her other') < MAIN.index("state.opening = true;")   # never the old panel
    assert "if (state.scene) { const s = scenes[state.scene]; if (!(s && s.back())) closeScene(); return true; }" in MAIN
    assert "!state.scene && !state.panel" in MAIN and "state.sphere || !!state.scene || state.panel" in MAIN
    assert "4400 + i * 900" in MAIN   # made one after another while the room idles: their posters only (lazy videos)
    liv = (CH / "living.js").read_text(encoding="utf-8")
    assert "lazy = false" in liv and "(!lazy || shown || warmed)" in liv
    st = (CH / "station2.js").read_text(encoding="utf-8")
    assert "camera: false, lazy: true" in st


def test_station_texts_in_three_languages():
    node = shutil.which("node")
    if not node:
        return
    js = f"import({json.dumps((CH / 'stations.js').as_uri())}).then((m) => console.log(JSON.stringify(m.TEXTS)))"
    r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=30, encoding="utf-8")
    TX = json.loads(r.stdout)
    pre = ["x2"] + [re.search(r'px: "(\w+)"', (CH / f"{m}.js").read_text(encoding="utf-8")).group(1) for m in built().values()]
    keys = {l: {k for k in TX[l] if k.split("_")[0] in pre} for l in ("ka", "en", "ru")}
    assert keys["ka"] == keys["en"] == keys["ru"] and keys["en"]
    for p in pre[1:]:
        for k in ("whisper1", "whisper2", "whisper3"):
            assert f"{p}_{k}" in keys["en"], p
    src = "".join((CH / f"{m}.js").read_text(encoding="utf-8") for m in ["station2", *built().values()])
    used = {k for k in re.findall(r'"((?:%s)_\w+)"' % "|".join(pre), src) if not k.endswith("_")}   # "x2_e_" + code: below
    assert used <= keys["en"], used - keys["en"]
    assert {f"x2_e_{k}" for k in ("ai", "quota", "photo", "large", "net", "auth", "gen")} <= keys["en"]
    for mod in built().values():   # a long press on a moon names its step
        s = (CH / f"{mod}.js").read_text(encoding="utf-8")
        p = re.search(r'px: "(\w+)"', s).group(1)
        for k in re.search(r'steps: \[([^\]]*)\]', s).group(1).replace('"', "").replace(" ", "").split(","):
            assert f"{p}_s_{k}" in keys["en"], (p, k)


def test_modules_load_in_node():
    node = shutil.which("node")
    if not node:
        return
    for m in ["station2", *built().values()]:
        js = f"import({json.dumps((CH / f'{m}.js').as_uri())}).then((x) => console.log(Object.keys(x).join(',')))"
        r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        assert ("createStation" if m == "station2" else "create") in r.stdout.strip().split(","), m


def test_the_chest_gives_once_a_day():
    g = (CH / "gift2.js").read_text(encoding="utf-8")
    j = scene("gift")
    c, lid = j["chest"], j["lid"]
    assert c["x"] <= lid["x"] and lid["x"] + lid["w"] <= c["x"] + c["w"] + .001 and c["y"] < lid["y"] < c["y"] + c["h"]   # the seam is on the chest
    assert 'B.api("POST", "/api/user/daily-reward")' in g and 'e.code === "already_claimed"' in g   # the API as it is: 409 = taken today
    assert 'daily_reward_available === false) return tired();' in g                               # the profile already says so
    assert "u.streak_freeze = { ready: u.streak_freeze.ready && !w.freeze_used, saving: false }" in g   # the frost candle, as claimGift
    assert 'steps: ["open", "reward"]' in g and "const DONE = { closed: 0, open: 1, reward: 2, tired: 2 };" in g
    assert "Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1)" in g          # the server's day ends at midnight UTC
    assert "const BONUS = { 3: 10, 7: 25, 30: 75 };" in g
    eco = (ROOT / "app" / "services" / "economy.py").read_text(encoding="utf-8")
    assert "STREAK_REWARDS = {3: 10, 7: 25, 30: 75}" in eco
    assert 'S.oops(e || new Error("gift"), () => S.speak("g2_hold"))' in g                         # any other error: her kind word, try again
    assert "c.rect(x0 - w * .02, y0 - h * 1.1, w * 1.04, h * 2.1); c.clip();" in g                 # the light stays on the chest


def test_the_cup_reads_the_grounds():
    c = (CH / "coffee2.js").read_text(encoding="utf-8")
    j = scene("coffee")
    assert 0 < j["cup"]["r"] < .15 and abs(j["saucer"]["x"] - j["cup"]["x"]) < .05 and j["saucer"]["y"] > j["cup"]["y"]   # the cup on its saucer
    assert 'B.api("POST", "/api/vision/coffee", fd)' in c and 'fd.append("file", blob, "photo.jpg")' in c
    assert "blob = null;   // used once, then dropped" in c                                   # the photo is never kept
    assert 'S.photoParch({ facing: "environment", shape: "cup", hint: "camHintCup"' in c       # the app's camera, its round guide
    st = (CH / "station2.js").read_text(encoding="utf-8")
    assert "await B.prepPhoto(file)" in st and "B.Cam.open({ facing, shape, hint, native, gallery })" in st   # prepared as the panel does
    assert 'S.openScroll(B.coffeeView(r.reading)' in c and 'steps: ["photo", "grounds", "reading"]' in c
    assert 'const fresh = ["bad_photo", "too_large"].includes(err.code)' in c                  # a bad photo: a new one; else the same again
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert "prepPhoto, Cam, auraView, coffeeView, dreamBody, renderHoro" in app


def test_every_coffee_symbol_has_an_ink_sketch():
    node = shutil.which("node")
    kb = json.loads((ROOT / "app" / "astro_kb" / "coffee.json").read_text(encoding="utf-8"))["symbols"]
    built_kb = json.loads((CH / "kb.json").read_text(encoding="utf-8"))
    assert set(built_kb["coffee"]) == set(kb)                                                 # build_frontend carries their names
    if not node:
        return
    js = (f"import({json.dumps((CH / 'ink2.js').as_uri())}).then((m) => {{ const K = {json.dumps(built_kb['coffee'], ensure_ascii=False)};"
          " const out = { missing: Object.keys(K).filter((k) => !m.SKETCH[k]), wrong: [] };"
          " for (const [k, ns] of Object.entries(K)) for (const n of ns) { const f = m.sketchFor(n, K); if (f !== k) out.wrong.push([n, f, k]); }"
          " out.phrase = m.sketchFor('a flying Bird', K); out.none = m.sketchFor('zzz', K); console.log(JSON.stringify(out)); })")
    r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=30, encoding="utf-8")
    out = json.loads(r.stdout)
    assert out["missing"] == [] and out["wrong"] == [] and out["phrase"] == "bird" and out["none"] is None


def test_the_candle_keeps_the_conversation():
    a = (CH / "advisor2.js").read_text(encoding="utf-8")
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert 'B.api("POST", "/api/advisor", { message: text, history: chat().slice(-8) })' in a          # the 8-turn context, as the panel
    assert 'api("POST", "/api/advisor", { message: text, history: S.chat.slice(-8) })' in app
    assert 'chat().push({ role: "user", text }, { role: "assistant", text: String(r.answer).slice(0, 1500) })' in a   # S.chat's own shape
    assert 'S.chat.push({ role: "user", text }, { role: "assistant", text: r.answer.slice(0, 1500) })' in app
    eco = (ROOT / "app" / "services" / "economy.py").read_text(encoding="utf-8")
    assert '"advisor": 15' in eco and "const MAX = 15;" in a                                           # a candle per question of the day
    assert 'if (err.code === "daily_quota") { setLeft(0); return limit(); }' in a and "if (n <= 0) return setTimeout" in a
    assert "suggestions(r.follow_ups || [])" in a and 'steps: ["ask", "wait", "answer"]' in a
    j = scene("advisor")
    assert 0 < j["flame"]["x"] < .25 and .4 < j["flame"]["y"] < .6 and .4 < j["answer"]["y"] < .7


def test_the_book_takes_the_dream_and_keeps_a_journal():
    d = (CH / "dream2.js").read_text(encoding="utf-8")
    assert 'B.api("POST", "/api/dreams/analyze", { text, save: keeping() })' in d                    # the request's own save flag
    assert 'B.api("GET", "/api/dreams?limit=30")' in d and 'B.api("DELETE", `/api/dreams/${x.id}`)' in d
    assert 'if (S.state === "tell" && n >= 10) S.setState("give")' in d                               # the API's min_length=10
    common = (ROOT / "app" / "api" / "common.py").read_text(encoding="utf-8")
    assert "text: str = Field(min_length=10, max_length=2000)" in common and "qIn.maxLength = 2000" in d
    assert 'steps: ["tell", "give", "meaning"]' in d and "B.dreamBody(a)" in d and "confirmDelete(x, head)" in d
    assert "back: closeJournal" in d                                                                  # Back: the journal first, then the room
    j = scene("dream")
    assert {h["id"] for h in j["hotspots"]} == {"woman", "owl"} and .25 < j["book"]["x"] < .4 and .5 < j["book"]["y"] < .6


def test_the_moon_window_shows_tonight_and_its_ritual():
    m = (CH / "moon2.js").read_text(encoding="utf-8")
    assert 'B.api("GET", "/api/moon/ritual")' in m and 'steps: ["moon", "ritual"]' in m
    assert "S.openScroll(out, { reward: again ? null : r.charge })" in m          # the moon is free: no mark
    assert "c.arc(x, y, r * 1.02, 0, Math.PI * 2); c.clip();" in m                # the brightening stays on the disc
    assert 'creatures: { cat: () => cat() }' in m and 'play("purr"' in m and "[lang.lore, lang.advice, lang.supportive]" in m
    j = scene("moon")
    mo, sky, hot = j["moon"], j["sky"], {h["id"]: h for h in j["hotspots"]}
    assert hot["cat"]["y"] > mo["y"] and sky["y"] > mo["y"] + mo["r"] and sky["x"] + .17 < hot["woman"]["x"] + .1   # under the moon, beside her
    assert set(json.loads((CH / "kb.json").read_text(encoding="utf-8"))["moon"]) >= {"full_moon", "new_moon", "first_quarter", "last_quarter"}


def test_the_moon_picture_is_tonights_phase():
    """The server's phase for fixed dates, and the moon drawing (moon2.js moonShape / moonShadePath) fed the same phase:
    the same kind, lit on the right while waxing (the dark side left), the terminator's half-width |1 - 2f|."""
    from datetime import datetime, timezone

    from app.core.astro import moon_phase
    want = {"2026-10-25T12:00": ("full_moon", 95, True), "2026-10-26T12:00": ("full_moon", 99, False),
            "2026-10-12T12:00": ("new_moon", 7, True), "2026-10-18T12:00": ("first_quarter", 47, True),
            "2026-11-01T12:00": ("waning_gibbous", 58, False)}
    phases = {}
    for d, (code, illum, waxing) in want.items():
        m = moon_phase("en", datetime.fromisoformat(d).replace(tzinfo=timezone.utc))
        assert (m["code"], m["illumination"], m["waxing"]) == (code, illum, waxing), (d, m)
        phases[d] = m
    m2 = (CH / "moon2.js").read_text(encoding="utf-8")
    assert "shade(B.moonNow())" in m2 and "shade(m);" in m2 and "MOON_ICON(sh)" in m2   # first frame, then the server's phase
    node = shutil.which("node")
    if not node:
        return
    js = (f"import({json.dumps((CH / 'moon2.js').as_uri())}).then((x) => {{ const P = {json.dumps(phases)}; const o = {{}};"
          " for (const k in P) { const sh = x.moonShape(P[k]); o[k] = { ...sh, d: x.moonShadePath(sh) }; }"
          " o.nocode = x.moonShape({ illumination: 20, age_days: 25 }); console.log(JSON.stringify(o)); })")
    r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    kinds = {"full_moon": "full", "new_moon": "new", "first_quarter": "quarter", "waning_gibbous": "gibbous"}
    for d, (code, illum, waxing) in want.items():
        g = got[d]
        assert g["kind"] == kinds[code] and g["waxing"] is waxing and abs(g["f"] - illum / 100) < 1e-9, (d, g)
        assert g["d"].startswith("M0 -1L0 -1.5L" + ("-1.5" if waxing else "1.5")), g["d"]   # the dark limb
        assert f"A{abs(1 - 2 * illum / 100):.3f} 1 0 0 " in g["d"], g["d"]                     # the terminator
    assert got["2026-10-25T12:00"]["d"].endswith("0 0 1 0 -1Z")      # waxing gibbous side: the shadow a thin sliver on the left
    assert got["nocode"] == {"f": 0.2, "waxing": False, "kind": "crescent"}


def test_whispers_are_readable_over_the_video():
    """Her lines: at least 1rem, upright, full colour, a soft dark backing (alpha >= .6: 4.5:1 or better over white);
    the moon window's lines sit clear of the moon."""
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    say = re.search(r"\.t2-say \{([^}]*)\}", css).group(1)
    line = re.search(r"\.t2-line \{([^}]*)\}", css).group(1)
    font = re.search(r"font: ([^;]*);", say).group(1)
    assert "italic" not in font and float(re.search(r"([\d.]+)rem", font).group(1)) >= 1
    assert re.search(r"(?<!-)color: #[0-9a-f]{6};", say)                     # opaque, no alpha
    assert "opacity" not in say and "opacity" not in line
    back = re.search(r"background: rgba\(\d+,\d+,\d+,([\d.]+)\)", line)
    assert back and float(back.group(1)) >= .6 and "box-shadow" in line     # soft edges, not a box
    j = scene("moon")
    assert j["say"]["x"] > j["moon"]["x"] + j["moon"]["r"] + .02


def test_the_mirror_shows_the_colours_in_its_glass():
    a = (CH / "aura2.js").read_text(encoding="utf-8")
    assert 'B.api("POST", "/api/vision/aura", fd)' in a and "blob = null;   // used once, then dropped" in a
    assert 'S.photoParch({ facing: "user", shape: "face", hint: "camHintFace", cam: "selfie"' in a   # the front camera, the oval guide
    assert "c.arc(cx, y0 + w * .5, w / 2, Math.PI, 0); c.lineTo(x0 + w, y0 + h); c.closePath(); c.clip();" in a   # everything on the arched glass
    assert "bands = cols.map((x) => x.hex" in a and "S.openScroll(B.auraView(r.reading)" in a and 'steps: ["face", "colours", "reading"]' in a
    j = scene("aura")
    g = j["glass"]
    assert .5 < g["x"] < .6 and g["x"] + g["w"] <= 1 and g["y"] + g["h"] < .9


def test_the_dome_reads_the_sign_on_the_ring():
    h = (CH / "horo2.js").read_text(encoding="utf-8")
    assert "B.api(\"GET\", `/api/horoscope?period=${period}&sign=${sign}`)" in h and 'B.api("GET", "/api/sky")' in h
    assert 'const PERIODS = ["day", "week", "month"];' in h and 'steps: ["period", "reading"]' in h
    assert "B.renderHoro(out, r)" in h and "s.planet_of_day" in h and "s.retrograde" in h
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    j = scene("horo")
    assert set(j["signs"]) == {"aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"}
    pts = list(j["signs"].values())
    W, H = j["size"]
    assert all(0 < x < 1 and j["ringTop"] < y < .65 for x, y in pts)                          # all on the ring, under its top, above her
    assert min(((a[0] - b[0]) ** 2 + ((a[1] - b[1]) * H / W) ** 2) ** .5 for i, a in enumerate(pts) for b in pts[i + 1:]) > 2 * j["medal"] * .9   # one medallion each
    assert len(j["stars"]) == 3 and j["sky"]["y"] < j["opening"]["y"] + j["opening"]["r"] * W / H   # the sky line in the opening
    assert j["pin"] == "top" and 0 < j["ringTop"] < min(y for _, y in pts)                      # the dome pinned by its ring's painted top
    assert j["layers"] == [{"id": "medals", "file": "medals.webp", "x": 0, "y": 0, "w": 1, "h": 1, "group": "plate"}]   # the re-carved medallions, the plate's frame
    assert (CH / "room2" / "horo" / "medals.webp").stat().st_size < 40_000
    assert set(j["carved"]) == {"gemini", "leo", "virgo", "capricorn", "aquarius", "pisces"} and all(j["signs"][s] == c[:2] for s, c in j["carved"].items())
    assert max(y for _, y in pts) < j["ringLow"] < .65 and "j.ringLow != null ? j.ringLow" in h   # the scroll still opens below the whole ring
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert ".x2-scroll .why span.wc { display: inline; padding: 0; border: 0;" in css               # the "why": small inked notes


def test_only_posters_come_while_the_room_idles():
    for f in ("tarot2.js", "sphere2.js", "station2.js"):
        assert "lazy: true" in (CH / f).read_text(encoding="utf-8"), f      # every scene's video waits for its first show
    g = (CH / "tour.js").read_text(encoding="utf-8")
    b = (ROOT / "scripts" / "build_frontend.py").read_text(encoding="utf-8")
    assert '(*CHAMBER_DIRS, "static/img/tarot2"' in b                                  # the preview serves the deck's list (no 404)


def test_numerology_at_the_armillary_sphere():
    n = (CH / "num2.js").read_text(encoding="utf-8")
    assert 'B.api("GET", "/api/numerology")' in n and 'steps: ["date", "number", "meaning"]' in n
    assert 'err.code === "needs_birth_date"' in n and "B.showOnboarding({ canClose: true })" in n      # she asks, the app's date sheet
    assert "c.clip()" in n and "SPH.r * aw" in n                                                      # the orbit trails stay in the sphere
    assert "big.textContent = r.life_path" in n and "S.openScroll(out, { reward: again ? null : r.charge })" in n   # digits in HTML; paid once
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert "needDateNote, block, bullets, showOnboarding" in app and 'id="obLater"' in app and '$("#obLater").hidden = !canClose;' in app
    j = scene("num")
    s, h = j["sphere"], j["heart"]
    assert (h["x"] - s["x"]) ** 2 + ((h["y"] - s["y"]) * 1280 / 720) ** 2 < s["r"] ** 2                  # the heart is inside the rings
    assert (j["year"]["x"] - s["x"]) ** 2 + ((j["year"]["y"] - s["y"]) * 1280 / 720) ** 2 < s["r"] ** 2
    assert j["slip"]["y"] > s["y"] + s["r"] * 720 / 1280                                               # the slip lies under the sphere


def test_the_natal_chart_at_the_star_chart():
    k = (CH / "chart2.js").read_text(encoding="utf-8")
    assert 'B.api("GET", "/api/kundli")' in k and 'steps: ["chart", "planets", "reading"]' in k
    assert "perspective(${P.d.toFixed(1)}px) rotateX(${WH.tilt}deg)" in k and "function proj(u, v)" in k   # the wheel lies on the parchment
    assert 'pathLength: 1, class: "dr"' in k and "btns[i].classList.add(\"on\")" in k                  # drawn in ink; the planets ignite one by one
    assert '["D1", "D9"]' in k and "(p.lon * 9) % 360" in k                                               # the navamsa moves them
    assert "const MIN = 36;" in k                                                                         # crowded planets step apart on the screen
    assert 'err.code === "needs_birth_date"' in k and 'B.go("profile")' in k and '"birthCity" : "birthTime"' in k   # she asks for the date, the time, the city
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert ".k2-pl { position: absolute; width: 44px; height: 44px;" in css and ".k2-switch button { min-width: 46px; min-height: 44px;" in css
    j = scene("chart")
    w = j["wheel"]
    assert 50 < w["tilt"] < 80 and w["persp"] > 1 and w["x"] + w["r"] <= 1 and w["y"] - w["r"] * 720 / 1280 > .45   # on the table, inside the frame
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert "showOnboarding, monthYear };" in app


def test_station_prices_come_from_the_server():
    """Each station's badge names an item the server prices (or gives free); the demo's imitation has the server's
    numbers; the not-enough-coins parchment is shared and has nothing to buy yet."""
    import json
    import re

    from app.services.economy import ALWAYS_FREE, COMING_SOON, FREE_DAILY, PRICES
    st = (CH / "station2.js").read_text(encoding="utf-8")
    assert "export function priceTag(" in st and "export function needCoins(" in st
    assert 'if (e && e.code === "not_enough_coins") { calmError(); speak("x2_e_coins"); need.open(e.detail); return "coins"; }' in st
    assert "<button" not in st[st.index("export function needCoins("):st.index("export function createStation(")]   # packs: shown, not sold
    for f in ("advisor2", "aura2", "coffee2", "dream2", "num2", "chart2"):
        item = re.search(r'price: \(s\) => \(\[[^\]]*\]\.includes\(s\) \? "(\w+)" : null\)', (CH / f"{f}.js").read_text(encoding="utf-8")).group(1)
        assert item in PRICES, f
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    demo = re.search(r"const PRICES = (\{[^}]*\}), FREE_DAILY = (\{[^}]*\})", app)
    js = lambda t: json.loads(re.sub(r"(\w+):", r'"\1":', t))
    assert js(demo.group(1)) == PRICES and js(demo.group(2)) == FREE_DAILY
    assert 'always_free: ["horoscope_day", "tarot_daily", "moon"]' in app and list(ALWAYS_FREE) == ["horoscope_day", "tarot_daily", "moon"]
    assert [p["coins"] for p in COMING_SOON["packs"]] == [100, 330, 950, 2600] and COMING_SOON["circle"]["stars"] == 299


def test_the_dome_keeps_every_sign_choosable():
    """A star and a medallion can overlap (Pisces / the month star): the nearest centre takes the touch; a reading's scroll opens
    below the ring and a medallion closes it and chooses (scripts/horo_check.py measures it on four phones)."""
    h = (CH / "horo2.js").read_text(encoding="utf-8")
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert "function nearest(x, y, own)" in h and 'host.addEventListener("click"' in h and 'S.state === "reading") S.closeScroll()' in h
    assert '"--h2-top"' in h and ".x2-horo .x2-scroll { max-height: calc(100% - var(--h2-top, 34%)" in css


def test_stations_show_nothing_at_rest():
    """room2.js makeHint: no outline, ring, box, tint or particle over a station at rest; a finger down (pointerdown) lights a soft
    radial glow, opacity only (scripts/hints_check.py measures it)."""
    room = (CH / "room2.js").read_text(encoding="utf-8")
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert "createElementNS" not in room and "svg" not in room[room.index("function makeHint"):room.index("function rim(h, on)")]
    glow = css[css.index(".r2-glow {"):css.index(".r2-glow.on")]
    assert "opacity: 0;" in glow and "pointer-events: none" in glow and "radial-gradient" in glow
    assert not re.search(r"\.r2-glow[^{]*\{[^}]*(border|outline|stroke|box-shadow)", css)
    assert "@keyframes hk-" not in css and ".pt" not in css[css.index("station glow"):css.index(".r2-name {")]

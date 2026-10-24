"""Oracle chamber (static/chamber/): the default UI stays light, texts are complete in ka/en/ru, three.js is pinned."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
GEORGIAN = re.compile(r"[ა-ჿ]")
CYRILLIC = re.compile(r"[Ѐ-ӿ]")


def _object_after(src: str, start: int) -> str:
    """The text inside the {...} object that opens at or after `start` (braces inside strings are ignored)."""
    i = src.index("{", start)
    depth, j, quote = 0, i, None
    while j < len(src):
        ch = src[j]
        if quote:
            if ch == "\\":
                j += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'`":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[i + 1:j]
        j += 1
    raise AssertionError("unbalanced object")


def lang_blocks(src: str) -> dict[str, dict[str, str]]:
    """Reads the TX = { ka: {...}, en: {...}, ru: {...} } object of a chamber module."""
    tx = _object_after(src, src.index("const TX = {"))
    out = {}
    for lang in ("ka", "en", "ru"):
        m = re.search(r"(?:^|\n|,)\s*" + lang + r": \{", tx)
        assert m, f"no {lang} block"
        out[lang] = dict(re.findall(r'(\w+): "((?:[^"\\]|\\.)*)"', _object_after(tx, m.end() - 1)))
    return out


def test_chamber_texts_have_the_same_keys_in_three_languages():
    names = [p.name for p in CH.glob("*.js") if "const TX = {" in p.read_text(encoding="utf-8")]
    assert "stations.js" in names and len(names) >= 4
    for name in names:
        tx = lang_blocks((CH / name).read_text(encoding="utf-8"))
        assert tx["ka"] and set(tx["ka"]) == set(tx["en"]) == set(tx["ru"]), name
        for k, v in tx["ka"].items():
            assert GEORGIAN.search(v), f"{name} ka.{k} is not Georgian"
        for k, v in tx["ru"].items():
            assert CYRILLIC.search(v), f"{name} ru.{k} is not Russian"


def test_the_room_is_the_only_interface():
    """Astro Room: the page always loads the room's module; the 3D engine comes only through it (the light room never
    downloads it). No classic interface, no switch between interfaces, no old URL flags."""
    page = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "three-0.160" not in page and "vendor/three" not in page and "THREE." not in page   # only the room's module imports the 3D engine
    assert re.search(r'CHAMBER_URL = "\./static/chamber/main\.js\?v=[0-9a-f]{10}"', page), "the build stamps a content hash"
    src = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert "import(CHAMBER_URL)" in src and "<title>Astro Room</title>" in src and "Astro Oracle" not in src
    for gone in ('UI === "chamber"', "astro.ui", "ui_chamber", 'get("ui")', 'class="tabs"', 'id="v-home"', 'id="uiSeg"', 'id="tierSeg"',
                 "livingArt", "Tilt", 'id="sky"', "renderPractices", 'get("hero")', 'get("adapt")'):
        assert gone not in src, gone
    chamber = "".join(p.read_text(encoding="utf-8") for p in CH.glob("*.js"))
    for gone in ('data-ui', 'get("hero")', 'get("adapt")', "astro.chTier", "#v-home", "#coinVal"):
        assert gone not in chamber, gone
    assert 'data-ui' not in (CH / "chamber.css").read_text(encoding="utf-8")


def test_a_room_that_cannot_load_never_leaves_an_empty_screen():
    """No classic fallback any more: if the room's module cannot load or start, the splash stays with a message and a
    button that reloads (a half-started room is never started twice)."""
    src = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert 'catch (e) { console.warn("room", e); return splashFail({ code: "room" }); }' in src
    assert 'e.code === "room" ? t("roomFail")' in src and 'if (e.code === "room") location.reload(); else boot();' in src


def test_three_is_vendored_and_pinned():
    assert (ROOT / "static" / "vendor" / "three-0.160.0.module.min.js").stat().st_size > 500_000
    assert "three-0.160.0.module.min.js" in (CH / "main.js").read_text(encoding="utf-8")
    assert (ROOT / "static" / "vendor" / "three-LICENSE.txt").exists()


def test_chamber_images_are_small_webp_copies_with_credits():
    """Runtime images only (no originals): WebP, at most 1024 px, High <= 1.5 MB and Medium <= 0.8 MB, NASA credited."""
    from PIL import Image
    img = CH / "img"
    files = sorted(img.iterdir())
    assert files and all(f.suffix == ".webp" for f in files), [f.name for f in files if f.suffix != ".webp"]
    for f in files:
        with Image.open(f) as im:
            assert im.format == "WEBP" and max(im.size) <= 1024, (f.name, im.format, im.size)
    names = {f.name for f in files}
    high = {"stone_1024", "floor_1024", "rug_768", "velvet_768", "window_1024", "stone_n_512", "floor_n_512", "dome_512", "moon_512"}
    medium = {"stone_512", "floor_512", "rug_512", "velvet_512", "window_512", "stone_n_512", "floor_n_512", "dome_512", "moon_512"}
    assert {f"{n}.webp" for n in high | medium} == names   # exactly what room.js (LEVEL) loads, nothing unused
    size = lambda level: sum((img / f"{n}.webp").stat().st_size for n in level)
    assert size(high) <= 1_500_000 and size(medium) <= 800_000, (size(high), size(medium))
    credits = (ROOT / "docs" / "CREDITS_GRAPHICS.md").read_text(encoding="utf-8")
    assert "svs.gsfc.nasa.gov/4720" in credits and "NASA's Scientific Visualization Studio" in credits


def test_chamber_loads_its_images_lazily():
    """The room starts with procedural stand-ins; the WebP set is fetched only after the first frames."""
    full = (CH / "full.js").read_text(encoding="utf-8")
    assert "loadTextures()" in full and "frames === 2" in full and "decide(TR.windowAverage(samples))" in full   # after the verdict
    assert ".webp" not in (CH / "room.js").read_text(encoding="utf-8")   # only tex.js builds image URLs


def test_room_overlays_never_show_over_a_sheet():
    """Bug (Android 360x800): the dome's zodiac labels and the horoscope stage's chips ("Jupiter ☌ your Sun") were drawn
    over the services list. Cause: stages appended them to <body>, outside the room's stacking context (.ch is fixed), and
    the dome labels did not know the list was open. Every overlay now lives in the room's layer and steps back under any
    sheet (scripts/chamber_check.py measures it in the browser)."""
    for f in CH.glob("stage-*.js"):
        assert "document.body" not in f.read_text(encoding="utf-8"), f.name
    main = (CH / "main.js").read_text(encoding="utf-8")
    assert "layer: root" in main and "!covered()" in main and 'root.classList.add("compass-on")' in main
    assert "state.compass || state.intro || !!B.S.sheetOpen || !!B.S.onboarding" in main
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    for sel in (".ch.compass-on :is(", "html.sheet-on .ch :is("):
        block = css[css.index(sel):css.index("}", css.index(sel))]
        for o in (".ch-zl-box", ".ch-hz-box", ".ch-hud-foot", ".ch-symbols"):
            assert o in block, (sel, o)
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert app.count("coverRoom()") >= 4   # the planet sheet and the birth-date sheet mark the page while open


def test_tarot_cards_are_html_over_the_painting():
    """Phase 2.5: the painting is the object. The tarot stage lays real cards over the painted deck as HTML (gilded edge,
    a true CSS 3D turn), pinned to the plate (scenes.toScreen), with no three.js object of its own; scripts/chamber_check.py
    runs three full draws and checks that every card element leaves with the table."""
    src = (CH / "stage-tarot.js").read_text(encoding="utf-8")
    assert "THREE" not in src and "engine.raycast" not in src
    assert "sc.toScreen(ID, P.anchor[0], P.anchor[1])" in src and "table.remove()" in src
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    for rule in ("transform-style: preserve-3d", "backface-visibility: hidden", ".tt-face { transform: rotateY(180deg); }",
                 ".tt-card.flipped .tt-in { transform: rotateY(180deg);", "border: 1.5px solid #d9ad55"):
        assert rule in css, rule
    assert "low < CLOTH" not in (ROOT / "scripts" / "chamber_check.py").read_text(encoding="utf-8")


def test_no_3d_object_is_drawn_over_a_painting():
    """Phase 2.5: the coffee cup, the chest, the tarot deck and the astrolabe's rings were 3D objects over their paintings
    (they looked pasted on). Now every painted station keeps nothing of the 3D room but the crystal ball's glass, the
    generated models never download, the CC0 chest is gone, and no stage brings a model of its own."""
    sc = (CH / "scenes.js").read_text(encoding="utf-8")
    conf = sc[sc.index("export const CONF = {"):sc.index("const VS =")]
    keeps = re.findall(r"^  (\w+): \{.*?keep: ([^,]+(?:\[[^\]]*\])?)", conf, re.M | re.S)
    assert keeps, "no station configured"
    for sid, keep in keeps:
        if sid == "sphere":
            assert "st.ball" in keep
        else:
            assert keep.strip() == "() => []", (sid, keep)
    assert "skipsHero: (id) => ids.includes(id)," in sc and "cc0" not in sc and "orrery" not in sc
    assert not list((CH / "hero").glob("chest-cc0*"))
    for name in ("stage-coffee.js", "stage-gift.js", "stage-tarot.js"):
        src = (CH / name).read_text(encoding="utf-8")
        assert "new THREE" not in src and "station.cup" not in src and "station.lid" not in src, name


def test_paintings_are_never_blurred():
    """Phase 2.5 bug: the coffee, chest and tarot backgrounds looked blurry. Causes: the plate was put out of focus behind
    the 3D objects (uBlur: mip-level blur in the stage) and the landscape paintings were stretched into the portrait frame
    with mirrored, blurred rows. Now the shader has no blur at all and the plates keep every painted pixel sharp."""
    sc = (CH / "scenes.js").read_text(encoding="utf-8")
    for gone in ("uBlur", "textureLod", "soft * 2.6", "uLod0"):
        assert gone not in sc, gone
    build = (ROOT / "scripts" / "scene_assets.py").read_text(encoding="utf-8")
    assert "night_fill(a, top, extra - top)" in build and "H = min(cap, ph)" in build


def test_one_sheet_at_a_time():
    """Phase 2.5 bug: opening the list of practices over a station's panel showed both sheets layered. Now the list, the
    panel (or stage) and a bottom sheet close each other (scripts/chamber_check.py and the phase check click through it)."""
    main = (CH / "main.js").read_text(encoding="utf-8")
    assert 'function openCompass() { oneSheet("compass");' in main and 'oneSheet("station");' in main
    assert 'if (who === "compass" && (state.panel || state.stage || engine.focused)) closeAll();' in main
    assert "B.S.onSheetOpen = () => oneSheet(\"sheet\");" in main
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert "if (S.onSheetOpen) S.onSheetOpen();" in app


def test_reward_is_a_badge_from_the_coin_pill_not_a_toast():
    """Phase 2.5 bug: the "+N $AST" toast covered the period tabs and the streak card. Now a small badge slides out of
    the coin pill along the top bar; the toast stays only for a page without the pill."""
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    fn = app[app.index("function rewardToast(n)"):app.index("function starburst(")]
    assert '"coin-gain"' in fn and "c.append(b)" in fn and "if (!c) return toast(" in fn
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert ".coin-gain { position: absolute; right: calc(100% + 6px); top: 50%;" in css



def test_living_paintings_keep_their_exposure_and_never_show_blocks():
    """Phase 2.6 (phone): the scroll, the dream book and the candle were washed out yellow-white, and the moon and the
    astrolabe's left ring showed square blocks. Causes: the flame and gilt masks took the bright pages and the wax for
    light sources (glow, flicker, sparks added on top), and the sky's twinkle used 3 px screen cells over every bright
    pixel of the sky (the moon too). Now: flames must stand out from their surroundings, light only modulates, and a
    ceiling keeps everything within ~12 % of the painted light; only small bright points twinkle, with a smooth phase
    in the painting's own space; the moon's depth is flat and the parallax fades at depth edges."""
    sc = (CH / "scenes.js").read_text(encoding="utf-8")
    assert "floor(p / 3.0)" not in sc and "vnoise(cu * uTex / 7.0)" in sc
    assert "col = min(col, base * 1.12 +" in sc and "(1.0 - smoothstep(0.03, 0.12, edge))" in sc
    build = (ROOT / "scripts" / "scene_assets.py").read_text(encoding="utf-8")
    assert "(lum - around > 0.2)" in build and "def stars(" in build and "dep = dep * (1 - disc)" in build


def test_tarot_backs_are_images_not_css_variables():
    """Phase 2.6 (phone): the cards were plain navy. Cause: the back was a url() in a CSS custom property, resolved
    against chamber.css (/static/chamber/static/img/... 404) in the real app; the demo inlines a data URI and hid it."""
    src = (CH / "stage-tarot.js").read_text(encoding="utf-8")
    assert "bimg.src = B.BACK_IMG" in src and "--tt-back" not in src
    assert "--tt-back" not in (CH / "chamber.css").read_text(encoding="utf-8")


def test_zodiac_arch_bands_never_meet():
    magic = (CH / "magic.js").read_text(encoding="utf-8")
    assert "Math.cos(a) * 268" in magic and "const r2 = 226," in magic and "r: 256" in magic
    assert ".dome-on .ch-arch" in (CH / "chamber.css").read_text(encoding="utf-8")


def test_sound_mixer():
    """One AudioContext, unlocked inside the first touch and never closed; music, ambience and effects each on their bus;
    recorded loops decoded into buffers and looped gaplessly (no media element, no generated music); nothing fetched on
    Data Saver / 2G; hidden: fade out, back (visible, Telegram's activated, the next touch): resumed and faded in."""
    snd = (CH / "sound.js").read_text(encoding="utf-8")
    assert "const BUS = { music: .34, amb: .55, sfx: .62 }" in snd and 'conn === "save"' in snd
    assert "createMediaElementSource" not in snd and "new Audio(" not in snd and "CHORDS" not in snd and ".close()" not in snd
    assert "src.loop = true" in snd and "decodeAudioData" in snd and "loopSpan(" in snd
    assert '"visibilitychange"' in snd and 'onEvent("deactivated"' in snd and 'onEvent("activated"' in snd and 'addEventListener("pointerdown", wake, true)' in snd
    assert 'if (name === "reveal" || name === "chest") duck();' in snd
    for name in ("tap", "whoosh", "shuffle", "flip", "page", "candle", "shimmer", "chest", "coin", "reveal"):
        assert f"    {name}() {{" in snd, name
    main = (CH / "main.js").read_text(encoding="utf-8")
    unlock = main[main.index("function unlock()"):main.index("async function soundOn()")]
    assert "await" not in unlock and "new (window.AudioContext || window.webkitAudioContext)()" in unlock and "src.start(0)" in unlock
    assert 'addEventListener("touchend", firstTouch, true)' in main and 'B.store.get("astro.sound") === "off"' in main
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert 'id="musicSeg" data-key="astro.music"' in app and 'id="sfxSeg" data-key="astro.sfx"' in app
    assert 'new CustomEvent("astro:reward"' in app
    import json
    m = json.loads((CH / "audio" / "audio.json").read_text(encoding="utf-8"))
    assert set(m) >= {"music", "amb", "sfx"} and set(m["amb"]) == {"fire", "rain", "wind"}
    for e in [m["music"], *m["amb"].values(), *m["sfx"].values()]:
        assert (CH / "audio" / e["file"]).exists() and e["file"].endswith(".m4a"), e
    assert m["music"]["loop"] and m["amb"]["fire"]["loop"] and m["amb"]["rain"]["loop"]
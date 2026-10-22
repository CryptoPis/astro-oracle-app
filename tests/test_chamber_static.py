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


def test_tarot_cards_never_go_into_the_cloth():
    """Bug (Android 360x800): the drawn card lost a corner. Cause (stage-tarot.js update): the idle float lifted the card's
    body along its own y, which points into the table once the card lies face up, and the flip turns the card round its
    centre, so an edge cut through the velvet. Now the float follows the table's up and the lowest corner is lifted
    clear every frame (scripts/chamber_check.py measures it over three full draws)."""
    src = (CH / "stage-tarot.js").read_text(encoding="utf-8")
    assert "u.body.position.y = u.f" not in src
    assert "_lu.copy(_up).applyQuaternion(_iq.copy(c.quaternion).invert())" in src
    assert "const under = FLOOR - lowest(c); if (under > 0) u.body.position.addScaledVector(_lu, under);" in src
    assert "const FLOOR = TOP - .001;" in src and ".836" in (ROOT / "scripts" / "chamber_check.py").read_text(encoding="utf-8")

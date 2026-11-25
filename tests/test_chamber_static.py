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
    assert "stations.js" in names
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
    assert 'catch (e) { console.warn("room", e); LangPick.close(); return splashFail({ code: "room" }); }' in src   # the picker gives way to the splash's message
    assert 'e.code === "room" ? t("roomFail")' in src and 'if (e.code === "room") location.reload(); else boot();' in src


def test_one_sheet_at_a_time():
    """Phase 2.5 bug: opening the list of practices over a station's panel showed both sheets layered. Now the list, the
    panel (or stage) and a bottom sheet close each other (scripts/chamber_check.py and the phase check click through it)."""
    main = (CH / "main.js").read_text(encoding="utf-8")
    assert 'function openCompass() { oneSheet("compass");' in main and 'oneSheet("station");' in main
    assert 'if (who === "compass" && state.panel) closeAll();' in main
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
    unlock = main[main.index("function unlock()"):main.index("function audioState()")]
    assert "await" not in unlock and "new (window.AudioContext || window.webkitAudioContext)()" in unlock and "src.start(0)" in unlock
    assert 'addEventListener("touchend", firstTouch, true)' in main and 'B.store.get("astro.sound") === "off"' in main
    # the audio gate (app.html): the context is made inside the first gesture, the language picker's tap included; main.js adopts it
    app0 = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert "window.__astroAudio = (() => {" in app0 and 'const EVENTS = ["pointerdown", "pointerup", "touchend", "click", "keydown"]' in app0
    assert "window.__astroAudio && window.__astroAudio.ctx" in main and 'document.addEventListener("astro:gesture", () => unlock())' in main
    # the room's bed is decoded while the room idles (FULL only) and handed to sound.js; the station's sound is on pointerdown
    assert "async function warmSound()" in main and 'html.dataset.ctier !== "full"' in main and "pre: preSound" in main and "onDown(h.station)" in (CH / "room2.js").read_text(encoding="utf-8")
    assert "if (pre && !noPre && pre.has(name) && conn !== \"save\")" in snd
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert 'id="musicSeg" data-key="astro.music"' in app and 'id="sfxSeg" data-key="astro.sfx"' in app
    assert 'new CustomEvent("astro:reward"' in app
    import json
    m = json.loads((CH / "audio" / "audio.json").read_text(encoding="utf-8"))
    assert set(m) >= {"music", "amb", "sfx"} and set(m["amb"]) == {"fire", "rain", "wind"}
    for e in [m["music"], *m["amb"].values(), *m["sfx"].values()]:
        assert (CH / "audio" / e["file"]).exists() and e["file"].endswith(".m4a"), e
    assert m["music"]["loop"] and m["amb"]["fire"]["loop"] and m["amb"]["rain"]["loop"]

def test_modulepreload_matches_the_boot_import_graph():
    """static/index.html preloads exactly the chamber modules main.js loads before the room is ready (each level of
    load() chains would cost a round trip), with the same ?v= hash the page imports main.js with."""
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    links = re.findall(r'<link rel="modulepreload" href="\./static/chamber/([\w-]+)\.js\?v=(\w+)">', html)
    assert links, "no modulepreload links in static/index.html (run python -m scripts.build_frontend)"
    version = re.search(r'CHAMBER_URL = "\./static/chamber/main\.js\?v=(\w+)"', html).group(1)
    assert {v for _, v in links} == {version}
    main = (CH / "main.js").read_text(encoding="utf-8")
    boot = main[:main.index("/* ── the tarot ritual")]   # everything above runs at boot; the scenes below load lazily
    graph = {"main"} | set(re.findall(r'\bload\("([\w-]+)"\)', boot))
    # modules loaded at boot import nothing statically; a static import would join the graph
    for name in graph - {"main"}:
        assert not re.search(r'^\s*import\s[^(]', (CH / f"{name}.js").read_text(encoding="utf-8"), re.M), name
    # the first-touch audio and the scenes (load() calls below the marker) are not preloaded
    assert {n for n, _ in links} == graph, (sorted(n for n, _ in links), sorted(graph))
    assert len(links) == len({n for n, _ in links})
    for name, _ in links:
        assert (CH / f"{name}.js").exists()

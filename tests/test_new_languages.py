"""The later languages (es, pt, tr, hi): registry, Telegram detection, texts (packs and server locale files), the AI's
language and its quality guard, the legal pages. Written over the registry: each language added to app/i18n.py is
checked here without editing this file."""
import json
import re
from pathlib import Path

import pytest

from app.i18n import LANGUAGES, normalize
from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures)
from tests.test_i18n import i18n, node
from tests.test_lang_registry import _with_lang

ROOT = Path(__file__).resolve().parent.parent
LATER = [c for c in LANGUAGES if c not in ("ka", "en", "ru")]
SCRIPT = {"hi": re.compile(r"[ऀ-ॿ]")}
OWN_LETTERS = {"es": "áéíóúñ¿¡", "pt": "ãõçáéíóúâêô", "tr": "çğışöüİ"}
PLACEHOLDER = re.compile(r"\{\w+\}")
TG_CODES = {"es": ["es", "es-419", "es_MX"], "pt": ["pt", "pt-br", "pt_BR", "pt-PT"], "tr": ["tr", "tr-TR"], "hi": ["hi", "hi-IN"]}
pytestmark = pytest.mark.skipif(not LATER, reason="no later language registered")


def pack(code: str) -> dict:
    return json.loads((ROOT / "static" / "lang" / f"{code}.json").read_text(encoding="utf-8"))


def locale(code: str) -> dict:
    return json.loads((ROOT / "app" / "locales" / f"{code}.json").read_text(encoding="utf-8"))


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from strings(v)


@pytest.mark.parametrize("code", LATER)
def test_registry_and_telegram_detection(code):
    assert all(normalize(c) == code for c in TG_CODES[code])
    # the app's first guess and the picker's highlight: Telegram's language_code, else English
    src = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    i, j = src.index("/* PICK_LANG"), src.index("/* /PICK_LANG */")
    r = node(src[i:j] + f"\nconsole.log(JSON.stringify({{ g: {json.dumps(TG_CODES[code])}.map(guessLang), "
                        f"p: {json.dumps(TG_CODES[code])}.map((c) => pickLang(null, null, null, c).lang), x: guessLang('de-DE') }}));")
    assert set(r["g"]) == {code} and set(r["p"]) == {code} and r["x"] == "en"
    assert f'{{ code: "{code}", name: "{LANGUAGES[code]}" }}' in src


@pytest.mark.parametrize("code", LATER)
def test_new_users_get_their_telegram_language(client, code):
    r = client.post("/api/auth/verify", headers=_with_lang(8100 + LATER.index(code), TG_CODES[code][-1])).json()
    assert r["user"]["lang"] == code and r["user"]["lang_chosen"] is False


@pytest.mark.parametrize("code", LATER)
def test_the_pack_has_every_text_with_its_placeholders(code):
    from scripts.lang_check import gaps
    assert not {k: v for k, v in gaps(code).items() if v}
    p, en = pack(code), i18n()["en"]
    from tests.test_i18n import CH, lang_blocks
    room_en = {**lang_blocks(CH / "stations.js", ("en",))["en"], **lang_blocks(CH / "stations.js", ("en",), "const TX2 = {")["en"]}
    bad = []
    for part, source in (("app", en), ("tx", room_en)):
        for k, v in p[part].items():
            if sorted(PLACEHOLDER.findall(str(v))) != sorted(PLACEHOLDER.findall(str(source.get(k, "")))):
                bad.append(f"{part}.{k}: placeholders")
            if str(source.get(k, "")).count("|") and not str(v).count("|"):
                bad.append(f"{part}.{k}: whisper lines (|) lost")
            if not str(v).strip():
                bad.append(f"{part}.{k}: empty")
    assert not bad, bad


@pytest.mark.parametrize("code", LATER)
def test_the_texts_are_really_translated(code):
    p = pack(code)
    texts = {**{f"app.{k}": v for k, v in p["app"].items()}, **{f"tx.{k}": v for k, v in p["tx"].items()}}
    from tests.test_i18n import CH, lang_blocks
    room = {**lang_blocks(CH / "stations.js", ("en",))["en"], **lang_blocks(CH / "stations.js", ("en",), "const TX2 = {")["en"]}
    en = {**{f"app.{k}": v for k, v in i18n()["en"].items()}, **{f"tx.{k}": v for k, v in room.items()}}
    if code in SCRIPT:   # another script: every sentence-like text is in it
        bad = [k for k, v in texts.items() if re.search(r"[A-Za-z]{4}", en.get(k, "xxxx")) and not SCRIPT[code].search(v)
               and not re.fullmatch(r"[\w\s$·()+×/{}.:-]*(Astro Room|Medea|D\d|Telegram|Groq|MB)?[\w\s$·()+×/{}.:-]*", v, re.A)]
        assert not bad, bad[:10]
    else:                # the same script as English: most texts differ, and the language's own letters show
        same = [k for k, v in texts.items() if k in en and v == en[k]]
        assert len(same) < 0.1 * len(en), same   # Tarot, Aura, Kundli, No…
        own = "".join(texts.values())
        assert sum(own.count(ch) for ch in OWN_LETTERS[code]) > 200


@pytest.mark.parametrize("code", LATER)
def test_server_tables_speak_the_language(code):
    from app.ai import fallbacks
    from app.astro_kb import context as KB
    from app.bot import handlers, scheduler
    from app.core import astro, sphere, tarot
    from app.i18n import pick
    from app.main import BUSY_TEXT
    from app.services import stars
    from datetime import date
    assert all(code in v for v in astro.SIGN_NAMES.values()) and all(code in v for v in tarot.CARD_NAMES.values())
    assert all(code in v for v in astro.MOON_PHASE_NAMES.values()) and code in tarot.REVERSED_LABEL
    for tbl in (handlers.WELCOME, handlers.OPEN_BTN, handlers.DELETE_ASK, handlers.PAY_DONE, handlers.PAY_SUPPORT,
                scheduler.HEADER, BUSY_TEXT, stars.TITLE, stars.DESCRIPTION, fallbacks.T, sphere.ANSWERS, sphere.ADVICE):
        assert code in tbl and pick(tbl, code) != tbl["en"]
    assert "{coins}" in handlers.PAY_DONE[code] and "{contact}" in handlers.PAY_SUPPORT[code]
    assert len(sphere.ADVICE[code]) == 12 and all(len(sphere.ANSWERS[code][t]) == 8 for t in ("yes", "wait", "no"))
    a = sphere.ask(code, None)
    assert a["answer"] in sphere.ANSWERS[code][a["tone"]] and a["how_to"] != sphere.ask("en", None)["how_to"]
    day = KB.day_correspondence(date(2026, 10, 26), code)
    assert day["planet_name"] != KB.day_correspondence(date(2026, 10, 26), "en")["planet_name"]
    assert day["tip"] != KB.day_correspondence(date(2026, 10, 26), "en")["tip"]
    assert astro.moon_phase(code)["name"] != astro.moon_phase("en")["name"]


@pytest.mark.parametrize("code", LATER)
def test_dreams_and_sphere_questions_are_understood_in_the_language(code):
    from app.astro_kb import context as KB, load
    from app.core import sphere
    stems = load("dreams")["symbols"]["water"]["stems"][code]
    assert [s for s, _ in KB.dream_symbols(f"… {stems[0]} …", code)][:1] == ["water"]
    for topic in ("love", "work", "money"):
        word = locale(code)["tables"]["sphere.TOPICS"][topic][0]
        assert sphere.topic_of(f"{word}?") == topic, (topic, word)


@pytest.mark.parametrize("code", LATER)
def test_every_prompt_asks_for_the_language(code):
    from app.ai import prompts as P
    from app.ai.prompts import LANG_NAMES, STYLE
    for build, args in ((P.energy_prompt, ("Leo", "Full Moon", "2026-01-01")), (P.numerology_prompt, (7,)),
                        (P.moon_ritual_prompt, ("Full Moon", 100, "2026-01-01")), (P.compat_prompt, ("Aries", "Leo", 80)),
                        (P.aura_prompt, ()), (P.coffee_prompt, ()), (P.dream_prompt, ("I dreamed of a river", None, "Full Moon")),
                        (P.advisor_prompt, ("profile", [], "hello")), (P.kundli_prompt, ("chart text",))):
        system = build(code, *args)[0]
        assert f"written in {LANG_NAMES[code]}" in system and f"Output language code: {code}" in system, build.__name__
        assert STYLE[code] in system


@pytest.mark.parametrize("code", LATER)
def test_the_quality_guard_protects_the_language(code):
    from app.ai import prompts as P, quality
    from app.ai.fallbacks import safe_payload
    from app.core import sphere
    assert code in quality.GUARDED
    for schema in (P.TarotAI, P.HoroscopeAI, P.KundliAI, P.DreamAI):
        assert quality.is_ok(safe_payload(schema, code).model_dump(), code), schema.__name__
    for tone in ("yes", "wait", "no"):
        for line in sphere.ANSWERS[code][tone]:
            assert quality.problems(line, code) == [], line
    english = "Today the stars send you calm and clear energy. Do not rush, listen to yourself and act in small steps. " * 2
    assert quality.problems(english, code)   # English instead of the language: rejected
    loop = " ".join([safe_payload(P.HoroscopeAI, code).model_dump()["advice"]] * 5)
    assert any("loop" in p or "repeated" in p for p in quality.problems(loop, code))


def test_latin_languages_need_their_own_letters_and_not_the_others():
    from app.ai import quality
    stripped = ("Hoy las estrellas te envian una energia tranquila y clara. No te apresures, escuchate y avanza a pasos "
                "pequenos. La luna te acompana en este camino y tu corazon sabe hacia donde ir esta noche.")
    assert any(p.startswith("no diacritics") for p in quality.problems(stripped, "es"))
    pt_for_es = ("Hoje as estrelas enviam a você uma energia calma e clara. Não se apresse, escute a si mesmo e avance "
                 "com passos pequenos. A lua acompanha você neste caminho.")
    assert any(p.startswith(("foreign letters", "looks like")) for p in quality.problems(pt_for_es, "es"))
    assert any(p.startswith("no diacritics") for p in quality.problems(
        "Bugun yildizlar sana sakin ve berrak bir enerji gonderiyor. Acele etme, kendini dinle ve kucuk adimlarla ilerle. "
        "Ay bu yolda seninle ve kalbin nereye gidecegini biliyor. Bu gece erken uyuma, pencereyi ac ve onu iceri al.", "tr"))
    assert quality.problems("Bugün yıldızlar sana sakin ve berrak bir enerji gönderiyor. Acele etme, kendini dinle.", "tr") == []
    assert quality.problems("आज तारे तुम्हें शांत और साफ़ ऊर्जा भेज रहे हैं। जल्दी मत करो, खुद को सुनो।", "hi") == []
    assert any(p.startswith("script share") for p in quality.problems("Aaj taare tumhe shaant urja bhej rahe hain, jaldi mat karo.", "hi"))


@pytest.mark.parametrize("code", LATER)
@pytest.mark.parametrize("which", ("privacy", "terms"))
def test_legal_pages_in_the_language(client, code, which):
    r = client.get(f"/{which}?lang={code}")
    assert r.status_code == 200 and f'<html lang="{code}">' in r.text
    L = locale(code)["legal"]
    assert L["names"][which] in r.text and L["notice"] in r.text and "machine" in locale(code)["_about"]
    assert f'href="?lang={code}"' in client.get(f"/{which}?lang=en").text          # every page links to it
    assert client.get(f"/{which}", headers={"accept-language": f"{TG_CODES[code][-1]},en;q=0.5"}).text.count(f'lang="{code}"')
    # the same sections and the same filled-in placeholders as English
    en = __import__("app.api.legal", fromlist=["T"]).T["en"]
    assert len(L[which]) == len(en[which])
    for (h1, b1), (h2, b2) in zip(L[which], en[which]):
        assert (h1 is None) == (h2 is None) and len(b1) == len(b2)
        assert sorted(PLACEHOLDER.findall(json.dumps(b1))) == sorted(PLACEHOLDER.findall(json.dumps(b2)))


@pytest.mark.parametrize("code", LATER)
def test_bot_menu_texts(code):
    from scripts.set_bot_texts import TEXTS, problems
    assert code in TEXTS and not problems()
    assert set(TEXTS[code]["commands"]) == set(TEXTS[""]["commands"])


def test_ai_lang_check_needs_groq_and_a_key_and_reports_each_practice(monkeypatch, tmp_path, capsys):
    """The owner's tool: refuses to call anything without AI_PROVIDER=groq and a key; with a stand-in model it runs one
    sample per practice per language and reports the guard's verdict (the real run needs the owner's key)."""
    import asyncio
    from scripts import ai_lang_check as C
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr("sys.argv", ["ai_lang_check"])
    assert C.main() == 2 and "Nothing was called" in capsys.readouterr().out

    from app.ai.fallbacks import safe_payload

    class Stand:
        async def complete_json(self, system, user, schema, **kw):
            from app.ai.provider import lang_of
            return safe_payload(schema, lang_of(system))

    monkeypatch.setattr("app.ai.provider.get_ai", lambda: Stand())
    monkeypatch.setattr(C, "OUT", tmp_path)
    assert asyncio.run(C.run(LATER, None)) == 0
    out = capsys.readouterr().out
    for code in LATER:
        assert f"=== {code} ===" in out
    assert out.count(" ok ") == 10 * len(LATER) and out.count("skipped (pass --photo)") == 2 * len(LATER)


def test_devanagari_fonts_are_ours_small_and_fetched_only_for_devanagari(client):
    """Hindi gets a Devanagari face that matches the room (Noto Serif for the oracle's voice, Noto Sans for the UI):
    our own subsets, small, behind unicode-range so the other languages never download them."""
    fonts = ROOT / "static" / "fonts"
    for name in ("noto-serif-devanagari.woff2", "noto-sans-devanagari.woff2"):
        f = fonts / name
        assert f.exists() and f.read_bytes()[:4] == b"wOF2" and f.stat().st_size < 100_000, name
        assert client.get(f"/static/fonts/{name}").status_code == 200
    assert "SIL Open Font License" in (fonts / "OFL.txt").read_text(encoding="utf-8")
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    assert app.count("unicode-range: U+0900-097F") == 2 and '"Noto Serif Devanagari", Georgia, serif;' in app
    assert "html:lang(hi) { font-synthesis: none; }" in app
    assert "unicode-range:U+0900-097F" in client.get("/privacy?lang=hi").text

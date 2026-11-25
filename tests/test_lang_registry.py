"""One language registry; English is the default and the fallback; a registered language is complete."""
from datetime import date

import pytest

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures)


def test_normalize_and_pick():
    from app.i18n import DEFAULT_LANG, LANGUAGES, normalize, pick
    assert DEFAULT_LANG == "en" and "en" in LANGUAGES
    assert [normalize(c) for c in ("ka", "ru-RU", "EN", "de", None, "", "pt_BR", "ka_GE")] == \
        ["ka", "ru", "en", "en", "en", "en", "pt" if "pt" in LANGUAGES else "en", "ka"]
    assert pick({"en": "a", "ka": "b"}, "ka") == "b"
    assert pick({"en": "a"}, "xx") == "a"            # a missing language: English
    assert pick({"ka": "b"}, "xx", "z") == "z"


def test_new_users_get_english_unless_telegram_says_otherwise(client):
    r = client.post("/api/auth/verify", headers=_with_lang(7001, "de")).json()
    assert r["user"]["lang"] == "en" and r["user"]["lang_chosen"] is False
    assert client.post("/api/auth/verify", headers=_with_lang(7002, "ru")).json()["user"]["lang"] == "ru"
    assert client.patch("/api/user/profile", headers=auth(7001), json={"lang": "xx"}).status_code == 422


def _with_lang(uid, code):
    import time
    from app.security import sign_init_data
    from tests.test_api import TOKEN
    fields = {"user": {"id": uid, "first_name": f"U{uid}", "language_code": code}, "auth_date": int(time.time())}
    return {"Authorization": f"tma {sign_init_data(fields, TOKEN)}"}


def test_every_ai_prompt_falls_back_to_english_for_an_unknown_language():
    from app.ai import prompts as P
    system, _ = P.energy_prompt("xx", "Leo", "Full Moon", "2026-01-01")
    assert "written in English" in system and "Output language code: xx" in system
    for build, args in ((P.numerology_prompt, (7,)), (P.moon_ritual_prompt, ("Full Moon", 100, "2026-01-01")),
                        (P.compat_prompt, ("Aries", "Leo", 80)), (P.aura_prompt, ()), (P.coffee_prompt, ()),
                        (P.dream_prompt, ("I dreamed of a river and a bridge", None, "Full Moon")),
                        (P.advisor_prompt, ("profile", [], "hello")), (P.kundli_prompt, ("chart text",))):
        assert "written in English" in build("xx", *args)[0], build.__name__


def test_content_helpers_answer_in_english_for_an_unknown_language():
    from app.astro_kb import context as KB
    from app.core import astro, sphere
    assert astro.moon_phase("xx")["name"] == astro.moon_phase("en")["name"]
    assert sphere.ask("xx", "will it work?")["answer"]
    assert KB.day_correspondence(date(2026, 10, 26), "xx")["planet_name"] == KB.day_correspondence(date(2026, 10, 26), "en")["planet_name"]


def test_bot_texts_fall_back_to_english():
    from app.bot.handlers import OPEN_BTN, WELCOME
    from app.i18n import pick
    assert pick(WELCOME, "xx") == WELCOME["en"] and pick(OPEN_BTN, "xx") == OPEN_BTN["en"]


def test_every_registered_language_is_complete():
    """Add a language to app/i18n.py (and LANGUAGES in app.html) only when scripts/lang_check.py finds nothing missing."""
    from app.i18n import LANGUAGES
    from scripts.lang_check import gaps
    for code in LANGUAGES:
        if code == "en":
            continue
        missing = {k: v[:3] for k, v in gaps(code).items() if v}
        assert not missing, (code, missing)


def test_the_frontend_registry_matches_the_server_registry():
    import re
    from pathlib import Path
    from app.i18n import LANGUAGES
    src = (Path(__file__).resolve().parent.parent / "frontend" / "app.html").read_text(encoding="utf-8")
    m = re.search(r"const LANGUAGES = \[(.*?)\];", src)
    pairs = re.findall(r'\{ code: "(\w+)", name: "([^"]+)"', m.group(1))
    assert dict(pairs) == LANGUAGES and [c for c, _ in pairs] == list(LANGUAGES)

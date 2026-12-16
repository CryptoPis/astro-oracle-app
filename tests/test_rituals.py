"""The Book of rituals (app/api/rituals.py, app/astro_kb/rituals.json): complete, symbolic only, free."""
import re

from app.astro_kb import load
from app.core.astro import MOON_PHASE_NAMES
from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, person  # noqa: F401

LANGS = ("ka", "en", "ru")


def test_every_phase_has_a_ritual_whose_parts_exist():
    kb = load("rituals")
    assert set(kb["phases"]) == set(MOON_PHASE_NAMES)
    for code, ph in kb["phases"].items():
        assert ph["candle"] in kb["candles"] and ph["herb"] in kb["herbs"] and ph["crystal"] in kb["crystals"], code
        for lang in LANGS:
            assert ph[lang]["title"] and ph[lang]["intent"] and len(ph[lang]["steps"]) == 3, (code, lang)
    for kind in ("herbs", "crystals", "candles"):
        for key, it in kb[kind].items():
            assert all(it[lang]["name"] and it[lang]["meaning"] for lang in LANGS), (kind, key)
    assert all(kb["note"][lang] for lang in LANGS)


def test_herbs_are_never_to_drink_or_eat():
    """ROOM_OBJECTS.md: herbs only symbolic (scent, candle, sachet), never to drink/ingest or as medicine."""
    text = str(load("rituals")["phases"]) + str(load("rituals")["herbs"])
    for bad in (r"\btea\b", r"\bdrink\b", r"\beat\b", r"\bbrew\b", r"\binfusion\b", r"\bswallow\b", "ჩაი", "დალიე", "чай", "выпей", "заварите"):
        assert not re.search(bad, text, re.I), bad


def test_the_endpoint(client):
    uid = person(0)
    b0 = balance(uid)
    r = client.get("/api/rituals", headers=auth(uid))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["ritual"]["phase"] == j["moon"]["code"] and len(j["ritual"]["steps"]) == 3
    assert j["ritual"]["candle"]["color"].startswith("#") and j["ritual"]["herb"]["name"] and j["ritual"]["crystal"]["name"]
    assert j["day"]["planet"] and j["day"]["color"].startswith("#") and j["day"]["tip"]
    assert len(j["herbs"]) >= 8 and len(j["crystals"]) >= 8 and len(j["candles"]) >= 7 and j["note"]
    assert balance(uid) == b0   # free


def test_works_without_a_birth_date(client):
    assert client.get("/api/rituals", headers=auth(person(0, birth=False))).status_code == 200

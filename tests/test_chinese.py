"""The Chinese horoscope (app/core/chinese.py, app/api/chinese.py): the spec's test dates (knowledge/claude/CHINESE_STATION.md)."""
from datetime import date

import pytest

from app.core import chinese as C
from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, person  # noqa: F401


@pytest.mark.parametrize("d,animal", [("2023-01-22", "rabbit"), ("2024-02-10", "dragon"), ("2025-01-29", "snake"),
                                      ("2026-02-17", "horse"), ("2024-02-09", "rabbit"), ("2023-01-21", "tiger"),
                                      ("2026-02-16", "snake"), ("1990-06-01", "horse"), ("2000-01-15", "rabbit")])
def test_the_year_starts_on_the_lunar_new_year(d, animal):
    assert C.of_date(date.fromisoformat(d))["animal"] == animal


def test_new_year_dates_from_the_library_table():
    assert [C.new_year(y).isoformat() for y in (2023, 2024, 2025, 2026, 2027)] == \
        ["2023-01-22", "2024-02-10", "2025-01-29", "2026-02-17", "2027-02-06"]


def test_stem_and_yin_yang():
    assert {k: C.year_facts(2026)[k] for k in ("animal", "element", "yin_yang")} == {"animal": "horse", "element": "fire", "yin_yang": "yang"}
    assert {k: C.year_facts(2027)[k] for k in ("animal", "element", "yin_yang")} == {"animal": "goat", "element": "fire", "yin_yang": "yin"}


def test_relations_and_percent():
    assert C.relation("rat", "dragon") == "trine" and C.relation("horse", "goat") == "harmony"
    assert C.relation("rat", "horse") == "clash" and C.relation("rat", "rat") == "neutral" and C.relation("rat", "tiger") == "neutral"
    assert C.year_outlook("horse", "horse") == "own" and C.year_outlook("rat", "horse") == "clash"
    assert {C.year_outlook(a, "horse") for a in ("tiger", "dog", "goat")} == {"support"}
    for a in C.ANIMALS:
        for b in C.ANIMALS:
            for e in ("wood", "fire", "earth", "metal", "water"):
                p = C.compat({"animal": a, "element": e}, {"animal": b, "element": "fire"})["percent"]
                assert 20 <= p <= 95


def test_the_station_endpoints(client):
    uid = person(0)
    b0 = balance(uid)
    r = client.get("/api/chinese", headers=auth(uid))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["year"]["animal"] == C.of_date(date.today())["animal"] and j["me"]["animal_name"] and j["reading"]["essence"]
    assert j["outlook"] in ("own", "clash", "support", "neutral")
    r = client.post("/api/chinese/compat", headers=auth(uid), json={"partner_birth_date": "1990-06-01"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["partner"]["animal"] == "horse" and 20 <= j["percent"] <= 95 and j["reading"]["summary"]
    assert balance(uid) == b0   # free


def test_needs_a_birth_date(client):
    uid = person(0, birth=False)
    assert client.get("/api/chinese", headers=auth(uid)).status_code == 409

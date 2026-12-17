"""Medea's letters (app/core/sky_events.py, app/api/letters.py): the week's sky events and the weekly letter."""
from datetime import date

import pytest

from app.core import sky_events as E
from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, person  # noqa: F401


@pytest.mark.parametrize("start,expect", [
    (date(2026, 12, 21), {"date": "2026-12-21", "kind": "ingress", "planet": "sun", "sign": "Capricorn"}),   # the solstice
    (date(2024, 3, 25), {"date": "2024-03-25", "kind": "moon", "code": "full_moon"}),
    (date(2024, 4, 1), {"date": "2024-04-01", "kind": "retro", "planet": "mercury"}),
    (date(2025, 3, 10), {"date": "2025-03-15", "kind": "retro", "planet": "mercury"}),
    (date(2024, 4, 22), {"date": "2024-04-25", "kind": "direct", "planet": "mercury"}),
])
def test_known_sky_events(start, expect):
    assert expect in E.events(start)


def test_every_week_has_one_or_two_moon_phases_in_order():
    for m in range(1, 13):
        ev = E.events(date(2026, m, 5))
        assert 1 <= sum(e["kind"] == "moon" for e in ev) <= 2
        assert [e["date"] for e in ev] == sorted(e["date"] for e in ev)
        assert all(date(2026, m, 5).isoformat() <= e["date"] < date(2026, m, 12).isoformat() for e in ev)


def test_week_start_is_monday():
    assert E.week_start(date(2026, 12, 17)) == date(2026, 12, 14) and E.week_start(date(2026, 12, 14)) == date(2026, 12, 14)


def test_the_endpoint(client):
    uid = person(0)
    b0 = balance(uid)
    r = client.get("/api/letters", headers=auth(uid))
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["letter"]["body"] and j["letter"]["sign_off"] and j["sign"]["emoji"]
    assert j["events"] and all(e["text"] and e["icon"] for e in j["events"])
    assert "startapp=ref_" in j["invite"]
    assert balance(uid) == b0   # free


def test_works_without_a_birth_date(client):
    r = client.get("/api/letters", headers=auth(person(0, birth=False)))
    assert r.status_code == 200 and r.json()["sign"] is None

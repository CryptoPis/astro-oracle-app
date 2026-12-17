"""Medea's New Year chest (app/api/newyear.py, app/core/newyear.py): the season, the sky of the year, the yearly
horoscope, the personal year, the twelve cards, the sealed wish, the gift, the doubled invite and the Chinese year."""
import asyncio
from datetime import date, datetime, timezone

import pytest

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, ledger, person, sql  # noqa: F401


def on(monkeypatch, y: int, m: int, d: int, h: int = 12) -> None:
    """Moves the server's clock (the person has no timezone yet: UTC)."""
    from app.services import economy
    monkeypatch.setattr(economy, "_now_utc", lambda: datetime(y, m, d, h, tzinfo=timezone.utc))


def test_the_season_dates():
    from app.core.newyear import season
    assert season(date(2026, 12, 19))["on"] is False and season(date(2026, 12, 20))["on"] is True
    assert season(date(2027, 1, 14))["on"] is True and season(date(2027, 1, 15))["on"] is False
    s = season(date(2026, 12, 31))
    assert s["year"] == 2027 and s["before"] and s["opens"] == "2027-01-01"
    assert season(date(2027, 1, 1))["year"] == 2027 and not season(date(2027, 1, 1))["before"]


def test_the_sky_of_2027_is_computed():
    """Known facts of 2027 (astronomy-engine): the annular eclipse of 6 Feb in Aquarius, the long total eclipse of 2 Aug
    in Leo, Jupiter into Virgo in late July; Saturn in Aries on 1 January."""
    from app.core.newyear import sky_lines, where_at_start, year_sky
    sky = year_sky(2027)
    assert len(sky) == 12
    ecl = {(e["date"], e["type"], e["sign"]) for m in sky for e in m if e["kind"] == "eclipse"}
    assert ("2027-02-06", "annular", "Aquarius") in ecl and ("2027-08-02", "total", "Leo") in ecl
    assert any(e["kind"] == "ingress" and e["planet"] == "jupiter" and e["sign"] == "Virgo" for e in sky[6])
    assert where_at_start(2027)["saturn"] == "Aries"
    assert len(sky_lines(2027)) == 13


def test_state_before_the_season(client, monkeypatch):
    on(monkeypatch, 2026, 12, 17)
    uid = person(0)
    s = client.get("/api/newyear", headers=auth(uid)).json()
    assert s["year"] == 2027 and s["season"]["on"] is False
    assert s["me"]["sign"] == "Leo" and s["me"]["personal_year"] == 7   # 15 Aug 2027: 1+5+0+8+2+0+2+7 = 25 -> 7
    assert s["chinese_year"]["animal"] == "goat" and s["chinese_year"]["element"] == "fire" and s["chinese_year"]["starts"] == "2027-02-06"
    assert s["gift"]["available"] is False and s["wish"]["can_write"] is False
    assert client.post("/api/newyear/gift", headers=auth(uid)).json()["detail"]["code"] == "ny_season_over"
    assert client.put("/api/newyear/wish", headers=auth(uid), json={"wish": "x"}).json()["detail"]["code"] == "ny_wish_closed"


def test_the_gift_once_a_year(client, monkeypatch):
    on(monkeypatch, 2026, 12, 24)
    uid = person(0)
    r = client.post("/api/newyear/gift", headers=auth(uid))
    assert r.status_code == 200 and r.json()["coins_earned"] == 100 and balance(uid) == 100
    assert client.post("/api/newyear/gift", headers=auth(uid)).json()["detail"]["code"] == "already_claimed"
    on(monkeypatch, 2027, 1, 10)   # the same season, now in January: still the 2027 gift
    assert client.post("/api/newyear/gift", headers=auth(uid)).json()["detail"]["code"] == "already_claimed"
    assert client.get("/api/newyear", headers=auth(uid)).json()["gift"] == {"amount": 100, "claimed": True, "available": False}
    assert ledger(uid, "newyear%") == [(100, "newyear_gift")]


def test_the_wish_is_sealed_then_opened(client, monkeypatch):
    on(monkeypatch, 2026, 12, 28)
    uid, other = person(0, birth=False), person(0, birth=False)
    w = client.put("/api/newyear/wish", headers=auth(uid), json={"wish": "  a  trip   to the sea "}).json()
    assert w["text"] == "a trip to the sea" and w["sealed"] and not w["opened"] and w["can_write"]
    w = client.put("/api/newyear/wish", headers=auth(uid), json={"wish": "a trip to the mountains"}).json()   # rewritten
    assert w["text"] == "a trip to the mountains"
    assert client.put("/api/newyear/wish", headers=auth(uid), json={"wish": "   "}).status_code == 422
    assert client.put("/api/newyear/wish", headers=auth(uid), json={"wish": "x" * 201}).status_code == 422
    assert client.get("/api/newyear", headers=auth(other)).json()["wish"]["text"] is None   # private
    assert sql("SELECT count(*) FROM newyear_wishes WHERE user_id = :u", u=uid) == [(1,)]
    on(monkeypatch, 2027, 1, 1, 0)
    w = client.get("/api/newyear", headers=auth(uid)).json()["wish"]
    assert w["opened"] and not w["sealed"] and w["text"] == "a trip to the mountains" and w["blessing"] and not w["can_write"]
    assert client.put("/api/newyear/wish", headers=auth(uid), json={"wish": "late"}).json()["detail"]["code"] == "ny_wish_closed"
    assert sql("SELECT opened_at IS NOT NULL FROM newyear_wishes WHERE user_id = :u", u=uid) in ([(1,)], [(True,)])


def test_the_yearly_horoscope_month_by_month(client, monkeypatch):
    on(monkeypatch, 2026, 12, 21)
    uid = person(0, birth=False)
    assert client.get("/api/newyear/horoscope", headers=auth(uid)).json()["detail"]["code"] == "needs_birth_date"
    r = client.get("/api/newyear/horoscope?sign=leo", headers=auth(uid))
    assert r.status_code == 200, r.text
    h = r.json()
    assert h["sign"] == "Leo" and h["year"] == 2027 and len(h["months"]) == 12 and h["overview"]
    aug = h["months"][7]
    assert aug["month"] == 8 and aug["text"] and any(e["kind"] == "eclipse" and e["sign"] == "Leo" for e in aug["events"])
    assert balance(uid) == 0   # free
    assert client.get("/api/newyear/horoscope?sign=Nope", headers=auth(uid)).json()["detail"]["code"] == "bad_sign"


def test_the_personal_year_number(client, monkeypatch):
    from app.core import astro
    on(monkeypatch, 2026, 12, 21)
    uid = person(0)
    r = client.get("/api/newyear/number", headers=auth(uid)).json()
    assert r["year"] == 2027 and r["personal_year"] == astro.personal_year_number(date(1990, 8, 15), 2027) and r["reading"]["theme"]
    assert client.get("/api/newyear/number", headers=auth(person(0, birth=False))).json()["detail"]["code"] == "needs_birth_date"


def test_twelve_cards_free_in_the_season_and_drawn_once(client, monkeypatch):
    on(monkeypatch, 2026, 12, 22)
    uid = person(0)
    assert client.get("/api/newyear/tarot", headers=auth(uid)).json() == {"reading": None, "price": 30, "free": True}
    r = client.post("/api/newyear/tarot", headers=auth(uid))
    assert r.status_code == 200, r.text
    t = r.json()
    assert len(t["cards"]) == 12 and [c["month"] for c in t["cards"]] == list(range(1, 13))
    assert len({c["id"] for c in t["cards"]}) == 12 and t["synthesis"] and balance(uid) == 0
    again = client.post("/api/newyear/tarot", headers=auth(uid)).json()   # the same cards all year, never a second draw
    assert [c["id"] for c in again["cards"]] == [c["id"] for c in t["cards"]] and again["charge"] is None
    assert client.get("/api/newyear", headers=auth(uid)).json()["tarot"]["done"] is True


def test_twelve_cards_cost_coins_after_the_season(client, monkeypatch):
    on(monkeypatch, 2027, 2, 1)
    poor, rich = person(10), person(100)
    assert client.post("/api/newyear/tarot", headers=auth(poor)).status_code == 402
    r = client.post("/api/newyear/tarot", headers=auth(rich))
    assert r.status_code == 200 and r.json()["charge"]["charged"] == 30 and balance(rich) == 70


def test_the_invite_pays_double_in_the_season(client, monkeypatch, real_season):
    on(monkeypatch, 2026, 12, 30)
    inviter = person(0)
    assert client.get("/api/user/wallet", headers=auth(inviter)).json()["earn"]["invite"]["reward"] == 100
    friend = person(0, start_param=f"ref_{inviter}")
    assert client.get("/api/moon/ritual", headers=auth(friend)).status_code == 200
    assert balance(inviter) == 100 and balance(friend) == 100
    assert client.get("/api/newyear", headers=auth(inviter)).json()["invite"]["boosted"] is True


def test_the_chinese_station_shows_the_coming_year(client, monkeypatch):
    on(monkeypatch, 2026, 12, 20)
    uid = person(0)   # 1990: the Metal Horse
    r = client.get("/api/chinese", headers=auth(uid)).json()
    assert r["year"]["animal"] == "horse" and r["next"]["year"]["animal"] == "goat"
    assert r["next"]["year"]["element"] == "fire" and r["next"]["outlook"] == "support" and r["next"]["reading"]["year"]
    on(monkeypatch, 2026, 9, 1)
    assert "next" not in client.get("/api/chinese", headers=auth(uid)).json()


def test_deleting_the_person_deletes_their_new_year_wish(client, monkeypatch):
    from app.db import SessionLocal
    from app.services import erasure
    on(monkeypatch, 2026, 12, 28)
    uid = person(0, birth=False)
    client.put("/api/newyear/wish", headers=auth(uid), json={"wish": "secret"})

    async def go():
        async with SessionLocal() as s:
            res = await erasure.delete_personal_data(s, uid)
            await s.commit()
            return res
    assert asyncio.run(go())["removed"]["newyear_wishes"] == 1
    assert sql("SELECT count(*) FROM newyear_wishes WHERE wish = 'secret'") == [(0,)]

"""Launch readiness: where new people come from (startapp=src_<tag>), active users and rough D1/D7 return in /stats,
and the morning warm-up only for the (sign, language) pairs someone has (the free AI quota is small)."""
import asyncio

import pytest

from tests.test_api import auth, client, fund, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, person, sql  # noqa: F401


@pytest.mark.parametrize("param, expected", [
    ("src_tiktok", "tiktok"), ("src_IG", "ig"), ("src_fb-ads_1", "fb-ads_1"), ("src_", None), ("src_" + "a" * 25, None),
    ("src_ти", None), ("src_a b", None), ("ref_12", None), ("c_" + "A" * 22, None), (None, None), ("", None)])
def test_parse_source(param, expected):
    from app.services.users import parse_source
    assert parse_source(param) == expected


def _source(uid: int):
    return sql("SELECT source FROM users WHERE telegram_id=:u", u=uid)[0][0]


def test_source_is_stored_once_for_a_new_person(client):
    uid = person(0, start_param="src_tiktok")
    assert _source(uid) == "tiktok"
    # opening again later from another campaign never rewrites the first touch
    assert client.post("/api/auth/verify", headers=auth(uid, start_param="src_ig")).status_code == 200
    assert _source(uid) == "tiktok"


def test_invited_and_direct_people(client):
    inviter = person(0)
    friend = person(0, start_param=f"ref_{inviter}")
    assert _source(friend) == "ref"
    assert _source(person(0)) is None


def test_stats_show_active_sources_and_return(client):
    from app.db import SessionLocal
    from app.services import report
    a = person(0, start_param="src_tiktok")
    b = person(0)
    # b joined 10 days ago and came back 8 days later; a joined just now
    sql("UPDATE users SET created_at = datetime('now', '-10 days'), last_seen_at = datetime('now', '-2 days') "
        "WHERE telegram_id = :u", u=b)

    async def build():
        async with SessionLocal() as s:
            return await report.build(s)
    data = asyncio.run(build())
    assert data["active_24h"] >= 1 and data["active_7d"] >= 2
    assert data["sources_7d"].get("tiktok", 0) >= 1
    assert data["retention"]["d7"]["cohort"] >= 1 and data["retention"]["d7"]["back"] >= 1
    text = report.format_text(data)
    assert "Active:" in text and "New by source (7d)" in text and "tiktok" in text
    assert a != b


def test_stats_text_tolerates_an_old_report_shape():
    from app.services import report
    text = report.format_text({"ai": {}, "langs": {}, "spent": {"24h": {}, "7d": {}}, "users": 0,
                               "coins_in_circulation": 0, "new_24h": 0, "new_7d": 0})
    assert "Active: 0 in 24h" in text and "New by source (7d): -" in text


def test_warm_up_only_for_pairs_in_use(client, monkeypatch):
    from app.bot import scheduler
    from app.db import SessionLocal
    sql("UPDATE users SET birth_date = NULL")           # a clean slate for this count
    uid = person(0)                                      # born 1990-08-15: Leo
    sql("UPDATE users SET lang = 'ka' WHERE telegram_id = :u", u=uid)
    calls = []

    async def fake(kind):
        async def f(session, sign, *a):
            calls.append((kind, sign, a[-2] if kind == "horo" else a[0]))
            return ({}, False) if kind == "horo" else {}
        return f
    monkeypatch.setattr(scheduler.content, "get_horoscope", asyncio.run(fake("horo")))
    monkeypatch.setattr(scheduler.content, "get_daily_energy", asyncio.run(fake("energy")))

    async def run():
        async with SessionLocal() as s:
            pairs = await scheduler._pairs_in_use(s)
            await scheduler.warm_cache(s, pairs, None)
            return pairs
    pairs = asyncio.run(run())
    assert pairs == {("Leo", "ka")}
    assert sorted(calls) == [("energy", "Leo", "ka"), ("horo", "Leo", "ka")]

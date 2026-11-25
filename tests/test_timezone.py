"""Per-person days: the server's "today" follows the timezone the app reports; chest farming through timezone changes
is blocked (20 hours between chests, a timezone changes once a week)."""
from datetime import date, datetime, timedelta, timezone

import pytest

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures)
from tests.test_economy import balance, person, sql, _keep_client  # noqa: F401


def at(monkeypatch, y, mo, d, h, mi=0):
    """Moves the economy's clock to a UTC instant."""
    from app.services import economy
    monkeypatch.setattr(economy, "_now_utc", lambda: datetime(y, mo, d, h, mi, tzinfo=timezone.utc))


def day_in(tz):
    from app.services import economy
    economy.use_timezone(tz)
    try:
        return economy.today_utc()
    finally:
        economy.use_timezone(None)


def test_valid_timezone_never_raises():
    from app.services.economy import valid_timezone
    assert valid_timezone("Asia/Tbilisi") == "Asia/Tbilisi" and valid_timezone("UTC") == "UTC"
    for bad in (None, "", "Mars/Olympus", "../etc/passwd", "A" * 80, "Europe/Paris; DROP", "\x00", "Asia/Tbilisi\n", "   "):
        assert valid_timezone(bad) is None, bad


def test_new_york_and_tokyo_have_different_days(monkeypatch):
    at(monkeypatch, 2026, 3, 10, 23, 30)      # 23:30 UTC
    assert day_in(None) == date(2026, 3, 10)
    assert day_in("America/New_York") == date(2026, 3, 10)   # 19:30 (EDT since Mar 8)
    assert day_in("Asia/Tokyo") == date(2026, 3, 11)         # 08:30 next morning
    assert day_in("Pacific/Kiritimati") == date(2026, 3, 11) and day_in("Pacific/Pago_Pago") == date(2026, 3, 10)
    assert day_in("Mars/Olympus") == date(2026, 3, 10)       # unknown: UTC


def test_the_day_changes_at_local_midnight_across_dst(monkeypatch):
    # New York springs forward on 2026-03-08 (EST -5 -> EDT -4) and falls back on 2026-11-01
    at(monkeypatch, 2026, 3, 8, 4, 59); assert day_in("America/New_York") == date(2026, 3, 7)    # 23:59 EST
    at(monkeypatch, 2026, 3, 8, 5, 1);  assert day_in("America/New_York") == date(2026, 3, 8)    # 00:01 EST
    at(monkeypatch, 2026, 3, 9, 3, 59); assert day_in("America/New_York") == date(2026, 3, 8)    # 23:59 EDT
    at(monkeypatch, 2026, 3, 9, 4, 1);  assert day_in("America/New_York") == date(2026, 3, 9)    # 00:01 EDT
    at(monkeypatch, 2026, 11, 2, 4, 59); assert day_in("America/New_York") == date(2026, 11, 1)  # 23:59 EST
    at(monkeypatch, 2026, 11, 2, 5, 1);  assert day_in("America/New_York") == date(2026, 11, 2)  # 00:01 EST
    # the same 24 local hours around a change are 23 or 25 real hours, never a skipped or doubled date
    at(monkeypatch, 2026, 11, 1, 5, 30); assert day_in("America/New_York") == date(2026, 11, 1)   # 01:30 EDT
    at(monkeypatch, 2026, 11, 1, 6, 30); assert day_in("America/New_York") == date(2026, 11, 1)   # 01:30 EST (again)


def header(uid, tz):
    return {**auth(uid), "X-Timezone": tz}


def test_the_api_follows_the_reported_timezone(client):
    east, west = 7101, 7102
    a = client.get("/api/daily/energy", headers=header(east, "Pacific/Kiritimati")).json()["date"]   # UTC+14
    b = client.get("/api/daily/energy", headers=header(west, "Pacific/Pago_Pago")).json()["date"]    # UTC-11
    assert date.fromisoformat(a) - date.fromisoformat(b) in (timedelta(days=1), timedelta(days=2))
    assert client.get("/api/user/profile", headers=header(east, "Pacific/Kiritimati")).json()["user"]["timezone"] == "Pacific/Kiritimati"
    # no header: UTC; garbage: ignored, never an error
    assert client.get("/api/daily/energy", headers=auth(7103)).json()["date"] == datetime.now(timezone.utc).date().isoformat()
    r = client.get("/api/user/profile", headers=header(7104, "Not/AZone"))
    assert r.status_code == 200 and r.json()["user"]["timezone"] is None


def test_timezone_change_is_limited_to_once_a_week(client, monkeypatch):
    uid = 7110
    tz = lambda name: client.get("/api/user/profile", headers=header(uid, name)).json()["user"]["timezone"]
    assert tz("America/New_York") == "America/New_York"          # the first report is taken
    assert tz("Asia/Tokyo") == "Asia/Tokyo"                      # one change is allowed...
    assert tz("Pacific/Kiritimati") == "Asia/Tokyo"              # ...then it is locked,
    assert tz("Europe/Paris") == "Asia/Tokyo"
    from app.services import economy
    real = economy._now_utc()
    monkeypatch.setattr(economy, "_now_utc", lambda: real + timedelta(days=7, minutes=1))
    assert tz("Europe/Paris") == "Europe/Paris"                  # after a week it can change again


def test_changing_timezone_does_not_open_the_chest_again(client, monkeypatch):
    from app.services import economy
    uid = person(0)
    r = client.post("/api/user/daily-reward", headers=header(uid, "America/New_York"))
    assert r.status_code == 200
    first = balance(uid)
    # a new calendar day somewhere else, but only moments later: the 20-hour gap (and the weekly limit) hold
    assert client.post("/api/user/daily-reward", headers=header(uid, "Pacific/Kiritimati")).status_code == 409
    assert client.post("/api/user/daily-reward", headers=header(uid, "Pacific/Pago_Pago")).status_code == 409
    assert client.get("/api/user/profile", headers=auth(uid)).json()["user"]["daily_reward_available"] is False
    assert balance(uid) == first
    # 21 hours later, in a timezone whose calendar has turned: it opens
    real = economy._now_utc()
    monkeypatch.setattr(economy, "_now_utc", lambda: real + timedelta(hours=21))
    assert client.post("/api/user/daily-reward", headers=header(uid, "Pacific/Kiritimati")).status_code == 200


def test_the_gap_applies_inside_one_timezone_too(client, monkeypatch):
    """Midnight passes 10 minutes after a late chest: the new date alone does not open it (20 hours)."""
    uid = person(0)
    tz = "Asia/Tbilisi"
    start = datetime(2026, 5, 5, 19, 50, tzinfo=timezone.utc)      # 23:50 in Tbilisi
    from app.services import economy
    monkeypatch.setattr(economy, "_now_utc", lambda: start)
    assert client.post("/api/user/daily-reward", headers=header(uid, tz)).status_code == 200
    monkeypatch.setattr(economy, "_now_utc", lambda: start + timedelta(minutes=20))                   # 00:10 next day
    assert client.post("/api/user/daily-reward", headers=header(uid, tz)).status_code == 409
    monkeypatch.setattr(economy, "_now_utc", lambda: start + timedelta(hours=20, minutes=1))          # 19:51 next day
    assert client.post("/api/user/daily-reward", headers=header(uid, tz)).status_code == 200


def test_existing_users_without_a_timestamp_are_not_locked(client):
    """Rows from before this change have last_daily_claim_at NULL: only the date rule applies to them."""
    from sqlalchemy import update
    from app.models import User
    from tests.test_api import _db
    uid = person(0)
    yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)

    async def fn(s):
        await s.execute(update(User).where(User.telegram_id == uid).values(last_daily_claim=yesterday, last_daily_claim_at=None))
    _db(fn)
    assert client.post("/api/user/daily-reward", headers=auth(uid)).status_code == 200

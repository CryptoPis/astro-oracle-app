"""The paid economy (docs/ECONOMY_PROPOSAL.md): prices, free daily uses, charge only after success, earning."""
import asyncio
import threading
from datetime import timedelta

import pytest
from sqlalchemy import text

from tests.test_api import _png, auth, client, fund, offline_geocoding  # noqa: F401  (fixtures + helpers)


def sql(q: str, **kw):
    from app.db import engine

    async def run():
        async with engine.begin() as conn:
            res = await conn.execute(text(q), kw)
            return res.fetchall() if q.lstrip().upper().startswith("SELECT") else None
    return asyncio.run(run())


def balance(uid: int) -> int:
    return sql("SELECT astro_coins FROM users WHERE telegram_id=:u", u=uid)[0][0]


def ledger(uid: int, like: str = "%") -> list[tuple[int, str]]:
    return [tuple(r) for r in sql("SELECT amount, reason FROM coin_transactions WHERE user_id=:u AND reason LIKE :l "
                                  "ORDER BY id", u=uid, l=like)]


_next = [9000]


def person(coins: int = 500, birth: bool = True, **verify) -> int:
    """A fresh user with a birth date (and time and city), `coins` on the balance."""
    _next[0] += 1
    uid = _next[0]
    assert client_ref[0].post("/api/auth/verify", headers=auth(uid, **verify)).status_code == 200
    if birth:
        client_ref[0].patch("/api/user/profile", headers=auth(uid),
                            json={"birth_date": "1990-08-15", "birth_time": "08:00", "birth_city": "Tbilisi"})
    fund(uid, coins)
    return uid


client_ref = [None]


@pytest.fixture(autouse=True)
def _keep_client(client):
    client_ref[0] = client
    yield


class Boom:
    async def complete_json(self, *a, **k):
        from app.ai.provider import AIError
        raise AIError("down")


# each priced station: (item, method, path, body or None, photo kind or None)
STATIONS = [
    ("dream", "POST", "/api/dreams/analyze", {"text": "I was flying over a silver river"}, None),
    ("tarot_single", "POST", "/api/tarot/draw", {"spread": "single", "question": "Now?"}, None),
    ("tarot_three", "POST", "/api/tarot/draw", {"spread": "three"}, None),
    ("numerology", "GET", "/api/numerology", None, None),
    ("compat", "POST", "/api/compatibility", {"partner_birth_date": "1992-03-25"}, None),
    ("kundli", "GET", "/api/kundli", None, None),
    ("horoscope_week", "GET", "/api/horoscope?period=week", None, None),
    ("horoscope_month", "GET", "/api/horoscope?period=month", None, None),
    ("aura", "POST", "/api/vision/aura", None, "aura"),
    ("coffee", "POST", "/api/vision/coffee", None, "coffee"),
]


def call(client, uid, method, path, body=None, photo=None):
    if photo:
        return client.post(path, headers=auth(uid), data={"source": "live", "liveness": "ok"}, files={"file": ("p.png", _png(), "image/png")})
    return client.request(method, path, headers=auth(uid), json=body)


@pytest.mark.parametrize("item,method,path,body,photo", STATIONS)
def test_priced_station_charges_once_after_success(client, item, method, path, body, photo):
    from app.services.economy import PRICES
    uid = person(500)
    r = call(client, uid, method, path, body, photo)
    assert r.status_code == 200, r.text
    ch = r.json()["charge"]
    assert ch["charged"] == PRICES[item] and ch["balance"] == 500 - PRICES[item] and not ch["free"]
    assert balance(uid) == 500 - PRICES[item]
    assert ledger(uid, "spend_%") == [(-PRICES[item], f"spend_{item}")]
    assert not ledger(uid, "mine_%")   # stations never pay coins any more


@pytest.mark.parametrize("item,method,path,body,photo", STATIONS)
def test_ai_error_charges_nothing(client, monkeypatch, item, method, path, body, photo):
    from app.ai import provider
    from app.services import content
    uid = person(500)
    monkeypatch.setattr(provider, "_provider", Boom())

    async def nothing_cached(*a, **k):
        return False
    monkeypatch.setattr(content, "is_cached", nothing_cached)
    # the shared AI cache would answer without the AI; a different language misses it
    client.patch("/api/user/profile", headers=auth(uid), json={"lang": "ru"})
    sql("DELETE FROM ai_cache")
    r = call(client, uid, method, path, body, photo)
    if item.startswith("horoscope"):   # the personal text failed: the shared sign text (if it can be made), no charge
        assert r.status_code == 503 or (r.json()["personal"] is False and r.json()["charge"] is None), r.text
    else:
        assert r.status_code == 503 and r.json()["detail"]["code"] == "ai_unavailable", r.text
    assert balance(uid) == 500 and not ledger(uid, "spend_%")


def test_refused_photo_costs_nothing_and_paid_photo_does(client, monkeypatch):
    from app.ai import provider

    class NotACup:
        async def complete_json(self, system, user, schema, **k):
            return schema.model_validate({"image_ok": False})
    uid = person(100)
    monkeypatch.setattr(provider, "_provider", NotACup())
    r = client.post("/api/vision/coffee", headers=auth(uid), files={"file": ("dog.png", _png(), "image/png")})
    assert r.status_code == 422 and balance(uid) == 100 and not ledger(uid, "spend_%")


def test_not_enough_coins_is_402_before_any_ai_call(client, monkeypatch):
    from app.ai import provider
    calls = []

    class Spy:
        async def complete_json(self, *a, **k):
            calls.append(1)
            raise AssertionError("the AI must not be asked")
    uid = person(7)
    monkeypatch.setattr(provider, "_provider", Spy())
    r = client.post("/api/dreams/analyze", headers=auth(uid), json={"text": "A long dream about doors"})
    assert r.status_code == 402
    d = r.json()["detail"]
    assert d == {**d, "code": "not_enough_coins", "item": "dream", "price": 20, "balance": 7, "missing": 13}
    assert not calls and balance(uid) == 7


def test_double_tap_is_charged_once(client, monkeypatch):
    """Two taps at once on the same reading: one is made and paid, the other is told it is in progress."""
    from app.ai import provider
    real = provider.get_ai()

    class Slow:
        async def complete_json(self, *a, **k):
            await asyncio.sleep(.4)
            return await real.complete_json(*a, **k)
    uid = person(100)
    monkeypatch.setattr(provider, "_provider", Slow())
    out = []

    def tap():
        out.append(client.post("/api/dreams/analyze", headers=auth(uid), json={"text": "Twice the same dream, quickly"}))
    ts = [threading.Thread(target=tap) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(r.status_code for r in out) == [200, 409]
    assert next(r for r in out if r.status_code == 409).json()["detail"]["code"] == "in_progress"
    assert balance(uid) == 80 and len(ledger(uid, "spend_%")) == 1


def test_free_daily_uses_and_the_reset(client, monkeypatch):
    from app.services import economy
    uid = person(100)
    ask = lambda: client.post("/api/sphere", headers=auth(uid), json={"question": "Yes?"}).json()["charge"]
    a, b = ask(), ask()
    assert (a["free"], a["charged"], a["free_left"]) == (True, 0, 0) and (b["free"], b["charged"]) == (False, 5)
    adv = lambda: client.post("/api/advisor", headers=auth(uid), json={"message": "What awaits me?"}).json()["charge"]
    c, d = adv(), adv()
    assert c["free"] and c["charged"] == 0 and d["charged"] == 10
    assert balance(uid) == 85
    w = client.get("/api/user/wallet", headers=auth(uid)).json()
    assert w["free_left"] == {"sphere": 0, "advisor": 0}
    tomorrow = economy.today_utc() + timedelta(days=1)
    monkeypatch.setattr(economy, "today_utc", lambda: tomorrow)   # a new UTC day: the free uses are back
    assert ask()["free"] and adv()["free"] and balance(uid) == 85


def test_free_use_returns_when_the_ai_fails(client, monkeypatch):
    from app.ai import provider
    uid = person(0)
    monkeypatch.setattr(provider, "_provider", Boom())
    assert client.post("/api/advisor", headers=auth(uid), json={"message": "What awaits me?"}).status_code == 503
    monkeypatch.undo()
    r = client.post("/api/advisor", headers=auth(uid), json={"message": "What awaits me?"})
    assert r.status_code == 200 and r.json()["charge"]["free"]   # the failed one did not use today's free question


def test_always_free_readings(client):
    uid = person(0)
    for path in ("/api/horoscope?period=day", "/api/moon/ritual"):
        r = client.get(path, headers=auth(uid))
        assert r.status_code == 200 and r.json()["charge"]["charged"] == 0, path
    r = client.post("/api/tarot/draw", headers=auth(uid), json={"spread": "daily"})
    assert r.status_code == 200 and r.json()["charge"]["charged"] == 0
    assert client.get("/api/horoscope?period=week&sign=pisces", headers=auth(uid)).json()["charge"] is None
    assert balance(uid) == 0


def test_reopening_a_paid_reading_is_free(client):
    uid = person(500)
    for path in ("/api/numerology", "/api/kundli", "/api/horoscope?period=week", "/api/horoscope?period=month"):
        first = client.get(path, headers=auth(uid)).json()["charge"]
        again = client.get(path, headers=auth(uid)).json()["charge"]
        assert first["charged"] > 0 and again["charged"] == 0 and again["owned"], path
    w = client.get("/api/user/wallet", headers=auth(uid)).json()
    assert all(w["owned"].values())
    assert balance(uid) == 500 - 20 - 60 - 10 - 20


def test_welcome_bonus_once(client):
    _next[0] += 1
    uid = _next[0]
    assert client.post("/api/auth/verify", headers=auth(uid)).json()["user"]["coins"] == 100
    assert client.post("/api/auth/verify", headers=auth(uid)).json()["user"]["coins"] == 100
    assert ledger(uid) == [(100, "welcome")]


def test_chest_and_streak_bonuses(client, monkeypatch):
    from app.services import economy
    uid = person(0)
    monkeypatch.setattr(economy, "chest_roll", lambda: 12)
    start, now0 = economy.today_utc(), economy.utcnow()
    got = {}
    for i in range(7):
        monkeypatch.setattr(economy, "today_utc", lambda d=start + timedelta(days=i): d)
        monkeypatch.setattr(economy, "utcnow", lambda d=now0 + timedelta(days=i): d)
        got[i + 1] = client.post("/api/user/daily-reward", headers=auth(uid)).json()["reward"]
        assert client.post("/api/user/daily-reward", headers=auth(uid)).status_code == 409   # once a day
    assert [got[d]["coins_earned"] for d in range(1, 8)] == [12, 12, 22, 12, 12, 12, 37]
    assert got[3]["streak_bonus"] == 10 and got[7]["streak_bonus"] == 25
    sql("UPDATE users SET streak=29 WHERE telegram_id=:u", u=uid)
    monkeypatch.setattr(economy, "today_utc", lambda: start + timedelta(days=7))
    monkeypatch.setattr(economy, "utcnow", lambda: now0 + timedelta(days=7))
    assert client.post("/api/user/daily-reward", headers=auth(uid)).json()["reward"]["coins_earned"] == 12 + 75
    assert balance(uid) == 12 * 8 + 10 + 25 + 75


def test_chest_roll_stays_in_range():
    from app.services.economy import CHEST_MAX, CHEST_MIN, chest_roll
    rolls = [chest_roll() for _ in range(4000)]
    assert min(rolls) == CHEST_MIN and max(rolls) == CHEST_MAX and 13 <= sum(rolls) / len(rolls) <= 17


def test_invite_pays_after_the_friends_first_reading(client):
    inviter = person(0)
    friend = person(0, start_param=f"ref_{inviter}")
    assert balance(inviter) == 0 and balance(friend) == 0 and not ledger(inviter, "referral%")   # nothing on join
    assert client.get("/api/moon/ritual", headers=auth(friend)).status_code == 200            # a free first reading
    assert balance(inviter) == 50 and balance(friend) == 50
    assert client.get("/api/moon/ritual", headers=auth(friend)).status_code == 200            # and only once
    assert balance(inviter) == 50 and ledger(inviter, "referral%") == [(50, "referral_inviter")]


def test_a_failed_first_reading_does_not_pay_the_invite(client, monkeypatch):
    from app.ai import provider
    inviter = person(0)
    friend = person(100, start_param=f"ref_{inviter}")
    monkeypatch.setattr(provider, "_provider", Boom())
    assert client.post("/api/dreams/analyze", headers=auth(friend), json={"text": "A long dream about doors"}).status_code == 503
    assert balance(inviter) == 0 and balance(friend) == 100


def test_quests_pay_once(client, monkeypatch):
    from app.config import get_settings
    _next[0] += 1
    uid = _next[0]
    client.post("/api/auth/verify", headers=auth(uid))
    fund(uid, 0)
    assert client.post("/api/quests/profile/claim", headers=auth(uid)).json()["detail"]["code"] == "not_ready"
    client.patch("/api/user/profile", headers=auth(uid), json={"birth_date": "1990-08-15", "birth_time": "08:00", "birth_city": "Tbilisi"})
    assert client.post("/api/quests/profile/claim", headers=auth(uid)).json()["reward"]["coins_earned"] == 20
    assert client.post("/api/quests/profile/claim", headers=auth(uid)).json()["already"] is True
    assert client.post("/api/quests/channel/claim", headers=auth(uid)).status_code == 404   # no channel configured

    class Member:
        status = "member"

    class FakeBot:
        async def get_chat_member(self, chat_id, user_id):
            return Member()
    monkeypatch.setattr(get_settings(), "quest_channel", "@medea_room")
    monkeypatch.setattr(client.app.state, "bot", FakeBot(), raising=False)
    q = {x["id"]: x for x in client.get("/api/user/wallet", headers=auth(uid)).json()["earn"]["quests"]}
    assert q["channel"]["url"] == "https://t.me/medea_room" and not q["channel"]["done"] and q["profile"]["done"]
    assert client.post("/api/quests/channel/claim", headers=auth(uid)).json()["reward"]["coins_earned"] == 30
    assert client.post("/api/quests/channel/claim", headers=auth(uid)).json()["already"] is True
    assert balance(uid) == 50 and len(ledger(uid, "quest_%")) == 2


def test_story_share_pays_once_a_day(client):
    import io
    from PIL import Image
    uid = person(0)
    buf = io.BytesIO(); Image.new("RGB", (8, 8)).save(buf, "PNG")
    up = lambda purpose: client.post(f"/api/share/image{purpose}", headers=auth(uid),
                                     files={"file": ("s.png", buf.getvalue(), "image/png")}).json()
    assert up("")["reward"] is None                                   # a download, not a story: nothing
    assert up("?purpose=story")["reward"]["coins_earned"] == 10
    assert up("?purpose=story")["reward"] is None                     # once a day
    assert balance(uid) == 10 and ledger(uid, "share%") == [(10, "share_story")]


def test_existing_balance_is_untouched(client):
    uid = person(4321)   # a balance from the old earn-only economy
    for _ in range(2):
        assert client.post("/api/auth/verify", headers=auth(uid)).json()["user"]["coins"] == 4321
    assert client.get("/api/user/wallet", headers=auth(uid)).json()["balance"] == 4321


def test_wallet_is_the_only_price_list(client):
    from app.services.economy import PRICES
    uid = person(10)
    w = client.get("/api/user/wallet", headers=auth(uid)).json()
    assert w["prices"] == PRICES and w["balance"] == 10 and w["charging"] is True
    assert w["prices"]["tarot_three"] == 15 and w["prices"]["kundli"] == 60 and w["free_daily"] == {"sphere": 1, "advisor": 1}
    e = client.post("/api/auth/verify", headers=auth(uid)).json()["economy"]
    assert e["prices"] == PRICES and e["streak_rewards"] == {"3": 10, "7": 25, "30": 75}


def test_kill_switch_makes_every_reading_free(client, monkeypatch):
    from app.config import get_settings
    uid = person(0)
    monkeypatch.setattr(get_settings(), "economy_charging", False)
    r = client.post("/api/dreams/analyze", headers=auth(uid), json={"text": "A long dream about doors"})
    assert r.status_code == 200 and r.json()["charge"]["charged"] == 0
    for _ in range(2):   # the free daily use is not even used up
        assert client.post("/api/sphere", headers=auth(uid), json={}).json()["charge"]["free"] is False
    assert client.get("/api/user/wallet", headers=auth(uid)).json()["charging"] is False
    assert balance(uid) == 0 and not ledger(uid, "spend_%")
    monkeypatch.undo()
    assert client.post("/api/dreams/analyze", headers=auth(uid), json={"text": "A long dream about doors"}).status_code == 402


def test_an_old_database_keeps_everything(tmp_path):
    """The start-up step on a database from before the paid economy: the referrals table gets `rewarded` = TRUE for
    its old rows (they were paid at join), balances and the ledger are untouched, and a second start changes nothing."""
    from sqlalchemy import create_engine, inspect

    from app.db import _add_missing_columns
    eng = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE users (telegram_id BIGINT PRIMARY KEY, astro_coins INTEGER, lang_chosen BOOLEAN NOT NULL DEFAULT FALSE)"))
        c.execute(text("CREATE TABLE referrals (invitee_id BIGINT PRIMARY KEY, inviter_id BIGINT, created_at DATETIME)"))
        c.execute(text("INSERT INTO users VALUES (1, 4321, FALSE), (2, 350, FALSE)"))
        c.execute(text("INSERT INTO referrals VALUES (2, 1, '2026-01-01')"))
    for _ in range(2):
        with eng.begin() as c:
            _add_missing_columns(c)
    with eng.connect() as c:
        assert "rewarded" in {x["name"] for x in inspect(c).get_columns("referrals")}
        assert c.execute(text("SELECT rewarded FROM referrals")).scalar() in (1, True)
        assert c.execute(text("SELECT astro_coins FROM users ORDER BY telegram_id")).scalars().all() == [4321, 350]


def test_an_old_paid_referral_is_never_paid_again(client):
    inviter = person(0)
    friend = person(0, start_param=f"ref_{inviter}")
    sql("UPDATE referrals SET rewarded=TRUE WHERE invitee_id=:u", u=friend)   # as the start-up step leaves old rows
    assert client.get("/api/moon/ritual", headers=auth(friend)).status_code == 200
    assert balance(inviter) == 0 and balance(friend) == 0


def test_rate_limit_per_minute_and_daily_total(client, monkeypatch):
    from app.api import limits
    from app.config import get_settings
    uid = person(500)
    monkeypatch.setattr(get_settings(), "ai_rate_per_minute", 2)
    ask = lambda: client.post("/api/sphere", headers=auth(uid), json={"question": "Yes?"})
    assert ask().status_code == 200 and ask().status_code == 200
    r = ask()
    assert r.status_code == 429 and r.json()["detail"]["code"] == "slow_down" and r.json()["detail"]["retry_after"] >= 1
    assert balance(uid) == 495   # the refused call costs nothing (one free, one paid 5)
    limits._recent.pop(uid, None)   # a minute later
    monkeypatch.setattr(get_settings(), "ai_rate_per_minute", 1000)
    monkeypatch.setattr(get_settings(), "ai_daily_total", 3)
    assert ask().status_code == 200
    r = ask()
    assert r.status_code == 429 and r.json()["detail"]["code"] == "daily_quota"
    assert client.post("/api/dreams/analyze", headers=auth(uid), json={"text": "A long dream about doors"}).status_code == 429
    assert balance(uid) == 490
    assert client.get("/api/user/wallet", headers=auth(uid)).status_code == 200   # the rest of the app still works


def test_rate_limit_logs_nothing_personal(client, monkeypatch, caplog):
    import logging
    from app.config import get_settings
    uid = person(100)
    monkeypatch.setattr(get_settings(), "ai_rate_per_minute", 0)
    with caplog.at_level(logging.INFO, logger="app.api.limits"):
        assert client.post("/api/sphere", headers=auth(uid), json={"question": "my secret question"}).status_code == 429
    text = caplog.text
    assert "AI rate limit" in text and str(uid) not in text and "secret" not in text


def test_a_cancelled_reading_costs_nothing_and_gives_the_free_use_back(client):
    """The person closed the app mid-reading (the request is cancelled): no charge, today's free use is back."""
    from app.db import SessionLocal
    from app.services import economy
    uid = person(100)

    async def run(item):
        async with SessionLocal() as session:
            try:
                async with economy.bill(session, uid, item):
                    await session.commit()
                    raise asyncio.CancelledError()
            except asyncio.CancelledError:
                pass
            await session.commit()
            return await economy.free_left(session, uid)
    assert asyncio.run(run("dream")) == {"sphere": 1, "advisor": 1}
    assert asyncio.run(run("sphere"))["sphere"] == 1        # the free use was taken, then given back
    assert balance(uid) == 100 and not ledger(uid, "spend_%") and not economy._inflight

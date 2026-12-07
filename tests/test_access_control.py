"""Access control and business-logic regression tests (docs/SECURITY_AUDIT_ACCESS.md).

The race tests fire 20-50 requests at once (asyncio.gather over the ASGI app, one event loop) and check that a reward is
granted exactly once and that a balance never pays for more readings than it holds. They run on the suite's SQLite by
default; set TEST_DATABASE_URL=postgresql://... to run them against PostgreSQL (see tests/test_api.py).
"""
import asyncio
import time

import httpx
import pytest
from fastapi.routing import APIRoute

from tests.test_api import TOKEN, _png, auth, client, fund, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, client_ref, ledger, person, sql  # noqa: F401


def gather(calls: list[tuple[str, str, dict]]) -> list[httpx.Response]:
    """All the requests at the same moment (asyncio.gather), on the app's own event loop (the TestClient's portal), so
    they share the app's database pool exactly as concurrent requests in production do."""
    from app.main import app

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://astro.test") as c:
            return await asyncio.gather(*(c.request(m, p, **kw) for m, p, kw in calls))
    return client_ref[0].portal.call(go)


def burst(n: int, method: str, path: str, headers: dict, **kw) -> list[httpx.Response]:
    """n identical requests at the same moment."""
    return gather([(method, path, {"headers": headers, **kw})] * n)


class NoGuard(set):
    """Stands in for economy._inflight: as if every request ran in another worker process, so only the database protects
    the balance (the in-memory double-tap guard is a nicety, not the protection)."""

    def __contains__(self, item):
        return False


@pytest.fixture
def slow_ai(monkeypatch):
    """The AI answers after a short wait, so parallel requests overlap inside the reading."""
    from app.ai import provider
    real = provider.get_ai()

    class Slow:
        async def complete_json(self, *a, **k):
            await asyncio.sleep(.15)
            return await real.complete_json(*a, **k)
    monkeypatch.setattr(provider, "_provider", Slow())


# ───────────────────────── rewards: exactly once ─────────────────────────

def test_parallel_chest_is_granted_once(client):
    uid = person(0)
    out = burst(30, "POST", "/api/user/daily-reward", auth(uid))
    codes = sorted(r.status_code for r in out)
    assert codes.count(200) == 1 and set(codes) <= {200, 409}, codes
    assert len(ledger(uid, "daily_bonus")) == 1


def test_parallel_quest_is_granted_once(client):
    uid = person(0)   # person() fills birth date, time and city: the profile quest is ready
    out = burst(30, "POST", "/api/quests/profile/claim", auth(uid))
    assert all(r.status_code == 200 for r in out), [r.status_code for r in out]
    assert sum(r.json()["reward"]["coins_earned"] for r in out) == 20
    assert balance(uid) == 20 and len(ledger(uid, "quest_profile")) == 1


def test_parallel_story_share_is_rewarded_once(client):
    uid = person(0)
    out = burst(20, "POST", "/api/share/image?purpose=story", auth(uid), files={"file": ("s.png", _png(), "image/png")})
    assert all(r.status_code == 200 for r in out), [r.status_code for r in out]
    assert sum(1 for r in out if r.json()["reward"]) == 1
    assert balance(uid) == 10 and ledger(uid, "share%") == [(10, "share_story")]


def test_parallel_first_logins_give_one_welcome_bonus(client):
    uid = 777_000_001
    out = burst(20, "POST", "/api/auth/verify", auth(uid))
    assert all(r.status_code == 200 for r in out), [r.status_code for r in out]
    assert sum(r.json()["is_new"] for r in out) == 1
    assert ledger(uid, "welcome") == [(100, "welcome")] and balance(uid) == 100


def test_parallel_first_readings_pay_the_invite_once(client, monkeypatch):
    from app.services import economy
    monkeypatch.setattr(economy, "_inflight", NoGuard())
    inviter = person(0)
    friend = person(0, start_param=f"ref_{inviter}")
    out = burst(25, "GET", "/api/moon/ritual", auth(friend))
    assert all(r.status_code == 200 for r in out), [r.status_code for r in out]
    assert ledger(inviter, "referral%") == [(50, "referral_inviter")] and ledger(friend, "referral%") == [(50, "referral_new")]
    assert balance(inviter) == 50 and balance(friend) == 50


# ───────────────────────── spending: never below zero, never free ─────────────────────────

def test_parallel_paid_readings_never_exceed_the_balance(client, slow_ai, monkeypatch):
    """20 dream readings at once with coins for one, without the in-memory guard: one is made and paid, the rest are 402."""
    from app.services import economy
    monkeypatch.setattr(economy, "_inflight", NoGuard())
    uid = person(economy.PRICES["dream"])
    out = burst(20, "POST", "/api/dreams/analyze", auth(uid), json={"text": "A staircase that never ends, again"})
    codes = sorted(r.status_code for r in out)
    assert codes.count(200) == 1 and set(codes) <= {200, 402}, codes
    assert balance(uid) == 0 and ledger(uid, "spend_%") == [(-economy.PRICES["dream"], "spend_dream")]


def test_parallel_different_readings_share_one_balance(client, slow_ai):
    """Different readings are not covered by the double-tap guard at all: the balance itself must hold."""
    from app.services import economy
    uid = person(20)
    calls = [("POST", "/api/dreams/analyze", {"json": {"text": "A dream of keys and locked doors"}}),
             ("GET", "/api/numerology", {}), ("GET", "/api/horoscope?period=month", {}),
             ("POST", "/api/tarot/draw", {"json": {"spread": "three"}})]
    out = gather([(m, p, {"headers": auth(uid), **kw}) for m, p, kw in calls * 5])
    paid = [r for r in out if r.status_code == 200 and (r.json().get("charge") or {}).get("charged")]
    spent = -sum(a for a, _ in ledger(uid, "spend_%"))
    assert balance(uid) >= 0 and spent == 20 - balance(uid) and spent == sum(r.json()["charge"]["charged"] for r in paid)
    assert all(r.status_code in (200, 402, 409) for r in out), [r.status_code for r in out]
    # every reading made either was paid, or was the free re-open of one already paid
    made = [r for r in out if r.status_code == 200]
    assert all((r.json().get("charge") or {}).get("charged") or (r.json().get("charge") or {}).get("owned") for r in made), \
        [r.json().get("charge") for r in made]


def test_a_held_price_is_given_back_when_the_reading_fails(client, monkeypatch):
    from app.ai import provider
    from app.ai.provider import AIError

    class Boom:
        async def complete_json(self, *a, **k):
            raise AIError("down")
    uid = person(20)
    monkeypatch.setattr(provider, "_provider", Boom())
    r = client.post("/api/dreams/analyze", headers=auth(uid), json={"text": "A dream about a long corridor"})
    assert r.status_code == 503 and balance(uid) == 20 and not ledger(uid, "spend_%")


# ───────────────────────── referrals ─────────────────────────

def test_deleting_and_returning_does_not_pay_the_invite_again(client):
    """A friend who deletes their data and comes back through the same link is not a new invite (else: endless coins)."""
    from app.db import SessionLocal
    from app.services import erasure
    inviter = person(0)
    friend = person(0, start_param=f"ref_{inviter}")
    assert client.get("/api/moon/ritual", headers=auth(friend)).status_code == 200
    assert balance(inviter) == 50

    async def delete_me():
        async with SessionLocal() as s:
            await erasure.delete_personal_data(s, friend)
            await s.commit()
    asyncio.run(delete_me())
    again = client.post("/api/auth/verify", headers=auth(friend, start_param=f"ref_{inviter}")).json()
    assert again["is_new"] and not again["referral_applied"]
    assert client.get("/api/moon/ritual", headers=auth(friend)).status_code == 200
    assert balance(inviter) == 50 and len(ledger(inviter, "referral%")) == 1


def test_referral_comes_only_from_signed_init_data(client):
    """A referrer id in the body, the query or a header is ignored; only start_param inside the signed initData counts."""
    inviter = person(0)
    uid = 777_000_002
    r = client.post(f"/api/auth/verify?start_param=ref_{inviter}&ref={inviter}", headers={**auth(uid), "X-Referrer": str(inviter)},
                    json={"start_param": f"ref_{inviter}", "referrer_id": inviter}).json()
    assert r["is_new"] and not r["referral_applied"]


# ───────────────────────── identity ─────────────────────────

def test_identity_ignores_ids_sent_by_the_client(client):
    """Every user id in the query, the body or a header is ignored: the profile is always the signed initData's user."""
    a, b = person(0), person(0)
    for extra in ({"params": {"user_id": b, "telegram_id": b}}, {"headers": {"X-User-Id": str(b), "X-Telegram-Id": str(b)}}):
        kw = {**extra, "headers": {**auth(a), **extra.get("headers", {})}}
        assert client.get("/api/user/profile", **kw).json()["user"]["telegram_id"] == a
    r = client.patch("/api/user/profile", headers=auth(a), json={"telegram_id": b, "birth_city": "Batumi"})
    assert r.json()["user"]["telegram_id"] == a


def test_dreams_and_history_are_scoped_to_the_signed_user(client):
    a, b = person(100), person(100)
    entry = client.post("/api/dreams/analyze", headers=auth(a), json={"text": "A private dream about the sea"}).json()["id"]
    assert client.get("/api/dreams", headers=auth(b)).json()["total"] == 0
    assert client.delete(f"/api/dreams/{entry}", headers=auth(b)).status_code == 404
    assert client.get("/api/dreams", headers=auth(a)).json()["total"] == 1
    client.post("/api/tarot/draw", headers=auth(a), json={"spread": "single"})
    assert client.get("/api/tarot/history", headers=auth(b)).json()["items"] == []


def test_zero_max_age_does_not_disable_expiry():
    from app.security import InitDataError, sign_init_data, validate_init_data
    old = sign_init_data({"user": {"id": 5}, "auth_date": int(time.time()) - 10 * 86400}, TOKEN)
    for max_age in (0, -1):
        with pytest.raises(InitDataError):
            validate_init_data(old, TOKEN, max_age)


def test_init_data_without_auth_date_or_hash_is_refused():
    from app.security import InitDataError, _check_string, _secret_key, validate_init_data
    import hashlib
    import hmac
    from urllib.parse import urlencode
    pairs = {"user": '{"id":5}'}
    pairs["hash"] = hmac.new(_secret_key(TOKEN), _check_string(pairs).encode(), hashlib.sha256).hexdigest()
    with pytest.raises(InitDataError):
        validate_init_data(urlencode(pairs), TOKEN, 86400)        # signed, but no auth_date
    with pytest.raises(InitDataError):
        validate_init_data("user=%7B%22id%22%3A5%7D&auth_date=1", TOKEN, 86400)   # no hash


# ───────────────────────── routes and methods ─────────────────────────

PUBLIC = {"/api/client-error"}                 # PII-free error counts, rate-limited per IP (api/client_error.py)
NOT_API = {"/telegram/webhook", "/cron/morning", "/healthz", "/", "/canary", "/next", "/classic", "/privacy", "/terms", "/share/{name}"}
READ_ONLY_ALLOWED_GET_AND_POST = {"/cron/morning"}   # GET only while CRON_ALLOW_GET (cron-job.org's old job); see the audit report


def _flat(routes) -> list:
    out = []
    for r in routes:
        inner = getattr(r, "original_router", None) or (r if hasattr(r, "routes") and not hasattr(r, "path") else None)
        out += _flat(inner.routes) if inner is not None else [r]
    return out


def _routes():
    from app.main import app
    return [r for r in _flat(app.routes) if isinstance(r, APIRoute)]


def _deps(dependant) -> set:
    out = {dependant.call}
    for d in dependant.dependencies:
        out |= _deps(d)
    return out


def test_every_api_route_requires_verified_init_data():
    from app.security import require_init_data
    seen = set()
    for r in _routes():
        seen.add(r.path)
        if r.path in PUBLIC or r.path in NOT_API:
            continue
        assert r.path.startswith("/api/"), f"unexpected route {r.path}: add it to the audit"
        assert require_init_data in _deps(r.dependant), f"{sorted(r.methods)} {r.path} does not verify initData"
    assert {"/api/user/daily-reward", "/api/quests/{quest}/claim", "/api/stars/invoice"} <= seen


def test_every_route_declares_explicit_methods_and_writes_are_not_gets():
    from app.main import app
    for r in _routes():
        assert r.methods, r.path
        if r.methods & {"POST", "PATCH", "PUT", "DELETE"} and r.path not in READ_ONLY_ALLOWED_GET_AND_POST:
            assert not r.methods & {"GET", "HEAD", "OPTIONS"}, f"{r.path} mixes reads and writes: {r.methods}"
    # no catch-all route (a "/{path:path}" would answer anything, past the auth of the real routes)
    assert not [r.path for r in _flat(app.routes) if ":path}" in getattr(r, "path", "")]


@pytest.mark.parametrize("method,path", [("GET", "/api/user/daily-reward"), ("GET", "/api/quests/profile/claim"),
                                         ("GET", "/api/stars/invoice"), ("GET", "/api/dreams/analyze"),
                                         ("PUT", "/api/user/profile"), ("GET", "/api/tarot/draw")])
def test_writes_are_not_reachable_with_get_or_other_methods(client, method, path):
    uid = person(0)
    assert client.request(method, path, headers=auth(uid)).status_code == 405


def test_method_override_headers_are_ignored(client):
    uid = person(0)
    for h in ("X-HTTP-Method-Override", "X-HTTP-Method", "X-Method-Override"):
        r = client.get("/api/user/daily-reward", headers={**auth(uid), h: "POST"})
        assert r.status_code == 405
    assert not ledger(uid, "daily_bonus")


def test_spoofed_routing_and_proxy_headers_change_nothing(client):
    """X-Original-URL / X-Rewrite-URL / X-Forwarded-* never reroute a request or replace the identity check."""
    for h in ({"X-Original-URL": "/healthz"}, {"X-Rewrite-URL": "/healthz"}, {"X-Forwarded-For": "127.0.0.1"},
              {"X-Forwarded-Host": "localhost"}, {"Referer": "https://astro.test/admin"}):
        assert client.get("/api/user/profile", headers=h).status_code == 401


# ───────────────────────── cron, webhook, admin ─────────────────────────

def test_cron_needs_the_exact_key(client):
    for kw in ({}, {"headers": {"X-Cron-Key": ""}}, {"headers": {"X-Cron-Key": "cron-test-secre"}},
               {"headers": {"X-Cron-Key": "cron-test-secret-and-more"}}, {"params": {"key": "wrong"}}):
        assert client.post("/cron/morning", **kw).status_code == 403


def test_webhook_needs_the_secret_header(client, monkeypatch):
    from app.main import settings
    assert client.post("/telegram/webhook", json={}).status_code == 403          # no secret configured: always refused
    monkeypatch.setattr(settings, "webhook_secret", "hook-secret")
    for token in ("", "hook-secre", "HOOK-SECRET"):
        assert client.post("/telegram/webhook", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": token}).status_code == 403


ADMIN_COMMANDS = {"stats", "send", "purge_cache", "diag", "refund", "stars_audit", "canary", "next"}


def test_every_admin_bot_command_checks_admin_ids():
    """Each admin command handler carries a filter that passes the ADMIN_IDS sender and refuses anyone else (the id is
    Telegram's own sender id, delivered through the secret-checked webhook)."""
    from types import SimpleNamespace

    from aiogram.filters import Command

    from app.bot import handlers
    admin = SimpleNamespace(from_user=SimpleNamespace(id=handlers.settings.admin_ids[0] if handlers.settings.admin_ids else 42))
    stranger = SimpleNamespace(from_user=SimpleNamespace(id=1))
    found = set()
    for h in handlers.router.message.handlers:
        cmds = {c for f in h.filters or [] if isinstance(f.callback, Command) for c in f.callback.commands}
        if not cmds & ADMIN_COMMANDS:
            continue
        found |= cmds & ADMIN_COMMANDS
        magic = [f.magic for f in h.filters if getattr(f, "magic", None) is not None]
        assert magic, f"/{cmds} has no admin check"
        old = handlers.settings.admin_ids
        handlers.settings.admin_ids = [admin.from_user.id]
        try:
            assert all(m.resolve(admin) for m in magic) and not any(m.resolve(stranger) for m in magic), cmds
        finally:
            handlers.settings.admin_ids = old
    assert found == ADMIN_COMMANDS


def test_is_admin_uses_the_sender_id_only(monkeypatch):
    from types import SimpleNamespace

    from app.bot import handlers
    monkeypatch.setattr(handlers.settings, "admin_ids", [42])
    msg = lambda uid, **kw: SimpleNamespace(from_user=uid and SimpleNamespace(id=uid), **kw)
    assert handlers.is_admin(msg(42))
    assert not handlers.is_admin(msg(43, text="/diag 42", forward_from=SimpleNamespace(id=42)))
    assert not handlers.is_admin(msg(None))

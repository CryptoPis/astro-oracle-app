"""Audit fixes: trusted client IP, the share store's byte cap, the erasure salt, strict referral parsing."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures)


# ───────── 1. client IP: the rightmost X-Forwarded-For entry, never the client's own ─────────
def _scope(xff: str | None, peer: str = "10.0.0.9", spoofed_client: str | None = None):
    headers = [(b"x-forwarded-for", xff.encode())] if xff is not None else []
    # uvicorn --proxy-headers --forwarded-allow-ips '*' puts the LEFTMOST entry in scope["client"]
    return {"headers": headers, "client": (spoofed_client or peer, 0)}


def test_client_ip_takes_the_entry_our_proxy_appended():
    from app.guard import client_ip
    assert client_ip(_scope("1.2.3.4, 5.6.7.8", spoofed_client="1.2.3.4"), hops=1) == "5.6.7.8"
    assert client_ip(_scope("1.2.3.4, 5.6.7.8, 9.9.9.9"), hops=2) == "5.6.7.8"
    assert client_ip(_scope("5.6.7.8"), hops=2) == "5.6.7.8"            # a shorter chain: nothing forged in it
    assert client_ip(_scope(None, peer="7.7.7.7"), hops=1) == "7.7.7.7"  # no proxy at all: the socket peer
    two = {"headers": [(b"x-forwarded-for", b"1.2.3.4"), (b"x-forwarded-for", b"5.6.7.8")], "client": ("1.2.3.4", 0)}
    assert client_ip(two, hops=1) == "5.6.7.8"                          # repeated headers count as one list


def test_forged_forwarded_for_is_limited_under_the_real_ip(client, monkeypatch):
    import app.main as M
    from app.guard import IpLimiter
    lim = IpLimiter(100, 3)
    monkeypatch.setattr(M, "ip_limiter", lim)
    real = "203.0.113.7"
    codes = [client.get("/api/user/profile", headers={"X-Forwarded-For": f"1.2.3.{i}, {real}"}).status_code
             for i in range(5)]   # a new forged address on every try
    assert codes[:3] == [401, 401, 401] and codes[3] == 429
    assert real in lim._fails and not any(ip.startswith("1.2.3.") for ip in lim._fails)


# ───────── 2. the share store is capped by bytes ─────────
def test_share_store_never_exceeds_the_byte_cap(monkeypatch):
    from app.api import share
    monkeypatch.setattr(share, "_images", type(share._images)())
    monkeypatch.setattr(share, "_total", 0)
    monkeypatch.setattr(share, "MAX_TOTAL_BYTES", 10 * 1024 * 1024)
    img = b"\x89PNG\r\n\x1a\n" + b"\0" * (3 * 1024 * 1024 - 8)
    for i in range(50):
        share._store(f"n{i}.png", img, "image/png", now=1000.0 + i)
        held = sum(len(raw) for raw, _, _ in share._images.values())
        assert held == share._total <= share.MAX_TOTAL_BYTES
        assert len(share._images) <= share.MAX_ITEMS
    assert list(share._images) == ["n47.png", "n48.png", "n49.png"]   # the newest stay
    share._sweep(now=1000.0 + share.TTL + 100)                          # all expired
    assert share._total == 0 and not share._images


# ───────── 3. erasure hashes are keyed on ERASURE_SALT; legacy token-keyed rows still count ─────────
def _settings(**kw):
    from app.config import Settings
    base = {"bot_token": "123456:TEST-TOKEN", "erasure_salt": "salt-A", "env": "production", "_env_file": None}
    return Settings(**{**base, **kw})


def test_erasure_hash_uses_the_salt_and_still_finds_legacy_rows(client, monkeypatch):
    from app.db import SessionLocal
    from app.models import DeletedAccount
    from app.services import erasure
    monkeypatch.setattr(erasure, "get_settings", lambda: _settings())
    new_hash = erasure.id_hash(777_001)
    assert new_hash == erasure._keyed("salt-A", 777_001) != erasure._keyed("123456:TEST-TOKEN", 777_001)
    legacy = erasure._keyed("123456:TEST-TOKEN", 777_002)    # written before the salt existed

    async def run():
        async with SessionLocal() as s:
            s.add(DeletedAccount(id_hash=legacy))
            await s.commit()
            found = await erasure.was_deleted(s, 777_002), await erasure.was_deleted(s, 777_003)
            await s.delete(await s.get(DeletedAccount, legacy))
            await s.commit()
            return found
    assert asyncio.run(run()) == (True, False)
    # a rotated token loses the legacy rows (the documented limit), the salt-keyed ones stay
    monkeypatch.setattr(erasure, "get_settings", lambda: _settings(bot_token="999:NEW"))
    assert erasure.id_hash(777_001) == new_hash and erasure.legacy_id_hash(777_002) != legacy


def test_new_deletions_store_the_salt_keyed_hash(client):
    from tests.test_privacy import erase, rows
    from app.services import erasure
    uid = 777_041
    assert client.post("/api/auth/verify", headers=auth(uid)).status_code == 200
    assert erase(uid) is not None
    stored = {r[0] for r in rows("SELECT id_hash FROM deleted_accounts")}
    assert erasure.id_hash(uid) in stored and erasure.legacy_id_hash(uid) not in stored


def test_production_without_erasure_salt_refuses_to_start(monkeypatch):
    import app.main as M
    with pytest.raises(RuntimeError, match="ERASURE_SALT"):
        _settings(erasure_salt="  ").check_production()
    _settings(erasure_salt="", env="development").check_production()   # dev runs need none
    monkeypatch.setattr(M, "settings", _settings(erasure_salt=""))
    with pytest.raises(RuntimeError, match="ERASURE_SALT"):
        with TestClient(M.app):
            pass


def test_render_blueprint_generates_the_erasure_salt():
    import yaml
    from pathlib import Path
    doc = yaml.safe_load((Path(__file__).resolve().parent.parent / "render.yaml").read_text(encoding="utf-8"))
    env = {e["key"]: e for e in doc["services"][0]["envVars"]}
    assert env["ERASURE_SALT"].get("generateValue") is True


# ───────── 4. referral parsing: ASCII digits, 1..2**63-1 ─────────
@pytest.mark.parametrize("param, expected", [
    ("ref_²", None), ("ref_" + "9" * 40, None), ("ref_-5", None), ("ref_12", 12),
    ("ref_0", None), ("ref_", None), ("ref_٣", None), ("ref_ 12", None), (None, None), ("", None),
    ("ref_9223372036854775807", 2**63 - 1), ("ref_9223372036854775808", None), ("42", 42),
])
def test_parse_ref_is_strict(param, expected):
    from app.services.users import parse_ref
    assert parse_ref(param) == expected


def test_start_param_with_a_superscript_digit_is_not_a_500(client):
    r = client.post("/api/auth/verify", headers=auth(4242, start_param="ref_²"))
    assert r.status_code == 200


# ───────── TEMP xff_debug: remove after TRUSTED_PROXY_HOPS is set ─────────
def test_xff_debug_logs_only_for_admins(client, monkeypatch, caplog):
    import logging
    from app.api import user as U
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "admin_ids", [5150])
    monkeypatch.setattr(U, "_xff_debug_last", 0.0)
    hdr = {"X-Forwarded-For": "1.2.3.4, 5.6.7.8", "X-Real-IP": "5.6.7.8"}
    with caplog.at_level(logging.WARNING, logger="app.api.user"):
        assert client.post("/api/auth/verify", headers={**auth(5151), **hdr}).status_code == 200
        assert not [r for r in caplog.records if "xff_debug" in r.getMessage()]
        assert client.post("/api/auth/verify", headers={**auth(5150), **hdr}).status_code == 200
        assert client.post("/api/auth/verify", headers={**auth(5150), **hdr}).status_code == 200   # within the minute
    lines = [r.getMessage() for r in caplog.records if "xff_debug" in r.getMessage()]
    assert len(lines) == 1
    assert lines[0].startswith("xff_debug hops=2 xff=1.2.3.4, 5.6.7.8 cf_connecting_ip=- true_client_ip=- x_real_ip=5.6.7.8 peer=")

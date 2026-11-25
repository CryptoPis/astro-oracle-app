"""scripts/upgrade_check.py: its refusals, and a full run on an old-schema SQLite copy with data and a legacy table."""
import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from scripts import upgrade_check as U
from tests.test_migrations import OLD_USERS

PROD = "postgresql://u:pw@ep-prod-1-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require"
BRANCH = "postgresql://u:pw@ep-other-2.eu-central-1.aws.neon.tech/neondb?sslmode=require"


def test_refusals():
    with pytest.raises(U.Refused):
        U.check_target("", {}, True)
    with pytest.raises(U.Refused):
        U.check_target(PROD, {"DATABASE_URL": PROD}, True)                       # the same URL
    with pytest.raises(U.Refused):
        U.check_target(PROD.replace("-pooler", ""), {"PROD_URL": PROD}, True)   # direct vs pooled: the same database
    with pytest.raises(U.Refused):
        U.check_target(BRANCH, {"PROD_URL": PROD}, False)                       # no branch marker, no confirmation
    U.check_target(BRANCH, {"PROD_URL": PROD, "DATABASE_URL": "sqlite+aiosqlite:///x.db"}, True)
    U.check_target("postgresql://u:pw@localhost:5432/astro_copy", {"PROD_URL": PROD}, False)


def test_main_refuses_without_printing_the_url(monkeypatch, capsys):
    monkeypatch.setenv("UPGRADE_CHECK_URL", PROD)
    monkeypatch.setenv("PROD_URL", PROD)
    assert U.main(["--i-know-this-is-a-copy"]) == 2
    out = capsys.readouterr().out
    assert "REFUSED" in out and "neon.tech" not in out and "pw" not in out


def test_full_run_on_an_old_copy(tmp_path):
    from app.db import Base, _add_missing_columns
    from app import models

    async def go():
        eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/copy.db")
        try:
            async with eng.begin() as conn:
                await conn.execute(text(OLD_USERS))
                await conn.execute(text("CREATE TABLE legacy_stuff (id INTEGER PRIMARY KEY, note TEXT)"))
                await conn.execute(text("INSERT INTO legacy_stuff (note) VALUES ('keep me')"))
                await conn.run_sync(lambda c: Base.metadata.create_all(c, tables=[models.Reading.__table__, models.CoinTransaction.__table__]))
                for uid, coins in ((1, 250), (2, 0), (3, 7)):
                    await conn.execute(text("INSERT INTO users (telegram_id, is_premium, lang, astro_coins, streak, is_blocked) "
                                            "VALUES (:i, 0, 'ka', :c, 1, 0)"), {"i": uid, "c": coins})
                await conn.execute(text("INSERT INTO readings (user_id, kind, variant, day, payload) VALUES (1, 'tarot', 'daily', '2026-10-01', '{}')"))
                await conn.execute(text("INSERT INTO coin_transactions (user_id, amount, reason) VALUES (1, 250, 'welcome')"))

            async def startup():
                async with eng.begin() as conn:
                    await conn.run_sync(Base.metadata.create_all)
                    await conn.run_sync(_add_missing_columns)
            maker = async_sessionmaker(eng, expire_on_commit=False, class_=AsyncSession)
            rows = await U.run_check(eng, startup, maker, set(Base.metadata.tables))
            async with eng.connect() as conn:
                kept = (await conn.execute(text("SELECT note FROM legacy_stuff"))).scalar()
            return rows, kept
        finally:
            await eng.dispose()

    rows, kept = asyncio.run(go())
    by = {name: (ok, detail) for name, ok, detail in rows}
    assert all(ok for ok, _ in by.values()), rows
    assert by["sum of all coin balances"][1] == "257 -> 257"
    assert "legacy_stuff (1 rows)" in by["legacy tables (not ours, kept)"][1] and kept == "keep me"
    assert "1 readings, 1 ledger rows" in by["app reads user/readings/ledger"][1]
    assert U.print_table(rows)

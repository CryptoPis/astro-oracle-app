"""The startup column guards (db.ADDED_COLUMNS): run on a database made from the schema BEFORE this branch's additions,
filled with data, they add the new columns, keep every row, are idempotent, and the app's own queries then work.
Always on SQLite; also on PostgreSQL when TEST_DATABASE_URL is set (a scratch database is created and dropped)."""
import asyncio
import os
from datetime import date, datetime

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# users and referrals as they were before lang_chosen / rewarded / tz / tz_changed_at / last_daily_claim_at / push_blocked
OLD_USERS = """CREATE TABLE users (
  telegram_id BIGINT PRIMARY KEY, username VARCHAR(64), first_name VARCHAR(128), photo_url VARCHAR(512),
  is_premium BOOLEAN NOT NULL, lang VARCHAR(2) NOT NULL, birth_date DATE, birth_time TIME, birth_city VARCHAR(128),
  birth_lat FLOAT, birth_lon FLOAT, birth_tz VARCHAR(64), astro_coins INTEGER NOT NULL, streak INTEGER NOT NULL,
  last_daily_claim DATE, referred_by BIGINT, is_blocked BOOLEAN NOT NULL, created_at TIMESTAMP, last_seen_at TIMESTAMP)"""
OLD_REFERRALS = "CREATE TABLE referrals (invitee_id BIGINT PRIMARY KEY, inviter_id BIGINT NOT NULL, created_at TIMESTAMP)"
NEW_USER_COLUMNS = {"lang_chosen", "last_daily_claim_at", "tz", "tz_changed_at", "push_blocked"}


async def populated_old_db(url: str, args: dict | None = None):
    from app.db import Base, _add_missing_columns
    from app import models  # noqa: F401
    eng = create_async_engine(url, connect_args=args or {})
    try:
        async with eng.begin() as conn:
            await conn.execute(text(OLD_USERS))
            await conn.execute(text(OLD_REFERRALS))
            for uid, coins, lang in ((1, 250, "ka"), (2, 0, "ru"), (3, 7, "en")):
                await conn.execute(text("INSERT INTO users (telegram_id, username, first_name, is_premium, lang, astro_coins, streak, "
                                        "last_daily_claim, is_blocked, created_at, last_seen_at) VALUES (:i, :u, :f, :p, :l, :c, 4, :d, :b, :t, :t)"),
                                   {"i": uid, "u": f"user{uid}", "f": f"F{uid}", "p": False, "l": lang, "c": coins,
                                    "d": date(2026, 10, 1), "b": False, "t": datetime(2026, 9, 1, 12, 0)})
            await conn.execute(text("INSERT INTO referrals (invitee_id, inviter_id, created_at) VALUES (2, 1, :t)"), {"t": datetime(2026, 9, 2)})

        async def startup():
            async with eng.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                await conn.run_sync(_add_missing_columns)
        await startup()
    except BaseException:
        await eng.dispose()      # a failure here must not leave a connection holding the scratch database open
        raise
    return eng, startup


async def check(eng, startup):
    from app.models import User
    async with eng.connect() as conn:
        cols = {r[1] for r in (await conn.execute(text("PRAGMA table_info(users)"))).all()} if eng.dialect.name == "sqlite" else \
            {r[0] for r in (await conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='users'"))).all()}
        ref_cols = {r[1] for r in (await conn.execute(text("PRAGMA table_info(referrals)"))).all()} if eng.dialect.name == "sqlite" else \
            {r[0] for r in (await conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='referrals'"))).all()}
    assert NEW_USER_COLUMNS <= cols and "rewarded" in ref_cols
    await startup()          # a second start: nothing changes, nothing breaks
    await startup()
    async def has_index(name):
        async with eng.connect() as conn:
            if eng.dialect.name == "sqlite":
                return name in {r[1] for r in (await conn.execute(text("PRAGMA index_list(readings)"))).all()}
            return bool((await conn.execute(text("SELECT 1 FROM pg_indexes WHERE indexname=:n"), {"n": name})).first())
    assert await has_index("ix_readings_user_kind_variant")
    async with eng.begin() as conn:    # an existing table that lacks the index (a database from before it): the guard adds it
        await conn.execute(text("DROP INDEX ix_readings_user_kind_variant"))
    assert not await has_index("ix_readings_user_kind_variant")
    await startup()
    assert await has_index("ix_readings_user_kind_variant")
    maker = async_sessionmaker(eng, expire_on_commit=False, class_=AsyncSession)
    async with maker() as s:
        users = (await s.scalars(select(User).order_by(User.telegram_id))).all()
        assert [(u.telegram_id, u.astro_coins, u.lang, u.streak) for u in users] == [(1, 250, "ka", 4), (2, 0, "ru", 4), (3, 7, "en", 4)]
        assert all(u.lang_chosen is False and u.push_blocked is False and u.tz is None and u.last_daily_claim_at is None for u in users)
        assert users[0].last_daily_claim == date(2026, 10, 1)
        rewarded = (await s.execute(text("SELECT rewarded FROM referrals WHERE invitee_id=2"))).scalar()
        assert rewarded in (1, True)                       # a pre-change referral was already paid at join: never paid twice
        users[0].tz = "Asia/Tbilisi"; users[0].lang_chosen = True
        await s.commit()
    async with maker() as s:
        assert (await s.get(User, 1)).tz == "Asia/Tbilisi"
        from app.services import economy
        economy.use_timezone("Asia/Tbilisi")
        try:   # the old row can open its chest (no timestamp yet), once
            first = await economy.claim_daily(s, 3)
            await s.commit()
            again = await economy.claim_daily(s, 3)
        finally:
            economy.use_timezone(None)
        assert first and first["streak"] == 1 and again is None   # last claim 2026-10-01 is long ago: the streak restarts


def test_guards_on_a_populated_old_sqlite_database(tmp_path):
    async def go():
        eng, startup = await populated_old_db(f"sqlite+aiosqlite:///{tmp_path}/old.db")
        try:
            await check(eng, startup)
        finally:
            await eng.dispose()
    asyncio.run(go())


def admin_parts(url: str) -> dict:
    """Connection parts for the scratch database's admin work and its engine. A Neon "-pooler" host goes through PgBouncer,
    which keeps its own server connections to a database after our client disconnects, so DROP DATABASE then fails with
    "is being accessed by other users": everything here uses the direct host instead."""
    from scripts.backup_db import direct_host, split_url
    p = split_url(url)
    if "-pooler" in p["host"]:
        p["host"] = direct_host(p["host"]).replace("-pooler", "", 1)
    return p


def test_admin_parts_use_the_direct_host():
    pooled = "postgresql://u:pw@ep-cool-name-123-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require"
    assert admin_parts(pooled)["host"] == "ep-cool-name-123.eu-central-1.aws.neon.tech"
    assert admin_parts("postgresql://u:pw@localhost:5432/x")["host"] == "localhost"


async def drop_scratch(connect, scratch: str) -> None:
    """Drops the scratch database even when something still holds it open: other sessions on it are terminated first,
    then DROP ... WITH (FORCE) (PostgreSQL 13+) or a few plain retries on an older server."""
    c = await connect()
    try:
        await c.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = $1 AND pid <> pg_backend_pid()", scratch)
        if int(await c.fetchval("SHOW server_version_num")) >= 130000:
            await c.execute(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
            return
        import asyncpg
        for attempt in range(5):
            try:
                await c.execute(f'DROP DATABASE IF EXISTS "{scratch}"')
                return
            except asyncpg.ObjectInUseError:
                if attempt == 4:
                    raise
                await asyncio.sleep(1)
                await c.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = $1 AND pid <> pg_backend_pid()", scratch)
    finally:
        await c.close()


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="needs TEST_DATABASE_URL (PostgreSQL)")
def test_guards_on_a_populated_old_postgres_database():
    import asyncpg
    from urllib.parse import quote
    from app.config import normalize_database_url
    p, scratch = admin_parts(os.environ["TEST_DATABASE_URL"]), "migration_check_pytest"
    ssl = None if p["sslmode"] in ("disable", "prefer", "allow") else "require"

    def connect():
        return asyncpg.connect(host=p["host"], port=int(p["port"]), user=p["user"], password=p["password"] or None,
                               database=p["dbname"], ssl=ssl)

    async def go():
        await drop_scratch(connect, scratch)
        c = await connect()
        try:
            await c.execute(f'CREATE DATABASE "{scratch}"')
        finally:
            await c.close()
        url, args = normalize_database_url(f"postgresql://{quote(p['user'], safe='')}:{quote(p['password'], safe='')}@{p['host']}:{p['port']}"
                                           f"/{scratch}?sslmode={p['sslmode']}")
        try:
            eng, startup = await populated_old_db(url, args)
            try:
                await check(eng, startup)
            finally:
                await eng.dispose()      # every pooled connection closed before the drop
        finally:
            await drop_scratch(connect, scratch)
    asyncio.run(go())

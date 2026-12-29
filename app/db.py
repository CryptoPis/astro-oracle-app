from collections.abc import AsyncIterator
from uuid import uuid4

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

settings = get_settings()
DB_URL, _connect_args = settings.db
IS_SQLITE = DB_URL.startswith("sqlite")

if IS_SQLITE:
    engine = create_async_engine(DB_URL, connect_args={"timeout": 30})

    @event.listens_for(engine.sync_engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")   # readers don't block during writes
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()
else:
    if _connect_args.get("statement_cache_size") == 0:   # behind PgBouncer (Neon "-pooler" host)
        _connect_args["prepared_statement_name_func"] = lambda: f"__asyncpg_{uuid4()}__"
    if settings.db_null_pool:
        from sqlalchemy.pool import NullPool
        engine = create_async_engine(DB_URL, connect_args=_connect_args, poolclass=NullPool)
    else:
        engine = create_async_engine(
            DB_URL,
            connect_args=_connect_args,
            pool_size=5, max_overflow=5,
            pool_pre_ping=True,   # Neon suspends idle compute and drops connections; test before use
            pool_recycle=240,
        )

SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def init_models() -> None:
    """Creates missing tables (safe to run on every start). Schema changes later: use Alembic."""
    from app import models  # noqa: F401  (registers tables on Base.metadata)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_add_missing_columns)


# Columns added after a table already existed in production: create_all never alters a table, so each is added here
# once (idempotent: only when missing). Works on SQLite and PostgreSQL.
ADDED_COLUMNS = {"users": {"lang_chosen": "BOOLEAN NOT NULL DEFAULT FALSE",
                           "last_daily_claim_at": "TIMESTAMP", "tz": "VARCHAR(64)", "tz_changed_at": "TIMESTAMP",
                           "push_blocked": "BOOLEAN NOT NULL DEFAULT FALSE",
                           "source": "VARCHAR(32)"},
                 # referrals made before the paid economy were paid at join: TRUE, so they are never paid twice
                 "referrals": {"rewarded": "BOOLEAN NOT NULL DEFAULT TRUE"},
                 # the book of fate: "did it come true?" on a past reading
                 "readings": {"fate": "VARCHAR(10)", "fate_at": "TIMESTAMP"}}


# Indexes added after a table already existed (create_all only creates the indexes of NEW tables). IF NOT EXISTS: idempotent.
ADDED_INDEXES = {"ix_readings_user_kind_variant": ("readings", "user_id, kind, variant")}


def _add_missing_columns(sync_conn) -> None:
    from sqlalchemy import inspect
    insp = inspect(sync_conn)
    for table, cols in ADDED_COLUMNS.items():
        if not insp.has_table(table):
            continue
        have = {c["name"] for c in insp.get_columns(table)}
        for name, ddl in cols.items():
            if name not in have:
                sync_conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
    for name, (table, columns) in ADDED_INDEXES.items():
        if insp.has_table(table):
            sync_conn.execute(text(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({columns})"))


async def ping() -> bool:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return True

"""The REAL upgrade path, tried on a COPY of production: does this branch's startup keep every row and every coin?

    $env:UPGRADE_CHECK_URL = "<a Neon branch made from production>"
    python -m scripts.upgrade_check --i-know-this-is-a-copy

1. Refuses when UPGRADE_CHECK_URL is not set, or points at the same database as DATABASE_URL or PROD_URL (when those are
   set; pooled and direct host count as the same), or when neither its host nor its database name carries a branch
   marker (test, branch, copy, staging, dev, localhost...) and the owner did not pass --i-know-this-is-a-copy.
   A Neon branch host (ep-xxx...neon.tech) never names the branch, so for Neon the flag is the owner's confirmation.
2. Snapshot: the row count of every table, the sum of all users' coins, 5 sample users' balances, the ledger's sum.
3. The app's real startup, exactly as production runs it: app.db.init_models() (create_all + the column/index guards),
   with the app's own engine built from the same settings (DATABASE_URL is pointed at the copy for this process only).
4. Snapshot again; tables not in our models are listed (never dropped); counts and balances must be unchanged; the app
   must read a user, their readings and their coin ledger through its own models.
Prints a PASS/FAIL table and never a URL, host, user or password. Exit 0 = PASS, 1 = FAIL, 2 = refused / not run.
"""
import argparse
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.backup_db import BackupError, _scrub, identity, split_url  # noqa: E402

TARGET_VAR = "UPGRADE_CHECK_URL"
PROD_VARS = ("DATABASE_URL", "PROD_URL")
BRANCH_MARKERS = ("test", "branch", "copy", "staging", "stage", "dev", "check", "localhost", "127.0.0.1")


class Refused(Exception):
    pass


def check_target(target: str, env: dict, confirmed: bool) -> None:
    """Raises Refused unless the target is safely a copy."""
    if not target:
        raise Refused(f"{TARGET_VAR} is not set (it must hold the URL of a COPY of production, e.g. a Neon branch)")
    try:
        p = split_url(target)
    except BackupError as e:
        raise Refused(str(e))
    for var in PROD_VARS:
        other = (env.get(var) or "").strip()
        if not other:
            continue
        if other == target.strip():
            raise Refused(f"{TARGET_VAR} equals {var}: refused")
        try:
            if identity(other) == identity(target):
                raise Refused(f"{TARGET_VAR} is the same database as {var}: refused")
        except BackupError:
            pass        # the other variable is not a PostgreSQL URL (e.g. a local SQLite): not the same database
    where = f"{p['host']} {p['dbname']}".lower()
    if not any(m in where for m in BRANCH_MARKERS) and not confirmed:
        raise Refused("the host/database name shows no branch marker: if it IS a copy, run again with --i-know-this-is-a-copy")


# ---- snapshots (plain SQL: they must work on the OLD schema too, before the startup adds anything) ----

def _tables(sync_conn) -> list[str]:
    from sqlalchemy import inspect
    return sorted(inspect(sync_conn).get_table_names())


async def snapshot(engine) -> dict:
    from sqlalchemy import text
    async with engine.connect() as conn:
        tables = await conn.run_sync(_tables)
        counts = {t: (await conn.execute(text(f'SELECT count(*) FROM "{t}"'))).scalar() for t in tables}
        coins_sum = samples = ledger_sum = None
        if "users" in tables:
            coins_sum = (await conn.execute(text("SELECT COALESCE(SUM(astro_coins), 0) FROM users"))).scalar()
            samples = {r[0]: r[1] for r in (await conn.execute(text(
                "SELECT telegram_id, astro_coins FROM users ORDER BY astro_coins DESC, telegram_id LIMIT 5"))).all()}
        if "coin_transactions" in tables:
            ledger_sum = (await conn.execute(text("SELECT COALESCE(SUM(amount), 0) FROM coin_transactions"))).scalar()
    return {"counts": counts, "coins_sum": coins_sum, "samples": samples, "ledger_sum": ledger_sum}


async def app_reads(session_maker) -> tuple[bool, str]:
    """The app's own models read a user, their readings and their ledger (a missing column fails the ORM SELECT)."""
    from sqlalchemy import func, select
    from app.models import CoinTransaction, Reading, User
    async with session_maker() as s:
        uid = (await s.execute(select(Reading.user_id).join(CoinTransaction, CoinTransaction.user_id == Reading.user_id)
                               .limit(1))).scalar() \
            or (await s.execute(select(Reading.user_id).limit(1))).scalar() \
            or (await s.execute(select(User.telegram_id).limit(1))).scalar()
        if uid is None:
            return True, "no users in the copy (nothing to read)"
        user = await s.get(User, uid)
        readings = (await s.scalars(select(Reading).where(Reading.user_id == uid).limit(20))).all()
        ledger = (await s.scalars(select(CoinTransaction).where(CoinTransaction.user_id == uid).limit(20))).all()
        n_ledger = (await s.execute(select(func.count()).select_from(CoinTransaction).where(CoinTransaction.user_id == uid))).scalar()
        ok = user is not None and all(r.payload is not None for r in readings) and len(ledger) == min(20, n_ledger)
        return ok, f"user ok, {len(readings)} readings, {len(ledger)} ledger rows"


async def run_check(engine, startup, session_maker, known_tables: set[str]) -> list[tuple[str, bool, str]]:
    """Snapshot, the real startup, snapshot, compare. Returns rows (check, ok, detail)."""
    before = await snapshot(engine)
    await startup()
    after = await snapshot(engine)
    rows = []
    changed = [t for t, n in before["counts"].items() if after["counts"].get(t) != n]
    rows.append(("row counts (every table)", not changed,
                 f"{len(before['counts'])} tables unchanged" if not changed else
                 "changed: " + ", ".join(f"{t} {before['counts'][t]}->{after['counts'].get(t)}" for t in changed)))
    for t in ("users", "readings", "coin_transactions"):
        b, a = before["counts"].get(t), after["counts"].get(t)
        rows.append((f"  {t}", b is None or a == b, f"{b if b is not None else '(new table)'} -> {a}"))
    new = sorted(set(after["counts"]) - set(before["counts"]))
    rows.append(("tables created by startup", True, ", ".join(new) or "none"))
    rows.append(("sum of all coin balances", before["coins_sum"] == after["coins_sum"], f"{before['coins_sum']} -> {after['coins_sum']}"))
    rows.append(("5 sample balances", before["samples"] == after["samples"],
                 "unchanged" if before["samples"] == after["samples"] else "CHANGED"))
    rows.append(("coin ledger sum", before["ledger_sum"] == after["ledger_sum"], f"{before['ledger_sum']} -> {after['ledger_sum']}"))
    legacy = sorted(set(after["counts"]) - known_tables)
    rows.append(("legacy tables (not ours, kept)", True,
                 ", ".join(f"{t} ({after['counts'][t]} rows)" for t in legacy) or "none"))
    try:
        ok, detail = await app_reads(session_maker)
    except Exception as e:      # noqa: BLE001  the ORM failing to read IS the finding
        ok, detail = False, f"{type(e).__name__}: {str(e)[:200]}"
    rows.append(("app reads user/readings/ledger", ok, detail))
    return rows


def print_table(rows, scrub=lambda s: s) -> bool:
    passed = all(ok for _, ok, _ in rows)
    width = max(len(name) for name, _, _ in rows)
    for name, ok, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {scrub(str(detail))}")
    print("RESULT:", "PASS" if passed else "FAIL")
    return passed


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--i-know-this-is-a-copy", dest="confirmed", action="store_true",
                    help="the owner confirms UPGRADE_CHECK_URL is a copy (a Neon branch) even though its host names no branch")
    args = ap.parse_args(argv)
    target = (os.environ.get(TARGET_VAR) or "").strip()
    try:
        check_target(target, dict(os.environ), args.confirmed)
    except Refused as e:
        print("REFUSED:", e)
        return 2
    parts = split_url(target)
    # The app builds its engine from DATABASE_URL at import: point it at the copy for THIS process only (never written anywhere).
    os.environ["DATABASE_URL"] = target
    os.environ["BOT_ENABLED"] = "false"
    os.environ.setdefault("BOT_TOKEN", "0:upgrade-check")
    os.environ.pop("DB_NULL_POOL", None)

    async def go():
        from app import db, models  # noqa: F401
        try:
            return await run_check(db.engine, db.init_models, db.SessionLocal, set(db.Base.metadata.tables))
        finally:
            await db.engine.dispose()
    try:
        rows = asyncio.run(go())
    except Exception as e:      # noqa: BLE001
        print("FAIL  could not run:", _scrub(f"{type(e).__name__}: {e}", parts))
        return 1
    return 0 if print_table(rows, lambda s: _scrub(s, parts)) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

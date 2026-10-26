"""Restores a backup into a TEST database to prove the dump works. It refuses to touch production.

    python -m scripts.restore_test                              # dry run: says what it would do
    python -m scripts.restore_test --confirm                    # does it
    python -m scripts.restore_test --dump D:\\AST\\backups\\astro_2026-10-26.dump --target-var TEST_DATABASE_URL --confirm

The target URL comes from an environment variable (default TEST_DATABASE_URL: for example a Neon BRANCH made for the
test, or a local PostgreSQL). The script refuses when the target is the same server/database as the production URL
(default variable DATABASE_URL, pooled or direct host alike), when both names are the same variable, or without
--confirm. pg_restore runs with --clean --if-exists --no-owner, so everything in the TEST database is replaced.
Afterwards it counts the rows of the main tables so you can compare them with production.
"""
import argparse
import asyncio
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.backup_db import DEFAULT_OUT, BackupError, find_tool, identity, pg_env, split_url, _scrub  # noqa: E402

TABLES = ("users", "coin_transactions", "readings", "ai_cache", "referrals", "dream_journal", "action_counters")


def check_target(target_url: str, prod_url: str, target_var: str, prod_var: str) -> None:
    """Raises BackupError unless `target_url` is safely not production."""
    if not target_url:
        raise BackupError(f"the environment variable {target_var} is not set (it must hold the TEST database URL)")
    if target_var == prod_var:
        raise BackupError("the target and the production variable are the same variable")
    split_url(target_url)
    if prod_url:
        try:
            same = identity(target_url) == identity(prod_url)
        except BackupError:
            same = False
        if same:
            raise BackupError("the target is the production database: refused")


def newest_dump(out_dir: Path) -> Path:
    dumps = sorted(out_dir.glob("astro_*.dump"), key=lambda p: (p.stat().st_mtime, p.name), reverse=True)
    if not dumps:
        raise BackupError(f"no astro_*.dump in {out_dir}")
    return dumps[0]


async def count_rows(url: str) -> dict[str, int]:
    import asyncpg
    p = split_url(url)
    conn = await asyncpg.connect(host=p["host"], port=int(p["port"]), user=p["user"], password=p["password"] or None,
                                 database=p["dbname"], ssl=None if p["sslmode"] in ("disable", "prefer", "allow") else "require")
    try:
        out = {}
        for t in TABLES:
            try:
                out[t] = await conn.fetchval(f'SELECT count(*) FROM "{t}"')
            except asyncpg.UndefinedTableError:
                out[t] = -1
        return out
    finally:
        await conn.close()


def restore(dump_file: Path, target_url: str, pg_bin: str | None = None) -> dict[str, int]:
    parts = split_url(target_url)
    exe = find_tool("pg_restore", pg_bin)
    res = subprocess.run([exe, "--clean", "--if-exists", "--no-owner", "--exit-on-error", "--dbname", parts["dbname"], str(dump_file)],
                         env=pg_env(parts), capture_output=True, text=True)
    if res.returncode != 0:
        raise BackupError("pg_restore failed: " + _scrub(res.stderr, parts))
    return asyncio.run(count_rows(target_url))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dump", default=None, help="the .dump file (default: the newest in the backups folder)")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--target-var", default="TEST_DATABASE_URL")
    ap.add_argument("--prod-var", default="DATABASE_URL")
    ap.add_argument("--pg-bin", default=None)
    ap.add_argument("--confirm", action="store_true", help="actually restore (replaces everything in the TEST database)")
    args = ap.parse_args(argv)
    try:
        target = os.environ.get(args.target_var, "")
        check_target(target, os.environ.get(args.prod_var, ""), args.target_var, args.prod_var)
        dump_file = Path(args.dump) if args.dump else newest_dump(Path(args.out))
        if not dump_file.is_file():
            raise BackupError(f"{dump_file} does not exist")
        db = split_url(target)["dbname"]
        if not args.confirm:
            print(f"DRY RUN: would restore {dump_file.name} into database '{db}' (from {args.target_var}), replacing its contents. Add --confirm.")
            return 0
        counts = restore(dump_file, target, args.pg_bin)
    except BackupError as e:
        print(f"Refused/failed: {e}")
        return 1
    print(f"Restored {dump_file.name} into '{db}'. Rows: " + ", ".join(f"{t}={n}" for t, n in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

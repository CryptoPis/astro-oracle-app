"""Backup and restore-test scripts: URL handling, retention, and the refusal to restore into production. With
TEST_DATABASE_URL (a local PostgreSQL) and pg_dump/pg_restore available (PG_BIN or PATH) a real round trip runs too."""
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from scripts import backup_db as B
from scripts import restore_test as R

NEON = "postgresql://neon_user:s3cret%21@ep-cool-name-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"  # secrets-ok


def test_url_forms_are_understood():
    p = B.split_url(NEON)
    assert (p["host"], p["port"], p["user"], p["password"], p["dbname"], p["sslmode"]) == \
        ("ep-cool-name-pooler.eu-central-1.aws.neon.tech", "5432", "neon_user", "s3cret!", "neondb", "require")
    assert B.split_url("postgresql+asyncpg://u:p@h:6543/db")["port"] == "6543"
    assert B.split_url("postgres://u:p@x.neon.tech/db")["sslmode"] == "require"
    assert B.direct_host("ep-cool-name-pooler.eu-central-1.aws.neon.tech") == "ep-cool-name.eu-central-1.aws.neon.tech"
    for bad in ("", "sqlite+aiosqlite:///./data/astro.db", "postgresql://u:p@/db", "postgresql://u:p@host"):
        with pytest.raises(B.BackupError):
            B.split_url(bad)


def test_the_password_goes_through_the_environment_not_the_command_line():
    env = B.pg_env(B.split_url(NEON))
    assert env["PGPASSWORD"] == "s3cret!" and env["PGHOST"].endswith("neon.tech") and env["PGDATABASE"] == "neondb"
    assert "s3cret" not in B._scrub("connection to server at ep-cool-name-pooler.eu-central-1.aws.neon.tech failed for neon_user s3cret!",
                                    B.split_url(NEON))


def test_retention_keeps_the_newest_four(tmp_path):
    for i in range(7):
        f = tmp_path / f"astro_2026-10-{10 + i}.dump"
        f.write_bytes(b"x")
        os.utime(f, (1_800_000_000 + i * 100, 1_800_000_000 + i * 100))
    other = tmp_path / "notes.txt"
    other.write_text("keep me")
    removed = B.prune(tmp_path, 4)
    assert sorted(p.name for p in tmp_path.glob("astro_*.dump")) == [f"astro_2026-10-{d}.dump" for d in (13, 14, 15, 16)]
    assert len(removed) == 3 and other.exists()


def test_backup_without_a_url_or_tool_fails_cleanly(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("NOPE_URL", raising=False)
    assert B.main(["--var", "NOPE_URL", "--out", str(tmp_path)]) == 1
    assert "not set" in capsys.readouterr().out
    monkeypatch.setenv("PROD_URL", NEON)
    monkeypatch.setattr(B.shutil, "which", lambda name: None)
    monkeypatch.setattr(B.Path, "is_dir", lambda self: False)
    monkeypatch.delenv("PG_BIN", raising=False)
    assert B.main(["--var", "PROD_URL", "--out", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "pg_dump was not found" in out and "s3cret" not in out and "neon.tech" not in out


def test_restore_refuses_production_and_needs_confirm(monkeypatch, tmp_path, capsys):
    prod = NEON
    same_but_direct = "postgresql://other:pw@ep-cool-name.eu-central-1.aws.neon.tech/neondb"   # secrets-ok
    branch = "postgresql://neon_user:pw@ep-test-branch-123.eu-central-1.aws.neon.tech/neondb"   # secrets-ok
    with pytest.raises(B.BackupError):
        R.check_target(prod, prod, "TEST_DATABASE_URL", "DATABASE_URL")
    with pytest.raises(B.BackupError):                       # the same database through the direct host
        R.check_target(same_but_direct, prod, "TEST_DATABASE_URL", "DATABASE_URL")
    with pytest.raises(B.BackupError):                       # the same variable twice
        R.check_target(branch, prod, "DATABASE_URL", "DATABASE_URL")
    with pytest.raises(B.BackupError):
        R.check_target("", prod, "TEST_DATABASE_URL", "DATABASE_URL")
    R.check_target(branch, prod, "TEST_DATABASE_URL", "DATABASE_URL")   # a branch is a different endpoint: fine
    (tmp_path / "astro_2026-10-16.dump").write_bytes(b"x")
    monkeypatch.setenv("DATABASE_URL", prod)
    monkeypatch.setenv("TEST_DATABASE_URL", branch)
    assert R.main(["--out", str(tmp_path)]) == 0
    assert "DRY RUN" in capsys.readouterr().out
    monkeypatch.setenv("TEST_DATABASE_URL", prod)
    assert R.main(["--out", str(tmp_path), "--confirm"]) == 1
    assert "production" in capsys.readouterr().out


def _tool(name):
    try:
        return B.find_tool(name, None)
    except B.BackupError:
        return None


@pytest.mark.skipif(not (os.environ.get("TEST_DATABASE_URL") and _tool("pg_dump") and _tool("pg_restore")),
                    reason="needs TEST_DATABASE_URL (a local PostgreSQL) and pg_dump/pg_restore (PG_BIN or PATH)")
def test_real_round_trip(tmp_path):
    """Dump the test database, restore it into a fresh scratch database on the same server, compare row counts."""
    import asyncio
    import asyncpg
    url = os.environ["TEST_DATABASE_URL"]
    p = B.split_url(url)
    scratch = "restore_check_pytest"
    scratch_url = f"postgresql://{p['user']}:{p['password']}@{p['host']}:{p['port']}/{scratch}"

    async def admin(sql):
        c = await asyncpg.connect(host=p["host"], port=int(p["port"]), user=p["user"], password=p["password"] or None, database=p["dbname"])
        try:
            await c.execute(sql)
        finally:
            await c.close()
    asyncio.run(admin(f"DROP DATABASE IF EXISTS {scratch}"))
    asyncio.run(admin(f"CREATE DATABASE {scratch}"))
    try:
        dump = B.dump(url, tmp_path, keep=4)
        assert dump.name.startswith("astro_") and dump.stat().st_size > 0
        counts = R.restore(dump, scratch_url)
        assert counts == asyncio.run(R.count_rows(url))
    finally:
        asyncio.run(admin(f"DROP DATABASE IF EXISTS {scratch}"))

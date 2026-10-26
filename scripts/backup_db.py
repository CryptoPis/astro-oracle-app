"""A backup of the PostgreSQL database with pg_dump (custom format), kept as the latest few dumps.

    python -m scripts.backup_db                     # reads the database URL from the environment variable DATABASE_URL
    python -m scripts.backup_db --var PROD_URL --direct --keep 4 --out D:\\AST\\backups

- The URL comes from an environment variable ONLY (never a file, never an argument) and is never printed. Both forms work:
  Neon's `postgresql://...` and the app's `postgresql+asyncpg://...`; the SQLAlchemy/asyncpg parts are converted to plain
  `postgresql://` and handed to pg_dump through PG* environment variables, so the password is not in the process list.
- --direct turns Neon's pooled host (`ep-xxx-pooler...`) into the direct one: pg_dump needs a direct connection.
- Output: <out>/astro_<date>.dump (`--format=custom --no-owner`); then only the newest --keep dumps stay (this script's own
  astro_*.dump files, nothing else in that folder is touched).
- pg_dump must be installed (PostgreSQL client tools, a version >= the server's). Not on PATH? use --pg-bin DIR or PG_BIN.
"""
import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

DEFAULT_OUT = Path(r"D:\AST\backups")
KEEP = 4


class BackupError(Exception):
    pass


def split_url(url: str) -> dict:
    """The parts of a postgres URL (any of the spellings the app accepts), or BackupError. Never includes the URL itself."""
    url = (url or "").strip()
    if not url.startswith(("postgres://", "postgresql://", "postgresql+asyncpg://", "postgresql+psycopg://")):
        raise BackupError("the variable does not hold a PostgreSQL URL")
    parts = urlsplit(url.replace("postgresql+asyncpg://", "postgresql://", 1).replace("postgresql+psycopg://", "postgresql://", 1))
    query = dict(parse_qsl(parts.query))
    if not parts.hostname or not parts.path.strip("/"):
        raise BackupError("the URL has no host or database name")
    return {"host": parts.hostname, "port": str(parts.port or 5432), "user": unquote(parts.username or ""),
            "password": unquote(parts.password or ""), "dbname": unquote(parts.path.lstrip("/")),
            "sslmode": query.get("sslmode") or ("require" if parts.hostname.endswith(".neon.tech") else "prefer")}


def direct_host(host: str) -> str:
    """Neon's pooled endpoint (ep-name-pooler.region...) -> the direct one (ep-name.region...)."""
    return host.replace("-pooler.", ".", 1)


def identity(url: str) -> tuple:
    """Who a URL points at, ignoring the pooler and credentials: used to refuse a restore into production."""
    p = split_url(url)
    return (direct_host(p["host"]).lower(), p["port"], p["dbname"].lower())


def pg_env(parts: dict) -> dict:
    env = {**os.environ, "PGHOST": parts["host"], "PGPORT": parts["port"], "PGUSER": parts["user"], "PGDATABASE": parts["dbname"],
           "PGSSLMODE": parts["sslmode"]}
    if parts["password"]:
        env["PGPASSWORD"] = parts["password"]
    else:
        env.pop("PGPASSWORD", None)
    return env


def find_tool(name: str, pg_bin: str | None) -> str:
    candidates = [Path(pg_bin or os.environ.get("PG_BIN", "")) / f"{name}.exe", Path(pg_bin or os.environ.get("PG_BIN", "")) / name] \
        if (pg_bin or os.environ.get("PG_BIN")) else []
    for c in candidates:
        if c.is_file():
            return str(c)
    found = shutil.which(name)
    if not found:
        for root in (Path(r"C:\Program Files\PostgreSQL"),):
            if root.is_dir():
                hits = sorted(root.glob(f"*/bin/{name}.exe"), reverse=True)
                if hits:
                    return str(hits[0])
        raise BackupError(f"{name} was not found: install the PostgreSQL client tools, or pass --pg-bin DIR / set PG_BIN")
    return found


def prune(out_dir: Path, keep: int) -> list[Path]:
    """Keeps the newest `keep` astro_*.dump files; returns the ones removed."""
    dumps = sorted(out_dir.glob("astro_*.dump"), key=lambda p: (p.stat().st_mtime, p.name), reverse=True)
    gone = dumps[keep:]
    for p in gone:
        p.unlink()
    return gone


def dump(url: str, out_dir: Path, *, direct: bool = False, keep: int = KEEP, pg_bin: str | None = None, now: datetime | None = None) -> Path:
    parts = split_url(url)
    if direct:
        parts["host"] = direct_host(parts["host"])
    exe = find_tool("pg_dump", pg_bin)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now())
    target = out_dir / f"astro_{stamp:%Y-%m-%d}.dump"
    if target.exists():   # a second backup the same day keeps the first
        target = out_dir / f"astro_{stamp:%Y-%m-%d_%H%M%S}.dump"
    tmp = target.with_suffix(".part")
    res = subprocess.run([exe, "--format=custom", "--no-owner", "--file", str(tmp)], env=pg_env(parts), capture_output=True, text=True)
    if res.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise BackupError("pg_dump failed: " + _scrub(res.stderr, parts))
    tmp.replace(target)
    prune(out_dir, keep)
    return target


def _scrub(text: str, parts: dict) -> str:
    """pg_dump's own error text, without the host, user or password."""
    for secret in (parts.get("password"), parts.get("host"), parts.get("user")):
        if secret:
            text = text.replace(secret, "***")
    return " ".join(text.split())[:300]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--var", default="DATABASE_URL", help="the environment variable that holds the database URL")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--keep", type=int, default=KEEP)
    ap.add_argument("--direct", action="store_true", help="use Neon's direct host instead of the pooled one")
    ap.add_argument("--pg-bin", default=None)
    args = ap.parse_args(argv)
    url = os.environ.get(args.var, "")
    if not url:
        print(f"The environment variable {args.var} is not set.")
        return 1
    try:
        path = dump(url, Path(args.out), direct=args.direct, keep=max(1, args.keep), pg_bin=args.pg_bin)
    except BackupError as e:
        print(f"Backup failed: {e}")
        return 1
    print(f"Backup written: {path} ({path.stat().st_size / 1024:.0f} KB); kept the newest {max(1, args.keep)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# Running the tests against PostgreSQL

Production is Neon PostgreSQL, the default test run is SQLite. The whole suite also runs on PostgreSQL:
`TEST_DATABASE_URL` switches the database (and `DB_NULL_POOL` is set automatically, because the tests start several event
loops and an asyncpg connection cannot move between loops).

**Night run result (2026-10-26):** the full suite (245 tests at the time) passed on a real local PostgreSQL 18.4, and so did
the migration-guard tests on a populated pre-change database, and a pg_dump -> pg_restore round trip.
Differences found and fixed in tests: PostgreSQL does not take `0` for a boolean or an ISO string for a DATE parameter in raw SQL.
The app code needed no change for PostgreSQL (atomic `UPDATE ... WHERE astro_coins >= price`, unique violations on counters and
referrals, column guards and the new index all behave the same).

## Option A: a Neon branch (nothing to install)
1. Neon console -> Branches -> Create branch (from `main`). Copy its connection string.
2. `$env:TEST_DATABASE_URL = "<branch string>"`; `.\.venv\Scripts\python.exe -m pytest -q`
3. The suite DROPS and recreates the app's tables in that database: **only ever a throwaway branch**. Delete the branch after.

## Option B: a local PostgreSQL without installing anything system-wide (what the night run used)
```powershell
python -m venv $env:TEMP\pgvenv
$env:TEMP\pgvenv\Scripts\python.exe -m pip install pixeltable-pgserver     # free; ships PostgreSQL binaries inside the package
# a tiny script that starts it and keeps it running (stop it with Ctrl+C):
#   import pixeltable_pgserver as p, time, pathlib
#   s = p.get_server(pathlib.Path(r"$env:TEMP\pgdata"), cleanup_mode="stop"); print(s.get_uri()); time.sleep(10**6)
$env:TEST_DATABASE_URL = "<the printed URI>"                                  # postgresql://postgres:@127.0.0.1:<port>/postgres
.\.venv\Scripts\python.exe -m pytest -q
```
For the backup round trip also set `PG_BIN` to the package's `pginstall18\bin` folder (a pg_dump with the same version as the server).
Docker and the official PostgreSQL installer work too: any empty database URL is fine.

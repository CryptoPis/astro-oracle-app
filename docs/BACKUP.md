# Backups (Neon PostgreSQL)

Do this **weekly** and **before every deploy** (merge to `main`). It takes five minutes. Nothing here prints your database URL.

## One-time setup
1. Install the PostgreSQL command line tools on your PC (https://www.postgresql.org/download/windows/ -> installer -> tick only **Command Line Tools**). Use the same major version as your Neon project or a newer one (Neon console -> Project settings shows it). Check: `pg_dump --version`.
2. The folder `D:\AST\backups` is created by the script. It is not in Git (`*.dump` and `backups/` are ignored).

## Which Neon address?
- **Pooled** address (host contains `-pooler`): for the app. pg_dump does not work well through it.
- **Direct** address (the same host without `-pooler`): for pg_dump. Neon console -> Connect -> turn **Connection pooling** off, copy that string. The script can also convert a pooled string for you with `-Direct`.

## The backup (pg_dump)
3. Open PowerShell in `D:\AST\astro-oracle-app`.
4. Put the connection string into the environment of this window only (paste it between the quotes; do not save it anywhere):
   `$env:DATABASE_URL = "postgresql://...as Neon shows it..."`
5. Run: `.\scripts\backup_db.ps1 -Direct`
   It writes `D:\AST\backups\astro_<date>.dump` (custom format, no owner), keeps the **newest 4** dumps and prints only the file name and size.
6. Forget the URL: `Remove-Item Env:DATABASE_URL`

## A quick backup inside Neon (a branch)
7. Neon console -> your project -> **Branches** -> **Create branch** from `main` (the current data). It is instant and free (counts against storage only for changes). Name it `backup-2026-10-26`. Delete old ones from time to time. On the free plan the **restore window is only 6 hours**, so a branch or a dump is your real safety net.

## Prove the dump works (restore test), once a month
8. Make an empty **test** database: a Neon branch you will throw away (Branches -> Create branch -> copy its connection string), or a local PostgreSQL.
9. `$env:TEST_DATABASE_URL = "<the TEST branch string>"` and `$env:DATABASE_URL = "<production string>"` (the second only so the script can refuse to restore into production).
10. `.\.venv\Scripts\python.exe -m scripts.restore_test` shows what it would do. When it names your **test** database, run it with `--confirm`.
11. It prints row counts (users, coin_transactions, readings...). Compare them with production (`/stats` shows users). Delete the test branch.
The script refuses (and does nothing) if the target is the production database (pooled or direct address), if both variables are the same, or without `--confirm`.

## If something goes wrong
- Restore a dump into a **new** Neon project or branch with the same script (`TEST_DATABASE_URL` = that new database), check it, then point `DATABASE_URL` on Render to it. Do not restore over a live production database.
- Render keeps the old deploy: see the ROLLBACK section of `docs/DEPLOY.md`.

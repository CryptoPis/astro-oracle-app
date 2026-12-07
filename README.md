# Astro Room: Telegram Mini App (bot @astrogm2026bot)

A global, **English-first** astrology and divination Mini App (Georgian and Russian stay; more languages later:
`docs/I18N.md`). FastAPI + aiogram 3 (webhook) + async SQLAlchemy in one process, Groq for AI, Neon PostgreSQL in production.
The bot is a thin entry point; all features live in the Mini App: Medea's tower room, a living video painting in which every
practice is an object (`static/chamber/`: `main.js`, `room2.js`, `living.js`); touching one walks into its own scene
(`tarot2.js`, `sphere2.js`, `station2.js` + one module per station). Weak devices, Telegram Desktop and Data Saver get still
posters. For entertainment and self-reflection, not advice.

```
app/
  main.py          FastAPI app, lifespan (webhook, menu button, payment reconcile), webhook/cron/health routes, headers
  config.py        settings (.env) ; i18n.py: the language registry (English default and fallback)
  guard.py         body-size caps, per-IP limits, secret redaction for logs
  security.py      Telegram initData HMAC validation, auth dependency, per-person timezone
  db.py models.py  async SQLAlchemy; additive column/index guards (ADDED_COLUMNS, ADDED_INDEXES)
  ai/              provider.py (the Groq gateway: concurrency, retries, fallback model), prompts.py, quality.py, stats.py
  core/            astro.py, transits.py, chart.py, tarot.py, sphere.py (no AI)
  astro_kb/        hand-written meanings in ka/en/ru (data)
  services/        economy.py (coins, prices, ledger, the day), content.py (shared AI cache), users.py, stars.py (coin packs),
                   erasure.py (/delete_me), report.py (/stats), geo.py, diag.py
  api/             one router per area (horoscope, tarot, dreams, practices*, kundli, wallet, share, stars, client_error, user)
  bot/             handlers.py (commands, payments), delivery.py (blocked users), scheduler.py (morning push)
static/            index.html (BUILT, never edit) ; chamber/ the room: ES modules, css, videos, sounds, pictures
frontend/app.html  the panel's views, API client, i18n tables, demo mode
scripts/           build_frontend, release_check, backup_db, restore_test, set_bot_texts, lang_check and the browser checks
tests/             the test suite (SQLite by default; the same suite runs on PostgreSQL)
docs/              DEPLOY (release + rollback), BACKUP, I18N, TELEGRAM_TEST, STARS_ENABLE, legal/ (drafts), NIGHT_REPORT, HANDOVER_NEXT
```

## Quick start (local, no Telegram, no AI costs)
```powershell
python -m venv .venv ; .\.venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
copy .env.example .env      # then set ENV=development DEV_AUTH_BYPASS=true AI_PROVIDER=mock BOT_ENABLED=false
.\.venv\Scripts\python.exe -m scripts.build_frontend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000     # http://127.0.0.1:8000 (API docs at /docs, dev only)
.\.venv\Scripts\python.exe -m pytest -q
```
Never run it with the production `BOT_TOKEN` and `BOT_ENABLED=true`: it would take the live webhook. For phones use
`docs/TELEGRAM_TEST.md` (a separate test bot and a tunnel; never LAN http).

## Checks
| Command | What |
|---|---|
| `python -m pytest -q` | the test suite (`TEST_DATABASE_URL=postgresql://...` runs it on PostgreSQL: `docs/POSTGRES_TESTING.md`) |
| `python -m scripts.release_check [--quick]` | everything before a release, PASS/FAIL table |
| `python -m scripts.chamber_check`, `python -m scripts.room2_stations --check` | browser smoke and the regression (needs Playwright) |
| `a11y_check`, `offline_check`, `overflow_check`, `stars_check` (in `scripts/`) | accessibility, offline states, longer texts, pack buttons |
| `python -m scripts.lang_check [code]` | what a language is missing |
| `python -m scripts.secrets_scan` | key-like strings in tracked files (file:line only) |

## Frontend
The room is the interface; `frontend/app.html` holds the practices' views shown in its panel. Inside Telegram the app talks to the
API with `Authorization: tma <initData>` and reports its time zone in `X-Timezone`. Opened in a normal browser it runs in **demo
mode** with sample data (`?tier=lite|full`, `&coins=0`, `&stars` there only). After editing, `python -m scripts.build_frontend`
writes `static/index.html` and `dist/preview.html`.

## Economy (final; `docs/ECONOMY_PROPOSAL.md`)
$AST coins are virtual and have no cash value. Welcome 100; the daily chest 10-25 (a 20-hour gap) with streak bonuses +10/+25/+75
at 3/7/30 days; an invite pays 50 + 50 after the friend's first reading; quests (profile 20, channel 30); a story share 10/day.
Readings cost coins (prices only in `economy.PRICES`; one free sphere and astrologer question a day; the day's own-sign horoscope,
the card of the day and the moon are always free; reopening a paid reading is free). Coins move only after a good answer: an AI
error, a busy model or a refused photo costs nothing and gives the free slot back. Kill switch: `ECONOMY_CHARGING=false`.
Coin packs for Telegram Stars exist but are **off** (`STARS_ENABLED=false`, `docs/STARS_ENABLE.md`). Medea's Circle is not built.

## API (all but the last group need `Authorization: tma <initData>`)
| Area | Paths |
|---|---|
| Account | POST `/api/auth/verify`; GET/PATCH `/api/user/profile`; POST `/api/user/daily-reward`; GET `/api/user/wallet`; POST `/api/quests/{profile\|channel}/claim` |
| Sky | GET `/api/horoscope?period=&sign=`, `/api/horoscope/chart`, `/api/daily/energy`, `/api/zodiac`, `/api/sky` |
| Readings | POST `/api/tarot/draw`; GET `/api/tarot/collection`, `/api/tarot/history`; POST `/api/dreams/analyze`; GET/DELETE `/api/dreams`; GET `/api/numerology`, `/api/moon/ritual`, `/api/kundli`; POST `/api/compatibility`, `/api/advisor`, `/api/sphere`, `/api/vision/{aura\|coffee}` (photo, never stored) |
| Share, pay | POST `/api/share/image`; POST `/api/stars/invoice` (404 unless `STARS_ENABLED`) |
| No login | POST `/api/client-error` (PII-free error counts); GET `/healthz`; pages `/` (ROOT_APP: next | classic), `/next`, `/classic`; POST `/cron/morning` (`X-Cron-Key`; GET only while `CRON_ALLOW_GET`); POST `/telegram/webhook` (secret) |

Errors: `{"detail": {"code": "...", "message": "..."}}`. Codes: `not_enough_coins` (402), `daily_quota` / `slow_down` (429), `ai_busy` /
`ai_timeout` / `ai_unavailable` (503, never charged), `needs_birth_date`, `bad_sign`, `unknown_pack` (400), `already_claimed` (409).

## Bot commands
Everyone: `/start`, `/privacy`, `/terms`, `/paysupport`, `/delete_me` (asks first). Admins (`ADMIN_IDS`): `/stats`, `/diag`, `/send`,
`/purge_cache`, `/refund <charge id>`, `/stars_audit`.

## Production
Neon + Render + cron-job.org. **`docs/DEPLOY.md`** has the release guide (env vars, DB changes, cron jobs, the merge sequence,
rollback) and the first-time setup in Georgian. Backups: `docs/BACKUP.md`. Run a **single** process (dispatcher + SQLite/Neon).

## Assets and licences
Tarot deck in `static/img/tarot/`; signs, planets and icons are code-drawn SVG; the room's videos, posters and sounds are in
`static/chamber/` (`scripts/room2_assets.py`). Never any text inside an image. Third-party assets: `docs/ASSETS.md`.
Birth cities are geocoded with the free Open-Meteo API (cached). Privacy and terms drafts: `docs/legal/` (not legal advice).

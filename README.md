# Astro Room: Telegram Mini App (bot @astrogm2026bot)

FastAPI + aiogram 3 (webhook) + async SQLAlchemy. The bot is a thin entry point; all features live in the Mini App: a candle-lit room
in which every practice is an object (`static/chamber/`, three.js; a 2.5D light version on weak devices), with the app's views in a glass panel.
Each station is a painting from the project's art set with its real 3D object in front of it, the camera fitted to the
painting (`static/chamber/scenes.js`, plates built by `scripts/scene_assets.py`); swiping moves one station.

```
astro-oracle/
├── app/
│   ├── main.py            FastAPI app, lifespan, webhook route, static hosting
│   ├── config.py          .env settings
│   ├── db.py / models.py  async SQLAlchemy (SQLite now, PostgreSQL-ready)
│   ├── security.py        Telegram initData HMAC-SHA256 validation + auth dependency
│   ├── ai/                provider.py (AsyncGroq JSON mode / mock), prompts.py (schemas)
│   ├── core/              astro.py (zodiac, numerology, moon), tarot.py (deck, draw)
│   ├── services/          economy.py ($AST ledger), users.py, content.py (shared AI cache)
│   ├── api/               user.py, horoscope.py, tarot.py, dreams.py, common.py
│   └── bot/               handlers.py (/start, /stats, /send), scheduler.py (morning push)
├── static/
│   ├── index.html         built Mini App page (do not edit; edit frontend/app.html)
│   ├── chamber/           the room: ES modules, hero models, runtime images
│   ├── vendor/            three.js 0.160.0 (MIT)
│   └── img/               logo, tarot deck (webp)
├── frontend/app.html      the panel's views, API client, i18n, demo mode
├── scripts/               migrate_legacy_db.py, build_frontend.py
└── tests/test_api.py
```

## Frontend
The room (`static/chamber/main.js`) is the interface; `frontend/app.html` holds the practices' views shown in its panel (horoscope, tarot, dreams, numerology, sphere, moon, compatibility, advisor, aura and coffee photo readings, kundli, profile), the API client, i18n (ka/en/ru) and a demo backend.
- Inside Telegram it talks to the API with `Authorization: tma <initData>`.
- Opened in a normal browser (no initData) it runs in **demo mode** with sample data, so the design can be reviewed without a server.
- After editing, run `python -m scripts.build_frontend` → `static/index.html` (served at `/`) and `dist/preview.html` (standalone preview).

## Quick start (local, no Telegram, no AI costs)
```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # set ENV=development DEV_AUTH_BYPASS=true AI_PROVIDER=mock BOT_ENABLED=false
uvicorn app.main:app --reload
# open http://localhost:8000  (API docs: /docs, dev only)
pytest -q
```

## Production (recommended: Neon + Render + cron-job.org)
Step-by-step guide in Georgian: **`docs/DEPLOY.md`**. Render reads `render.yaml`; you only paste BOT_TOKEN, GROQ_API_KEY,
DATABASE_URL (Neon) and ADMIN_IDS. After deploy, send `/diag` to the bot to check every key and service.

## Production (any Docker host)
1. BotFather: `/newapp` → choose @astrogm2026bot → Web App URL = `https://<your-domain>/` → short name (put it in `MINI_APP_SHORT_NAME`).
2. Fill `.env` (`ENV=production`, real `BOT_TOKEN`, `GROQ_API_KEY`, `PUBLIC_BASE_URL=https://…`, long random `WEBHOOK_SECRET`, `ADMIN_IDS`).
3. Run behind HTTPS (Caddy/nginx/Cloudflare): `docker build -t astro . && docker run -d --env-file .env -v $PWD/data:/srv/data -p 8000:8000 astro`
   On startup the app sets the webhook and the chat menu button automatically.
4. One-time (if you have the old bot database): `python -m scripts.migrate_legacy_db /path/to/astro_bot.db`.

Run a **single** process/worker (bot dispatcher + scheduler + SQLite). Scaling out later means PostgreSQL plus moving the scheduler to its own worker.

## API (all require `Authorization: tma <initData>`)
| Method | Path | Notes |
|---|---|---|
| POST | /api/auth/verify | upsert user, referral via `startapp=ref_<id>`, returns profile + moon + economy table |
| GET / PATCH | /api/user/profile | PATCH: `lang`, `birth_date` (YYYY-MM-DD), `birth_time`, `birth_city` |
| POST | /api/user/daily-reward | 409 `already_claimed` if taken today; streak bonuses at 3/7/30 |
| GET | /api/horoscope?period=day\|week\|month&sign=Leo | shared cache per sign/period/lang; coins only for own sign |
| GET | /api/daily/energy | quote, affirmation, lucky numbers, moon |
| GET | /api/zodiac | localized 12-sign selector data |
| POST | /api/tarot/draw | `{spread: daily\|single\|three, question?}`; daily = same card all day |
| GET | /api/tarot/history | |
| POST | /api/dreams/analyze | `{text, save}` → structured analysis, saved to journal |
| GET / DELETE | /api/dreams, /api/dreams/{id} | dream journal |
| GET | /api/numerology | life path + personal year readings (cached per number/lang), +35 $AST once a day |
| GET | /api/moon/ritual | today's phase + ritual (cached per phase/day/lang), +70 $AST once a day |
| POST | /api/compatibility | `{partner_birth_date, partner_name?}` → percent + reading, +100 $AST once a day |
| POST | /api/advisor | `{message, history[≤8]}` → `{answer, follow_ups, messages_left}`, 15 questions a day |
| POST | /api/vision/aura, /api/vision/coffee | multipart `file` (≤8 MB) → reading; the photo is re-encoded, sent to the vision model inline and never stored |
| GET | /api/kundli | sidereal chart (Lahiri, whole-sign houses, nakshatra) + AI reading; birth time/city in profile enable the lagna |
| POST | /api/sphere | `{question?}` → `{answer, tone: yes\|wait\|no}`, +25 $AST up to 5× a day |

Errors: `{"detail": {"code": "...", "message": "..."}}`. Codes: `daily_quota` (429), `ai_unavailable` (503), `needs_birth_date`, `bad_sign` (400), `already_claimed` (409).

## Assets
Tarot: the full 22-card deck and the card back in `static/img/tarot/`. Zodiac signs, planets and practice icons are
code-drawn SVG (no image files). The room's runtime images and models: `static/chamber/scene/` (the painted stations), `static/chamber/img/`,
`static/chamber/hero/` (generated models and one CC0 model).
Never any text, letters or digits inside an image. Third-party assets and their licences: `docs/ASSETS.md`.

## Not yet ported from the legacy bot
Leaderboard, tasks (channel/X), admin cashout review. Mining (tap-to-earn) is parked; see ROADMAP.md.

Birth cities are geocoded with the free Open-Meteo geocoding API (no key); results are cached in the database.

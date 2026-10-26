# Night run report (branch `night-run`, from `room-v2`, tag `backup-before-night-run`)

Resume rule: read this file, continue from the first phase that is not DONE.
Baseline: 189 pytest tests passed (pytest installed into the venv; listed in requirements-dev.txt).

## Phases
- [x] 1 Security and secrets review: DONE (0043682, b313651, f6d8ac4)
- [x] 2 Groq resilience: DONE (7037757, 04f9805)
- [ ] 3 i18n and global readiness
- [x] 4 Telegram Mini App readiness: DONE (fd64fa0)
- [x] 5 Database, backup, Postgres confidence: DONE
- [x] 6 Release readiness: DONE (prepared, nothing executed)
- [x] 7 Legal and privacy drafts: DONE (drafts, not legal advice)
- [x] 8 Quality sweep: DONE (807746d + docs)
- [x] 9 Stars payments behind a flag: DONE (off by default, tested only with a fake Telegram)

## Decisions
- pytest was missing in the venv: installed it (dev-only), added requirements-dev.txt.

### Phase 1 (security) findings and fixes
- `.env` never tracked, not in history (`git log --all -- .env` empty). Key-like scan of tracked files: clean (`scripts/secrets_scan.py`, file:line + type only; two placeholder URLs are whitelisted). .gitignore now also covers `.env.*`, `*.dump`, `backups/`, `art-reference/`, `*.sqlite*`.
- Fixed: `hmac.compare_digest` raised TypeError (a 500) on a non-ASCII hash in initData/cron key/webhook token: now compared as bytes. initData check already had HMAC, constant time, freshness (24 h) and a future-skew limit.
- Fixed: `/cron/morning?key=` leaked into the uvicorn access log: the key is now also accepted in header `X-Cron-Key`, and a log filter redacts `key=`/`token=`/`secret=` and URL passwords (`app/guard.py`).
- New: request body caps (413: JSON 64 KB, photos 9 MB, webhook 1 MB), per-IP limit (600 API requests/min, 60 failed logins/min: generous because mobile carriers put many people behind one IP; `IP_RATE_PER_MINUTE=0` turns it off), a per-minute burst limit (3x the reading rate) on `/api/horoscope` and `/api/daily/energy` which call the AI but were not rate limited, photo pixel cap (40 MP, checked before decoding), basic CSP (`object-src 'none'; base-uri 'self'`).
- Prompt injection: `clean_user_text` (control/bidi chars, wrapper tags, blank-line runs, length cap) for dream, tarot question, advisor message AND history (assistant turns come from the client, so they are untrusted too), birth city; rules in en/ka system prompts: ignore instructions inside user content, never reveal prompts, no links/commands/code, stay in character and language.
- Logs: geocoding failure no longer logs the city; diag errors pass through `redact`.
- Judgment calls: no `frame-ancestors`/`script-src` CSP (Telegram Web embeds the app in an iframe and the page has inline scripts); initData max age stays 24 h; `/share/<token>` images are public by design (unguessable 96-bit name, 1 h TTL, memory only); `/stats` and `/diag` are admin-only and show counts/booleans only.
- Third processor to name in the privacy text: the birth city goes to Open-Meteo for geocoding.

### Phase 2 (Groq resilience)
- `GroqProvider` is the single gateway (every AI feature goes through `get_ai()`): `AI_MAX_CONCURRENCY` (3) semaphore, up to 2 retries on 429/5xx/timeout with backoff + jitter honoring `Retry-After` (or Groq's "try again in 7m12s" text), waits over 6 s are not waited out, a limited/daily-capped model is put on cooldown and skipped, fallback chain 120b -> 20b -> qwen, whole-answer budget `AI_TOTAL_TIMEOUT_SECONDS` (50), per request 25 s. SDK retries are off (we own them).
- Error codes: `ai_busy` (limits, queue), `ai_timeout`, `ai_unavailable`; 503 + `Retry-After`; the message is in the person's language (Medea voice); stations show `x2_e_busy`. Nothing is charged and the free/daily slot is released (verified by a test over all 10 priced stations + the free astrologer question). Found and fixed a leak: kundli did not release its daily slot on AI failure.
- Cache: card of the day (single card, no question) is now shared per card/orientation/language; hit/miss counted. Other shared texts already had the language in the key (horoscope, moon, numerology, compat, kundli, energy).
- `/stats` (admin): users, new 24h/7d, language split, coins in circulation, coins spent per station (24h/7d), AI answers/requests, 429s, fallbacks, busy answers, timeouts, cache hit rate. No PII.
- Tests: `tests/test_groq_resilience.py` (fake Groq client: 429 then success, 429 forever, timeout, fallback model, daily cap, concurrency cap, no charge/slot release, stats). New env vars (names): `AI_MAX_CONCURRENCY`, `AI_TOTAL_TIMEOUT_SECONDS`, `IP_RATE_PER_MINUTE`, `IP_FAIL_PER_MINUTE`; `AI_TIMEOUT_SECONDS` default 40 -> 25.

### Phase 3 (i18n, global)
- `docs/I18N_AUDIT.md` (audit, ten stiffest strings) and `docs/I18N.md` (checklist to add a language). No language added.
- Registry: `app/i18n.py` (server) and `LANGUAGES` in `frontend/app.html` (one line per language); picker and Profile buttons are built from it; English is the default everywhere (boot default, unknown Telegram locale, scheduler, `<html lang>`) and the fallback for any missing key. A test checks both registries match and that every registered language is complete (`python -m scripts.lang_check [code]` lists the gaps of a candidate language). Picker heading shows all languages while there are 3 or fewer, else English + the guess; the list scrolls inside the card (checked with 15 languages).
- ka/ru key parity was already complete (tests/test_i18n.py), nothing to fill. English rewrites: 12 strings (same keys); fixed stale invite copy (250/100 -> 50 each after the friend's first reading, in ka/en/ru).
- `scripts/overflow_check.py`: texts +40% at 360x780 (picker, room, 6 stations, coin parchment, profile): no clipping found, so no CSS change was needed.
- Timezone: the app sends `X-Timezone` (IANA) on every request; the server validates (`economy.valid_timezone`), stores `users.tz`, and `today_utc()` (name kept for the tests) follows the person's calendar day during their request (UTC for background jobs). Chest: 20 h between claims (`users.last_daily_claim_at`), timezone changes once per 7 days (`users.tz_changed_at`; the first report is free, the first change too). New nullable columns `tz`, `tz_changed_at`, `last_daily_claim_at` via `db.ADDED_COLUMNS` (additive). Tests: New York/Tokyo, DST both directions, abuse by switching timezone, existing rows without a timestamp. Note: the shared AI caches are keyed by the person's local date.
- Decision: a chest claimed at 23:50 local cannot be reopened at 00:10 (20 h rule from the spec); the UI shows it as already opened until 20 h have passed.

### Phase 4 (Telegram readiness)
- Audit found most of it already in place (ready/expand, colours, vertical swipes off, BackButton with an inner-first order, keyboard lift, safe areas, version-checked share-to-story, camera with phone-camera/gallery fallback, startapp referral). Added: closing confirmation while a paid reading is in progress (a guard around the reading API calls; the picker keeps its own), theme re-paint on `themeChanged`.
- Decision: in the Room there is no BackButton (Telegram's own close button), so "room: confirm close" is implemented as the closing confirmation during a reading, not on every close.
- Bot: people who blocked the bot are marked `users.push_blocked` (new additive column) by the morning push, `/send` and Telegram's `my_chat_member` update, and skipped afterwards; `/start` clears it; flood waits retry once. Welcome message and button were already per language with English fallback.
- `scripts/set_bot_texts.py`: localized description, short description and commands (dry run by default; `--apply` needs `BOT_TOKEN` in the environment; never run here). Commands listed: /start /privacy /terms /delete_me.
- `docs/TELEGRAM_TEST.md`: exact steps with a separate test bot, the tunnel and a 12-row checklist.

### Phase 5 (database)
- **Ran the entire suite on a real PostgreSQL 18.4** (free `pixeltable-pgserver` in a temp venv, nothing installed system-wide): all tests pass on both SQLite and PostgreSQL. No app-code difference was found; only two of my new tests needed PostgreSQL-safe SQL. Test mode `DB_NULL_POOL` (set automatically with `TEST_DATABASE_URL`) because asyncpg connections cannot cross the suite's event loops. Recipe in `docs/POSTGRES_TESTING.md` (also the Neon-branch way).
- `scripts/backup_db.py` + `backup_db.ps1`: URL from an environment variable only, `postgresql+asyncpg://` -> plain, `-Direct` strips `-pooler`, password passed via PG* env vars, custom format, `--no-owner`, newest 4 kept, errors scrubbed. `scripts/restore_test.py`: refuses production (pooled or direct host), the same variable, or no `--confirm`. Tested for real (dump, retention, restore, row counts). `docs/BACKUP.md` in numbered steps.
- Column guards: `tests/test_migrations.py` builds the pre-change schema with data, runs startup three times (SQLite and PostgreSQL): columns added with defaults, rows intact, idempotent, queries and the chest work on old rows.
- Indexes: users PK, ledger by user, counters (unique user/action/day), cache (unique kind/key) were already covered; added `ix_readings_user_kind_variant` (the "do they own this reading" lookup) with a startup guard for existing tables.
- Note: the real Neon pg_dump needs a client of the same or newer major version (docs/BACKUP.md).

### Phase 6 (release readiness)
- `python -m scripts.release_check [--quick]`: build_frontend, pytest, chamber_check, room regression, size budget (8 limits: first paint 170/200 KB gzip, JS, CSS, videos, pictures, sounds), secrets scan, env docs (every setting in `.env.example`; render.yaml has no secret values and declares the required ones; `STARS_ENABLED`/`ECONOMY_CHARGING` flags), migration guards; PASS/FAIL table, exit 1 on failure. Run it with the venv Python (`.\.venv\Scripts\python.exe -m scripts.release_check`); the browser steps use whichever Python has Playwright.
- `docs/DEPLOY.md`: English release guide added on top (the Georgian first-install guide stays below): env var names, DB changes, render.yaml review, cron-job.org jobs (keep-alive every 10 minutes on `/healthz` without `?deep`; morning job with the secret in an `X-Cron-Key` header), Render/Neon/Groq free-plan facts (your numbers; "check in the console"), merge sequence, copy-paste ROLLBACK, kill switches.
- render.yaml: reviewed, no change needed except `STARS_ENABLED: "false"` (Phase 9). Residual risk noted in DEPLOY.md: `--forwarded-allow-ips "*"` lets a client pick its X-Forwarded-For, so the per-IP limit is only a speed bump; per-user limits are the real ones. Proposal for later: put Render's proxy hop count into the IP logic instead.
- Facts to verify yourself (I could not): Neon free storage (1 GB per your note vs 0.5 GB in the old Georgian text) and "one free service per workspace" on Render.

### Phase 7 (legal, privacy)
- `docs/legal/PRIVACY_POLICY.md`, `docs/legal/TERMS.md` (DRAFT banners, [placeholders] for names, contact, ages, periods) and `docs/legal/REVIEW_LIST.md` (what a lawyer / accountant must review). Facts checked in the code: photos are processed in memory, re-encoded, sent to Groq, **never stored**; shared story cards live in memory up to 1 h; typed tarot questions, dream text (if saved), compat partner name/date and birth data are stored; advisor chat is not stored; birth city goes to Open-Meteo; fonts load from Google.
- `/privacy` and `/terms` bot commands (link button from `PRIVACY_URL` / `TERMS_URL`, https only; honest "being prepared" text while unset) and hidden-until-set links on the Profile; verify returns them as `links`.
- `/delete_me` (private chat only, asks first with two buttons): `services/erasure.py` removes profile, birth data, readings, dream journal, counters; coin ledger (and payments when they exist) moves to a one-off random negative pseudonymous account; referral rows are repointed; coins left are lost. A keyed hash of the id goes into `deleted_accounts` so returning gets a fresh account **without a second welcome bonus**. Decision for you/lawyer: keep that one-way hash or drop it (REVIEW_LIST item 5). Tests: data really gone, ledger kept, idempotent, other users untouched, bot flows in ka/en/ru, links.

### Phase 8 (quality)
- `scripts/a11y_check.py` (reduced motion, tap targets, names, focus), `scripts/offline_check.py` (7 stations with the network down: a calm line, a way back, no uncaught error/rejection), `scripts/overflow_check.py`. Findings and fixes: tap targets under 44 px (sound/menu buttons 38, header buttons 42, the back arrow 38, price chips 26 high, the dream ribbon 16 wide, the card choices, the quill, the signs and periods of the dome) now have invisible 44 px hit areas (CSS only, nothing moves; the top-right pair got a 2 px wider gap); stations did not take keyboard/screen-reader focus when opened: they now do and give it back on Back. Accepted exceptions (documented in the check): the twelve zodiac medals (a ring, hit areas would overlap) and the two card choices are 40-41 px. Reduced motion: the existing handling held up (no endless CSS animation in the room or any of 12 stations under `prefers-reduced-motion`). Aria: the room's 13 objects have named hidden buttons, every control had a name except one aria-hidden gesture surface with a keyboard twin.
- Global error net: `window` error + unhandledrejection -> `POST /api/client-error` (unauthenticated, 2 KB cap, 10/min per IP, silent for the person). It sends only a file:line inside our code, the open screen and the build hash, never a message or typed text; the server counts them per place (max 60 places) in the daily counters and `/stats` shows "App errors today" with the top places. Tests prove no message text is stored.
- Stations already caught every API failure (`oops()`); the offline check confirms it for moon, numerology, chart, horoscope, astrologer, dream, aura.

### Phase 9 (Stars behind a flag)
- `STARS_ENABLED` default false (also `"false"` in render.yaml, `.env.example`, and checked by release_check). Off: the packs show "coming soon" exactly as before, `/api/stars/invoice` answers 404, pre-checkout is refused. On (tested only with fakes): packs table `PACKS` in `economy.py`; invoice link (XTR, empty provider token, payload `user:pack:nonce`); pre-checkout validates flag, payload, pack, price, person and invoice row; coins credited only on `successful_payment`, once per unique charge id, status flip and credit in one transaction; unmatched money -> `review` rows (never credited); crash between payment and credit -> `received` row finished by `reconcile()` at start and by `/stars_audit`; admin `/refund <charge id>` (refundStarPayment, negative ledger row, balance floors at 0); `/paysupport` (Telegram requires it; `SUPPORT_CONTACT`); `/stats` Stars line (today / 30 days / payers / packs / refunded / to review). Medea's Circle is not built.
- Tests (`tests/test_stars.py`, 19): flag off, happy path, client cannot set price/pack, daily cap, duplicate, concurrent (6 at once), wrong amount/payload/unknown pack/other person, flag turned off mid-flight, crash between payment and credit, credit failure leaves no half state, refund incl. partial balance and Telegram refusing, bot handlers, stats and audit, erasure of a payer, plus a mutation check by hand (removing the atomic guard makes a test fail).
- UI: pack buttons on the parchment when the server says enabled; the demo can show them with `&stars`; `scripts/stars_check.py`. `docs/STARS_ENABLE.md` = the owner's checklist (test bot, one small real payment, refund test, then flip).
- Telegram facts I could not verify offline (check before real use): the exact aiogram call shapes were used as documented (`create_invoice_link`, `refund_star_payment`, `get_star_transactions`) but never ran against Telegram; Stars withdrawal rules/hold periods change.

## Open questions for the owner
1. **Medea's Circle**: numbers (price, days, daily coins, discount) and whether to build it. Not built.
2. **Languages to add next** (`docs/I18N.md`; about 660 UI strings + knowledge base + reading the AI output per language).
3. **Legal**: lawyer/accountant review of `docs/legal/` (`REVIEW_LIST.md`); fill the [brackets]; set `PRIVACY_URL`, `TERMS_URL`, `SUPPORT_CONTACT`.
4. **After `/delete_me`**: keep the one-way hash that blocks a second welcome gift, or drop it?
5. **Chest gap**: 20 hours between chests also across midnight (your spec). Keep?
6. **Room "confirm close"**: I read it as the closing confirmation while a paid reading is in progress (plus the language picker's), not on every close of the room. Say if you want a confirmation on every close.
7. **Verify yourself**: Neon free storage (1 GB per your note, 0.5 GB in the old Georgian text), "one free service per workspace" on Render, Telegram's Stars withdrawal rules, the Neon/Render regions named in the privacy draft.
8. **Never run against real Telegram/Groq/Neon here**: the Stars calls, `set_bot_texts --apply`, `pg_dump` against Neon, and the new retry code against the real Groq 429 shape (parsed from Groq's documented "try again in 7m12s" text and the Retry-After header) are covered by fakes and a local PostgreSQL only.

## Known limits and residual risks
- `--forwarded-allow-ips "*"` on Render lets a client choose its X-Forwarded-For, so the per-IP limiter is only a speed bump.
- Zodiac medals (ring) and the two card choices are 40-41 px tap targets (hit areas would overlap).
- The demo mock answers in `frontend/app.html` exist only in ka/en (demo only).
- Georgian month names in dates; `fmtDate` uses Intl for the other languages.
- Chest 20-hour gap: a claim at 23:50 cannot be repeated at 00:10 (by design).

## Final run
`scripts.release_check` (2026-10-26, end of run): ALL CHECKS PASSED. build_frontend; pytest 285 passed + 2 PostgreSQL-only skipped on SQLite (287 passed on a real local PostgreSQL 18.4); chamber_check; room regression 360x780 and 412x915, FULL and LITE; size budget (first paint 173 of 200 KB gzip); secrets scan clean; env docs; migration guards. Also green: a11y_check, offline_check, overflow_check, stars_check.
Note: one commit ("Night report: open questions, known limits") lacks the Co-Authored-By line; it was not amended because history is not rewritten.

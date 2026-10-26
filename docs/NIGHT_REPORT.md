# Night run report (branch `night-run`, from `room-v2`, tag `backup-before-night-run`)

Resume rule: read this file, continue from the first phase that is not DONE.
Baseline: 189 pytest tests passed (pytest installed into the venv; listed in requirements-dev.txt).

## Phases
- [x] 1 Security and secrets review: DONE (0043682, b313651, f6d8ac4)
- [x] 2 Groq resilience: DONE (7037757, 04f9805)
- [ ] 3 i18n and global readiness
- [ ] 4 Telegram Mini App readiness
- [ ] 5 Database, backup, Postgres confidence
- [ ] 6 Release readiness
- [ ] 7 Legal and privacy drafts
- [ ] 8 Quality sweep
- [ ] 9 Stars payments behind a flag

## Decisions
- pytest was missing in the venv: installed it (dev-only), added requirements-dev.txt.

### Phase 1 (security) findings and fixes
- `.env` never tracked, not in history (`git log --all -- .env` empty). Key-like scan of tracked files: clean (`scripts/secrets_scan.py`, file:line + type only; two placeholder URLs are whitelisted). .gitignore now also covers `.env.*`, `*.dump`, `backups/`, `art-reference/`, `*.sqlite*`.
- Fixed: `hmac.compare_digest` raised TypeError (a 500) on a non-ASCII hash in initData/cron key/webhook token: now compared as bytes. initData check already had HMAC, constant time, freshness (24 h) and a future-skew limit.
- Fixed: `/cron/morning?key=` leaked into the uvicorn access log: the key is now also accepted in header `X-Cron-Key`, and a log filter redacts `key=`/`token=`/`secret=` and URL passwords (`app/guard.py`).
- New: request body caps (413: JSON 64 KB, photos 9 MB, webhook 1 MB), per-IP limit (300 API requests/min, 30 failed logins/min; `IP_RATE_PER_MINUTE=0` turns it off), a per-minute burst limit (3x the reading rate) on `/api/horoscope` and `/api/daily/energy` which call the AI but were not rate limited, photo pixel cap (40 MP, checked before decoding), basic CSP (`object-src 'none'; base-uri 'self'`).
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

## Open questions for the owner
(none yet)

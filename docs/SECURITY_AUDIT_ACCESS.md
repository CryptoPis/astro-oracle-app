# Access control and business-logic audit (2026-12-03)

Scope: every route in `app/` (14 routers, webhook, cron, health, pages), the bot's admin commands, the economy, referrals,
Stars. Tests: `tests/test_access_control.py` (28 tests; the race tests fire 20-50 requests at once with `asyncio.gather`).
No schema change, no migration.

## Fixed

| # | Where | Weakness | Sev. | Fix | Test |
|---|---|---|---|---|---|
| 1 | `services/economy.py` `bill` / `_settle` | Check-then-charge: the balance was checked before the reading and taken after it. Parallel requests (different readings, or the same reading in another worker) all passed the check; when the late charge found the coins gone it only logged, so the reading was free. Measured before the fix: 10 of 20 parallel dream readings delivered on 20 coins. | High | The price is held up front by one conditional `UPDATE users SET astro_coins = astro_coins - p WHERE ... AND astro_coins >= p` (committed; 402 if 0 rows). The ledger row is written on success; a failed or cancelled reading gets the hold back. | `test_parallel_paid_readings_never_exceed_the_balance`, `test_parallel_different_readings_share_one_balance`, `test_a_held_price_is_given_back_when_the_reading_fails` |
| 2 | `services/users.py` `apply_referral` | A friend could `/delete_me` and come back through the same `ref_` link as a "new" user: the inviter was paid 50 coins again on every cycle (unlimited coins for colluding accounts). | Medium | No referral for an id in `deleted_accounts` (the existing keyed hash). | `test_deleting_and_returning_does_not_pay_the_invite_again` |
| 3 | `security.py` `validate_init_data` | `INIT_DATA_MAX_AGE=0` (or negative) turned the `auth_date` expiry off. | Low | 0 or less means the 24 h default. | `test_zero_max_age_does_not_disable_expiry` |
| 4 | `services/users.py` `upsert_user` | A new person's first requests at once: one failed with a unique violation (500). The bonus was still paid once. | Low | One retry after the rollback. | `test_parallel_first_logins_give_one_welcome_bonus` |

## Checked and sound (now covered by tests)

- Identity: `Authorization: tma <initData>`, HMAC-SHA256 with `HMAC("WebAppData", BOT_TOKEN)`, sorted data-check string
  without `hash`, `hmac.compare_digest`, `auth_date` required, 24 h max age, 60 s future skew. Every `/api/` route except
  `/api/client-error` (PII-free counts, per-IP limit) depends on it (`test_every_api_route_requires_verified_init_data`).
  The referrer comes only from the signed `start_param`. No route reads a user id from the body, query, path or headers.
- IDOR: dreams (list/delete), tarot history/collection, readings, wallet are all filtered by the verified id.
- Claims: chest (one conditional UPDATE + 20 h gap), quests (`action_counters` unique key), story share (same),
  referral payout (conditional `rewarded` flip), Stars (status flips + unique charge id), free daily uses: parallel tests
  grant each exactly once.
- Admin: every admin bot command has `F.func(is_admin)` = sender id in `ADMIN_IDS` (the sender id comes from Telegram via the
  secret-checked webhook). There is no HTTP admin route. Cron and webhook use `hmac.compare_digest`; an empty secret refuses.
- Methods: every route declares its methods; POST/PATCH/DELETE routes answer 405 to GET; no method-override middleware; no
  catch-all route.

## Fixed later

- `GET` on `/cron/morning` with `?key=` (fixed 2026-12-05): the route takes POST with the secret in the `X-Cron-Key` header
  and never reads `?key=` on POST. GET still works only while `CRON_ALLOW_GET=true` (the default, so the running
  cron-job.org job keeps working) and logs a warning; with `CRON_ALLOW_GET=false` GET is 405. Owner: switch the job to
  POST + header, then set `CRON_ALLOW_GET=false` in Render.

## Not fixed

| Finding | Sev. | Why not fixed here |
|---|---|---|
| State-changing GETs: `GET /api/horoscope` (week/month charge coins), `/api/numerology`, `/api/kundli` (charge coins), `/api/moon/ritual`, `/api/daily/energy` (quotas, referral payout). | Low | Auth is a header, not a cookie, so a link, prefetch or CSRF cannot trigger them. Moving them to POST needs the frontend changed in `static/index.html`, `static/chamber/*2.js` and `static/next/` plus a rebuild. Suggested order: add POST next to GET, switch the frontend, then drop GET. |
| Story-share reward depends on the client flag `purpose=story`. | Low | Telegram gives no callback for a posted story. Capped at 10 coins once a day. |
| `economy._inflight` (double-tap guard) is per process. | Info | No longer protects money (fix 1); with more workers a double tap makes two readings, both paid. |

## Proposed SQL (for the owner to approve; not applied)

Defense in depth: the database itself refuses a negative balance, whatever a future code path does.

```sql
ALTER TABLE users ADD CONSTRAINT users_astro_coins_nonneg CHECK (astro_coins >= 0) NOT VALID;
ALTER TABLE users VALIDATE CONSTRAINT users_astro_coins_nonneg;   -- fails if a row is already negative: check first
-- SELECT telegram_id, astro_coins FROM users WHERE astro_coins < 0;
```

## Outside the four points (not fixed)

- `render.yaml` starts uvicorn with `--proxy-headers --forwarded-allow-ips "*"`: `request.client.host` comes from the
  client-controlled `X-Forwarded-For`, so the per-IP limits (all API, failed logins, `/api/client-error`) can be dodged
  by sending a new value each time. The per-user AI limits are unaffected.
- `/canary` and `/next` are "owner-only" by obscurity: the pages are public (as are their files under `/static/`). They hold
  no privileged API (the APIs behind them check initData as usual), but they show unreleased UI.
- A paid reading whose final commit fails after the ledger row is added keeps the held coins without a ledger row (rare).
- `/cron/morning` has no once-a-day guard: each valid call sends the morning push to everyone again.
- With `WEBHOOK_SECRET` set but `BOT_ENABLED=false`, a correctly signed webhook call ends in a 500 (`app.state.bot` missing).
- `ENV=development` + `DEV_AUTH_BYPASS=true` logs anyone in as `DEV_USER_ID` without initData; nothing stops these two being
  set on Render by mistake. A startup refusal when `PUBLIC_BASE_URL` is https would close that.

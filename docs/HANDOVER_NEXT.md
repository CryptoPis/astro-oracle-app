# Handover: where things stand and what comes next

Written at the end of the night run (2026-10-26). The full log with commit hashes and decisions is `docs/NIGHT_REPORT.md`.

## State of the branches
- `main`: the old live version. **Untouched.** Merging to it redeploys production at once.
- `room-v2`: the new room (the owner's branch, not changed by the night run). Tag `backup-before-night-run` marks its tip.
- `night-run` (this branch): `room-v2` plus the night's work. **Not merged into `room-v2` or `main`; nothing pushed or deployed.** Review it commit by commit (`git log --oneline backup-before-night-run..night-run`).
- Everything is additive: new columns are nullable or defaulted and are added at startup, no table is dropped (`docs/DEPLOY.md` section 2).

## How to phone-test (local; never LAN http)
```powershell
cd D:\AST\astro-oracle-app
.\.venv\Scripts\python.exe -m scripts.build_frontend
$env:BOT_ENABLED="false"; $env:DATABASE_URL="sqlite+aiosqlite:///./data/test_fresh.db"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
# second window:
cloudflared tunnel --url http://127.0.0.1:8000
```
Check first whether you already run a server on port 8000. This opens the app with the production bot's token **disabled**.
For real Telegram behaviour (BackButton, camera, keyboard, share, referral link, blocking the bot) use a **separate test bot**: `docs/TELEGRAM_TEST.md`.

## What is switched off (on purpose)
| Flag | Default | Effect |
|---|---|---|
| `STARS_ENABLED` | false (also in `render.yaml`) | coin packs show "coming soon"; no invoice endpoint; pre-checkout refused. Enable only through `docs/STARS_ENABLE.md` |
| `PRIVACY_URL`, `TERMS_URL` | empty | links hidden; `/privacy` and `/terms` say "being prepared" |
| `SUPPORT_CONTACT` | empty | `/paysupport` says support is being set up |
| `ECONOMY_CHARGING` | true | the kill switch: false = every reading free |
| Medea's Circle | not built | only shown as "coming soon" text; approved numbers in `economy.CIRCLE_*`: 299 Stars / 30 days, +20 coins daily, −30%, 15 free astrologer questions a day |

## Open decisions for the owner
1. **Medea's Circle:** numbers approved (recorded in `economy.CIRCLE_*`); whether to build it.
2. **Languages to add next** (`docs/I18N.md`): each is about 660 UI strings, the knowledge base and a read-through of the AI's output.
3. **Legal:** a lawyer and an accountant must review `docs/legal/` (list: `docs/legal/REVIEW_LIST.md`): controller, ages, retention periods, refunds, Stars income/VAT. Fill the [brackets], then publish and set the URLs.
4. **After `/delete_me`:** keep the one-way hash that prevents a second welcome gift, or drop it?
5. **Chest rule:** a chest cannot be reopened within 20 hours even across midnight (from your spec); say if the gap should be shorter.
6. **Facts to verify yourself:** Neon free storage (1 GB per your note vs 0.5 GB in the old Georgian text), "one free service per workspace" on Render, Telegram's current Stars withdrawal rules, the Neon and Render regions named in the privacy draft.
7. **Real Telegram untested here:** the Stars calls (`create_invoice_link`, `refund_star_payment`, `get_star_transactions`) ran only against fakes.

## Next steps in order
1. Review `night-run`; run `.\.venv\Scripts\python.exe -m scripts.release_check` (about 15 minutes) and the phone test above.
2. Test-bot session (`docs/TELEGRAM_TEST.md`), including blocking the bot and the closing confirmation during a reading.
3. Legal pass, publish policy/terms, set `PRIVACY_URL`, `TERMS_URL`, `SUPPORT_CONTACT` on Render.
4. Backup (`docs/BACKUP.md`) and a restore test; when you say "approved": the merge sequence in `docs/DEPLOY.md` section 5 (rollback in section 6).
5. Watch `/stats` for a week (429s, fallbacks, cache hit rate, app errors). Tune `AI_MAX_CONCURRENCY`, caps and caches from real numbers.
6. Coin packs: `docs/STARS_ENABLE.md`.
7. Later: Circle, more languages, the Georgian month names in dates, voice, achievements (ROADMAP ideas).

## Useful facts for the next session
- Python scripts with backslashes: write them with the Write tool; Bash heredocs collapse `\\`.
- The browser checks use the system Python (it has Playwright): `python -m scripts.chamber_check`, `python -m scripts.room2_stations --check`; do not rebuild the frontend while they run.
- Hot paths: `economy.bill()` (charge only after `b.ok()`), `provider.GroqProvider._request()` (retries), `stars.apply_received()` (the one place coins are credited for a purchase).
- A throwaway local PostgreSQL for the suite: `docs/POSTGRES_TESTING.md`.

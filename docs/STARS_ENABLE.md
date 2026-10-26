# Turning on coin packs (Telegram Stars)

**State today:** built, tested with a fake Telegram, and **off** (`STARS_ENABLED=false` in `render.yaml`). With it off the
packs show "coming soon", `POST /api/stars/invoice` answers 404, and the bot refuses any pre-checkout. Medea's Circle and
subscriptions are **not built** and not for sale.

| What | Where |
|---|---|
| Packs (50/150/400/1000 stars -> 100/330/950/2600 coins) | `PACKS` in `app/services/economy.py` (the only place amounts live) |
| Invoice, pre-checkout, credit, refund, audit | `app/services/stars.py`; bot handlers in `app/bot/handlers.py`; route `app/api/stars.py` |
| Table | `payments` (unique `telegram_payment_charge_id`) |
| Buttons | the "not enough coins" parchment (`station2.js`) |

How a purchase is made safe: the server creates the invoice with its own price (currency `XTR`, empty provider token, payload
`user:pack:nonce`); the bot only lets a payment through when pack, price, person and invoice match; coins are credited only
when Telegram reports `successful_payment`, once per charge id (duplicates, simultaneous updates and a crash between payment
and credit are all handled: a half-finished payment is finished at the next start or by `/stars_audit`); unmatched money is
kept as `review` and never credited; `/refund <charge id>` (admins) refunds the Stars and takes the coins back, never below 0.

## Before you flip it (once)
1. **Lawyer and accountant:** `docs/legal/REVIEW_LIST.md` (coins as virtual items, refunds, VAT on digital goods, how Stars are paid out to you; Telegram's current terms for Stars withdrawal).
2. Fill in `docs/legal/TERMS.md` section 5 (refund window) and publish the Privacy Policy and Terms; set `PRIVACY_URL`, `TERMS_URL`.
3. Set `SUPPORT_CONTACT` (an @username or email): Telegram requires bots with payments to answer `/paysupport`.
4. `python -m scripts.release_check` is green and `docs/BACKUP.md` backup taken.

## Test with a SEPARATE test bot first (`docs/TELEGRAM_TEST.md`)
5. Run the app against the test bot with `STARS_ENABLED=true` (and `SUPPORT_CONTACT`).
6. Open the app, run a reading until the "not enough coins" parchment shows: the four packs are now **buttons**.
7. **One small real payment:** the 50-star pack from your own account. Telegram opens its payment sheet; after paying the coins appear within seconds and the bot says "+100 coins are yours".
8. Check as admin: `/stats` shows the Stars line (today / 30 days / payers / packs); `/stars_audit` lists the latest charge ids and "Not in the database: 0".
9. **Refund test:** `/refund <the charge id from /stars_audit>`. Expect "Refunded", the coins gone from the balance (never below 0), the Stars back in your account. Run `/refund` with the same id again: "Already refunded".
10. Kill-switch test: set `STARS_ENABLED=false`, restart: the buttons turn back into "coming soon" and a new payment is refused.

## Then production
11. Take a backup (`docs/BACKUP.md`). In Render -> Environment set `STARS_ENABLED` to `true` (and `SUPPORT_CONTACT`). The service restarts; no build.
12. Repeat steps 6-9 once with the 50-star pack on the real bot (your own account), refund it.
13. Watch `/stats` daily for a week. "N to review" means money arrived that did not match a pack: look at those rows (`payments.status='review'`, the `note` column) and refund or credit by hand.

## If something is wrong
- Set `STARS_ENABLED=false` (buttons gone, no new invoices). Payments already taken are still credited when Telegram reports them.
- A buyer says "I paid, no coins": `/stars_audit` (finishes any half-done payment and lists charges the database does not know), then `/refund` if needed.
- Do **not** edit balances by hand without a ledger row; every coin movement goes through `coin_transactions`.

# Economy proposal (Phase 3, step 1) — for owner approval

Status: proposal only, nothing built. Prices are the approved ones; numbers marked *(proposed)* are mine.

## 1. What the code does today

The economy is **earn-only**: every station *pays* coins, nothing costs coins.

| Piece | Today | Where |
|---|---|---|
| Ledger | `credit()` updates `users.astro_coins` + writes a `coin_transactions` row (amount, reason) | `app/services/economy.py:47-52`, `app/models.py:51-58` |
| Daily counters | `action_counters` (user, action, day) with atomic `bump_counter` / `release_counter` | `economy.py:55-76`, `models.py:61-71` |
| Welcome | 250 coins on first open | `economy.py:16`, `app/services/users.py:50` |
| Chest | 50/day + streak 3/7/30 → 100/300/1000, weekly frost "freeze" | `economy.py:17-18,119-148`, `app/api/user.py:53-60`, `static/chamber/gift2.js:15` |
| Referral | 250 inviter + 100 friend, **paid instantly on join** | `economy.py:19-20`, `users.py:27-38` |
| Station rewards | 20–100 coins per reading, 1–5×/day (`mine_<action>`) | `economy.py:23-28,90-100` |
| AI cost caps | per-day hard caps (tarot 10, advisor 15, vision 8…) | `economy.py:31-32,86-87` |
| Quests, share reward, Stars, Premium | none. `users.is_premium` = **Telegram** Premium flag | `models.py:27`, `users.py:58` |
| Admin | `/stats`: users, coins in circulation, languages | `app/bot/handlers.py:49-57` |

Per station (11 = 10 on the ring + horoscope, `static/chamber/stations.js:5-19`):

| Station | Today | Where |
|---|---|---|
| Tarot | day card 1/day free; single/three → AI cap 10; earns 50 (3×/day) | `app/api/tarot.py:36-41,68` |
| Sphere | no AI (hand-written answers), 50/day, earns 25 (5×) | `app/api/practices.py:54-57` |
| Moon ritual | shared cache, earns 70 (1×) | `app/api/practices2.py:31-41` |
| Astrologer | AI cap 15, earns 50 (3×) | `practices2.py:105-123` |
| Dream | AI cap 10, earns 50 (3×) | `app/api/dreams.py:25-45` |
| Numerology | shared cache, earns 35 (1×) | `practices.py:38-40` |
| Natal chart / kundli | cache per chart, AI cap 5, earns 100 (1×) | `app/api/kundli.py:42-52` |
| Compatibility | cache per sign pair, earns 100 (1×) | `practices2.py:79-82` |
| Aura / coffee | vision cap 8; refused photo releases the slot, earns 60/50 | `practices2.py:157-174` |
| Chest | see above | `gift2.js` |
| Horoscope | own sign earns 20 per period; other signs nothing | `app/api/horoscope.py:46-63` |

Good already: AI errors and refused photos release the quota (`tarot.py:52`, `practices2.py:165-170`), rewards come after the AI answer.

## 2. Prices (server config only, one dict `PRICES` in `economy.py`)

| Station | Free | Paid |
|---|---|---|
| Horoscope | own sign, day | week 10, month 20 (once per period, reopen free) |
| Tarot | day card (1 card) | 3 cards 15; single card question 5 *(proposed)* |
| Sphere | 1/day | each extra 5 |
| Astrologer | 1 question/day | each extra question 10 |
| Moon | phase + ritual | — |
| Dream | — | 20 |
| Numerology | — | full reading 20 (once, reopen free) |
| Natal chart / kundli | — | 60 (once per birth data, reopen free) |
| Compatibility | — | 25 per partner |
| Coffee / aura photo | — | 30; refused photo or AI error = 0 |
| Chest | daily | — |

## 3. Earning (all through `credit()`, each with its own reason)

- Welcome **100** once (`welcome`).
- Chest **10–25** random, weighted low *(proposed: avg ≈ 14)*; streak bonus day 3 **+15**, day 7 **+40**, day 30 **+150** *(proposed)*; frost freeze kept.
- Invite **50 + 50**, paid when the friend completes a first reading (any station, free counts). Referral row stays pending until then.
- One-time quests: join channel **30** (bot checks `getChatMember`), full profile **20** (birth date, time, city).
- Share to story **10**, once/day.
- One-time rewards use an `action_counters` row on a fixed day (`once:quest_channel`, day 2000-01-01), same trick as the freeze (`economy.py:103-105`): the unique key blocks double claims, no new table.

## 4. Change list versus the code

1. Remove `COIN_REWARDS` / `REWARD_LIMITS` / `grant_action_reward` payouts; add `PRICES`, `FREE_DAILY`, and `charge()`.
2. `WELCOME_BONUS` 250→100, `DAILY_LOGIN_REWARD` 50→random 10–25, `STREAK_REWARDS` → 15/40/150.
3. Referral: credit moves from join (`users.py:36-37`) to the friend's first reading; add `referrals.rewarded_at` via `db.ADDED_COLUMNS`.
4. New: quests, share reward, `/api/user/init` sends `prices` + `free_today` instead of `action_rewards` (`user.py:27-30`).
5. Front: `gift2.js:15` fallback, the reward glint in `station2.js:124-128` becomes a quiet "−15" ink mark.
6. **Existing balances kept as they are** (no reset, no conversion). Old `mine_*` rows stay in the ledger; the history is untouched.

Server rules:
- Prices live only in server config; the client shows what `/init` sends and never sends a price.
- Flow: free slot? (`bump_counter("free:<station>", 1)`) → else balance ≥ price or **402 `not_enough_coins`** → AI call → on success `UPDATE … SET astro_coins = astro_coins - price WHERE astro_coins >= price` + ledger row `spend_<station>`.
- AI error or refused photo: no charge, free slot released (existing pattern).
- Re-opens of a paid result (natal, numerology, week/month horoscope) are free: the stored `Reading` is the receipt.
- `AI_DAILY_CAPS` stay as a cost guard even for paid use.

## 5. How it looks

- At the start of each ritual, one small gold coin with the price next to Medea's prompt; when the free slot is open it reads **"free today"** in the same place. No price lists, no pop-ups.
- **Not enough coins**: Medea unrolls a parchment: "The candles need more gold." Three wax-sealed sections: coin packs (Stars), Medea's Circle, and free ways (chest, invite, quests, share) with what each still gives today. One tap closes it back into the ritual.

## 6. Stars plan (not built in this phase)

- Packs: 50 / 150 / 400 / 1000 Stars → 100 / 330 / 950 / 2600 coins.
- **Medea's Circle**: 299 Stars / 30 days: +20 coins daily (taken from the chest, so the person opens the app), −30% prices, 15 free astrologer questions a day (approved numbers; `economy.CIRCLE_*`). Stored in a new `users.circle_until`; `is_premium` stays Telegram's flag.
- Flow: server `createInvoiceLink` (currency `XTR`, empty provider token; Circle with `subscription_period` 30 days) → `Telegram.WebApp.openInvoice` → bot answers `pre_checkout_query` (checks payload/price) → on `successful_payment` credits coins.
- New `payments` table, unique on `telegram_payment_charge_id`: a repeated update credits nothing (idempotent).
- Refunds: admin command calls `refundStarPayment` and writes a negative ledger row; balance may go to 0, not below.
- `/stats` adds Stars revenue today / 30 days, paying users, and coins spent per station.

## 7. Risks and open questions (with my recommendation)

1. **Old balances.** Some users hold hundreds or thousands from the earn model. *Recommend: keep them; check `/stats` first; no cap.*
2. **Repeat charges on reopen.** *Recommend: one charge per result (per birth data, per period, per partner); reopen free.*
3. **Unlisted prices**: tarot single-card question, other-sign horoscopes. *Recommend: single card 5, other signs free (shared cached text).*
4. **Chest and streak amounts.** *Recommend: random 10–25 weighted low, streak +15/+40/+150.*
5. **Circle vs packs.** 299 Stars gives ~600 coins plus 30% off, less than the 1000-Star pack. *Recommend: keep the +20 tied to the daily chest so it rewards return visits; watch revenue for a month.*
6. **Telegram rules.** Digital goods must be sold in Stars and coins must never be withdrawable; the legacy "$AST" name sounds like a token. *Recommend: show "coins" in the UI and never offer cash-out.*

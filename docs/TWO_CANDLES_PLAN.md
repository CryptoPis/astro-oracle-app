# Two candles: compatibility with a friend through a link (plan, not built)

Status: plan only, 2026-12-07, branch `two-candles` from `origin/main` 164a57c. Nothing here is implemented.
Needs the owner's yes for: the new table (schema change), the deep-reading price and who pays, and what the friend may see
(section 3.4).

**The loop:** I light my candle and send a Telegram link. My friend opens the Mini App from it, enters a birth date (a new
person goes through the normal language picker and onboarding first), lights the second candle, and we both see a
**free** compatibility percent with a short text. A deeper reading costs coins. The inviter gets a bot message when the
second candle is lit. A new friend also counts as an invite (the existing 50 + 50 coins after their first reading), and
the free result *is* that first reading, so the reward lands at once.

---

## 1. What exists and is reused

| Piece | Where | Reuse |
|---|---|---|
| Percent from two signs | `app/api/practices2.py` `compat_percent(a, b)` (element base + aspect bonus, 35..97) | As is. The free result is the same number the scroll station gives, so the two never disagree. |
| Compatibility text | `app/ai/prompts.py` `compat_prompt`, `CompatAI` (title, summary, areas[]); cached by `cached_ai(session, "compat", f"{a}:{b}:{lang}")` | Free part = `title` + `summary` of the same cached reading: at most 78 sign pairs x 3 languages AI calls ever, so the free result costs almost nothing. |
| Paid reading | `app/services/economy.py` `bill()` (hold before work, settle on `ok()`, give back on error, `InProgress` on a double tap, `NotEnoughCoins` -> 402 with the parchment), `PRICES`, `AI_DAILY_CAPS`, `owns()` | New item `compat_pair` in `PRICES`; ownership by a `Reading(kind="compat_pair", variant=<pair id>)` row, exactly like `compat` owns `p:<date>`. No new payment code. Stars stay behind `STARS_ENABLED` and only sell coin packs, as today. |
| Rate limits | `app/api/limits.py` `ai_rate_limit` / `ai_burst_limit`; `economy.bump_counter` / `release_counter` (per-user daily counters with a unique key) | Daily caps for creating and joining pairs (`candle:new`, `candle:join`) and for notifications (`candle:push`). |
| Referral / startapp | `app/services/users.py` `parse_ref` (accepts only `ref_<digits>` or bare digits), `apply_referral`, `upsert_user(... with_referral)`; `InitData.start_param` from `app/security.py` | A new prefix `c_` (see 3.1). `parse_ref("c_...")` already returns `None`, so nothing clashes. `upsert_user` gets one more branch: a new person arriving by `c_<token>` is referred by that pair's inviter. Erasure check (`erasure.was_deleted`) stays in force. |
| Notifications | `app/bot/delivery.py` `send_safely` (sent / blocked / failed, marks `push_blocked`), `request.app.state.bot` (used by `app/api/stars.py`) | One message to the inviter when the friend joins. Sent in a FastAPI `BackgroundTasks` after the commit, never inside the request's transaction. |
| Share | `/next` already opens `https://t.me/share/url?url=...&text=...` through `tg.openTelegramLink` (`room2.js`, `station2.js` `openLink`) | Same call with the pair link. Optional later: `Telegram.WebApp.shareMessage` with a prepared inline message (needs `savePreparedInlineMessage` on the bot side: not built anywhere yet). |
| Share card image | `app/api/share.py` (`POST /api/share/image`, short-lived `/share/{name}`) | Optional: a story card "78% · Leo + Pisces" rendered client-side, uploaded the same way. Not needed for v1. |
| Station frame | `/next`: `static/next/chamber/station2.js` (one shared frame: plate, play-once video, last frame, idle, panel), per-station JSON in `static/next/chamber/room2/<id>.json`, hotspots in `room2/room3.json`, texts in `stations.js` TX (ka/en/ru) | A new station `candles` on the same frame: new JSON + art, no new player code. |
| Room light | `static/next/chamber/living.js` `FLAMES` (16 canvas glows over the painted candles) | Already animates the chosen candles in the room; nothing to add there. |
| Data deletion | `app/services/erasure.py` `delete_personal_data` | Must also delete the person's pairs (3.5). |

Not reused: the scroll's own compat form (partner date typed by me). It stays as it is; the new station is the social
version. The scroll's compat tab can get a small line "or let them light a candle themselves" that opens the new station.

---

## 2. Data model: one new table

```text
candle_pairs
  id            BIGINT PK (autoincrement)
  token         VARCHAR(24) UNIQUE NOT NULL   -- secrets.token_urlsafe(16): 22 chars, 128 bits, [A-Za-z0-9_-]
  inviter_id    BIGINT NOT NULL FK users.telegram_id, INDEX
  invitee_id    BIGINT NULL     FK users.telegram_id, INDEX
  status        VARCHAR(12) NOT NULL DEFAULT 'open'   -- open | joined | expired | cancelled
  lang          VARCHAR(8)  NOT NULL                  -- the inviter's language when created (the push text)
  sign_a        VARCHAR(12) NULL                      -- sorted sign pair, filled at join (no birth dates stored here)
  sign_b        VARCHAR(12) NULL
  percent       SMALLINT    NULL
  created_at    TIMESTAMP NOT NULL DEFAULT now()
  expires_at    TIMESTAMP NOT NULL                    -- created_at + 72 h
  joined_at     TIMESTAMP NULL
  notified_at   TIMESTAMP NULL                        -- the inviter's push went out (once)
INDEX (inviter_id, status)
```

- Signs and the percent are copied at join time: the pair keeps showing the same result even if someone later edits
  their birth date. Birth dates are never copied.
- `expired` is not written by a job: a row is "expired" when `status='open' AND expires_at < now()`; reads treat it so.
  A lazy update on read is enough (no cron).
- Deep readings are ordinary `readings` rows: `kind="compat_pair"`, `variant="cp:<pair id>"`, one per person who owns it.

**Migration:** a new table is created by the existing `Base.metadata.create_all` in `init_models` (only new *columns* on
old tables need `db.ADDED_COLUMNS`). So: add the model to `app/models.py`, deploy, and the table appears on Neon on start.
No ALTER on existing tables. Rollback = leave the table unused. This is still a schema change: **owner approval first**.

---

## 3. API, link format, limits, privacy

### 3.1 The link

`https://t.me/<bot_username>/<mini_app_short_name>?startapp=c_<token>`

- Telegram allows `[A-Za-z0-9_-]`, up to 64 chars, in `startapp`: `c_` + 22 = 24. OK.
- `ref_<id>` keeps working; `parse_ref` refuses anything starting with `c_` (not digits), so a candle link never counts
  as a numeric referral by accident. A new helper `parse_candle(start_param) -> token | None` (strict: `c_` +
  22 url-safe chars).
- The Mini App reads `Telegram.WebApp.initDataUnsafe.start_param` only to know which screen to open; the server reads
  the signed `start_param` from initData for the referral. The token itself is a bearer secret: whoever has the link can
  join (that is the point), but only once.

### 3.2 Endpoints (all under the existing initData auth, `current_user`)

| Method | Path | Does | Errors |
|---|---|---|---|
| POST | `/api/candles` | Creates a pair for me. Needs my birth date. Returns `{token, link, expires_at}`. | 409 `needs_birth`; 429 more than 3 open pairs or 10 new a day |
| GET | `/api/candles` | My pairs, both roles, newest 20: `{token?, role, status, other: {first_name}, percent, signs, expires_at, owned_deep}`. The token is returned only to the inviter of an open pair (to share again). | |
| GET | `/api/candles/{token}` | Peek before joining: `{status, inviter: {first_name}, expires_at, mine}`. | 404 for unknown **and** expired/used (one answer, so the endpoint tells nothing about other people's tokens) |
| POST | `/api/candles/{token}/join` | Lights the second candle. One conditional `UPDATE ... SET invitee_id=:me, status='joined' WHERE token=:t AND status='open' AND expires_at>now() AND inviter_id<>:me`; rowcount 1 or the request fails. Then computes signs + percent, gets the free text (cached), commits, queues the inviter's push. Goes through `economy.bill(session, me, "candle_free")` (an `ALWAYS_FREE` item) so a new friend's first reading pays the referral. Returns the result. | 409 `needs_birth`; 409 `own_link`; 410 `gone` (used / expired / cancelled); 429 joins cap |
| GET | `/api/candles/{token}/result` | The result for either side (after join): percent, signs, title, summary, the other's first name, `owned_deep`, `deep_price`. | 404 if I am not one of the two |
| POST | `/api/candles/{token}/deep` | The paid deep reading, `economy.bill(session, me, "compat_pair", owned=...)`. | 402 not enough coins (the existing parchment); 409 in progress |
| DELETE | `/api/candles/{token}` | Inviter cancels an open pair. | |

Deep reading content (new prompt `pair_prompt`): both signs, both life-path numbers, both elements, the percent; out:
areas (love, talk, conflict, growth), "how to light it up" advice, one line for each person addressed by first name.
Cache key `pair:{a}:{b}:{lpA}:{lpB}:{lang}` (life paths are 1..9, 11, 22, 33: a bounded set, cache stays useful).
Daily AI cap `compat_pair: 10` in `AI_DAILY_CAPS`.

### 3.3 Abuse limits

- **One pair, one friend:** the conditional UPDATE above; a second join (another person, a double tap, a race) gets 410.
- **Expiry:** 72 h; an expired link shows a kind "this candle burned out, ask for a new one" screen.
- **Caps (ActionCounter, per user per day):** create 10, join 10, deep readings via the existing `AI_DAILY_CAPS`;
  at most 3 open pairs at once. Inviter pushes: at most 20 a day, the rest are silent (the result is still in the list).
- **Own link:** refused (409 `own_link`) and shown as "send it to a friend".
- **Referral farming:** unchanged rules: the referral is paid once per new person, only after a first reading, never to
  someone who deleted their data and came back, never to oneself. The candle link adds no new reward of its own.
- **Token guessing:** 128-bit tokens, plus the existing per-user minute limits on the API.
- **No enumeration:** unknown, used and expired tokens look the same to anyone who is not one of the two.

### 3.4 What each side sees (privacy)

- The friend sees the inviter's **first name** (Telegram `first_name`, already stored) and, after joining, the result.
  Never the inviter's birth date, username, photo, id or life-path number.
- The result shows both **signs** ("Leo + Pisces"): the percent and the text are about the sign pair and make no sense
  without them. A sign reveals a ~30-day window, not a date. **Owner decision:** keep the signs (recommended) or show only
  the percent and text.
- The deep reading uses both life-path numbers inside the text but never prints the other person's number or date.
- The bot push to the inviter: "<friend first name> lit the second candle: 78%". No other data.

### 3.5 Deletion

`delete_personal_data` deletes every `candle_pairs` row where the person is inviter or invitee (the other side loses that
pair from the list; their own deep-reading `readings` row stays theirs). Add the table to the erasure test.

---

## 4. Frontend (/next)

### 4.1 Where in the room

Two small candles already stand side by side on the shelf by the hourglass, left of the mirror, at clip px (114, 599)
and (129, 599); `living.js` FLAMES already flickers them. No hotspot covers them (cat ends at y 0.43, tarot starts at
y 0.565). New hotspot in `room2/room3.json`:

```json
{"id":"candles","x":0.115,"y":0.43,"w":0.12,"h":0.085,"station":"candles","shape":"ellipse"}
```

That is ~47 x 109 px on a 390 px wide phone: just over Telegram's 44 px touch minimum; the tap hint (`makeHint`) and the
tour glow make it findable. Alternative: the bigger pair on the window sill (47, 486)/(64, 490), but it overlaps the cat's
tap area. Recommended: the hourglass pair. The tour (`tour.js`) gets one more stop.

### 4.2 Station and screens

New `static/next/chamber/room2/candles.json` on the shared `station2.js` frame (plate, play-once light video, last frame,
idle), and a small `candles2.js` for the panel content (like `gift2.js`). Entry `{id:"candles", view:"candles", art:"candles"}`
in `stations.js`; the compass lists it.

Inviter:
1. **Two unlit candles.** "Light your candle and send the second one to someone." Button: Light mine.
2. Left candle lights (play-once clip) -> **Send** sheet: Telegram share (`openTelegramLink(share/url)`), copy link.
   Below: my open candles with time left (re-send, cancel).
3. When the friend joined (opening the station, or from the bot push button): the second candle lights, the **percent
   counts up**, title + summary, both first names and signs. Button: Deeper reading (N coins) / Open (owned).

Friend (opened by `startapp=c_<token>`):
1. Splash -> language picker if first time -> onboarding birth date if missing (the typed DD/MM/YYYY form already live).
2. The room opens straight into the candles station (as `?view=` deep links do today): "**Nino** lit a candle for you."
   One unlit candle beside a lit one. Button: Light the second candle.
3. Reveal as above. Then: "Light your own and send it on" (makes them an inviter: the loop).

Edge screens: burned out (expired/used/cancelled), own link, no birth date, offline/error (the existing error toast).

The bot push button is a **URL button** to `t.me/<bot>/<app>?startapp=c_<token>` (a `web_app` button cannot carry
`start_param`).

### 4.3 Texts (ka / en / ru)

| key | ka | en | ru |
|---|---|---|---|
| st_candles | ორი სანთელი | Two candles | Две свечи |
| sub_candles | თავსებადობა მეგობართან, ბმულით | Compatibility with a friend, by link | Совместимость с другом по ссылке |
| cd_intro | აანთე შენი სანთელი და მეორე გაუგზავნე ვისაც გინდა. | Light your candle and send the second one to someone. | Зажги свою свечу, а вторую отправь тому, кому хочешь. |
| cd_light | ავანთო ჩემი | Light mine | Зажечь мою |
| cd_send | გაგზავნა Telegram-ში | Send in Telegram | Отправить в Telegram |
| cd_copy | ბმულის კოპირება | Copy link | Скопировать ссылку |
| cd_shareText | ავანთე სანთელი. აანთე მეორე და ვნახოთ, რამდენად ვერგებით ერთმანეთს ✦ | I lit a candle. Light the second and let's see how well we match ✦ | Я зажёг свечу. Зажги вторую, и посмотрим, насколько мы совместимы ✦ |
| cd_waiting | ელოდება… დარჩა {h} სთ | Waiting… {h} h left | Ждёт… осталось {h} ч |
| cd_forYou | {name}-მ შენთვის აანთო სანთელი. | {name} lit a candle for you. | {name} зажгла свечу для тебя. |
| cd_lightSecond | მეორე სანთლის ანთება | Light the second candle | Зажечь вторую свечу |
| cd_deep | ღრმა კითხვა · {n} | Deeper reading · {n} | Глубокое чтение · {n} |
| cd_again | აანთე შენი და გაუგზავნე სხვას | Light your own and send it on | Зажги свою и передай дальше |
| cd_gone | ეს სანთელი უკვე ჩაქრა. სთხოვე ახალი. | This candle has burned out. Ask for a new one. | Эта свеча уже догорела. Попроси новую. |
| cd_own | ეს შენი სანთელია: მეგობარს გაუგზავნე. | This is your own candle: send it to a friend. | Это твоя свеча: отправь её другу. |
| cd_push (bot) | {name}-მ აანთო მეორე სანთელი: {p}% ✦ | {name} lit the second candle: {p}% ✦ | {name} зажгла вторую свечу: {p}% ✦ |
| cd_open (bot btn) | შედეგის ნახვა | See the result | Посмотреть результат |

Russian forms with "зажгла/зажёг" need a neutral wording before release ("{name}: вторая свеча зажжена"), since gender
is unknown. The other languages of wave 1 (es/pt/tr/hi) get the keys through the existing `static/lang` packs.

---

## 5. Media to make in Flow

All on the room's look (same palette and lens as `room3`), 720 x 1280 portrait, 24 fps, H.264 MP4 (+ WebP posters),
made the way the Veo stations were (`veo-stations` pipeline): cinemagraph, camera locked, art from the top of the
screen, no dolly.

| File | What | Length | Rule |
|---|---|---|---|
| `candles/plate.webp` + `plate-lq.webp` | Close-up: two tall candles on a small brass tray by the hourglass, wicks unlit, a thin smoke thread | still | the station's rest picture |
| `candles/light1.mp4` + `light1-last.webp` | The left candle catches by itself, flame grows and settles | 2.0-2.5 s | play once, forward only; last frame = `lit1` idle's first frame |
| `candles/lit1.mp4` | Left flame alive, right wick dark, faint smoke | 3-4 s | seamless loop (waiting screen) |
| `candles/light2.mp4` + `light2-last.webp` | The right candle catches from a spark of the left; both flames lean toward each other | 2.5-3 s | play once, forward only |
| `candles/both.mp4` | Both flames breathing, sometimes leaning together | 3-4 s | seamless loop (result screen) |
| `candles/poster.webp` | first frame of the station | still | for the compass and slow phones |

Size budget per clip ~300-600 KB (like the other stations). Loops are new files and follow the frozen-loop rule: once
approved they are never re-cut. Sound: no fire crackle (the room has no fire sounds); the reveal uses the existing
"reveal" bells. The room hotspot needs no media (the painted candles + FLAMES). Optional later: a 1080 x 1920 story card
background with two lit candles, for sharing the result.

---

## 6. Estimate and risks

| Part | Days |
|---|---|
| Backend: model, 7 routes, prompt, erasure, referral branch, push; tests (join race, expiry, own link, caps, privacy of peek, erasure, referral via `c_`) | 2 |
| Frontend: hotspot, station JSON, `candles2.js` panel, start_param routing after onboarding, texts | 2-2.5 |
| Media: Flow takes, retakes, cut/seam checks, posters | 1 (+ owner's Flow time) |
| Checks: phone (Pixel 7) + live two-account test through a real link, both languages | 1 |
| **Total** | **~6-7 working days** |

Risks:
- **Telegram start_param**: arrives only through the direct Mini App link (`t.me/bot/app?startapp=`); a link opened in a
  browser outside Telegram shows the web page. Test on Android, iOS and Desktop.
- **Small hotspot** by the hourglass: may need a larger tap area or a glow cue; check on a 360 px phone.
- **Privacy**: showing signs is a choice (3.4); first names can be anything the user set in Telegram.
- **Spam**: people may send the link widely; caps and the single join keep it bounded, and pushes are capped.
- **Cost**: the free text is the cached sign-pair reading (bounded); only the paid deep reading calls the AI per pair.
- **Schema change** on production Neon (one new table, `create_all`): needs approval, otherwise low risk.
- **Media consistency** with the room art: a retake or two is likely.

Open questions for the owner:
1. Deep reading price (suggest 40 coins) and who pays: each side buys their own (simple, recommended for v1) or one
   pays and both get it ("a gift", more viral, needs a second ownership row for the other person).
2. Show both signs to the friend (recommended) or only the percent and text?
3. Expiry 72 h ok?

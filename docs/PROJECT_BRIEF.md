# Astro Room: project brief (read this first in every new chat)

**What it is.** Astro Room (formerly $Astro Oracle): a Telegram Mini App for astrology and divination, bot
@astrogm2026bot (the username stays). The product is **global and English-first** (English is the default and the fallback; Georgian, the owner's language, and Russian stay; more languages later: `docs/I18N.md`). Owner: CryptoPis. Code: github.com/CryptoPis/astro-oracle-app (`main` = the old live version; `room-v2` and the night-run branch hold the new one until the owner says "approved").

**Stack.** Python FastAPI + aiogram 3 (webhook) in one process; async SQLAlchemy (Neon PostgreSQL in production,
SQLite locally); Groq for AI with automatic model fallback (`openai/gpt-oss-120b`, fast `openai/gpt-oss-20b`, vision
`qwen/qwen3.8-27b`; Groq retired the Llama models in 2026); astronomy-engine for real planetary positions (no AstroAPI).
Hosting: Render (render.yaml blueprint) + Neon + cron-job.org (keep-alive and /cron/morning). Guide: `docs/DEPLOY.md`.
Admin self-check: `/diag` in the bot. Dev checks: `scripts/chamber_check.py` (smoke: every station in and out,
offline, the keyboard, memory), `scripts/room2_stations.py --check` (the regression), `scripts/measure_room.py` (load,
time to the Room, 20 rounds of every station). Frontend:
`frontend/app.html` (the panel's views, API client, i18n, demo backend; no framework) + the room in `static/chamber/`
→ `python -m scripts.build_frontend` builds `static/index.html` (served at `/`) and `dist/preview.html` (browser
preview with demo data; `?tier=lite|full` forces a tier there, never inside Telegram).

**Astrology.** Horoscopes for your own sign are personal: natal chart + real transits of the day/week/month
(astronomy-engine, tropical), ranked and explained from a knowledge base (`app/astro_kb/`) built from public-
domain books in our own words (Sepharial for transits, Lilly for dignities, Ptolemy as cross-check; Waite for
tarot, Atkinson for aura, Harley for the moon, a 1920s tea-cup book for coffee, Agrippa for day correspondences,
Freud's method for dreams as one perspective). Every AI prompt gets its KB lines: the KB decides, the AI only
phrases, and difficult meanings are said honestly. Each horoscope section shows the transits behind it.
Details, sources and limits: `docs/ASTROLOGY.md`. Kundli stays sidereal (Lahiri). Tarot is random by design.

**AI quota (Groq free tier).** Shared texts per sign; personal texts only on open, shared by transit signature;
per-user daily caps with fallback to the sign text; daily call counters in `/diag` (no user data).

**Motion.** "Slow celestial ritual": one curve `cubic-bezier(.2,.7,.1,1)`, 240/480/900 ms, ambient loops of
20-60 s, transform/opacity/canvas only, paused off screen and while scrolling, reduced in the lite tier.

**AI.** Groq (free) with a quality guard for Georgian and Russian: garbled answers are retried, then another
model, then a hand-written text (never cached). Names of cards, signs, planets and moon phases never come from
the AI. Per-language model `GROQ_MODEL_KA/RU`; a paid provider can take one language via `AI_PROVIDER_KA`
(adapter stub). Details and the benchmark: `docs/AI_QUALITY.md`. The magic sphere is hand-written, no AI.

**Security rules.** Every API call is authenticated with Telegram `initData` (HMAC-SHA256), never trust the client.
Secrets only in `.env` (the old bot token and Groq key were leaked and rotated). $AST coins are off-chain reward
points; every change goes through the `coin_transactions` ledger; rewards are paid only after a successful AI answer.

**Practices built.** Daily energy + lucky numbers, daily gift with streaks, horoscope (12 signs, day/week/month),
tarot (card of the day, three-card spread, collection), dreams + journal, numerology, magic sphere, moon ritual,
compatibility, AI astrologer chat, aura and coffee photo readings, kundli (sidereal chart, navamsa, dasha),
live sky (real planet positions now, planet of the day, retrogrades; meanings are static text, no AI), weekly
sky report, streak freeze (one missed day per week), share-to-story cards.

**Design.** Night sky indigo `#0d0a24`, violet `#8b6cff`, gold `#e2bd6a`. Identity "celestial engraving" (visual
pass 3): translucent night surfaces with a 1px gold hairline that fades around the shape, engraved corners and an
engraved rule with a four-point star under titles, gold ingot buttons. Motion language: one easing curve
`cubic-bezier(.22,.8,.24,1)`, a spring only for arrival/reward, durations 180/320/600 ms; views arrive with a
staggered fade-up, the oracle's words surface like ink. Art: practice icons, zodiac signs and planets are code-drawn
SVG in one style (fine gold line art, thin rings, star dots, violet glow); only the tarot deck uses paintings. No
text, letters or digits are ever baked into an image (the app is multilingual): every inscription is HTML/CSS/SVG.
Fonts: Jost/Manrope (UI), Noto Sans Georgian, Cormorant for the oracle's voice (upright in Georgian: Georgian has no
true italic). Measurements: `docs/CLEANUP_PLAN.md`. Tarot: full 22-card deck. Art style and prompts:
`docs/ART_PROMPTS.md`. Third-party assets and licences: `docs/ASSETS.md`.

**Astro Room v2: the room is the only interface (branch `room-v2`).** A living video painting of Medea's tower room
(room3: a muted video that plays once forward and holds its last frame; `room2.js` + `living.js`) with Medea's first-visit tour (`tour.js`: bubbles and a small wisp of light, no character). Every
practice is one of Medea's scenes, entered by walking into its object: the tarot table (`tarot2.js`), the crystal ball
(`sphere2.js`) and nine more on one shared frame (`station2.js`: the chest, the coffee cup, the black candle, the dream
book, the moon window, the aura mirror, the star dome, the armillary sphere, the star chart). The list of practices
opens the same scenes; the profile opens in the glass panel over the Room; if the Room cannot load, the list is the
way in. FULL plays the videos; LITE (Telegram Desktop, weak phones, reduced motion, no fast WebGL) and Data Saver show
the still posters. A station's video loads when it opens and is let go when you leave (one at a time). No three.js,
no text inside any image. `frontend/app.html` hands the room a bridge (`bridge()`): API, auth, i18n, economy, AI and
their render helpers are shared. Sound: Web Audio, one AudioContext, asleep while the app is hidden. Videos, posters
and tap maps: `scripts/room2_assets.py`. The old 3D room (three.js, stages, hero models) was removed on 2026-10-25
(tag `backup-before-cleanup` keeps it; `docs/CLEANUP_PLAN.md`).

**Photo practices (coffee: the cup with its grounds; aura: a live selfie).** Coffee: "Take photo" opens an
in-app live camera with a gold guide frame where the WebView allows it (if it never answers, after 6 s the phone's own
camera, `<input capture>`), else the phone's own camera; "From gallery" opens the gallery. **Aura is the live front camera
only**: no gallery, no file picker, and if the WebView has no live camera a kind message with the steps to allow it. On the phone a
head-turn check (`static/chamber/liveness.js`, self-hosted BlazeFace + TensorFlow.js in `static/chamber/vendor/liveness/`, Apache-2.0,
loaded only inside the aura station, about 0.65 MB gzipped) asks her visitor to turn slowly left, then right within about 6 s; only the one
frontal frame is sent (`source=live`, `liveness=ok`); a failed check sends nothing and costs nothing; if the library cannot load, one
live frame goes with `liveness=unavailable`, counted in `/stats`. It is a deterrent and a cost guard, not security. The photo goes straight to
Medea; a photo that does not fit is refused (no coins, the quota returned). The photo is turned upright (EXIF), scaled to 1280 px and
compressed on the phone, re-encoded in memory on the server, sent to the vision model and never stored (tested).

**Economy (final, `docs/ECONOMY_PROPOSAL.md`).** $AST coins are virtual and cash-less. Earn: welcome 100, the daily chest 10-25 (20 hours
apart) with streak bonuses +10/+25/+75, invites 50 + 50 after the friend's first reading, quests, a story share. Spend: readings
(`economy.PRICES`; one free sphere and astrologer question a day; day horoscope, card of the day and moon always free; reopening a paid
reading free). Coins move only after a good answer; every change is a `coin_transactions` row. Kill switch `ECONOMY_CHARGING`.
Coin packs for Telegram Stars are built and **off** (`STARS_ENABLED=false`; `docs/STARS_ENABLE.md`). Medea's Circle: not approved, not built.

**Days.** A person's "day" is their own calendar day: the app sends its IANA time zone (`X-Timezone`), the server validates and stores it
(changeable once a week) and every day boundary follows it. Chest farming by changing zones is blocked (20-hour gap).

**AI resilience (Groq free tier).** One gateway (`app/ai/provider.py`): at most 3 requests in flight, retries with backoff and jitter
honoring Retry-After, a cooled-down model is skipped, fallback to the smaller model, one time budget per answer. When Groq says no
the reader sees "Medea is with other guests" (`ai_busy`), nothing is charged, the free slot returns. Shared texts are cached with the
language in the key (including the card of the day). `/stats` (admin) shows AI answers, 429s, fallbacks, cache hit rate, coins spent per
station, new users, languages, Stars, app errors: counts only.

**Security and privacy.** initData HMAC (constant time), per-person AI limits on every AI route, per-IP limits, body-size caps, photo pixel cap,
prompt-injection hygiene on all user text, secrets redacted from logs, `scripts/secrets_scan.py`. Photos are never stored. `/delete_me`
removes a person's data and keeps only anonymous ledger rows. Drafts of the policy and terms: `docs/legal/` (a lawyer must review).

**Operations.** `python -m scripts.release_check`; backups `docs/BACKUP.md` (`scripts/backup_db.py`, restore test); the suite also runs on
PostgreSQL (`docs/POSTGRES_TESTING.md`); real-Telegram testing with a separate test bot (`docs/TELEGRAM_TEST.md`); release and rollback
`docs/DEPLOY.md`; the state of the night run `docs/NIGHT_REPORT.md`; where to continue `docs/HANDOVER_NEXT.md`.

**Status / next.** See `docs/HANDOVER_NEXT.md` and `ROADMAP.md`.

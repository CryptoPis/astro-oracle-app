# Astro Room: project brief (read this first in every new chat)

**What it is.** Astro Room (formerly $Astro Oracle): a Telegram Mini App for astrology and divination, bot
@astrogm2026bot (the username stays). Languages: Georgian (main), English, Russian. Owner: CryptoPis. Code: github.com/CryptoPis/astro-oracle-app (branch `main`).

**Stack.** Python FastAPI + aiogram 3 (webhook) in one process; async SQLAlchemy (Neon PostgreSQL in production,
SQLite locally); Groq for AI with automatic model fallback (`openai/gpt-oss-120b`, fast `openai/gpt-oss-20b`, vision
`qwen/qwen3.8-27b`; Groq retired the Llama models in 2026); astronomy-engine for real planetary positions (no AstroAPI).
Hosting: Render (render.yaml blueprint) + Neon + cron-job.org (keep-alive and /cron/morning). Guide: `docs/DEPLOY.md`.
Admin self-check: `/diag` in the bot. Dev checks: `scripts/chamber_check.py` (smoke, overlays over sheets, tarot
cards above the cloth, memory, `--perf` FPS), `scripts/chamber_stations.py` (every station, screenshots). Frontend:
`frontend/app.html` (the panel's views, API client, i18n, demo backend; no framework) + the room in `static/chamber/`
→ `python -m scripts.build_frontend` builds `static/index.html` (served at `/`) and `dist/preview.html` (browser
preview with demo data; `?tier=lite|full` and `?gfx=high|medium` force a level there, never inside Telegram).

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
true italic). Measurements: `docs/PERF_NOTES.md`. Tarot: full 22-card deck. Art style and prompts:
`docs/ART_PROMPTS.md`. Third-party assets and licences: `docs/ASSETS.md`.

**Astro Room: the room is the only interface (branch `astro-room-1`, 2026-10-22).** A candle-lit astrologer's room in
which every practice is an object you touch (tarot table, crystal ball, moon window, the oracle's candle, book of
dreams, astrolabe, star-chart scroll, aura mirror, coffee cup, gift chest; the star dome above); the compass lists
every practice. The classic interface (home screen, tab bar, rails) is gone, and so are the Interface and Graphics
choices: the tier is automatic only, weak devices silently get the light room, and a room that cannot load at all
leaves the splash with a message and a reload button. Code: `static/chamber/*.js` (ES modules) + three.js 0.160.0
vendored in `static/vendor/`; `frontend/app.html` hands the room a bridge (`bridge()`) and a few events (`astro:sky`,
`astro:energy`, `astro:busy`, `astro:vision`, `astro:compat`). The glass-and-gold panel shows the app's own views, so
API, auth, i18n, economy and AI are shared. The room's overlays (dome labels, stage chips) live in the room's own
layer and step back under any sheet. Reflections: `reflect.js` renders the room into cube maps (the metals, the
glaze, the aura mirror's glass); candle glints on the hero objects. FULL tier: procedural WebGL room (no image files,
no text in the art), interactive stages for tarot (shuffle, fan, draw by hand, flip; reversed lands upside down),
the sphere (wipe the mist), the chest (coins fly to the counter), the 3D horoscope under the dome (natal wheel,
transit beams; data from the read-only `GET /api/horoscope/chart`), the moon ritual (candles light step by step)
and the coffee cup (swirl, turn over, photo). LITE tier (Telegram Desktop, weak phones, no fast WebGL, reduced
motion): the same room in 2.5D layers, all features through the panel. Sound: Web Audio only, off by default.
Checks: `scripts/chamber_check.py` (smoke, memory, FPS), videos `scripts/chamber_videos.py`.

**Photo practices (aura: selfie or palm; coffee: the cup).** "Take photo" opens an in-app live camera with a gold
guide frame where the browser and Telegram allow it, else the phone's own camera (`<input capture>`); "From gallery"
opens the gallery. Then a preview (Use photo / Retake); the photo is turned upright (EXIF), scaled to 1280 px and
compressed on the phone, re-encoded in memory on the server, sent to the vision model and never stored (tested).

**Status / next.** See `ROADMAP.md` (done, next, parked mining, ideas inbox: voice, monetization with Telegram Stars,
engagement strategy). Deployment-ready; follow `docs/DEPLOY.md`.

# I18N audit (night run, Phase 3)

Short version: the structure is sound and English is a real first-class language; adding a language is mostly
translation work (about 1,000 UI strings + the knowledge base), not engineering.

**Where strings live**
- `frontend/app.html` `I18N` (UI, 295 keys) and `static/chamber/stations.js` `TX` (135) + `TX2` (227, the stations): ka, en, ru all complete (`tests/test_i18n.py`).
- Server: `app/astro_kb/*.json` (hand-written meanings, a block per language), `app/core/astro.py` (sign and moon names), `tarot.py` (card names), `sphere.py`, `app/ai/fallbacks.py` (calm texts when the AI fails), bot texts (`handlers.py`, `scheduler.py`), `BUSY_TEXT` in `main.py`.
- AI prompts are English; only the output values are in the user's language (`Output language code: xx`). Georgian has its own rules and a quality guard.

**Fallback rule (now one rule):** a missing key or language falls back to English (`t()` / `makeT()` in the app, `app/i18n.pick()` on the server); unknown Telegram locales become English (`normalize`). Before this run the picker's last resort and the boot default were Georgian, and the scheduler defaulted to `ka`: fixed to English.

**Hardcoded strings:** none found in the room (a test forbids them). Stale copy fixed: the invite line promised 250/100 coins (the rule is 50 + 50 after the friend's first reading). Dead strings: `sphereLeft`. Browser-demo mock answers in `app.html` exist only in ka/en (demo only).

**What adding a language costs:** see `docs/I18N.md`. Roughly: ~660 UI strings, 12 sign names, 8 moon names, 22 card names, ~100 knowledge-base blocks, ~15 fallback texts, 3 bot texts, month names (the app formats dates with `Intl`, except Georgian month names), and a review of the AI's output in that language (the quality guard checks ka/ru only; add a script check in `app/ai/quality.py` for a new script).

**Fonts / glyphs:** Cormorant, Jost, Manrope via Google Fonts (Latin, Cyrillic) plus Noto Serif Georgian. Greek, Arabic, Hebrew, Devanagari, CJK would fall back to system fonts: acceptable in the WebView, but check the art labels drawn in SVG/canvas (tarot cards, share card).

**RTL:** not ready. The registry has `rtl` (sets `dir="rtl"`) but the chamber positions things with left/right and the painting is not mirrored. Do not add an RTL language without a layout pass.

**Overflow:** `python -m scripts.overflow_check` stretches every visible text by 40% at 360x780 (picker, room, six stations, the coin parchment, profile): no clipping found; a list of 15 languages scrolls inside the picker card.

**Day boundaries:** were UTC for everyone (day card, day horoscope, free daily uses, chest). A person in Tbilisi (UTC+4) got a new "day" at 04:00 local; in New York at 19:00 the evening before. Phase 3 adds a per-user timezone (see the report).

**Ten stiffest English strings (rewritten, same keys):**
1. `x2_nc_need` "This reading asks for {price} coins; you have {balance}." -> "This reading costs {price} coins. You have {balance}."
2. `x2_nc_invite` "A friend's first reading" -> "Invite a friend, you both earn coins"
3. `x2_nc_q_profile` "Birth date, time and city" -> "Add your birth details"
4. `x2_nc_share` "A reading in your story, once a day" -> "Share a reading to your story, daily"
5. `x2_nc_fillFirst` "Fill in your birth date, time and city first." -> "Add your birth details first."
6. `x2_nc_chest` "The chest, once a day" -> "Open the daily chest"
7. `advHello` "Hello, I'm your astrologer. What would you like to talk about: love, work, or what's on your mind today?" -> "I'm your astrologer. Ask about love, work, or whatever weighs on you today."
8. `e_quota` "Daily limit reached. Try again tomorrow." -> "That's enough for today. Come back tomorrow."
9. `e_auth` "Session expired. Close and reopen the app." -> "Your session has ended. Close Astro Room and open it again."
10. `wakeSlow` "The server is waking up..." -> "The room is waking up. This can take up to half a minute."

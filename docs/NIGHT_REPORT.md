# Night report: Astro Room v2 stations (2026-10-25, branch room-v2, nothing pushed or merged)
1. Done, one commit per task: T0 ghost bubble ced44d9 · T1 chest b2311ef · T2 coffee 629bb98 · T3 advisor 030811e · T4 dream e9e138f · T5 moon b3bc501 · T6 aura 324bd84 · T7 dome db97d64 · T8 final check dacbfb4. Nothing skipped.
2. Checks: 163 tests and chamber_check pass. The regression (`python -m scripts.room2_stations --check`) passes at 360x780 and 412x915, FULL and LITE: every station entered from the room, one ritual each, back out, no console errors, no uncovered frame, no watermark in any of the ten loops.
3. Download: while the room idles only the posters come (about 1 MB). Each station's video (about 2 MB) loads when it opens; the tarot and ball scenes are now lazy too. Recordings: `dist/motion/room2/room2-<station>.webm`, shots in `dist/motion/room2/shots/`.
4. Choice: no AI upscaler in the tool venv, so the Grok loops use lanczos + unsharp + fine grain (the tarot's recipe).
5. Choice: both Vidu loops' ends differ too much for a clean crossfade, so they ping-pong. Their marks are cropped off (6% bottom and right).
6. Choice: the advisor had no moon count given, so it has 3 (ask, wait, answer). Its 15 candles are kept per day on the phone, since the server only reports messages_left after a question.
7. Choice: only six dome medallions are painted signs; the other six signs glow, with their glyph, on the next medallions (painted moon phases). Any sign can be picked, as the app allows.
8. Choice: coffee and aura have no preview step; the photo goes straight to Medea. Retry re-sends the same photo, or asks for a new one after bad_photo or too_large.
9. Choice: the cat's moon fact is the KB lore for tonight's phase. The aura colour bands stay above her arm (it crosses the glass, and nothing can mask it).
10. Fix: a tap on the ghost's speech bubble now advances its tour (it stalled on a 412 px phone).
11. Check on the phone: chest hold, coffee/aura camera permission in Telegram (in-app camera and gallery), and whether the keyboard covers the advisor and dream parchments on iOS.
12. Check on the phone: whisper and caption positions on your screen size, the advisor flame flare and dream mist (subtle by design), sound levels, reduced motion.
13. Known: the "+N" badge from the coin pill is hidden under the scenes (as in tarot and ball); the chest shows its own count-up instead.
14. Known: the old panels and 3D stages for these practices stay in code (profile links, the old UI) but are no longer reached from the room or the list.
15. Phone test (PowerShell, from the repo):
16. `$env:BOT_ENABLED="false"; $env:DATABASE_URL="sqlite+aiosqlite:///./data/astro.db"; .venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000`
17. Second window: `cloudflared tunnel --url http://127.0.0.1:8000`, then open the printed https URL in a new Incognito tab (never LAN http).

# Night report, run 2: the wider room, numerology, the natal chart (2026-10-25, branch room-v2, nothing pushed or merged)
1. Done, one commit per task: T1 wider room f338331 · T2 numerology (armillary sphere) 1859f0c · T3 natal chart / kundli 9a25bbc. Nothing skipped.
2. Checks: 165 tests and chamber_check pass. `python -m scripts.room2_stations --check` passes at 360x780 and 412x915, FULL and LITE: all 11 stations in from the new room, one ritual each, out, no console errors. (A first run showed one uncovered frame on the walk into numerology at 360 FULL; three targeted reruns and a second full run were clean.) `python -m scripts.room3_check`: chest, cup and scroll whole at 360x780, 390x844 and 412x915, every tap area at least 44 px, no ghost peek over another object.
3. Choice: room3 plays as a ping-pong (the raven leaves and lands elsewhere), the smoke kept, squeezed to 1.9 MB so the first visit stays near 5.6 MB; the test budgets were raised (first visit 6 MB, idle posters 1.5 MB for eleven stations). The old room is still built: `const ROOM = "room"` in room2.js rolls back.
4. Choice: the ghost's peeks are now per-room data (room3.json): from behind the ball, the cup and the tarot table, up from the floor, and in from both screen edges low down. Peeking from behind the chest would cover the cup in this room.
5. Choice: there was no real-moon-phase overlay on the room's moon, so nothing to move (the moon's cold glow follows room3.json `moon`).
6. Numerology: the digits of DDMMYYYY fly from a gold-ink slip into the sphere's heart, show their sum, then the life path number (the server's number always wins). The birth-date sheet (the app's onboarding) now has a "close" button when a station opens it.
7. Chart: the wheel is a flat SVG laid on the painted chart with CSS 3D (66 degrees, fitted to its rings). Houses are whole-sign from the lagna. Planets are upright glyphs at the projected points, nudged apart when crowded. With no time or city: no lagna and no houses, Medea asks, and "Time and city" opens the profile with the time field focused. The demo has `?notime` for this.
8. Known: the wheel's gold ink is drawn over Medea's hand where it rests on the chart (nothing can mask the video). Nakshatra names come from the server in Latin script.
9. Check on the phone: room3's framing and taps (the cat, the black candle, the cup); the digits' flight; tapping crowded planets; the D1/D9 switch; the dasha strip; the birth-date sheet from a station.
10. Phone test (PowerShell, from the repo): `$env:BOT_ENABLED="false"; $env:DATABASE_URL="sqlite+aiosqlite:///./data/astro.db"; .venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000`
11. Second window: `cloudflared tunnel --url http://127.0.0.1:8000`, then open the printed https URL in a new Incognito tab (never LAN http).

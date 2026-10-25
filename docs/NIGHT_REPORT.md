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

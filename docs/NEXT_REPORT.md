# /next: the real app on the canary room player — report

Branch `app-player` (from origin/main d371983), worktree `D:\AST\app-wt`. Not pushed.

Commits:
- `443d83b`: /next code
- `3b94f3e`: `ready` waits for the poster; module preload fix
- `41bd52d`: a station pauses the room only in `go()`
- `ed5c96a`: horo's text line inside the frame
- this report

Recording: `check-videos/next-41bd52d.webm`, with `.json` (raw log), `_an.json` and `_px.json` next to it. Not committed.

## What is added

- `GET /next` serves `static/next/index.html` with `no-cache`.
  - `/static/next/*.js|css|json` get `no-cache`, like `/static/chamber/`.
- Hidden `/next` bot command for `is_admin` only. It sends a WebApp button to `{public_base_url}/next`.
  - It is not in the command menu or `set_bot_texts`. BotFather was not touched.
- `frontend/app-next.html` is a copy of `frontend/app.html`. Only `CHAMBER_URL` changes, to `./static/next/chamber/main.js`.
- `scripts/build_next.py` (`python -m scripts.build_next`) builds the page.
  - It reuses `HEAD` and `BOOT_MODULES` from `build_frontend.py`.
  - It writes only `static/next/index.html` and `static/next/chamber/media.js`. `media.js` is the canary's media list, taken from `static/canary/index.html`.
  - The `?v=` hash is computed over `static/next/chamber/` with LF line endings.
- `static/next/chamber/` is a copy of `static/chamber/`: code, css, `kb.json` and the scene json files. The media is not copied.
  - Audio and the liveness vendor files are still loaded from `/static/chamber/`.
  - `vpdebug.js` is dropped.
- Shared files are unchanged. `git diff origin/main..app-player` has only added files, plus added lines in `app/main.py` (12) and `app/bot/handlers.py` (7). `frontend/app.html`, `static/index.html`, `static/chamber/` and `static/canary/` are byte-identical.

## The video system in /next (`static/next/chamber/living.js`, rewritten; same interface)

- `room-player.js` is a byte copy of `static/canary/room-player.js`. It is already an ES module, so no change was needed.
- **Room:** one `RoomPlayer` with the 7 canary room loops and the canary poster.
  - `prefetch` = every station clip, in on-screen order.
  - It is created once when the room's json arrives and is never recreated. Its element stays mounted.
- **Stations:** one `RoomPlayer` per station, using the canary clip(s) and poster (moon has 2 clips). It is created on the first open and kept after that.
  - The room is paused and the station player started in `go()`. Every scene calls `go()` after it has faded in over the room, so the room never stands still while it can be seen.
  - Back calls the room's `show()`. That resumes the room and pauses the station.
- **Framing (as /canary):** the clip's 9:16 box covers the screen, painted from the screen top.
- **Station overlays:** each json is in the old painting's units. A new `canary` rect in each station json says where the old painting lies inside the clip. I measured it by template matching (`corr`):

| station | canary rect x, y, w, h | corr |
|---|---|---|
| tarot | .0167, .0016, .9639, .9969 | .98 |
| coffee | .0056, .0141, .9944, .9703 | .96 |
| gift | .0056, .0141, .9944, .9703 | .93 |
| aura | .0083, .0031, .9306, .9313 | .88 |
| moon | −.0056, 0, 1.025, 1 | .85 |
| advisor | 0, .0156, 1, .975 | .77 |
| dream | 0, .0125, 1, .975 | .88 |
| horo | −.143, −.4703, 1.32, 1.3212 (the canary clip is a 1.32× zoom of the dome) | .93 (dome) |
| sphere, num, chart, room | identity | .99 |

- **Removed in /next:**
  - held last frames, rest pictures, `hd` plates and the `life` layer;
  - actors, patches and delta clips;
  - cross-fades between videos;
  - the mirror band and vignette (`lv-ext`, `lv-vig`) and the blurred backdrop;
  - every `mix-blend-mode`, and the `backdrop-filter` on buttons over the video;
  - the code-drawn candle light and dust motes;
  - the room's ball and moon glow, and the cat-eye glint (the cat moves in the canary loops, so a fixed glint would miss it);
  - the room intro;
  - the old room and station video loaders, and main.js's warm-up of the old room video.
  - The cat's purr and the raven's caw stay.

## Room hotspots on room3-full.png (the canary room poster)

All 13 sit on their objects. None moved; none was changed.

| hotspot | object | |
|---|---|---|
| horo | star dome | ok |
| raven | raven on the beam | ok |
| moon | moon window | ok |
| cat | black cat on the sill | ok |
| aura | mirror | ok |
| num | armillary | ok |
| dream | open book | ok |
| sphere | crystal ball on its stand | ok |
| tarot | round table with cards | ok |
| coffee | cup | ok |
| advisor | black candle | ok |
| gift | chest | ok |
| chart | scroll | ok |

On Pixel 7 the cover crop cuts about 10 % of the width from each side. That cuts off part of the moon, tarot and chart boxes on the left and the gift and coffee boxes on the right. Each one is still tappable.

## Checks

Setup:
- Playwright with Chrome, emulated Pixel 7, 4× CPU, Fast 3G, `preload` forced `none`, cold cache.
- Demo mode (outside Telegram), which runs the same UI.
- Tools: `D:\AST\canary-tools\next_check.py`, `next_analyze.py`, `next_pixmotion.py`.

**Round trips (`next-41bd52d`):**
- The room took taps at 6.37 s, once the boot splash had gone. Live `/` was at 5.57 s.
- The first tap was 0.83 s after that, and opened tarot.
- 10 round trips: 8 s on the station, then 6 s in the room.

| | result |
|---|---|
| Room: first motion after Back | 0.09–0.18 s (currentTime); 0.31–0.34 s (pixels, candles masked) |
| Room: longest still while shown | **0.0 s** (currentTime); **0.0 s** (pixels, candles masked) |
| Freezes | none: no shown, playing video stalled > 0.15 s |
| Doubles (two shown videos playing) | **0** |
| Wire | 15.4 MB |

Station first motion after open, in seconds. After the first motion no station stood still for more than 0.15 s.

| station | 10 round trips | all-stations run |
|---|---|---|
| tarot | 5.7 | 6.3 |
| sphere | 3.3 | 3.5 |
| coffee | 6.8 | 6.7 |
| moon | 0.2 | 0.2 |
| dream | 5.3 | 8.2 |
| advisor | 0.2 | 5.1 |
| gift | 0.2 | 8.7 |
| aura | 0.1 | 0.2 |
| horo | 0.2 | 0.2 |
| num | 0.2 | 0.1 |
| chart | — | 0.2 |

**Every station once (`/next` and live `/`, same script):**
- Each station's first screen shows the same buttons and texts.
- The first control was tapped on both: tarot "one/three", sphere "free today", coffee 30, moon disc, dream 20, advisor "free today", gift chest, aura 30, horo 10, num 20, chart 60.
- No console errors on either. The two 404s seen are on `/` too: the favicon, which is known.
- Overlays land on their objects: cards on the table, ball UI on the ball, chest ring on the chest, moon on the moon, cup, book, mirror, armillary, scroll.
- Back returns to a room that moves within 0.13–0.22 s.

Tests: 299 passed, 2 skipped.

Fixed during the checks:
1. `ready` resolved before the poster arrived. The room was shown under the fading boot splash, so an early tap hit the splash. Live `/` has the same splash timing; the harness now waits for the splash to go.
2. `room-player.js` and `media.js` were downloaded twice: once as preloads with `?v=` and once as bare static imports.
3. A station paused the room on `show()` while it was still waiting for its poster. The room stood still for up to 2.2 s. It now pauses in `go()`.

## Problems left

1. **Horo:** the canary horo clip (Oct, 540×958, upscaled) is a 1.32× zoom of the dome.
   - Leo, virgo, capricorn, aquarius, pisces and cancer sit above the clip's top, so they cannot be tapped. On Pixel 7, 13 of 16 horo buttons are visible against 16 on `/`.
   - Your own sign's glow is off screen when it is one of those six.
   - The clip also shows a "Vidu AI" watermark at the bottom right.
   - The period stars, the reading and the sky line work.
   - The old horo idle loop is no fallback: its seam is RMS 3.8 / local 19.5.
   - A horo clip with the whole ring is needed.
2. **Cold 3G:** a station whose clip is not cached yet shows its poster for 3–9 s (tarot, sphere, coffee, dream, gift, advisor), as on /canary. There is no black and no freeze.
3. Canary problems that still apply: ping-pong turns on coffee, gift, aura, advisor, dream, horo, num and chart; num and chart are not sharper.
4. The cover crop cuts about 10 % on each side on tall phones. The old room fitted the width and filled the bands with the mirror band.
5. Not yet tested in Telegram on a real phone: autoplay, BackButton and `go()` timing.
6. The station json `canary` rects come from template matching at 360 px wide. They are accurate to about ±2 px at 720 wide.

## Rebuild

```
python -m scripts.build_next          # static/next/index.html + static/next/chamber/media.js
BOT_TOKEN=123:dummy BOT_ENABLED=false DATABASE_URL=sqlite+aiosqlite:///… uvicorn app.main:app --host 127.0.0.1 --port 8766
py -3.13 D:\AST\canary-tools\next_check.py http://127.0.0.1:8766 check-videos next-<hash> trips 10
py -3.13 D:\AST\canary-tools\next_analyze.py check-videos\next-<hash>.json
%LOCALAPPDATA%\astro-tools\Scripts\python.exe D:\AST\canary-tools\next_pixmotion.py check-videos\next-<hash>.json check-videos\next-<hash>.webm
```

To check live `/` with the same script, set `NEXT_PATH=` (empty) and use part `all`.

## Phone-video fixes (2026-11-28)

The owner filmed 8 minutes of /next on an Android phone. Four fixes, /next only.

1. **Room order** (`static/next/chamber/room-player.js`, `living.js`).
   - The room loops now play in a fixed, repeating order: cat-idle, raven-preen, cat-lick, smoke, raven-tilt, cat-look, cat-yawn.
   - A loop that has not downloaded yet is skipped. The next downloaded one in the order plays instead.
   - The same clip never plays twice in a row while another one is ready.
   - The smoke never plays twice within 5 clips (new `rare` / `rareGap` options).
   - Download queue: the first 3 loops in that order, then the station clips, then the other 4 loops. Downloads are still one at a time and still pause while a station is open.
   - **Note:** this /next copy of `room-player.js` is no longer a byte copy of `static/canary/room-player.js`. The repo-root `room-player.js` (the owner's master copy) was not changed.
2. **Long press** (`frontend/app-next.html`).
   - CSS: `-webkit-touch-callout: none` and `user-select: none` on the page; `-webkit-user-drag: none` on img, video and canvas. Text fields are exempt.
   - JS: `contextmenu` and `dragstart` are cancelled everywhere except in input, textarea, select and contenteditable.
   - Every img, video and canvas gets `draggable = false`, including ones added later (MutationObserver).
3. **Horo labels** (`station2.js` `showTip`).
   - The tip is measured and kept 10 px inside the screen. A tip wider than the screen wraps. A tip with no room below its target goes above it.
   - Before, the tip's centre was clamped at 70 px from the edge, which cut long Georgian names.
   - The tarot and ball tips get the same horizontal clamp.
4. **No blended scenes** (`station2.js` `cut`, `tarot2.js`, `sphere2.js`, `main.js`, `chamber.css`).
   - Scene hosts no longer fade over each other; they cut.
   - Opening: the zoomed room fades to the station's bar colour (200 ms). The station is put under the colour, then the colour fades away (220 ms).
   - Back: the station fades to its bar colour. The room is shown under the colour (`hide(under)`), then the colour fades away while the room walks out.

Checks (`D:\AST\canary-tools\next_fix_check.py` + `next_fix_analyze.py`, `next_check.py` with `PHONE=tall`). Logs are in `check-videos/fix/` (not committed).

- **Smoke** (Fast 3G, 4× CPU, 8 station visits in the first 2 min).
  - Smoke played 0 times on both phones. It is downloaded only after the station clips.
  - The room cycled cat-idle → raven-preen → cat-lick.
- **Long press** (CDP touch; headless Chrome never fires the long-press `contextmenu`, so the check fires that event at the touched element).
  - The menu and drag are cancelled on the room, coffee, the tarot picture, the spread choice, the deck and a card.
  - 0 of 66–72 img/video/canvas elements are draggable.
  - Control: a textarea keeps its menu.
  - Hold-to-shuffle still completes (hold → shown).
- **Horo, ka:** all 12 labels are fully on screen on Pixel 7 and 1080×2400.
- **Transitions:**
  - Per-frame (rAF) log: 0 frames with two scenes visible (> 3 %) out of ~7,550 per phone (16 transitions each) and ~1,190 per phone in the blend run.
  - CDP screencast of the coffee and tarot back transitions: 45–98 fps, saved as JPEGs.
- **10 round trips, both phones:**
  - The room is never still after Back (first motion 0.13–0.25 s).
  - 0 doubled videos.
  - On cold Fast 3G, dream showed no motion within its 8 s. This is the known slow-download problem, and it is now slightly later because two room loops download before the station clips.

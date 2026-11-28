# Canary room player (audit Q8): report

Branch `canary-player` (from origin/main e7de0be), code commit `a100174`. Not pushed. Recording:
`check-videos/canary-a100174.webm` (+ `.json` raw log, `_an.json`, `_px.json`).

## v2 (this commit): new room-player.js, forward station loops, files <= 1.5 MB

- `static/canary/room-player.js` is now a byte copy of the repo-root file (downloads one at a time, background downloads
  stop while a station is open, `prefetch` option). `build_page.py` still drops only its `export` keyword when inlining.
- `canary.js`: the room gets `prefetch` = every station clip in on-screen order (horo, moon-cat, moon-breath, aura, num,
  dream, sphere, tarot, coffee, advisor, gift, chart). The canary's own idle prefetch is removed. A station starts on the
  next task after `room.pause()`, so it never picks up the room's aborted download of its own clip. Stations with two
  loops (moon) get both, and the player chains them.
- Seam rule: last frame vs first frame on the room-loop scale (blurred grey 180×320). The limit is the worst room value,
  RMS 1.81 / local 7.3. Side-by-side seam images are in `check-videos/clip-check/<station>-seam*.png` (not committed).

| station | clip | mode | seam src (RMS / local) | seam enc | MB | CRF | sharp vs v1 |
|---|---|---|---|---|---|---|---|
| tarot | tarot-breath | forward | 0.77 / 4.8 | 0.97 / 5.3 | 0.27 | 28 | 1.00 |
| sphere | sphere-swirl | forward | 1.13 / 4.2 | 1.36 / 4.4 | 0.47 | 28 | 1.00 |
| moon | moon-cat + moon-breath | forward, chained | all 4 joins ≤ 0.88 / 4.6 | ≤ 1.16 / 4.5 | 0.39 + 0.22 | 28 | 0.87 (moon-cat is now first) |
| coffee | coffee-steam | **ping-pong (forward rejected)** | 1.66 / **18.6** | turn 0.69 / 9.3 | 1.08 | 28 | 1.00 |
| gift | gift-glow | **ping-pong (forward rejected)** | 1.18 / **9.6** | turn 0.15 / 1.9 | 1.50 | **33** | 0.86 |
| aura | aura-swirl | **ping-pong (forward rejected)** | 1.26 / **8.3** | turn 0.14 / 1.3 | 1.31 | 28 | 1.00 |
| advisor | advisor-breath | ping-pong | — | turn 0.97 / 12.5 | 0.79 | 28 | 1.00 |
| dream | dream-book | ping-pong | — | turn 0.47 / 6.0 | 1.34 | 28 | 1.00 |
| horo | horo | ping-pong | — | turn 0.43 / 3.4 | 0.42 | 28 | 1.00 |
| num | num | ping-pong | — | turn 0.49 / 4.3 | 0.99 | 28 | 1.00 |
| chart | chart | ping-pong | — | turn 1.73 / 15.9 | 0.80 | 28 | 1.00 |

- Rejected forward seams, checked by eye too (`*-seam-forward-REJECTED.png`): coffee's steam, gift's sparkle along the
  lid and aura's mirror swirl are in different places in the last and first frames, so a forward loop would jump there.
- Only gift needed a higher CRF (33) to fit 1.5 MB. All other files are CRF 28, as before.
- Station media is now 10.8 MB, down from 12.7 MB (posters included).

### v2 checks

Same setup as below: Pixel 7, 4× CPU, Fast 3G, preload `none`, cold cache, candle-masked pixel check, 11 round trips
(8 s on the station, 6 s in the room). Two runs: `canary-v2-cold` (first tap at 0.87 s) and `canary-v2-room20` (20 s
in the room, then every station once). "Moves" is the visible video's `currentTime` advancing after the open.

| station | moves after open, cold (s) | moves after open, after 20 s in the room (s) |
|---|---|---|
| tarot (opened first) | 5.1 | 2.7 |
| sphere | 3.9 | 3.9 |
| coffee | 7.4 | 7.2 |
| moon | 3.3 | 0.37 |
| dream | **not within 8 s** | **not within 8 s** |
| advisor | 5.7 | 0.41 |
| gift | 7.9 | 4.8 |
| aura | 0.42 | 0.43 |
| horo | 0.41 | 0.36 |
| num | 0.38 | 0.34 |
| chart | 0.43 | 0.41 |

- Room: moves 0.34–0.46 s after every Back, longest still 0.0 s (masked pixel check too). No double videos, no
  disappearance, no freeze over 0.14 s while shown (that small value is the poster-to-video hand-off).
- Wire: 11.65 MB (cold run), 11.34 MB (room20 run), down from 15.47 MB.

### v2 problems left

1. **A background download that a station open aborts starts again from zero.** With 6 s room stays on Fast 3G
   (about 1 MB), a clip over about 1 MB never finishes in the background. dream (1.34 MB) did not move within 8 s in either run;
   coffee and gift took 5–8 s. Fixes for the owner to choose:
   - let the room's in-flight download finish when it is the clip of the station being opened, so the station
     reuses it;
   - or resume with a Range request instead of restarting;
   - or make dream smaller with a shorter ping-pong.
2. The 20 s in the room cover only the room loops (about 14 s for 2.5 MB) plus horo and part of moon. tarot is 8th in
   on-screen order, so it still waited 2.7 s.
3. Coffee, gift and aura stay ping-pong. Their steam, glow and swirl reverse at the turn. Advisor and chart have the
   largest turn motion (local 12.5 and 15.9).
4. v1 problems 3–6 below still apply: num and chart are not sharper, the painting differs from room3, no real-phone
   Telegram test yet, and the canary is visual only.

## v1 (a100174)

## What was added

- `static/canary/index.html`: the canary page. It inlines `room-player.js` (only `export` dropped) and `canary.js`
  (only the import line dropped), plus the media list. That makes one request on 3G, so the room can be tapped at
  0.86 s instead of 2.1 s with three module files.
- `static/canary/room-player.js`: a copy of the repo-root file. Its logic is unchanged; only the header comment
  differs. `intro = null`.
- `static/canary/canary.js`: the shell.
  - The room's `RoomPlayer` is created once and stays mounted.
  - Each station gets its own `RoomPlayer` (one clip) on first open. It is kept after that, never recreated.
  - Opening a station calls `room.pause()`. Back (the on-screen button or Telegram's BackButton) pauses the station
    and calls `room.resume()`.
  - The canary has no held frames, patches, actors, delta clips, blends, blur, mix-blend-mode, mirror band, intro or
    code-drawn candle light.
  - A 36×64 inline first frame shows under each poster until the poster arrives, so a station is never black.
  - While the room is idle, an idle prefetch loads station posters, then clips, one at a time.
- `static/canary/media/*`: every file name carries a content hash. 6 room loops, 11 station ping-pongs and 12
  posters, 15.5 MB in all.
- `app/main.py`:
  - `GET /canary` serves the page with `no-cache`.
  - `Cache-Control: public, max-age=31536000, immutable` is set only for `/static/canary/media/`.
- `app/bot/handlers.py`: hidden `/canary`, limited to `is_admin` (settings.admin_ids). It sends a WebApp button to
  `<public_base_url>/canary`. It is not in the command menu or `set_bot_texts`, and BotFather was not touched.
- Every existing `frontend/` and `static/` file is byte-identical: `git diff origin/main..canary-player -- frontend
  static/chamber static/img static/index.html` is empty. Tests: 299 passed, 2 skipped.

## Media (source: `D:\AST\art-reference\video2\`, no new generations)

Encode settings: H.264, `-preset veryfast -crf 28`, yuv420p, no audio, `+faststart`, at most 720×1280.

**Room loops.** These are the original start=end clips, re-encoded. Grey difference is measured after blur
(180×320), as RMS / local (largest 9×9 block).

| clip | first vs last, source | first vs last, encoded | file |
|---|---|---|---|
| cat-idle | 1.13 / 5.6 | 1.22 / 3.7 | 0.38 MB |
| cat-lick | 0.92 / 3.4 | 1.16 / 3.4 | |
| cat-yawn | 1.02 / 3.6 | 1.39 / 5.0 | |
| cat-look | 0.93 / 3.8 | 1.19 / 4.1 | |
| raven-preen | 1.00 / 6.0 | 1.20 / 3.8 | |
| raven-tilt | 1.19 / 7.1 | 1.60 / 5.0 | |

- **Joins** (all 30 orders, last of A → first of B): at most RMS 1.35 / local **7.3** in the source and 1.81 /
  **5.2** after encoding. All are ≤ 10 grey.
- The 6 loops total **2.51 MB**.
- **Poster:** the first frame of the encoded cat-idle (webp q82). No `last.webp`, `hd.webp` or `*-full.png` is used.

**Stations: ping-pong.** Each file plays frames 0..N−1 forward, then N−2..1 reversed, so no frame is doubled at
either turn.

| station | clip | MB | loop join (RMS / local) |
|---|---|---|---|
| tarot | tarot-breath | 0.52 | 0.85 / 4.4 |
| sphere | sphere-swirl | 0.92 | 1.25 / 4.8 |
| coffee | coffee-steam | 1.08 | 1.17 / 9.3 |
| moon | moon-breath | 0.44 | 1.06 / 3.8 |
| dream | dream-book | 1.34 | 1.48 / 8.2 |
| advisor | advisor-breath | 0.79 | 1.43 / 10.7 |
| gift | gift-glow | **2.91** | 1.46 / 5.0 |
| aura | aura-swirl ⚠ | 1.31 | 1.23 / 4.9 |
| horo | horo-loop ⚠ (Oct, 540×958) | 0.42 | 1.50 / 5.3 |
| num | num-loop ⚠ (Oct) | 0.99 | 1.33 / 5.1 |
| chart | chart-loop ⚠ (Oct) | 0.80 | 1.61 / 6.0 |

- ⚠ **aura:** both aura-swirl and aura-wisp exist. I picked swirl because it is the same "ambient" kind as
  sphere-swirl. Please confirm.
- ⚠ **horo, num, chart:** no 2026-11-27 clip exists, so these use the only clip named for the station. They are the
  older, softer Oct clips.
- No station is still-only.

## Checks

Setup:
- Playwright with Chrome, emulated Pixel 7, 4× CPU, Fast 3G (562.5 ms latency, 180 KB/s), `preload` forced `none`,
  cold cache.
- The first tap was 0.8 s after navigation and landed at **0.86 s**.
- 11 round trips: one per station, 8 s on the station, then Back and 6 s in the room.

How each column is measured:
- **Still:** the visible top-most video's `currentTime` does not advance between 100 ms samples, or no video is shown
  (poster).
- **Pixel still:** from the recording, a frame compared with the frame 0.5 s earlier. Candle-flame spots
  (room3/station json, r ≥ 26 px) and the Back button are masked.

| scene | first motion after open (s) | longest still (s) | pixel still, masked (s) | froze while shown | disappeared | doubles | top sharpness vs today | MB |
|---|---|---|---|---|---|---|---|---|
| room (11 returns) | 0.34–0.43 | **0.0** | **0.0** | 0 | no | 0 | **6.4×** (vs room3.mp4) | 2.68 |
| tarot (opened at 0.86 s) | 8.6 | 7.6 | 4.9 | 0.09 | no | 0 | 1.8× | 0.60 |
| sphere | — (not within 8 s) | 7.6 | 3.6 | 0 | no | 0 | 1.05× | 1.03 |
| coffee | 7.3 | 6.8 | 5.1 | 0.10 | no | 0 | 1.5× | 1.18 |
| moon | 3.8 | 3.2 | 1.8 | 0.10 | no | 0 | 3.3× | 0.55 |
| dream | — | 7.5 | 5.6 | 0 | no | 0 | 4.3× | 1.47 |
| advisor | 5.8 | 5.3 | 3.4 | 0.11 | no | 0 | 2.5× | 0.91 |
| gift | — | 7.6 | 5.6 | 0 | no | 0 | 3.2× | 3.05 |
| aura | — | 7.7 | 4.7 | 0 | no | 0 | 1.2× | 1.46 |
| horo | 3.5 | 3.0 | 1.5 | 0.10 | no | 0 | 1.6× | 0.50 |
| num | 6.8 | 6.3 | 4.5 | 0.08 | no | 0 | 0.94× | 1.10 |
| chart | 5.8 | 5.3 | 3.5 | 0.03 | no | 0 | 0.99× | 0.91 |

Notes on the table:
- **MB** is bytes over the wire (the run total is 15.47 MB).
- **Top sharpness** is the Laplacian variance of the top 25 % at 720 wide, on a temporal median of 5 frames, compared
  with today's scene `.mp4` in origin/main. Today's `hd.webp` overlays are not included.
- **Doubles:** at no sample were two videos shown at once.
- **Joins** are instant element switches. The gap between the last frame of one clip and the first frame of the next
  was 15–132 ms. At 4× CPU that is a hold of up to about 3 frames, with no blend and no ghost.
- **Freezes:** no video ever froze for more than 0.11 s while shown. That small value is the hand-off from poster to
  video.

## Problems left

1. **Stations on cold 3G wait 3–9 s for their clip.** They show the poster meanwhile: no black, no freeze, but still.
   Four stations (sphere, dream, gift, aura) did not move within 8 s.
   - The first station opened right after start shares the line with the room's 5 background loops, because
     `room-player.js` starts them all at once. Hence tarot's 0.52 MB took 8.6 s.
   - Fix options (not done, because they change room-player logic or need the owner's call):
     - fetch the room's remaining loops one at a time, and not while a station is open;
     - smaller station files (gift is 2.9 MB);
     - a shorter ping-pong.
   - Later opens are instant once a clip is cached. The idle prefetch fills the cache after about 8 s of room idle.
2. **Ping-pong turns are visible as motion reversal** (smoke or steam going backwards). Advisor, chart and coffee have
   the largest per-frame motion at the turn (local 9–16). True start=end station clips are still needed, per audit Q6.
3. **num and chart are not sharper than today** (same Oct sources). Horo is 540×958, upscaled.
4. **The room painting changes:** the Flow clips' painting is not today's room3. The room3.json hotspots still line up
   (checked by screenshot). On Pixel 7 the cover crop cuts about 51 px from each side.
5. **Not tested in Telegram on a real phone.** Autoplay in the WebView and the BackButton need one check with the USB
   inspector.
6. **Canary is visual only:** a station shows its moving picture and Back, not its reading UI.

## Rebuild

Scripts are in `D:\AST\canary-tools\`. Use the tool venv `%LOCALAPPDATA%\astro-tools` for cv2.

- `prep.py <media dir>`: measure and encode.
- `lq.py`: inline placeholders.
- `build_page.py`: index.html from `canary_template.html` + `manifest.json` + the two .js sources.
- `check.py`, then `analyze.py` and `pixmotion.py`: the checks.
- `sharp.py`: sharpness.
- Local server: `BOT_TOKEN=123:dummy BOT_ENABLED=false DATABASE_URL=sqlite+aiosqlite:///… uvicorn app.main:app
  --host 127.0.0.1 --port 8765`.

# Room perf report (room-v2, 2026-10-25)

**Method:** `python -m scripts.measure_stations [none|fast3g|fast4g]`. It serves the real `static/index.html` (demo mode) with the app's gzip and cache rules at 412x915, 4x CPU slowdown and a cold cache. Fast 3G = DevTools preset (1.44 Mbit/s, 562 ms RTT; DevTools' current "Slow 4G" uses the same numbers). Fast 4G = 9 Mbit/s, 165 ms. Stations are opened through `__chamber.open` after the room has idled (every poster loaded). The room tap's 1.05 s walk-in runs alongside the open and is not counted. The tunnel itself was **not** measured here (see the last section).

**First load** (FCP / room poster / room video's first frame / room ready / bytes at ready):
none 0.8 / 1.9 / 1.9 / 2.2–2.5 s / 2.4 MB · **Fast 3G 1.6 / 5.9 / 6.5 / 6.5 s** / 0.45 MB · Fast 4G 0.7 / 2.1 / 2.2 / 2.8 s / 1.2 MB.
Before the room is ready the page makes 23 requests, 8 of them JS/CSS loaded through a 2–3 level module chain. On the main thread there are 3–4 long tasks (max ~220 ms, ~450 ms total).

**Stations.** Each cell is tap → interactive / tap → video's first played frame, in seconds. "KB" is the video downloaded by that first frame on Fast 3G. `*` marks a second visit.

| station | webm MB | none | Fast 3G | Fast 4G | KB @frame (3G) | leave → room ms (max) | longest task on enter ms |
|---|---|---|---|---|---|---|---|
| tarot | 2.1 | 0.54 / 0.20 | 0.61 / 1.54 | 0.60 / 0.54 | 103 | 39 | 0 |
| sphere | 2.3 | 0.56 / 0.23 | 0.57 / 1.37 | 0.54 / 0.43 | 103 | 19 | 143 |
| gift | 1.9 | 0.55 / 0.20 | 0.50 / 1.40 | 0.55 / 0.44 | 133 | 19 | 0 |
| coffee | 1.9 | 0.54 / 0.19 | 0.53 / 1.28 | 0.57 / 0.43 | 100 | 19 | 64 |
| advisor | 2.5 | 0.55 / 0.23 | 0.54 / 1.65 | 0.54 / 0.51 | 166 | 21 | 66 |
| dream | 2.2 | 0.60 / 0.26 | 0.60 / 1.51 | 0.55 / 0.47 | 135 | 18 | 68 |
| moon | 1.9 | 0.52 / 0.14 | 0.49 / 1.21 | 0.53 / 0.39 | 100 | 19 | 0 |
| aura | 2.5 | 0.54 / 0.22 | 0.54 / 1.62 | 0.54 / 0.48 | 170 | 19 | 95 |
| horo | 2.2 | 0.56 / 0.23 | 0.57 / 1.73 | 0.53 / 0.48 | 171 | 19 | 0 |
| num | 2.6 | 0.55 / 0.20 | 0.52 / 1.61 | 0.53 / 0.47 | 166 | 16 | 73 |
| chart | 2.2 | 0.59 / 0.27 | 0.55 / 1.66 | 0.57 / 0.56 | 164 | 17 | 79 |
| gift* / tarot* | – | 0.47 / 0.10–0.16 | 0.55 / 0.13–0.17 | 0.50 / 0.07–0.15 | 0 (disk cache) | 22 | 73 |

**What happens on entering a station:** the poster (`plate.webp`) and the station's JS were already fetched and decoded while the room idled, so the poster shows at once. "Interactive" is ~0.1 s of work plus the designed 440 ms fade, and it doesn't change with network speed. The video (1.8–2.6 MB, about 1.5–2 Mbit/s) is created and fetched **only on tap**. The first frame needs 100–170 KB; the rest keeps streaming while the user is in the station. Nothing is decoded twice (one `<video>`, no canvas copy). MP4s are faststart. Leaving takes 6–40 ms back to the room, with no long tasks: the video is released after a 380 ms fade, in the background. A second visit plays from the browser's disk cache with 0 bytes (heuristic caching from Last-Modified; there is no Cache-Control on media).

## Top causes, ranked by impact

1. **Video bytes over the tunnel (enter lag).** Locally, our code shows the poster in ~0.55 s and the first video frame in 1.2–1.7 s even on Fast 3G. Over a quick tunnel, every byte is limited by the home PC's *upload* speed plus Cloudflare's extra round trip. The first visit to each station pulls 1.8–2.6 MB, and the room adds 1.9 MB of its own. The owner tests in **Incognito**, which only caches in memory, so each new session downloads all of this again. Anything slower than ~1.7 s is the tunnel or upload link, not the code.
2. **First load competes with itself.** The room video starts downloading in parallel with the room's poster and JS (`living.js`: `layout()` runs before `plate.decode()`). On Fast 3G, 198 KB of `room3.webm` arrives *before* the room is ready, and 8 modules arrive through a chain where every level costs one round trip (the tunnel makes each one longer). On top of that, 3–4 long tasks (~450 ms at 4x CPU) come from parsing/running the 270 KB `index.html` and `stations.js`.
3. **Designed motion time.** A room tap = a 1.05 s walk-in plus a 0.44 s fade-in, and leaving has a 0.38 s fade-out. On a slow phone this reads as lag even when nothing is loading.

## Fix list (not implemented)

| # | fix | expected gain |
|---|---|---|
| 1 | Re-encode the room and station loops at ~0.8 Mbit/s (VP9 CRF≈40 / H.264 CRF≈28, same 720x1248@24). Needs a visual check | −45–55 % video bytes; the full video arrives 1–3 s sooner over the tunnel; first frame −0.2–0.5 s on 3G |
| 2 | Create the room video only after `ready` (after the poster decodes) | room ready −~1 s on Fast 3G (less over a fast link) |
| 3 | `<link rel="modulepreload">` for the 7 chamber modules in `index.html` | −1–2 round trips: −0.3–0.8 s first load over the tunnel |
| 4 | Start the station video on pointerdown (the glow), before the walk finishes | first frame −0.1–0.3 s |
| 5 | Test via the deployed host, in a normal tab, not Incognito | removes the upload cap, the tunnel round trip and cold-cache repeats |
| 6 | (design call) walk 1050→700 ms, fade-in 440→300 ms | −0.35–0.5 s felt on every enter |
| 7 | `Cache-Control: public, max-age=604800` for chamber media (URLs carry `?v=`) | repeat visits stay cached past the heuristic window; small |

**To measure the tunnel's share (owner, with the usual uvicorn + cloudflared running):**
`curl -so NUL -w "%{time_starttransfer} %{time_total} %{speed_download}\n" -H "Range: bytes=0-" <URL>/static/chamber/room2/gift/gift.webm`
Run it once with `http://127.0.0.1:8000` and once with the trycloudflare URL. Total time over the tunnel ÷ 2 MB is the upper bound on video speed the phone can get.

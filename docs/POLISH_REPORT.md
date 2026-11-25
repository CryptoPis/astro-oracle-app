# Polish report (branch night-run)

Backup tag: `backup-before-polish` (the night-run tip before this work). Nothing pushed, merged or deployed.

## Phases

| # | Phase | Status | Commits |
|---|-------|--------|---------|
| 1a-d,f | Video plays once and holds (assets rebuilt forward-only, last-frame stills, living.js, end-frame sheets, tests) | DONE | see git log |
| 1e | "Life" layer on held frames (flicker, motes, glow) | DONE | see git log |
| 2 | Remove the guide raven; wisp pointer | DONE | see git log |
| 3 | Horoscope dome bug | DONE | see git log |
| 4 | Sound starts late | DONE | see git log |
| 5 | Per-station hints | DONE | see git log |
| 6 | Aura selfie: live camera + head-turn check | DONE | see git log |

## Decisions (the owner is away: reasonable readings, logged)

- Phase 1: the ping-pong was baked into the files (scripts/room2_assets.py `pingpong()`), and living.js also set `loop = true`. Both gone: each clip is now the source as made, forward only, `loop:"once"` in its json, plus `last.webp` (its held frame).
- All 12 end frames were checked by sheet (dist/motion/room2/endframes/) and by sharpness/step metrics: none blurs, glitches or drifts, so no trim was needed (`TRIM` in the asset script stays empty).
- The room's intro that is interrupted by a station jumps to its last frame when the room hides, so coming back never replays or resumes it.
- Moon station: the painted moon's drift follows the video's time; once the video ends it holds the offset of the clip's end (`lv.ended`).

## Numbers

- Video bytes (webm + mp4, all 12): 27.2 MB before, 13.3 MB after (cap was 25.9 MB).
- Poster/last stills: 12 x ~100 KB `last.webp`, fetched with their video only, not while the room idles.
- Phase 3: reproduced at 358x800, 360x780, 412x915 and 358x640 (toolbar): (a) the month star lay over the Pisces medallion (z-index) so a tap on Pisces opened a reading instead of choosing; (b) the reading's parchment (66% of the height, anchored at the bottom) covered the ring's lowest medallions (Virgo, Capricorn, Aquarius, Pisces) so no other sign could be chosen while it was open. Fixed: one click handler gives the touch to the nearest centre; the scroll opens below the ring (`--h2-top`); a medallion closes an open reading and chooses. I could not reproduce a literally cut-off top in headless Chrome; if the phone still shows one, send a screenshot.
- Phase 4: Chrome on Android does not count `pointerdown` as a user activation for audio, and the room's module loaded only after the language tap, so the picker's tap never unlocked anything. A small gate in app.html (`window.__astroAudio`) now makes and resumes the one AudioContext on the first gesture of any kind (pointerdown/up, touchend, click, keydown); main.js adopts it (also when the gesture came before the room was ready). FULL: the fire, rain and music are fetched and decoded in an OfflineAudioContext while the room idles (requestIdleCallback, after the room is ready), so the ambience starts about 150-200 ms after the first touch (scripts/sound_check.py, localhost). LITE / Data Saver: fetched on the gesture. The station's own sound plays on pointerdown of its object; its bed (`setScene`) starts as the walk begins. The sound button pulses (`.wait`) until the context runs. Mute persists in `astro.sound` and a muted profile never makes a context.
- Phase 5: the uniform gold glow (outline plus a flat gold fill) is gone. Each of the 11 stations has its own look from a data table (`LOOKS` in room2.js: tarot warm halo + embers, advisor/black candle dark violet-gold flame + embers, sphere violet pulse + orbiting sparks, gift lid-seam light + gold motes, coffee amber steam, dream silver-blue sparks, moon cool shimmer + dust, aura violet-teal ripple, horo twinkles + constellation line, num turning brass ring + glints, chart sepia-gold ink shimmer). I read "at rest at most 0.3" as a permanent faint cue (so the objects are discoverable), full on pointerdown and on the tour step; FULL only has particles (2-4), LITE one soft pulse, reduced motion a still glow. Screenshots: dist/motion/room2/hints/ (<station>-<full|lite|reduced>-<rest|pressed>.png).
- Phase 6 (a): the aura station takes only the live front camera (`photoParch({live})`: one button, no gallery, no `<input type=file>`; no live camera in the WebView = a kind message and the steps to allow it, `u2_e_live` / `camLiveOnly`). The server requires `source=live` for aura (422 `bad_source` before any coin or AI quota). The coffee cup keeps its normal upload.
- Phase 6 (b): library chosen: MediaPipe BlazeFace short-range detector (face box + 6 landmarks) run by TensorFlow.js 3.21.0, both Apache-2.0, self-hosted in `static/chamber/vendor/liveness/` (README there). Size: 1.58 MB raw, 1.47 MB measured over the wire on the dev server (no gzip) and about 0.65 MB with the app's gzip; cached a year (`immutable`, `?v=`). Loaded only when the camera opens inside the aura station. Rejected: MediaPipe Face Landmarker (9 MB wasm + 3.7 MB model), face-api.js (unclear licence of its weights; its tfjs is old). Yaw is read from the nose offset between the eyes; success = both sides beyond 0.22 eye distances (two frames each) within 6 s of the first face, the face never gone for more than 0.8 s; no face at all for 8 s = failure.
- Phase 6 (c): the verdict lines are Medea's ("I see you." / "I cannot see you clearly yet. Face the light and turn slowly, left, then right.", ka and ru too) with a retry button; a failed check sends nothing and costs nothing. If the library does not load (offline/slow, 12 s), one live frame goes with `liveness=unavailable`; the server counts `liveness_unavailable` / `liveness_ok` per day and /stats shows them.
- Phase 6 (d), honest: a client-side check is a deterrent and a cost guard, not security: anyone who controls their own phone can bypass it (fake camera, a modified page); the server's strict AI face check stays the real gate for what is accepted. PRIVACY_POLICY.md now says the frames are checked on the device and one frame is sent and never stored.
- Phase 6 (e): tests: tests/test_liveness.py (tracker in Node, flow wiring, station options, library size/licence, words in 3 languages), tests/test_api.py (non-live source rejected without charge, counters in /stats), scripts/aura_check.py (real browser: no gallery, success sends one request, no turn / no face / one side send nothing and retry works, library failure fallback, the REAL library loads lazily and runs on Chrome's fake camera). offline_check and a11y_check pass (the tour's skip link got a 44 px hit area). The check on a real camera and a real face is the owner's phone test.

## Numbers (python -m scripts.measure_stations fast3g: 412x915, 4x CPU slowdown, cold cache; before = tag backup-before-polish)

| | before | after |
|---|---|---|
| first paint | 1844 ms | 1820 ms |
| room poster painted | 4785 ms | 4808 ms |
| room interactive | 5443 ms | 5417 ms |
| room video first frame | 6832 ms | 6495 ms |
| bytes at room ready | 697 KB | 632 KB |
| station: open -> interactive | 504-584 ms | 531-600 ms |
| station: open -> video first frame | 1225-1546 ms (tarot 1555) | 1232-1540 ms (tarot 1564) |
| video bytes, all 12 (webm+mp4) | 27.2 MB | 13.3 MB (one clip, forward) |

A first version of the idle audio pre-decode made the stations' first frame 0.5-1.0 s slower (the 1.7 MB music download competed with the station video on a slow link, and the held-frame still was fetched beside the video's first bytes). Fixed: only the fire and rain (0.55 MB) are pre-decoded, at low priority, after the room's own video has arrived, and dropped the moment a finger is on a station; the music comes with the gesture as before; `last.webp` is fetched once the video plays. After the fix the numbers above.

## Other decisions and fixes made while verifying

- The room-to-scene crossfade could show a one-frame dark gap on a slow frame (the room left 110 ms after her scene was fully opaque). The room now stays 520 ms longer under her scene (invisible: it is covered). The regression is green at 360x780, 412x915 and 358x800, FULL and LITE (`--phone 358x800` runs one size).
- `ARGS` of the check scripts now include Chrome's fake camera (the aura selfie is live only; `scripts/aura_check.py`, `live_selfie()` in room2_stations.py, with a fake detector that is honoured only in demo builds).
- The tour's skip link got a 44 px hit area (a11y_check).
- Reduced-motion "calm" life layer shows one flame glow and one window glow at most (not literally one element).

## Clean stations and the finger guide (phone test)

- **No outlines.** The always-visible station cues (outline, ring, particles, seam, steam) are gone in FULL, LITE and demo; a station's hit area is invisible. A finger down (pointerdown) lights a brief soft radial glow, opacity only, no border (`scripts/hints_check.py`: opacity 0 at rest, no child, border, outline or shadow, takes no taps).
- **Finger guide** (`tour.js`, replaces the wisp): an inline-SVG pointing hand walks table, ball, chest, cup, moon window with a whisper bubble (`tour_<station>` lines in ka/en/ru). The hand/bubble sit below the object (above if there is no room), inside the safe area, never over the middle half of the object (`scripts/finger_check.py`, 360x780, 358x800, 412x915, FULL and LITE). Key `astro.ghTour` is reused, so nobody sees it twice; the compass has "show me around again" (`tour_replay`).
- Any tap ends it at once and opens the station if one was tapped. Idle nudge: 25 s without a touch, one unopened station, fade, at most 3 per session, never over a station/sheet/hidden app. Reduced motion and LITE: fade only (no travel, no pulse). All timers are cleared on leave and while hidden; no rAF.
- The old skip link and `tour_hi/last/skip` texts are removed (a tap anywhere is the skip).

# Polish report (branch night-run)

Backup tag: `backup-before-polish` (the night-run tip before this work). Nothing pushed, merged or deployed.

## Phases

| # | Phase | Status | Commits |
|---|-------|--------|---------|
| 1a-d,f | Video plays once and holds (assets rebuilt forward-only, last-frame stills, living.js, end-frame sheets, tests) | DONE | see git log |
| 1e | "Life" layer on held frames (flicker, motes, glow) | DONE | see git log |
| 2 | Remove the guide raven; wisp pointer | DONE | see git log |
| 3 | Horoscope dome bug | TODO | |
| 4 | Sound starts late | TODO | |
| 5 | Per-station hints | TODO | |
| 6 | Aura selfie: live camera + head-turn check | TODO | |

## Decisions (the owner is away: reasonable readings, logged)

- Phase 1: the ping-pong was baked into the files (scripts/room2_assets.py `pingpong()`), and living.js also set `loop = true`. Both gone: each clip is now the source as made, forward only, `loop:"once"` in its json, plus `last.webp` (its held frame).
- All 12 end frames were checked by sheet (dist/motion/room2/endframes/) and by sharpness/step metrics: none blurs, glitches or drifts, so no trim was needed (`TRIM` in the asset script stays empty).
- The room's intro that is interrupted by a station jumps to its last frame when the room hides, so coming back never replays or resumes it.
- Moon station: the painted moon's drift follows the video's time; once the video ends it holds the offset of the clip's end (`lv.ended`).

## Numbers

- Video bytes (webm + mp4, all 12): 27.2 MB before, 13.3 MB after (cap was 25.9 MB).
- Poster/last stills: 12 x ~100 KB `last.webp`, fetched with their video only, not while the room idles.

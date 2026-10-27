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
| 6 | Aura selfie: live camera + head-turn check | TODO | |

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

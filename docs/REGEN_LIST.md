# Station clips to regenerate at 1080p (Sprint 1, phase B, 2026-11-25)

Why regenerate at all: every scene's video is 720 wide at best, and most of it moves, so the sharp plates of phase B
show only where nothing moves (cinemagraph) or until the video fades in (x4v3 plate). A clip generated at
1080 x 1920 **from the art original as its first frame** lines up with the original exactly (as the Kling room, num and
chart clips do today: scale 0.766, 0.3-0.4 px error at 720), so the original can be the plate everywhere, and the moving
parts are sharp too.

## Done: 2026-11-26 (Google Flow, Veo 3.1 Lite, 720 x 1280, 8 s, no mark; commit "stations: Veo clips + play-once")

Every scene now **plays once** and holds its sharp last frame (no idle loop, no dissolve), so "last frame = first frame"
no longer matters. The five below came as 720p, not 1080 (Flow's Lite tier); they register on the art original at
0.41-0.51 px (720), as well as the Kling clips.

| Scene | Registration RMS (720 / 1080) | Motion mask | Cinemagraph | Notes |
|---|---|---|---|---|
| tarot | 0.45 / 0.67 px | 60.5% | yes (the original over the video) | locked camera; one raven |
| coffee | 0.41 / 0.61 px | 75.8% | yes | locked camera |
| dream | 0.44 / 0.66 px | 82.6% | yes | locked camera; one owl, one raven |
| ~~advisor~~ | 0.44 / 0.67 px | 100% | no | first pass: a slow camera push; **retaken 2026-11-27**, see below |
| ~~moon~~ | 0.51 / 0.76 px | 99.1% | no | first pass: a slow camera push; **retaken 2026-11-27**, see below |

## Done: 2026-11-27 (Google Flow, Veo 3.1 Lite, 720 x 1280, 8 s, locked camera; commit "stations: Veo clips for gift/sphere, locked-camera retakes for advisor/moon")

gift and sphere are new; advisor and moon are locked-camera retakes (first passes in `video2/old-2026-11-firstpass/`).
All four are now cinemagraphs: the art original (940 x 1671, RGBA) over the video, intro 5.375 s, played once.

| Scene | Registration RMS (720 / 1080) | Motion mask | Cinemagraph | Notes |
|---|---|---|---|---|
| gift | 0.37 / 0.55 px | 74.5% | yes | one raven; the lid's fire rises mid-clip and settles; json places mapped from the old 720 x 1248 Grok frame; plate at q76 (poster budget) |
| sphere | 0.45 / 0.68 px | 74.1% | yes (was an x4v3 plate under the video) | one raven, one cat |
| advisor | 0.42 / 0.63 px | 93.0% | yes | locked camera; one raven |
| moon | 0.47 / 0.71 px | 76.2% | yes | locked camera; one cat; the moon itself drifts right ~15 px in the sky by 5.4 s: `track` re-measured |

Next: **aura** (then horo).

## For every clip

- **First frame:** the art original named below (`art-reference/<name>-full.png`, 941 x 1672, 9:16). Use it as is
  (do not upscale it with x4plus: it makes faces waxy).
- **Last frame = first frame** (Kling "end frame", or the tool's loop option). The idle tail is then a clean loop with
  no cross-dissolve. Today's 1.5 s dissolve makes the **two cats (moon)** and the **two-headed raven (gift)**: two poses
  of a moving animal blended together. Those errors are inside moving patches, so no plate can hide them.
- 1080 x 1920, 24 fps, 5-8 s, no watermark, no sound. **Locked camera** (no push-in, no pan, no zoom): the camera's
  drift is what makes 65-99% of a Grok clip "move" and leaves nothing for a still plate.
- Keep the motion local: the subject's small movements, flames, smoke, glows. No new objects or animals, nothing
  entering the frame, one head per creature.
- Prompt suffix for all: *"static locked-off camera, tripod shot, no camera movement, subtle natural motion only, the
  last frame returns to the first pose, no text, no watermark"*.

## The list (worst first)

| # | Scene | Today's source | Why | First frame | Suggested prompt (+ the suffix above) |
|---|---|---|---|---|---|
| 1 | ~~moon~~ done 2026-11-26, retaken 2026-11-27 (locked camera) | Grok 480 x 832 | lowest resolution; 94% of the frame moves; the cat is doubled in the idle loop; original vs clip 1.95 px (1080), 3.2 px local flow | `moon-full.png` | "Medea stands at the arched window with her back to us, her hair stirs slightly; clouds drift slowly past the full moon; the black cat on the sill sways its tail, stays one single cat; candle flames flicker" |
| 2 | ~~gift~~ done 2026-11-27 (720p, Flow) | Grok 480 x 832 | 89% moves; the raven's head is doubled in the idle loop; 1.55 px | `gift-full.png` | "Medea rests her hands on the chest, the golden glow under its lid pulses softly; the raven on the chest turns its head once and back (one head); candle flames flicker" |
| 3 | ~~tarot~~ done 2026-11-26 (720p, Flow) | 400 x 736 (lowest) | 99% moves; upscaled 1.8x today | `tarot2-full.png` | "veiled Medea sits still at the tarot table, hands resting by the cards, her veil breathes slightly; thin smoke rises from the candles; flames flicker" |
| 4 | ~~advisor~~ done 2026-11-26, retaken 2026-11-27 (locked camera) | Grok 480 x 832 | 99% moves; 1.83 px; 3.3 px local flow (the clip changed her pose) | `advisor-full.png` | "Medea in thought at her desk, a hand near her lips, barely moving; the tall black candle's flame flickers; the raven blinks" |
| 5 | ~~dream~~ done 2026-11-26 (720p, Flow) | Grok 480 x 832 | 81% moves; 1.76 px; 3.7 px local flow | `dream-full.png` | "Medea reads the glowing book, a page lifts gently; pale light motes and moths drift above it; the white owl blinks" |
| 6 | ~~coffee~~ done 2026-11-26 (720p, Flow) | Grok 480 x 832 | 96% moves; 1.51 px | `coffee-full.png` | "Medea's hand rests on the saucer; steam curls from the cup and the copper turk; candle flames flicker" |
| 7 | aura (**next**) | Vidu 720 (6% cropped for its mark) | the clip's mirror differs from the original (seam 15 levels), so no cinemagraph; a mark to crop | `aura-full.png` | "Medea before the gilt mirror, still; her reflection shimmers with slow aura colours; candle flames flicker" |
| 8 | ~~sphere~~ done 2026-11-27 (720p, Flow) | Veo 720 x 1280 | aligned (0.67 px) but 90% moves (the smoke swirl), so only a plate under the video | `sphere-full.png` | "Medea's hands hover around the crystal ball, a slow violet swirl inside it, a faint light on her face; candle flames flicker" |
| 9 | horo | Firefly 720 x 1280 | the remade dome; 97% moves | `horo-outpaint/horo_clean.png` (the clip's own first frame) | "the zodiac ring glows softly, stars twinkle in the opening, Medea below stays still" |
| 10 | num | Kling 720 x 1280 | fine as a cinemagraph today (0.58 px, 69% moves); 1080 only for sharper moving rings | `num-full.png` | "Medea turns the armillary rings slowly; the raven on top stays still; flames flicker" |
| 11 | chart | Kling 720 x 1280 | fine as a cinemagraph today (0.50 px, 76% moves) | `chart-full.png` | "veiled Medea traces the star chart with one finger; the cat on the sill blinks; flames flicker" |
| - | room3 | Kling 720 x 1280 | fine as a cinemagraph today (0.66 px, 48% moves); optional | `room3-full.png` | "smoke rises from the crystal ball up to the dome; the raven hops on its beam; flames flicker" |

Error numbers: the art original registered onto the clip's first frame (SIFT + RANSAC similarity), inlier RMS in px at
1080 wide; "moves" = the share of the frame the motion mask covers over the whole clip (intro + idle), as measured by
`D:\AST\tools\sprint1\phaseb_mask2.py`.

## After a new clip arrives

Put it in `art-reference/video2/<name>-loop.mp4` (a raw `.mp4.mp4` download is found too), rebuild it (`room2_assets <name>`,
then `alive_tails <name>`: add the name to `REBUILT` in scripts/alive_tails.py first, so it cuts the new clip, not the old
tag; a native 720 clip takes `VEO` in room2_assets, not `UP`), then run the phase B tools (`D:\AST\tools\sprint1`):
`phaseb_analyze.py <name>`, `phaseb_mask2.py <name>`, `phaseb_cine.py <name>`, then `room2_assets life` (the rebuild drops
the json's `life`; keep only the rebuilt scenes' json changes). A clip whose mask covers ~100% (a camera push) is no
cinemagraph: rebuild it with an all-ones alpha (no freeze) and drop its `hd`.
With an aligned 1080 clip most scenes can become cinemagraphs with the original as the plate.

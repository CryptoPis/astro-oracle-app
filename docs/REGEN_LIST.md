# Station clips to regenerate at 1080p (Sprint 1, phase B, 2026-11-25)

Why regenerate at all: every scene's video is 720 wide at best, and most of it moves, so the sharp plates of phase B
show only where nothing moves (cinemagraph) or until the video fades in (x4v3 plate). A clip generated at
1080 x 1920 **from the art original as its first frame** lines up with the original exactly (as the Kling room, num and
chart clips do today: scale 0.766, 0.3-0.4 px error at 720), so the original can be the plate everywhere, and the moving
parts are sharp too.

## For every clip

- **First frame:** the art original named below (`art-reference/<name>-full.png`, 941 x 1672, 9:16). Use it as is
  (do not upscale it with x4plus: it makes faces waxy).
- **Last frame = first frame** (Kling "end frame", or the tool's loop option). The idle tail is then a clean loop in
  which the creatures keep moving. Since 2026-11-25 (`scripts/loop_seams.py`) no idle blends two poses any more: the
  loop point is the clip's best, the dissolve is 0.25-0.5 s, and every creature / face whose poses differ at the seam
  is **held still** for the idle (table below). No ghosts, but those creatures only live in the intro: a clip whose last
  frame equals its first gives them back their idle life.
- 1080 x 1920, 24 fps, 5-8 s, no watermark, no sound. **Locked camera** (no push-in, no pan, no zoom): the camera's
  drift is what makes 65-99% of a Grok clip "move" and leaves nothing for a still plate.
- Keep the motion local: the subject's small movements, flames, smoke, glows. No new objects or animals, nothing
  entering the frame, one head per creature.
- Prompt suffix for all: *"static locked-off camera, tripod shot, no camera movement, subtle natural motion only, the
  last frame returns to the first pose, no text, no watermark"*.

## The list (worst first)

| # | Scene | Today's source | Why | First frame | Suggested prompt (+ the suffix above) |
|---|---|---|---|---|---|
| 1 | moon | Grok 480 x 832 | lowest resolution; 94% of the frame moves; the cat is doubled in the idle loop; original vs clip 1.95 px (1080), 3.2 px local flow | `moon-full.png` | "Medea stands at the arched window with her back to us, her hair stirs slightly; clouds drift slowly past the full moon; the black cat on the sill sways its tail, stays one single cat; candle flames flicker" |
| 2 | gift | Grok 480 x 832 | 89% moves; the raven's head is doubled in the idle loop; 1.55 px | `gift-full.png` | "Medea rests her hands on the chest, the golden glow under its lid pulses softly; the raven on the chest turns its head once and back (one head); candle flames flicker" |
| 3 | tarot | 400 x 736 (lowest) | 99% moves; upscaled 1.8x today | `tarot2-full.png` | "veiled Medea sits still at the tarot table, hands resting by the cards, her veil breathes slightly; thin smoke rises from the candles; flames flicker" |
| 4 | advisor | Grok 480 x 832 | 99% moves; 1.83 px; 3.3 px local flow (the clip changed her pose) | `advisor-full.png` | "Medea in thought at her desk, a hand near her lips, barely moving; the tall black candle's flame flickers; the raven blinks" |
| 5 | dream | Grok 480 x 832 | 81% moves; 1.76 px; 3.7 px local flow | `dream-full.png` | "Medea reads the glowing book, a page lifts gently; pale light motes and moths drift above it; the white owl blinks" |
| 6 | coffee | Grok 480 x 832 | 96% moves; 1.51 px | `coffee-full.png` | "Medea's hand rests on the saucer; steam curls from the cup and the copper turk; candle flames flicker" |
| 7 | aura | Vidu 720 (6% cropped for its mark) | the clip's mirror differs from the original (seam 15 levels), so no cinemagraph; a mark to crop | `aura-full.png` | "Medea before the gilt mirror, still; her reflection shimmers with slow aura colours; candle flames flicker" |
| 8 | sphere | Veo 720 x 1280 | aligned (0.67 px) but 90% moves (the smoke swirl), so only a plate under the video | `sphere-full.png` | "Medea's hands hover around the crystal ball, a slow violet swirl inside it, a faint light on her face; candle flames flicker" |
| 9 | horo | Firefly 720 x 1280 | the remade dome; 97% moves | `horo-outpaint/horo_clean.png` (the clip's own first frame) | "the zodiac ring glows softly, stars twinkle in the opening, Medea below stays still" |
| 10 | num | Kling 720 x 1280 | fine as a cinemagraph today (0.58 px, 69% moves); 1080 only for sharper moving rings | `num-full.png` | "Medea turns the armillary rings slowly; the raven on top stays still; flames flicker" |
| 11 | chart | Kling 720 x 1280 | fine as a cinemagraph today (0.50 px, 76% moves) | `chart-full.png` | "veiled Medea traces the star chart with one finger; the cat on the sill blinks; flames flicker" |
| - | room3 | Kling 720 x 1280 | fine as a cinemagraph today (0.66 px, 48% moves); optional | `room3-full.png` | "smoke rises from the crystal ball up to the dome; the raven hops on its beam; flames flicker" |

Error numbers: the art original registered onto the clip's first frame (SIFT + RANSAC similarity), inlier RMS in px at
1080 wide; "moves" = the share of the frame the motion mask covers over the whole clip (intro + idle), as measured by
`D:\AST\tools\sprint1\phaseb_mask2.py`.

## Held still in the idle today (2026-11-25, `scripts/loop_seams.py`, measured by `scripts/seam_check.py`)

Ghost = the worst dissolve frame against its nearest real frame, inside the region (mean of its worst 10 % of pixels,
grey levels at 180 px wide; the check fails above 6, the codec's noise is ~1-2). Before = alive_tails' 1.5 s dissolve;
after = the new cut (held regions included). "Unheld" = what the new cut would have ghosted without the hold.

| Scene | Ghost before (worst region) | Ghost after | Held still in the idle | Unheld ghost | Regenerate for idle life |
|---|---|---|---|---|---|
| moon | 45.1 (cat) | 0.6 | cat, Medea | cat 42.7, Medea 12.8 | **yes** (#1) |
| coffee | 43.7 (raven) | 0.5 | raven, Medea | raven 22.8, Medea 13.8 | **yes** |
| advisor | 42.0 (raven) | 0.5 | raven, Medea | raven 40.5, Medea 12.6 | **yes** |
| gift | 40.4 (raven) | 0.6 | raven, Medea | raven 21.3, Medea 17.5 | **yes** (#2) |
| dream | 39.5 (owl) | 1.0 | owl, Medea | owl 25.7, Medea 23.9 | **yes** (the owl settles mid-turn: WARN) |
| num | 34.9 (raven) | 0.4 | raven, Medea | Medea 23.3, raven 16.2 | yes |
| horo | 29.6 (Medea) | 0.3 | Medea | 25.9 | yes |
| chart | 25.4 (Medea) | 1.9 | raven, Medea | Medea 20.4, raven 11.3 | yes |
| sphere | 23.6 (raven) | 0.5 | raven, Medea | Medea 13.5, raven 6.5 | yes (her hands settle mid-move: WARN) |
| room3 | 22.5 (raven; cat 9.5) | 0.4 | raven, cat | raven 21.8, cat 9.9 | yes (the room's raven and cat) |
| tarot | 22.1 (Medea) | 0.6 | raven, Medea | Medea 11.6, raven 6.2 | yes (also: the camera pushes in, the idle is camera-locked) |
| aura | 8.9 (Medea) | 1.0 | Medea | 5.4 (borderline) | optional |

Every scene still needs a clip whose last frame equals its first to keep its creatures alive in the idle; none ghosts
any more. Rebuilding a scene: `room2_assets <name>` / `alive_tails <name>` then the phase B tools as below, **then
`python -m scripts.loop_seams <name>`** (it re-cuts intro + idle + last.webp from the tag's source and rewrites
video.dur / video.idle), then `python -m scripts.seam_check`.

## After a new clip arrives

Put it in `art-reference/video2/<name>-loop.mp4`, rebuild it (`room2_assets <name>`, then `alive_tails <name>`), then run
the phase B tools (`D:\AST\tools\sprint1`): `phaseb_analyze.py <name>`, `phaseb_mask2.py <name>`, `phaseb_cine.py <name>`.
With an aligned 1080 clip most scenes can become cinemagraphs with the original as the plate.

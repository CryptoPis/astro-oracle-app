# Asset requests: living paintings (Phase 2.5)

Everything below is optional: without it each station already lives through the shader (flames, water, stars, smoke,
gilt, dust, parallax). Videos make the big moments richer. Make them from the plates, never from the originals.

## Rules for every clip

- **First frame = the painting.** Start from `dist/asset-kit/<station>-first-frame.png`
  (`python -m scripts.scene_assets --art D:/AST/art-reference --kit dist/asset-kit`). Same framing, no zoom, no camera move.
- Portrait **720 x 1200** (aspect 0.6), 24 fps, muted. No text, no letters, no logos in any frame.
- Loops (`idle`, `after`): the last frame equals the first (seamless). `action`: plays once; its last frame is the first
  frame of `after` (or equals the painting again when there is no `after`).
- Each file **≤ 1 MB**, and all clips of one station together **≤ 1.2 MB** (with its painting the station stays under 1.5 MB on High).
  Idle loops play on High only, after the view rests on the station; action clips on High and Medium; none on Data Saver / 2G.
  Deliver both: `static/chamber/video/<station>-<state>.webm` (VP9) and `.mp4` (H.264).
  Then rerun the build command above; it lists them in `scenes.json`.

```
ffmpeg -i in.mp4 -vf scale=720:1200 -an -c:v libvpx-vp9 -b:v 0 -crf 40 -row-mt 1 <station>-<state>.webm
ffmpeg -i in.mp4 -vf scale=720:1200 -an -c:v libx264 -crf 27 -preset slow -pix_fmt yuv420p -movflags +faststart <station>-<state>.mp4
```

## Per station (priority first)

| station | file(s) | length | what moves | prompt (image-to-video, paste after attaching the first frame) |
|---|---|---|---|---|
| `gift` | `gift-action`, `gift-after`, still `gift-open.webp` (720 x 1200, the last frame of the action) | 3 s, 4 s loop | the lid lifts open on its hinge, warm gold light pours out, a few sparks; then the open chest glows and pulses | "The ornate wooden treasure chest slowly opens its lid on the back hinge, warm golden light spills out from inside, a few gold sparks rise. Static camera, no zoom, candlelit room, painterly fantasy style, everything else still." |
| `coffee` | `coffee-action` | 3 s | the grounds on the saucer swirl in a slow spiral, a thin wisp of steam | "Dark coffee grounds on the porcelain saucer swirl slowly in a spiral around the upturned cup, a thin wisp of steam curls up. Static camera, no zoom, the cup and the cloth stay still, painterly style." |
| `tarot` | `tarot-action` | 2.5 s, ends on the painting | the deck's top cards riffle and settle, the candle flame dances | "The tarot deck on the velvet table riffles by itself, its top cards lifting and falling back into a neat stack, the candle flame flickers. Static camera, no zoom, ends exactly as it began, painterly style." |
| `sphere` | `sphere-action`, `sphere-after` | 4 s, 4 s loop | the mist inside the ball swirls, then clears to a bright violet nebula; after: the nebula turns slowly | "Inside the crystal ball the purple mist swirls and slowly clears, revealing a glowing violet nebula. Static camera, no zoom, the stand and the room stay still, painterly style." |
| `moon` | `moon-idle` | 6 s loop | thin clouds drift past the moon, the curtains barely sway, candle flames flicker | "Thin night clouds drift slowly past the full moon in the gothic window, curtains sway very slightly, candle flames flicker. Static camera, seamless loop, painterly style." |
| `advisor` | `advisor-idle` | 4 s loop | the big flame flickers, smoke curls, the small candles twinkle | "The tall candle flame flickers gently, a thin smoke curl rises and drifts, the background candles twinkle. Static camera, seamless loop, painterly style." |
| `aura` | `aura-idle` | 6 s loop | the colours in the mirror flow like aurora | "The colours inside the ornate mirror flow slowly like an aurora, violet into teal into gold, candles flicker. Static camera, the frame stays still, seamless loop." |
| `num` | `num-idle` | 6 s loop | the armillary rings turn slowly, the light at its heart pulses | "The golden armillary sphere's rings rotate slowly around their axes, the glowing core pulses softly. Static camera, seamless loop, painterly style." |
| `dream` | `dream-idle` | 5 s loop | a page lifts slightly, dust in the candlelight | "A page of the open old book lifts slightly and settles, dust motes float in the warm candlelight. Static camera, seamless loop." |
| `chart` | `chart-idle` | 5 s loop | the scroll's edge curls a little, candles flicker | "The parchment scroll's edge curls gently and relaxes, candles flicker, golden dust floats. Static camera, seamless loop." |
| `horo` | `horo-idle` | 8 s loop | the stars twinkle, the milky way drifts very slowly | "Stars twinkle across the painted dome, the milky way drifts very slowly, the golden zodiac ring stays still. Static camera, seamless loop." |

## Sharper stills (recommended)

The landscape paintings are cropped to a portrait window, so on a 1080 x 1920 phone they show at most their own
1024–1145 px of height: sharp, but not crisp. A portrait master for each removes that limit and the night bands above
and below. Wanted: **1080 x 1920**, the same scene and light recomposed for portrait, object in the middle third,
no text, PNG, into `D:/AST/art-reference` (never into the repository):

| station | now (painted px on the plate) | ask for |
|---|---|---|
| `tarot` | 706 x 1177 (14 % night bands) | table with the deck and the candle, portrait |
| `gift` | 768 x 1280 (20 % night bands) | the closed chest whole, portrait (and the same frame open, for `gift-open.webp`) |
| `sphere`, `moon`, `horo` | mirrored edges above and below | the scene extended up and down, portrait |

## Sound (optional: the room synthesises all of it now)

Sources: **CC0 or the Pixabay licence only**; for each file add a row to `docs/ASSETS.md` (name, author, page, licence).
Put the files in `static/chamber/audio/`, then run `python -m scripts.audio_assets` (it lists them and flags any too big).

| file | what | limits |
|---|---|---|
| `ambient.ogg` (Opus) + `ambient.m4a` (AAC) | one calm mystical loop: soft pads, low drone, distant bells or harp, no vocals, no beat | 60-120 s, seamless (last bar flows into the first), ~96 kbps stereo, <= 1.6 MB each |
| `sfx-shuffle.mp3` | cards riffled and squared | <= 30 KB, < 1 s |
| `sfx-flip.mp3` | one card turned over, a faint chime | <= 30 KB |
| `sfx-chest.mp3` | wooden lid opening + a gold chime | <= 30 KB, < 2 s |
| `sfx-candle.mp3` | a candle catching, soft whoosh | <= 30 KB |
| `sfx-shimmer.mp3` | crystal shimmer, glassy and airy | <= 30 KB |
| `sfx-page.mp3` | one parchment page turned | <= 30 KB |
| `sfx-coin.mp3` | two or three small gold coins, bright | <= 30 KB |
| `sfx-tap.mp3` | a very soft UI tap (wood or glass) | <= 30 KB, < 0.2 s |
| `sfx-whoosh.mp3` | a soft air sweep (turning to the next station) | <= 30 KB, < 0.6 s |
| `sfx-reveal.mp3` | a short rising bell phrase (a reading appears) | <= 30 KB |

Search hints (Pixabay / freesound CC0 filter): "mystical ambient pad loop", "tarot card shuffle", "card flip", "treasure
chest open", "candle light whoosh", "crystal shimmer", "page turn parchment", "coin pickup gold", "soft ui click",
"air whoosh soft", "magic bell reveal". Trim silence, normalise to about -16 LUFS (effects) / -20 LUFS (music).

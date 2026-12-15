# Assets and licences

Removed on 2026-10-25 with the old 3D room (tag `backup-before-cleanup` keeps them): three.js, the hero models, the
room textures (with the NASA Moon), the painted plates, the first room's video and the video veils.

Every third-party asset the app ships, with its source and licence. Rules (2026-10-22):

- Third-party 3D models: **CC0 only** (for example Poly Haven), each listed here with its source page and licence.
- Art references (`D:\AST\art-reference`) never go into the repository: only optimized runtime copies (WebP / AVIF).
- Never any text, letters or digits inside an image: every inscription is HTML, CSS or SVG in the person's language.

## Code

| what | where | source | licence |
|---|---|---|---|
| Telegram Web App script | loaded from `telegram.org/js/telegram-web-app.js` | Telegram | Telegram's terms |

## Fonts (Google Fonts, loaded at run time)

Jost, Manrope, Cormorant, Noto Sans Georgian, Noto Serif Georgian, Noto Sans Symbols: SIL Open Font License 1.1.

## Images

| what | where | source | licence |
|---|---|---|---|
| Tarot deck and card back, logo | `static/img/` | the project's own generated art | own |


## Room v2: the living tower room and the tarot ritual

Built by `scripts/room2_assets.py` (run in a separate tool environment, see its docstring) into `static/chamber/room2/`
and `static/chamber/audio/`. Only processed copies enter the repository; the originals stay in `D:\AST\art-reference`.

| what | where | source | licence |
|---|---|---|---|
| The wider room (the start screen since 2026-10-25): a video played once, forward (WebM VP9 + MP4 H.264, muted, under 2 MB), its first frame as the poster and its last (`last.webp`) as the held frame; tap areas, glow shapes, flames/eyes data, the ball | `static/chamber/room2/room3/`, `room3.json` | `video2/room3-loop.mp4.mp4` (the project's own AI-animated room, made with Kling via Adobe Firefly, 720 x 1280, no mark; audio dropped) | own |
| The tarot table (Medea): a seamless video loop (WebM VP9 + MP4 H.264, muted) + its first frame as the poster; tap areas, her lines' zone, the velvet's plane | `static/chamber/room2/tarot/`, `tarot.json` | `video2/tarot2-loop.mp4.mp4` (the project's own AI-animated scene; audio dropped, scaled up to 720 wide) | own |
| The crystal ball (Medea): a video played once forward (WebM VP9 + MP4 H.264, muted) + its first frame as the poster; tap areas, her lines' zone, the ball's circle, the advice's place | `static/chamber/room2/sphere/`, `sphere.json` | `video2/sphere-loop.mp4.mp4` (the project's own AI-animated scene, made with Google Veo, 720 x 1280, no mark; audio dropped) | own |
| Medea's other stations (the chest, the coffee cup, the black candle, the dream book, the moon window): videos played once forward (WebM VP9 + MP4 H.264, muted, each under 2.5 MB) + their first frames as posters; tap areas, her lines' zone, each station's places | `static/chamber/room2/{gift,coffee,advisor,dream,moon}/`, `<name>.json` | `video2/{gift,coffee,advisor,dream,moon}-loop.mp4.mp4` (the project's own AI-animated scenes, made with Grok, 480 x 832, no mark; audio dropped, scaled up to 720 x 1248: lanczos, a light unsharp, a fine film grain) | own |
| Medea's armillary sphere (numerology): a video played once forward (WebM VP9 + MP4 H.264, muted, under 2.5 MB) + its first frame as the poster; tap areas, her lines' zone, the sphere, its heart, the year's place, the date's slip | `static/chamber/room2/num/`, `num.json` | `video2/num-loop.mp4.mp4` (the project's own AI-animated scene, made with Kling via Adobe Firefly, 720 x 1280, no mark; audio dropped) | own |
| Medea's star chart (kundli): a video played once forward (WebM VP9 + MP4 H.264, muted, under 2.5 MB) + its first frame as the poster; tap areas, her lines' zone, the wheel's place and perspective, the D1/D9 switch's place | `static/chamber/room2/chart/`, `chart.json` | `video2/chart-loop.mp4.mp4` (the project's own AI-animated scene, made with Kling via Adobe Firefly, 720 x 1280, no mark; audio dropped) | own |
| The aura selfie's head-turn check (self-hosted): TensorFlow.js 3.21.0 (core, converter, CPU and WebGL backends), BlazeFace wrapper 0.0.7 and the BlazeFace short-range model (a face box + 6 landmarks); about 1.6 MB raw, about 0.65 MB gzipped, loaded only inside the aura station | `static/chamber/vendor/liveness/` (README.md there lists each file) | npm `@tensorflow/tfjs-*@3.21.0`, `@tensorflow-models/blazeface@0.0.7`, TensorFlow Hub `tensorflow/tfjs-model/blazeface/1/default/1` | Apache-2.0 (code and model; MediaPipe BlazeFace by Google) |
| The aura mirror and the star dome: videos played once forward (the same way) + posters and maps | `static/chamber/room2/{aura,horo}/`, `<name>.json` | `video2/{aura,horo}-loop.mp4.mp4` (the project's own AI-animated scenes, made with Vidu, HEVC; its small "Vidu AI" mark cropped off: 6% of the bottom and of the right, checked on the frames; the dome scaled up to 720 wide; audio dropped; their two ends differ too much for a crossfade) | own |

### Sound (Pixabay; every file under the Pixabay Content License, https://pixabay.com/service/license-summary/)

| runtime file | role | source file (Pixabay, uploader in the name) | licence |
|---|---|---|---|
| `audio/music.m4a` | the music loop of "/" (102 s, seamless; /next does not play it: a 50-75 Hz drone holds most of its energy) | `gregoryallenbrown-creeping-dark-ambience-189391.mp3` | Pixabay Content License |
| `audio/music-next.m4a` (listed under `music_next` in `audio.json`; only /next plays it) | /next's music bed (115 s, seamed at run time) | `freesound_community-mystic-forest-ambient-23812.mp3` ("freesound_community" = Pixabay content imported from Freesound; Pixabay Content License, no attribution required): the whole file, highpass 90 Hz (4 poles), levelled to music.m4a's loudness on a phone speaker (-16.2 LUFS), peak -3 dBFS, 2 s fades at both ends, AAC stereo 128 kbit/s, by `D:\AST\canary-tools\next_music_audio.py` | Pixabay Content License |
| `audio/amb-fire.m4a` | fire crackle loop (always low) | `capaholiczsfx-crackle-fireplace-campfire-402289.mp3` | Pixabay Content License |
| `audio/amb-rain.m4a` | rain on the window loop | `freesound_community-rain-on-window-29606.mp3` | Pixabay Content License |
| `audio/amb-wind.m4a` | an occasional gust of wind | `liecio-howling-wind-109590.mp3` | Pixabay Content License |
| `audio/sfx-raven.m4a` | the raven's caw | `freesound_community-ravenflyby-77929.mp3` | Pixabay Content License |
| `audio/sfx-purr.m4a` | the cat's purr | `universfield-purring-cat-156459.mp3` | Pixabay Content License |
| `audio/sfx-shuffle.m4a` | the deck riffled while held | `freesound_community-riffle-card-shuffle-104313.mp3` | Pixabay Content License |
| `audio/sfx-flip.m4a` | a card turned over | `freesound_community-flipcard-91468.mp3` | Pixabay Content License |
| (not used) | another music candidate (a 50-75 Hz drone in 21 of its 72 two-second windows) | `freesound_community-dark-city-alone-24800.mp3` | Pixabay Content License |

## Sound

| what | where | source | licence |
|---|---|---|---|
| The effects without a recorded file (tap, station whoosh, pick, page, candle, crystal shimmer, chest + chime, coin, wipe, reveal, breath; the singing bowl and crystal glass of the magic moments; the room's omens: whisper, floor creak, far bowl; on /next the crystal ball's hold is filtered noise, no tone) | `static/chamber/sound.js` | synthesised at run time with the Web Audio API by the project's own code (no generated music any more) | own |
| Recorded music, ambience and effects | `static/chamber/audio/` listed in `audio.json` by `scripts/room2_assets.py` (checked by `scripts/audio_assets.py`) | see "Room v2" above | Pixabay |

### Sound mode (/next)

Current mode: **owl-only** (`SOUND_MODE` in `static/next/chamber/sound.js`, set 2026-11-29 after the owner's phone recording showed 40-80 ms dropouts and clicks as stations opened). /next plays only the white owl's recorded hoot (`owl-1.m4a`, `owl-2.m4a`) when it is tapped: no music bed, no gusts, no synthesised or recorded effects, no unprompted hoot. Only the two owl files (21 KB) are fetched; no AudioContext exists before the first owl tap. Every other file above (`music-next.m4a`, `amb-wind.m4a`, `sfx-*.m4a`) and all the synthesis code are kept on purpose, unchanged, for a later, lighter sound set: `SOUND_MODE = "full"` brings back the previous behaviour. "/" is not affected. Checks: `D:\AST\canary-tools\next_sound_check.py` (owl-only), `next_sound_check_full.py` (full).

## Credits

Owl hoot: Tawny Owl - Male by Sean Townsend, Freesound, CC BY 3.0, https://creativecommons.org/licenses/by/3.0/ (edited: cut, filtered, levelled, normalised)

| runtime file | role | source | licence |
|---|---|---|---|
| `static/chamber/audio/owl-1.m4a`, `owl-2.m4a` (listed under `owl` in `audio.json`; only /next plays them) | the white owl's hoot when tapped, a variant at random | Freesound sound 202917, https://freesound.org/people/sean.townsend/sounds/202917/ (`seantownsend__tawny-owl-male.wav`, 36 s); owl-1 = 1.92-3.22 s (1.30 s), owl-2 = 7.46-8.54 s (1.09 s): one long smooth "hooo" each (the two steadiest of the six songs by the 20 ms RMS envelope; the quavering "hu-huhuhooo" phrase is no longer used), mono, highpass 150 Hz, gentle leveler (3:1 above -24 dBFS, 5/80 ms), 60 ms / 350 ms fades, -16 LUFS, peak about -9 dBFS, AAC 64 kbit/s, by `D:\AST\canary-tools\next_owl_audio.py` | CC BY 3.0 (attribution also in /next's profile screen, "Credits") |

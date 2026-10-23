# Performance notes (visual pass 3, 2026-10-15)

How measured: `python -m scripts.perf_probe` serves `dist/preview.html` (demo data) to the installed Google Chrome
through Playwright, throttles the CPU 4x (CDP `Emulation.setCPUThrottlingRate`) and records for 5 s per scenario:
FPS and p95 frame time (from `requestAnimationFrame` deltas), janky frames (> 33 ms), long tasks (> 50 ms,
`PerformanceObserver`), main-thread busy time, style recalcs and style time (CDP `Performance.getMetrics`), and
Paint/Raster time from a Chrome trace. Phone = 390×844 @3x touch, desktop = 1280×800 @1x mouse.
Headless Chrome uses a software GPU, so GPU-side costs (backdrop blur, compositing) are under-reported; main-thread
numbers are reliable.

## Before (commit 7a1724b)

| device | scenario | FPS | p95 ms | janky | long tasks | busy ms/s | style recalcs/s | style ms/s | script ms/s | paints/s |
|---|---|---|---|---|---|---|---|---|---|---|
| phone | home idle | 20.5 | 66.7 | 80 | 63 | 980 | 20.3 | 561 | 128 | 53 |
| phone | home scroll | 14.6 | 100 | 220 | 201 | 965 | 14.6 | 522 | 102 | 39 |
| phone | tarot scroll | 52.0 | 33.4 | 19 | 0 | 762 | 52.0 | 339 | 142 | 70 |
| desktop | home idle | 17.8 | 66.7 | 90 | 73 | 994 | 17.8 | 584 | 116 | 51 |
| desktop | home scroll | 15.0 | 83.4 | 253 | 100 | 768 | 15.0 | 423 | 72 | 43 |
| desktop | tarot scroll | 35.8 | 33.4 | 40 | 0 | 625 | 36.0 | 322 | 62 | 61 |

The main thread is ~98% busy on the home screen even when nobody touches it, and more than half of that is style
recalculation: one full-document recalc per frame (~28 ms each at 4x).

## Finding the cause: switch one suspect off at a time (phone, home idle)

| experiment (injected before the page runs) | FPS | style ms/s | long tasks | busy ms/s |
|---|---|---|---|---|
| baseline | 20.5 | 561 | 63 | 980 |
| **block `--tx/--ty` writes on `<html>`** | **58.2** | **72** | **0** | 778 |
| `backdrop-filter: none` everywhere | 17.4 | 549 | 62 | 927 |
| hide `#sky` canvas and `.fog` | 19.9 | 579 | 54 | 973 |
| no canvas `shadowBlur` | 15.4 | 447 | 48 | 775 |

**Root cause.** `Tilt.tick()` ran every animation frame (also when idle, because of an "idle sway") and wrote the
custom properties `--tx` / `--ty` on `document.documentElement`. Custom properties are inherited, so every write
invalidated the computed style of the whole document: ~1 000 elements restyled 60 times a second. That alone made
every frame miss its budget on a slow CPU, produced long tasks, and forced the hero card, rails, pills and the
fixed tab bar to be repainted and re-composited every frame. On Telegram Desktop (Chromium/Qt webview) the repaint
of content under the blurred tab bar and pills (`backdrop-filter`) on every frame is what shows up as flicker,
and the starved main thread is what makes scrolling stutter.

Contributing costs (smaller, but real):
- The tarot and sphere smoke loops called `clearRect` every frame even with no particles: a canvas repaint per
  frame for nothing (tarot: 70 paints/s while idle).
- `.la-shine` animated `background-position` (a paint every frame over the hero painting).
- The full-screen `#sky` canvas redrew hundreds of `arc()` stars per frame; the astrolabe redrew 72 ticks and 12
  glyphs (with `shadowBlur`) per frame only to rotate them; living-art stars and motes created radial gradients
  per star per frame.
- Five `backdrop-filter` surfaces over constantly changing content (GPU cost, flicker in desktop webviews).
- Not a problem, contrary to the first suspicion: `drawMoon()` runs once per screen, not per frame.

## Before vs after (same probe, CPU 4x)

"Before" re-measured with the final probe (touch scroll gestures on the phone) so the rows compare like with like.
This machine has 4 CPU cores, so the phone emulation lands in the **lite** tier; the full tier is measured separately.

| device | scenario | FPS before → after | p95 ms | janky frames | long tasks | busy ms/s | style ms/s | paints/s |
|---|---|---|---|---|---|---|---|---|
| phone | home idle | 21.5 → **60.0** | 66.7 → 16.8 | 77 → 0 | 55 → **0** | 994 → **181** | 582 → 0 | 58 → 0 |
| phone | home scroll | 18.4 → **59.8** | 83.5 → 16.8 | 51 → 0 | 31 → **0** | 927 → **223** | 507 → 0 | 53 → 0 |
| phone | tarot scroll | 46.2 → **59.8** | 33.4 → 16.8 | 17 → 0 | 1 → 0 | 903 → **336** | 444 → 92 | 86 → 0 |
| desktop | home idle | 19.3 → **59.9** | 66.8 → 16.8 | 83 → 0 | 62 → **0** | 990 → **206** | 586 → 0 | 55 → 0 |
| desktop | home scroll | 17.9 → **59.9** | 83.4 → 16.8 | 253 → 0 | 33 → **0** | 655 → **148** | 365 → 9 | 45 → 0 |
| desktop | tarot scroll | 40.6 → **58.3** | 33.4 → 16.8 | 39 → 2 | 0 → 0 | 614 → **125** | 307 → 13 | 55 → 11 |

Phone with the **full** tier forced (`--tier full`: idle sway, 3D tilt, twinkling sky layers, 60 fps canvases):
home idle 59.9 FPS, 0 long tasks, busy 489 ms/s; home scroll 59.8 FPS, 0 long tasks; tarot scroll 59.9 FPS.
The full tier is only chosen for phones with more than 4 cores and more than 3 GB of memory, which have that headroom.

## What changed

| problem | fix |
|---|---|
| `--tx/--ty` written on `<html>` every frame | written only on the visible tilt hosts (hero card, rails, sign card), only when the value moved by > 0.004; lite tier: no idle sway, so nothing is written while idle |
| tilted practice cards had `transition: transform` (restarted on every tilt frame) | no transition on the tilt transform; press feedback uses the separate `scale` property |
| page (body) scrolling under fixed layers | one dedicated `#scroller` (`overscroll-behavior: contain`, `contain: layout paint`); `html, body` never scroll |
| loops ran while scrolling / hidden / off screen | one rAF scheduler: per-loop frame rate, nothing runs while scrolling or hidden, loops unregister when idle; CSS animations of off-screen elements paused via IntersectionObserver (`data-off`) and during scroll (`.scrolling`) |
| full-screen sky redrawn every frame | stars painted once per size into 3 canvases (1 on lite); only their opacity animates |
| astrolabe redrawn every frame with `shadowBlur` | drawn once (glow included), rotated by a CSS animation; static on lite |
| per-frame radial gradients and `shadowBlur` in living art | pre-rendered glow sprites, halo stroke instead of `shadowBlur` |
| smoke canvases cleared every frame while empty | canvas layers animate only while particles live, clear once, stop |
| light sweep animated `background-position` + `mix-blend-mode` | sweep moves by `transform`; blend modes removed |
| 5 `backdrop-filter` surfaces | only the tab bar keeps a blur, and only on the full tier; everything else is a solid translucent surface with a gold hairline |
| cold start: up to 45 s of an empty screen | splash "the sky is waking" from the first paint, explanation after 3.5 s, retries with backoff (15/25/30/30 s timeouts), retry button |
| splash SVG kept animating after fade-out | `display: none` after the fade |

## Performance tier

Chosen once at boot (`PERF` in `frontend/app.html`), visible as `<html data-tier="…">`:
- **lite**: Telegram Desktop / macOS / Web clients, any device with ≤ 4 cores or ≤ 3 GB memory, or
  `prefers-reduced-motion`. No backdrop blur, half the stars, still fog, still paintings (no Ken Burns, no sweep),
  static astrolabe, canvases at 24–30 fps, no idle sway, no constellation veil, opacity-only reveals.
- **full**: everything else (capable phones): all effects at 60 fps.
- Override for testing: `?tier=lite` / `?tier=full`, or `localStorage["astro.tier"]`.

## Reproduce

    pip install playwright
    python -m scripts.build_frontend
    python -m scripts.perf_probe --label after            # both devices
    python -m scripts.perf_probe --only phone --tier full  # force a tier
    python -m scripts.screenshots                         # every screen, ka/en/ru, phone + desktop

---

# Visual fix 2 (2026-10-15, branch `visual-fix-2`)

Reported from a real Android phone in Telegram (the phone ran the `main` build, without visual pass 3).
Each cause was confirmed in Playwright on the `main` build before fixing, with `scripts/ui_audit.py`
(390×844 phone, overflow measured against the device width; idle restyles with the CPU 4x).

| bug | confirmed on `main` | cause | after |
|---|---|---|---|
| fields overflow on the right (dream text, profile fields, sphere, advisor) | dream textarea and all 4 profile fields end at **398 px** on a 390 px screen; mobile Chrome then widens the layout viewport to 398 | `.field { width: 100% }` + padding + border with the default `content-box`, plus the default 8 px body margin | global `box-sizing: border-box`, `body { margin: 0 }` (visual pass 3); audit: no element past 390 px on any screen, ka/en/ru, phone + desktop |
| rail cards lose frame/title/chip, only the icon floats | idle home restyles **653 ms/s** (33 full recalcs/s) from `--tx/--ty` on `:root`; every `.pcard` had `perspective() rotateX/Y` from those variables | 3D-transformed items inside an `overflow-x: auto` scroll-snap container: Android WebView drops their paint (could not reproduce the drop itself in desktop Chrome; the restyle storm and the 3D transforms are confirmed) | rail cards are flat (no tilt, no perspective) with `contain: paint`; tilt only on the hero card, written on it only when the value changes; idle restyles **0**; audit: all 12 cards in all 3 rails show frame + title + chip in every language |
| reward chips too small, coin pill cramped | `.74rem`, 10% gold on dark | | chips `.82rem` bold, brighter, with a gold coin, `nowrap`; coin pill `nowrap`, never shrinks; the brand text gives way; audit with 12,500 and 1,250,000 |
| tab bar hides the end of the content | | 28 px of space under content for a ~74 px bar | fade above the bar + 44 px extra, safe-area aware |
| Telegram Desktop flicker/jank | see the first part of this file | | performance tier, one scroller, loops paused, cold-start splash (visual pass 3) |

Performance with the new live-sky section (CPU 4x): phone 59.8 FPS idle and scrolling, 0 long tasks, busy
189 ms/s idle; desktop 59.9 FPS, 0 long tasks; phone with the full tier forced 60 FPS, 0 long tasks.
The sky wheel is a static SVG drawn once per data refresh; only the planet-of-the-day halo animates
(opacity/transform, paused in the lite tier).

# Oracle chamber (2026-10-20, branch `oracle-chamber`)

Measured with `python -m scripts.chamber_check --perf` on the demo build (`dist/preview.html?ui=chamber`),
390×844, device pixel ratio 2 (the chamber caps it at 1.75), Chrome with **CPU throttled 4×**. The FULL tier ran on a
real GPU through ANGLE/Direct3D 11 (an old NVIDIA GeForce GT 630, roughly a mid phone GPU), not on software GL.

| | FULL (three.js) | LITE (2.5D) |
|---|---|---|
| Interactive (page start → room usable) | 3.33 s | 2.33 s |
| of which: parsing the 2.3 MB demo page | 0.96 s | 0.97 s |
| of which: the chamber's own boot | 1.19 s | 0.21 s |
| FPS, room idle (candles, dust, smoke) | 60.3 (worst frame 17 ms) | 60.0 (worst 50 ms, one frame) |
| FPS, turning between objects | 60.2 (worst 17 ms) | 60.2 (worst 17 ms) |
| JS heap before → after 10 more station visits | 12.9 → 12.9 MB (+0.4 %) | 7.27 → 7.27 MB (+0.1 %) |
| GPU geometries / textures after 10 visits and 3 full tarot draws | 109 / 30 → 109 / 30 | none |
| Download when the chamber starts (gzip) | 207 KB (three.js 166 KB + modules 41 KB) | 22 KB |

Notes
- The real app page (`static/index.html`, ~330 KB) parses much faster than the 2.3 MB demo page with inlined images,
  so on a phone the FULL room should be interactive in under 3 s once the server is awake.
- Stage modules (6-7 KB each), sound (2 KB) and the tarot card faces load only when needed; card faces are released
  when the tarot stage ends.
- What was cut to get here: per-pixel procedural textures halved (256 px, they repeat), the classic star sky is not
  painted in chamber mode, shaders compile with `renderer.compileAsync` (parallel where the driver allows).
- Rendering stops while a panel covers the room (except for a reaction that is playing), while the app is hidden,
  and when leaving; the LITE tier only animates transforms and opacity. A FULL room that draws its first frames
  slowly (average > 45 ms) switches itself to LITE and remembers it.
- GPU uploads are lazy (an object is uploaded the first time it is drawn), so the memory check warms up every
  station and stage first, then compares.

# Chamber graphics, stage A (2026-10-21, branch `chamber-graphics`)

The FULL room now has a real PBR shell (stone walls and pillars, an oak floor and wainscot, a rug and a velvet cloth:
albedo + normal map, roughness derived from the albedo in the shader), shadows rendered once, a window plate with
parallax and the real moon (NASA CGI Moon Kit, lit for the day's phase), a dome plate under a live shimmer (the
planets and the ecliptic ring stay real meshes), a raised black point (#0b0710) and a haze (#352f35). Lights use the
palette measured from the references (`scripts/chamber_assets.py`): candle amber #f2a958, moonlight #afb8d1. The
references' own black point measures #000000 and their haze #14080b, crushed blacks that the raised values lift.

Two graphics levels inside FULL (`static/chamber/full.js`, `GFX`):

| | High | Medium |
|---|---|---|
| pixel ratio cap | 1.75 | 1.4 |
| shadow casters (rendered once) | 2: moon (1024²) + central candle (512² cube) | 1: moon |
| glow | half-res bloom (2× MSAA scene target, bright pass, 2 blur passes) + glow sprites | glow sprites only |
| textures | 1024 px set, 2,431,590 bytes | 512 px set, 715,130 bytes |

Choice: frames 10-50 are drawn at High. If their average frame time is over 45 ms the room switches to LITE (as
before); over 20 ms it goes to Medium; otherwise it stays High. The WebP set for the chosen level is fetched only
then, after the first paint, and swapped in one texture per frame; procedural textures stand in until it arrives.
`?gfx=high|medium` forces a level and loads the textures from frame 2.

## Measured

`python -m scripts.chamber_check --perf` on the demo build: 390×844, device pixel ratio 2, **CPU throttled 4×**, real
GPU (GeForce GT 630 through ANGLE/D3D11, the same machine as the "Oracle chamber" numbers above). "Before" =
`main` at 1836db5, measured again in the same session.

| | before: FULL | after: FULL High | after: FULL Medium | LITE (unchanged) |
|---|---|---|---|---|
| Interactive (page start → room usable) | 3.16 s | 3.54 s | 3.81 s | 2.18 s |
| of which: the chamber's own boot | 1.11 s | 1.19 s | 1.47 s | 0.18 s |
| Photographic textures applied, after interactive | none | 0.51 s (1.10 s cold) | 0.01 s (0.26 s cold) | none |
| FPS, room idle | 60.3 (worst frame 17 ms) | 59.5 (worst 34 ms) | 60.3 (worst 17 ms) | 60.3 (worst 17 ms) |
| FPS, turning between objects | 60.2 (worst 17 ms) | 56.8 (worst 117 ms) | 60.0 (worst 33 ms) | 60.2 (worst 17 ms) |
| JS heap before → after 10 more station visits | 12.58 → 12.64 MB (+0.5 %) | 13.11 → 13.16 MB (+0.4 %) | (same engine as High) | 6.93 → 6.94 MB |
| GPU geometries / textures after 10 visits and 3 tarot draws | 109 / 30 → 109 / 30 | 110 / 39 → 110 / 39 | | none |
| Draw calls per frame (idle view) | | 1 to the screen (scene into the bloom target) | 34 | |
| Auto level on this machine | | High (frames 10-50 averaged 16.7 ms) | | |

What the High budget costs, one suspect off at a time (High, textures loaded, same probe):

| experiment | idle FPS | turning FPS |
|---|---|---|
| High as first built (4× MSAA scene target) | 48.5 | 47.4 |
| no bloom at all (direct render, both shadows kept) | 60.3 | 59.2 |
| no candle shadow | 51.8 | 49.6 |
| no normal maps | 51.0 | 50.4 |
| pixel ratio 1.4 | 60.3 | 59.2 |
| **bloom target 2× MSAA (shipped)** | **60.3** | **56.8** |
| bloom target without MSAA | 60.3 | 59.2 |

The 4× multisampled full-resolution target was the whole cost. 2× keeps smooth edges at a pixel ratio of 1.75 and
holds 60 FPS idle. The worst frame while turning (117 ms in High, one frame) is the first time an object's 1024 px
maps are drawn (GPU uploads are lazy). It also appears with the bloom off.

Notes
- High grows the download by up to 2.43 MB on capable phones, Medium by 0.72 MB, LITE by nothing. It is fetched after
  the room is already interactive, so it never delays the first paint.
- Shadows: `shadowMap.autoUpdate = false`. They are drawn once at boot and again only when the level changes. A
  level change holds the last frame while the new light set's shaders compile (`compileAsync`).
- Colour: one patched three.js chunk (`colorspace_fragment`) makes every built-in material write display-ready sRGB
  with the raised black point. The bloom target therefore holds exactly what the screen shows, so High and Medium
  match, and the hand-written shaders (flames, the sphere, the stages) needed no change.
- Screenshots (phone 390×844 @3x): `dist/screens/chamber-graphics/` (`before-*`, `after-high-*`, `after-medium-*`:
  room, window, astrolabe, dome), made with `python -m scripts.chamber_shots`.

# Chamber graphics, stage A2 (2026-10-21, branch `chamber-graphics`)

Lighting and the visible problems of stage A, with the same probe and machine (CPU 4×, GeForce GT 630 via ANGLE/D3D11,
390×844 @2).

What changed:
- **Light:** the ambient is down to 0.16 (haze #352f35). The central candle is a downward spotlight (decay 2, gone by 9 m,
  wide soft cone). The moon is a spotlight through the window (decay 2, 13 m), so its light stays near the window. Ten
  instanced sconces on the pillars burn real flames, and their pools are computed in the shell's own shader
  (inverse-square, gone by 3.6 m, one loop over ten points). So there are 3 three.js lights, of which 2 cast shadows. A
  strong vignette sits on a static CSS layer.
- **Shadows:** PCF with radius 6 (centre) / 4 (moon). One patched chunk keeps 38 % of a shadowed light, tinted warm,
  so shadows are never a black blob. They are still drawn once, and again only when a stage starts or ends (objects move).
- **Shell:**
  - ten flat stone faces; the moon face has a real opening
  - beveled gold moldings turned from real profiles (dado bead and cove, a crown under the dome, a skirting),
    MeshStandard metal 0.8 / rough 0.35 with a small room environment for reflections, not emissive
  - gold capitals on the pillars
  - 20 instanced velvet drapes with folds, each with its own texture offset and rotation
  - low-frequency variation on stone, oak and cloth (patches, soot above each flame, dark corners, grime at the
    foot, a worn walk round the objects)
- **Window:** 1.5× larger, set 0.42 m deep in a stone reveal. It has a carved dark-oak frame with two lancet lights, a
  transom and an oculus (one extruded shape), gold bosses, plates and an oculus ring. The glass has a faint warm
  reflection and a streak, and sits on a thick stone sill with three wax candles (drips, animated flames). The moon ritual
  now makes the burning candles flare instead of lighting them.
- **Dome:** the plate covers a cap of about 50° round the zenith (a view up holds most of it). It is blurred and
  desaturated toward #121423 under three layers of procedural stars (anti-aliased to the pixel, varied size and colour,
  a slow twinkle). The real planets and the ecliptic ring are unchanged.

How High got back to 60 (each step measured as an interleaved A/B on fresh builds, High forced):

| step | idle FPS | turning FPS |
|---|---|---|
| A2 as first built (point-light centre candle, drapes receive shadows, 2× MSAA bloom target) | 53.0–57.0 | 51.4–56.4 |
| drapes do not receive shadows | 56.5 | 54.2 |
| central candle: spotlight (one 2D shadow map) instead of a point light (6-face cube) | 60.0 | 58.8 |
| walls, wainscot, pillars and the reveal skip shadow lookups (both shadow lights look down) | 57.0 / 60.2 vs 54.8 / 55.0 | |
| bloom target without MSAA (2× cost 1.7 fps) | 60.2 / 60.2 vs 58.4 / 58.6 | 60.2 / 60.2 vs 57.7 / 56.7 |

Removing the drapes' bump map made no difference (fill, not shading), so the bump stays. Some numbers on this machine
drift by 2-3 FPS between runs (GPU heat), so every comparison above is interleaved in one session.

The first-turn hitch (117 ms in stage A):
- **Cause 1: shader compilation.** 33 programs took 2.4 s even without the throttle. compileAsync gave up at its 2.5 s cap,
  and the rest compiled the first time they came into view. The roughness ranges became uniforms (materials with the
  same variation share one program), the reveal and the moldings got their winding right (no double-sided variants),
  and the sill candles' wax shares the sconce candles' instanced program.
- **Cause 2: first draws.** ANGLE/D3D and many phone GPUs finish some shader variants and uploads only at an object's
  first real draw, which no compile call reaches. Once the textures are in (each texture goes to the GPU the frame it is
  swapped in, `initTexture`), the room is drawn once towards each object and up at the dome into a hidden 192 px target,
  one view per frame, while nobody is turning yet.

## Measured (`python -m scripts.chamber_check --perf`, final build)

| | stage A: High | **A2: High** | **A2: Medium** | LITE |
|---|---|---|---|---|
| FPS idle | 59.5 (worst 34 ms) | **60.3 (worst 17 ms)** | **60.3 (worst 17 ms)** | 60.3 (worst 17 ms) |
| FPS turning | 56.8 (worst 117 ms) | **60.2 (worst 18 ms)** | **60.2 (worst 17 ms)** | 60.2 (worst 17 ms) |
| Worst frame per turn, first lap round the room (10 turns) | 100 ms | 33 ms (one turn), else 17 | 33 ms (one turn), else 17 | |
| Interactive (page start → room usable) | 3.54 s | 3.30 s | 4.57 s * | 2.10 s |
| of which: the chamber's own boot | 1.19 s | 1.23 s | 2.31 s * | 0.20 s |
| JS heap before → after 10 more station visits | 13.11 → 13.16 MB | 13.64 → 13.71 MB (+0.5 %) | | 6.94 → 6.94 MB |
| GPU geometries / textures after 10 visits and 3 tarot draws | 110 / 39 → 110 / 39 | 124 / 37 → 124 / 37 | | none |
| Download (photographic set) | 2,431,590 B | **1,262,550 B** | **596,972 B** | none |

\* Medium ran after High in the same browser. Its programs differ (one shadow light), so it compiled from a cold shader
cache. On a phone every first visit is cold: expect about 2.3 s of chamber boot on this GPU, about 1.2 s once the browser
has cached the shaders.

Screenshots (phone 390×844 @3x) are in `dist/screens/chamber-graphics/`:
- `a2-high-*`, `a2-medium-*`: room, tarot, window, dome, sconces
- `a2-compare-room|window|dome.png`: the reference beside the High screenshot

# Chamber graphics, stage A3 (2026-10-21, branch `chamber-graphics`)

A second lighting and detail pass. Same rig: CPU 4×, GeForce GT 630 via ANGLE/D3D11, 390×844 @2 (screenshots @3).

What changed:
- **Brightness:** exposure ×1.3 in the colour finish (+0.38 stop), and a warm fill in the candles' own colour (0.55,
  flickering with them) in place of the grey-violet haze ambient. The dark corners, soot and vignette stay.
- **Candelabras:** two per pillar, 5 candles at head height and 3 lower (80 candles). Instanced: the gold (2 draws), the
  wax (1), the flames (1: camera-facing in the vertex shader, noise flicker) and the cluster glows (1). The light is
  still fake: one pool point per pillar in the shell shader, plus 31 soft additive decals (pools on the walls and pillars,
  a cool glow round the window) and a window-shaped moonlight patch on the floor, all in 2 draws. The real three.js
  lights are unchanged: 3, of which 2 cast shadows.
- **Floor:**
  - glossier (roughness 0.30-0.60)
  - a reflection streak of every candelabra, the sill candles and the window, computed in the floor shader on both
    levels: narrow across the view, long along it, on the boards' smooth plane, so they streak instead of glittering
  - High also mirrors the room environment
  - the rug is larger (radius 2.3 → 2.6 m) and 35 % brighter, so its gold pattern reads on a phone
- **Window:**
  - the moon is twice the size, brighter, with a soft halo
  - the oculus is a quatrefoil (the union of four circles), with a gold ring round it
  - fleur-cross fittings sit where the bars meet
  - the frame has a carved lozenge relief (procedural normal map)
  - a beveled stone arch molding runs round the opening, and the sill rests on two stepped corbels
  - the sill candles light the reveal (an eleventh pool point)
- **Dome:**
  - gold ribs over each pillar meet at a boss; there are three rings and 20 medallions where ribs and rings cross. The
    dome's gold has a faint warm self-light, since no candle reaches it.
  - the stars are denser (4 layers) with blue and amber ones
  - the Milky Way is purple with a warm pink-amber core
- **Drapes:** a gold lozenge-chain border down both edges (it reads as metal), a darker centre and a candle rim on the
  folds.
- **Walls:** stronger soot over both candle clusters.

## Measured (`python -m scripts.chamber_check --perf`, and 2 laps round the room)

| | A2: High | **A3: High** | **A3: Medium** | LITE |
|---|---|---|---|---|
| FPS idle | 60.3 (worst 17 ms) | **60.3 (worst 17 ms)** | **60.0-60.3 (worst 17-33 ms)** | 60.3 |
| FPS turning | 60.2 | **60.2 (worst 17 ms)** | **60.2 (worst 17 ms)** | 60.2 |
| Worst frame per turn, first lap (10 turns) | 33 ms | **17 ms on every turn** | **17 ms on every turn** | |
| Chamber boot, cold shader cache / cached | 2.3 s / 1.2 s | 3.9 s / 1.4 s | 4.5 s / 2.3 s | 0.17 s |
| JS heap before → after 10 more station visits | 13.64 → 13.71 MB | 14.47 → 14.63 MB (+1.1 %) | | 6.93 → 6.94 MB |
| GPU geometries / textures after 10 visits and 3 tarot draws | 124 / 37 → 124 / 37 | 124 / 38 → 124 / 38 | | none |
| Download | 1,262,550 B | **1,262,550 B** | **596,972 B** | none |

The cold boot grew: there are more programs to compile (the flames, glows, decals and floor patch), and compileAsync
still finishes inside the first seconds, so the first lap stays clean.

## Brightness (`python -m scripts.chamber_luma`)

Mean Rec. 709 luma of the sRGB pixels, from 12 % to 80 % of the height (the app's header and name plaque excluded).
Reference: the empty-chamber image (`03_59_46 PM.png`) = **34.2**.

| view | A2 High | A3 High | A3 Medium |
|---|---|---|---|
| main room | 16.8 (49 %) | **29.4 (85.8 %)** | **29.8 (87.2 %)** |
| wall with candelabras | 21.3 (62 %) | 35.1 (102.5 %) | 34.4 (100.6 %) |
| tarot table | 18.8 (55 %) | 32.1 (93.8 %) | 30.4 (88.9 %) |
| toward the window | | 43.3 (126.3 %) | 42.5 (124.0 %) |
| dome | | 41.3 (120.5 %) | 39.6 (115.6 %) |

Screenshots: `dist/screens/chamber-graphics/a3-high-*`, `a3-medium-*` (room, window, tarot, dome, candelabras,
windowclose) and `a3-compare-room|window|dome.png`.

# Chamber graphics, stage A3.1 (2026-10-21, branch `chamber-graphics`)

Small fixes:
- **Dome:**
  - ribs and rings at about 45 % of their former thickness (tube radius 0.055 → 0.024 m; rings 0.05/0.07 → 0.022/0.032 m)
  - real gold: MeshStandard, metalness 0.9, roughness 0.3, the environment map at 6.5 with a pale base, so the warm
    room it reflects brings it to the palette gold instead of orange
  - 30 small bosses where every rib crosses every ring
- **Crown:** a thinner cove-and-bead profile (0.15 m high, 0.068 m deep; it was 0.25 × 0.11), in a darker, older gold,
  with a soft shadow band on the stone under it.
- **Window frame:** dark aged oak (the oak texture tinted darker and neutral, not red) with the carved relief, and a thin
  gold strip along the edge of every opening (straight segments, so the strips follow the corners).
- **Floor streaks:** longer towards the room's middle (falloff 0.06 → 0.022), about twice as wide and softer (peak
  strength halved), one per candelabra.

## Measured

`python -m scripts.chamber_check --perf` (4× CPU, GT 630), first run of the session:

| | A3.1 High | A3.1 Medium | LITE |
|---|---|---|---|
| FPS idle | 60.3 (worst 17 ms) | 60.5 (worst 17 ms) | 60.3 |
| FPS turning | 60.0 (worst 33 ms) | 60.2 (worst 17 ms) | 60.0 |
| Chamber boot (cached shaders) | 1.14 s | 2.54 s | 0.18 s |
| JS heap before → after 10 more station visits | 15.23 → 15.57 MB (+2.2 %) | | 6.93 → 6.94 MB |
| GPU geometries / textures after 10 visits and 3 tarot draws | 127 / 38 → 127 / 38 | | none |
| Download | 1,262,550 B | 596,972 B | none |

**Measurement conditions.** Later in the session another application on the test machine took about one CPU core (and
possibly the GPU). With the CPU throttled 4× on 4 cores, the absolute numbers then wander by 5 FPS or more from run
to run, for every build. So A3.1 was compared with A3 (`307941f`) in four interleaved rounds under the same load:

| | idle FPS, 4 rounds (average) | turning FPS, 4 rounds (average) |
|---|---|---|
| A3 | 58.2 / 60.2 / 58.0 / 59.2 (58.9) | 58.7 / 59.7 / 55.3 / 53.8 (56.9) |
| A3.1 | 60.0 / 59.0 / 58.2 / 59.6 (59.2) | 60.0 / 57.7 / 60.2 / 59.2 (59.3) |

A3.1 costs nothing measurable against A3. Single frames of 50-117 ms appeared in both builds under that load and only
then. The first-lap check (no frame above 40 ms) passed for A3 on a quiet machine. For A3.1 it should be repeated on a
quiet machine or a real phone.

Screenshots: `dist/screens/chamber-graphics/a31-high-*`, `a31-medium-*` (room, tarot, window, dome).

# Chamber tier fix (2026-10-21, branch `chamber-tier-fix`)

A phone showed the old LITE room after the graphics release. The permanent "too slow" flag (`astro.chSlow = "1"`)
was written once, after any slow start (including the first visit's shader compilation), and from then on FULL was
never tried again. Now (rules in `static/chamber/tier.js`, tested in `tests/test_chamber_tier.py`):
- **The flag belongs to one build:** it holds the build's version stamp and counts only for that build; the old `"1"`
  (or another build's stamp) is ignored, so every release tries FULL again.
- **Two steps down, not one:** a slow High (over 20 ms a frame) steps down to Medium and measures again; only a Medium
  that is slow as well (over 45 ms) leaves for LITE, and only then is the flag written.
- **Compiling is not slowness:** the 40-frame window opens 10 frames after the shaders have really finished compiling
  (not at a fixed frame count after boot), it measures the real frame time (the old one was clamped at 50 ms), and
  single frames over 100 ms (stalls) are left out unless they are most of the window.
- **Profile → Graphics** now shows the tier that is really running (High / Medium / Lite) and, for Lite, why:
  chosen by hand, reduce motion, desktop or web, weak device, slow earlier, no WebGL, too slow, graphics lost, error.

Checked in a browser reporting 8 cores / 4 GB:
- an old `"1"` flag → FULL High (16.7 ms)
- CPU 20× → High 25.4 ms → Medium 19.2 ms, stays Medium
- 60 ms of extra work per frame → High 62.1 ms → Medium → LITE, flag = the build stamp, label "Lite · too slow"; the next
  visit of that build → LITE "slow earlier"

Unchanged: FPS (High 60.0 / 60.2, Medium 60.3 / 60.3, LITE 60.3 / 60.2 at CPU 4×), the download (one 1,853-byte
module more), memory and GPU objects (127 / 38).

# Chamber polish 1 (2026-10-22, branch `chamber-polish-1`)

Visual polish of every station after a real-phone review (Chrome, Android, 360x800). Root causes and fixes are in
the commit messages; screenshots: `python -m scripts.chamber_stations --label after` (360x800, High / Medium / LITE,
Georgian) -> `dist/screens/chamber-stations/`.

Measured with `python -m scripts.chamber_check --perf` (headless Chrome, 390x844, CPU 4x throttled), before (tag
`backup-before-chamber-polish-1`) and after, back to back on the same machine:

| | before | after |
|---|---|---|
| High idle / turning fps (worst frame) | 60.3 (17 ms) / 60.2 (17 ms) | 60.0 (33 ms) / 60.2 (17 ms) |
| Medium idle / turning fps (worst frame) | 60.3 (17 ms) / 60.2 (17 ms) | 60.3 (17 ms) / 60.2 (17 ms) |
| LITE idle / turning fps (worst frame) | 60.3 (17 ms) / 60.2 (17 ms) | 60.3 (17 ms) / 60.2 (17 ms) |
| Chamber boot High / Medium / LITE | 1556 / 2767 / 207 ms | 1624 / 3229 / 265 ms |
| Medium draw calls / triangles (room view) | 36 / 108,707 | 41 / 140,131 |
| GPU geometries / textures after the station tour | 127 / 38 | 188 / 34 |
| JS heap before -> after 10 station visits (FULL) | 15.66 -> 15.74 MB (+0.5 %) | 17.76 -> 17.84 MB (+0.5 %) |
| GPU objects after 3 tarot draws / 10 visits | no growth | no growth |
| Every station opens and closes (FULL, LITE) | ok | ok |
| Download: images High / Medium | 1.26 / 0.60 MB | 1.26 / 0.60 MB (no image changed) |
| Download: FULL boot JS + CSS (gzip, incl. three.js 162 KB) | 224.7 KB | 233.1 KB |
| Stage modules on demand (gzip) | 22.0 KB | 23.7 KB |

- The new geometry (chest, casket, mirror frame, curtains, sphere stand, dome fillets) is procedural: no texture,
  no image. GPU geometries grow once at boot (127 -> 188) and stay flat afterwards.
- Medium boots about 0.46 s later at 4x CPU (triangulating the extruded shapes and one more shader variant, the
  wax glow); High +0.07 s. To be confirmed on a real phone.
- The single 33 ms frame at High idle appeared once in one run (none in the run before the last trims); the
  other windows stayed at 17 ms. Below the 40 ms limit.
- All numbers come from a desktop machine with a throttled CPU; a real phone (and a busy browser on the same
  machine) can differ.

# Chamber realism 1 (2026-10-22, branch `chamber-realism-1`)

Real-phone review (Chrome Android, 360x800, FULL High): a white blob on the tarot deck, a washed-out grey floor at
the mirror and the chest, a flat dark plane inside the chest, an empty dome, almost no visible effects, primitive
objects. Causes, found before editing:

| defect | cause |
|---|---|
| white blob on the deck | room.js `register()`: the "new today" halo was a 1.3 m additive sprite with a white core, not depth-tested, centred on the deck; the colour finish clipped (x1.3, no roll-off) and the bloom started at 0.6 |
| pale grey floor (mirror, chest) | shell.js floor shader: the candelabras' reflection streaks had no Fresnel term, so seen from above they spread over every board (floor patch 90,69,60 -> 55,31,27 without them); the worn walk at r 2.85 m (under the objects) was lighter |
| flat chest interior | room.js: one dark `MeshBasicMaterial` plane and one gaussian glow |
| empty dome | dome shader: stars only; the horoscope wheel's glyphs were canvas text textures |
| effects invisible | fx.js `dust()`: `uPx` never set, motes 1-2 px on a phone; no embers, glints, candle light on objects, camera parallax |
| primitive objects | room.js: cylinders and boxes with Lambert, no normal/roughness maps, no occlusion |

What changed: a hue-keeping highlight roll-off; the "new today" mark is a gold ring on the floor; Fresnel floor
streaks; motes in light shafts, embers, gold glints, parallax and breathing; generated hero models for every station
(scripts/hero: three.js geometry, per-vertex bake of occlusion / key light / edge wear with three-mesh-bvh,
meshopt-compressed quantized GLB with a Medium LOD, tiling WebP detail maps, no text); a material library and a
loader that fades each model in over the simple object (hero.js) within a download budget (budget.js); the dome's
constellations, HTML zodiac labels and atmosphere; floor reflections; adaptive render scale (adapt.js).

## Download budget (gzip, as the server sends it)

| | before | after |
|---|---|---|
| first paint (page, three.js, the chamber's boot modules and CSS) | 338.6 KB | 351.3 KB (cap: 0.8 MB Medium / 1.5 MB High) |
| High, everything after the lazy loads | 1.60 MB | 2.62 MB (cap 4 MB): + 10 models, maps, loader = 1.00 MB |
| Medium, everything after the lazy loads | 0.94 MB | 1.49 MB (cap 1.5 MB): 8 models (the book and the astrolabe stay simple) |
| Data Saver or 2G | | no models; 3G plans like Medium |

Models one by one (gzip, High / Medium): tarot 137 / 78 KB, chest 111 / 79, aura 170 / 142, num 107 / 84, coffee 75 / 44,
sphere 48 / 30, advisor 37 / 21, chart 35 / 23, dream 30 / 23, moon 30 / 25; detail maps 201 KB (512 px) / 105 KB (256 px);
loader 23 KB. Order: the station in view first, then its neighbours.

## Measured

`python -m scripts.chamber_check --perf`: headless Chrome, 390x844 @2, CPU throttled 4x, GeForce GT 630 via
ANGLE/D3D11; before = tag `backup-before-chamber-realism-1` measured with the same script, back to back. Frames over
33 ms / 50 ms counted in each window (idle 4 s, turning 6 s, a sheet scrolled at 40 px per frame 4 s).

| | before | after |
|---|---|---|
| High idle fps (worst, >33 ms, >50 ms) | 60.3 (17, 0, 0) | 58.5 (34, 7, 0) |
| High turning | 59.5 (33, 4, 0) | 59.0 (34, 8, 0) |
| High sheet scrolling | 60.0 (33, 1, 0) | 60.3 (17, 0, 0) |
| Medium idle / turning / scrolling | 60.3 / 60.2 / 60.3 | 60.3 / 60.2 / 60.3 |
| LITE idle / turning / scrolling | 60.3 / 60.2 / 60.0 | 60.3 / 60.2 / 60.0 |
| interactive High (chamber boot) | 3677 ms (1531) | 3551 ms (1505) |
| interactive Medium (chamber boot) | 4735 ms (2934) | 5339 ms (3414) |
| interactive LITE (chamber boot) | 2127 ms (189) | 2243 ms (191) |
| all models in (after page start) | | High 12.5 s (10), Medium 15.2 s (8) |
| JS heap, 10 station visits after the warm-up | 17.7 -> 17.8 MB (+0.8 %) | 23.1 -> 23.3 MB (+0.6 %) |
| GPU geometries / textures after the tour and 3 tarot draws | 188 / 34, no growth | 175 / 55, no growth |

How High got back to about 60 (interleaved A/B, High forced, no adaptation):
- the shell's lighting looped over 14 light points on every pixel (the floor twice): 47-54 fps without the models.
  The ten candelabras are now placed and flickered in the shader and only the three nearest a pixel's direction are
  lit (five for the floor's streaks): 60.3. An early-out (`continue`) in the old loop measured no faster on ANGLE.
- the models sampled both shadow maps per pixel although their bake carries their shadows: they only cast now
  (54.5 -> 58.5 with every model in).
- the remaining single late frames (about 3 %) are below what the adaptive scale reacts to (its upper quartile); a
  device that misses every other frame steps down (0.1 per step, floor 0.7 of the level's pixel ratio).

Caveats: desktop numbers with a throttled CPU; a real phone's GPU, heat and browser differ, and a busy desktop moves
these numbers by several fps (each comparison above was run back to back). Medium boots about 0.5 s later at 4x CPU
(more shader code to compile on a cold cache). The models are procedural ("hero" within what code can generate:
turned, extruded and swept shapes with baked light), not hand-sculpted art.

Screenshots (360x800 @2, Georgian): `dist/screens/chamber-stations/before-high-*` (the start of this branch),
`final-high-*`, `final-medium-*`, `final-lite-*` (`python -m scripts.chamber_stations --label final`; `--no-hero` keeps
the simple objects). Models: `cd scripts/hero && npm install && node build.mjs` (writes static/chamber/hero/).

# Astro Room 1, phase 1 (2026-10-22, branch `astro-room-1`)

The room is the only interface (the classic one is removed); bugs from a real Android phone (360x800) fixed; the
room's own reflections (reflect.js: two cube captures, once after the photographic set and once after the hero models)
and candle glints on the hero objects; a live camera for the photo practices.

`python -m scripts.chamber_check --perf` (390x844 @2, CPU throttled 4×, GT 630 via ANGLE/D3D11), the old build
(`backup-before-astro-room-1`) and this one run one after the other on the same machine. **The desktop was busy
during these runs** (another load on the CPU/GPU: the automatic level, which picks High on a quiet machine, chose
Medium for the old build here), so the absolute numbers are lower than on a quiet run; compare old with new only.

| | old: FULL High | **new: FULL High** | old: FULL Medium | **new: FULL Medium** | old: LITE | **new: LITE** |
|---|---|---|---|---|---|---|
| page parsed | 1126 ms | **586 ms** | 1154 ms | **651 ms** | 1090 ms | **634 ms** |
| interactive | 4178 ms | **3583 ms** | 4258 ms | 6314 ms * | 2382 ms | **1802 ms** |
| FPS idle | 52.8 (worst 50 ms) | **54 (worst 50 ms)** | 60.3 | **60.3** | 60.3 | **60.3** |
| FPS turning | 55.3 (worst 34 ms) | **60 (worst 33 ms)** | 60.2 | **60.3** | 60.2 | **60.2** |
| FPS scrolling a panel | 59.8 | **60** | 60.3 | **60.3** | 60 | **60.3** |

\* the room's boot in that run took 3.7 s against 1.9 s (High: 1.7 s both): most likely the cold shader cache and the
machine's load (Medium runs after High in the same browser with different programs). To be measured again on a quiet
machine in phase 2's performance pass.

Download changes: the page source is ~90 KB smaller (classic CSS and code, 41 texts); the astrolabe model 107 -> 152 KB
and the coffee model 75 -> 94 KB (gzip, High); the reflections and the page texture are made on the phone (no download).
The reflection captures render the room 12 times into cube maps of 256 px (Medium 128) plus the mirror's 512 px
(Medium 256), twice per visit, while the room is still (before the warm-up and after the models arrive).

## Astro Room phase 2: painted stations (2026-10-23)

Every station is now a painting (plate) with its real 3D object in front, drawn from a camera fitted to the painting;
the room's stone shell is no longer drawn (and, with every station painted, its photographs are no longer fetched).

**Downloads** (bytes as served; gzip for code):

| | High | Medium |
|---|---|---|
| first screen (page 91 KB, room code 104 KB, three.js 162 KB, scenes.json 24 KB, the tarot painting) | **452 KB** | **421 KB** |
| one painting (plate) | 70-226 KB (tarot 70, sphere 100, gift 108, advisor 106, moon 148, coffee 154, horo 199, aura 201, chart 208, num 216, dream 226) | 40-127 KB |
| all 11 paintings (each loads when its station or a neighbour is in view; three at most on the GPU) | 1738 KB | 976 KB |
| generated models still loaded (tarot deck, coffee cup; the others are skipped) | 226 KB gz | 133 KB gz |
| the CC0 chest (only when the chest's station comes near) + the glTF loader | 391 + 22 KB | 178 + 22 KB |
| no longer fetched: the room's photographs (stone, floor, rug, normals) | ~1.2 MB less | ~0.5 MB less |

**Speed** (`python -m scripts.chamber_check --perf`: 390x844, CPU throttled 4x, GT 630 via ANGLE/D3D11; the desktop
was busy with other work during some runs, so absolute numbers vary by ±0.5 s; compare the columns run back to back):

| | phase 1: FULL High | **phase 2: FULL High** | phase 1: FULL Medium | **phase 2: FULL Medium** | phase 1: LITE | **phase 2: LITE** |
|---|---|---|---|---|---|---|
| chamber boot | 1528-1588 ms | **1579 ms** | 3122-3335 ms | **1403 ms** | 193-201 ms | 245 ms |
| interactive | 3440-3569 ms | **3260 ms** | 5376-5691 ms | **3178 ms** | 1785-1809 ms | 1871 ms |
| FPS idle | 57.8-58.3 (worst 34-50 ms) | **60.3 (worst 17 ms)** | 60.3-60.5 | **60.5** | 60.3 | **60.3** |
| FPS turning | 59.2-59.3 (worst 34 ms) | **60.2 (worst 17 ms)** | 60.2 | **60.2** | 60.2 | **60** |
| FPS scrolling a panel | 60 | **60** | 60.5 | **60.3** | 60.3 | **60.3** |
| JS heap before → after 10 more station visits | 23.6 → 23.7 MB | **21.0 → 21.1 MB** | | | 7.0 MB | 7.1 MB |

**The slow Medium boot (3.7 s, flagged in phase 1) was a cold shader cache, not Medium itself.** In a fresh browser
both levels booted in ~5 s; a second Medium run in the same browser took 2.3 s, and Medium after High 3.4 s (the
measuring tool runs High first, which hid it). The boot waited (up to 2.5 s) for every material in the scene to compile;
three.js 0.160 compiles every material of a scene whether shown or not, so hiding objects did not help. Now the first
compile is only what the first painting shows (its object as proxies in a scratch group, the plate pass), and everything
else compiles in the background afterwards: cold boot **~2.95 s** (High and Medium), Medium after High **1.4 s**.
The first painting is requested as soon as the scenes start (it used to wait for the first drawn frame), its neighbours
1.5 s later, and the veil stays until the first painting is on the GPU.

Plate pass cost: one full-screen pass (no trigonometry in its hashes; the candles' flicker computed once per frame in JS;
fog only in the lower part; Medium drops one dust layer); during a swipe two panels are drawn in scissored halves, so the
fill stays one screen. Draw calls at rest: the plate plus the station's own object (Medium: 6 calls, ~10k triangles at
the tarot table), against the whole room before.

## Phase 2.5: living paintings (2026-10-23)

`python -m scripts.chamber_check --perf` (390x844 touch, CPU 4x, headless Chrome: GPU fragment cost under-reported,
so the real check is the phone; adapt.js still steps High -> Medium -> LITE on slow frames):

| tier | interactive | idle FPS | turning FPS | panel scroll FPS | per frame |
|---|---|---|---|---|---|
| FULL High | 3.2 s | 60.3 (worst 17 ms) | 60.2 | 60.3 | 1 draw call, 2 triangles (the 3D pass is skipped: no model over a painting) |
| FULL Medium | 3.4 s | 60.3 | 60.2 | 60.0 (1 frame > 33 ms) | 1 draw call |
| LITE | 1.9 s | 60.3 | 60.0 | 60.0 | - |

Bytes (gzip for code): first screen 486 KB on High / 471 KB on Medium (code 387 KB + the first plate + its 12 KB life
atlas; Google Fonts and the Telegram SDK come from their CDNs). Heaviest station 250 KB (High) / 150 KB (Medium) before
any video; hero models: 0 bytes (never requested with the paintings). Videos: none on Data Saver / 2G (checked: no
request), idle loops on High only. Memory: three full tarot draws then closing: heap 18.3 -> 18.4 MB, GPU textures
48 -> 45, no card element left behind.

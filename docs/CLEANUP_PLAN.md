# Cleanup plan (room-v2)

Made from the tree at tag `backup-before-cleanup`: every file under static/, frontend/, scripts/, docs/ and app/ with its size and
status. USED: reached from the boot path (frontend/app.html -> static/chamber/main.js -> the Room video, the guide
spirit, the 11 station scenes, the profile, onboarding and the birth-date sheet, the list of practices, sound, share) or
a live build/check/server tool. LEGACY: never reached any more (removed in this cleanup). UNSURE: left for the owner.

How it was found: the runtime (every URL the page requested while loading, idling, and entering and leaving every
station: `scripts/measure_room.py`) plus the static graph (main.js `load()`, each module's imports, the `B` bridge of
frontend/app.html, the tests and the scripts that read each file).

## Before (measured, `python -m scripts.measure_room before`)

| | FULL | LITE |
|---|---|---|
| first load until the Room is interactive (bytes over the network) | 6.09 MB | 3.19 MB |
| ... after 12 s idling (the stations' posters) | 7.62 MB | 4.69 MB |
| JS + CSS in the first load | 1194 KB | 301 KB |
| time to the Room (412x915, CPU 4x slower) | 5.6 s | 2.1 s |

The demo page (dist/preview.html) inlines its images, about 2.6 MB of each first load; the real app fetches them.

Endurance (FULL, 412x915, every station entered and left 20 times through the app's Back): heap after GC
10.5 -> 10.9 MB, DOM 4931 -> 6616 nodes,
listeners 532 -> 543, timers (timeouts/intervals/frames) 2/1/1,
no station stuck, no console errors. **Videos still loaded after the round: 12** (every visited station kept
its decoder: `living.hide()` only paused, and its release removed a `src` the `<source>`-fed videos never had).

## After (done, `python -m scripts.measure_room after`, same method)

| | before | after |
|---|---|---|
| first load to the Room, FULL | 6.09 MB | 4.56 MB |
| first load to the Room, LITE | 3.19 MB | 2.69 MB |
| JS + CSS in it, FULL | 1194 KB | 238 KB |
| JS + CSS in it, LITE | 301 KB | 238 KB |
| time to the Room, FULL (412x915, CPU 4x) | 5.6 s | 2.3 s |
| time to the Room, LITE | 2.1 s | 2.0 s |
| heap after 20 rounds of every station (after GC) | 10.9 MB | 5.0 MB |
| DOM nodes after 20 rounds | 6616 | 4128 |
| event listeners after 20 rounds | 543 | 513 |
| videos still loaded after 20 rounds | 12 | 1 |
| timers left (timeouts / intervals / frames) | 2/1/1 | 2/1/1 |

No station stuck, no console errors (the preview server's missing favicon aside) in either run. The regression
(`python -m scripts.room2_stations --check`) passes at 360x780 and 412x915, FULL and LITE; on 412x915 FULL the idle room
downloads 8.4 MB instead of 10.0 MB, LITE 6.6 MB instead of 7.1 MB (the preview page inlines its images in both).

Done: every LEGACY file below is deleted (13 MB in git, plus the 72 MB scripts/hero/node_modules); main.js runs no 3D
engine; chamber.css lost 25 KB of dead rules and the app's own CSS 2 KB (`scripts/css_prune.py`, screens pixel-identical);
frontend/app.html lost the old panels' loaders and 15 dead declarations (an acorn reachability pass from the boot).

Still UNSURE (left for the owner): the old panel views' markup in frontend/app.html stays hidden, because live helpers
(the day's energy, the sky, the weekly report) still write into it; docs/ART_PROMPTS.md (partly prompts for the old plates).

## Expected savings

- Runtime: three.js (655 KB) and the 3D modules (~400 KB) never load: about 1 MB less JS on FULL before the Room, and the
  boot no longer waits for the 3D scene (time to the Room on FULL close to LITE's).
- Repository: LEGACY files 12.20 MB (of 68.82 MB listed), plus scripts/hero/node_modules (72 MB, not in git).
- Memory: one station video decoding at a time (12 -> 1 after a round of every station).

## Totals

USED 56.29 MB · LEGACY 12.20 MB · UNSURE 0.32 MB

## Files


### app/__init__.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| app/__init__.py | 0 | USED |  |

### app/ai/ (6 files, 0.06 MB)

| file | size | status | why |
|---|---:|---|---|
| app/ai/__init__.py | 0 | USED |  |
| app/ai/fallbacks.py | 15,381 | USED |  |
| app/ai/prompts.py | 26,972 | USED |  |
| app/ai/provider.py | 16,059 | USED |  |
| app/ai/quality.py | 3,692 | USED |  |
| app/ai/stats.py | 3,945 | USED |  |

### app/api/ (11 files, 0.04 MB)

| file | size | status | why |
|---|---:|---|---|
| app/api/__init__.py | 0 | USED |  |
| app/api/common.py | 2,224 | USED |  |
| app/api/dreams.py | 2,807 | USED |  |
| app/api/horoscope.py | 7,134 | USED |  |
| app/api/kundli.py | 2,227 | USED |  |
| app/api/practices.py | 2,618 | USED |  |
| app/api/practices2.py | 8,683 | USED |  |
| app/api/share.py | 2,459 | USED |  |
| app/api/sky.py | 2,981 | USED |  |
| app/api/tarot.py | 4,473 | USED |  |
| app/api/user.py | 2,691 | USED |  |

### app/astro_kb/ (16 files, 0.24 MB)

| file | size | status | why |
|---|---:|---|---|
| app/astro_kb/__init__.py | 828 | USED |  |
| app/astro_kb/aspects.json | 5,402 | USED |  |
| app/astro_kb/aura.json | 18,877 | USED |  |
| app/astro_kb/coffee.json | 17,623 | USED |  |
| app/astro_kb/context.py | 4,365 | USED |  |
| app/astro_kb/correspondences.json | 8,738 | USED |  |
| app/astro_kb/dignities.json | 6,038 | USED |  |
| app/astro_kb/dreams.json | 23,179 | USED |  |
| app/astro_kb/houses.json | 3,801 | USED |  |
| app/astro_kb/moon.json | 11,584 | USED |  |
| app/astro_kb/numbers.json | 15,134 | USED |  |
| app/astro_kb/planets.json | 18,123 | USED |  |
| app/astro_kb/signs.json | 4,098 | USED |  |
| app/astro_kb/sphere.json | 3,672 | USED |  |
| app/astro_kb/tarot.json | 55,763 | USED |  |
| app/astro_kb/transits.json | 58,928 | USED |  |

### app/bot/ (3 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| app/bot/__init__.py | 0 | USED |  |
| app/bot/handlers.py | 5,437 | USED |  |
| app/bot/scheduler.py | 3,304 | USED |  |

### app/config.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| app/config.py | 4,752 | USED |  |

### app/core/ (6 files, 0.04 MB)

| file | size | status | why |
|---|---:|---|---|
| app/core/__init__.py | 0 | USED |  |
| app/core/astro.py | 5,981 | USED |  |
| app/core/chart.py | 7,452 | USED |  |
| app/core/sphere.py | 13,280 | USED |  |
| app/core/tarot.py | 5,265 | USED |  |
| app/core/transits.py | 14,834 | USED |  |

### app/db.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| app/db.py | 1,869 | USED |  |

### app/main.py/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| app/main.py | 7,196 | USED |  |

### app/models.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| app/models.py | 4,997 | USED |  |

### app/security.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| app/security.py | 4,956 | USED |  |

### app/services/ (7 files, 0.03 MB)

| file | size | status | why |
|---|---:|---|---|
| app/services/__init__.py | 0 | USED |  |
| app/services/cache_quality.py | 4,311 | USED |  |
| app/services/content.py | 8,048 | USED |  |
| app/services/diag.py | 5,009 | USED |  |
| app/services/economy.py | 8,570 | USED |  |
| app/services/geo.py | 1,257 | USED |  |
| app/services/users.py | 4,196 | USED |  |

### docs/AI_QUALITY.md/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/AI_QUALITY.md | 4,633 | USED | current |

### docs/ART_PROMPTS.md/ (1 files, 0.02 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/ART_PROMPTS.md | 23,256 | UNSURE | prompts for generated art; partly for the old plates |

### docs/ASSETS.md/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/ASSETS.md | 9,676 | USED | current |

### docs/ASSET_REQUESTS.md/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/ASSET_REQUESTS.md | 7,312 | LEGACY | art requests for the 2.5D plates |

### docs/ASTROLOGY.md/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/ASTROLOGY.md | 7,337 | USED | current |

### docs/CREDITS_GRAPHICS.md/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/CREDITS_GRAPHICS.md | 7,167 | LEGACY | credits of the 3D textures |

### docs/DEPLOY.md/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/DEPLOY.md | 14,865 | USED | current |

### docs/NIGHT_REPORT.md/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/NIGHT_REPORT.md | 5,750 | LEGACY | a night's report (in git history) |

### docs/PERF_NOTES.md/ (1 files, 0.04 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/PERF_NOTES.md | 45,648 | LEGACY | measurements of the 3D room |

### docs/PROJECT_BRIEF.md/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| docs/PROJECT_BRIEF.md | 7,517 | USED | current |

### frontend/app.html/ (1 files, 0.30 MB)

| file | size | status | why |
|---|---:|---|---|
| frontend/app.html | 315,070 | UNSURE | used; still holds the old panel views (tarot, sphere, dream, num, moon, compat, advisor, aura, coffee, kundli, horo): unreachable from the Room, but their render helpers feed Medea's scenes |

### scripts/ai_benchmark.py/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/ai_benchmark.py | 7,536 | USED | build / checks / server tools |

### scripts/audio_assets.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/audio_assets.py | 1,931 | USED | build / checks / server tools |

### scripts/build_frontend.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/build_frontend.py | 4,940 | USED | build / checks / server tools |

### scripts/chamber_assets.py/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/chamber_assets.py | 10,304 | LEGACY | dev tool of the 3D room (screenshots, textures, plates, depth, videos of the ring) |

### scripts/chamber_check.py/ (1 files, 0.02 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/chamber_check.py | 19,074 | USED | build / checks / server tools |

### scripts/chamber_luma.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/chamber_luma.py | 935 | LEGACY | dev tool of the 3D room (screenshots, textures, plates, depth, videos of the ring) |

### scripts/chamber_shots.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/chamber_shots.py | 4,167 | LEGACY | dev tool of the 3D room (screenshots, textures, plates, depth, videos of the ring) |

### scripts/chamber_stations.py/ (1 files, 0.01 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/chamber_stations.py | 5,426 | LEGACY | dev tool of the 3D room (screenshots, textures, plates, depth, videos of the ring) |

### scripts/chamber_videos.py/ (1 files, 0.03 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/chamber_videos.py | 27,553 | LEGACY | dev tool of the 3D room (screenshots, textures, plates, depth, videos of the ring) |

### scripts/check_env.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/check_env.py | 623 | USED | build / checks / server tools |

### scripts/depth_model.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/depth_model.py | 3,439 | LEGACY | dev tool of the 3D room (screenshots, textures, plates, depth, videos of the ring) |

### scripts/devserver.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/devserver.py | 909 | USED | build / checks / server tools |

### scripts/hero/ (19 files, 0.12 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/hero/assets/advisor.mjs | 2,403 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/aura.mjs | 5,761 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/chart.mjs | 3,979 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/chest.mjs | 9,124 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/coffee.mjs | 4,440 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/dream.mjs | 5,145 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/index.mjs | 464 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/moon.mjs | 1,708 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/num.mjs | 7,068 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/sphere.mjs | 2,435 | LEGACY | builder of the GLB hero models |
| scripts/hero/assets/tarot.mjs | 6,181 | LEGACY | builder of the GLB hero models |
| scripts/hero/build.mjs | 6,914 | LEGACY | builder of the GLB hero models |
| scripts/hero/cc0.mjs | 2,592 | LEGACY | builder of the GLB hero models |
| scripts/hero/lib/bake.mjs | 5,116 | LEGACY | builder of the GLB hero models |
| scripts/hero/lib/geo.mjs | 10,516 | LEGACY | builder of the GLB hero models |
| scripts/hero/lib/glb.mjs | 4,774 | LEGACY | builder of the GLB hero models |
| scripts/hero/lib/tex.mjs | 6,713 | LEGACY | builder of the GLB hero models |
| scripts/hero/package-lock.json | 38,000 | LEGACY | builder of the GLB hero models |
| scripts/hero/package.json | 552 | LEGACY | builder of the GLB hero models |

### scripts/migrate_legacy_db.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/migrate_legacy_db.py | 2,249 | USED | build / checks / server tools |

### scripts/purge_bad_ai_cache.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/purge_bad_ai_cache.py | 1,959 | USED | build / checks / server tools |

### scripts/room2_assets.py/ (1 files, 0.04 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/room2_assets.py | 38,071 | USED | build / checks / server tools |

### scripts/room2_stations.py/ (1 files, 0.02 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/room2_stations.py | 19,799 | USED | build / checks / server tools |

### scripts/room3_check.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/room3_check.py | 4,745 | USED | build / checks / server tools |

### scripts/scene_assets.py/ (1 files, 0.02 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/scene_assets.py | 21,355 | LEGACY | dev tool of the 3D room (screenshots, textures, plates, depth, videos of the ring) |

### scripts/station_shots.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/station_shots.py | 4,499 | LEGACY | dev tool of the 3D room (screenshots, textures, plates, depth, videos of the ring) |

### scripts/tarot_deck_assets.py/ (1 files, 0.00 MB)

| file | size | status | why |
|---|---:|---|---|
| scripts/tarot_deck_assets.py | 2,767 | USED | build / checks / server tools |

### static/chamber/ (158 files, 10.73 MB)

| file | size | status | why |
|---|---:|---|---|
| static/chamber/adapt.js | 2,662 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/advisor2.js | 8,710 | USED | boot path (main.js) or a station scene |
| static/chamber/audio/amb-fire.m4a | 285,846 | USED |  |
| static/chamber/audio/amb-rain.m4a | 271,287 | USED |  |
| static/chamber/audio/amb-wind.m4a | 110,724 | USED |  |
| static/chamber/audio/audio.json | 815 | USED |  |
| static/chamber/audio/music.m4a | 1,666,393 | USED |  |
| static/chamber/audio/sfx-flip.m4a | 12,610 | USED |  |
| static/chamber/audio/sfx-purr.m4a | 77,028 | USED |  |
| static/chamber/audio/sfx-raven.m4a | 32,924 | USED |  |
| static/chamber/audio/sfx-shuffle.m4a | 31,441 | USED |  |
| static/chamber/aura2.js | 7,934 | USED | boot path (main.js) or a station scene |
| static/chamber/budget.js | 4,581 | USED | trimmed to connection(); the hero download plan went with the 3D room |
| static/chamber/chamber.css | 115,327 | USED |  |
| static/chamber/chart2.js | 19,041 | USED | boot path (main.js) or a station scene |
| static/chamber/coffee2.js | 8,955 | USED | boot path (main.js) or a station scene |
| static/chamber/dream2.js | 13,474 | USED | boot path (main.js) or a station scene |
| static/chamber/full.js | 36,531 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/fx.js | 16,385 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/ghost.js | 17,664 | USED | boot path (main.js) or a station scene |
| static/chamber/gift2.js | 14,638 | USED | boot path (main.js) or a station scene |
| static/chamber/hero.js | 16,857 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/hero/advisor-m.glb | 34,156 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/advisor.glb | 79,840 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/aura-m.glb | 259,452 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/aura.glb | 361,136 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/chart-m.glb | 38,112 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/chart.glb | 77,056 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/chest-m.glb | 161,336 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/chest.glb | 293,680 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/coffee-m.glb | 86,648 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/coffee.glb | 195,256 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/dream-m.glb | 47,772 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/dream.glb | 72,572 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/manifest.json | 6,390 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/moon-m.glb | 39,864 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/moon.glb | 56,164 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/num-m.glb | 210,944 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/num.glb | 329,640 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/sphere-m.glb | 43,348 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/sphere.glb | 101,044 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tarot-m.glb | 117,032 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tarot.glb | 250,576 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/gold_n_256.webp | 6,466 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/gold_n_512.webp | 9,626 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/gold_r_256.webp | 974 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/gold_r_512.webp | 1,992 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/iron_c_256.webp | 550 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/iron_c_512.webp | 1,272 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/iron_n_256.webp | 21,980 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/iron_n_512.webp | 46,554 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/iron_r_256.webp | 794 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/iron_r_512.webp | 1,610 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/leather_c_256.webp | 2,160 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/leather_c_512.webp | 4,924 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/leather_n_256.webp | 25,268 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/leather_n_512.webp | 42,268 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/leather_r_256.webp | 1,840 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/leather_r_512.webp | 3,892 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/oak_c_256.webp | 3,082 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/oak_c_512.webp | 7,606 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/oak_n_256.webp | 16,720 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/oak_n_512.webp | 35,754 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/oak_r_256.webp | 3,384 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/oak_r_512.webp | 7,574 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/parchment_c_256.webp | 2,472 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/parchment_c_512.webp | 5,508 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/parchment_n_256.webp | 12,486 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/parchment_n_512.webp | 20,980 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/parchment_r_256.webp | 178 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/parchment_r_512.webp | 528 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/porcelain_n_256.webp | 2,126 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/porcelain_n_512.webp | 3,002 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/porcelain_r_256.webp | 822 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/porcelain_r_512.webp | 1,986 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/wax_c_256.webp | 860 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/wax_c_512.webp | 1,908 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/wax_n_256.webp | 2,082 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/wax_n_512.webp | 2,976 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/wax_r_256.webp | 676 | LEGACY | GLB hero models of the 3D room |
| static/chamber/hero/tex/wax_r_512.webp | 1,422 | LEGACY | GLB hero models of the 3D room |
| static/chamber/horo2.js | 7,314 | USED | boot path (main.js) or a station scene |
| static/chamber/img/dome_512.webp | 74,066 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/floor_1024.webp | 265,526 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/floor_512.webp | 54,266 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/floor_n_512.webp | 87,552 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/moon_512.webp | 19,574 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/rug_512.webp | 108,628 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/rug_768.webp | 239,714 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/stone_1024.webp | 330,850 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/stone_512.webp | 81,200 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/stone_n_512.webp | 121,270 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/velvet_512.webp | 25,938 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/velvet_768.webp | 60,340 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/window_1024.webp | 63,658 | LEGACY | 3D room textures (tex.js) |
| static/chamber/img/window_512.webp | 24,478 | LEGACY | 3D room textures (tex.js) |
| static/chamber/ink2.js | 6,086 | USED | boot path (main.js) or a station scene |
| static/chamber/kb.json | 12,600 | USED |  |
| static/chamber/labels.js | 2,201 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/lite.js | 12,631 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/living.js | 22,837 | USED | boot path (main.js) or a station scene |
| static/chamber/magic.js | 6,276 | USED | trimmed to the stations' seals (the arch, frame and sigil were under the Room) |
| static/chamber/main.js | 42,930 | USED | boot path (main.js) or a station scene |
| static/chamber/moon2.js | 10,655 | USED | boot path (main.js) or a station scene |
| static/chamber/num2.js | 12,077 | USED | boot path (main.js) or a station scene |
| static/chamber/post.js | 4,381 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/reflect.js | 5,150 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/room.js | 76,885 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/room2.js | 12,649 | USED | boot path (main.js) or a station scene |
| static/chamber/scene/advisor-1020.webp | 63,616 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/advisor-1535.webp | 105,420 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/advisor-life.webp | 21,452 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/aura-1020.webp | 118,590 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/aura-1450.webp | 198,122 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/aura-life.webp | 20,126 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/chart-1020.webp | 123,730 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/chart-1535.webp | 216,722 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/chart-life.webp | 24,322 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/coffee-1020.webp | 92,528 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/coffee-1535.webp | 155,904 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/coffee-life.webp | 25,702 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/dream-1020.webp | 131,058 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/dream-1535.webp | 232,788 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/dream-life.webp | 23,810 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/gift-1020.webp | 86,654 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/gift-1280.webp | 121,426 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/gift-life.webp | 11,458 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/horo-1020.webp | 98,356 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/horo-1685.webp | 237,672 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/horo-life.webp | 17,944 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/moon-1020.webp | 82,512 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/moon-1740.webp | 179,758 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/moon-life.webp | 12,362 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/num-1020.webp | 126,354 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/num-1535.webp | 223,024 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/num-life.webp | 25,754 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/scenes.json | 38,384 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/sphere-1020.webp | 55,632 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/sphere-1920.webp | 136,274 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/sphere-life.webp | 9,164 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/tarot-1020.webp | 73,706 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/tarot-1175.webp | 89,738 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scene/tarot-life.webp | 12,312 | LEGACY | painted plates of the 2.5D room (scenes.js) |
| static/chamber/scenes.js | 39,798 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/shell.js | 57,129 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/sound.js | 16,609 | USED | boot path (main.js) or a station scene |
| static/chamber/sphere2.js | 22,470 | USED | boot path (main.js) or a station scene |
| static/chamber/stage-coffee.js | 5,909 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/stage-gift.js | 5,699 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/stage-horo.js | 16,098 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/stage-moon.js | 4,609 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/stage-sphere.js | 6,665 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/stage-tarot.js | 16,529 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/station2.js | 17,281 | USED | boot path (main.js) or a station scene |
| static/chamber/stations.js | 65,413 | USED | boot path (main.js) or a station scene |
| static/chamber/tarot2.js | 34,500 | USED | boot path (main.js) or a station scene |
| static/chamber/tex.js | 15,761 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |
| static/chamber/tier.js | 1,853 | LEGACY | old 3D/2.5D room (engine, stages, textures, tiers): never reached since room v2 |

### static/chamber/room2/ (76 files, 54.47 MB)

| file | size | status | why |
|---|---:|---|---|
| static/chamber/room2/advisor.json | 413 | USED |  |
| static/chamber/room2/advisor/advisor.mp4 | 2,058,251 | USED |  |
| static/chamber/room2/advisor/advisor.webm | 2,526,635 | USED |  |
| static/chamber/room2/advisor/plate-lq.webp | 956 | USED |  |
| static/chamber/room2/advisor/plate.webp | 100,296 | USED |  |
| static/chamber/room2/aura.json | 388 | USED |  |
| static/chamber/room2/aura/aura.mp4 | 2,121,206 | USED |  |
| static/chamber/room2/aura/aura.webm | 2,460,382 | USED |  |
| static/chamber/room2/aura/plate-lq.webp | 1,030 | USED |  |
| static/chamber/room2/aura/plate.webp | 141,846 | USED |  |
| static/chamber/room2/chart.json | 500 | USED |  |
| static/chamber/room2/chart/chart.mp4 | 1,993,665 | USED |  |
| static/chamber/room2/chart/chart.webm | 2,184,335 | USED |  |
| static/chamber/room2/chart/plate-lq.webp | 1,054 | USED |  |
| static/chamber/room2/chart/plate.webp | 138,830 | USED |  |
| static/chamber/room2/coffee.json | 432 | USED |  |
| static/chamber/room2/coffee/coffee.mp4 | 2,153,570 | USED |  |
| static/chamber/room2/coffee/coffee.webm | 1,936,940 | USED |  |
| static/chamber/room2/coffee/plate-lq.webp | 962 | USED |  |
| static/chamber/room2/coffee/plate.webp | 85,904 | USED |  |
| static/chamber/room2/dream.json | 386 | USED |  |
| static/chamber/room2/dream/dream.mp4 | 2,458,839 | USED |  |
| static/chamber/room2/dream/dream.webm | 2,176,071 | USED |  |
| static/chamber/room2/dream/plate-lq.webp | 956 | USED |  |
| static/chamber/room2/dream/plate.webp | 107,386 | USED |  |
| static/chamber/room2/gift.json | 462 | USED |  |
| static/chamber/room2/gift/gift.mp4 | 2,290,497 | USED |  |
| static/chamber/room2/gift/gift.webm | 1,931,035 | USED |  |
| static/chamber/room2/gift/plate-lq.webp | 812 | USED |  |
| static/chamber/room2/gift/plate.webp | 104,304 | USED |  |
| static/chamber/room2/horo.json | 693 | USED |  |
| static/chamber/room2/horo/horo.mp4 | 2,601,147 | USED |  |
| static/chamber/room2/horo/horo.webm | 2,225,829 | USED |  |
| static/chamber/room2/horo/plate-lq.webp | 868 | USED |  |
| static/chamber/room2/horo/plate.webp | 138,098 | USED |  |
| static/chamber/room2/moon.json | 825 | USED |  |
| static/chamber/room2/moon/moon.mp4 | 2,166,354 | USED |  |
| static/chamber/room2/moon/moon.webm | 1,876,743 | USED |  |
| static/chamber/room2/moon/plate-lq.webp | 722 | USED |  |
| static/chamber/room2/moon/plate.webp | 89,608 | USED |  |
| static/chamber/room2/num.json | 476 | USED |  |
| static/chamber/room2/num/num.mp4 | 2,183,947 | USED |  |
| static/chamber/room2/num/num.webm | 2,597,018 | USED |  |
| static/chamber/room2/num/plate-lq.webp | 1,024 | USED |  |
| static/chamber/room2/num/plate.webp | 137,916 | USED |  |
| static/chamber/room2/room.json | 2,564 | LEGACY | data of the first room / the veils |
| static/chamber/room2/room/plate-lq.webp | 936 | LEGACY | the first room video: room3 approved, rollback dropped |
| static/chamber/room2/room/plate.webp | 111,844 | LEGACY | the first room video: room3 approved, rollback dropped |
| static/chamber/room2/room/room.mp4 | 1,372,017 | LEGACY | the first room video: room3 approved, rollback dropped |
| static/chamber/room2/room/room.webm | 1,047,289 | LEGACY | the first room video: room3 approved, rollback dropped |
| static/chamber/room2/room3.json | 2,534 | USED |  |
| static/chamber/room2/room3/plate-lq.webp | 924 | USED |  |
| static/chamber/room2/room3/plate.webp | 128,744 | USED |  |
| static/chamber/room2/room3/room3.mp4 | 1,844,887 | USED |  |
| static/chamber/room2/room3/room3.webm | 1,964,671 | USED |  |
| static/chamber/room2/sphere.json | 413 | USED |  |
| static/chamber/room2/sphere/plate-lq.webp | 1,022 | USED |  |
| static/chamber/room2/sphere/plate.webp | 138,666 | USED |  |
| static/chamber/room2/sphere/sphere.mp4 | 2,323,695 | USED |  |
| static/chamber/room2/sphere/sphere.webm | 2,324,264 | USED |  |
| static/chamber/room2/tarot.json | 443 | USED |  |
| static/chamber/room2/tarot/plate-lq.webp | 572 | USED |  |
| static/chamber/room2/tarot/plate.webp | 73,782 | USED |  |
| static/chamber/room2/tarot/tarot.mp4 | 1,707,542 | USED |  |
| static/chamber/room2/tarot/tarot.webm | 2,110,900 | USED |  |
| static/chamber/room2/video.json | 273 | LEGACY | data of the first room / the veils |
| static/chamber/room2/video/clouds.mp4 | 176,873 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |
| static/chamber/room2/video/clouds.webm | 83,547 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |
| static/chamber/room2/video/dust.mp4 | 112,277 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |
| static/chamber/room2/video/dust.webm | 54,822 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |
| static/chamber/room2/video/flame.mp4 | 20,180 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |
| static/chamber/room2/video/flame.webm | 19,142 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |
| static/chamber/room2/video/fog.mp4 | 226,712 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |
| static/chamber/room2/video/fog.webm | 67,674 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |
| static/chamber/room2/video/smoke.mp4 | 132,732 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |
| static/chamber/room2/video/smoke.webm | 69,215 | LEGACY | video veils/flames: no living painting uses them (every scene is a video) |

### static/img/ (26 files, 1.41 MB)

| file | size | status | why |
|---|---:|---|---|
| static/img/logo.webp | 44,252 | USED |  |
| static/img/tarot/back.webp | 42,484 | USED |  |
| static/img/tarot/chariot.webp | 56,732 | USED |  |
| static/img/tarot/death.webp | 57,432 | USED |  |
| static/img/tarot/devil.webp | 43,846 | USED |  |
| static/img/tarot/emperor.webp | 51,102 | USED |  |
| static/img/tarot/empress.webp | 64,096 | USED |  |
| static/img/tarot/fool.webp | 54,776 | USED |  |
| static/img/tarot/hanged_man.webp | 52,098 | USED |  |
| static/img/tarot/hermit.webp | 58,206 | USED |  |
| static/img/tarot/hierophant.webp | 78,950 | USED |  |
| static/img/tarot/high_priestess.webp | 56,482 | USED |  |
| static/img/tarot/judgement.webp | 58,178 | USED |  |
| static/img/tarot/justice.webp | 65,268 | USED |  |
| static/img/tarot/lovers.webp | 67,376 | USED |  |
| static/img/tarot/magician.webp | 57,176 | USED |  |
| static/img/tarot/moon.webp | 56,372 | USED |  |
| static/img/tarot/star.webp | 58,860 | USED |  |
| static/img/tarot/strength.webp | 56,730 | USED |  |
| static/img/tarot/sun.webp | 64,284 | USED |  |
| static/img/tarot/temperance.webp | 59,096 | USED |  |
| static/img/tarot/tower.webp | 52,252 | USED |  |
| static/img/tarot/wheel_of_fortune.webp | 76,606 | USED |  |
| static/img/tarot/world.webp | 64,272 | USED |  |
| static/img/tarot2/back.webp | 82,180 | USED |  |
| static/img/tarot2/deck.json | 24 | USED |  |

### static/index.html/ (1 files, 0.30 MB)

| file | size | status | why |
|---|---:|---|---|
| static/index.html | 315,330 | USED |  |

### static/vendor/ (3 files, 0.73 MB)

| file | size | status | why |
|---|---:|---|---|
| static/vendor/three-0.160.0.module.min.js | 670,681 | LEGACY | three.js: only the 3D room used it; no station needs it |
| static/vendor/three-LICENSE.txt | 1,081 | LEGACY | three.js: only the 3D room used it; no station needs it |
| static/vendor/three-gltf-0.160.0.module.min.js | 96,118 | LEGACY | three.js: only the 3D room used it; no station needs it |

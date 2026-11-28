/* The coffee grounds' symbols as ink line-sketches (coffee2.js): one stroke path each in a 48 x 48 box, drawn as if by a
   quill (stroke-dashoffset) and glowing faintly. The ids are the KB's (app/astro_kb/coffee.json); kb.json carries their
   names in ka/en/ru, so the shape a reading names (in the person's language) finds its sketch. An unknown shape: a swirl. */
export const SKETCH = {
  anchor: "M24 7.5a3 3 0 1 0 .01 0M24 10.5v29M16 17h16M9 29c2 6.5 8 10.5 15 10.5s13-4 15-10.5M9 29l-1.5 4M9 29l4 .5M39 29l1.5 4M39 29l-4 .5",
  angel: "M19 6.5a5 2 0 1 0 10 0a5 2 0 1 0-10 0M24 12a3.2 3.2 0 1 0 .01 0M24 15.5l-7 21h14zM21 19c-6-4.5-12.5-3.5-15.5.5c4.5 0 8.5 2 11.5 5.5M27 19c6-4.5 12.5-3.5 15.5.5c-4.5 0-8.5 2-11.5 5.5",
  arrow: "M8 40L38 10M38 10h-9M38 10v9M8 40l1.5-7M8 40l7-1.5M13 35l-1-6M13 35l6 1",
  bird: "M5 22c6-5.5 12-4.5 19 2c6-6.5 12.5-7.5 19-2M20 24.5c2 2 6 2 8 0",
  bridge: "M4 30h40M8 30v10M40 30v10M8 30c4-11 28-11 32 0M16 30v-5M24 30v-6.5M32 30v-5",
  butterfly: "M24 14v22M24 18c-4-8-16-10-16-2s8 8 16 4M24 18c4-8 16-10 16-2s-8 8-16 4M24 24c-4 2-12 4-10 10s8 2 10-6M24 24c4 2 12 4 10 10s-8 2-10-6M24 14l-3-5M24 14l3-5",
  cat: "M12 19l2-11 7 6h6l7-6 2 11c2 4 2 9.5-2 13.5c-3 3.5-7 4.5-10 4.5s-7-1-10-4.5c-4-4-4-9.5-2-13.5zM19 24h.01M29 24h.01M22 28l2 2 2-2M14 29l-7-1M14 31.5l-7 2M34 29l7-1M34 31.5l7 2",
  chain: "M4 24a6 4.5 0 1 0 12 0a6 4.5 0 1 0-12 0M13 24h8M18 24a6 4.5 0 1 0 12 0a6 4.5 0 1 0-12 0M27 24h8M32 24a6 4.5 0 1 0 12 0a6 4.5 0 1 0-12 0",
  circle: "M24 9a15 15 0 1 0 .01 0",
  clouds: "M10 33h28a6 6 0 0 0 0-12a9 9 0 0 0-17-3a7 7 0 0 0-11 7a4 4 0 0 0 0 8z",
  clover: "M24 24c-6-2-10-8-6-12s8 0 6 12zM24 24c2-6 8-10 12-6s0 8-12 6zM24 24c6 2 10 8 6 12s-8 0-6-12zM24 24c-2 6-8 10-12 6s0-8 12-6zM24 24c2 6 5 12 11 17",
  cross: "M24 6v36M14 16h20",
  crown: "M8 37h32M8 37l-2-21 10 8 8-14 8 14 10-8-2 21M24 9h.01M6 15h.01M42 15h.01",
  dog: "M16 14c-6 0-8 10-6 14l4-2M32 14c6 0 8 10 6 14l-4-2M16 14c2-3 14-3 16 0c3 4 3 12 0 17c-2 4-14 4-16 0c-3-5-3-13 0-17zM20 22h.01M28 22h.01M22 30c1 1 3 1 4 0M24 27v3",
  dove: "M5 22c6-5.5 12-4.5 19 2c6-6.5 12.5-7.5 19-2M20 24.5c2 2 6 2 8 0M33 28c3 2 6 2 9 .5M37 28.5l1-3M40 28.5l1.5 2",
  eagle: "M3 19c6 2.5 12 2.5 17 6.5l4-4 4 4c5-4 11-4 17-6.5c-4 6.5-10 10.5-16 10.5l-5 9-5-9c-6 0-12-4-16-10.5zM22 21.5l2-4 2 4",
  fish: "M6 24c8-10 22-10 30 0c-8 10-22 10-30 0zM36 24l8-6.5v13zM14 22.5h.01M20 18c2 4 2 8 0 12",
  flowers: "M24 26v16M24 42c-4-6-8-6-12-4M24 34c3-3 6-3 9-2M24 18a4 4 0 1 0 .01 0M24 14c1-6 6-6 4 0M24 22c-5 3-8-1-4-4M28 18c6-1 5 5 1 4M20 18c-6-1-5 5-1 4M27 21c4 5-1 7-2 2",
  fox: "M9 9l9 11h12l9-11-2 15c-2 8-8 13.5-13 16c-5-2.5-11-8-13-16zM19 26h.01M29 26h.01M22 34l2 2 2-2",
  heart: "M24 40C10 30 6 22 10 15c3-5 10-5 14 2c4-7 11-7 14-2c4 7 0 15-14 25z",
  horse: "M29 8l2 6c4 2 8 8 9 14c0 3-2 4.5-4 3l-6-5c-2 4-4 10-4 16H14c0-10 4-18 10-24l-2-6.5 4 2zM33.5 19h.01M27 14c-3 3-6 3-8 2",
  horseshoe: "M14 39V22a10 10 0 0 1 20 0v17M14 39h-3.5M34 39h3.5M14 28h.01M14 33h.01M34 28h.01M34 33h.01M17 17h.01M31 17h.01",
  house: "M8 22L24 8l16 14M12 19v21h24V19M20 40V30h8v10M30 13V8h4v8",
  key: "M7 24a6 6 0 1 0 12 0a6 6 0 1 0-12 0M19 24h22M35 24v6M41 24v5M11 24h.01",
  knife: "M10 38L36 12c3-1 4 0 3 3L13 41zM10 38l-4 4M13 41l-3-3",
  ladder: "M16 6v36M32 6v36M16 12h16M16 20h16M16 28h16M16 36h16",
  letter: "M7 14h34v22H7zM7 14l17 13 17-13M7 36l12-11M41 36L29 25",
  lines: "M7 17c8-3 26 3 34 0M7 24c8-3 26 3 34 0M7 31c8-3 26 3 34 0",
  lion: "M24 16a8 8 0 1 0 .01 0M24 6v5M33 9l-2.5 3.5M39.5 17l-3.5 2M41 26h-4.5M37 35l-3.5-2M15 9l2.5 3.5M8.5 17l3.5 2M7 26h4.5M11 35l3.5-2M24 40v-4M21 22h.01M27 22h.01M22 27.5l2 2 2-2",
  mountain: "M3 39l14-21 7 9 6-8 15 20zM17 18l-3.5 6.5 3.5-1 3 2.5M30 19l-2.5 4 2.5-.5 2 1.5",
  mouse: "M9 33c0-8 6.5-14 15-14s13 6 15 14zM15 20a4.5 4.5 0 1 0 .01 0M39 33c4 0 6 4 3.5 8M15 29h.01",
  owl: "M14 11l4 4.5h12l4-4.5v21c0 6-4 10-10 10s-10-4-10-10zM19 22a3.2 3.2 0 1 0 .01 0M29 22a3.2 3.2 0 1 0 .01 0M24 27l-1.5 3h3zM18 35c2 1.5 4 2 6 2s4-.5 6-2",
  palm: "M24 42c0-10 2-20 0-28M24 14c-6-6-14-4-16 2c6-2 12-2 16-2M24 14c6-6 14-4 16 2c-6-2-12-2-16-2M24 14c-2-6-8-8-12-6M24 14c2-6 8-8 12-6M18 42h12",
  ring: "M24 18a12 12 0 1 0 .01 0M24 22a8 8 0 1 0 .01 0M20 13l4-6 4 6-4 4z",
  rose: "M24 20c-4 0-6-3-4-6s8-2 8 2-4 6-8 4M24 20c4 2 8 0 8-4.5M24 20c-4 2-8 0-8-4.5M16 15.5c0 7 4 9 8 9s8-2 8-9M24 24.5V42M24 32c-4-2.5-8-.5-8 1.5M24 36c4-2.5 8-.5 8 1.5",
  scales: "M24 7v32M14 39h20M9 14h30M9 14l-5 12h10zM39 14l-5 12h10zM4 26c0 3.5 10 3.5 10 0M34 26c0 3.5 10 3.5 10 0M24 7l-2-2h4z",
  snake: "M8 38c6 0 8-6 14-6s8 6 14 0-2-12-8-12-10-4-8-10 8-4 12-2M38 8l4 2-4 2M36.5 9h.01",
  ship: "M7 32h34l-6 8H13zM24 7v25M24 9l12 17H24M24 12l-9 14h9M24 7l4 1.5-4 1.5",
  spider: "M24 18a4 4 0 1 0 .01 0M24 30a6 6 0 1 0 .01 0M18 28l-8-6-4 2M18 32H8l-4 4M30 28l8-6 4 2M30 32h10l4 4M19 36l-6 6M29 36l6 6M24 4v10",
  square: "M12 12h24v24H12z",
  star: "M24 6l5 12 13 1-10 8.5 4 13.5-12-8-12 8 4-13.5L6 19l13-1z",
  sword: "M24 4v30M17 34h14M24 34v8M21 6.5L24 4l3 2.5M22 42h4",
  tree: "M24 42V25M24 31l-6-4M24 27l6-5M24 6c-10 0-14 8-12 14c-4 4 0 10 6 8c4 2 8 2 12 0c6 2 10-4 6-8c2-6-2-14-12-14z",
  triangle: "M24 8l18 32H6z",
  wheel: "M24 10a14 14 0 1 0 .01 0M24 20a4 4 0 1 0 .01 0M24 10v10M24 28v10M10 24h10M28 24h10M14 14l7 7M27 27l7 7M34 14l-7 7M21 27l-7 7",
  wolf: "M11 7l7 11h12l7-11 1 17c-1 8-7 14-14 16.5C17 38 11 32 10 24zM18.5 25l3.5 1.5M29.5 25L26 26.5M22 35l2 2 2-2M24 30v5",
};
export const SWIRL = "M24 24a2 2 0 1 1 3 1.7a5 5 0 1 1-7.5-4.5a9 9 0 1 1 1 15.5a13 13 0 1 1 13-21";

/* the sketch for a named shape: its KB name in any of the three languages, inside what the reading says or around it */
export function sketchFor(name, names) {
  const s = String(name || "").toLowerCase().trim();
  if (!s) return null;
  let best = null;
  for (const [id, ns] of Object.entries(names || {})) for (const n of ns) {
    const m = String(n).toLowerCase(); if (!m) continue;
    if (s === m) return id;
    if ((s.includes(m) || m.includes(s)) && (!best || m.length > best[1])) best = [id, m.length];
  }
  if (best) return best[0];
  return SKETCH[s] ? s : null;
}

/* Oracle chamber: adaptive quality inside a graphics level, free of the DOM so it can be tested (tests/test_chamber_adapt.py).
   Once the level is chosen (tier.js), the room keeps measuring: windows of WINDOW frames (stalls over 100 ms left out, as in
   tier.js). A window slower than DOWN_MS lowers the render scale (a factor on the level's pixel ratio) by STEP_DOWN, down
   to the level's floor; UP_WINDOWS calm windows in a row (faster than UP_MS) raise it by STEP_UP, up to 1. A change waits
   COOLDOWN_MS after the previous one (resizing the drawing buffer costs a frame). The particle share follows the level
   and the scale. */

export const WINDOW = 30, DOWN_MS = 18.5, UP_MS = 13.5, UP_WINDOWS = 3, STEP_DOWN = .1, STEP_UP = .05, COOLDOWN_MS = 2000;
export const FLOOR = { high: .7, medium: .75 };
const round = (x) => Math.round(x * 100) / 100;

/* state: { scale, calm, last } (last: the time of the last change, ms). Returns the next state (a new object). */
export function adapt(state, avgMs, now, level) {
  const s = { scale: state.scale, calm: state.calm, last: state.last }, floor = FLOOR[level] || .75;
  if (avgMs > DOWN_MS) {
    s.calm = 0;
    if (s.scale > floor && now - s.last >= COOLDOWN_MS) { s.scale = round(Math.max(floor, s.scale - STEP_DOWN)); s.last = now; }
  } else if (avgMs < UP_MS) {
    s.calm += 1;
    if (s.calm >= UP_WINDOWS && s.scale < 1 && now - s.last >= COOLDOWN_MS) { s.scale = round(Math.min(1, s.scale + STEP_UP)); s.calm = 0; s.last = now; }
  } else s.calm = 0;
  return s;
}

/* the share of every particle layer that is drawn: Medium half of High's, and less again when the scale has dropped */
export function particleShare(level, scale) {
  const base = level === "high" ? 1 : .5;
  return base * (scale >= .9 ? 1 : scale >= .8 ? .75 : .55);
}

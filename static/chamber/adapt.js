/* Oracle chamber: adaptive quality inside a graphics level, free of the DOM so it can be tested (tests/test_chamber_adapt.py).
   Once the level is chosen (tier.js), the room keeps measuring: windows of WINDOW frames, judged by their upper quartile
   (QUANT: the frame time three frames in four stay under). A few load hitches (a model arriving, a sheet opening) do
   not move it; a device that misses the display's pace on every other frame (17/34 ms, about 45 fps) does, where the
   median would still read 16.7. A window whose quartile is over DOWN_MS lowers the render scale (a factor on the level's pixel ratio) by
   STEP_DOWN, down to the level's floor; UP_WINDOWS windows in a row at the display's pace (quartile under UP_MS: at 60 Hz
   every frame is 16.7 ms, so "calm" can never mean less than that) raise it by STEP_UP, up to 1. A change waits
   COOLDOWN_MS after the previous one (resizing the drawing buffer costs a frame), and after a step down no step up
   comes for BACKOFF_MS (no seesaw between two scales). The particle share follows the level and the scale. */

export const WINDOW = 30, DOWN_MS = 18.5, UP_MS = 17.2, UP_WINDOWS = 4, STEP_DOWN = .1, STEP_UP = .05, COOLDOWN_MS = 2000, BACKOFF_MS = 12000;
export const FLOOR = { high: .7, medium: .75 };
const round = (x) => Math.round(x * 100) / 100;

/* the q-quantile of a window of frame times (ms), nearest rank */
export const QUANT = .75;
export function quantile(ms, q = QUANT) {
  if (!ms.length) return 0;
  const a = [...ms].sort((x, y) => x - y);
  return a[Math.min(a.length - 1, Math.max(0, Math.ceil(q * a.length) - 1))];
}

/* state: { scale, calm, last, down } (last: the time of the last change, down: of the last step down, ms).
   Returns the next state (a new object). */
export function adapt(state, qMs, now, level) {
  const s = { scale: state.scale, calm: state.calm, last: state.last, down: state.down ?? -1e9 }, floor = FLOOR[level] || .75;
  if (qMs > DOWN_MS) {
    s.calm = 0;
    if (s.scale > floor && now - s.last >= COOLDOWN_MS) { s.scale = round(Math.max(floor, s.scale - STEP_DOWN)); s.last = now; s.down = now; }
  } else if (qMs < UP_MS) {
    s.calm += 1;
    if (s.calm >= UP_WINDOWS && s.scale < 1 && now - s.last >= COOLDOWN_MS && now - s.down >= BACKOFF_MS) { s.scale = round(Math.min(1, s.scale + STEP_UP)); s.calm = 0; s.last = now; }
  } else s.calm = 0;
  return s;
}

/* the share of every particle layer that is drawn: Medium half of High's, and less again when the scale has dropped */
export function particleShare(level, scale) {
  const base = level === "high" ? 1 : .5;
  return base * (scale >= .9 ? 1 : scale >= .8 ? .75 : .55);
}

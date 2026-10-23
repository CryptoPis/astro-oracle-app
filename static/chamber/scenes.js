/* Astro Room (FULL tier): the living paintings. Every station is a painting from the project's art set (scene/*.webp,
   built by scripts/scene_assets.py), and the painting itself is the object: no 3D model stands in front of it (the
   crystal ball's glass is the one living layer kept over its painted ball). One shader brings every painting to life:
   - 2.5D: a depth map per painting (Depth Anything V2 at build time) lets each pixel slide with the phone's tilt or the
     finger, near more than far, a few pixels at most (none with reduced motion);
   - regions (the life atlas, a tiny lossless WebP per plate): the flames flicker and their glow pulses on what they light,
     water ripples and glints, the sky's stars twinkle, smoke drifts, the nebula churns, the gilt glints, velvet sways;
   - particles: dust in the light, embers over the flames, motes in the sky (fewer on Medium); soft rays from the
     strongest flame (High);
   - gestures: a bloom of gold light (the chest opening) and a swirl (the coffee grounds) at a point of the painting;
   - video: a station may have short loops (idle, action, after; WebM VP9 + MP4, muted, inline) drawn over its plate and
     crossfaded in; a painted still of the state after the gesture works the same way. Never on Data Saver or 2G, never
     on LITE; without them the shader's own animation plays.
   The camera of each station is fitted to its painting (the painter's angle, distance and frustum shift), so the dome's
   and the sphere's 3D parts still sit where the painter put them. Plates load when their station comes near (the one in
   view first, then its neighbours), at most three on the GPU. Never blurred: the plate is drawn sharp at the painting's
   own resolution. */

const S0 = 1.06;
const DEPTH = { high: 12, medium: 8 };   // the 2.5D parallax at full tilt, css px (the plate overscans the screen by 6%)   // the plate's height over the screen's at rest: a little room for the breathing and the tilt
/* per station: el = the painter's angle down (degrees), az = round the object from its front (degrees, + = from its
   right), fov = vertical field of view, k = size trim, keep = the 3D parts shown over the painting (the rest of the
   station, its table or stand, is the painting's), fit = the parts whose box sets the size and the anchor (default keep),
   span = "max": the size is the box's longest side (a ball), not its diagonal; setup(st) = once, when painted;
   tick(st, t) = before each draw of the station; near(st) = when its plate is wanted (the station in view or next to it);
   stage = the camera of the station's interactive stage: { el, zoom, off } (the painting stays sharp) */
export const CONF = {
  /* the tarot table: the painted deck is the deck; the stage lays HTML cards over it (stage-tarot.js) */
  tarot: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], stage: { zoom: 1.04, off: .04 }, panelZoom: 1.02, panelOff: .2 },
  /* the painted ball stays: the 3D glass over it is a living layer (its nebula turning, the mist, the rim, the glints) */
  sphere: { el: 6, az: 0, fov: 34, k: 1, span: "max", keep: (st) => [st.ball], stage: { zoom: 1.12, off: .03 },
    setup: (st) => { st.ball.material.uniforms.uOver.value = 1; } },
  /* the window: the painting alone; tonight's real phase is shaded on its moon (the plate's "moon" disc) */
  moon: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1, panelOff: .1, stage: { zoom: 1.04, off: .06 } },
  /* the oracle's candle, the book of dreams, the star-chart scroll: the paintings alone, alive with their light */
  advisor: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1, panelOff: .14 },
  dream: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1.04, panelOff: .2 },
  chart: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1.04, panelOff: .22 },
  /* the aura mirror: the painted frame; in its glass (the plate's "glass") the aura flows and the candles glint */
  aura: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1.02, panelOff: .26 },
  /* the astrolabe: the painted armillary is the object (its gilt glints, the light at its heart pulses) */
  num: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1, panelOff: .16 },
  /* the coffee cup: the painting shows the cup turned over on its saucer; the stage swirls the grounds in the shader (or
     plays the station's swirl clip) round the painted cup */
  coffee: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], stage: { zoom: 1.06, off: .02 }, panelZoom: 1.02, panelOff: .22 },
  /* the star dome: the painting seen straight up; the room's camera keeps looking up (the zodiac wheel of the stage and
     the signs' labels sit over it); the plate stays put on the screen; a few constellations are traced on its sky */
  horo: { el: 0, az: 0, fov: 66, k: 1, fixed: true, keep: () => [],
    lines: [[0.22, 0.30, 0.28, 0.33], [0.28, 0.33, 0.33, 0.33], [0.33, 0.33, 0.38, 0.36], [0.38, 0.36, 0.40, 0.42], [0.40, 0.42, 0.47, 0.41], [0.47, 0.41, 0.46, 0.36], [0.46, 0.36, 0.38, 0.36], [0.62, 0.30, 0.66, 0.35], [0.66, 0.35, 0.70, 0.32], [0.70, 0.32, 0.74, 0.37], [0.74, 0.37, 0.78, 0.33], [0.36, 0.60, 0.40, 0.62], [0.40, 0.62, 0.44, 0.64], [0.33, 0.55, 0.40, 0.62], [0.47, 0.70, 0.44, 0.64], [0.62, 0.56, 0.66, 0.62], [0.66, 0.62, 0.70, 0.68], [0.58, 0.64, 0.66, 0.62], [0.66, 0.62, 0.73, 0.59]] },
  /* the gift chest: the painted chest is the chest; it opens with a bloom of gold light from its seam (or its opening
     clip, or a painted "open" frame crossfaded in), the coins fly to the counter */
  gift: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], stage: { zoom: 1.04, off: .02 }, panelZoom: 1.03, panelOff: .3 },
};

const VS = "varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 1.0, 1.0); }";
const FS = `
uniform sampler2D tMap, tLight, tLife, tVid;
uniform vec4 uRect;     // the plate on the screen, css px: left, top, width, height
uniform vec2 uView;     // the screen, css px
uniform vec2 uTex;      // the plate's texture size, px
uniform vec2 uPar;      // the viewer's tilt or finger, -1..1 (0 with reduced motion)
uniform float uReady, uTime, uFade, uLife, uFl, uDetail;   // uFl: the candles' flicker now (-1..1); uDetail: 1 High, 0 Medium
uniform float uHasLife, uDepth, uVid, uMot;   // a life atlas is in; the parallax (css px at full tilt); the video's share; the particles' density
uniform vec4 uMoon;     // a painted moon: centre (plate UV), radius (of the plate's height), on (1)
uniform vec3 uSun;      // tonight's sun round the moon (x: right, z: towards us)
uniform vec4 uGa, uGb;  // a painted glass: corners TL, TR (uGa) and BR, BL (uGb), plate UV; uGlass = on
uniform float uGlass;
uniform vec4 uSeg[24];  // constellation lines on a painted sky (plate UV), uSegN of them
uniform float uSegN;
uniform vec3 uRays;     // the strongest light (plate UV) and the rays' strength
uniform vec4 uAct;      // a gesture on the painting: centre (plate UV), radius (of the plate's height), bloom 0..1
uniform float uSwirl;   // the swirl's turn there (radians), the coffee grounds
varying vec2 vUv;
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }   // no trigonometry: cheap on old GPUs
float vnoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }
/* where a point lies in a four-cornered glass: (s, t) 0..1 across and down (inverse bilinear, after I. Quilez) */
vec2 inQuad(vec2 p, vec2 a, vec2 b, vec2 c, vec2 d) {
  vec2 e = b - a, f = d - a, g = a - b + c - d, h = p - a;
  float k2 = g.x * f.y - g.y * f.x, k1 = e.x * f.y - e.y * f.x + h.x * g.y - h.y * g.x, k0 = h.x * e.y - h.y * e.x;
  float t = abs(k2) < 1e-5 ? -k0 / k1 : (-k1 - sqrt(max(k1 * k1 - 4.0 * k0 * k2, 0.0))) / (2.0 * k2);
  if (abs(k2) >= 1e-5 && (t < 0.0 || t > 1.0)) t = (-k1 + sqrt(max(k1 * k1 - 4.0 * k0 * k2, 0.0))) / (2.0 * k2);
  float s = abs(e.x + g.x * t) > abs(e.y + g.y * t) ? (h.x - f.x * t) / (e.x + g.x * t) : (h.y - f.y * t) / (e.y + g.y * t);
  return vec2(s, t);
}
/* the life atlas: three tiles side by side (scripts/scene_assets.py), kept half a texel inside each tile */
vec3 life(vec2 uv, float k) { vec2 q = clamp(uv, vec2(0.004, 0.002), vec2(0.996, 0.998)); return texture2D(tLife, vec2((q.x + k) / 3.0, q.y)).rgb; }
/* motes: dust (slow, glinting in the light), embers (fast, rising from the flames), star motes (in the sky) */
vec3 motes(vec2 p, float cell, float speed, float share, float size, float par, float seed) {
  vec2 q = (p + uPar * par) / cell + vec2(0.0, uTime * speed);
  vec2 id = floor(q), f = fract(q) - 0.5;
  float h = hash(id + seed);
  if (h < 1.0 - share) return vec3(0.0);
  vec2 o = (vec2(hash(id + 3.1 + seed), hash(id + 7.7 + seed)) - 0.5) * 0.6 + 0.18 * vec2(sin(uTime * 0.7 + h * 40.0), cos(uTime * 0.5 + h * 30.0));
  float d = length(f - o), tw = 0.55 + 0.45 * sin(uTime * (1.3 + h * 2.0) + h * 60.0);
  return vec3(1.0, 0.8, 0.52) * smoothstep(size, 0.0, d) * tw;
}
void main() {
  vec2 p = vec2(vUv.x, 1.0 - vUv.y) * uView;          // css px, y down
  vec2 uv = (p - uRect.xy) / uRect.zw;                 // the plate, y down (the texture is not flipped)
  vec2 cu = clamp(uv, 0.0, 1.0);
  float on = uLife * uHasLife;
  vec3 A = vec3(0.0), Bm = vec3(0.0), Cm = vec3(0.0);
  if (uHasLife > 0.5) {
    /* 2.5D: every pixel slides with its depth against the viewer's tilt (near more, far less, the middle stays) */
    float d = life(cu, 0.0).r;
    /* where the depth jumps (an object's outline), the slide fades out: neighbouring pixels never part, nothing tears */
    vec2 dt = vec2(3.0 / 162.0, 3.0 / 270.0);
    float edge = 2.0 * (abs(life(cu + vec2(dt.x, 0.0), 0.0).r - d) + abs(life(cu + vec2(0.0, dt.y), 0.0).r - d));   // two taps: cheap
    cu = clamp(cu + (d - 0.5) * (1.0 - smoothstep(0.03, 0.12, edge)) * uDepth * vec2(uPar.x, -uPar.y) / uRect.zw, 0.0, 1.0);
    A = life(cu, 0.0); Bm = life(cu, 1.0); Cm = life(cu, 2.0);
    if (on > 0.0) {
      /* velvet sways, water ripples, the nebula churns in its glass: tiny moves of the painting's own pixels */
      cu.x += Cm.g * 0.0016 * sin(cu.y * 16.0 + uTime * 0.7) * on;
      cu += Bm.r * vec2(0.0022 * sin(cu.y * 140.0 + uTime * 1.7 + sin(cu.x * 30.0 + uTime) * 1.5), 0.0007 * sin(cu.x * 90.0 - uTime * 1.3)) * on;
      vec2 nq = cu * 7.0;
      cu += Cm.r * (vec2(vnoise(nq + vec2(uTime * 0.11, 0.0)), vnoise(nq + vec2(4.0, -uTime * 0.09))) - 0.5) * 0.012 * on;
    }
  }
  if (uLife > 0.0) {   // the flames tremble: a heat shimmer where the candlelight is strongest (the light map's core)
    float Lc = texture2D(tLight, cu).r; Lc = Lc * Lc * Lc;
    cu.x += Lc * uLife * 0.0028 * sin(p.y * 0.11 - uTime * 7.3 + p.x * 0.03) * (0.6 + 0.4 * sin(uTime * 2.3));
    cu.y += Lc * uLife * 0.0012 * sin(p.x * 0.07 + uTime * 5.1);
  }
  vec3 night = mix(vec3(0.07, 0.045, 0.11), vec3(0.03, 0.02, 0.05), vUv.y);
  vec3 col = texture2D(tMap, cu).rgb;
  if (uSwirl != 0.0) {   // the gesture's swirl: the dark grounds round its centre stream and turn; the bright porcelain keeps its shape
    vec2 a = vec2(uRect.z / uRect.w, 1.0), q = (cu - uAct.xy) * a; float r = length(q) / uAct.z;
    if (r < 1.0) { float k = uSwirl * (1.0 - r) * (1.0 - r), c = cos(k), s = sin(k);
      vec3 sw = texture2D(tMap, uAct.xy + vec2(c * q.x - s * q.y, s * q.x + c * q.y) / a).rgb;
      col = mix(col, sw, 1.0 - smoothstep(0.2, 0.45, dot(col, vec3(0.3, 0.59, 0.11)))); }
  }
  if (uVid > 0.0) col = mix(col, texture2D(tVid, cu).rgb, uVid);   // a video or a painted frame of this plate, crossfaded
  float still = 1.0 - uVid * 0.75;   // a video carries its own motion: the painting's life steps back under it
  if (uMoon.w > 0.5) {   // the phase: only the moon's own pixels (bright, colourless) darken; the window's bars stay
    vec2 d = (cu - uMoon.xy) * vec2(uRect.z / uRect.w, 1.0) / uMoon.z; float r2 = dot(d, d);
    if (r2 < 1.0) { vec3 n = vec3(d.x, -d.y, sqrt(1.0 - r2)); float lit = smoothstep(-0.05, 0.09, dot(n, uSun));
      float lum = dot(col, vec3(0.3, 0.59, 0.11)), sat = max(col.r, max(col.g, col.b)) - min(col.r, min(col.g, col.b));
      float mo = smoothstep(0.18, 0.42, lum) * (1.0 - smoothstep(0.16, 0.34, sat)) * (1.0 - smoothstep(0.9, 1.0, r2));
      col = mix(col, col * vec3(0.06, 0.065, 0.09), (1.0 - lit) * mo); }
  }
  if (uGlass > 0.5) {   // the mirror: an aura flowing in the glass, the room's candles glinting in it as you move
    vec2 q = inQuad(cu, uGa.xy, uGa.zw, uGb.xy, uGb.zw);
    float edge = min(min(q.x, 1.0 - q.x), min(q.y, 1.0 - q.y)), gm = smoothstep(0.0, 0.06, edge);
    if (gm > 0.0) {
      vec2 w = vec2(q.x * 2.2, q.y * 3.4 - uTime * 0.045);
      float n1 = vnoise(w + vec2(vnoise(w * 1.7 + uTime * 0.06), vnoise(w * 1.3 - uTime * 0.05)) * 1.6);
      float band = smoothstep(0.35, 0.75, n1) * (0.55 + 0.45 * sin(q.y * 9.0 - uTime * 0.6 + n1 * 4.0));
      vec3 aura = mix(vec3(0.45, 0.25, 0.95), vec3(0.2, 0.85, 0.8), smoothstep(0.3, 0.8, vnoise(w * 0.8 + 3.0))) + vec3(0.9, 0.6, 0.3) * smoothstep(0.75, 0.95, n1) * 0.6;
      col = 1.0 - (1.0 - col) * (1.0 - aura * band * 0.42 * gm * uLife);   // screen: light added, never flattened
      vec2 rp = vec2(q.x - uPar.x * 0.04, q.y - uPar.y * 0.03);           // the reflections move against the glass
      vec3 g = motes(rp * vec2(300.0, 600.0), 46.0, 0.02, 0.22, 0.16, 0.0, 41.0);
      col += g * 0.55 * gm * uLife * smoothstep(0.35, 1.0, q.y);
    }
  }
  if (uSegN > 0.0) {   // the constellations: thin gold lines, a light running along them, the stars twinkling
    vec2 a = vec2(uRect.z / uRect.w, 1.0); float g = 0.0, st = 0.0;
    for (int i = 0; i < 24; i++) { if (float(i) >= uSegN) break; vec4 sg = uSeg[i];
      vec2 pa = (cu - sg.xy) * a, ba = (sg.zw - sg.xy) * a; float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0), d = length(pa - ba * h);
      float run = 0.5 + 0.5 * sin(uTime * 0.7 - float(i) * 0.8 + h * 3.0);
      g += smoothstep(0.0022, 0.0, d) * (0.25 + 0.45 * run) + smoothstep(0.01, 0.0, d) * 0.06;
      st += smoothstep(0.0055, 0.0, length(pa)) * (0.7 + 0.3 * sin(uTime * 2.1 + float(i) * 1.7)) + smoothstep(0.0055, 0.0, length(pa - ba)); }
    col += vec3(0.95, 0.78, 0.45) * g * 0.55 * uReady + vec3(1.0, 0.94, 0.82) * min(st, 1.0) * 0.8 * uReady;
  }
  vec3 base = col;   // the painting as painted (with its moon phase, mirror and constellations): the exposure's baseline
  /* the gilt: from the life atlas (or, without one, found from the colour) */
  float lg = dot(col, vec3(0.3, 0.59, 0.11)), sg = max(col.r, max(col.g, col.b)) - min(col.r, min(col.g, col.b));
  float goldm = uHasLife > 0.5 ? A.b * uLife : smoothstep(0.24, 0.55, lg) * smoothstep(0.16, 0.38, sg) * step(col.b * 1.3, col.g) * step(col.g, col.r * 1.05) * uLife;
  float L = texture2D(tLight, cu).r;
  float inside = smoothstep(0.0, 0.02, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)) + 0.01);
  col = mix(night, col, inside * uReady);
  if (uLife > 0.0) {
    /* the candles: two slow waves and a quick tremble, stronger where their light falls; the flames themselves pulse */
    float fl = uFl;
    col *= 1.0 + L * (0.03 + 0.05 * fl) * uLife;
    col += vec3(1.0, 0.62, 0.3) * L * L * 0.02 * (1.0 + fl) * uLife * (1.0 - smoothstep(0.35, 0.75, dot(base, vec3(0.3, 0.59, 0.11))));
    col *= 1.0 + A.g * 0.07 * fl * on * still;   // the flames breathe (brighter and dimmer), they never wash out
    /* fog low in the room, drifting; smoke where the painting has it, rising slowly */
    float fogY = smoothstep(0.55, 1.0, 1.0 - vUv.y);
    if (fogY > 0.0) { float fn = vnoise(p * 0.006 + vec2(uTime * 0.03, uTime * 0.01)) * (0.6 + 0.4 * (1.0 - uDetail)) + uDetail * vnoise(p * 0.015 - vec2(uTime * 0.05, 0.0)) * 0.4;
      col = mix(col, vec3(0.2, 0.14, 0.3), fogY * fn * 0.22 * uLife); }
    if (Bm.b > 0.01) { float sn = vnoise(p * 0.012 + vec2(uTime * 0.04, uTime * 0.09)) * vnoise(p * 0.03 - vec2(0.0, uTime * 0.14));
      col += vec3(0.62, 0.56, 0.72) * Bm.b * sn * 0.3 * on * still; }
    /* the stars twinkle, each at its own pace: the phase is a smooth noise of the painting's own place (no screen cells,
       so no blocks), and only the small bright points of the sky carry it (never the moon, the bars, the ring) */
    if (Bm.g > 0.01) { float ph = vnoise(cu * uTex / 7.0) * 6.2832, sp = 1.4 + vnoise(cu * uTex / 11.0 + 9.0) * 2.0;
      col *= 1.0 + Bm.g * 0.35 * sin(uTime * sp + ph) * on; }
    /* the water: a moving glint on its bright ripples (the moon's, the candles') */
    if (Bm.r > 0.01) { float lum = dot(col, vec3(0.3, 0.59, 0.11)), gl = pow(max(0.0, sin(p.x * 0.09 + sin(p.y * 0.21 + uTime * 1.3) * 2.0 - uTime * 0.8)), 24.0);
      col += vec3(0.9, 0.92, 1.0) * Bm.r * gl * smoothstep(0.2, 0.6, lum) * 0.55 * on * still; }
    /* the nebula: its colours breathe */
    if (Cm.r > 0.01) col *= 1.0 + Cm.r * 0.12 * sin(uTime * 0.6 + cu.y * 6.0) * on;
    /* particles: dust glinting in the light, embers rising from the flames, motes in the sky; fewer on Medium */
    vec3 m = motes(p, 38.0, 0.035, 0.12 * uMot, 0.07, 6.0, 0.0) * (0.12 + L * 0.9);
    if (uDetail > 0.5) m += motes(p, 22.0, 0.06, 0.08 * uMot, 0.09, 14.0, 9.0) * (0.06 + L * 0.5);
    m += motes(p, 30.0, 0.55, 0.1 * uMot, 0.06, 3.0, 21.0) * smoothstep(0.35, 0.8, L) * 1.6;
    if (Cm.b > 0.01) m += motes(p, 26.0, 0.012, 0.1 * uMot, 0.05, 2.0, 33.0) * Cm.b * vec3(0.8, 0.9, 1.25) * 0.9;
    col += m * uReady * uLife * still;
    /* the light's rays: soft shafts from the strongest flame, turning very slowly (High) */
    if (uRays.z > 0.0 && uDetail > 0.5) { vec2 rp = (p - (uRect.xy + uRays.xy * uRect.zw)) / uRect.w; float rd = length(rp), ang = atan(rp.y, rp.x);
      float sh = vnoise(vec2(ang * 9.0, uTime * 0.05)) * vnoise(vec2(ang * 23.0 + 5.0, -uTime * 0.03));
      col += vec3(1.0, 0.78, 0.45) * smoothstep(0.25, 0.75, sh) * exp(-rd * 2.6) * smoothstep(0.02, 0.12, rd) * uRays.z * 0.07 * uLife * uReady; }
  }
  if (goldm > 0.0) {
    float sweep = smoothstep(0.07, 0.0, abs(fract((p.x * 0.55 + p.y) / (uView.y * 1.6) - uTime * 0.03) - 0.5));
    vec2 gc = floor(p / 9.0); float hs = hash(gc + 91.0);
    float tw = hs > 0.982 ? pow(max(0.0, sin(uTime * (0.8 + hs * 2.5) + hs * 50.0)), 18.0) * smoothstep(0.5, 0.0, length(fract(p / 9.0) - 0.5)) : 0.0;
    col += vec3(1.0, 0.86, 0.56) * goldm * (sweep * 0.1 + tw * 0.45) * uReady * still;
  }
  /* the ceiling: everything the painting's life added stays within ~12 % of the painted light (bright pages and wax stay
     as painted, never washed out), with a little more room in the dark for the dust and the embers */
  if (uLife > 0.0) { float lb = dot(base, vec3(0.3, 0.59, 0.11)); col = min(col, base * 1.12 + vec3(0.07, 0.06, 0.05) * (1.0 - smoothstep(0.12, 0.55, lb))); }
  if (uAct.w > 0.0) {   // the gesture's bloom: gold light swelling from its centre, a few rays in it
    vec2 q = (cu - uAct.xy) * vec2(uRect.z / uRect.w, 1.0); float r = length(q) / uAct.z, ang = atan(q.y, q.x);
    float ray = 0.6 + 0.4 * smoothstep(0.3, 0.9, vnoise(vec2(ang * 7.0, uTime * 0.4)));
    col += vec3(1.0, 0.8, 0.45) * uAct.w * (exp(-r * r * 2.2) * 0.75 + exp(-r * 1.4) * ray * 0.35) * (1.0 - 0.6 * smoothstep(0.4, 0.85, dot(base, vec3(0.3, 0.59, 0.11))));
    col = min(col, vec3(1.0));
  }
  /* a soft vignette: the painting's edges sink into the room's night */
  vec2 v = (vUv - 0.5) * vec2(1.1, 0.9); col *= 1.0 - 0.34 * dot(v, v) * 2.0;
  gl_FragColor = vec4(col * uFade, 1.0);
}`;

export async function createScenes({ THREE, renderer, room, B, V, level, STATIONS, first }) {
  const base = new URL("./scene/", import.meta.url), url = (p) => new URL(`${p}?v=${V}`, base).href;
  let manifest;
  try { manifest = await (await fetch(url("scenes.json"))).json(); } catch (e) { console.warn("scenes manifest", e); return null; }
  const plates = manifest.plates || {};
  const ids = Object.keys(CONF).filter((id) => plates[id] && room.stations.get(id));
  if (!ids.length) return null;
  for (const id of ids) if (CONF[id].setup) CONF[id].setup(room.stations.get(id), { THREE, room, level, V });
  /* the first station's plate is asked for now, while the room compiles, not at the first drawn frame */
  setTimeout(() => { if (first) facing(first); });

  /* ── the plate pass: its own scene and camera, drawn before the room's ── */
  const blank = new THREE.DataTexture(new Uint8Array([18, 12, 28, 255]), 1, 1); blank.needsUpdate = true;
  const U = {
    tMap: { value: blank }, tLight: { value: blank }, uRect: { value: new THREE.Vector4(0, 0, 1, 1) }, uView: { value: new THREE.Vector2(1, 1) },
    uTex: { value: new THREE.Vector2(1, 1) }, uPar: { value: new THREE.Vector2() }, uReady: { value: 0 }, uTime: { value: 0 },
    uFade: { value: 1 }, uFl: { value: 0 }, uDetail: { value: level === "high" ? 1 : 0 }, uLife: { value: B.reduced ? 0 : 1 }, uMoon: { value: new THREE.Vector4() }, uSun: { value: new THREE.Vector3() },
    tLife: { value: blank }, uHasLife: { value: 0 }, uDepth: { value: DEPTH[level] || DEPTH.medium }, uMot: { value: level === "high" ? 1 : .6 },
    tVid: { value: blank }, uVid: { value: 0 }, uRays: { value: new THREE.Vector3() }, uAct: { value: new THREE.Vector4(.5, .5, .2, 0) }, uSwirl: { value: 0 },
    uGa: { value: new THREE.Vector4() }, uGb: { value: new THREE.Vector4() }, uGlass: { value: 0 }, uSeg: { value: Array.from({ length: 24 }, () => new THREE.Vector4()) }, uSegN: { value: 0 },
  };
  try { const m = B.moonNow(), a = (m.age_days || 0) / 29.53 * Math.PI * 2; U.uSun.value.set(Math.sin(a), 0, -Math.cos(a)); } catch {}
  const mat = new THREE.ShaderMaterial({ uniforms: U, vertexShader: VS, fragmentShader: FS, depthTest: false, depthWrite: false });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat); quad.frustumCulled = false;
  const bg = new THREE.Scene(); bg.add(quad);
  const bgCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

  /* ── textures: fetched and decoded off the main thread, three at most on the GPU ── */
  const cache = new Map();   // id -> { tex, light, ready, shown (0..1 fade-in), used }
  let size = level === "high" ? "high" : "medium";   // the plates loaded from now on (a level change keeps those already in)
  function want(id) {
    if (!plates[id]) return null;
    if (CONF[id] && CONF[id].near) CONF[id].near(room.stations.get(id), { THREE, room, level, V });
    let c = cache.get(id); if (c) { c.used = performance.now(); return c; }
    c = { tex: null, light: null, ready: false, shown: 0, used: performance.now() }; cache.set(id, c);
    const f = plates[id].files[size];
    const lightImg = new Image(); lightImg.src = plates[id].light;
    const lifeP = plates[id].life ? fetch(url(plates[id].life.path)).then((r) => r.ok ? r.blob() : null).then((b) => b && createImageBitmap(b, { premultiplyAlpha: "none", colorSpaceConversion: "none" })).catch(() => null) : null;
    c.loading = (async () => {
      const res = await fetch(url(f.path)); if (!res.ok) throw new Error(`${f.path} ${res.status}`);
      const bmp = await createImageBitmap(await res.blob(), { premultiplyAlpha: "none", colorSpaceConversion: "none" });
      await lightImg.decode().catch(() => {});
      const tex = new THREE.Texture(bmp); tex.flipY = false; tex.colorSpace = THREE.NoColorSpace;
      tex.generateMipmaps = true; tex.minFilter = THREE.LinearMipmapLinearFilter; tex.magFilter = THREE.LinearFilter; tex.needsUpdate = true;
      const light = new THREE.Texture(lightImg); light.flipY = false; light.colorSpace = THREE.NoColorSpace; light.needsUpdate = true;
      const lifeBmp = lifeP && await lifeP;
      if (lifeBmp) { const lt = new THREE.Texture(lifeBmp); lt.flipY = false; lt.colorSpace = THREE.NoColorSpace; lt.generateMipmaps = false;
        lt.minFilter = lt.magFilter = THREE.LinearFilter; lt.needsUpdate = true; renderer.initTexture(lt); c.life = lt; }
      renderer.initTexture(tex); renderer.initTexture(light);
      c.tex = tex; c.light = light; c.w = f.w; c.h = f.h; c.ready = true; c.at = performance.now();
      trim();
    })().catch((e) => { console.warn("scene plate", id, e); c.failed = true; });
    return c;
  }
  function trim() {
    const keep = new Set(near(cur, 1));
    const live = [...cache.entries()].filter(([, c]) => c.ready).sort((a, b) => b[1].used - a[1].used);
    for (const [id, c] of live.slice(3)) if (!keep.has(id)) { c.tex.dispose(); c.light.dispose(); if (c.tex.image && c.tex.image.close) c.tex.image.close();
      if (c.life) { c.life.dispose(); if (c.life.image && c.life.image.close) c.life.image.close(); } cache.delete(id); }
  }
  const slotOf = (id) => STATIONS.find((s) => s.id === id).slot;
  const near = (id, r) => { if (!id) return []; const out = [id]; for (let d = 1; d <= r; d++) for (const s of [-d, d]) { const n = STATIONS[((slotOf(id) + s) % 10 + 10) % 10].id; if (plates[n] && CONF[n]) out.push(n); } return out; };
  let cur = null, booted = false;
  let idleT = 0;
  function facing(id) {   // the station in view changed: its plate first, then its neighbours'
    if (id === cur) return; cur = id; const c = want(id);
    /* its idle loop (High only) once the view has rested on it; the one before goes back to its painting */
    clearTimeout(idleT); if (media.cur && media.cur.id !== id) rest();
    const v = plates[id] && plates[id].video;
    if (v && v.idle && size === "high") idleT = setTimeout(() => { if (cur === id && !(media.cur && media.cur.id === id)) clip(id, "idle"); }, 1500);
    const wait = first === id && !booted ? 1500 : 0;   // at the start the neighbours wait for the first paint
    const next = () => setTimeout(() => { if (cur === id) near(id, 1).slice(1).forEach(want); }, wait);
    if (c && c.loading) c.loading.then(next); else next();
    booted = true;
  }

  /* ── the 3D parts shown over a painting and the camera fitted to it ── */
  const _b = new THREE.Box3(), _m = new THREE.Matrix4(), _v = new THREE.Vector3(), _q = new THREE.Quaternion();
  const fits = new Map();   // id -> { key, T (world), s (size), dir (unit, world: object -> camera) }
  function fitOf(id) {
    const st = room.stations.get(id), cf = CONF[id], parts = (cf.fit || cf.keep)(st).filter(Boolean);
    const key = parts.map((o) => o.uuid).join();
    let f = fits.get(id); if (f && f.key === key) return f;
    st.grp.updateMatrixWorld(true); const inv = _m.copy(st.grp.matrixWorld).invert(); const box = new THREE.Box3();
    for (const p of parts) p.traverse((o) => { if (!o.isMesh || !o.geometry) return; if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
      _b.copy(o.geometry.boundingBox).applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld)); box.union(_b); });
    if (box.isEmpty()) box.setFromCenterAndSize(st.grp.worldToLocal(st.center.clone()), new THREE.Vector3(.3, .3, .3));
    const el = cf.el * Math.PI / 180, az = cf.az * Math.PI / 180;
    st.grp.getWorldQuaternion(_q);
    const dir = new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).applyQuaternion(_q).normalize();
    const sz = box.getSize(_v);
    f = { key, T: st.grp.localToWorld(box.getCenter(new THREE.Vector3())), s: cf.span === "max" ? Math.max(sz.x, sz.y, sz.z) : sz.length(), dir, q: _q.clone() };
    fits.set(id, f); return f;
  }
  /* the painted placement on a W x H screen: the plate's rect and where the object's point lands */
  function placement(id, W, H) {
    const P = plates[id], aspect = P.files.medium.w / P.files.medium.h, s0 = Math.max(S0, W / (aspect * H) * 1.02);
    const ph = H * s0, pw = ph * aspect;
    const x = Math.min(0, Math.max(W - pw, W / 2 - P.anchor[0] * pw)), y = (H - ph) / 2;
    return { s0, pw, ph, sx: x + P.anchor[0] * pw, sy: y + P.anchor[1] * ph };
  }
  /* the station's camera at rest: { pos, look, fov, ox, oy (the frustum shift, px), D } */
  function pose(id, W, H, zoom = 1, el = null) {
    const cf = CONF[id], f = fitOf(id), pl = placement(id, W, H), fov = cf.fov;
    const D = f.s * cf.k / (2 * Math.tan(fov * Math.PI / 360) * plates[id].size * pl.s0);
    let dir = f.dir;
    if (el != null) { const a = cf.az * Math.PI / 180, e = el * Math.PI / 180; dir = new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).applyQuaternion(f.q).normalize(); }
    return { pos: f.T.clone().addScaledVector(dir, D / zoom), look: f.T.clone(), fov, ox: W / 2 - pl.sx, oy: H / 2 - pl.sy, D };
  }

  /* ── hide what the painting already shows, for one draw, and put it back ── */
  const hidden = [];
  function isolate(id, scene, extra) {
    const st = room.stations.get(id), keep = new Set();
    for (const k of (CONF[id].keep(st) || []).filter(Boolean)) k.traverse((o) => keep.add(o));
    for (const r of [st.grp, scene]) r.traverse((o) => { if (o.userData.stageOwned) o.traverse((x) => keep.add(x)); });   // a stage's own things, wherever they hang
    for (const k of extra || []) k.traverse((o) => keep.add(o));
    scene.traverse((o) => {
      if (!(o.isMesh || o.isPoints || o.isLine || o.isSprite) || !o.visible) return;   // lights stay: their count is part of every shader
      if (keep.has(o)) return;
      o.visible = false; hidden.push(o);
    });
  }
  function restore() { for (const o of hidden) o.visible = true; hidden.length = 0; }
  /* is anything of the 3D scene left to draw over the painting? (most paintings: nothing, the pass is skipped) */
  function shows(id, scene, extra) {
    if ((CONF[id].keep(room.stations.get(id)) || []).filter(Boolean).length || (extra && extra.some((o) => o && o.visible && !(o.material && o.material.opacity < .002)))) return true;
    let any = false; scene.traverse((o) => { if (!any && o.visible && (o.isMesh || o.isPoints || o.isSprite) && o.userData.stageOwned) any = true; }); return any;
  }

  /* ── gestures on a painting: a bloom of light and a swirl at a point (plate UV, radius a share of its height) ── */
  const acts = new Map();   // id -> { x, y, r, bloom, bloomT, swirl }
  function act(id, o) { const g = acts.get(id) || { x: plates[id].anchor[0], y: plates[id].anchor[1], r: plates[id].size * .6, bloom: 0, bloomT: 0, swirl: 0 };
    Object.assign(g, o); acts.set(id, g); }
  const lastT = new Map();  // id -> the time of its last draw (the gesture's and the media's easing)
  const rects = new Map();  // id -> the plate's last rect on the screen (css px): overlays (the tarot cards) sit on the painting

  /* ── media: a station's video loops, or a painted still of the state after its gesture, over its plate ── */
  const media = { cur: null };
  let netOK = null;   // Data Saver or 2G: never a video (budget.js decides, the same rule as every other download)
  async function videoAllowed() {
    if (B.reduced) return false;
    if (netOK == null) { try { const BG = await import(new URL(`./budget.js?v=${V}`, import.meta.url).href); netOK = BG.connection(navigator.connection) !== "save"; } catch { netOK = false; } }
    return netOK;
  }
  function dropMedia() {
    const m = media.cur; media.cur = null; if (!m) return;
    if (m.el) { try { m.el.pause(); m.el.removeAttribute("src"); m.el.replaceChildren(); m.el.load(); } catch {} }   // frees the decoder and its frames
    if (m.tex) m.tex.dispose(); if (m.bmp && m.bmp.close) m.bmp.close();
  }
  /* play one state of a station's video: "idle" and "after" loop, "action" plays once (the promise resolves when it ends,
     true; false at once when there is none, so the stage plays the shader's own animation instead) */
  async function clip(id, state) {
    const v = plates[id] && plates[id].video, s = v && v[state];
    if (!s || (state === "idle" && size !== "high") || !(await videoAllowed())) return false;   // idle loops: High only
    const old = media.cur && media.cur.id === id ? media.cur : null;
    const el = document.createElement("video"); el.muted = true; el.defaultMuted = true; el.playsInline = true; el.setAttribute("playsinline", ""); el.setAttribute("muted", "");
    el.preload = "auto"; el.loop = state !== "action"; el.crossOrigin = "anonymous";
    for (const [k, type] of [["webm", 'video/webm; codecs="vp9"'], ["mp4", "video/mp4"]]) if (s[k]) { const src = document.createElement("source"); src.src = new URL(`../video/${s[k]}?v=${V}`, base).href; src.type = type; el.append(src); }
    const tex = new THREE.VideoTexture(el); tex.flipY = false; tex.colorSpace = THREE.NoColorSpace; tex.generateMipmaps = false; tex.minFilter = tex.magFilter = THREE.LinearFilter;
    const m = { id, state, el, tex, mix: old ? old.mix : 0, want: true, ready: false };
    const ok = await new Promise((res) => { el.addEventListener("playing", () => res(true), { once: true }); el.addEventListener("error", () => res(false), { once: true });
      setTimeout(() => res(false), 6000); el.play().catch(() => res(false)); });
    if (!ok) { tex.dispose(); el.removeAttribute("src"); el.replaceChildren(); el.load(); return false; }
    if (old) { old.want = false; if (old.el) old.el.pause(); if (old.tex) old.tex.dispose(); }   // the new one takes the slot at the old one's share
    if (media.cur && media.cur !== old) dropMedia();
    m.ready = true; media.cur = m;
    if (state !== "action") return true;
    await new Promise((res) => { el.addEventListener("ended", res, { once: true }); setTimeout(res, (el.duration || 6) * 1000 + 500); });
    return true;
  }
  /* the painted frame of the state after the gesture (the chest open), crossfaded in; false when the station has none */
  async function showStill(id) {
    const s = plates[id] && plates[id].video && plates[id].video.still; if (!s) return false;
    try { const r = await fetch(new URL(`../video/${s.path}?v=${V}`, base).href); if (!r.ok) return false;
      const bmp = await createImageBitmap(await r.blob(), { premultiplyAlpha: "none", colorSpaceConversion: "none" });
      const tex = new THREE.Texture(bmp); tex.flipY = false; tex.colorSpace = THREE.NoColorSpace; tex.needsUpdate = true; renderer.initTexture(tex);
      dropMedia(); media.cur = { id, state: "still", tex, bmp, mix: 0, want: true, ready: true }; return true; } catch { return false; }
  }
  /* back to the painting: the media fades out, then is released */
  function rest(id) { const m = media.cur; if (!m || (id && m.id !== id)) return; m.want = false; if (m.el) m.el.pause(); setTimeout(() => { if (media.cur === m && !m.want) dropMedia(); }, 700); }

  /* ── one painted panel: the plate, then the station's own 3D parts; the camera is already aimed ── */
  const _p = new THREE.Vector3();
  function draw(id, scene, camera, W, H, opts) {
    const c = want(id), P = plates[id], f = fitOf(id), pl = placement(id, W, H);
    const D = pose(id, W, H).D, d = Math.max(.05, camera.position.distanceTo(f.T)), zoom = Math.min(D / d, 1.4);   // the plate grows with the glide in, a little
    _p.copy(f.T).project(camera);
    let px = (_p.x + 1) / 2 * W, py = (1 - _p.y) / 2 * H, ph = pl.ph * zoom, pw = pl.pw * zoom;
    if (CONF[id].fixed) { const z = opts.fixedZoom || 1; px = pl.sx + (opts.sx || 0); py = pl.sy + (opts.sy || 0); ph = pl.ph * z; pw = pl.pw * z; }
    U.uRect.value.set(px - P.anchor[0] * pw, py - P.anchor[1] * ph, pw, ph);
    { const r = rects.get(id) || {}; r.x = U.uRect.value.x; r.y = U.uRect.value.y; r.w = pw; r.h = ph; rects.set(id, r); }
    U.uView.value.set(W, H);
    if (c && c.ready) { U.tMap.value = c.tex; U.tLight.value = c.light; U.uTex.value.set(c.w, c.h); c.shown = Math.min(1, (performance.now() - c.at) / 450); c.used = performance.now(); }
    else { U.tMap.value = blank; U.tLight.value = blank; U.uTex.value.set(1, 1); }
    U.tLife.value = c && c.life ? c.life : blank; U.uHasLife.value = c && c.life ? 1 : 0;
    if (P.rays) U.uRays.value.set(P.rays[0], P.rays[1], 1); else U.uRays.value.set(0, 0, 0);
    const dt = Math.min(.1, Math.max(0, opts.time - (lastT.get(id) ?? opts.time))); lastT.set(id, opts.time);
    const g = acts.get(id); if (g) { g.bloom += (g.bloomT - g.bloom) * Math.min(1, dt * 2.4); U.uAct.value.set(g.x, g.y, g.r, g.bloom); U.uSwirl.value = g.swirl; }
    else { U.uAct.value.w = 0; U.uSwirl.value = 0; }
    const m = media.cur && media.cur.id === id ? media.cur : null;
    if (m && m.tex && m.ready) { m.mix += ((m.want ? 1 : 0) - m.mix) * Math.min(1, dt * 3.5); U.tVid.value = m.tex; U.uVid.value = m.mix; }
    else { U.tVid.value = blank; U.uVid.value = 0; }
    U.uReady.value = c && c.ready ? c.shown * c.shown * (3 - 2 * c.shown) : 0;
    if (P.moon) U.uMoon.value.set(P.moon[0], P.moon[1], P.moon[2], 1); else U.uMoon.value.set(0, 0, 1, 0);
    const ln = CONF[id].lines || []; ln.forEach((l, i) => U.uSeg.value[i].set(l[0], l[1], l[2], l[3])); U.uSegN.value = ln.length;
    if (P.glass) { const g = P.glass; U.uGa.value.set(g[0][0], g[0][1], g[1][0], g[1][1]); U.uGb.value.set(g[2][0], g[2][1], g[3][0], g[3][1]); U.uGlass.value = 1; } else U.uGlass.value = 0;
    { const t = opts.time; U.uFl.value = .55 * Math.sin(t * 2.1) + .3 * Math.sin(t * 5.3 + 1.7) + .12 * Math.sin(t * 13.7 + Math.sin(t * 3.1) * 2); }
    U.uTime.value = opts.time; U.uPar.value.copy(opts.par || _zero); U.uFade.value = 1;
    if (CONF[id].tick) CONF[id].tick(room.stations.get(id), opts.time);
    renderer.render(bg, bgCam);
    const bgc = scene.background; scene.background = null;
    isolate(id, scene, opts.keep); try { if (shows(id, scene, opts.keep)) renderer.render(scene, camera); } finally { restore(); scene.background = bgc; }
    return c && c.ready && c.shown < 1;   // still fading in: keep drawing
  }
  const _zero = new THREE.Vector2();

  return {
    ids, has: (id) => ids.includes(id),
    /* compile only what a painted station shows (its kept parts, the plate pass), without a stall where the driver allows */
    compileFirst(scene, camera, id) {
      const p = renderer.compileAsync(bg, bgCam);
      if (!ids.includes(id)) return Promise.all([p, renderer.compileAsync(scene, camera)]);
      /* three.js compiles every material of a scene, shown or not: so the parts go in as proxies in a scratch group (the
         scene's lights still count) */
      const st = room.stations.get(id), tmp = new THREE.Group();
      for (const k of (CONF[id].keep(st) || []).filter(Boolean)) k.traverse((o) => { if (!o.isMesh) return;
        const m = new THREE.Mesh(o.geometry, o.material); m.matrixAutoUpdate = false; m.matrix.copy(o.matrixWorld); m.frustumCulled = false; tmp.add(m); });
      return Promise.all([p, renderer.compileAsync(tmp, camera, scene)]).finally(() => tmp.clear());
    },
    skipsHero: (id) => ids.includes(id),   // a painted station never shows a generated model: the painting is the object
    conf: (id) => CONF[id], plates, facing, want, pose, fitOf, draw,
    act, clip, showStill, rest,
    /* a point of the painting (plate UV) on the screen now, css px; null before the station was drawn */
    toScreen(id, u, v) { const r = rects.get(id); return r ? { x: r.x + u * r.w, y: r.y + v * r.h, scale: r.h } : null; },
    ready: (id) => { const c = cache.get(id); return !!(c && (c.ready || c.failed)); },
    loaded: (id) => { const c = want(id); return c && c.loading ? c.loading.then(() => true, () => false) : Promise.resolve(false); },
    bytes: (id) => plates[id] && plates[id].files[size].bytes,
    setLevel(l) { size = l === "high" ? "high" : "medium"; U.uDetail.value = l === "high" ? 1 : 0; U.uDepth.value = DEPTH[l] || DEPTH.medium; U.uMot.value = l === "high" ? 1 : .6; },
    dispose() { dropMedia(); for (const c of cache.values()) if (c.ready) { c.tex.dispose(); c.light.dispose(); if (c.life) c.life.dispose(); } cache.clear(); mat.dispose(); quad.geometry.dispose(); blank.dispose(); },
  };
}

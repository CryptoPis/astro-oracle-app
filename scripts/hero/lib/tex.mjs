/* The hero assets' detail maps: small tiling textures made from periodic noise (seamless by construction), written as
   WebP. One set per material, shared by every asset: albedo (c), tangent-space normal (n), roughness in the green
   channel (r, as three.js reads it). Never any text, letters or digits. Sizes per level: High 512, Medium 256. */
import sharp from "sharp";
import { rng } from "./geo.mjs";

/* periodic value noise: a lattice of `cells` per tile, smooth (quintic) interpolation, wraps at the tile's edge */
function lattice(seed, cells) { const r = rng(seed), g = new Float32Array(cells * cells); for (let i = 0; i < g.length; i++) g[i] = r(); return g; }
function vnoise(g, cells, x, y) {   // x, y in 0..1 (tile space)
  const fx = x * cells, fy = y * cells, xi = Math.floor(fx), yi = Math.floor(fy), tx = fx - xi, ty = fy - yi;
  const q = (t) => t * t * t * (t * (t * 6 - 15) + 10), sx = q(tx), sy = q(ty);
  const at = (i, j) => g[((j % cells + cells) % cells) * cells + ((i % cells + cells) % cells)];
  const a = at(xi, yi), b = at(xi + 1, yi), c = at(xi, yi + 1), d = at(xi + 1, yi + 1);
  return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
}
function fbm(seed, base, oct = 4) {
  const L = Array.from({ length: oct }, (_, o) => lattice(seed + o * 101, base << o));
  return (x, y) => { let s = 0, amp = .5, n = 0; for (let o = 0; o < oct; o++) { s += vnoise(L[o], base << o, x, y) * amp; n += amp; amp *= .5; } return s / n; };
}
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const mix = (a, b, t) => a + (b - a) * t;

/* a height field -> a tangent-space normal map (wrapping central differences) */
function normals(h, S, strength) {
  const out = Buffer.alloc(S * S * 3);
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) {
    const H = (x, y) => h[((y + S) % S) * S + ((x + S) % S)];
    const dx = (H(i + 1, j) - H(i - 1, j)) * strength, dy = (H(i, j + 1) - H(i, j - 1)) * strength, l = Math.hypot(dx, dy, 1), k = (j * S + i) * 3;
    out[k] = Math.round((-dx / l * .5 + .5) * 255); out[k + 1] = Math.round((dy / l * .5 + .5) * 255); out[k + 2] = Math.round((1 / l * .5 + .5) * 255);
  }
  return out;
}
function field(S, f) { const h = new Float32Array(S * S); for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) h[j * S + i] = f(i / S, j / S); return h; }
function rgb(S, f) { const o = Buffer.alloc(S * S * 3); for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { const [r, g, b] = f(i / S, j / S, i, j), k = (j * S + i) * 3;
  o[k] = clamp(r, 0, 255); o[k + 1] = clamp(g, 0, 255); o[k + 2] = clamp(b, 0, 255); } return o; }
const rough = (S, h) => rgb(S, (u, v, i, j) => { const x = h[j * S + i] * 255; return [x, x, x]; });

/* each material: (S) -> { c?, n?, r? } raw RGB buffers */
export const MATERIALS = {
  /* aged dark oak: long grain along v (rings stretched), pores, a few darker streaks; red-brown, never grey */
  oak(S) {
    const ring = fbm(11, 4, 3), pore = fbm(12, 32, 2), streak = fbm(13, 2, 3);
    const grain = (u, v) => { const w = u * 9 + ring(u * .5, v) * 2.4; return .5 + .5 * Math.sin(w * Math.PI * 2 + ring(u, v * .25) * 6); };
    const h = field(S, (u, v) => grain(u, v) * .55 + pore(u, v) * .3 + (pore(u * 2 % 1, v * .5) > .72 ? -.25 : 0));
    const c = rgb(S, (u, v, i, j) => { const g = grain(u, v), s = streak(u, v), k = .62 + g * .22 + (s - .5) * .35 - (h[j * S + i] < .25 ? .12 : 0);
      return [96 * k, 54 * k, 32 * k]; });
    const r = rough(S, field(S, (u, v) => clamp(.48 + (1 - grain(u, v)) * .18 + (pore(u, v) - .5) * .2)));
    return { c, n: normals(h, S, 1.6), r };
  },
  /* gold leaf and cast metal: fine hammer dimples, a faint brush direction, smudges in the roughness */
  gold(S) {
    const dimp = fbm(21, 16, 2), brush = fbm(22, 64, 1), smudge = fbm(23, 3, 4);
    const h = field(S, (u, v) => dimp(u, v) * .7 + brush(u * .05 % 1, v) * .3);
    const r = rough(S, field(S, (u, v) => clamp(.22 + (smudge(u, v) - .5) * .35 + (dimp(u, v) - .5) * .08)));
    return { n: normals(h, S, 1.1), r };
  },
  /* candle wax: ivory with a soft translucent mottle, faint vertical run-marks */
  wax(S) {
    const mot = fbm(31, 5, 3), run = fbm(32, 24, 2);
    const h = field(S, (u, v) => run(u, v * .15 % 1) * .6 + mot(u, v) * .4);
    const c = rgb(S, (u, v) => { const k = .9 + (mot(u, v) - .5) * .16; return [236 * k, 222 * k, 192 * k]; });
    const r = rough(S, field(S, (u, v) => clamp(.42 + (mot(u, v) - .5) * .2)));
    return { c, n: normals(h, S, .7), r };
  },
  /* oxblood leather with a pebbled grain and lighter wear */
  leather(S) {
    const peb = fbm(41, 40, 2), wear = fbm(42, 3, 4);
    const h = field(S, (u, v) => peb(u, v));
    const c = rgb(S, (u, v) => { const w = clamp((wear(u, v) - .45) * 2.4), k = .8 + (peb(u, v) - .5) * .25; return [mix(92, 140, w) * k, mix(26, 58, w) * k, mix(30, 44, w) * k]; });
    const r = rough(S, field(S, (u, v) => clamp(.62 - (wear(u, v) - .5) * .3 + (peb(u, v) - .5) * .1)));
    return { c, n: normals(h, S, 1.8), r };
  },
  /* parchment: warm cream, fibres, foxing stains */
  parchment(S) {
    const fib = fbm(51, 48, 2), cloud = fbm(52, 4, 4), fox = fbm(53, 8, 3);
    const h = field(S, (u, v) => fib(u, v) * .7 + cloud(u, v) * .3);
    const c = rgb(S, (u, v) => { const k = .82 + (cloud(u, v) - .5) * .3 + (fib(u, v) - .5) * .06, f = clamp((fox(u, v) - .68) * 6) * .35;
      return [234 * k * (1 - f * .3), 214 * k * (1 - f * .5), 168 * k * (1 - f * .8)]; });
    const r = rough(S, field(S, () => .82));
    return { c, n: normals(h, S, .6), r };
  },
  /* blackened, slightly pitted iron */
  iron(S) {
    const pit = fbm(61, 28, 2), patch = fbm(62, 4, 3);
    const h = field(S, (u, v) => pit(u, v) - (pit(u, v) > .7 ? .3 : 0));
    const c = rgb(S, (u, v) => { const k = .7 + (patch(u, v) - .5) * .4; return [52 * k, 44 * k, 40 * k]; });
    const r = rough(S, field(S, (u, v) => clamp(.55 + (patch(u, v) - .5) * .3)));
    return { c, n: normals(h, S, 1.4), r };
  },
  /* porcelain glaze: almost smooth, a faint orange-peel in the roughness */
  porcelain(S) {
    const peel = fbm(71, 20, 2);
    return { r: rough(S, field(S, (u, v) => clamp(.14 + (peel(u, v) - .5) * .08))), n: normals(field(S, (u, v) => peel(u, v)), S, .25) };
  },
};

export async function writeSet(name, S, dir) {
  const maps = MATERIALS[name](S), sizes = {};
  for (const [k, raw] of Object.entries(maps)) {
    const file = `${dir}/${name}_${k}_${S}.webp`;
    const q = k === "n" ? 90 : k === "r" ? 72 : 84;
    const info = await sharp(raw, { raw: { width: S, height: S, channels: 3 } }).webp({ quality: q, effort: 6, smartSubsample: true }).toFile(file);
    sizes[`${name}_${k}_${S}`] = info.size;
  }
  return sizes;
}

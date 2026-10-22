/* Geometry helpers for the hero assets: three.js's own generators (the runtime's version, 0.160) plus a few shapes the
   chamber needs (a bevelled box, a cabriole leg, wax drips, a draped cloth). Everything is in metres, y up; every part
   gets UVs in metres (box-projected where its generator has none worth keeping), so the tiling detail maps keep one
   density everywhere. */
import * as THREE from "three";
import { mergeGeometries, mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

export { THREE };
export const TAU = Math.PI * 2;
export const V2 = (x, y) => new THREE.Vector2(x, y);
export const V3 = (x, y, z) => new THREE.Vector3(x, y, z);

/* a seeded random (mulberry32), so every build makes the same assets */
export function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

/* non-indexed, with position/normal/uv only (what the exporter keeps) */
export function clean(g) {
  const n = g.index ? g.toNonIndexed() : g.clone();
  for (const k of Object.keys(n.attributes)) if (!["position", "normal", "uv"].includes(k)) n.deleteAttribute(k);
  if (!n.attributes.normal) n.computeVertexNormals();
  if (!n.attributes.uv) n.setAttribute("uv", new THREE.Float32BufferAttribute(new Float32Array(n.attributes.position.count * 2), 2));
  return n;
}
export function merge(list) { const g = mergeGeometries(list.map(clean), false); list.forEach((x) => x.dispose()); return g; }
/* weld coincident vertices (smooth normals across seams of the same part), then recompute the normals */
export function smooth(g, tol = 1e-5) { const c = clean(g); c.deleteAttribute("normal"); const w = mergeVertices(c, tol); w.computeVertexNormals(); return w; }

/* box-projected UVs in metres times `density` (tiles per metre): each triangle takes the plane its normal faces most */
export function boxUV(g, density = 1, offset = [0, 0]) {
  const c = g.index ? g.toNonIndexed() : g, p = c.attributes.position, uv = new Float32Array(p.count * 2), a = V3(), b = V3(), d = V3(), n = V3();
  for (let i = 0; i < p.count; i += 3) {
    a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, i + 1); d.fromBufferAttribute(p, i + 2);
    n.subVectors(d, b).cross(V3().subVectors(a, b)); const ax = Math.abs(n.x), ay = Math.abs(n.y), az = Math.abs(n.z);
    for (let k = 0; k < 3; k++) { const q = V3().fromBufferAttribute(p, i + k);
      const [u, v] = ax >= ay && ax >= az ? [q.z, q.y] : ay >= az ? [q.x, q.z] : [q.x, q.y];
      uv[(i + k) * 2] = u * density + offset[0]; uv[(i + k) * 2 + 1] = v * density + offset[1]; }
  }
  c.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); return c;
}
/* scale a generator's own uv (e.g. a lathe: u round, v along the profile) to metres */
export function uvScale(g, su, sv) { const uv = g.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * su, uv.getY(i) * sv); return g; }

export const lathe = (pts, seg = 48, phi0 = 0, phiLen = TAU) => {
  const g = new THREE.LatheGeometry(pts.map(([r, y]) => V2(Math.max(0, r), y)), seg, phi0, phiLen);
  let len = 0; for (let i = 1; i < pts.length; i++) len += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  const rmax = Math.max(...pts.map((p) => p[0])); return uvScale(g, TAU * rmax, len);
};
export const tube = (pts, r, seg = 64, radial = 8, closed = false) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, closed, "centripetal"), seg, r, radial, closed);
export const torus = (R, r, rs = 10, ts = 64, arc = TAU) => new THREE.TorusGeometry(R, r, rs, ts, arc);
export const sphere = (r, w = 16, h = 12) => new THREE.SphereGeometry(r, w, h);
export const cyl = (rt, rb, h, s = 24, hs = 1, open = false) => new THREE.CylinderGeometry(rt, rb, h, s, hs, open);
export const at = (g, x, y, z) => g.translate(x, y, z);

/* a box with rounded edges, centred (three's RoundedBoxGeometry: its normals round off at the edges and its vertices
   weld, about 100 per box; an extruded bevel made 600 that never welded). seg: segments per rounded edge */
export function rbox(w, h, d, r = .006, seg = 1) {
  const rr = Math.max(1e-4, Math.min(r, w / 2 - 1e-4, h / 2 - 1e-4, d / 2 - 1e-4));
  return boxUV(new RoundedBoxGeometry(w, h, d, seg, rr), 1);
}
export function rrect(w, h, r) {
  const s = new THREE.Shape(), x = w / 2 - r, y = h / 2 - r;
  s.absarc(x, y, r, 0, Math.PI / 2); s.absarc(-x, y, r, Math.PI / 2, Math.PI); s.absarc(-x, -y, r, Math.PI, Math.PI * 1.5); s.absarc(x, -y, r, Math.PI * 1.5, TAU); return s;
}
export function extrude(shape, depth, bevel = .003, seg = 2, curve = 12) {
  return boxUV(new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelSegments: seg, curveSegments: curve }), 1);
}

/* displace vertices along their normals by f(position) (for carving, hammering, drips) */
export function displace(g, f) {
  const p = g.attributes.position, n = g.attributes.normal, v = V3(), nn = V3();
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); nn.fromBufferAttribute(n, i); const d = f(v, nn); p.setXYZ(i, v.x + nn.x * d, v.y + nn.y * d, v.z + nn.z * d); }
  g.computeVertexNormals(); return g;
}

/* a cabriole leg: a tube along an S-curve whose radius swells at the knee and thins at the ankle, ending in a ball
   held by a claw (three toes). `out` = the direction the leg reaches (unit, horizontal) */
export function cabriole(top, out, height, reach, r0 = .028) {
  const pts = [], n = 18;
  for (let i = 0; i <= n; i++) { const t = i / n, s = Math.sin(t * Math.PI) * .45 + t * .55;
    const k = reach * (Math.sin(Math.min(1, t * 1.25) * Math.PI * .5) - .35 * Math.sin(Math.max(0, t - .55) / .45 * Math.PI * .5));
    pts.push(V3(top.x + out.x * k * s / .55 * .55, top.y - t * height, top.z + out.z * k * s / .55 * .55)); }
  const curve = new THREE.CatmullRomCurve3(pts), seg = 40, radial = 12, g = new THREE.TubeGeometry(curve, seg, 1, radial, false);
  const p = g.attributes.position, c = V3(), q = V3();
  for (let i = 0; i <= seg; i++) { const t = i / seg, r = r0 * (1 + .45 * Math.exp(-(((t - .18) / .12) ** 2)) - .45 * Math.exp(-(((t - .9) / .08) ** 2))); curve.getPointAt(t, c);
    for (let j = 0; j <= radial; j++) { const k = i * (radial + 1) + j; q.fromBufferAttribute(p, k).sub(c).multiplyScalar(r); p.setXYZ(k, c.x + q.x, c.y + q.y, c.z + q.z); } }
  g.computeVertexNormals();
  const foot = pts[n], ball = sphere(r0 * .95, 18, 12).translate(foot.x, foot.y + r0 * .5, foot.z), parts = [uvScale(g, .1, height), ball];
  for (let i = 0; i < 3; i++) { const a = Math.atan2(out.z, out.x) + (i - 1) * .9;   // the claw's toes grip the ball
    parts.push(tube([V3(foot.x + Math.cos(a) * r0 * .3, foot.y + r0 * 1.5, foot.z + Math.sin(a) * r0 * .3), V3(foot.x + Math.cos(a) * r0 * 1.05, foot.y + r0 * .9, foot.z + Math.sin(a) * r0 * 1.05),
      V3(foot.x + Math.cos(a) * r0 * 1.0, foot.y + r0 * .15, foot.z + Math.sin(a) * r0 * 1.0)], r0 * .2, 10, 6)); }
  return merge(parts);
}

/* a wax candle: a slightly irregular cylinder with a soft melted top, a crater round the wick and drips running down
   (displaced vertices); the uv's v runs up the side to the top (the runtime's wax glow lights the top from inside) */
export function waxCandle(h, r, seed = 1, drips = 5) {
  const rnd = rng(seed), prof = [[0, 0], [r * 1.02, 0], [r, h * .5], [r * .99, h * .92], [r * .94, h * .985], [r * .78, h], [r * .3, h * .985], [r * .12, h * .965], [0, h * .965]];
  const g = lathe(prof, 32);
  const D = Array.from({ length: drips }, () => [rnd() * TAU, .2 + rnd() * .55, .25 + rnd() * .35]);   // angle, length (share of the height), width (radians)
  const p = g.attributes.position, v = V3();
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const rr = Math.hypot(v.x, v.z); if (rr < r * .5) continue;
    const a = Math.atan2(v.z, v.x), y = v.y / h; let d = 0;
    for (const [da, len, wd] of D) { let e = Math.abs(((a - da + Math.PI * 3) % TAU) - Math.PI); const reach = 1 - len;
      if (y > reach) d += r * .09 * Math.exp(-((e / (wd * .5)) ** 2)) * Math.min(1, (y - reach) / .06) * (1 + .5 * Math.exp(-(((y - reach - .02) / .03) ** 2))); }
    d += r * .02 * Math.sin(a * 5 + seed) * Math.sin(y * 9 + seed);
    const k = (rr + d) / rr; p.setXYZ(i, v.x * k, v.y, v.z * k); }
  g.computeVertexNormals();
  const uv = g.attributes.uv; for (let i = 0; i < uv.count; i++) { v.fromBufferAttribute(p, i); uv.setY(i, v.y / h); }   // v = height share
  return g;
}

/* a draped circular cloth: a disc over a round top of radius R (at y=0) whose hem hangs `drop` below in soft folds */
export function drapedCloth(R, drop, folds = 14, seed = 3) {
  const rnd = rng(seed), rings = 26, seg = 160, pos = [], uv = [], idx = [];
  const ph = Array.from({ length: 4 }, () => rnd() * TAU);
  for (let i = 0; i <= rings; i++) { const t = i / rings;   // 0 centre .. 1 hem
    for (let j = 0; j <= seg; j++) { const a = j / seg * TAU;
      let r, y;
      if (t < .7) { r = R * t / .7 * 1.004; y = .0; }
      else { const s = (t - .7) / .3; const fold = Math.sin(a * folds + ph[0] + Math.sin(a * 3 + ph[1]) * .8) * .5 + .5;
        const len = drop * (.75 + .25 * Math.sin(a * 2 + ph[2]) * .5 + .25 * fold);
        r = R * 1.004 + Math.sin(s * Math.PI * .5) * .012 + fold * .018 * s; y = -Math.sin(s * Math.PI * .5) * len; r += (1 - Math.cos(s * Math.PI * .5)) * .02;
        r += fold * .012 * s * s; }
      pos.push(Math.cos(a) * r, y, Math.sin(a) * r); uv.push(Math.cos(a) * r * 4, Math.sin(a) * r * 4 + (t > .7 ? -y * 4 : 0)); }
  }
  for (let i = 0; i < rings; i++) for (let j = 0; j < seg; j++) { const a = i * (seg + 1) + j, b = a + seg + 1; idx.push(a, a + 1, b, a + 1, b + 1, b); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx);
  g.computeVertexNormals(); return g;
}

/* a ring of `n` copies of geometry g round the y axis at radius R (g is consumed) */
export function ringOf(g, n, R, y = 0, face = true) {
  const list = []; for (let i = 0; i < n; i++) { const a = i / n * TAU, c = g.clone(); if (face) c.rotateY(-a + Math.PI / 2); c.translate(Math.cos(a) * R, y, Math.sin(a) * R); list.push(c); }
  g.dispose(); return merge(list);
}

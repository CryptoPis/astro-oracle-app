/* The star-chart scroll (station "chart"): a small oak writing table on four turned legs with stretchers; on it the
   chart lies unrolled between two rolled ends round wooden rollers with gilt finials, held by two brass weights, a pair
   of dividers resting on it. The chart's face uses the room's procedural star chart (no letters), its uv 0..1. */
import { THREE, TAU, V3, merge, sphere, tube, lathe, rbox, cyl, boxUV } from "../lib/geo.mjs";
import { floorPlane } from "../lib/bake.mjs";

export default {
  name: "chart", station: "chart", mats: ["oak", "parchment", "gold"],
  bake: { extra: [floorPlane(0)], lights: [{ pos: V3(0, 3.1, 2.85), w: .85 }, { pos: V3(1.2, 2.2, 1.5), w: .3 }], aoDist: .2 },
  build() {
    const wood = [], gold = [], roll = [], face = [];
    wood.push(rbox(.78, .035, .56, .008).translate(0, .7575, 0), rbox(.7, .06, .48, .004).translate(0, .71, 0));
    const leg = lathe([[0, 0], [.03, 0], [.032, .02], [.022, .05], [.018, .2], [.026, .26], [.03, .3], [.022, .34], [.02, .55], [.028, .6], [.032, .64], [.03, .7], [0, .7]], 16);
    for (const [x, z] of [[-.34, -.23], [.34, -.23], [-.34, .23], [.34, .23]]) wood.push(leg.clone().translate(x, 0, z));
    leg.dispose();
    wood.push(cyl(.011, .011, .68, 10).rotateZ(Math.PI / 2).translate(0, .16, -.23), cyl(.011, .011, .68, 10).rotateZ(Math.PI / 2).translate(0, .16, .23), cyl(.011, .011, .46, 10).rotateX(Math.PI / 2).translate(0, .14, 0));
    /* the chart: flat in the middle, rolled at both ends (a spiral of parchment round a rod) */
    const W = .5, D = .4, top = .7755;
    { const g = new THREE.PlaneGeometry(W, D, 24, 4), p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setZ(i, Math.sin(p.getX(i) * 18) * .0012);
      g.rotateX(-Math.PI / 2).translate(0, top + .0025, 0); face.push(g); }
    for (const sx of [-1, 1]) { const pts = [], n = 64;
      for (let i = 0; i <= n; i++) { const t = i / n, a = t * TAU * 2.6, r = .026 * (1 - t * .55); pts.push(V3(sx * (W / 2 + .022 + Math.sin(a) * r * sx), top + .026 - Math.cos(a) * r, 0)); }
      const prof = new THREE.CatmullRomCurve3(pts), shape = [], m = 3;
      const g = new THREE.TubeGeometry(prof, 96, .0012, 3, false);   // the spiral's edge
      const sheet = new THREE.BufferGeometry(), pos = [], idx = [], uv = [];
      for (let i = 0; i <= 96; i++) { const q = prof.getPointAt(i / 96); for (let j = 0; j <= m; j++) { pos.push(q.x, q.y, (j / m - .5) * D); uv.push(i / 96 * 2, j / m * 2); } }
      for (let i = 0; i < 96; i++) for (let j = 0; j < m; j++) { const a = i * (m + 1) + j, b = a + m + 1; idx.push(a, b, a + 1, a + 1, b, b + 1, a, a + 1, b, a + 1, b + 1, b); }   // both sides
      sheet.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); sheet.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); sheet.setIndex(idx); sheet.computeVertexNormals();
      roll.push(sheet, g);
      wood.push(cyl(.008, .008, D + .06, 12).rotateX(Math.PI / 2).translate(sx * (W / 2 + .022), top + .026, 0));
      for (const z of [-1, 1]) gold.push(sphere(.013, 12, 8).scale(1, 1, .8).translate(sx * (W / 2 + .022), top + .026, z * (D / 2 + .035))); }
    /* two weights and the dividers */
    for (const [x, z] of [[-.17, -.16], [.19, .15]]) { gold.push(lathe([[0, 0], [.026, 0], [.028, .006], [.022, .02], [.012, .026], [.014, .034], [0, .036]], 24).translate(x, top + .003, z)); }
    { const hinge = V3(.05, top + .012, .05); gold.push(sphere(.008, 12, 8).translate(hinge.x, hinge.y, hinge.z));
      for (const a of [-.22, .22]) { const dir = V3(Math.cos(-.6 + a), 0, Math.sin(-.6 + a)); gold.push(tube([hinge, hinge.clone().addScaledVector(dir, .08).setY(top + .007), hinge.clone().addScaledVector(dir, .16).setY(top + .003)], .0025, 12, 5)); } }
    return { nodes: [{ name: "table", parts: [{ mat: "oak", geo: merge(wood) }, { mat: "gold", geo: merge(gold) }, { mat: "parchment", geo: merge(roll.map((g) => boxUV(g, 6))) }, { mat: "chart", geo: merge(face) }] }] };
  },
};

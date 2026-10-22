/* The aura mirror's frame and stand (station "aura"): a gilt oval (a bevelled frame, an inner bead moulding, a ring of
   beads, an outer roll, acanthus leaves round the rim, a crest of a scallop fan between C-scrolls under a flame finial,
   a cartouche below) on a dark cheval stand (turned posts with urn finials, pivot bosses, scrolled feet, a turned
   stretcher). The glass stays the live shader (room.js): an ellipse 0.4 x 0.6 at y 1.3; the opening fits it. */
import { THREE, TAU, V3, merge, sphere, torus, tube, lathe, extrude, cabriole, cyl } from "../lib/geo.mjs";
import { floorPlane, wallPlane } from "../lib/bake.mjs";

const a = .4, b = .6, Y = 1.3, fw = .085;
const ell = (ra, rb, n = 96, cw = false) => { const pts = []; for (let i = 0; i < n; i++) { const t = (cw ? -i : i) / n * TAU; pts.push(new THREE.Vector2(Math.cos(t) * ra, Math.sin(t) * rb)); } return pts; };
const ring3 = (ra, rb, z = 0, n = 96) => ell(ra, rb, n).map((p) => V3(p.x, p.y + Y, z));

export default {
  name: "aura", station: "aura", mats: ["gold", "oak"],
  bake: { extra: [floorPlane(0), new THREE.ShapeGeometry(new THREE.Shape(ell(a + .01, b + .01))).translate(0, Y, -.004)], lights: [{ pos: V3(0, 3.1, 3.2), w: .85 }, { pos: V3(1.2, 2.4, 1.4), w: .35 }], aoDist: .15 },
  build() {
    const gold = [], stand = [];
    { const sh = new THREE.Shape(ell(a + fw, b + fw)); sh.holes.push(new THREE.Path(ell(a + .004, b + .004, 96, true)));
      gold.push(extrude(sh, .022, .016, 2, 72).translate(0, Y, -.02)); }
    gold.push(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(ring3(a + .012, b + .012, .024), true), 96, .009, 5, true));
    gold.push(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(ring3(a + fw + .008, b + fw + .008, .004), true), 120, .014, 6, true));
    { const n = 60, s = sphere(.0095, 7, 5); for (let i = 0; i < n; i++) { const t = i / n * TAU; gold.push(s.clone().translate(Math.cos(t) * (a + fw * .55), Y + Math.sin(t) * (b + fw * .55), .03)); } s.dispose(); }
    /* acanthus leaves: a lobed leaf, bent outwards, round the rim (not at the crest and the cartouche) */
    const leaf = () => { const s = new THREE.Shape(); s.moveTo(-.022, 0); s.quadraticCurveTo(-.03, .03, -.016, .042); s.quadraticCurveTo(-.022, .055, -.008, .062);
      s.quadraticCurveTo(-.006, .075, 0, .085); s.quadraticCurveTo(.006, .075, .008, .062); s.quadraticCurveTo(.022, .055, .016, .042); s.quadraticCurveTo(.03, .03, .022, 0); s.closePath();
      const g = extrude(s, .005, .002, 1, 3), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const y = p.getY(i); p.setZ(i, p.getZ(i) + (y / .085) ** 2 * .02 - Math.abs(p.getX(i)) * .25); } g.computeVertexNormals(); return g; };
    for (let i = 0; i < 22; i++) { const t = i / 22 * TAU + .07; if (Math.abs(Math.sin(t)) > .93) continue;
      const nx = Math.cos(t) / (a + fw), ny = Math.sin(t) / (b + fw), out = Math.atan2(ny, nx);
      gold.push(leaf().rotateZ(out - Math.PI / 2).translate(Math.cos(t) * (a + fw + .004), Y + Math.sin(t) * (b + fw + .004), .008)); }
    /* the crest: a scalloped fan between two C-scrolls, a flame finial; the cartouche below */
    { const fan = new THREE.Shape(), R0 = .16, lobes = 7; fan.moveTo(-R0, 0);
      for (let i = 0; i < lobes; i++) { const t0 = Math.PI - i / lobes * Math.PI, t1 = Math.PI - (i + 1) / lobes * Math.PI, tm = (t0 + t1) / 2;
        fan.quadraticCurveTo(Math.cos(tm) * R0 * 1.22, Math.sin(tm) * R0 * 1.22, Math.cos(t1) * R0, Math.sin(t1) * R0); }
      fan.lineTo(0, -.02); fan.lineTo(-R0, 0);
      gold.push(extrude(fan, .016, .008, 2, 8).translate(0, Y + b + fw - .02, -.006));
      for (let i = 1; i < lobes; i++) { const t = Math.PI - i / lobes * Math.PI; gold.push(cyl(.0045, .006, .16 * .95, 6).rotateZ(t - Math.PI / 2).translate(Math.cos(t) * .16 * .48, Y + b + fw - .02 + Math.sin(t) * .16 * .48, .022)); }
      for (const side of [-1, 1]) { const pts = []; for (let i = 0; i <= 40; i++) { const k = i / 40, ang = k * Math.PI * 2.4, rr = .075 * (1 - k * .75);
          pts.push(V3(side * (.14 + Math.cos(ang) * rr), Y + b + fw - .03 + Math.sin(ang) * rr * .9, .012)); }
        gold.push(tube(pts, .009, 40, 5)); }
      gold.push(lathe([[0, 0], [.02, .006], [.024, .02], [.014, .04], [.006, .07], [0, .085]], 20).translate(0, Y + b + fw + .17, .0));
      const cart = new THREE.Shape(); cart.moveTo(0, .06); cart.quadraticCurveTo(.1, .045, .092, 0); cart.quadraticCurveTo(.1, -.045, 0, -.06); cart.quadraticCurveTo(-.1, -.045, -.092, 0); cart.quadraticCurveTo(-.1, .045, 0, .06);
      gold.push(extrude(cart, .014, .006, 3, 14).translate(0, Y - b - fw + .01, -.004), sphere(.017, 14, 10).translate(0, Y - b - fw + .01, .024)); }
    /* the cheval stand */
    const X0 = a + fw + .05;
    for (const sx of [-1, 1]) { const x = sx * X0;
      stand.push(lathe([[0, 0], [.03, 0], [.03, .03], [.022, .05], [.018, .3], [.026, .34], [.03, .36], [.022, .4], [.017, .9], [.024, .95], [.017, 1.0], [.016, Y + .05], [0, Y + .05]], 16).translate(x, .06, -.03));
      gold.push(lathe([[0, 0], [.02, .005], [.032, .03], [.026, .055], [.012, .07], [.016, .085], [0, .1]], 20).translate(x, Y + .11, -.03));   // the urn finial
      gold.push(cyl(.024, .024, .02, 16).rotateZ(Math.PI / 2).translate(x - sx * .022, Y, -.03), sphere(.014, 12, 8).translate(x - sx * .036, Y, -.03));   // the pivot boss
      for (const sz of [-1, 1]) stand.push(cabriole(V3(x, .1, -.03), V3(0, 0, sz), .1, .2, .018)); }
    stand.push(lathe([[0, 0], [.014, 0], [.016, .05], [.012, .1], [.018, X0], [.012, 2 * X0 - .1], [.016, 2 * X0 - .05], [.014, 2 * X0], [0, 2 * X0]], 12).rotateZ(-Math.PI / 2).translate(-X0, .24, -.03));
    return { nodes: [{ name: "frame", parts: [{ mat: "gold", geo: merge(gold) }, { mat: "ebony", geo: merge(stand) }] }] };
  },
};

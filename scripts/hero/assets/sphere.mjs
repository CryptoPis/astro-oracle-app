/* The crystal ball's stand (station "sphere"): an octagonal dark-oak plinth with a gold band, a turned gilt column with
   knops, three scrolled legs, a cup that holds the ball and three crescent arms rising round it. The ball itself stays
   the live shader (room.js), centre at y 1.2, radius 0.21; the cup's lip sits under it at about y 1.0. */
import { THREE, TAU, V3, merge, sphere, torus, tube, lathe, boxUV } from "../lib/geo.mjs";
import { floorPlane } from "../lib/bake.mjs";

export default {
  name: "sphere", station: "sphere", mats: ["oak", "gold"],
  bake: { extra: [floorPlane(0), new THREE.SphereGeometry(.21, 32, 20).translate(0, 1.2, 0)], lights: [{ pos: V3(0, 3.1, 2.9), w: .85 }, { pos: V3(1.4, 2, 1.2), w: .3 }], aoDist: .2 },
  build() {
    const wood = [], gold = [];
    wood.push(boxUV(lathe([[0, 0], [.27, 0], [.27, .035], [.255, .045], [.25, .062], [.225, .075], [.2, .08], [0, .08]], 8, Math.PI / 8), 1.4));
    gold.push(torus(.262, .006, 8, 8 * 6).rotateX(Math.PI / 2).translate(0, .05, 0));
    gold.push(lathe([[.075, .08], [.08, .095], [.06, .12], [.046, .16], [.04, .3], [.056, .335], [.068, .355], [.056, .375], [.036, .42], [.03, .6], [.046, .635], [.058, .66],
      [.046, .685], [.03, .72], [.027, .85], [.04, .895], [.062, .925], [.08, .945], [.1, .962], [.118, .98], [.128, .995], [.13, 1.006], [.122, 1.012], [.108, 1.004], [.08, .99], [0, .985]], 48));
    for (const [y, r, t] of [[.355, .07, .006], [.66, .06, .005], [1.006, .13, .006]]) gold.push(torus(r, t, 8, 48).rotateX(Math.PI / 2).translate(0, y, 0));
    for (let i = 0; i < 3; i++) { const a = i / 3 * TAU + Math.PI / 6, c = Math.cos(a), s = Math.sin(a), P = (r, y) => V3(c * r, y, s * r);
      gold.push(tube([P(.04, .36), P(.1, .33), P(.17, .25), P(.205, .15), P(.2, .1), P(.17, .092), P(.155, .11), P(.168, .125)], .011, 64, 8));   // a scroll leg ending in a curl
      gold.push(sphere(.016, 12, 8).translate(c * .2, .095, s * .2)); }
    for (const deg of [30, 150, 270]) { const a = deg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), P = (r, y) => V3(c * r, y, s * r);
      gold.push(tube([P(.12, .995), P(.17, 1.04), P(.205, 1.11), P(.215, 1.18), P(.2, 1.24)], .007, 40, 6));   // a crescent arm, hugging the ball
      gold.push(sphere(.012, 12, 8).translate(c * .2, 1.245, s * .2)); }
    return { nodes: [{ name: "stand", parts: [{ mat: "oak", geo: merge(wood) }, { mat: "gold", geo: merge(gold) }] }] };
  },
};

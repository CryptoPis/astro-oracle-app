/* The moon bowl (station "moon"): a silver scrying bowl on the window's sill, filled with still dark water that mirrors
   the room; two small crescents on its rim. It is added in the window group's own space (the sill's top at y 0, x across,
   z towards the room), between the left and the middle candle; the window itself (shell.js) stays as it is. */
import { THREE, TAU, V3, merge, torus, lathe, extrude } from "../lib/geo.mjs";
import { floorPlane, wallPlane } from "../lib/bake.mjs";

const X = -.25, Z = .1;
export default {
  name: "moon", station: "moon", mats: ["gold"], contact: false,
  bake: { extra: [floorPlane(0), wallPlane(-.42, 3, 1)], lights: [{ pos: V3(0, 1.3, -.4), w: .7 }, { pos: V3(-.5, .25, .08), w: .35, range: 1 }, { pos: V3(.02, .3, .08), w: .35, range: 1 }], aoDist: .1 },
  build() {
    const silver = [], water = [];
    silver.push(lathe([[0, 0], [.035, 0], [.04, .006], [.03, .012], [.025, .02], [.04, .026], [.07, .036], [.088, .052], [.094, .066], [.092, .07], [.084, .062], [.07, .05], [.04, .036], [0, .032]], 64).translate(X, 0, Z));
    silver.push(torus(.093, .0035, 8, 96).rotateX(Math.PI / 2).translate(X, .0685, Z));
    for (const a of [Math.PI * .25, Math.PI * 1.25]) { const s = new THREE.Shape(); s.absarc(0, 0, .022, .5, TAU - .5, false); s.absarc(.012, 0, .017, TAU - .7, .7, true);
      silver.push(extrude(s, .003, .001, 1, 16).rotateY(-a + Math.PI / 2).translate(X + Math.cos(a) * .094, .085, Z + Math.sin(a) * .094)); }
    water.push(new THREE.CircleGeometry(.083, 48).rotateX(-Math.PI / 2).translate(X, .058, Z));
    return { nodes: [{ name: "bowl", parts: [{ mat: "silver", geo: merge(silver) }, { mat: "water", geo: merge(water) }] }] };
  },
};

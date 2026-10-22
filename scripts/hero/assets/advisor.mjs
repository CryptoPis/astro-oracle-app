/* The oracle's candle (station "advisor"): a tall brass pricket candlestick on three lion-paw feet, a gadrooned base
   dome, a knopped stem, a wide drip pan with a pool of melted wax, and a thick pillar candle with long drips. The flame
   stays the live one in room.js (F.candle, 0.3 m tall from y 1.0): the wax top is at 1.3. */
import { THREE, TAU, V3, merge, sphere, tube, lathe, waxCandle, displace } from "../lib/geo.mjs";
import { floorPlane } from "../lib/bake.mjs";

export default {
  name: "advisor", station: "advisor", mats: ["gold", "wax"],
  bake: { extra: [floorPlane(0)], lights: [{ pos: V3(0, 1.36, .05), w: .9, range: 1.8 }, { pos: V3(0, 3.1, 2.9), w: .5 }], aoDist: .2 },
  build() {
    const brass = [], wax = [];
    const dome = lathe([[.17, .03], [.165, .05], [.145, .075], [.115, .1], [.085, .12], [.06, .135], [.05, .15]], 72);
    displace(dome, (p) => { const a = Math.atan2(p.z, p.x), r = Math.hypot(p.x, p.z); return r > .06 ? Math.max(0, Math.cos(a * 12)) * .006 * Math.sin((r - .05) / .12 * Math.PI) : 0; });   // gadroons
    brass.push(dome, lathe([[0, .025], [.18, .025], [.185, .03], [.17, .034]], 72));
    brass.push(lathe([[.05, .15], [.045, .19], [.06, .22], [.075, .245], [.06, .27], [.036, .32], [.03, .48], [.044, .52], [.06, .55], [.044, .58], [.03, .62], [.027, .8],
      [.04, .84], [.055, .87], [.04, .9], [.03, .93], [.045, .95], [.1, .965], [.122, .975], [.128, .985], [.118, .99], [.07, .985], [.062, 1.0], [0, 1.0]], 48));
    for (let i = 0; i < 3; i++) { const a = i / 3 * TAU + Math.PI / 2, c = Math.cos(a), s = Math.sin(a);   // lion paws: a pad, four toes, a scroll up to the dome
      brass.push(sphere(.028, 14, 10).scale(1.2, .75, 1).translate(c * .2, .022, s * .2));
      for (let t = -1.5; t <= 1.5; t++) { const b = a + t * .28; brass.push(sphere(.012, 10, 6).translate(c * .2 + Math.cos(b) * .032, .01, s * .2 + Math.sin(b) * .032)); }
      brass.push(tube([V3(c * .2, .03, s * .2), V3(c * .19, .06, s * .19), V3(c * .16, .07, s * .16), V3(c * .145, .065, s * .145)], .012, 24, 8)); }
    wax.push(waxCandle(.3, .055, 5, 7).translate(0, 1.0, 0));
    wax.push(lathe([[0, .985], [.085, .985], [.095, .988], [.08, .992], [.06, .998], [0, 1.0]], 40).translate(0, .002, 0));   // the melted pool on the pan
    return { nodes: [{ name: "stick", parts: [{ mat: "brass", geo: merge(brass) }, { mat: "wax", geo: merge(wax) }] }] };
  },
};

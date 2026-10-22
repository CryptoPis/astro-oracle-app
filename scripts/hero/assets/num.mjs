/* The astrolabe on the wall (station "num"): the mater (a thick brass disc with a raised limb), the limb's scale cut as
   ticks (no numerals: geometry only), a crowned throne with a shackle ring, three turning rings with pointers (nodes
   "ring0", "ring1", "ring2": room.js turns them to the person's numbers) and the pierced rete (node "rete": the
   ecliptic ring, flame-shaped star pointers, cross bars), the pin. The disc faces +z (the room), the wall is 0.1 m
   behind (z -0.1), the centre at the station group's origin (1.85 m up). */
import { THREE, TAU, V3, merge, sphere, torus, tube, lathe, cyl, rbox, extrude } from "../lib/geo.mjs";
import { wallPlane } from "../lib/bake.mjs";

export default {
  name: "num", station: "num", mats: ["gold"], contact: false,
  bake: { extra: [wallPlane(-.1, 3, 0)], lights: [{ pos: V3(0, 1.25, 5.6), w: .8 }, { pos: V3(-1.5, .8, 3), w: .3 }], aoDist: .12 },
  build() {
    const mater = [], limb = [];
    mater.push(cyl(.56, .56, .03, 96).rotateX(Math.PI / 2).translate(0, 0, -.005));
    mater.push(torus(.545, .022, 10, 96).translate(0, 0, .012));          // the raised limb
    mater.push(torus(.43, .006, 8, 96).translate(0, 0, .016), torus(.18, .005, 8, 64).translate(0, 0, .016));   // engraved circles
    for (let i = 0; i < 72; i++) { const a = i / 72 * TAU, long = i % 6 === 0, L = long ? .045 : .022;
      limb.push(new THREE.BoxGeometry(.004, L, .006).rotateZ(a).translate(-Math.sin(a) * (.5 - L / 2), Math.cos(a) * (.5 - L / 2), .03)); }   // radial: the tick's length along (-sin a, cos a)
    for (let i = 0; i < 24; i++) { const a = (i + .5) / 24 * TAU; limb.push(sphere(.006, 6, 4).translate(Math.cos(a) * .462, Math.sin(a) * .462, .028)); }
    /* the throne: a lobed crown over the disc, a ring through it */
    { const s = new THREE.Shape(); s.moveTo(-.14, 0); s.quadraticCurveTo(-.15, .06, -.09, .08); s.quadraticCurveTo(-.07, .13, -.03, .11); s.quadraticCurveTo(0, .17, .03, .11);
      s.quadraticCurveTo(.07, .13, .09, .08); s.quadraticCurveTo(.15, .06, .14, 0); s.closePath();
      const h = new THREE.Path(); h.absarc(0, .085, .022, 0, TAU, true); s.holes.push(h);
      mater.push(extrude(s, .02, .006, 2, 16).translate(0, .53, -.012));
      mater.push(torus(.05, .009, 10, 40).translate(0, .66, .0), sphere(.016, 12, 8).translate(0, .615, .012)); }
    /* the rings, each its own pivot: a flat band with a pointer */
    const rings = [.47, .38, .28].map((R, i) => { const band = torus(R, .009, 6, 96).scale(1, 1, .45);
      const ptr = new THREE.Shape(); ptr.moveTo(-.012, 0); ptr.lineTo(0, .05); ptr.lineTo(.012, 0); ptr.closePath();
      return merge([band, extrude(ptr, .004, .0015, 1, 2).translate(0, R + .004, -.002), sphere(.007, 10, 6).translate(0, R, .004)]); });
    /* the rete: the ecliptic (an off-centre ring), an outer ring, cross bars, star pointers */
    const rete = [torus(.44, .007, 6, 96), torus(.25, .01, 6, 72).translate(0, .11, 0)];
    for (let k = 0; k < 4; k++) { const a = k / 4 * TAU + Math.PI / 4; rete.push(rbox(.88, .012, .006, .002).rotateZ(a)); }
    const stars = [[.32, .3], [.38, 1.2], [.3, 2.1], [.4, 2.8], [.34, 3.6], [.27, 4.3], [.39, 5.0], [.31, 5.7], [.36, .9], [.22, 3.1]];
    for (const [r, a] of stars) { const s = new THREE.Shape(); s.moveTo(0, -.03); s.quadraticCurveTo(.018, .0, 0, .045); s.quadraticCurveTo(-.006, .01, -.012, .012); s.quadraticCurveTo(-.01, -.01, 0, -.03);
      rete.push(extrude(s, .004, .0015, 1, 6).rotateZ(a - Math.PI / 2).translate(Math.cos(a) * r, Math.sin(a) * r, -.002));
      rete.push(tube([V3(Math.cos(a) * (r - .03), Math.sin(a) * (r - .03), 0), V3(Math.cos(a + .2) * (r - .09), Math.sin(a + .2) * (r - .09), 0), V3(Math.cos(a + .1) * .25, Math.sin(a + .1) * .25 + .05, 0)], .004, 16, 5)); }
    const pin = [cyl(.016, .016, .05, 16).rotateX(Math.PI / 2).translate(0, 0, .03), sphere(.022, 16, 10).scale(1, 1, .6).translate(0, 0, .058)];
    return {
      nodes: [
        { name: "mater", parts: [{ mat: "brass", geo: merge(mater) }, { mat: "gold", geo: merge([...limb, ...pin]) }] },
        { name: "ring0", pos: [0, 0, .035], parts: [{ mat: "gold", geo: rings[0] }] },
        { name: "ring1", pos: [0, 0, .047], parts: [{ mat: "gold", geo: rings[1] }] },
        { name: "ring2", pos: [0, 0, .059], parts: [{ mat: "gold", geo: rings[2] }] },
        { name: "rete", pos: [0, 0, .07], parts: [{ mat: "gold", geo: merge(rete) }] },
      ],
    };
  },
};

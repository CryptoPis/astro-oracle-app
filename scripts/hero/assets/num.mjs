/* The astrolabe on the wall (station "num"), a turned object with real depth (bug 3f, 2026-10-22: it read as a flat
   sticker: every layer lay within 7 cm of a 1.1 m disc, the rings were hairlines and all one gold).
   - the mater: a thick dark-brass disc, turned: a bevelled rim, a raised limb 2.6 cm above a recessed field, the limb's
     scale cut as ticks (no numerals: geometry only), a step down into the field;
   - the tympan: a plate standing on the field with engraved circles (tropics, equator, horizon arcs);
   - three turning rings (nodes "ring0", "ring1", "ring2": room.js turns them to the person's numbers): flat polished
     bands at three heights with pointers, so they shade each other;
   - the rete (node "rete"): openwork standing on posts over everything: the ecliptic, bars, flame-shaped star pointers;
   - the pin and its wedge, the crowned throne with its shackle ring.
   All of it leans 5° off the wall from the shackle (node "lean"), as a heavy disc hung on a ring does, so its face
   catches the candlelight unevenly. The disc faces +z (the room), the wall 0.1 m behind (z -0.1), the centre at the
   station group's origin (1.85 m up). */
import { THREE, TAU, V3, merge, sphere, torus, tube, lathe, cyl, rbox, extrude } from "../lib/geo.mjs";
import { wallPlane } from "../lib/bake.mjs";

const face = (g) => g.rotateX(Math.PI / 2);   // a lathe turned round y, laid flat facing the room (its height becomes +z)
/* a flat band (annulus) of mean radius R, half-width w, thickness t, its section slightly rounded */
const band = (R, w, t, seg = 80) => face(lathe([[R - w, 0], [R + w, 0], [R + w + .0012, t * .5], [R + w, t], [R - w, t], [R - w - .0012, t * .5], [R - w, 0]], seg));

export default {
  name: "num", station: "num", mats: ["gold"], contact: false,
  bake: { extra: [wallPlane(-.1, 3, 0)], lights: [{ pos: V3(.35, 1.4, 5.2), w: .85 }, { pos: V3(-1.6, .6, 3), w: .3 }], aoDist: .09 },
  build() {
    const mater = [], limb = [], tymp = [], engr = [];
    /* the mater, turned: back, bevelled rim, the limb raised over a recessed field */
    mater.push(face(lathe([[0, -.035], [.548, -.035], [.562, -.028], [.566, -.014], [.564, .004], [.556, .016], [.548, .024], [.538, .027],
      [.478, .027], [.47, .025], [.465, .018], [.462, .008], [.456, .003], [.448, .001], [0, .001]], 96)));
    for (const [R, r] of [[.551, .0035], [.474, .0028]]) mater.push(torus(R, r, 6, 96).translate(0, 0, .027));   // beads at the limb's edges
    for (let i = 0; i < 72; i++) { const a = i / 72 * TAU, long = i % 6 === 0, L = long ? .05 : .026;   // the scale: radial cuts across the limb
      limb.push(new THREE.BoxGeometry(.0042, L, .004).rotateZ(a).translate(-Math.sin(a) * (.535 - L / 2), Math.cos(a) * (.535 - L / 2), .0285)); }
    for (let i = 0; i < 24; i++) { const a = (i + .5) / 24 * TAU; limb.push(sphere(.0055, 8, 6).translate(Math.cos(a) * .487, Math.sin(a) * .487, .029)); }
    /* the tympan: a plate on the field with engraved circles and horizon arcs */
    tymp.push(face(lathe([[0, .001], [.44, .001], [.444, .006], [.442, .011], [.436, .013], [0, .013]], 72)));
    for (const R of [.17, .28, .39]) engr.push(torus(R, .0022, 5, 80).translate(0, 0, .013));
    for (let k = 1; k <= 4; k++) { const R = .18 + k * .045, c = -.16 - k * .02; engr.push(torus(R, .0016, 4, 40, Math.PI * .7).rotateZ(Math.PI * .15).translate(0, c, .013)); }
    for (let k = 0; k < 12; k++) { const a = k / 12 * TAU; engr.push(new THREE.BoxGeometry(.0024, .25, .0024).translate(0, .29, 0).rotateZ(a).translate(0, 0, .0135)); }
    /* the throne: a lobed crown over the disc, a hole for the shackle; the shackle ring and its peg in the wall */
    { const s = new THREE.Shape(); s.moveTo(-.15, 0); s.quadraticCurveTo(-.16, .065, -.095, .085); s.quadraticCurveTo(-.075, .135, -.032, .115); s.quadraticCurveTo(0, .18, .032, .115);
      s.quadraticCurveTo(.075, .135, .095, .085); s.quadraticCurveTo(.16, .065, .15, 0); s.closePath();
      const h = new THREE.Path(); h.absarc(0, .09, .023, 0, TAU, true); s.holes.push(h);
      mater.push(extrude(s, .03, .008, 3, 20).translate(0, .53, -.026));
      mater.push(sphere(.017, 14, 10).translate(0, .62, .012)); }
    const shackle = [torus(.052, .01, 12, 48).translate(0, .67, -.004), cyl(.012, .016, .1, 12).rotateX(Math.PI / 2).translate(0, .705, -.05)];
    /* the rings: polished bands at three heights over the plate, each with a pointer and a knob */
    const ringGeo = (R) => { const ptr = new THREE.Shape(); ptr.moveTo(-.014, 0); ptr.quadraticCurveTo(-.004, .03, 0, .058); ptr.quadraticCurveTo(.004, .03, .014, 0); ptr.closePath();
      return merge([band(R, .011, .007), extrude(ptr, .005, .0015, 1, 6).translate(0, R + .006, .001), sphere(.009, 12, 8).scale(1, 1, .7).translate(0, R, .009)]); };
    /* the rete: openwork on four posts over everything: the ecliptic (off centre), an outer ring, bars, star pointers */
    const rete = [band(.43, .009, .008), band(.245, .012, .008).translate(0, .105, 0)];
    for (let k = 0; k < 4; k++) { const a = k / 4 * TAU + Math.PI / 4; rete.push(rbox(.86, .016, .008, .003).rotateZ(a).translate(0, 0, .004));
      rete.push(cyl(.006, .008, .036, 8).rotateX(Math.PI / 2).translate(Math.cos(a) * .4, Math.sin(a) * .4, -.016)); }   // posts down to the plate
    const stars = [[.32, .3], [.38, 1.2], [.3, 2.1], [.4, 2.8], [.34, 3.6], [.27, 4.3], [.39, 5.0], [.31, 5.7], [.36, .9], [.22, 3.1]];
    for (const [r, a] of stars) { const s = new THREE.Shape(); s.moveTo(0, -.032); s.quadraticCurveTo(.02, .0, 0, .05); s.quadraticCurveTo(-.007, .012, -.013, .013); s.quadraticCurveTo(-.011, -.011, 0, -.032);
      rete.push(extrude(s, .006, .002, 1, 6).rotateZ(a - Math.PI / 2).translate(Math.cos(a) * r, Math.sin(a) * r, .001));
      rete.push(tube([V3(Math.cos(a) * (r - .03), Math.sin(a) * (r - .03), .004), V3(Math.cos(a + .2) * (r - .09), Math.sin(a + .2) * (r - .09), .004), V3(Math.cos(a + .1) * .25, Math.sin(a + .1) * .25 + .05, .004)], .0045, 16, 6)); }
    const pin = [cyl(.02, .02, .09, 20).rotateX(Math.PI / 2).translate(0, 0, .035), sphere(.026, 18, 12).scale(1, 1, .6).translate(0, 0, .082),
      rbox(.07, .016, .014, .004).translate(.03, 0, .072)];   // the pin, its knob and the wedge ("the horse")
    return {
      nodes: [
        { name: "lean", pos: [0, .67, 0], rot: [-.085, 0, 0], parts: [{ mat: "gold", geo: merge(shackle) }] },
        { name: "mater", parent: "lean", pos: [0, -.67, 0], parts: [{ mat: "brass", geo: merge(mater) }, { mat: "gold", geo: merge(limb) }, { mat: "brass", geo: merge(tymp) }, { mat: "gold", geo: merge([...engr, ...pin]) }] },
        { name: "ring0", parent: "mater", pos: [0, 0, .03], parts: [{ mat: "gold", geo: ringGeo(.5) }] },
        { name: "ring1", parent: "mater", pos: [0, 0, .021], parts: [{ mat: "gold", geo: ringGeo(.375) }] },
        { name: "ring2", parent: "mater", pos: [0, 0, .03], parts: [{ mat: "gold", geo: ringGeo(.275) }] },
        { name: "rete", parent: "mater", pos: [0, 0, .052], parts: [{ mat: "gold", geo: merge(rete) }] },
      ],
    };
  },
};

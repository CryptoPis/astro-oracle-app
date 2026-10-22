/* The tarot table (station "tarot"): a round oak top with a moulded edge on a turned pedestal and three cabriole legs
   with claw-and-ball feet; a violet velvet cloth draped over it with a gold fringe band; the deck (node "deck": 22
   cards with thickness and gilded edges, the back on top); a brass chamberstick with a dripping candle; the casket of
   revealed cards (node "box", its lid node "lid"). Same measures as room.js: top at 0.825, cloth surface 0.836,
   deck at (0, 0.856, 0.02), candle at (0.25, 0.836, -0.33), casket at (-0.25, 0.836, -0.3) turned 0.35. */
import { THREE, TAU, V3, rng, rbox, merge, sphere, torus, tube, cyl, lathe, cabriole, waxCandle, drapedCloth, boxUV, extrude, rrect } from "../lib/geo.mjs";
import { floorPlane } from "../lib/bake.mjs";

const TOP = .836;
export default {
  name: "tarot", station: "tarot", mats: ["oak", "gold", "velvet", "wax", "cardBack"],
  bake: { extra: [floorPlane(0)], lights: [{ pos: V3(.25, .99, -.33), w: .55, range: 1.6 }, { pos: V3(0, 3.1, 2.7), w: .7 }], aoDist: .25 },
  build() {
    const rnd = rng(19), wood = [], gold = [], cloth = [], wax = [], deckEdge = [], deckTop = [], box = [], boxGold = [], lid = [], lidGold = [];
    /* the top: a disc with an ogee edge, an apron ring under it */
    wood.push(boxUV(lathe([[0, .776], [.6, .776], [.615, .782], [.622, .795], [.618, .806], [.624, .816], [.62, .825], [0, .825]], 72), 1.4));
    wood.push(lathe([[.5, .70], [.53, .705], [.535, .77], [.5, .776]], 64));
    /* the pedestal: a turned baluster with knops and rings, from the legs' block up to the top */
    wood.push(lathe([[0, .17], [.085, .17], [.09, .2], [.075, .23], [.06, .27], [.072, .3], [.082, .33], [.07, .36], [.05, .42], [.046, .52], [.056, .56], [.07, .6],
      [.058, .64], [.046, .67], [.05, .7], [.07, .72], [.09, .74], [.11, .76], [0, .776]], 40));
    for (const y of [.33, .6]) gold.push(torus(.074 + (y > .5 ? -.004 : .008), .004, 8, 48).rotateX(Math.PI / 2).translate(0, y, 0));
    /* three cabriole legs, claw-and-ball feet */
    for (let i = 0; i < 3; i++) { const a = i / 3 * TAU + Math.PI / 6, out = V3(Math.cos(a), 0, Math.sin(a));
      wood.push(cabriole(V3(out.x * .06, .24, out.z * .06), out, .215, .3, .028)); }
    /* the cloth: draped over the top, a gold band along the hem */
    const drape = drapedCloth(.635, .17, 13, 5).translate(0, TOP, 0); cloth.push(drape);
    { const p = drape.attributes.position, seg = 160, rings = 26, pts = []; for (let j = 0; j <= seg; j++) { const k = rings * (seg + 1) + j; pts.push(V3(p.getX(k), p.getY(k) + .006, p.getZ(k))); }
      gold.push(tube(pts, .004, 320, 6, false)); }
    /* the deck: 22 cards, each a thin slab with gilded edges, a little out of line; the top card's back is a plane */
    /* the deck: one block whose four sides are ridged card by card (22 cards, 1.8 mm each), gilded; the back on top */
    const W = .13, H = .2, th = .0018, N = 22, DH = N * th;
    { const g = new THREE.BoxGeometry(W, DH, H, 1, N * 2, 1), p = g.attributes.position, n = g.attributes.normal;
      for (let i = 0; i < p.count; i++) { if (Math.abs(n.getY(i)) > .5) continue; const y = p.getY(i) + DH / 2, k = Math.abs(Math.sin(y / th * Math.PI)) * .0007 + (Math.floor(y / th) % 3) * .0002;
        if (Math.abs(n.getX(i)) > .5) p.setX(i, p.getX(i) - Math.sign(p.getX(i)) * k); else p.setZ(i, p.getZ(i) - Math.sign(p.getZ(i)) * k); }
      g.computeVertexNormals(); g.translate(0, .002 + DH / 2, 0); deckEdge.push(boxUV(g, 1)); }
    { const g = new THREE.PlaneGeometry(W - .008, H - .008).rotateX(-Math.PI / 2).translate(0, .002 + DH + .0003, 0); deckTop.push(g); }
    /* the chamberstick: a saucer with a rolled rim, a socket, a ring handle; the candle with drips */
    const cx = .25, cz = -.33;
    gold.push(lathe([[0, 0], [.058, 0], [.062, .004], [.06, .01], [.052, .008], [.03, .006], [.018, .008], [.016, .03], [.02, .034], [.018, .036], [0, .036]], 48).translate(cx, TOP, cz));
    gold.push(torus(.018, .004, 8, 24).rotateZ(Math.PI / 2).translate(cx + .068, TOP + .012, cz));
    wax.push(waxCandle(.12, .017, 3, 4).translate(cx, TOP + .022, cz));
    /* the casket: a carved box on four bun feet, brass corners, a domed lid with an inlaid star */
    { const w = .17, d = .115, h = .05;
      box.push(rbox(w, h, d, .004).translate(0, .006 + h / 2, 0), rbox(w + .01, .008, d + .01, .003).translate(0, .01, 0));
      for (const [x, z] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) { boxGold.push(sphere(.009, 12, 8).scale(1, .7, 1).translate(x * (w / 2 - .01), .005, z * (d / 2 - .01)));
        boxGold.push(rbox(.022, h * .9, .003, .001).translate(x * (w / 2 - .011), .006 + h / 2, z * (d / 2 + .0015)), rbox(.003, h * .9, .022, .001).translate(x * (w / 2 + .0015), .006 + h / 2, z * (d / 2 - .011))); }
      boxGold.push(rbox(.024, .03, .004, .001).translate(0, .006 + h * .62, d / 2 + .002));
      lid.push(rbox(w + .008, .012, d + .008, .004).translate(0, .006, 0));
      lid.push(lathe([[0, .012], [.05, .012], [.056, .016], [.05, .024], [0, .026]], 40).scale(1.5, 1, 1));
      const star = new THREE.Shape(); for (let i = 0; i < 16; i++) { const a = i / 16 * TAU - Math.PI / 2, r = i % 2 ? .009 : .022; star[i ? "lineTo" : "moveTo"](Math.cos(a) * r, Math.sin(a) * r); } star.closePath();
      lidGold.push(extrude(star, .0015, .0006, 1, 4).rotateX(-Math.PI / 2).translate(0, .0262, 0), sphere(.004, 10, 6).translate(0, .029, 0));
      lidGold.push(rbox(w + .012, .004, d + .012, .0015).translate(0, .0005, 0)); }
    return {
      bakePose: {},
      nodes: [
        { name: "table", parts: [{ mat: "oak", geo: merge(wood) }, { mat: "gold", geo: merge(gold) }, { mat: "velvet", geo: merge(cloth.map((g) => boxUV(g, 3))) }, { mat: "wax", geo: merge(wax) }] },
        { name: "deck", pos: [0, TOP, .02], parts: [{ mat: "gold", geo: merge(deckEdge) }, { mat: "cardBack", geo: merge(deckTop) }] },
        { name: "box", pos: [-.25, TOP, -.3], rot: [0, .35, 0], parts: [{ mat: "oak", geo: merge(box) }, { mat: "gold", geo: merge(boxGold) }] },
        { name: "lid", parent: "box", pos: [0, .056, 0], parts: [{ mat: "oak", geo: merge(lid) }, { mat: "gold", geo: merge(lidGold) }] },
      ],
    };
  },
};

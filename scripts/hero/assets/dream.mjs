/* The book of dreams (station "dream"): an oak lectern (octagonal plinth, turned column, a slanted desk with a lip and
   carved brackets), the open book on it (leather covers, two page blocks curving into the spine, the open pages,
   a velvet ribbon), a glass inkwell with a brass collar and the quill. Same measures as room.js: the desk (node
   "desk") pivots at (0, 1.0, 0), tilted 0.42 about x; the quill (node "quill") stands in the inkwell at (0.26, 0.07,
   -0.14) in the desk's space, turned (-0.5, 0, -0.35). The open pages carry the material "pages" (room.js lights them
   while a dream is being read). */
import { THREE, TAU, V3, merge, sphere, tube, lathe, rbox, cyl, boxUV, extrude } from "../lib/geo.mjs";
import { floorPlane } from "../lib/bake.mjs";

export default {
  name: "dream", station: "dream", mats: ["oak", "leather", "parchment", "gold"],
  bake: { extra: [floorPlane(0)], lights: [{ pos: V3(0, 3.1, 2.9), w: .85 }, { pos: V3(-.9, 2.2, 1.4), w: .3 }], aoDist: .2 },
  build() {
    const wood = [], gold = [];
    wood.push(boxUV(lathe([[0, 0], [.27, 0], [.27, .03], [.25, .042], [.24, .06], [0, .06]], 8, Math.PI / 8), 1.4));
    wood.push(lathe([[.13, .06], [.12, .08], [.09, .1], [.06, .13], [.05, .2], [.065, .23], [.075, .25], [.06, .27], [.045, .32], [.04, .7], [.055, .74], [.065, .76],
      [.05, .78], [.045, .86], [.07, .9], [.1, .93], [.11, .95], [0, .95]], 32));
    gold.push(...[.25, .76].map((y) => new THREE.TorusGeometry(y > .5 ? .066 : .076, .004, 8, 40).rotateX(Math.PI / 2).translate(0, y, 0)));
    /* the desk, in its pivot's space (tilted by the node) */
    const desk = [], book = [], pages = [], block = [], deskGold = [], ribbon = [], glass = [];
    desk.push(rbox(.68, .03, .48, .006), rbox(.68, .03, .016, .004).translate(0, .022, .232));
    for (const x of [-.2, .2]) { const s = new THREE.Shape(); s.moveTo(-.12, 0); s.quadraticCurveTo(-.02, -.02, 0, -.11); s.quadraticCurveTo(.03, -.04, .12, 0); s.closePath();
      desk.push(extrude(s, .025, .003, 1, 8).rotateY(Math.PI / 2).translate(x - .0125, -.015, 0)); }
    book.push(rbox(.62, .012, .42, .004).translate(0, .021, 0));
    book.push(new THREE.CylinderGeometry(.022, .022, .42, 16, 1, false, 0, Math.PI).rotateX(Math.PI / 2).rotateZ(Math.PI).translate(0, .03, 0));   // the spine under the gutter
    for (const sgn of [-1, 1]) { const g = new THREE.BoxGeometry(.28, .03, .39, 14, 1, 1), p = g.attributes.position;   // a page block, sinking to the spine
      for (let i = 0; i < p.count; i++) { const u = (p.getX(i) + .14) / .28, k = sgn < 0 ? u : 1 - u; if (p.getY(i) > 0) p.setY(i, p.getY(i) - Math.pow(Math.max(0, k - .55) / .45, 2) * .02); }
      g.computeVertexNormals(); block.push(boxUV(g.translate(sgn * .145, .042, 0), 6));
      const pg = new THREE.PlaneGeometry(.27, .37, 20, 1), q = pg.attributes.position;   // the open page, curling up from the spine
      for (let i = 0; i < q.count; i++) { const x = q.getX(i), u = (x + .135) / .27, curl = sgn < 0 ? u : 1 - u; q.setZ(i, Math.sin(Math.min(1, curl * 1.2) * Math.PI * .5) * .03 - Math.pow(Math.max(0, curl - .6) / .4, 2) * .02); }
      pg.computeVertexNormals(); pg.rotateX(-Math.PI / 2).translate(sgn * .14, .058, 0); pages.push(pg); }
    for (const [x, z] of [[-.3, -.2], [.3, -.2], [-.3, .2], [.3, .2]]) deskGold.push(rbox(.035, .004, .035, .0015).translate(x, .0285, z));   // corner guards on the cover
    ribbon.push(new THREE.PlaneGeometry(.012, .2, 1, 8).rotateX(-Math.PI / 2 + .9).translate(.0, .05, .2));
    glass.push(lathe([[0, 0], [.032, 0], [.036, .01], [.036, .035], [.03, .045], [.014, .05], [.012, .058], [0, .058]], 24).translate(.26, .015, -.14));
    deskGold.push(lathe([[.012, .052], [.017, .054], [.017, .062], [.012, .064]], 24).translate(.26, .015, -.14));
    /* the quill, in its own node's space: a shaft and a curved vane of barbs */
    const quill = [], vane = [];
    quill.push(tube([V3(0, -.03, 0), V3(0, .1, .004), V3(0, .24, .012)], .0024, 16, 6));
    { const s = new THREE.Shape(); s.moveTo(0, .05); s.quadraticCurveTo(.034, .11, .02, .25); s.quadraticCurveTo(.004, .2, 0, .19); s.quadraticCurveTo(-.012, .2, -.014, .24); s.quadraticCurveTo(-.026, .12, 0, .05);
      const g = new THREE.ShapeGeometry(s, 12), p = g.attributes.position;
      for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i); p.setZ(i, .012 * (y / .25) ** 2 + Math.abs(x) * .3 + Math.sin(y * 160) * .0006); }
      g.computeVertexNormals(); vane.push(boxUV(g, 20)); }
    return {
      nodes: [
        { name: "lectern", parts: [{ mat: "oak", geo: merge(wood) }, { mat: "gold", geo: merge(gold) }] },
        { name: "desk", pos: [0, 1.0, 0], rot: [.42, 0, 0], parts: [{ mat: "oak", geo: merge(desk) }, { mat: "leather", geo: merge(book) }, { mat: "parchment", geo: merge(block) },
          { mat: "pages", geo: merge(pages) }, { mat: "gold", geo: merge(deskGold) }, { mat: "velvet", geo: merge(ribbon) }, { mat: "glass", geo: merge(glass) }] },
        { name: "quill", parent: "desk", pos: [.26, .07, -.14], rot: [-.5, 0, -.35], parts: [{ mat: "feather", geo: merge([...quill, ...vane]) }] },
      ],
    };
  },
};

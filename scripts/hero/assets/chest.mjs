/* The gift chest (station "gift"): a planked oak body on a plinth, gilt straps with rivets, corner brackets, side
   handles, an ornate lock plate; the domed lid of curved slats on its hinge at the back (node "lid", the stage turns
   it about x). Inside: a tufted violet velvet lining, a mound of gold coins and a few cut stones (seen when it opens).
   Same measures as the procedural chest in room.js: 0.52 x 0.34, body 0.27 high, lid rise 0.15. */
import { THREE, TAU, V3, rng, rbox, merge, sphere, torus, tube, cyl, extrude, boxUV } from "../lib/geo.mjs";
import { floorPlane } from "../lib/bake.mjs";

const Wc = .52, Dc = .34, Hc = .27, R = .15, T = .022, Y0 = .035;

export default {
  name: "chest", station: "gift", mats: ["oak", "gold", "iron", "velvet", "coin", "gem"],
  bake: { extra: [floorPlane(0)], lights: [{ pos: V3(0, 3.1, 2.8), w: .9 }, { pos: V3(-1.2, 2.2, 1.6), w: .35 }], aoDist: .22 },
  build() {
    const rnd = rng(7), body = [], gold = [], iron = [], velvet = [], coins = [], gems = [];
    const h = Hc - Y0;
    /* plinth and the planked walls (three planks per side, a hairline gap between them) */
    body.push(rbox(Wc + .04, .035, Dc + .04, .006).translate(0, .0175, 0));
    const ph = h / 3;
    for (let k = 0; k < 3; k++) { const y = Y0 + ph * (k + .5), hh = ph - .0025;
      body.push(rbox(Wc, hh, T, .004).translate(0, y, Dc / 2 - T / 2), rbox(Wc, hh, T, .004).translate(0, y, -Dc / 2 + T / 2));
      body.push(rbox(T, hh, Dc - 2 * T, .004).translate(Wc / 2 - T / 2, y, 0), rbox(T, hh, Dc - 2 * T, .004).translate(-Wc / 2 + T / 2, y, 0)); }
    body.push(rbox(Wc - 2 * T, .012, Dc - 2 * T, .002).translate(0, Y0 + .006, 0));
    /* the lining: five inward faces, tufted (buttons pulled in on a grid, the cloth puffing between) */
    const wi = Wc - 2 * T - .002, di = Dc - 2 * T - .002, hi = h - .02, yb = Y0 + .0125;
    const tuft = (g, a, b, depth) => { const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const u = p.getX(i) / a, v = p.getY(i) / b;
      const d = (Math.cos(u * Math.PI * 6) * Math.cos(v * Math.PI * 4) * .5 + .5) * depth * Math.cos(u * Math.PI) * Math.cos(v * Math.PI); p.setZ(i, p.getZ(i) + d); } g.computeVertexNormals(); return g; };
    velvet.push(tuft(new THREE.PlaneGeometry(wi, di, 24, 16), wi, di, .006).rotateX(-Math.PI / 2).translate(0, yb, 0));
    velvet.push(tuft(new THREE.PlaneGeometry(wi, hi, 24, 12), wi, hi, .005).rotateY(Math.PI).translate(0, yb + hi / 2, di / 2));
    velvet.push(tuft(new THREE.PlaneGeometry(wi, hi, 24, 12), wi, hi, .005).translate(0, yb + hi / 2, -di / 2));
    velvet.push(tuft(new THREE.PlaneGeometry(di, hi, 16, 12), di, hi, .005).rotateY(Math.PI / 2).translate(-wi / 2, yb + hi / 2, 0));
    velvet.push(tuft(new THREE.PlaneGeometry(di, hi, 16, 12), di, hi, .005).rotateY(-Math.PI / 2).translate(wi / 2, yb + hi / 2, 0));
    velvet.forEach((g) => boxUV(g, 4));
    /* the treasure: a mound of coins, a few stones */
    const coinG = cyl(.0105, .0105, .0022, 12);
    for (let i = 0; i < 74; i++) { const a = rnd() * TAU, r = Math.sqrt(rnd()) * .95, x = Math.cos(a) * r * wi * .46, z = Math.sin(a) * r * di * .44;
      const mound = .055 * (1 - r * r) + .004, y = yb + .003 + rnd() * mound;
      coins.push(coinG.clone().rotateX((rnd() - .5) * 1.4).rotateZ((rnd() - .5) * 1.4).translate(x, y, z)); }
    coinG.dispose();
    for (let i = 0; i < 7; i++) { const a = rnd() * TAU, r = Math.sqrt(rnd()) * .7;
      gems.push(new THREE.OctahedronGeometry(.009 + rnd() * .004, 0).scale(1, .7, 1).rotateY(rnd() * 3).translate(Math.cos(a) * r * wi * .4, yb + .03 + rnd() * .03, Math.sin(a) * r * di * .4)); }
    /* gilt straps (front and back), the rim band, the corner brackets, rivets */
    const rivet = (x, y, z) => gold.push(sphere(.0055, 8, 5).scale(1, 1, .6).translate(x, y, z));
    for (const x of [-.165, .165]) for (const s of [1, -1]) { iron.push(rbox(.04, h + .012, .008, .002).translate(x, Y0 + h / 2, s * (Dc / 2 + .004)));
      for (let i = 0; i < 4; i++) { rivet(x - .012, Y0 + .03 + i * .062, s * (Dc / 2 + .009)); rivet(x + .012, Y0 + .03 + i * .062, s * (Dc / 2 + .009)); } }
    iron.push(rbox(Wc + .01, .022, .006, .002).translate(0, Hc - .013, Dc / 2 + .003), rbox(Wc + .01, .022, .006, .002).translate(0, Hc - .013, -Dc / 2 - .003));
    iron.push(rbox(.006, .022, Dc + .01, .002).translate(Wc / 2 + .003, Hc - .013, 0), rbox(.006, .022, Dc + .01, .002).translate(-Wc / 2 - .003, Hc - .013, 0));
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
      gold.push(rbox(.034, h * .94, .006, .002).translate(sx * (Wc / 2 - .017), Y0 + h / 2, sz * (Dc / 2 + .004)));
      gold.push(rbox(.006, h * .94, .034, .002).translate(sx * (Wc / 2 + .004), Y0 + h / 2, sz * (Dc / 2 - .017)));
      for (const y of [Y0 + .025, Hc - .045]) { rivet(sx * (Wc / 2 - .017), y, sz * (Dc / 2 + .009)); } }
    /* side handles: a ring hanging from a plate */
    for (const sx of [-1, 1]) { gold.push(rbox(.006, .04, .05, .002).translate(sx * (Wc / 2 + .005), .19, 0));
      gold.push(torus(.032, .0055, 10, 40).rotateY(Math.PI / 2).translate(sx * (Wc / 2 + .013), .162, 0)); }
    /* the lock: a shield with a scalloped top and a keyhole, proud of the front */
    { const s = new THREE.Shape(), w = .045, hh = .075; s.moveTo(-w, hh * .4);
      s.quadraticCurveTo(-w * .55, hh * .66, 0, hh * .5); s.quadraticCurveTo(w * .55, hh * .66, w, hh * .4);
      s.lineTo(w, -hh * .05); s.quadraticCurveTo(w * .9, -hh * .45, 0, -hh * .64); s.quadraticCurveTo(-w * .9, -hh * .45, -w, -hh * .05); s.lineTo(-w, hh * .4);
      const hole = new THREE.Path(); hole.absarc(0, .012, .0085, -1.08, Math.PI + 1.08, false); hole.lineTo(-.007, -.02); hole.lineTo(.007, -.02); hole.closePath(); s.holes.push(hole);
      gold.push(extrude(s, .006, .0025, 2, 12).translate(0, Hc - .06, Dc / 2 + .008));
      iron.push(cyl(.011, .011, .004, 16).rotateX(Math.PI / 2).translate(0, Hc - .052, Dc / 2 + .007), rbox(.014, .03, .004, .001).translate(0, Hc - .07, Dc / 2 + .007)); }
    /* the lid, in its hinge's space: z 0 (hinge) .. Dc (front), the arch rises R */
    const lid = [], lidGold = [], lidIron = [], lidVel = [];
    const arc = (a, rIn = 0) => [(Math.sin(a) * (R - rIn)), Dc / 2 - Math.cos(a) * (Dc / 2 - rIn)];   // [y, z]
    const K = 8, th = .018;
    for (let k = 0; k < K; k++) { const a0 = k / K * Math.PI, a1 = (k + 1) / K * Math.PI, am = (a0 + a1) / 2;
      const [y0, z0] = arc(a0), [y1, z1] = arc(a1), len = Math.hypot(y1 - y0, z1 - z0), ang = Math.atan2(y1 - y0, z1 - z0);
      const [ym, zm] = arc(am, th / 2);
      lid.push(rbox(Wc - .004, th, len - .002, .003).rotateX(-ang).translate(0, ym, zm)); }
    { const s = new THREE.Shape(); s.moveTo(0, 0); for (let i = 1; i <= 24; i++) { const [y, z] = arc(i / 24 * Math.PI); s.lineTo(z, y); } s.lineTo(0, 0);
      const cap = extrude(s, .02, .003, 2, 12).rotateY(-Math.PI / 2);
      lid.push(cap.clone().translate(Wc / 2 - .002, 0, 0), cap.translate(-Wc / 2 + .022, 0, 0)); }
    lid.push(rbox(Wc, .02, .02, .003).translate(0, .01, .01), rbox(Wc, .02, .02, .003).translate(0, .01, Dc - .01));
    { const pos = [], uv = [], idx = [], nu = 20, na = 24, w = Wc - .045;   // the lid's lining: the inside of the arch
      for (let i = 0; i <= na; i++) for (let j = 0; j <= nu; j++) { const a = i / na * Math.PI, [y, z] = arc(a, th + .002), x = (j / nu - .5) * w;
        pos.push(x, y, z); uv.push(x * 4, a * R * 4); }
      for (let i = 0; i < na; i++) for (let j = 0; j < nu; j++) { const a = i * (nu + 1) + j, b = a + nu + 1; idx.push(a, b, a + 1, a + 1, b, b + 1); }
      const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
      const n = g.attributes.normal; if (n.getY((na / 2) * (nu + 1) + nu / 2) > 0) { for (let i = 0; i < idx.length; i += 3) [idx[i + 1], idx[i + 2]] = [idx[i + 2], idx[i + 1]]; g.setIndex(idx); g.computeVertexNormals(); }   // face down, into the chest
      lidVel.push(g); }
    for (const x of [-.165, .165]) { const pts = []; for (let i = 0; i <= 24; i++) { const [y, z] = arc(i / 24 * Math.PI, -.004); pts.push(V3(x, y, z)); }
      lidIron.push(tube(pts, .007, 48, 8).scale(3.2, 1, 1).translate(x * -2.2, 0, 0));
      for (let i = 1; i < 8; i++) { const [y, z] = arc(i / 8 * Math.PI, -.01); lidGold.push(sphere(.0055, 8, 5).translate(x, y, z)); } }
    lidGold.push(rbox(.03, .05, .006, .002).translate(0, -.012, Dc + .006));   // the hasp over the lock
    return {
      bakePose: { lid: [-1.9, 0, 0] },
      nodes: [
        { name: "body", parts: [{ mat: "oak", geo: merge(body) }, { mat: "iron", geo: merge(iron) }, { mat: "gold", geo: merge(gold) }] },
        { name: "inside", parts: [{ mat: "velvet", geo: merge(velvet) }, { mat: "coin", geo: merge(coins) }, { mat: "gem", geo: merge(gems) }] },
        { name: "lid", pos: [0, Hc, -Dc / 2], parts: [{ mat: "oak", geo: merge(lid) }, { mat: "iron", geo: merge(lidIron) }, { mat: "gold", geo: merge(lidGold) }, { mat: "velvet", geo: merge(lidVel) }] },
      ],
    };
  },
};

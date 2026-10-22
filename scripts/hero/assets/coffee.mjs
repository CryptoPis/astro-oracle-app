/* The coffee cup (station "coffee"): a small tilt-top oak table (a pie-crust edge, a turned column, three cabriole
   legs); a porcelain saucer with a gold rim; the cup (node "cup" at (0, 0.712, 0): the stage lifts and turns it over)
   in a tulip shape with a gold band and a scrolled handle, the coffee in it (node "coffee", uv 0..1: the stage paints
   its swirl on it); a copper cezve with a wooden handle beside the saucer. */
import { THREE, TAU, V3, merge, sphere, torus, tube, lathe, cabriole, rbox, boxUV } from "../lib/geo.mjs";
import { floorPlane } from "../lib/bake.mjs";

export default {
  name: "coffee", station: "coffee", mats: ["oak", "porcelain", "gold"],
  bake: { extra: [floorPlane(0)], lights: [{ pos: V3(0, 3.1, 2.8), w: .85 }, { pos: V3(-1, 2.1, 1.3), w: .3 }], aoDist: .15 },
  build() {
    const wood = [], gold = [], porc = [], cup = [], cupGold = [], copper = [];
    wood.push(boxUV(lathe([[0, .664], [.3, .664], [.318, .668], [.326, .678], [.323, .69], [.316, .698], [.306, .696], [.3, .692], [0, .692]], 72), 1.4));   // a flat top: planks across, not rays
    wood.push(lathe([[.06, .2], [.065, .23], [.048, .27], [.04, .4], [.052, .43], [.06, .45], [.05, .47], [.036, .52], [.032, .6], [.045, .63], [.06, .65], [.07, .664], [0, .664]], 32));
    for (let i = 0; i < 3; i++) { const t = i / 3 * TAU + Math.PI / 6, out = V3(Math.cos(t), 0, Math.sin(t)); wood.push(cabriole(V3(out.x * .045, .24, out.z * .045), out, .24, .24, .022)); }
    porc.push(lathe([[0, 0], [.045, 0], [.05, .003], [.1, .008], [.128, .015], [.137, .02], [.134, .022], [.124, .019], [.1, .013], [.05, .009], [0, .009]], 64).translate(0, .7, 0));
    gold.push(torus(.1355, .0018, 6, 96).rotateX(Math.PI / 2).translate(0, .7205, 0), torus(.06, .0015, 6, 64).rotateX(Math.PI / 2).translate(0, .709, 0));
    /* the cup, in its node's space (its foot at y 0) */
    cup.push(lathe([[0, 0], [.03, 0], [.032, .003], [.03, .006], [.036, .008], [.05, .02], [.058, .045], [.0615, .075], [.0625, .09], [.0612, .0925], [.0595, .09],
      [.058, .075], [.055, .045], [.047, .022], [.032, .012], [0, .01]], 64));
    cupGold.push(torus(.0622, .0016, 6, 96).rotateX(Math.PI / 2).translate(0, .086, 0), torus(.0315, .0014, 6, 64).rotateX(Math.PI / 2).translate(0, .004, 0));
    cup.push(tube([V3(.058, .075, 0), V3(.085, .082, 0), V3(.094, .06, 0), V3(.082, .036, 0), V3(.062, .028, 0), V3(.07, .022, 0), V3(.078, .03, 0)], .0055, 48, 8));
    const coffee = new THREE.CircleGeometry(.056, 40).rotateX(-Math.PI / 2).translate(0, .07, 0);
    /* the cezve: a copper pot narrowing to the neck, a lip, a long wooden handle */
    const cx = .2, cz = -.07;
    copper.push(lathe([[0, 0], [.032, 0], [.038, .01], [.038, .04], [.03, .062], [.027, .07], [.032, .078], [.034, .08], [0, .08]], 32).translate(cx, .7, cz));
    wood.push(rbox(.13, .012, .016, .005).rotateY(.5).translate(cx - .085, .76, cz + .05));
    return {
      nodes: [
        { name: "set", parts: [{ mat: "oak", geo: merge(wood) }, { mat: "gold", geo: merge(gold) }, { mat: "porcelain", geo: merge(porc) }, { mat: "copper", geo: merge(copper) }] },
        { name: "cup", pos: [0, .712, 0], parts: [{ mat: "porcelain", geo: merge(cup) }, { mat: "gold", geo: merge(cupGold) }] },
        { name: "coffee", parent: "cup", parts: [{ mat: "coffee", geo: coffee }] },
      ],
    };
  },
};

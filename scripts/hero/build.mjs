/* The oracle chamber's hero assets: generated, baked and compressed here, served from static/chamber/hero/.

     cd scripts/hero && npm install        (once; dev tools only, nothing here is deployed)
     node build.mjs                        all assets, the detail maps, the vendored glTF loader and the manifest
     node build.mjs chest tarot            only these assets (the maps and the manifest are refreshed as well)

   Every asset is built in its station's own space (the same metres as static/chamber/room.js), baked per vertex
   (lib/bake.mjs: ambient occlusion, the key light with shadows, edge wear), written as a meshopt-compressed GLB with
   geometry only (lib/glb.mjs). The look comes from the runtime's material library (static/chamber/hero.js) by material
   name, with the shared detail maps from lib/tex.mjs (512 px for High, 256 px for Medium).
   manifest.json lists every file with its size, so the runtime's budget (static/chamber/budget.js) can plan the
   downloads, and the tests can check the budget. */
import { mkdirSync, writeFileSync, readFileSync, statSync, readdirSync, rmSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import * as THREE from "three";
import { build as esbuild } from "esbuild";
import { bake } from "./lib/bake.mjs";
import { clean } from "./lib/geo.mjs";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { writeGLB } from "./lib/glb.mjs";
import { writeSet, MATERIALS } from "./lib/tex.mjs";
import { ASSETS } from "./assets/index.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), ROOT = join(HERE, "..", "..");
const OUT = join(ROOT, "static", "chamber", "hero"), TEX = join(OUT, "tex"), VENDOR = join(ROOT, "static", "vendor");
mkdirSync(TEX, { recursive: true });
const only = process.argv.slice(2);

/* the asset's node matrices (asset space), with the bake pose where one is given (a lid baked open, so its lining and
   the chest's inside get their occlusion as they will be seen) */
function matrices(nodes, pose = {}) {
  const out = new Map();
  const local = (n) => { const m = new THREE.Matrix4(), rot = pose[n.name] || n.rot || [0, 0, 0];
    return m.compose(new THREE.Vector3(...(n.pos || [0, 0, 0])), new THREE.Quaternion().setFromEuler(new THREE.Euler(...rot)), new THREE.Vector3(1, 1, 1)); };
  const byName = new Map(nodes.filter((n) => n.name).map((n) => [n.name, n]));
  const world = (n) => { if (out.has(n)) return out.get(n); const m = local(n); if (n.parent) m.premultiply(world(byName.get(n.parent))); out.set(n, m); return m; };
  nodes.forEach(world); return out;
}

async function buildAsset(def) {
  const t0 = Date.now(), asset = def.build();
  const mats = matrices(asset.nodes, asset.bakePose), parts = [];
  for (const n of asset.nodes) for (const p of n.parts) { p.geo = mergeVertices(clean(p.geo), 1e-6); parts.push({ geo: p.geo, matrix: mats.get(n) }); }   // welded first: each vertex is baked once
  bake(parts, def.bake || {});
  const verts = parts.reduce((a, p) => a + p.geo.attributes.position.count, 0), tris = parts.reduce((a, p) => a + (p.geo.index ? p.geo.index.count : p.geo.attributes.position.count) / 3, 0);
  const size = await writeGLB({ name: def.name, nodes: asset.nodes }, join(OUT, `${def.name}.glb`));
  const sizeM = await writeGLB({ name: def.name, nodes: asset.nodes }, join(OUT, `${def.name}-m.glb`), { ratio: def.mediumRatio || .28, error: .006 });
  console.log(`${def.name}: ${parts.length} parts, ${verts} vertices, ${tris} triangles, ${(size / 1024).toFixed(1)} KB (Medium ${(sizeM / 1024).toFixed(1)} KB), ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  return { verts, tris };
}

/* GLTFLoader + its BufferGeometryUtils + the meshopt decoder from three 0.160.0, one ES module that imports the
   vendored three.js (the import map the runtime does not have is replaced by a relative path) */
async function vendorLoader() {
  const entry = join(HERE, ".gltf-entry.mjs");
  writeFileSync(entry, `export { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";\nexport { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";\n`);
  // only the bare "three" is external (the vendored build next to it); its examples are bundled. Identifiers are kept:
  // the meshopt decoder builds its worker from its own function's source by name
  const three = { name: "three", setup(b) { b.onResolve({ filter: /^three$/ }, () => ({ path: "./three-0.160.0.module.min.js", external: true })); } };
  const r = await esbuild({ entryPoints: [entry], bundle: true, format: "esm", minifyWhitespace: true, minifySyntax: true, write: false, plugins: [three], legalComments: "eof", target: "es2019", absWorkingDir: HERE });
  rmSync(entry);
  const code = "/* three.js r160 GLTFLoader + BufferGeometryUtils (MIT, (c) 2010-2023 three.js authors, see three-LICENSE.txt) and the\n"
    + "   meshoptimizer decoder (MIT, (c) 2016-2023 Arseny Kapoulkine), bundled by scripts/hero/build.mjs */\n" + r.outputFiles[0].text;
  writeFileSync(join(VENDOR, "three-gltf-0.160.0.module.min.js"), code);
  console.log(`vendor: three-gltf-0.160.0.module.min.js ${(code.length / 1024).toFixed(1)} KB`);
}

const sizeOf = (f) => statSync(f).size, gz = (f) => gzipSync(readFileSync(f), { level: 9 }).length;

for (const S of [512, 256]) for (const m of Object.keys(MATERIALS)) await writeSet(m, S, TEX);
for (const def of ASSETS) if (!only.length || only.includes(def.name)) await buildAsset(def);
if (!only.length) await vendorLoader();

/* the manifest: per asset its station, file and size (raw and gzip, as the server sends it); per level the maps */
const files = (re) => readdirSync(TEX).filter((f) => re.test(f));
const entry = (path) => ({ path, bytes: sizeOf(join(OUT, path)), gzip: gz(join(OUT, path)) });
const manifest = {
  note: "generated by scripts/hero/build.mjs; sizes in bytes (gzip = what the server sends)",
  loader: { path: "../../vendor/three-gltf-0.160.0.module.min.js", bytes: sizeOf(join(VENDOR, "three-gltf-0.160.0.module.min.js")), gzip: gz(join(VENDOR, "three-gltf-0.160.0.module.min.js")) },
  assets: ASSETS.map((d) => ({ name: d.name, station: d.station, mats: d.mats, contact: d.contact !== false, high: entry(`${d.name}.glb`), medium: entry(`${d.name}-m.glb`) })),
  maps: Object.fromEntries([512, 256].map((S) => [S, files(new RegExp(`_${S}\\.webp$`)).map((f) => entry(`tex/${f}`))])),
};
writeFileSync(join(OUT, "manifest.json"), JSON.stringify(manifest, null, 1));
const tot = (lv, S) => manifest.assets.reduce((a, x) => a + x[lv].gzip, 0) + manifest.maps[S].reduce((a, x) => a + x.gzip, 0) + manifest.loader.gzip;
console.log(`manifest: ${manifest.assets.length} assets; High (512 maps) ${(tot("high", 512) / 1024).toFixed(0)} KB, Medium (256 maps) ${(tot("medium", 256) / 1024).toFixed(0)} KB (gzip, everything)`);

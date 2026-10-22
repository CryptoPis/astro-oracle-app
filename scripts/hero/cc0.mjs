/* Third-party CC0 models for Astro Room (dev tool): compresses a downloaded glTF into the room's runtime GLBs.
     node cc0.mjs <folder with the downloaded .gltf> <name>
   e.g. Poly Haven "treasure_chest" (CC0, https://polyhaven.com/a/treasure_chest), 1k glTF download ->
     static/chamber/hero/chest-cc0.glb (High: ~14k triangles, colour 1024 px, the other maps 512, WebP) and chest-cc0-m.glb (Medium: ~8k, 512 / 256).
   Steps: weld, simplify (meshoptimizer, the silhouette kept), dedup and prune, WebP textures, meshopt geometry
   compression. The downloads stay outside the repository; every model is listed with its source and licence in
   docs/ASSETS.md. */
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { dedup, prune, weld, simplify, textureCompress, meshopt } from "@gltf-transform/functions";
import { MeshoptEncoder, MeshoptSimplifier } from "meshoptimizer";
import sharp from "sharp";
import { resolve, dirname } from "node:path";
import { readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";

const [src, name] = process.argv.slice(2);
if (!src || !name) { console.error("usage: node cc0.mjs <folder> <name>"); process.exit(1); }
const OUT = resolve(dirname(fileURLToPath(import.meta.url)), "../../static/chamber/hero");
const gltf = readdirSync(src).find((f) => f.endsWith(".gltf"));
await MeshoptEncoder.ready; await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ "meshopt.encoder": MeshoptEncoder });

for (const [suffix, ratio, tex] of [["", .12, 1024], ["-m", .06, 512]]) {
  const doc = await io.read(resolve(src, gltf));
  await doc.transform(
    weld(),
    simplify({ simplifier: MeshoptSimplifier, ratio, error: .012 }),
    dedup(), prune(),
    textureCompress({ encoder: sharp, targetFormat: "webp", slots: /baseColor/, resize: [tex, tex], quality: 78 }),
    textureCompress({ encoder: sharp, targetFormat: "webp", slots: /^(?!baseColor)/, resize: [tex / 2, tex / 2], quality: 70 }),   // normal, occlusion/roughness/metal: half size
    meshopt({ encoder: MeshoptEncoder, level: "medium" }),
  );
  let tris = 0;
  for (const m of doc.getRoot().listMeshes()) for (const p of m.listPrimitives()) tris += (p.getIndices() ? p.getIndices().getCount() : p.getAttribute("POSITION").getCount()) / 3;
  const out = resolve(OUT, `${name}-cc0${suffix}.glb`);
  await io.write(out, doc);
  console.log(`${name}-cc0${suffix}.glb: ${Math.round(tris)} triangles, ${Math.round(statSync(out).size / 1024)} KB`);
}

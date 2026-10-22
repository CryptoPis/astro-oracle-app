/* Writing an asset as a compact GLB: geometry only (the runtime's material library gives the look by material name),
   indexed (welded), quantized (KHR_mesh_quantization) and meshopt-compressed (EXT_meshopt_compression).
   Layout: the asset's root node; every named node (a part that moves: a lid, the deck, the rings) is a pivot WITHOUT a
   mesh, its meshes are children. Quantization adds its own transform to the mesh nodes only, so the pivots the
   runtime turns stay exactly where they were made. */
import { Document, NodeIO, PropertyType } from "@gltf-transform/core";
import { EXTMeshoptCompression, KHRMeshQuantization } from "@gltf-transform/extensions";
import { weld, meshopt, prune, dedup, simplify } from "@gltf-transform/functions";
import { MeshoptEncoder, MeshoptSimplifier } from "meshoptimizer";
import * as THREE from "three";

/* asset: { name, nodes: [{ name, parent, pos: [x,y,z], rot: [x,y,z], parts: [{ mat, geo }] }] } (geo: non-indexed,
   position/normal/uv and _bake) */
/* ratio < 1: the Medium version, simplified by meshopt (about `ratio` of the triangles, within `error` of the shape) */
export async function writeGLB(asset, file, { ratio = 1, error = .002 } = {}) {
  const doc = new Document(), buf = doc.createBuffer(), scene = doc.createScene(asset.name), mats = new Map(), byName = new Map();
  const root = doc.createNode(`asset_${asset.name}`); scene.addChild(root);   // never the name of one of its nodes (the loader would rename one)
  /* UVs (metres times a density) are stored in 0..1 over the asset's own range, so they quantize to 12 bits like the
     rest; the runtime gives every texture of the asset repeat = range and offset = min (root extras: uv) */
  const lo = [Infinity, Infinity], hi = [-Infinity, -Infinity];
  for (const n of asset.nodes) for (const p of n.parts) { const a = p.geo.attributes.uv.array; for (let i = 0; i < a.length; i += 2) { lo[0] = Math.min(lo[0], a[i]); lo[1] = Math.min(lo[1], a[i + 1]); hi[0] = Math.max(hi[0], a[i]); hi[1] = Math.max(hi[1], a[i + 1]); } }
  const range = [Math.max(1e-3, hi[0] - lo[0]), Math.max(1e-3, hi[1] - lo[1])];
  root.setExtras({ uv: { offset: lo, repeat: range } });
  const normUV = (a) => { const o = new Float32Array(a.length); for (let i = 0; i < a.length; i += 2) { o[i] = (a[i] - lo[0]) / range[0]; o[i + 1] = (a[i + 1] - lo[1]) / range[1]; } return o; };
  const material = (name) => { if (!mats.has(name)) mats.set(name, doc.createMaterial(name).setBaseColorFactor([.6, .5, .4, 1]).setRoughnessFactor(.6)); return mats.get(name); };
  const acc = (arr, type, normalized = false) => doc.createAccessor().setArray(arr).setType(type).setNormalized(normalized).setBuffer(buf);
  for (const n of asset.nodes) {
    const node = doc.createNode(n.name || "");
    if (n.pos) node.setTranslation(n.pos);
    if (n.rot) { const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(...n.rot)); node.setRotation([q.x, q.y, q.z, q.w]); }
    (n.parent ? byName.get(n.parent) : root).addChild(node); if (n.name) byName.set(n.name, node);
    n.parts.forEach((part, i) => {
      const g = part.geo, prim = doc.createPrimitive()
        .setAttribute("POSITION", acc(new Float32Array(g.attributes.position.array), "VEC3"))
        .setAttribute("NORMAL", acc(new Float32Array(g.attributes.normal.array), "VEC3"))
        .setAttribute("TEXCOORD_0", acc(normUV(g.attributes.uv.array), "VEC2"))
        .setAttribute("_BAKE", acc(new Uint8Array(g.attributes._bake.array), "VEC4", true))
        .setMaterial(material(part.mat));
      if (g.index) prim.setIndices(doc.createAccessor().setArray(new Uint32Array(g.index.array)).setType("SCALAR").setBuffer(buf));
      const mesh = doc.createMesh(`${n.name || asset.name}.${part.mat}.${i}`).addPrimitive(prim);
      const holder = doc.createNode(`${n.name || asset.name}~${i}`).setMesh(mesh); node.addChild(holder);
    });
  }
  await MeshoptEncoder.ready;
  // materials are never merged: they differ only by name (the runtime picks the look by it)
  await doc.transform(weld({ tolerance: 1e-5 }), dedup({ propertyTypes: [PropertyType.ACCESSOR, PropertyType.MESH] }), prune({ keepAttributes: true }));
  if (ratio < 1) { await MeshoptSimplifier.ready; await doc.transform(simplify({ simplifier: MeshoptSimplifier, ratio, error, lockBorder: true })); }
  await doc.transform(meshopt({ encoder: MeshoptEncoder, level: "medium", quantizePosition: 14, quantizeNormal: 10, quantizeTexcoord: 12, quantizeGeneric: 8 }));
  const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ "meshopt.encoder": MeshoptEncoder });
  const bin = await io.writeBinary(doc);
  const { writeFileSync } = await import("node:fs"); writeFileSync(file, bin);
  return bin.byteLength;
}

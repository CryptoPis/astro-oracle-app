/* Baking per vertex, with ray casts through a BVH of the whole asset (three-mesh-bvh), into one RGBA8 attribute _BAKE:
   R  ambient occlusion: cosine-weighted rays over the hemisphere, a hit nearer than `aoDist` occludes (closer = more)
   G  baked key light: the asset's lights (the room's central candle, a candle of its own) as Lambert x visibility
      (a shadow ray), so contact shadows and the candle side are in the vertex colour without any runtime light
   B  edge wear: the open share of a full sphere of short rays; 0.5 on a flat face, more on a convex edge (worn and
      polished), less in a crevice (dirt). The runtime lifts gold on edges and darkens crevices with it
   A  unused (1)
   Sampling is deterministic (the same directions for the same position and normal), so duplicated vertices of a
   non-indexed mesh agree and the build is reproducible. */
import * as THREE from "three";
import { MeshBVH } from "three-mesh-bvh";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

const GOLDEN = Math.PI * (3 - Math.sqrt(5));
function hemi(n) {   // cosine-weighted directions round +z (Fibonacci spiral on the disc, projected up)
  const out = []; for (let i = 0; i < n; i++) { const r = Math.sqrt((i + .5) / n), a = i * GOLDEN; out.push(new THREE.Vector3(Math.cos(a) * r, Math.sin(a) * r, Math.sqrt(Math.max(0, 1 - r * r)))); } return out;
}
function sphereDirs(n) { const out = []; for (let i = 0; i < n; i++) { const y = 1 - (i + .5) / n * 2, r = Math.sqrt(1 - y * y), a = i * GOLDEN; out.push(new THREE.Vector3(Math.cos(a) * r, y, Math.sin(a) * r)); } return out; }
const HEMI = hemi(48), SPH = sphereDirs(32);

/* parts: [{ geo (in its node's space), matrix (node -> asset space) }]; extra: geometries in asset space that occlude
   but are not baked (the floor, a wall, the table the thing stands on). lights: [{ pos: Vector3, w, range }] */
export function bake(parts, { extra = [], lights = [], aoDist = .3, aoStrength = 1, edgeDist = .012 } = {}) {
  const world = parts.map(({ geo, matrix }) => { const g = geo.clone(); g.applyMatrix4(matrix); return g; });   // with normals, for the sampling
  const all = mergeGeometries([...world, ...extra].map(stripped), false);
  const bvh = new MeshBVH(all), ray = new THREE.Ray(), p = new THREE.Vector3(), n = new THREE.Vector3(), t1 = new THREE.Vector3(), t2 = new THREE.Vector3(), d = new THREE.Vector3(), rot = new THREE.Matrix4();
  for (const [k, { geo }] of parts.entries()) {
    const g = world[k], P = g.attributes.position, N = g.attributes.normal, out = new Uint8Array(P.count * 4);
    for (let i = 0; i < P.count; i++) {
      p.fromBufferAttribute(P, i); n.fromBufferAttribute(N, i).normalize();
      // a basis round the normal, turned by an angle hashed from the position (deterministic, varied between vertices)
      const h = fract(Math.sin(p.x * 127.1 + p.y * 311.7 + p.z * 74.7) * 43758.5453) * Math.PI * 2;
      t1.set(Math.abs(n.y) < .9 ? 0 : 1, Math.abs(n.y) < .9 ? 1 : 0, 0).cross(n).normalize(); t2.crossVectors(n, t1);
      rot.makeBasis(t1, t2, n).multiply(new THREE.Matrix4().makeRotationZ(h));
      const o = p.clone().addScaledVector(n, 2e-4);
      // R: ambient occlusion
      let occ = 0;
      for (const v of HEMI) { d.copy(v).applyMatrix4(rot).normalize(); ray.set(o, d); const hit = bvh.raycastFirst(ray, THREE.DoubleSide, 0, aoDist);
        if (hit) occ += 1 - (hit.distance / aoDist) ** 2; }
      const ao = Math.max(0, 1 - occ / HEMI.length * 1.35 * aoStrength);
      // G: the key lights (Lambert x a shadow ray)
      let lit = 0;
      for (const L of lights) { d.subVectors(L.pos, o); const dist = d.length(); d.divideScalar(dist); const lam = Math.max(0, n.dot(d)); if (lam <= 0) continue;
        ray.set(o, d); const hit = bvh.raycastFirst(ray, THREE.DoubleSide, 0, dist - .01); if (hit) continue;
        lit += L.w * lam * (L.range ? Math.max(0, 1 - dist / L.range) : 1); }
      // B: convex edge / crevice
      let open = 0;   // over the full sphere: a flat face leaves about half open (the rays into the solid hit it at once)
      for (const v of SPH) { d.copy(v).applyMatrix4(rot).normalize(); ray.set(o, d); if (!bvh.raycastFirst(ray, THREE.DoubleSide, 0, edgeDist)) open++; }
      const edge = Math.min(1, Math.max(0, .5 + (open / SPH.length - .5) * 2.5));
      out[i * 4] = Math.round(ao * 255); out[i * 4 + 1] = Math.round(Math.min(1, lit) * 255); out[i * 4 + 2] = Math.round(edge * 255); out[i * 4 + 3] = 255;
    }
    geo.setAttribute("_bake", new THREE.BufferAttribute(out, 4, true));
  }
  all.dispose(); world.forEach((g) => g.dispose());
}
const fract = (x) => x - Math.floor(x);
function stripped(g) { const c = g.index ? g.toNonIndexed() : g.clone(); for (const k of Object.keys(c.attributes)) if (k !== "position") c.deleteAttribute(k); return c; }

/* occluders that are not part of the asset */
export const floorPlane = (y = 0, size = 4) => new THREE.PlaneGeometry(size, size).rotateX(-Math.PI / 2).translate(0, y, 0);
export const wallPlane = (z, size = 4, y = 1.5) => new THREE.PlaneGeometry(size, size).translate(0, y, z);

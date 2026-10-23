/* Astro Room (FULL tier): the painted scenes. Every station is a painting from the project's art set (scene/*.webp, built
   by scripts/scene_assets.py) with the station's real 3D object in front of it, where the painted one was (erased from the
   plate: what is left is the object's soft contact shadow). The camera of each station is fitted to its painting: it
   looks down at the painter's angle, from the side the painter stood, at the distance that makes the 3D object as big
   as the painted one, and its frustum is shifted so the object sits where the painter put it.
   The plate is drawn first, full screen, behind the object; it stays glued to the object: when the camera glides in, it
   grows by the same factor round the object's point and goes out of focus (the mip levels, so the blur is nearly free).
   The same pass adds the room's life on the painting: the candles' light flickers where it falls (a tiny light map per
   plate), dust motes drift and glint in it, a few sparks rise from the flames, a low fog moves near the floor.
   Plates load when their station comes near (the one in view first, then its neighbours), at most three on the GPU. */

const S0 = 1.06;   // the plate's height over the screen's at rest: a little room for the breathing and the tilt
/* per station: el = the painter's angle down (degrees), az = round the object from its front (degrees, + = from its
   right), fov = vertical field of view, k = size trim, keep = the 3D parts shown over the painting (the rest of the
   station, its table or stand, is the painting's), fit = the parts whose box sets the size and the anchor (default keep),
   span = "max": the size is the box's longest side (a ball), not its diagonal; setup(st) = once, when painted;
   tick(st, t) = before each draw of the station; near(st) = when its plate is wanted (the station in view or next to it); hero: true = its generated model is shown (the others skip it);
   stage = the camera of the station's interactive stage: { el, zoom, off, soft (1: the painting out of focus) }, or "room": the room's own stage camera */
export const CONF = {
  tarot: { el: 38, az: -40, fov: 38, k: 1, hero: true, keep: (st) => [st.deck], stage: "room" },   // the spread is laid out for the room's top-down camera
  /* the painted ball stays: the 3D glass over it is a living layer (its nebula turning, the mist, the rim, the glints) */
  sphere: { el: 6, az: 0, fov: 34, k: 1, span: "max", keep: (st) => [st.ball], stage: { zoom: 1.12, off: .03 },
    setup: (st) => { st.ball.material.uniforms.uOver.value = 1; } },
  /* the window: the painting alone; tonight's real phase is shaded on its moon (the plate's "moon" disc) */
  moon: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1, panelOff: .1, stage: { zoom: 1.04, off: .06 } },
  /* the oracle's candle, the book of dreams, the star-chart scroll: the paintings alone, alive with their light */
  advisor: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1, panelOff: .14 },
  dream: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1.04, panelOff: .2 },
  chart: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1.04, panelOff: .22 },
  /* the aura mirror: the painted frame; in its glass (the plate's "glass") the aura flows and the candles glint */
  aura: { el: 0, az: 0, fov: 40, k: 1, keep: () => [], panelZoom: 1.02, panelOff: .26 },
  /* the astrolabe: the painted armillary stays; three real brass rings orbit it in layers, each tilted its own way and
     turning at its own pace, a small light riding each one */
  num: { el: 4, az: 0, fov: 38, k: 1, span: "max", keep: (st) => [st.orrery], panelZoom: 1, panelOff: .16,
    setup(st, { THREE, room }) {
      const g = new THREE.Group(); g.position.copy(st.grp.worldToLocal(st.center.clone())); g.scale.setScalar(.3); st.grp.add(g); st.orrery = g;
      const brass = new THREE.MeshStandardMaterial({ color: 0xe2b45a, metalness: .92, roughness: .26, emissive: 0x6a3c0c,
        envMap: room.envFor ? room.envFor() : null, envMapIntensity: 1.4 });
      const bead = new THREE.MeshBasicMaterial({ color: 0xffdc96 });
      const rings = [[1.0, 1.22, .19], [1.035, -.62, -.13], [.965, .3, .09]].map(([r, tilt, w], i) => {
        const piv = new THREE.Group(), tilter = new THREE.Group(); tilter.rotation.x = tilt;
        const ring = new THREE.Mesh(new THREE.TorusGeometry(r, .021, 10, 160), brass), b = new THREE.Mesh(new THREE.SphereGeometry(.045, 12, 8), bead);
        tilter.add(ring, b); piv.add(tilter); g.add(piv); return { piv, b, r, w, ph: i * 2.1 }; });
      st.orreryTick = (t) => { for (const R of rings) { R.piv.rotation.y = R.ph + t * R.w; const a = R.ph + t * R.w * 2.6; R.b.position.set(Math.cos(a) * R.r, Math.sin(a) * R.r, 0); } };
    },
    tick: (st, t) => st.orreryTick(t) },
  /* the coffee cup: the painting shows the cup turned over on its saucer (the reading's moment); the real cup, porcelain
     with its gold rim and the grounds swirling, comes in the stage, over the painting out of focus */
  coffee: { el: 0, az: 0, fov: 40, k: 1, hero: true, keep: (st, soft) => soft > .5 ? [st.cup] : [], stage: "room", panelZoom: 1.02, panelOff: .22 },
  /* the star dome: the painting seen straight up; the room's camera keeps looking up (the zodiac wheel of the stage and
     the signs' labels sit over it); the plate stays put on the screen; a few constellations are traced on its sky */
  horo: { el: 0, az: 0, fov: 66, k: 1, fixed: true, keep: () => [],
    lines: [[0.22, 0.30, 0.28, 0.33], [0.28, 0.33, 0.33, 0.33], [0.33, 0.33, 0.38, 0.36], [0.38, 0.36, 0.40, 0.42], [0.40, 0.42, 0.47, 0.41], [0.47, 0.41, 0.46, 0.36], [0.46, 0.36, 0.38, 0.36], [0.62, 0.30, 0.66, 0.35], [0.66, 0.35, 0.70, 0.32], [0.70, 0.32, 0.74, 0.37], [0.74, 0.37, 0.78, 0.33], [0.36, 0.60, 0.40, 0.62], [0.40, 0.62, 0.44, 0.64], [0.33, 0.55, 0.40, 0.62], [0.47, 0.70, 0.44, 0.64], [0.62, 0.56, 0.66, 0.62], [0.66, 0.62, 0.70, 0.68], [0.58, 0.64, 0.66, 0.62], [0.66, 0.62, 0.73, 0.59]] },
  /* the gift chest: the painting shows it open, the gold glowing (the gift waiting); in the stage a real chest stands
     closed over the painting out of focus and opens under the finger (Poly Haven "treasure_chest", CC0, see
     docs/ASSETS.md), its lid on a hinge at the back, scaled to the room's chest so the stage, the glow inside and the
     coin flight work as before; until it arrives, the room's own chest stands in */
  gift: { el: 14, az: -18, fov: 36, k: 1.05, span: "max", hero: "cc0",
    keep: (st, soft) => soft > .5 ? (st.cc0 ? [st.cc0, st.inner] : [st.body, st.lid, st.inner]) : [], fit: (st) => [st.cc0 || st.body],
    stage: { el: 22, zoom: 1.1, off: .02, soft: 1 }, panelZoom: 1.03, panelOff: .3,
    near(st, { THREE, room, level, V }) {   // fetched only when the chest's station comes near (not at the room's start)
      if (st.cc0Asked) return; st.cc0Asked = true;
      const file = new URL(`./hero/chest-cc0${level === "high" ? "" : "-m"}.glb?v=${V}`, import.meta.url).href;
      (async () => {
        const { GLTFLoader, MeshoptDecoder } = await import(new URL("../vendor/three-gltf-0.160.0.module.min.js", import.meta.url).href);
        await MeshoptDecoder.ready;
        const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(file), root = gltf.scene;
        const env = room.envFor ? room.envFor() : null;
        root.traverse((o) => { if (o.isMesh) { o.material.envMap = env; o.material.envMapIntensity = 1.2; o.castShadow = true; } });
        const box = new THREE.Box3().setFromObject(root), size = box.getSize(new THREE.Vector3()), k = .52 / size.x;   // the room's chest is 52 cm wide
        const chest = new THREE.Group(); chest.scale.setScalar(k);
        root.position.set(-(box.min.x + box.max.x) / 2, -box.min.y, -(box.min.z + box.max.z) / 2); chest.add(root);
        const lidMesh = root.getObjectByName("treasure_chest_lid"), body = root.getObjectByName("treasure_chest_bottom");
        if (lidMesh) {   // the hinge: the lid's lowest back edge; the pivot turns the lid open (the stage turns rotation.x)
          root.updateMatrixWorld(true); const lb = new THREE.Box3().setFromObject(lidMesh);
          const pivot = new THREE.Group(); pivot.position.set((lb.min.x + lb.max.x) / 2, lb.min.y, lb.min.z); chest.add(pivot);
          pivot.attach(lidMesh);
          for (const n of ["treasure_chest_lock"]) { const o = root.getObjectByName(n); if (o) pivot.attach(o); }
          st.lid = pivot; }
        if (body) st.body = body;
        /* a soft contact shadow under it: the painting's floor is out of focus behind, the chest must still stand */
        const cv = document.createElement("canvas"); cv.width = cv.height = 64; const cx = cv.getContext("2d"), gr = cx.createRadialGradient(32, 32, 4, 32, 32, 32);
        gr.addColorStop(0, "rgba(6,3,10,.85)"); gr.addColorStop(1, "rgba(6,3,10,0)"); cx.fillStyle = gr; cx.fillRect(0, 0, 64, 64);
        const shadow = new THREE.Mesh(new THREE.PlaneGeometry(.78, .5).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(cv), transparent: true, depthWrite: false, fog: false }));
        shadow.position.y = .003; shadow.renderOrder = 1; chest.add(shadow); shadow.scale.setScalar(1 / k);
        st.grp.add(chest); st.cc0 = chest;
      })().catch((e) => console.warn("cc0 chest", e));
    } },
};

const VS = "varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 1.0, 1.0); }";
const FS = `
uniform sampler2D tMap, tLight;
uniform vec4 uRect;     // the plate on the screen, css px: left, top, width, height
uniform vec2 uView;     // the screen, css px
uniform vec2 uTex;      // the plate's texture size, px
uniform vec2 uPar;      // parallax of the atmosphere, -1..1
uniform float uBlur, uReady, uTime, uFade, uLife, uLod0, uFl, uDetail;   // uFl: the candles' flicker now (-1..1, the same for every pixel); uDetail: 1 High, 0 Medium   // uLod0: the plate's own mip level on this screen
uniform vec4 uMoon;     // a painted moon: centre (plate UV), radius (of the plate's height), on (1)
uniform vec3 uSun;      // tonight's sun round the moon (x: right, z: towards us)
uniform vec4 uGa, uGb;  // a painted glass: corners TL, TR (uGa) and BR, BL (uGb), plate UV; uGlass = on
uniform float uGlass;
uniform vec4 uSeg[24];  // constellation lines on a painted sky (plate UV), uSegN of them
uniform float uSegN;
varying vec2 vUv;
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }   // no trigonometry: cheap on old GPUs
float vnoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }
/* where a point lies in a four-cornered glass: (s, t) 0..1 across and down (inverse bilinear, after I. Quilez) */
vec2 inQuad(vec2 p, vec2 a, vec2 b, vec2 c, vec2 d) {
  vec2 e = b - a, f = d - a, g = a - b + c - d, h = p - a;
  float k2 = g.x * f.y - g.y * f.x, k1 = e.x * f.y - e.y * f.x + h.x * g.y - h.y * g.x, k0 = h.x * e.y - h.y * e.x;
  float t = abs(k2) < 1e-5 ? -k0 / k1 : (-k1 - sqrt(max(k1 * k1 - 4.0 * k0 * k2, 0.0))) / (2.0 * k2);
  if (abs(k2) >= 1e-5 && (t < 0.0 || t > 1.0)) t = (-k1 + sqrt(max(k1 * k1 - 4.0 * k0 * k2, 0.0))) / (2.0 * k2);
  float s = abs(e.x + g.x * t) > abs(e.y + g.y * t) ? (h.x - f.x * t) / (e.x + g.x * t) : (h.y - f.y * t) / (e.y + g.y * t);
  return vec2(s, t);
}
vec3 plate(vec2 uv) {
  vec3 c = texture2D(tMap, uv).rgb;   // one return path (ANGLE warns of an uninitialised result otherwise)
  if (uBlur >= 0.05) {
#if __VERSION__ >= 300
  /* out of focus: a ring of eight taps round the centre, all from the mip level of the blur (explicit, so a magnified
     plate blurs as much as a small one), a little turned each frame-free so the taps never line up into a grid */
  float lod = uBlur + uLod0; vec2 o = exp2(lod) * 1.1 / uTex;
  c = textureLod(tMap, uv, lod).rgb * 0.2;
  for (int i = 0; i < 8; i++) { float a = float(i) * 0.785398 + 0.39; c += textureLod(tMap, uv + vec2(cos(a), sin(a)) * o, lod).rgb * 0.1; }
#else
  vec2 o = exp2(uBlur) * 0.85 / uTex;
  c = texture2D(tMap, uv, uBlur).rgb * 0.36 + (texture2D(tMap, uv + vec2(o.x, o.y), uBlur).rgb + texture2D(tMap, uv + vec2(-o.x, o.y), uBlur).rgb
    + texture2D(tMap, uv + vec2(o.x, -o.y), uBlur).rgb + texture2D(tMap, uv + vec2(-o.x, -o.y), uBlur).rgb) * 0.16;
#endif
  }
  return c;
}
/* dust motes (slow, everywhere, glinting in the light) and sparks (fast, rising from the flames) */
vec3 motes(vec2 p, float L, float cell, float speed, float share, float size, float par, float seed) {
  vec2 q = (p + uPar * par) / cell + vec2(0.0, uTime * speed);
  vec2 id = floor(q), f = fract(q) - 0.5;
  float h = hash(id + seed);
  if (h < 1.0 - share) return vec3(0.0);
  vec2 o = (vec2(hash(id + 3.1 + seed), hash(id + 7.7 + seed)) - 0.5) * 0.6 + 0.18 * vec2(sin(uTime * 0.7 + h * 40.0), cos(uTime * 0.5 + h * 30.0));
  float d = length(f - o), tw = 0.55 + 0.45 * sin(uTime * (1.3 + h * 2.0) + h * 60.0);
  return vec3(1.0, 0.8, 0.52) * smoothstep(size, 0.0, d) * tw;
}
void main() {
  vec2 p = vec2(vUv.x, 1.0 - vUv.y) * uView;          // css px, y down
  vec2 uv = (p - uRect.xy) / uRect.zw;                 // the plate, y down (the texture is not flipped)
  vec2 cu = clamp(uv, 0.0, 1.0);
  if (uLife > 0.0) {   // the flames tremble: a heat shimmer where the candlelight is strongest (the light map's core)
    float Lc = texture2D(tLight, cu).r; Lc = Lc * Lc * Lc;
    cu.x += Lc * uLife * 0.0028 * sin(p.y * 0.11 - uTime * 7.3 + p.x * 0.03) * (0.6 + 0.4 * sin(uTime * 2.3));
    cu.y += Lc * uLife * 0.0012 * sin(p.x * 0.07 + uTime * 5.1);
  }
  vec3 night = mix(vec3(0.07, 0.045, 0.11), vec3(0.03, 0.02, 0.05), vUv.y);
  vec3 col = plate(cu);
  if (uMoon.w > 0.5) {   // the phase: only the moon's own pixels (bright, colourless) darken; the window's bars stay
    vec2 d = (cu - uMoon.xy) * vec2(uRect.z / uRect.w, 1.0) / uMoon.z; float r2 = dot(d, d);
    if (r2 < 1.0) { vec3 n = vec3(d.x, -d.y, sqrt(1.0 - r2)); float lit = smoothstep(-0.05, 0.09, dot(n, uSun));
      float lum = dot(col, vec3(0.3, 0.59, 0.11)), sat = max(col.r, max(col.g, col.b)) - min(col.r, min(col.g, col.b));
      float mo = smoothstep(0.18, 0.42, lum) * (1.0 - smoothstep(0.16, 0.34, sat)) * (1.0 - smoothstep(0.9, 1.0, r2));
      col = mix(col, col * vec3(0.06, 0.065, 0.09), (1.0 - lit) * mo); }
  }
  if (uGlass > 0.5) {   // the mirror: an aura flowing in the glass, the room's candles glinting in it as you move
    vec2 q = inQuad(cu, uGa.xy, uGa.zw, uGb.xy, uGb.zw);
    float edge = min(min(q.x, 1.0 - q.x), min(q.y, 1.0 - q.y)), gm = smoothstep(0.0, 0.06, edge);
    if (gm > 0.0) {
      vec2 w = vec2(q.x * 2.2, q.y * 3.4 - uTime * 0.045);
      float n1 = vnoise(w + vec2(vnoise(w * 1.7 + uTime * 0.06), vnoise(w * 1.3 - uTime * 0.05)) * 1.6);
      float band = smoothstep(0.35, 0.75, n1) * (0.55 + 0.45 * sin(q.y * 9.0 - uTime * 0.6 + n1 * 4.0));
      vec3 aura = mix(vec3(0.45, 0.25, 0.95), vec3(0.2, 0.85, 0.8), smoothstep(0.3, 0.8, vnoise(w * 0.8 + 3.0))) + vec3(0.9, 0.6, 0.3) * smoothstep(0.75, 0.95, n1) * 0.6;
      col = 1.0 - (1.0 - col) * (1.0 - aura * band * 0.42 * gm * uLife);   // screen: light added, never flattened
      vec2 rp = vec2(q.x - uPar.x * 0.04, q.y - uPar.y * 0.03);           // the reflections move against the glass
      vec3 g = motes(rp * vec2(300.0, 600.0), 1.0, 46.0, 0.02, 0.22, 0.16, 0.0, 41.0);
      col += g * 0.55 * gm * uLife * smoothstep(0.35, 1.0, q.y);
    }
  }
  if (uSegN > 0.0) {   // the constellations: thin gold lines, a light running along them, the stars twinkling
    vec2 a = vec2(uRect.z / uRect.w, 1.0); float g = 0.0, st = 0.0;
    for (int i = 0; i < 24; i++) { if (float(i) >= uSegN) break; vec4 sg = uSeg[i];
      vec2 pa = (cu - sg.xy) * a, ba = (sg.zw - sg.xy) * a; float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0), d = length(pa - ba * h);
      float run = 0.5 + 0.5 * sin(uTime * 0.7 - float(i) * 0.8 + h * 3.0);
      g += smoothstep(0.0022, 0.0, d) * (0.25 + 0.45 * run) + smoothstep(0.01, 0.0, d) * 0.06;
      st += smoothstep(0.0055, 0.0, length(pa)) * (0.7 + 0.3 * sin(uTime * 2.1 + float(i) * 1.7)) + smoothstep(0.0055, 0.0, length(pa - ba)); }
    col += vec3(0.95, 0.78, 0.45) * g * 0.55 * uReady + vec3(1.0, 0.94, 0.82) * min(st, 1.0) * 0.8 * uReady;
  }
  /* glints on the gold: a slow light sweeping across the painting's gilt, and a few sparkles twinkling on it */
  float lg = dot(col, vec3(0.3, 0.59, 0.11)), sg = max(col.r, max(col.g, col.b)) - min(col.r, min(col.g, col.b));
  float goldm = smoothstep(0.24, 0.55, lg) * smoothstep(0.16, 0.38, sg) * step(col.b * 1.3, col.g) * step(col.g, col.r * 1.05) * uLife;
  float L = texture2D(tLight, cu).r;
  float inside = smoothstep(0.0, 0.02, min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)) + 0.01);
  col = mix(night, col, inside * uReady);
  if (uLife > 0.0) {
    /* the candles: two slow waves and a quick tremble, stronger where their light falls */
    float fl = uFl;
    col *= 1.0 + L * (0.07 + 0.09 * fl) * uLife;
    col += vec3(1.0, 0.62, 0.3) * L * L * 0.035 * (1.0 + fl) * uLife;
    /* fog low in the room, drifting */
    float fogY = smoothstep(0.55, 1.0, 1.0 - vUv.y);
    if (fogY > 0.0) { float fn = vnoise(p * 0.006 + vec2(uTime * 0.03, uTime * 0.01)) * (0.6 + 0.4 * (1.0 - uDetail)) + uDetail * vnoise(p * 0.015 - vec2(uTime * 0.05, 0.0)) * 0.4;
      col = mix(col, vec3(0.2, 0.14, 0.3), fogY * fn * 0.22 * uLife); }
    /* dust glints in the light; sparks near the flames */
    vec3 m = motes(p, L, 38.0, 0.035, 0.12, 0.07, 6.0, 0.0) * (0.12 + L * 0.9);
    if (uDetail > 0.5) m += motes(p, L, 22.0, 0.06, 0.08, 0.09, 14.0, 9.0) * (0.06 + L * 0.5);
    m += motes(p, L, 30.0, 0.55, 0.1, 0.06, 3.0, 21.0) * smoothstep(0.35, 0.8, L) * 1.6;
    col += m * uReady * uLife * (1.0 - smoothstep(0.5, 2.0, uBlur));
  }
  if (goldm > 0.0) {
    float sweep = smoothstep(0.07, 0.0, abs(fract((p.x * 0.55 + p.y) / (uView.y * 1.6) - uTime * 0.03) - 0.5));
    vec2 gc = floor(p / 9.0); float hs = hash(gc + 91.0);
    float tw = hs > 0.982 ? pow(max(0.0, sin(uTime * (0.8 + hs * 2.5) + hs * 50.0)), 18.0) * smoothstep(0.5, 0.0, length(fract(p / 9.0) - 0.5)) : 0.0;
    col += vec3(1.0, 0.86, 0.56) * goldm * (sweep * 0.2 + tw * 0.7) * uReady * (1.0 - smoothstep(0.3, 1.2, uBlur));
  }
  /* a soft vignette: the painting's edges sink into the room's night */
  vec2 v = (vUv - 0.5) * vec2(1.1, 0.9); col *= 1.0 - 0.32 * dot(v, v) * 2.0;
  gl_FragColor = vec4(col * uFade, 1.0);
}`;

export async function createScenes({ THREE, renderer, room, B, V, level, STATIONS, first }) {
  const base = new URL("./scene/", import.meta.url), url = (p) => new URL(`${p}?v=${V}`, base).href;
  let manifest;
  try { manifest = await (await fetch(url("scenes.json"))).json(); } catch (e) { console.warn("scenes manifest", e); return null; }
  const plates = manifest.plates || {};
  const ids = Object.keys(CONF).filter((id) => plates[id] && room.stations.get(id));
  if (!ids.length) return null;
  for (const id of ids) if (CONF[id].setup) CONF[id].setup(room.stations.get(id), { THREE, room, level, V });
  /* the first station's plate is asked for now, while the room compiles, not at the first drawn frame */
  setTimeout(() => { if (first) facing(first); });

  /* ── the plate pass: its own scene and camera, drawn before the room's ── */
  const blank = new THREE.DataTexture(new Uint8Array([18, 12, 28, 255]), 1, 1); blank.needsUpdate = true;
  const U = {
    tMap: { value: blank }, tLight: { value: blank }, uRect: { value: new THREE.Vector4(0, 0, 1, 1) }, uView: { value: new THREE.Vector2(1, 1) },
    uTex: { value: new THREE.Vector2(1, 1) }, uPar: { value: new THREE.Vector2() }, uBlur: { value: 0 }, uReady: { value: 0 }, uTime: { value: 0 },
    uFade: { value: 1 }, uLod0: { value: 0 }, uFl: { value: 0 }, uDetail: { value: level === "high" ? 1 : 0 }, uLife: { value: B.reduced ? 0 : 1 }, uMoon: { value: new THREE.Vector4() }, uSun: { value: new THREE.Vector3() },
    uGa: { value: new THREE.Vector4() }, uGb: { value: new THREE.Vector4() }, uGlass: { value: 0 }, uSeg: { value: Array.from({ length: 24 }, () => new THREE.Vector4()) }, uSegN: { value: 0 },
  };
  try { const m = B.moonNow(), a = (m.age_days || 0) / 29.53 * Math.PI * 2; U.uSun.value.set(Math.sin(a), 0, -Math.cos(a)); } catch {}
  const mat = new THREE.ShaderMaterial({ uniforms: U, vertexShader: VS, fragmentShader: FS, depthTest: false, depthWrite: false });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat); quad.frustumCulled = false;
  const bg = new THREE.Scene(); bg.add(quad);
  const bgCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

  /* ── textures: fetched and decoded off the main thread, three at most on the GPU ── */
  const cache = new Map();   // id -> { tex, light, ready, shown (0..1 fade-in), used }
  let size = level === "high" ? "high" : "medium";   // the plates loaded from now on (a level change keeps those already in)
  function want(id) {
    if (!plates[id]) return null;
    if (CONF[id] && CONF[id].near) CONF[id].near(room.stations.get(id), { THREE, room, level, V });
    let c = cache.get(id); if (c) { c.used = performance.now(); return c; }
    c = { tex: null, light: null, ready: false, shown: 0, used: performance.now() }; cache.set(id, c);
    const f = plates[id].files[size];
    const lightImg = new Image(); lightImg.src = plates[id].light;
    c.loading = (async () => {
      const res = await fetch(url(f.path)); if (!res.ok) throw new Error(`${f.path} ${res.status}`);
      const bmp = await createImageBitmap(await res.blob(), { premultiplyAlpha: "none", colorSpaceConversion: "none" });
      await lightImg.decode().catch(() => {});
      const tex = new THREE.Texture(bmp); tex.flipY = false; tex.colorSpace = THREE.NoColorSpace;
      tex.generateMipmaps = true; tex.minFilter = THREE.LinearMipmapLinearFilter; tex.magFilter = THREE.LinearFilter; tex.needsUpdate = true;
      const light = new THREE.Texture(lightImg); light.flipY = false; light.colorSpace = THREE.NoColorSpace; light.needsUpdate = true;
      renderer.initTexture(tex); renderer.initTexture(light);
      c.tex = tex; c.light = light; c.w = f.w; c.h = f.h; c.ready = true; c.at = performance.now();
      trim();
    })().catch((e) => { console.warn("scene plate", id, e); c.failed = true; });
    return c;
  }
  function trim() {
    const keep = new Set(near(cur, 1));
    const live = [...cache.entries()].filter(([, c]) => c.ready).sort((a, b) => b[1].used - a[1].used);
    for (const [id, c] of live.slice(3)) if (!keep.has(id)) { c.tex.dispose(); c.light.dispose(); if (c.tex.image && c.tex.image.close) c.tex.image.close(); cache.delete(id); }
  }
  const slotOf = (id) => STATIONS.find((s) => s.id === id).slot;
  const near = (id, r) => { if (!id) return []; const out = [id]; for (let d = 1; d <= r; d++) for (const s of [-d, d]) { const n = STATIONS[((slotOf(id) + s) % 10 + 10) % 10].id; if (plates[n] && CONF[n]) out.push(n); } return out; };
  let cur = null, booted = false;
  function facing(id) {   // the station in view changed: its plate first, then its neighbours'
    if (id === cur) return; cur = id; const c = want(id);
    const wait = first === id && !booted ? 1500 : 0;   // at the start the neighbours wait for the first paint
    const next = () => setTimeout(() => { if (cur === id) near(id, 1).slice(1).forEach(want); }, wait);
    if (c && c.loading) c.loading.then(next); else next();
    booted = true;
  }

  /* ── the 3D parts shown over a painting and the camera fitted to it ── */
  const _b = new THREE.Box3(), _m = new THREE.Matrix4(), _v = new THREE.Vector3(), _q = new THREE.Quaternion();
  const fits = new Map();   // id -> { key, T (world), s (size), dir (unit, world: object -> camera) }
  function fitOf(id) {
    const st = room.stations.get(id), cf = CONF[id], parts = (cf.fit || cf.keep)(st).filter(Boolean);
    const key = parts.map((o) => o.uuid).join();
    let f = fits.get(id); if (f && f.key === key) return f;
    st.grp.updateMatrixWorld(true); const inv = _m.copy(st.grp.matrixWorld).invert(); const box = new THREE.Box3();
    for (const p of parts) p.traverse((o) => { if (!o.isMesh || !o.geometry) return; if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
      _b.copy(o.geometry.boundingBox).applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld)); box.union(_b); });
    if (box.isEmpty()) box.setFromCenterAndSize(st.grp.worldToLocal(st.center.clone()), new THREE.Vector3(.3, .3, .3));
    const el = cf.el * Math.PI / 180, az = cf.az * Math.PI / 180;
    st.grp.getWorldQuaternion(_q);
    const dir = new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).applyQuaternion(_q).normalize();
    const sz = box.getSize(_v);
    f = { key, T: st.grp.localToWorld(box.getCenter(new THREE.Vector3())), s: cf.span === "max" ? Math.max(sz.x, sz.y, sz.z) : sz.length(), dir, q: _q.clone() };
    fits.set(id, f); return f;
  }
  /* the painted placement on a W x H screen: the plate's rect and where the object's point lands */
  function placement(id, W, H) {
    const P = plates[id], aspect = P.files.medium.w / P.files.medium.h, s0 = Math.max(S0, W / (aspect * H) * 1.02);
    const ph = H * s0, pw = ph * aspect;
    const x = Math.min(0, Math.max(W - pw, W / 2 - P.anchor[0] * pw)), y = (H - ph) / 2;
    return { s0, pw, ph, sx: x + P.anchor[0] * pw, sy: y + P.anchor[1] * ph };
  }
  /* the station's camera at rest: { pos, look, fov, ox, oy (the frustum shift, px), D } */
  function pose(id, W, H, zoom = 1, el = null) {
    const cf = CONF[id], f = fitOf(id), pl = placement(id, W, H), fov = cf.fov;
    const D = f.s * cf.k / (2 * Math.tan(fov * Math.PI / 360) * plates[id].size * pl.s0);
    let dir = f.dir;
    if (el != null) { const a = cf.az * Math.PI / 180, e = el * Math.PI / 180; dir = new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).applyQuaternion(f.q).normalize(); }
    return { pos: f.T.clone().addScaledVector(dir, D / zoom), look: f.T.clone(), fov, ox: W / 2 - pl.sx, oy: H / 2 - pl.sy, D };
  }

  /* ── hide what the painting already shows, for one draw, and put it back ── */
  const hidden = [];
  function isolate(id, scene, extra, soft) {
    const st = room.stations.get(id), keep = new Set();
    for (const k of (CONF[id].keep(st, soft) || []).filter(Boolean)) k.traverse((o) => keep.add(o));
    for (const r of [st.grp, scene]) r.traverse((o) => { if (o.userData.stageOwned) o.traverse((x) => keep.add(x)); });   // a stage's own things, wherever they hang
    for (const k of extra || []) k.traverse((o) => keep.add(o));
    scene.traverse((o) => {
      if (!(o.isMesh || o.isPoints || o.isLine || o.isSprite) || !o.visible) return;   // lights stay: their count is part of every shader
      if (keep.has(o)) return;
      o.visible = false; hidden.push(o);
    });
  }
  function restore() { for (const o of hidden) o.visible = true; hidden.length = 0; }

  /* ── one painted panel: the plate, then the station's own 3D parts; the camera is already aimed ── */
  const _p = new THREE.Vector3();
  function draw(id, scene, camera, W, H, opts) {
    const c = want(id), P = plates[id], f = fitOf(id), pl = placement(id, W, H);
    const soft = opts.soft || 0, D = pose(id, W, H).D, d = Math.max(.05, camera.position.distanceTo(f.T)), zoom = soft > 0 ? Math.min(Math.max(D / d, 1 + soft * .35), 1.5) : D / d;   // a room-camera stage: the backdrop grows a little, never huge
    _p.copy(f.T).project(camera);
    let px = (_p.x + 1) / 2 * W, py = (1 - _p.y) / 2 * H, ph = pl.ph * zoom, pw = pl.pw * zoom;
    if (CONF[id].fixed) { const z = opts.fixedZoom || 1; px = pl.sx + (opts.sx || 0); py = pl.sy + (opts.sy || 0); ph = pl.ph * z; pw = pl.pw * z; }
    U.uRect.value.set(px - P.anchor[0] * pw, py - P.anchor[1] * ph, pw, ph);
    U.uView.value.set(W, H);
    U.uLod0.value = c && c.ready ? Math.max(0, Math.log2(c.h / (ph * renderer.getPixelRatio()))) : 0;
    U.uBlur.value = CONF[id].fixed ? 0 : Math.max(soft * 2.6, Math.min(2.4, Math.max(0, zoom - 1.04) * 5));
    if (c && c.ready) { U.tMap.value = c.tex; U.tLight.value = c.light; U.uTex.value.set(c.w, c.h); c.shown = Math.min(1, (performance.now() - c.at) / 450); c.used = performance.now(); }
    else { U.tMap.value = blank; U.tLight.value = blank; U.uTex.value.set(1, 1); }
    U.uReady.value = c && c.ready ? c.shown * c.shown * (3 - 2 * c.shown) : 0;
    if (P.moon) U.uMoon.value.set(P.moon[0], P.moon[1], P.moon[2], 1); else U.uMoon.value.set(0, 0, 1, 0);
    const ln = CONF[id].lines || []; ln.forEach((l, i) => U.uSeg.value[i].set(l[0], l[1], l[2], l[3])); U.uSegN.value = ln.length;
    if (P.glass) { const g = P.glass; U.uGa.value.set(g[0][0], g[0][1], g[1][0], g[1][1]); U.uGb.value.set(g[2][0], g[2][1], g[3][0], g[3][1]); U.uGlass.value = 1; } else U.uGlass.value = 0;
    { const t = opts.time; U.uFl.value = .55 * Math.sin(t * 2.1) + .3 * Math.sin(t * 5.3 + 1.7) + .12 * Math.sin(t * 13.7 + Math.sin(t * 3.1) * 2); }
    U.uTime.value = opts.time; U.uPar.value.copy(opts.par || _zero); U.uFade.value = 1 - soft * .42;
    if (CONF[id].tick) CONF[id].tick(room.stations.get(id), opts.time);
    renderer.render(bg, bgCam);
    const bgc = scene.background; scene.background = null;
    isolate(id, scene, opts.keep, soft); try { renderer.render(scene, camera); } finally { restore(); scene.background = bgc; }
    return c && c.ready && c.shown < 1;   // still fading in: keep drawing
  }
  const _zero = new THREE.Vector2();

  return {
    ids, has: (id) => ids.includes(id),
    /* compile only what a painted station shows (its kept parts, the plate pass), without a stall where the driver allows */
    compileFirst(scene, camera, id) {
      const p = renderer.compileAsync(bg, bgCam);
      if (!ids.includes(id)) return Promise.all([p, renderer.compileAsync(scene, camera)]);
      /* three.js compiles every material of a scene, shown or not: so the parts go in as proxies in a scratch group (the
         scene's lights still count) */
      const st = room.stations.get(id), tmp = new THREE.Group();
      for (const k of (CONF[id].keep(st, 0) || []).filter(Boolean)) k.traverse((o) => { if (!o.isMesh) return;
        const m = new THREE.Mesh(o.geometry, o.material); m.matrixAutoUpdate = false; m.matrix.copy(o.matrixWorld); m.frustumCulled = false; tmp.add(m); });
      return Promise.all([p, renderer.compileAsync(tmp, camera, scene)]).finally(() => tmp.clear());
    },
    skipsHero: (id) => ids.includes(id) && CONF[id].hero !== true,   // a painted station that never shows its generated model
    conf: (id) => CONF[id], plates, facing, want, pose, fitOf, draw,
    ready: (id) => { const c = cache.get(id); return !!(c && (c.ready || c.failed)); },
    loaded: (id) => { const c = want(id); return c && c.loading ? c.loading.then(() => true, () => false) : Promise.resolve(false); },
    bytes: (id) => plates[id] && plates[id].files[size].bytes,
    setLevel(l) { size = l === "high" ? "high" : "medium"; U.uDetail.value = l === "high" ? 1 : 0; },
    dispose() { for (const c of cache.values()) if (c.ready) { c.tex.dispose(); c.light.dispose(); } cache.clear(); mat.dispose(); quad.geometry.dispose(); blank.dispose(); },
  };
}

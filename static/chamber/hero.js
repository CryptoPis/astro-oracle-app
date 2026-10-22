/* Oracle chamber (FULL tier): the hero assets. After the room is up and its photographic set is in, the generated
   models (scripts/hero/build.mjs: GLB, geometry only, meshopt-compressed, baked occlusion / key light / edge wear per
   vertex) replace the simple procedural objects one station at a time: the one in view first, then its neighbours,
   within the download budget (budget.js). Each arrives hidden, its shaders compile in the background (both the
   fading and the final variant, so nothing stalls), then it fades in over the old object, which is then removed.
   A station whose interactive stage is running waits until the stage ends (the stage holds the old handles).
   The look comes from a small material library by material name (shell.js surface(): the candles' flickering pools
   light these objects too), with shared tiling detail maps (hero/tex: 512 px on High, 256 px on Medium). */

const LOADER = new URL("../vendor/three-gltf-0.160.0.module.min.js", import.meta.url).href;

export async function startHeroes({ THREE, engine, room, SH, X, B, budget, level, V, STATIONS }) {
  const report = { level, plan: null, loaded: [], failed: [], deferred: [], bytes: 0 };
  const base = new URL("./hero/", import.meta.url), url = (p) => new URL(`${p}?v=${V}`, base).href;
  let manifest;
  try { manifest = await (await fetch(url("manifest.json"))).json(); } catch (e) { report.failed.push("manifest"); return report; }

  /* what the room has already cost (gzip bytes as transferred; cached files count 0) */
  let spent = 0; try { for (const e of [...performance.getEntriesByType("navigation"), ...performance.getEntriesByType("resource")]) spent += budget.sentBytes(e); } catch {}
  const conn = budget.connection(navigator.connection), facing = engine.index();
  const order = budget.stationOrder(STATIONS.map((s) => ({ id: s.id, slot: s.slot })), facing);
  /* a painted station that never shows its generated model (the painting has it, or a CC0 model stands in) skips it */
  if (engine.scenes) manifest.assets = manifest.assets.filter((a) => !engine.scenes.skipsHero(a.station));
  const plan = budget.plan(manifest, level, { conn, spent, order }); report.plan = { variant: plan.variant, total: plan.total, spent, conn, skipped: plan.skipped, items: plan.items.length };
  if (!plan.items.some((x) => x.kind === "asset")) return report;

  const { GLTFLoader, MeshoptDecoder } = await import(LOADER);
  await MeshoptDecoder.ready; try { MeshoptDecoder.useWorkers(1); } catch {}
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

  /* ── the material library ── */
  const S = plan.maps, maps = new Map(), SC = room.SC, renderer = engine.renderer;
  function map(name, k) {   // a detail map, decoded off the main thread where the browser can; shared by every asset
    const key = `${name}_${k}_${S}`; if (maps.has(key)) return maps.get(key);
    const p = new Promise((res) => { const img = new Image(); img.decoding = "async"; img.src = url(`tex/${key}.webp`);
      img.decode().then(() => { const t = new THREE.Texture(img); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4; if (k === "c") t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true;
        X.track(t); renderer.initTexture(t); res(t); }).catch(() => res(null)); });
    maps.set(key, p); return p;
  }
  let backTex = null;
  const cardBack = () => backTex || (backTex = new Promise((res) => new THREE.TextureLoader().load(B.BACK_IMG, (t) => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; X.track(t); res(t); }, undefined, () => res(null))));
  const LIB = {
    oak: { maps: "cnr", o: { color: 0xffffff, metalness: 0, roughness: 1, envMapIntensity: .35, hero: { roughMap: true, ao: .9, key: .4, edge: .6 } } },
    tabletop: { maps: "", floorPhoto: true, o: { color: 0xa07a62, metalness: 0, roughness: .5, envMapIntensity: .7, hero: { ao: .9, key: .4, edge: .4 } } },   // the room's photographed oak boards, waxed
    ebony: { maps: "cnr", src: "oak", o: { color: 0x7a5a48, metalness: 0, roughness: .9, envMapIntensity: .4, hero: { roughMap: true, ao: .9, key: .35, edge: .6 } } },
    brass: { maps: "nr", src: "gold", o: { color: 0x9a7642, metalness: .85, roughness: 2.1, envMapIntensity: 1.2, normalScale: .5, hero: { roughMap: true, ao: 1, key: .5, edge: 1 } } },   // old brass with a patina
    silver: { maps: "nr", src: "gold", o: { color: 0xd9dde6, metalness: 1, roughness: 1.0, envMapIntensity: 1.8, normalScale: .3, hero: { roughMap: true, ao: .85, key: .4, edge: .8 } } },
    copper: { maps: "nr", src: "gold", o: { color: 0xc4774c, metalness: .9, roughness: 1.4, envMapIntensity: 1.3, normalScale: .5, hero: { roughMap: true, ao: .85, key: .5, edge: 1 } } },
    pages: { maps: "", page: true, o: { color: 0xd9cdb6, metalness: 0, roughness: .86, envMapIntensity: .1, hero: { ao: .8, key: .3, edge: .1 } } },   // a page made for the page (tex.js page())
    glass: { maps: "", o: { color: 0x1c2a3c, metalness: .15, roughness: .05, envMapIntensity: 2.2, hero: { ao: .7, key: .2, edge: 0 } } },
    feather: { maps: "", o: { color: 0xf0e8da, metalness: 0, roughness: .8, emissive: 0x18120a, hero: { ao: .6, key: .45, edge: 0 } } },
    coffee: { maps: "", o: { color: 0x22100a, metalness: 0, roughness: .12, envMapIntensity: 1.1, hero: { ao: .4, key: .3, edge: 0 } } },
    water: { maps: "", o: { color: 0x0c1424, metalness: .25, roughness: .03, envMapIntensity: 2.6, hero: { ao: .4, key: .2, edge: 0 } } },
    chart: { maps: "", chart: true, o: { color: 0xffffff, metalness: 0, roughness: .85, envMapIntensity: .1, hero: { ao: .7, key: .45, edge: 0 } } },
    gold: { maps: "nr", o: { color: 0xe0b45c, metalness: .95, roughness: .95, envMapIntensity: 2.3, normalScale: .3, hero: { roughMap: true, ao: .9, key: .28, edge: 1 } } },   // burnished: the room and its flames in it, not a flat baked glow
    coin: { maps: "nr", src: "gold", o: { color: 0xe8c46c, metalness: .95, roughness: 1.1, envMapIntensity: 1.7, normalScale: .25, hero: { roughMap: true, ao: .9, key: .6, edge: 1 } } },
    iron: { maps: "nr", o: { color: 0x8e6a34, metalness: .85, roughness: 1.5, envMapIntensity: 1.0, normalScale: .6, hero: { roughMap: true, ao: .85, key: .4, edge: .8 } } },
    wax: { maps: "cnr", o: { color: 0xfff4e2, emissive: 0x2a1406, metalness: 0, roughness: 1, envMapIntensity: .3, normalScale: .5, hero: { roughMap: true, ao: .7, key: .5, edge: .3 } } },
    porcelain: { maps: "nr", o: { color: 0xeee5d6, metalness: 0, roughness: .9, envMapIntensity: 1.2, normalScale: .2, hero: { roughMap: true, ao: 1, key: .6, edge: .25 } } },   // warm ivory glaze: the room in its gloss, the cup's shadow in the well
    leather: { maps: "cnr", o: { color: 0xffffff, metalness: 0, roughness: 1, envMapIntensity: .4, hero: { roughMap: true, ao: .9, key: .4, edge: .7 } } },
    parchment: { maps: "cnr", o: { color: 0xffffff, metalness: 0, roughness: 1, envMapIntensity: .1, normalScale: .4, hero: { roughMap: true, ao: .8, key: .45, edge: .2 } } },
    gem: { maps: "", o: { color: 0x6a3cff, emissive: 0x1a0838, metalness: .2, roughness: .06, envMapIntensity: 2.2, hero: { ao: .6, key: .4, edge: 0 } } },
    velvet: { maps: "", velvet: true, o: { color: 0xd8d0ff, metalness: 0, rough: [.55, .95], hero: { rim: true, ao: .95, key: .3, edge: .2 } } },
    cardBack: { maps: "", back: true, o: { color: 0xffffff, metalness: 0, roughness: .55, envMapIntensity: .3, hero: { ao: .6, key: .3, edge: 0 } } },
  };
  /* one asset's materials: library settings, its own texture transform (the GLB stores uv in 0..1 over its range) */
  async function materials(names, uv, extra) {
    const out = {};
    for (const name of names) { const L = LIB[name] || LIB.oak, src = L.src || name, o = { ...L.o }, hero = { ...o.hero, glow: name === "coin" ? extra.glow : undefined };
      delete o.hero; const ns = o.normalScale; delete o.normalScale;
      const tx = async (k) => { const t = await map(src, k); if (!t) return null; const c = t.clone(); c.repeat.set(uv.repeat[0], uv.repeat[1]); c.offset.set(uv.offset[0], uv.offset[1]); c.needsUpdate = false; return c; };
      if (L.maps.includes("c")) o.map = await tx("c");
      if (L.maps.includes("n")) { o.normalMap = await tx("n"); if (o.normalMap) o.normalScale = new THREE.Vector2(ns || 1, ns || 1); }
      if (L.maps.includes("r")) o.roughnessMap = await tx("r");
      if (!o.roughnessMap) hero.roughMap = false;
      if (L.velvet) { const vm = room.shell.mats.velvet.map; if (vm) { const c = vm.clone(); c.repeat.set(uv.repeat[0], uv.repeat[1]); c.offset.set(uv.offset[0], uv.offset[1]); o.map = c; o.bumpMap = c; o.bumpScale = 1.5; } }
      if (L.back) { const t = await cardBack(); if (t) o.map = t; }   // these keep the uv as authored (rawUV below)
      if (L.chart) o.map = X.T.chart;
      if (L.page) { o.map = X.page(level === "high" ? 1024 : 512); o.map.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy()); }
      if (L.floorPhoto) { const f = room.shell.mats.floor;   // these keep the uv as authored (rawUV below): metres over a tile
        if (f.map) { o.map = f.map.clone(); o.map.repeat.set(1, 1); o.map.offset.set(0, 0); o.map.anisotropy = 8; }
        if (f.normalMap) { o.normalMap = f.normalMap.clone(); o.normalMap.repeat.set(1, 1); o.normalMap.offset.set(0, 0); o.normalScale = new THREE.Vector2(.6, .6); } }
      if (o.metalness > .1 || o.envMapIntensity) o.envMap = room.envFor();
      const rough = o.rough || [.5, .9]; delete o.rough;
      out[name] = SH.surface(THREE, SC, { ...o, macro: "none", rough, hero });
      if (out[name].envMap) room.reflective.add(out[name]);   // a later capture updates it too
    }
    return out;
  }

  /* materials whose image is not a tiling detail map keep the uv as authored (0..1): the card's back, the chart, the
     coffee (the stage paints its swirl over it). The GLB stores uv over the asset's range: undo it on those meshes */
  const RAW = new Set(["cardBack", "chart", "coffee", "tabletop", "pages"]);
  function rawUV(mesh, uv) { const a = mesh.geometry.attributes.uv; if (!a) return; const out = new Float32Array(a.count * 2);
    for (let i = 0; i < a.count; i++) { out[i * 2] = a.getX(i) * uv.repeat[0] + uv.offset[0]; out[i * 2 + 1] = a.getY(i) * uv.repeat[1] + uv.offset[1]; }
    mesh.geometry.setAttribute("uv", new THREE.BufferAttribute(out, 2)); }
  const hideWax = (c) => { if (c && c.children[0]) c.children[0].visible = false; };   // F.candle: [wax, flame, glow]; the model brings its own wax

  /* ── per station: which old objects stay (null: all of them; the model is only added), and the handles the stages
     and the reactions use ── */
  const ADAPT = {
    gift(st, h) { st.lid = h.lid; st.body = h.body; return [st.hit, st.newGlow, st.rays, st.inner]; },
    tarot(st, h) { st.deck = h.deck; st.box = h.box; st.lid = h.lid; hideWax(st.candle); return [st.hit, st.newGlow, st.candle]; },
    sphere(st) { return [st.hit, st.newGlow, st.ball, st.halo]; },
    advisor(st) { hideWax(st.candle); return [st.hit, st.newGlow, st.candle, ...st.grp.children.filter((o) => o.isLight)]; },
    dream(st, h, lib) { st.desk = h.desk; st.quill = h.quill; if (lib.pages) { st.pageMat = lib.pages; } return [st.hit, st.newGlow]; },
    num(st, h) { const next = [h.ring0, h.ring1, h.ring2]; next.forEach((r, i) => { const o = st.rings[i]; if (o) { r.rotation.z = o.rotation.z; if (o.userData.target != null) r.userData.target = o.userData.target; } });
      st.rings.splice(0, st.rings.length, ...next); return [st.hit, st.newGlow]; },
    chart(st) { return [st.hit, st.newGlow]; },
    aura(st) { st.grp.attach(st.glass); return [st.hit, st.newGlow, st.glass, ...st.grp.children.filter((o) => o.isPoints)]; },
    coffee(st, h) { st.cup = h.cup; st.coffee = h.coffee && (h.coffee.isMesh ? h.coffee : h.coffee.children.find((c) => c.isMesh)); return [st.hit, st.newGlow]; },
    moon() { return null; },
  };
  const contactOf = (name) => { const a = manifest.assets.find((x) => x.name === name); return !a || a.contact !== false; };

  /* ── loading, one asset at a time ── */
  const frames = (n) => new Promise((r) => { const f = () => (--n <= 0 ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); });
  const busyStation = (id) => engine.focused === id && engine.stageActive;
  const shadowMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uOp: { value: 0 } },
    vertexShader: "varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: "uniform float uOp; varying vec2 vUv; void main() { float d = length(vUv - 0.5) * 2.0; gl_FragColor = vec4(0.015, 0.008, 0.02, (1.0 - smoothstep(0.2, 1.0, d)) * uOp); }" });
  for (const it of plan.items) { const m = it.kind === "map" && it.path.match(/^tex\/(\w+?)_([cnr])_\d+\.webp$/); if (m) map(m[1], m[2]); }   // the planned maps start downloading together
  const done = async () => { engine.setLoading && engine.setLoading(false);
    if (report.loaded.length) { if (engine.recapture) await engine.recapture(); engine.rewarm && engine.rewarm(); } };   // the reflections now show the models too
  for (const it of plan.items) {
    if (it.kind !== "asset") continue;
    engine.setLoading && engine.setLoading(true);
    const st = room.stations.get(it.station), adapt = ADAPT[it.station];
    if (!st || !adapt) continue;
    try {
      const gltf = await loader.loadAsync(url(it.path)), root = gltf.scene.children[0] || gltf.scene;
      const uv = (root.userData && root.userData.uv) || { offset: [0, 0], repeat: [1, 1] };
      const names = new Set(); root.traverse((o) => { if (o.isMesh) names.add(o.material.name); });
      const lib = await materials([...names], uv, { glow: st.open });
      const nodes = {}; root.traverse((o) => { if (o.name) { const k = o.name.replace(/_\d+$/, ""); if (!nodes[k]) nodes[k] = o; }   // the loader makes repeated names unique ("coffee_1")
        if (o.isMesh) { const n = o.material.name; if (RAW.has(n)) rawUV(o, uv); o.material = lib[n] || lib.oak; o.castShadow = true; o.receiveShadow = false; } });   // the bake carries their own shadows: no shadow-map lookups on them (they still cast onto the floor)
      const mats = Object.values(lib);
      // compile while hidden: the fading (transparent) and the final (opaque) programs, so the swap never stalls
      root.visible = false; st.grp.add(root);
      const compile = async () => { try { await Promise.race([renderer.compileAsync(root, engine.camera, engine.scene), new Promise((r) => setTimeout(r, 4000))]); } catch {} };
      mats.forEach((m) => { m.transparent = true; m.opacity = 0; m.depthWrite = false; }); root.visible = true; await compile();   // drawn invisibly meanwhile
      mats.forEach((m) => { m.transparent = false; }); await compile();
      mats.forEach((m) => { m.transparent = true; });
      while (busyStation(it.station)) { if (!report.deferred.includes(it.name)) report.deferred.push(it.name); await new Promise((r) => setTimeout(r, 500)); }
      // a soft contact shadow on the floor under the new object (not for the wall's astrolabe or the sill's bowl)
      let sh = null;
      if (contactOf(it.name)) { const box = new THREE.Box3().setFromObject(root), size = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3()); st.grp.worldToLocal(c);
        sh = new THREE.Mesh(new THREE.PlaneGeometry(Math.min(size.x, 1.6) * 1.2, Math.min(size.z, 1.6) * 1.2).rotateX(-Math.PI / 2), shadowMat.clone()); sh.position.set(c.x, .004 - st.grp.position.y, c.z); sh.renderOrder = 1; st.grp.add(sh); }
      // the fade: the new object over the old, then the old one goes
      const t0 = performance.now(), DUR = B.reduced ? 1 : 700;
      await new Promise((done) => { const tick = () => { const k = Math.min(1, (performance.now() - t0) / DUR), e = k * k * (3 - 2 * k);
        mats.forEach((m) => { m.opacity = e; m.depthWrite = e > .5; }); if (sh) sh.material.uniforms.uOp.value = .55 * e; engine.kick(); if (k < 1) requestAnimationFrame(tick); else done(); }; tick(); });
      mats.forEach((m) => { m.transparent = false; m.opacity = 1; m.depthWrite = true; });
      const kept = adapt(st, nodes, lib);
      if (kept) { const keep = new Set([root, sh, ...kept].filter(Boolean));
        for (const o of [...st.grp.children]) if (!keep.has(o) && !o.userData.stageOwned && !o.userData.keep) { st.grp.remove(o); o.traverse((x) => { if (x.geometry && !x.userData.shared) x.geometry.dispose(); }); } }
      room.heroGold(mats.filter((m) => m.metalness > .5));
      renderer.shadowMap.needsUpdate = true; engine.kick();
      report.loaded.push(it.name); report.bytes += it.gzip;
      await frames(2);
    } catch (e) { console.warn("hero", it.name, e); report.failed.push(it.name); }
  }
  await done();
  return report;
}

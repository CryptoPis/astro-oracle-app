/* Oracle chamber (FULL tier): the WebGL engine. Renderer, camera navigation, picking, glides and the loop.
   Navigation: swipe left/right turns between the ten objects (inertia, then a calm settle, no overshoot); swipe up
   looks at the dome; tilt adds a very small parallax. Rendering stops while a panel covers the room, while the app is
   hidden, and when nothing moves. */

const TAU = Math.PI * 2;
/* the app's one easing curve, cubic-bezier(.2,.7,.1,1), as a function of time 0..1 */
export function ease(x) {
  const ax = .2, ay = .7, bx = .1, by = 1;
  let t = x; for (let i = 0; i < 6; i++) { const cx = 3 * ax * t * (1 - t) ** 2 + 3 * bx * t * t * (1 - t) + t ** 3 - x;
    const d = 3 * ax * (1 - t) ** 2 + 6 * (bx - ax) * t * (1 - t) + 3 * (1 - bx) * t * t; if (Math.abs(d) < 1e-6) break; t -= cx / d; t = Math.min(1, Math.max(0, t)); }
  return 3 * ay * t * (1 - t) ** 2 + 3 * by * t * t * (1 - t) + t ** 3;
}

/* Graphics levels inside FULL. High: pixel ratio up to 1.75, shadows from the moon and the central candle, half-res
   bloom, 1024 px textures. Medium: up to 1.4, the moon's shadow only, glow sprites instead of bloom, 512 px textures.
   The level is chosen by measuring (rules in tier.js): 40 frames, starting 10 frames after the shaders have really
   finished compiling, frames over 100 ms (stalls) left out. High that is too slow steps down to Medium and measures
   again; only Medium that is too slow as well leaves for LITE (ctx.onSlow), which is then remembered for this build
   only. ?gfx=high|medium forces a level (no changes, no LITE). */
export const GFX = { high: { dpr: 1.75, tex: 1024, bloom: true }, medium: { dpr: 1.4, tex: 512, bloom: false } };
/* Inside a level the render scale and the particle share adapt to the measured frame time (rules in adapt.js). */

/* two patches of three.js's shader chunks, for every built-in material:
   - the colour finish: lift the exposure, roll the highlights off, write display-ready sRGB (also into the bloom's target, so High
     and Medium look alike) and raise the black point to the palette's night (#0b0710)
   - soft warm shadows: a shadowed light keeps 38 % of its strength, tinted warm, instead of going black
   The roll-off (chShoulder) leaves everything below 0.62 untouched, so the room keeps its measured brightness, and bends the
   rest towards 1.0 on the brightest channel (the hue stays): a candle-lit card or a flame's halo never clips to flat white. */
export const SHOULDER = "vec3 chShoulder(vec3 c) { float m = max(c.r, max(c.g, c.b)); const float K = 0.62;"
  + " if (m <= K) return c; float r = K + (1.0 - K) * (1.0 - exp(-(m - K) / (1.0 - K))); return c * (r / m); }";
function colourFinish(THREE) {
  const C = THREE.ShaderChunk;
  if (C.colorspace_fragment.includes("CH_FINISH")) return;
  C.common += "\n" + SHOULDER + "\n";
  C.colorspace_fragment = "/* CH_FINISH */ gl_FragColor.rgb = chShoulder(gl_FragColor.rgb * 1.3); gl_FragColor = sRGBTransferOETF( gl_FragColor );"   // exposure +0.38 stop
    + " gl_FragColor.rgb = vec3(0.0431, 0.0275, 0.0627) + gl_FragColor.rgb * vec3(0.9569, 0.9725, 0.9373);";
  C.shadowmap_pars_fragment += "\nvec3 chShade( float s ) { return mix( vec3( 0.38, 0.33, 0.28 ), vec3( 1.0 ), s ); }\n";
  C.lights_fragment_begin = C.lights_fragment_begin.replace(/directLight\.color \*= \( directLight\.visible && receiveShadow \) \? (get\w*Shadow\([^;]*\)) : 1\.0;/g,
    "directLight.color *= chShade( ( directLight.visible && receiveShadow ) ? $1 : 1.0 );");
}

export async function createFull(THREE, B, ctx, mods) {
  const { STATIONS, STEP } = ctx;
  let forcedGfx = null; try { if (B.S.demo) forcedGfx = new URLSearchParams(location.search).get("gfx"); } catch {}   // measuring tools, browser demo only
  if (!GFX[forcedGfx]) forcedGfx = null;
  let gfx = forcedGfx || "high";
  const host = ctx.host, AD = mods.adapt;
  let quality = { scale: 1, calm: 0, last: 0 };   // adaptive render scale (adapt.js), on top of the level's pixel ratio
  const dprOf = (level) => Math.min(devicePixelRatio || 1, GFX[level].dpr) * quality.scale;
  colourFinish(THREE);
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance", stencil: false });
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;   // the encoding happens in the colour finish
  renderer.setPixelRatio(dprOf(gfx)); renderer.setSize(innerWidth, innerHeight);
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.shadowMap.autoUpdate = false;
  const cv = renderer.domElement; cv.className = "ch-gl"; cv.setAttribute("aria-hidden", "true"); host.append(cv);

  const X = mods.tex.makeTextures(THREE, B), F = mods.fx.makeFx(THREE, X);
  const room = mods.room.buildRoom(THREE, B, X, F, { STEP, STATIONS, renderer, SH: mods.shell });
  const scene = room.scene;
  performance.mark("chamber-room-built");
  /* the painted scenes (scenes.js): a station with a painting is drawn as that painting with its 3D object in front, from
     a camera fitted to the painting; one swipe moves one station (the panels slide like turning). Stations without a
     painting, and the dome, keep the room's own view from its middle. */
  let scenes = null;
  if (mods.load) try { scenes = await (await mods.load("scenes")).createScenes({ THREE, renderer, room, B, V: mods.V || "dev", level: gfx, STATIONS, first: STATIONS[0].id }); }
  catch (e) { console.warn("chamber scenes", e); scenes = null; }
  const P = !!scenes;
  /* the particle layers' point sizes follow the pixel ratio; their share follows the level and the adaptive scale */
  const particles = () => { F.setPx(renderer.getPixelRatio()); F.setBudget(AD.particleShare(gfx, quality.scale)); };
  particles();
  room.setShadows(gfx); renderer.shadowMap.needsUpdate = true;
  let post = GFX[gfx].bloom && renderer.capabilities.isWebGL2 ? mods.post.makePost(THREE, renderer) : null;
  let texSize = 0, texDone = null, compiling = false, warm = 0, warmDone = null, warmRT = null;
  const warmCam = new THREE.PerspectiveCamera();
  /* first draws: a driver finishes some shader variants and uploads only the first time an object is really drawn
     (ANGLE/D3D, many phone GPUs), which made the first turn round the room stutter. So once the textures are in,
     the room is drawn once towards each object and up at the dome into a small hidden target, one view per frame,
     while the room is still and nobody is turning yet. */
  function warmStep() {
    if (!warmRT) warmRT = new THREE.WebGLRenderTarget(192, 192, { samples: post ? 2 : 0 });
    const k = 11 - warm; warmCam.copy(camera); warmCam.aspect = 1; warmCam.position.set(0, 1.45, 0);
    if (k < 10) warmCam.lookAt(Math.sin(k * STEP) * 3, 1.2, -Math.cos(k * STEP) * 3); else warmCam.lookAt(0, 9, -2);
    warmCam.updateProjectionMatrix(); renderer.setRenderTarget(warmRT); renderer.render(scene, warmCam); renderer.setRenderTarget(null);
    if (--warm === 0) { warmRT.dispose(); warmRT = null; if (warmDone) warmDone(); }
  }
  const texReady = new Promise((r) => { texDone = r; });
  function loadTextures() {   // once, at the level's size, after the first frames
    if (texSize) return; texSize = GFX[gfx].tex;
    // each image goes to the GPU the frame it is swapped in (initTexture), not the first time its object is in view
    /* painted everywhere (every station and the dome): the room's stone, floor and rug photographs are never seen, so they
       are not fetched (about 1.2 MB on High), and the room is not warmed up nor its late effects compiled */
    const allPainted = P && STATIONS.every((s) => scenes.has(s.id)) && scenes.has("horo");
    (allPainted ? Promise.resolve([]) : room.upgrade(gfx, (t) => renderer.initTexture(t))).then(async (failed) => { if (failed.length) console.warn("chamber textures", failed);
      try { await Promise.race([renderer.compileAsync(scene, camera), new Promise((r) => setTimeout(r, 2500))]); } catch {}
      await captureReflections();   // before the warm-up, so the materials that switch to them compile out of sight
      if (!allPainted) { warm = 11; await new Promise((r) => { warmDone = r; kick(); }); }
      texDone({ level: gfx, size: texSize, failed, painted: allPainted }); kick();
      if (!allPainted && room.late && room.late.length) await api.showLate(room.late);   // the extra effects, compiled in the background
      /* then the hero assets, one station at a time, within the budget */
      if (mods.load) api.heroes = Promise.all([mods.load("hero"), mods.load("budget")]).then(([H, BG]) =>
        H.startHeroes({ THREE, engine: api, room, SH: mods.shell, X, B, budget: BG, level: gfx, V: mods.V || "dev", STATIONS }))
        .catch((e) => { console.warn("chamber heroes", e); return { failed: [String(e)] }; }); });
  }
  /* the room's own reflections (reflect.js): from the middle of the room for the metals and the glaze, and from the
     aura mirror's place for its glass; made once the photographic set is in and again when the hero models are */
  let refl = null, mirrorRT = null;
  async function captureReflections() {
    try {
      if (!refl) refl = (await mods.load("reflect")).createReflections(THREE, renderer);
      const env = refl.room(scene, new THREE.Vector3(0, 1.5, 0), gfx === "high" ? 256 : 128);
      const st = room.stations.get("aura"), glass = st && st.glass;
      if (glass) { const at = glass.getWorldPosition(new THREE.Vector3()), nrm = new THREE.Vector3(0, 0, 1).transformDirection(glass.matrixWorld);
        mirrorRT = refl.mirror(scene, at.addScaledVector(nrm, .03), [st.grp], gfx === "high" ? 512 : 256, mirrorRT); }
      room.setReflections(env, mirrorRT && mirrorRT.texture); kick();
    } catch (e) { console.warn("chamber reflections", e); }
  }
  async function setGfx(level) {
    if (level === gfx || !GFX[level]) return; gfx = level;
    compiling = true;   // hold the last frame while the shaders for the new light set compile
    renderer.setPixelRatio(dprOf(level)); renderer.setSize(innerWidth, innerHeight);
    if (post && !GFX[level].bloom) { post.dispose(); post = null; }
    else if (!post && GFX[level].bloom && renderer.capabilities.isWebGL2) post = mods.post.makePost(THREE, renderer);
    if (post) post.setSize(...renderer.getDrawingBufferSize(new THREE.Vector2()).toArray());
    room.setShadows(level); renderer.shadowMap.needsUpdate = true; particles(); if (scenes) scenes.setLevel(level);
    try { await Promise.race([renderer.compileAsync(scene, camera), new Promise((r) => setTimeout(r, 2500))]); } catch {}
    compiling = false; kick();
  }
  /* adaptive quality: once the level is settled, every WINDOW frames the render scale may step (adapt.js) */
  let qSamples = [], settledLevel = !!forcedGfx, loading = false;
  function adaptStep(rawMs, now) {
    if (!settledLevel || compiling || warm || loading) { qSamples = []; return; }   // a model arriving is not the device's pace
    qSamples.push(rawMs); if (qSamples.length < AD.WINDOW) return;
    const q = AD.quantile(qSamples); qSamples = [];
    const next = AD.adapt(quality, q, now, gfx), changed = next.scale !== quality.scale; quality = next;
    if (changed) { renderer.setPixelRatio(dprOf(gfx)); renderer.setSize(innerWidth, innerHeight);
      if (post) post.setSize(...renderer.getDrawingBufferSize(new THREE.Vector2()).toArray()); particles(); }
  }
  const camera = new THREE.PerspectiveCamera(66, innerWidth / innerHeight, .05, 40);
  const EYE = 1.45;
  /* the eye's base position (before the parallax and the breathing are added); par: the parallax in -1..1 from the
     tilt or the finger, parT its target */
  const eye = new THREE.Vector3(0, EYE, 0), par = new THREE.Vector2(), parT = new THREE.Vector2(), tiltPar = new THREE.Vector2();
  const _r = new THREE.Vector3(), _u = new THREE.Vector3();
  let holdUntil = 0;   // the room holds its last frame while a sheet is being scrolled (engine.hold)
  const hooks = new Set();   // called after every drawn frame (engine.onFrame): HTML labels that follow the 3D view

  /* ── pose: yaw/pitch in the room, or a focus on one object ── */
  const nav = { yaw: 0, yawT: 0, pitch: -.1, pitchT: -.1, tiltY: 0, tiltP: 0, tY: 0, tP: 0, up: false };
  const pose = { pos: new THREE.Vector3(0, EYE, 0), look: new THREE.Vector3(), off: 0, ox: 0, oy: 0, soft: 0 };   // soft: 1 = a room-camera stage over a painting (the plate out of focus); ox, oy: a painted camera's frustum shift (px)
  let focus = null;   // { id, from: {pos, look, off}, to: {...}, t0, dur, resolve }
  let focused = null; // station id while focused
  const roomLook = (out) => out.set(Math.sin(nav.yaw + nav.tiltY) * Math.cos(nav.pitch + nav.tiltP), Math.sin(nav.pitch + nav.tiltP), -Math.cos(nav.yaw + nav.tiltY) * Math.cos(nav.pitch + nav.tiltP)).add(pose.pos);
  const index = () => ((Math.round(nav.yaw / STEP) % 10) + 10) % 10;

  const painted = (id) => P && scenes.has(id) && id !== "horo";   // a station with its own painted camera (the dome keeps the room's)
  /* a painted station's camera at rest, at the glide's end ("panel": a little closer, raised over the panel; "stage": the
     stage's own angle and closeness) */
  function paintedPose(id, mode) {
    const cf = scenes.conf(id), W = innerWidth, H = innerHeight;
    if (mode === "stage") { const sg = cf.stage || {}, p = scenes.pose(id, W, H, sg.zoom || 1.3, sg.el != null ? sg.el : null); return { pos: p.pos, look: p.look, off: sg.off || 0, ox: p.ox, oy: p.oy, soft: sg.soft || 0 }; }
    if (mode === "panel") { const p = scenes.pose(id, W, H, cf.panelZoom || 1.12); return { pos: p.pos, look: p.look, off: cf.panelOff != null ? cf.panelOff : .3, ox: p.ox, oy: p.oy }; }
    const p = scenes.pose(id, W, H); return { pos: p.pos, look: p.look, off: 0, ox: p.ox, oy: p.oy };
  }
  /* a stage made for the room's own camera (stage: "room") keeps it, the painting glued and blurred behind */
  function focusPose(id, mode) {
    if (painted(id) && !(mode === "stage" && scenes.conf(id).stage === "room")) return paintedPose(id, mode);
    const st = room.stations.get(id);
    if (id === "horo" || !st) {   // the dome: look up from the middle of the room (also when opened from the compass)
      nav.up = true; nav.pitch = nav.pitchT = 1.02;
      const look = roomLook(new THREE.Vector3()); return { pos: new THREE.Vector3(0, EYE, 0), look, off: mode === "panel" ? .3 : 0, ox: 0, oy: 0 }; }
    const c = st.center, flat = new THREE.Vector3(-c.x, 0, -c.z).normalize();
    const dist = st.dist * (mode === "stage" ? (st.stageDist || 1) : (st.panelDist || 1));   // panelDist: stands back so the object shows above the panel
    const pos = c.clone().addScaledVector(flat, dist); pos.y = Math.max(.95, c.y + dist * (st.stageRise != null && mode === "stage" ? st.stageRise : .42));
    return { pos, look: c.clone(), off: mode === "panel" ? .36 : (st.stageOff || 0), ox: 0, oy: 0, soft: 1 };
  }
  function glide(to, dur = 900) {
    return new Promise((resolve) => { const from = { pos: eye.clone(), look: currentLook.clone(), off: pose.off, ox: pose.ox, oy: pose.oy, soft: pose.soft };
      if (focus && focus.resolve) focus.resolve(); focus = { from, to, t0: performance.now(), dur: B.reduced ? 1 : dur, resolve }; kick(); });
  }
  const currentLook = new THREE.Vector3();

  /* ── input ── */
  let ptr = null, stage = null, paused = false;
  const turnK = () => P ? STEP / innerWidth : (TAU / innerWidth) * .42;   // yaw per px of swipe: painted, one screen = one station
  const pick = (x, y, list) => { if (P && !nav.up && painted(STATIONS[index()].id)) return STATIONS[index()].id;   // a painting: a touch anywhere opens it
    const ray = new THREE.Raycaster(), v = new THREE.Vector2((x / innerWidth) * 2 - 1, -(y / innerHeight) * 2 + 1);
    ray.setFromCamera(v, camera); const hits = ray.intersectObjects(list, false); return hits.length ? hits[0].object.userData.station : null; };
  const ringHits = () => [...room.stations.values()].filter((s) => s.id !== "horo").map((s) => s.hit);
  const touchPar = (e) => parT.set(Math.max(-1, Math.min(1, (e.clientX / innerWidth - .5) * 2)), Math.max(-1, Math.min(1, (e.clientY / innerHeight - .5) * -2)));
  function down(e) {
    touchPar(e);
    if (stage && stage.down && stage.down(e)) return;
    ptr = { x: e.clientX, y: e.clientY, t: performance.now(), yaw: nav.yaw, axis: null, hist: [[performance.now(), e.clientX]] };
    try { cv.setPointerCapture(e.pointerId); } catch {}
  }
  function move(e) {
    if (ptr || e.buttons) touchPar(e);
    if (stage && stage.move && stage.move(e)) return;
    if (!ptr || focused) return; const dx = e.clientX - ptr.x, dy = e.clientY - ptr.y;
    if (!ptr.axis && Math.hypot(dx, dy) > 8) ptr.axis = Math.abs(dx) > Math.abs(dy) ? "x" : "y";
    if (ptr.axis === "x" && !nav.up) { nav.yaw = nav.yawT = ptr.yaw - dx * turnK(); ptr.hist.push([performance.now(), e.clientX]); if (ptr.hist.length > 6) ptr.hist.shift(); ctx.onTurning(); kick(); }
    if (ptr.axis === "y" && Math.abs(dy) > 50 && !ptr.done) { ptr.done = true; if (dy < 0 && !nav.up) lookUp(true); else if (dy > 0 && nav.up) lookUp(false); }
  }
  function up(e) {
    parT.copy(tiltPar);
    if (stage && stage.up && stage.up(e)) return;
    if (!ptr) return; const p = ptr; ptr = null;
    if (!p.axis && performance.now() - p.t < 450) { if (focused) return ctx.onTapFocused && ctx.onTapFocused(e);
      const id = pick(e.clientX, e.clientY, nav.up ? [room.stations.get("horo").hit] : ringHits()); if (id) ctx.onPick(id); return; }
    if (p.axis === "x") { const h = p.hist, a = h[0], b = h[h.length - 1], dt = Math.max(16, b[0] - a[0]);
      const v = -(b[1] - a[1]) / dt * turnK() * 1000;   // rad/s
      if (P) { const from = Math.round(p.yaw / STEP), d = nav.yaw / STEP - from, fl = v / STEP;   // painted: a flick or a third of the screen moves one station
        nav.yawT = (from + (Math.abs(fl) > 1.2 ? Math.sign(fl) : Math.abs(d) > .3 ? Math.sign(d) : 0)) * STEP; }
      else nav.yawT = Math.round((nav.yaw + Math.max(-1.2, Math.min(1.2, v * .28))) / STEP) * STEP;
      kick();
      ctx.onTurned(((Math.round(nav.yawT / STEP) % 10) + 10) % 10); }
  }
  cv.addEventListener("pointerdown", down); addEventListener("pointermove", move, { passive: true }); addEventListener("pointerup", up); addEventListener("pointercancel", up);

  function lookUp(on) { if (focused) return; nav.up = on; nav.pitchT = on ? 1.02 : -.1; ctx.onLook(on); B.haptic.soft(); kick(); }

  /* tilt parallax: Telegram's DeviceOrientation, or the browser's; tiny and smoothed */
  let tiltBase = null;
  const onTilt = (beta, gamma) => { if (beta == null || gamma == null) return; if (!tiltBase) tiltBase = { beta };
    nav.tY = Math.max(-1, Math.min(1, gamma / 40)) * .03; nav.tP = Math.max(-1, Math.min(1, (beta - tiltBase.beta) / 40)) * -.02;
    tiltPar.set(Math.max(-1, Math.min(1, gamma / 30)), Math.max(-1, Math.min(1, (beta - tiltBase.beta) / 30))); if (!ptr) parT.copy(tiltPar); kick(); };
  const tgo = B.tg && B.tg.DeviceOrientation;
  const tgTilt = () => onTilt(tgo.beta * 57.3, tgo.gamma * 57.3), winTilt = (e) => onTilt(e.beta, e.gamma);
  if (!B.reduced) { try { if (tgo && tgo.start && B.tg.isVersionAtLeast && B.tg.isVersionAtLeast("8.0")) { tgo.start({ refresh_rate: 50 }); B.tg.onEvent("deviceOrientationChanged", tgTilt); }
    else addEventListener("deviceorientation", winTilt); } catch { addEventListener("deviceorientation", winTilt); } }

  /* ── guide light for the first visit ── */
  const orb = F.glow(X.T.glow, 0xffe2a8, .35, 0); scene.add(orb); const orbCore = F.glow(X.T.glow, 0xffffff, .12, 0); orb.add(orbCore); orbCore.scale.set(.35, .35, 1);
  let orbTo = null;

  /* ── loop ── */
  const TR = mods.tier;
  let raf = 0, last = 0, t0 = performance.now(), frames = 0, settled = 0, samples = [], mStart = Infinity;   // mStart: the frame the measuring window opens
  const ready = new Promise((r) => { ctx._ready = r; });
  function kick() { if (!raf && !paused && !document.hidden) { last = performance.now(); raf = requestAnimationFrame(frame); } }
  function frame(now) {
    raf = 0; const rawMs = now - last, dt = Math.min(.05, rawMs / 1000); last = now;   // the window measures the real frame time, not the clamped step
    if (paused || document.hidden) return;
    const k = 1 - Math.exp(-dt * 7.5);
    nav.yaw += (nav.yawT - nav.yaw) * (ptr && ptr.axis === "x" ? 1 : k);
    nav.pitch += (nav.pitchT - nav.pitch) * (1 - Math.exp(-dt * 5));
    nav.tiltY += (nav.tY - nav.tiltY) * k; nav.tiltP += (nav.tP - nav.tiltP) * k;
    if (focus) { const p = Math.min(1, (now - focus.t0) / focus.dur), e = ease(p);
      eye.lerpVectors(focus.from.pos, focus.to.pos, e); currentLook.lerpVectors(focus.from.look, focus.to.look, e); pose.off = focus.from.off + (focus.to.off - focus.from.off) * e;
      pose.ox = focus.from.ox + ((focus.to.ox != null ? focus.to.ox : 0) - focus.from.ox) * e; pose.oy = focus.from.oy + ((focus.to.oy != null ? focus.to.oy : 0) - focus.from.oy) * e;
      pose.soft = focus.from.soft + ((focus.to.soft || 0) - focus.from.soft) * e;
      if (p >= 1) { const r = focus.resolve; focus = null; r && r(); } }
    else if (!focused) { eye.copy(pose.pos); roomLook(currentLook); }
    if (!B.reduced) { const kp = 1 - Math.exp(-dt * 3); par.x += (parT.x - par.x) * kp; par.y += (parT.y - par.y) * kp; }
    if (orbTo) { orb.position.lerp(orbTo, 1 - Math.exp(-dt * 2.4)); orb.material.opacity += (.9 - orb.material.opacity) * k; orbCore.material.opacity = orb.material.opacity; }
    else if (orb.material.opacity > .001) { orb.material.opacity *= 1 - k; orbCore.material.opacity = orb.material.opacity; }
    if (P) { const t = (now - t0) / 1000; room.update(t, dt, camera); if (stage && stage.update) stage.update(t, dt);
      if (compiling || (now < holdUntil && !focus && !warm)) { raf = requestAnimationFrame(frame); return; }
      if (warm) warmStep();
      if (!focused) scenes.facing(STATIONS[index()].id);
      if (post) post.render(drawPanels); else drawPanels(null);
      return after(now, rawMs); }
    camera.position.copy(eye); camera.lookAt(currentLook);
    /* parallax and breathing (none with reduced motion): the eye shifts a few centimetres with the tilt or the finger and
       rises and falls by a few millimetres; it keeps looking at the same point, so near things slide against far ones */
    if (!B.reduced) { const tt = (now - t0) / 1000, near = focused ? .5 : 1;
      _r.setFromMatrixColumn(camera.matrixWorld, 0); _u.setFromMatrixColumn(camera.matrixWorld, 1);
      camera.position.addScaledVector(_r, (par.x * .045 + Math.sin(tt * .31) * .004) * near).addScaledVector(_u, (par.y * .03 + Math.sin(tt * .83) * .0045) * near);
      camera.lookAt(currentLook); }
    applyOffset();
    const t = (now - t0) / 1000; room.update(t, dt, camera); if (stage && stage.update) stage.update(t, dt);
    if (compiling || (now < holdUntil && !focus && !warm)) { raf = requestAnimationFrame(frame); return; }   // hold the last frame
    if (warm) warmStep();
    if (post) post.render(scene, camera); else renderer.render(scene, camera);
    after(now, rawMs);
  }
  function after(now, rawMs) {
    for (const f of hooks) f(now);
    adaptStep(rawMs, now);
    frames++; if (frames === 2) { ctx._ready(); if (forcedGfx) loadTextures(); }   // a forced level needs no measuring
    if (frames >= mStart && samples.length < TR.WINDOW) { samples.push(rawMs); if (samples.length === TR.WINDOW) decide(TR.windowAverage(samples)); }
    const moving = Math.abs(nav.yawT - nav.yaw) > 1e-4 || Math.abs(nav.pitchT - nav.pitch) > 1e-4 || focus || ptr;
    settled = moving ? 0 : settled + 1;
    raf = requestAnimationFrame(frame);   // the room is alive (candles, dust): keep drawing while visible and uncovered
  }
  let measured = null; const measures = [];   // [level, average ms] of every window, for tools and the Profile label
  function decide(avgMs) {   // after a window: keep the level, step High down to Medium and measure again, or leave for LITE
    measured = Math.round(avgMs * 10) / 10; measures.push([gfx, measured]);
    const step = TR.nextStep(gfx, avgMs, { forced: ctx.forced, fixedLevel: !!forcedGfx });
    if (step === "lite") { ctx.onSlow(); return; }
    if (step === "medium") { setGfx("medium").then(() => { samples = []; mStart = frames + TR.SETTLE; }); return; }   // textures wait for the verdict
    settledLevel = true; loadTextures();
  }
  /* ── painted mode: the panels in view, each drawn from its own camera inside its own part of the screen ── */
  const _look = new THREE.Vector3();
  function place(pos, look, near) {   // the eye, with the parallax and the breathing (none with reduced motion)
    camera.position.copy(pos); camera.lookAt(look);
    if (B.reduced) return;
    const tt = (performance.now() - t0) / 1000;
    _r.setFromMatrixColumn(camera.matrixWorld, 0); _u.setFromMatrixColumn(camera.matrixWorld, 1);
    camera.position.addScaledVector(_r, (par.x * .045 + Math.sin(tt * .31) * .004) * near).addScaledVector(_u, (par.y * .03 + Math.sin(tt * .83) * .0045) * near);
    camera.lookAt(look);
  }
  function aim(p, W, H) {
    if (p.dome || !painted(p.id)) {   // the room's own view from its middle
      camera.fov = 66; let off = 0;
      if (focused === p.id) { place(eye, currentLook, .5); off = pose.off; }
      else { const yaw = p.dome ? nav.yaw : STATIONS.find((s) => s.id === p.id).slot * STEP, pitch = p.dome ? 1.02 : -.1;
        _look.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch)).add(pose.pos); place(pose.pos, _look, 1); }
      camera.setViewOffset(W, H, -p.sx, -p.sy + off * H, W, H); return;
    }
    const rest = scenes.pose(p.id, W, H), f = focused === p.id;
    camera.fov = rest.fov;
    if (f) place(eye, currentLook, .4); else place(rest.pos, rest.look, .4);
    if (f) camera.setViewOffset(W, H, pose.ox, pose.oy + pose.off * H, W, H);
    else camera.setViewOffset(W, H, rest.ox - p.sx, rest.oy - p.sy, W, H);
  }
  const stationAt = (i) => STATIONS[((i % 10) + 10) % 10].id;
  function drawPanels(rt) {
    const W = innerWidth, H = innerHeight, pr = renderer.getPixelRatio(), list = [];
    if (focused) list.push({ id: focused, sx: 0, sy: 0, w: 1 });
    else {
      const up = Math.max(0, Math.min(1, (nav.pitch + .1) / 1.12)), u = nav.yaw / STEP, i0 = Math.floor(u + 1e-4), fr = Math.max(0, u - i0);
      if (fr < 1e-3) list.push({ id: stationAt(i0), sx: 0, sy: up * H, w: 1 });
      else list.push({ id: stationAt(i0), sx: -fr * W, sy: up * H, w: 1 - fr }, { id: stationAt(i0 + 1), sx: (1 - fr) * W, sy: up * H, w: fr });
      if (up > 1e-3) { list.forEach((q) => { q.w *= 1 - up; }); list.push({ id: "horo", dome: true, sx: 0, sy: (up - 1) * H, w: up }); }
    }
    list.sort((a, b) => a.w - b.w);   // the biggest last: the camera stays aimed at it (project(), the labels, the stages)
    const ac = renderer.autoClear; renderer.autoClear = false;
    const time = (performance.now() - t0) / 1000;
    for (const q of list) {
      const x0 = Math.max(0, q.sx), x1 = Math.min(W, q.sx + W), y0 = Math.max(0, q.sy), y1 = Math.min(H, q.sy + H);
      if (x1 - x0 < .5 || y1 - y0 < .5) continue;
      if (rt) { rt.scissor.set(Math.floor(x0 * pr), Math.floor((H - y1) * pr), Math.ceil((x1 - x0) * pr), Math.ceil((y1 - y0) * pr)); rt.scissorTest = true; renderer.setRenderTarget(rt); }
      else { renderer.setScissor(x0, H - y1, x1 - x0, y1 - y0); renderer.setScissorTest(true); }
      renderer.clear();
      aim(q, W, H);
      if (!q.dome && painted(q.id)) scenes.draw(q.id, scene, camera, W, H, { time, par, keep: orbKeep, soft: focused === q.id ? pose.soft : 0 });
      else if ((q.dome || q.id === "horo") && P && scenes.has("horo")) scenes.draw("horo", scene, camera, W, H, { time, par, keep: orbKeep, sx: q.sx, sy: q.sy });
      else renderer.render(scene, camera);
    }
    if (rt) { rt.scissorTest = false; renderer.setRenderTarget(rt); } else renderer.setScissorTest(false);
    renderer.autoClear = ac;
  }
  const orbKeep = [orb, orbCore];
  let offW = 0;
  function applyOffset() { const w = innerWidth, h = innerHeight;
    if (Math.abs(pose.off) < .001) { if (camera.view && camera.view.enabled) camera.clearViewOffset(); }
    else camera.setViewOffset(w, h, 0, pose.off * h, w, h);
    if (offW !== w) { offW = w; } }
  function resize() { renderer.setSize(innerWidth, innerHeight); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); particles();
    if (post) post.setSize(...renderer.getDrawingBufferSize(new THREE.Vector2()).toArray()); kick(); }
  addEventListener("resize", resize);
  const vis = () => { if (!document.hidden) kick(); }; document.addEventListener("visibilitychange", vis);
  cv.addEventListener("webglcontextlost", (e) => { e.preventDefault(); ctx.onLost && ctx.onLost(); });

  // start facing the tarot table; shaders compile in parallel first where the driver allows (KHR_parallel_shader_compile)
  nav.yaw = nav.yawT = 0; camera.position.copy(pose.pos); roomLook(currentLook); camera.lookAt(currentLook);
  // the room shows after at most 2.5 s, but the measuring window opens only 10 frames after the compile has really
  // finished: a phone still compiling shaders is not a slow phone
  /* painted: the first compile is only what the first painting shows (its object, the plate pass); everything else compiles
     later in the background (the photographs' pass). A cold shader cache is what made the first boot slow */
  const compiled = P ? scenes.compileFirst(scene, camera, STATIONS[0].id).catch(() => {})   // the first painting's object and the plate only
    : renderer.compileAsync(scene, camera).catch(() => {});
  compiled.then(() => { mStart = frames + TR.SETTLE; });
  compiled.then(() => performance.mark("chamber-compiled"));
  await Promise.race([compiled, new Promise((r) => setTimeout(r, 2500))]);
  kick();
  performance.mark("chamber-first-kick");
  await Promise.race([ready, new Promise((r) => setTimeout(r, 4000))]);
  performance.mark("chamber-first-frames");

  const api = {
    tier: "full", canvas: cv, room, THREE, F, X, camera, scene, renderer,
    get gfx() { return gfx; }, get gfxMeasuredMs() { return measured; }, get gfxMeasures() { return measures.slice(); }, texReady, setGfx,
    get quality() { return { ...quality }; },
    hold(ms) { holdUntil = Math.max(holdUntil, performance.now() + ms); },
    onFrame(fn) { hooks.add(fn); return () => hooks.delete(fn); },
    setLoading(on) { loading = !!on; },
    /* draw the room once towards each object into a small hidden target (after new models arrived: their buffers and
       textures go to the GPU now, not at the first turn) */
    rewarm() { if (!warm) { warm = 11; kick(); } },
    recapture: () => captureReflections(),
    /* compile the programs of objects not yet shown (late effects), on proxies in a scratch group, without a stall;
       then show them */
    async showLate(objs) {
      const tmp = new THREE.Group();
      for (const o of objs) { const p = o.isInstancedMesh ? new THREE.InstancedMesh(o.geometry, o.material, 1) : o.isPoints ? new THREE.Points(o.geometry, o.material) : o.isLineSegments ? new THREE.LineSegments(o.geometry, o.material) : new THREE.Mesh(o.geometry, o.material);
        p.matrixAutoUpdate = false; p.matrix.copy(o.matrixWorld); p.frustumCulled = false; tmp.add(p); }
      try { await Promise.race([renderer.compileAsync(tmp, camera, scene), new Promise((r) => setTimeout(r, 4000))]); } catch {}
      tmp.clear(); objs.forEach((o) => { o.visible = true; }); kick(); },
    index, get up() { return nav.up; },
    turnTo(i) { if (focused) return; nav.up = false; nav.pitchT = -.1; const cur = nav.yawT; let target = i * STEP; while (target - cur > Math.PI) target -= TAU; while (cur - target > Math.PI) target += TAU;
      if (P && Math.abs(target - nav.yaw) > STEP * 1.5) nav.yaw = target - Math.sign(target - nav.yaw) * STEP;   // painted: a far station slides in from its neighbour's place
      nav.yawT = target; kick(); ctx.onTurned(((i % 10) + 10) % 10); },
    step(d) { api.turnTo(index() + d); },
    lookUp,
    look(yaw, pitch) { if (focused) return; nav.up = false; nav.yaw = nav.yawT = yaw; nav.pitch = nav.pitchT = pitch; kick(); },   // tools: aim between objects
    async focus(id, mode = "panel") {
      api.pause(false);   // a glide only finishes in a rendered frame
      if (id !== "horo" && nav.up) { nav.up = false; nav.pitchT = -.1; }
      if (id !== "horo") { const st = room.stations.get(id); if (st) { const slot = STATIONS.find((s) => s.id === id).slot; api.turnTo(slot); nav.yaw = nav.yawT; } }
      if (!focused) { if (painted(id)) { const r = paintedPose(id); eye.copy(r.pos); currentLook.copy(r.look); pose.off = 0; pose.ox = r.ox; pose.oy = r.oy; pose.soft = 0; } else { eye.copy(pose.pos); roomLook(currentLook); pose.ox = pose.oy = 0; } camera.position.copy(eye); }
      focused = id; room.focus(id); await glide(focusPose(id, mode), 900);
    },
    async refocus(mode) { api.pause(false); if (focused) await glide(focusPose(focused, mode), 480); },
    async unfocus() { if (!focused) return; api.pause(false);
      if (focused === "horo") { nav.up = false; nav.pitch = nav.pitchT = -.1; ctx.onLook(false); }
      const to = painted(focused) ? paintedPose(focused) : { pos: pose.pos.clone(), look: roomLook(new THREE.Vector3()), off: 0 }; room.focus(null); await glide(to, 900); focused = null; },
    get focused() { return focused; },
    get parallax() { return par; },   // -1..1, smoothed (the magic layer drifts with it)
    scenes, get painted() { return P; },
    sceneReady: () => scenes ? scenes.loaded(STATIONS[index()].id) : Promise.resolve(false),
    pause(on) { paused = on; if (!on) kick(); else if (raf) { cancelAnimationFrame(raf); raf = 0; } },
    setNew(map) { for (const [id, v] of Object.entries(map)) { const s = room.stations.get(id); if (s) s.isNew = !!v; } kick(); },
    setBusy(on, path) { room.setBusy(on, path); kick(); },
    react(kind, data) { room.react(kind, data); kick(); },
    setSky(sky) { room.setSky(sky); kick(); },
    guide(step) { const ids = ["tarot", "sphere", "horo"], st = room.stations.get(ids[step]);
      if (!st) { orbTo = null; return; }
      if (ids[step] === "horo") { orbTo = new THREE.Vector3(0, 4.8, -2.4).applyAxisAngle(new THREE.Vector3(0, 1, 0), -nav.yaw); lookUp(true); }
      else { if (nav.up) lookUp(false); api.turnTo(STATIONS.find((s) => s.id === ids[step]).slot); orbTo = st.center.clone().add(new THREE.Vector3(0, .35, 0)); }
      if (step === 0) orb.position.set(0, 2.4, 0);
      kick(); },
    endGuide() { orbTo = null; if (nav.up) lookUp(false); kick(); },
    setStage(s) { stage = s; renderer.shadowMap.needsUpdate = true; kick(); },   // a stage moves objects: redraw the shadows once
    get stageActive() { return !!stage; },
    heroes: null,   // a promise of the hero assets' report (hero.js), once they start
    ease,
    raycast(x, y, list) { const ray = new THREE.Raycaster(); ray.setFromCamera(new THREE.Vector2((x / innerWidth) * 2 - 1, -(y / innerHeight) * 2 + 1), camera); return ray.intersectObjects(list, true); },
    rayPlane(x, y, plane) { const ray = new THREE.Raycaster(); ray.setFromCamera(new THREE.Vector2((x / innerWidth) * 2 - 1, -(y / innerHeight) * 2 + 1), camera); return ray.ray.intersectPlane(plane, new THREE.Vector3()); },
    project(v) { const p = v.clone().project(camera); return { x: (p.x + 1) / 2 * innerWidth, y: (1 - p.y) / 2 * innerHeight }; },
    stationCenter(id) { const s = room.stations.get(id); return s && s.center.clone(); },
    kick,
    dispose() {
      paused = true; if (raf) cancelAnimationFrame(raf); raf = 0; hooks.clear();
      cv.removeEventListener("pointerdown", down); removeEventListener("pointermove", move); removeEventListener("pointerup", up); removeEventListener("pointercancel", up);
      removeEventListener("resize", resize); document.removeEventListener("visibilitychange", vis); removeEventListener("deviceorientation", winTilt);
      try { if (tgo && tgo.stop) { tgo.stop(); B.tg.offEvent("deviceOrientationChanged", tgTilt); } } catch {}
      scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); const m = o.material; if (m) (Array.isArray(m) ? m : [m]).forEach((x) => { for (const v of Object.values(x)) if (v && v.isTexture) v.dispose(); x.dispose(); }); });
      if (post) post.dispose(); post = null;
      X.dispose(); renderer.dispose(); try { renderer.forceContextLoss(); } catch {} cv.remove();
    },
  };
  return api;
}

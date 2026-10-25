/* Astro Room: entry point, loaded by frontend/app.html at boot. The room (FULL: three.js, LITE: 2.5D) is the
   whole interface; every practice is an object. Touching one glides the camera in and opens the practice in a
   glass-and-gold panel: the panel shows the app's own views (its API, auth, i18n, economy and readings), which this
   module never duplicates. */

const V = new URL(import.meta.url).searchParams.get("v") || "dev";
const load = (name) => import(new URL(`./${name}.js?v=${V}`, import.meta.url).href);
const THREE_URL = new URL("../vendor/three-0.160.0.module.min.js", import.meta.url).href;

function css() {
  return new Promise((resolve) => {
    const l = document.createElement("link"); l.rel = "stylesheet"; l.href = new URL(`./chamber.css?v=${V}`, import.meta.url).href;
    l.onload = l.onerror = resolve; document.head.append(l); setTimeout(resolve, 3000);
  });
}

function webglOK() {
  try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2", { failIfMajorPerformanceCaveat: true }) || c.getContext("webgl", { failIfMajorPerformanceCaveat: true })); }
  catch { return false; }
}
/* FULL on capable phones; LITE on Telegram Desktop and the web, on weak phones, without fast WebGL and with reduced
   motion. Chosen automatically, never by the person: weak phones silently get the light room. Measuring tools force
   one with ?tier=full|lite, in the browser demo only (never inside Telegram). */
export function chooseTier(B, TR) {   // { tier, why }: why says what chose LITE (diagnostics)
  let forced = null; try { if (B.S.demo) forced = new URLSearchParams(location.search).get("tier"); } catch {}
  if (forced === "full" || forced === "lite") return { tier: forced, forced: true, why: "forced" };
  if (B.reduced) return { tier: "lite", why: "reduced" };
  if (["tdesktop", "macos", "weba", "webk", "web", "unigram"].includes(B.PERF.plat)) return { tier: "lite", why: "desktop" };
  if (!(B.tg && B.tg.initData) && matchMedia("(pointer: fine)").matches) return { tier: "lite", why: "desktop" };
  if ((navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 3) return { tier: "lite", why: "weak" };
  if (TR.slowBefore(B.store.get("astro.chSlow"), V)) return { tier: "lite", why: "slowBefore" };   // this build only: an older flag ("1") is ignored
  if (!webglOK()) return { tier: "lite", why: "noWebgl" };
  return { tier: "full" };
}

const ICON = {
  compass: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="7" stroke-opacity=".4"/><path d="M12 4.5l2.2 7.5L12 19.5 9.8 12z" fill="currentColor" fill-opacity=".25"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2"/></svg>',
  coin: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#e2bd6a"/><circle cx="12" cy="12" r="8.2" fill="none" stroke="#7d5c24" stroke-width=".8"/><path d="M12 6.5l1.4 4.1 4.1 1.4-4.1 1.4L12 17.5l-1.4-4.1L6.5 12l4.1-1.4z" fill="#5b3f12"/></svg>',
  prev: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>',
  next: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>',
  x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  room: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.5 21V10.5a7.5 7.5 0 0 1 15 0V21"/><path d="M9 21v-7a3 3 0 0 1 6 0v7"/><path d="M2.5 21h19"/><path d="M12 3.2v-1"/></svg>',
};

export async function start(B) {
  performance.mark("chamber-start");
  const [st, TR, BG] = await Promise.all([load("stations"), load("tier"), load("budget"), css()]);
  const { STATIONS, EXTRA, STEP, byId, stationOfView, makeT } = st;
  const T = makeT(B), $ = B.$, el = B.el, html = document.documentElement;
  try { $("#splashText").textContent = T("loading"); } catch {}
  const choice = chooseTier(B, TR);
  html.dataset.ctier = choice.tier;
  let liteWhy = choice.tier === "lite" ? choice.why : null;

  /* ── Telegram: full screen where supported, our colours, no swipe-to-close ── */
  const tg = B.tg;
  try { if (tg && tg.initData) { tg.setHeaderColor("#0d0a24"); tg.setBackgroundColor("#0d0a24"); tg.disableVerticalSwipes && tg.disableVerticalSwipes();
    if (tg.requestFullscreen && tg.isVersionAtLeast && tg.isVersionAtLeast("8.0") && ["android", "ios"].includes(tg.platform)) tg.requestFullscreen(); } } catch {}

  const giftBox = B.GIFT;   // the gift block: shown in the chest's panel

  /* ── shell ── */
  const root = el("div", "ch"); root.id = "ch";
  root.innerHTML = `
    <div class="ch-stage" id="chStage"></div>
    <header class="ch-top">
      <button class="ch-btn" id="chCompassBtn" type="button">${ICON.compass}</button>
      <button class="ch-roombtn" id="chRoomBtn" type="button" hidden>${ICON.room}<span id="chRoomLbl"></span></button>
      <span class="ch-title" id="chTitle" aria-live="polite"></span>
      <span class="ch-coins" id="chCoins">${ICON.coin}<b id="chCoinVal"></b></span>
      <button class="ch-btn ch-me" id="chMe" type="button"></button>
    </header>
    <button class="ch-arrow prev" id="chPrev" type="button">${ICON.prev}</button>
    <button class="ch-arrow next" id="chNext" type="button">${ICON.next}</button>
    <button class="ch-plaque" id="chPlaque" type="button"><b id="chName"></b><span id="chSub"></span></button>
    <p class="ch-hint" id="chHint"></p>
    <div class="ch-hud" id="chHud" hidden></div>
    <button class="ch-catch" id="chCatch" type="button" hidden></button>
    <div class="ch-compass" id="chCompass" role="dialog" aria-modal="true" hidden>
      <div class="ch-compass-in"><div class="ch-compass-head"><h2 id="chCompassTitle"></h2><button class="ch-btn" id="chCompassX" type="button">${ICON.x}</button></div>
      <div class="ch-list" id="chList"></div></div>
    </div>
    <div class="ch-intro" id="chIntro" hidden><div class="ch-intro-card"><p id="chIntroText"></p><div class="ch-intro-dots" id="chIntroDots"></div>
      <div class="ch-intro-row"><button class="btn ghost" id="chIntroSkip" type="button"></button><button class="btn" id="chIntroNext" type="button"></button></div></div></div>`;
  document.body.prepend(root);
  const scroller = $("#scroller");
  const phead = el("div", "ch-phead"); phead.innerHTML = `<i class="ch-grip" aria-hidden="true"></i><h2 id="chPTitle"></h2><div class="ch-tabs" id="chTabs" hidden></div><button class="ch-btn" id="chPClose" type="button">${ICON.x}</button>`;
  scroller.prepend(phead);

  /* coins: the app's setCoins writes the pill (#chCoinVal) directly */
  const me = $("#chMe"), u0 = B.S.user || {};
  if (u0.photo_url) { const i = el("img"); i.src = u0.photo_url; i.alt = ""; me.append(i); } else me.textContent = (u0.first_name || "✦").slice(0, 1);

  /* sound (sound.js): on by default, quiet; Profile switches it off, or the music or the effects alone. The audio context
     is made and resumed INSIDE the first touch (iOS and Android WebViews keep a context made later, after an await,
     suspended), with a silent buffer played to unlock it, and never closed; the module itself loads after. The Room and
     the tarot ritual hold this proxy from the start */
  let soundMod = null, actx = null, soundLoading = null, sceneNow = "room";
  const sound = { play(n, o) { if (soundMod) soundMod.play(n, o); }, hold(n) { return soundMod ? soundMod.hold(n) : { stop() {} }; },
    hum() { return soundMod ? soundMod.hum() : { set() {}, stop() {} }; },
    setScene(s) { sceneNow = s; if (soundMod) soundMod.setScene(s); } };

  /* ── the Room (the start screen, room2.js): the living painting of the tower room, its objects open the stations.
     Made before the 3D engine so the painting downloads alongside it; if it cannot load, the room starts at a station
     as before ── */
  const conn = BG.connection(navigator.connection);
  const lifeLevel = () => B.reduced || conn === "save" || ["weak", "slowBefore", "noWebgl", "slow", "lost"].includes(liteWhy)
    ? "static" : html.dataset.ctier === "full" ? "full" : "lite";
  /* the guide spirit (ghost.js) lives in the room only, and shows itself only when nothing else is over the room */
  const canGhost = () => state.room && !state.tarot && !state.sphere && !state.scene && !state.panel && !state.stage && !state.compass && !state.intro && !B.S.sheetOpen && !B.S.onboarding;
  const roomP = Promise.all([load("room2"), load("living"), load("ghost")])
    .then(([RV, L, G]) => RV.createRoom2({ root, B, T, V, L, G, life: lifeLevel(), conn, onPick: pickFromRoom, onMenu: () => openCompass(), sound, canGhost }))
    .catch((e) => { console.warn("room view", e); return null; });
  let rview = null, engineWarm = false;

  /* ── engine ── */
  const state = { station: null, panel: false, compass: false, intro: false, busy: 0, opening: false, room: false, tarot: false, sphere: false, scene: null };
  /* Medea's other stations (station2.js): id -> its module; made scenes, and their promises */
  const SCENE2 = { gift: "gift2", coffee: "coffee2", advisor: "advisor2", dream: "dream2", moon: "moon2", aura: "aura2", horo: "horo2", num: "num2", chart: "chart2" }, scenes = {}, sceneP = {};
  let engine = null;
  const ctx = {
    STATIONS, STEP, host: $("#chStage"), forced: !!choice.forced,
    onPick: (id) => open(id),
    onTurning: () => { if (!B.store.get("astro.chTurned")) B.store.set("astro.chTurned", "1"); },
    onTurned: (i) => { plaque(i); sound.play("whoosh"); },
    onLook: (on) => { plaque(); syncBack(); },
    onTapFocused: () => {},
    onSlow: () => swapToLite("slow"), onLost: () => swapToLite("lost"),
  };
  async function makeEngine(tier) {
    if (tier === "full") {
      const [THREE, tex, fx, room, full, post, shell, adapt] = await Promise.all([import(THREE_URL), load("tex"), load("fx"), load("room"), load("full"), load("post"), load("shell"), load("adapt")]);
      return full.createFull(THREE, B, ctx, { tex, fx, room, post, shell, tier: TR, adapt, load, V });
    }
    const lite = await load("lite"); return lite.createLite(B, ctx);
  }
  try { engine = await makeEngine(choice.tier); }
  catch (e) { console.warn("chamber full tier failed, using lite", e); html.dataset.ctier = "lite"; liteWhy = "error"; engine = await makeEngine("lite"); }
  /* the zodiac's names on the dome (FULL): HTML labels in the person's language, never text in a texture; shown while
     the dome is in view (looking up, nothing open) */
  let zodiac = null;
  async function zodiacLabels() {
    if (engine.tier !== "full" || !engine.room || !engine.room.zodiacAt) return;
    const L = await load("labels"), v = new engine.THREE.Vector3(), pts = engine.room.zodiacAt;
    // the free band between the top bar and the name plaque, measured once and on resize (no layout reads per frame)
    let bandNow = null; const measure = () => { const t = $(".ch-top").getBoundingClientRect().bottom + 12, p = $("#chPlaque").getBoundingClientRect(); bandNow = [t, (p.height ? p.top : innerHeight) - 16]; };
    addEventListener("resize", () => { bandNow = null; }); const band = () => bandNow || (measure(), bandNow);
    zodiac = L.createLabels(root, B.SIGNS.map((s) => ({ text: `${B.g(s)} ${B.sname(s)}` })), { cls: "ch-zl", bounds: band });
    const behind = (p) => v.copy(p).applyMatrix4(engine.camera.matrixWorldInverse).z > -.1;
    const off = engine.onFrame(() => zodiac && zodiac.update(pts, engine.project, engine.up && !engine.focused && !covered(), behind));
    zodiac.off = off;
  }
  zodiacLabels().catch((e) => console.warn("zodiac labels", e));
  /* the veil (the splash with its seal) stays until the first station's painting is decoded and on the GPU, 2.5 s at most:
     the first thing seen is the painted room, not the plate's stand-in */
  /* with the Room, the veil waits for its painting instead (2.5 s at most: then its small first paint shows while the rest
     arrives); a painting that fails drops the Room and the veil waits for the station as before */
  rview = await roomP;
  if (rview) {
    const r = await Promise.race([rview.ready, new Promise((res) => setTimeout(() => res(null), 2500))]);
    if (r === false) { rview.dispose(); rview = null; }
    else { showRoom(); rview.ready.then((ok) => { if (!ok) dropRoom(); });
      /* the engine keeps rendering under the Room until its own start is done (FULL: the tier's measuring window, then the
         texture set and the first painting; they need rendered frames), 15 s at most, then rests */
      const warm = engine.texReady ? engine.texReady.then(() => engine.sceneReady && engine.sceneReady()) : Promise.resolve();
      Promise.race([warm, new Promise((res) => setTimeout(res, 15000))]).then(() => { engineWarm = true; rest(); }); }
  }
  if (!rview && engine.sceneReady) { performance.mark("chamber-scene-wait"); await Promise.race([engine.sceneReady(), new Promise((r) => setTimeout(r, 2500))]); performance.mark("chamber-scene-in"); }
  /* the magic layer (magic.js): the arch with the zodiac ring and the station's motto, the sigil on the plaque */
  let magic = null;
  load("magic").then((m) => { magic = m.createMagic({ root, B, T, engine }); plaque();
    document.querySelectorAll("#chList [data-seal]").forEach((p) => p.setAttribute("d", magic.seal(p.dataset.seal))); }).catch((e) => console.warn("magic layer", e));
  async function swapToLite(why) {
    if (engine.tier !== "full") return; console.warn("chamber: switching to the light version", why);
    if (why === "slow") B.store.set("astro.chSlow", V);   // High and Medium were both too slow: remembered for this build only
    liteWhy = why; const old = engine; html.dataset.ctier = "lite"; engine = await makeEngine("lite"); old.dispose(); if (zodiac) { zodiac.dispose(); zodiac = null; } refreshNew(); plaque();
    if (rview) rview.setLife(lifeLevel()); if (tarot2) tarot2.setLife(lifeLevel()); if (sphere2) sphere2.setLife(lifeLevel()); Object.values(scenes).forEach((s) => s.setLife(lifeLevel())); rest();
  }

  /* ── the Room: in, out ── */
  function showRoom(o) {   // no plaque() here: it may run before the magic layer exists
    if (!rview) return; state.room = true; root.classList.add("room-on"); rview.show(o); $("#chRoomBtn").hidden = false; syncBack();
  }
  function leaveRoom() { if (!state.room) return; state.room = false; root.classList.remove("room-on"); rview.hide(); engine.pause(false); syncBack(); }
  function rest() { if (engineWarm && state.room && !state.panel) engine.pause(true); }   // the engine sleeps under the Room
  /* the Room button and Back from a station: whatever is open closes, the Room comes back */
  async function goRoom() {
    if (!rview || state.room) return;
    closeCompass(); if (B.S.sheetOpen && B.Sheet) B.Sheet.close();
    showRoom();
    if (state.panel || state.stage || engine.focused) await closeAll();
    rest();
  }
  /* a tap in the Room: the camera walks into the object (room2.js), then its station opens as from the compass; the
     tarot table opens the tarot ritual */
  function pickFromRoom(id) {
    if (id === "tarot") return openTarot();   // the Room stays under her scene until it has faded in
    if (id === "sphere") return openSphere();
    if (SCENE2[id]) return openScene(id);   // the chest, the cup, the candle...: her other stations
    if (id !== "profile") { state.room = false; root.classList.remove("room-on"); engine.pause(false); }
    open(id);
  }

  /* ── the tarot ritual (tarot2.js): its own living scene over everything; Back closes its scroll, then walks back
     out into the Room ── */
  let tarot2 = null, tarotP = null;
  /* made while the Room idles (its poster decoded, its video buffering, hidden): a tap on the table crossfades straight
     into it */
  if (rview) rview.ready.then((ok) => { if (ok) setTimeout(() => tarotScene().catch(() => { tarotP = null; }), 1800); });
  function tarotScene() {
    if (!tarotP) tarotP = Promise.all([load("tarot2"), load("living")])
      .then(([M, L]) => (tarot2 = M.createTarot2({ root, B, T, V, L, life: lifeLevel(), conn, sound, onClose: () => closeTarot() })));
    return tarotP;
  }
  async function openTarot() {
    if (state.tarot) return; if (state.sphere) closeSphere(false); if (state.scene) closeScene(false); state.tarot = true;
    closeCompass(); if (B.S.sheetOpen && B.Sheet) B.Sheet.close();
    if (state.panel || state.stage || engine.focused) await closeAll();
    B.store.set("astro.chSeen.tarot", B.todayKey());
    engine.pause(true); syncBack();
    try { const t = await tarotScene(); if (state.tarot) await t.show(); }
    catch (e) { console.warn("tarot scene", e); state.tarot = false; if (rview) showRoom(); else engine.pause(false); syncBack(); return false; }
    /* the Room (tapped, or under the list) goes only now: under her scene's fade only the Room is ever seen */
    if (state.room) { state.room = false; root.classList.remove("room-on"); rview.hide(); }
    syncBack(); return true;
  }
  async function closeTarot(toRoom = true) {
    if (!state.tarot) return; state.tarot = false; syncBack();
    const hid = tarot2 ? tarot2.hide() : null;
    if (toRoom && rview) showRoom({ instant: true }); else engine.pause(false);   // under her fading scene, at once
    await hid; rest(); syncBack();
  }
  /* ── the crystal ball (sphere2.js): Medea's second scene, the same way: made while the Room idles (after hers at the
     table), a tap on the ball walks in and crossfades straight into it; Back walks back out into the Room ── */
  let sphere2 = null, sphereP = null;
  if (rview) rview.ready.then((ok) => { if (ok) setTimeout(() => sphereScene().catch(() => { sphereP = null; }), 3400); });
  function sphereScene() {
    if (!sphereP) sphereP = Promise.all([load("sphere2"), load("living")])
      .then(([M, L]) => (sphere2 = M.createSphere2({ root, B, T, V, L, life: lifeLevel(), conn, sound, onClose: () => closeSphere() })));
    return sphereP;
  }
  async function openSphere() {
    if (state.sphere) return; if (state.tarot) closeTarot(false); if (state.scene) closeScene(false); state.sphere = true;
    closeCompass(); if (B.S.sheetOpen && B.Sheet) B.Sheet.close();
    if (state.panel || state.stage || engine.focused) await closeAll();
    engine.pause(true); syncBack();
    try { const s = await sphereScene(); if (state.sphere) await s.show(); }
    catch (e) { console.warn("sphere scene", e); state.sphere = false; if (rview) showRoom(); else engine.pause(false); syncBack(); return false; }
    if (state.room) { state.room = false; root.classList.remove("room-on"); rview.hide(); }   // only now: under its fade only the Room is seen
    syncBack(); return true;
  }
  async function closeSphere(toRoom = true) {
    if (!state.sphere) return; state.sphere = false; syncBack();
    const hid = sphere2 ? sphere2.hide() : null;
    if (toRoom && rview) showRoom({ instant: true }); else engine.pause(false);
    await hid; rest(); syncBack();
  }
  /* ── Medea's other stations (station2.js + one module each): the same way as the ball. Each is made while the Room
     idles, one after another after hers (only its json and poster come then: its video on its first show); a tap on the
     object in the Room walks in and crossfades straight into it, the list of practices opens it too; Back walks out ── */
  if (rview) rview.ready.then((ok) => { if (ok) Object.keys(SCENE2).forEach((id, i) => setTimeout(() => stationScene(id).catch(() => { delete sceneP[id]; }), 4400 + i * 900)); });
  function stationScene(id) {
    if (!sceneP[id]) sceneP[id] = Promise.all([load(SCENE2[id]), load("living"), load("station2")])
      .then(([M, L, St]) => (scenes[id] = M.create({ root, B, T, V, L, St, life: lifeLevel(), conn, sound, onClose: () => closeScene() })));
    return sceneP[id];
  }
  async function openScene(id) {
    if (state.scene === id) return; if (state.scene) closeScene(false); if (state.tarot) closeTarot(false); if (state.sphere) closeSphere(false);
    state.scene = id; closeCompass(); if (B.S.sheetOpen && B.Sheet) B.Sheet.close();
    if (state.panel || state.stage || engine.focused) await closeAll();
    if (["horo", "moon"].includes(id)) B.store.set("astro.chSeen." + id, B.todayKey());
    engine.pause(true); syncBack();
    try { const s = await stationScene(id); if (state.scene === id) await s.show(); }
    catch (e) { console.warn("station scene", id, e); if (state.scene === id) state.scene = null; if (rview) showRoom(); else engine.pause(false); syncBack(); return false; }
    if (state.room) { state.room = false; root.classList.remove("room-on"); rview.hide(); }   // only now: under its fade only the Room is seen
    syncBack(); return true;
  }
  async function closeScene(toRoom = true) {
    const id = state.scene; if (!id) return; state.scene = null; syncBack();
    const hid = scenes[id] ? scenes[id].hide() : null;
    if (toRoom && rview) showRoom({ instant: true }); else engine.pause(false);
    await hid; rest(); refreshNew(); syncBack();
  }
  function dropRoom() {   // the painting failed after all: the room as before
    if (!rview) return; const was = state.room; rview.dispose(); rview = null; state.room = false;
    root.classList.remove("room-on"); $("#chRoomBtn").hidden = true; if (was) engine.pause(false); syncBack();
  }

  /* ── labels ── */
  const stationName = (s) => T("st_" + s.id);
  function plaque(i) {
    const up = engine.up, s = up ? byId("horo") : STATIONS[i != null ? i : engine.index()];
    $("#chName").textContent = stationName(s); $("#chSub").textContent = up ? T("domeTap") : T("sub_" + s.id);
    if (magic) magic.show(s.id);
    root.classList.toggle("dome-on", !!up);   // over the dome the arch steps back: its labels name the signs there
    $("#chPlaque").setAttribute("aria-label", `${stationName(s)}: ${up ? T("domeTap") : T("sub_" + s.id)}`);
    $("#chHint").textContent = up ? T("down") : B.store.get("astro.chTurned") ? T("up") : T("swipe");
    $("#chTitle").textContent = "";
  }
  function texts() {
    $("#chCompassBtn").setAttribute("aria-label", T("compass")); $("#chCompassTitle").textContent = T("compass");
    $("#chCompassX").setAttribute("aria-label", T("close")); $("#chPClose").setAttribute("aria-label", T("toRoom"));
    $("#chMe").setAttribute("aria-label", T("profile")); $("#chPrev").setAttribute("aria-label", "‹"); $("#chNext").setAttribute("aria-label", "›");
    $("#chCatch").setAttribute("aria-label", T("toRoom"));
    $("#chRoomLbl").textContent = T("room"); $("#chRoomBtn").setAttribute("aria-label", T("toRoom")); if (rview) rview.setTexts();
    $("#chList").replaceChildren(...[...STATIONS, ...EXTRA].map((s) => {
      /* a gilded card: the practice in a medallion, its name, its motto (the mystical line) and what it does, a price badge
         (a placeholder: the prices come with the coin economy) and the station's seal faint in the corner */
      const b = el("button", "ch-item"); b.type = "button"; b.dataset.id = s.id;
      const art = el("span", "ch-item-art ch-medal"); art.innerHTML = B.practiceArt(s.art, { draw: false, glow: "#e2bd6a" });
      const motto = T("motto_" + s.id), txt = el("span", "ch-item-txt");
      txt.append(el("b", null, stationName(s)), ...(motto && motto !== "motto_" + s.id ? [el("i", null, motto)] : []), el("small", null, T("sub_" + s.id)));
      const price = el("span", "ch-price"); price.dataset.price = ""; price.innerHTML = `${ICON.coin}<b>—</b>`; price.setAttribute("aria-hidden", "true");
      const seal = document.createElementNS("http://www.w3.org/2000/svg", "svg"); seal.setAttribute("class", "ch-seal"); seal.setAttribute("viewBox", "0 0 100 100"); seal.setAttribute("aria-hidden", "true");
      seal.innerHTML = `<circle cx="50" cy="50" r="44"/><path data-seal="${s.id}" d="${magic ? magic.seal(s.id) : ""}"/>`;
      const dot = el("i", "ch-item-new"); dot.setAttribute("aria-label", T("newToday"));
      b.append(seal, art, txt, price, dot); b.addEventListener("click", () => { closeCompass(); open(s.id); }); return b; }));
    plaque(); refreshNew();
    if (zodiac) zodiac.setTexts(B.SIGNS.map((s) => `${B.g(s)} ${B.sname(s)}`));
    if (tarot2) tarot2.setTexts(); if (sphere2) sphere2.setTexts(); Object.values(scenes).forEach((s) => s.setTexts());
  }

  /* ── "something new today" glow ── */
  function newMap() {
    const u = B.S.user || {}, day = B.todayKey(), seen = (k) => B.store.get("astro.chSeen." + k) === day;
    return { gift: u.daily_reward_available !== false, tarot: !seen("tarot"), horo: !!u.birth_date && !seen("horo"), moon: !seen("moon") };
  }
  function refreshNew() {
    const m = newMap(); engine.setNew(m); if (rview) rview.setNew(m);
    document.querySelectorAll("#chList .ch-item").forEach((b) => b.classList.toggle("is-new", !!m[b.dataset.id]));
  }

  /* ── panel ── */
  function setPanelHead(name, s) {
    $("#chPTitle").textContent = s ? stationName(s) : "";
    const tabs = $("#chTabs"); tabs.hidden = !(s && s.id === "chart");
    if (!tabs.hidden) tabs.replaceChildren(...[["kundli", "tabKundli"], ["compat", "tabCompat"]].map(([v, k]) => {
      const b = el("button", null, T(k)); b.type = "button"; b.setAttribute("aria-pressed", String(name === v)); b.addEventListener("click", () => B.go(v)); return b; }));
  }
  let pauseTimer;
  function openPanel(name, s) {
    setPanelHead(name, s);
    if (!state.panel) { state.panel = true; scroller.scrollTop = 0; requestAnimationFrame(() => scroller.classList.add("ch-open")); $("#chCatch").hidden = false; root.classList.add("panel-on"); }
    clearTimeout(pauseTimer); pauseTimer = setTimeout(() => { if (state.panel) engine.pause(true); }, 1000);
    syncBack();
  }
  /* end whatever is open (a stage, the panel) without moving the camera: the next glide starts from here */
  function leaveCurrent() {
    clearTimeout(pauseTimer);
    if (state.panel) { state.panel = false; scroller.classList.remove("ch-open"); $("#chCatch").hidden = true; root.classList.remove("panel-on"); }
    engine.pause(false);
    if (state.stage) { try { state.stage.end(); } catch (e) { console.warn("stage end", e); } state.stage = null; engine.setStage(null); $("#chHud").hidden = true; root.classList.remove("stage-on"); }
  }
  async function closeAll() {
    if (state.closing) return; state.closing = true;
    leaveCurrent();
    await engine.unfocus(); state.station = null; state.closing = false;
    refreshNew(); plaque(); syncBack(); rest();
  }
  async function hidePanel() {   // inside a stage, closing the panel returns to the object (the cards, the wheel)
    if (!state.panel) return; state.panel = false; clearTimeout(pauseTimer); scroller.classList.remove("ch-open"); $("#chCatch").hidden = true;
    root.classList.remove("panel-on"); engine.pause(false); await engine.refocus("stage"); syncBack();
  }
  B.S.onGo = (name) => {
    if (name === "home") { if (state.stage && state.panel) hidePanel(); else closeAll(); return; }
    const s = name === "chamber" ? byId(state.station) : stationOfView(name);
    if (s && s.id !== "profile") leaveRoom();   // a station's view opened from elsewhere (a link in a panel): its station, not the Room
    if (s && s.id !== "profile" && engine.focused !== s.id && !state.opening) { state.station = s.id; engine.focus(s.id, "panel"); }
    openPanel(name, s);
  };
  B.S.onBack = () => {
    if (state.compass) { closeCompass(); return true; }
    if (state.intro) { endIntro(); return true; }
    if (state.tarot) { if (!(tarot2 && tarot2.back())) closeTarot(); return true; }
    if (state.sphere) { closeSphere(); return true; }
    if (state.scene) { const s = scenes[state.scene]; if (!(s && s.back())) closeScene(); return true; }
    // panel -> station (the app's go("home") closes it) -> the Room; never out of the app before the Room
    if (rview && !state.room && !state.panel && !state.stage && !engine.focused) { goRoom(); return true; }
    if (!state.panel && !engine.focused && engine.up) { engine.lookUp(false); return true; }
    return false;   // the app then calls go("home"), which closes everything
  };
  function syncBack() {
    const show = state.tarot || state.sphere || !!state.scene || state.panel || state.compass || (!state.room && (!!engine.focused || engine.up || !!rview));
    try { if (show) tg.BackButton.show(); else tg.BackButton.hide(); } catch {}
  }

  /* ── interactive stages (FULL): the object itself is the interface; the panel comes for the reading ── */
  const STAGES = { tarot: "stage-tarot", sphere: "stage-sphere", gift: "stage-gift", horo: "stage-horo", moon: "stage-moon", coffee: "stage-coffee" };
  const mix = () => ({ music: B.store.get("astro.music") !== "off", sfx: B.store.get("astro.sfx") !== "off" });
  function unlock() {
    if (B.store.get("astro.sound") === "off") return;
    try {
      if (!actx) { try { if (navigator.audioSession) navigator.audioSession.type = "ambient"; } catch {}
        actx = new (window.AudioContext || window.webkitAudioContext)();
        const b = actx.createBuffer(1, 1, 22050), src = actx.createBufferSource(); src.buffer = b; src.connect(actx.destination); src.start(0); }
      if (actx.state !== "running") actx.resume();
    } catch { return; }
    soundOn();
  }
  async function soundOn() {
    if (!actx) return unlock();
    if (!soundLoading) soundLoading = (async () => {
      const [mod, BG, files] = await Promise.all([load("sound"), load("budget"),
        fetch(new URL(`./audio/audio.json?v=${V}`, import.meta.url).href).then((r) => r.json()).catch(() => ({}))]);
      soundMod = mod.createSound({ ctx: actx, B, conn: BG.connection(navigator.connection), files });
      if (sceneNow !== "room") soundMod.setScene(sceneNow, .1);
    })();
    await soundLoading; await soundMod.enable(mix());
  }
  const firstTouch = () => { unlock(); if (actx && actx.state === "running") { removeEventListener("pointerdown", firstTouch, true); removeEventListener("touchend", firstTouch, true); } };
  addEventListener("pointerdown", firstTouch, true); addEventListener("touchend", firstTouch, true);
  document.addEventListener("astro:sound", (e) => { if (e.detail) unlock(); else if (soundMod) soundMod.disable(); });
  document.addEventListener("astro:mix", () => { if (soundMod) { const m = mix(); soundMod.setMusic(m.music); soundMod.setSfx(m.sfx); } });
  document.addEventListener("astro:reward", () => sound.play("coin"));
  /* ?debug=sound: a small panel with the context, the buses, the loops and every file's state (a phone test) */
  try { if (/(^|&)debug=sound(&|$)/.test(location.search.slice(1)) || /debug=sound/.test(location.hash)) {
    const pre = el("pre", "ch-sdebug"); pre.setAttribute("aria-hidden", "true"); document.body.append(pre);
    setInterval(() => {
      const d = soundMod ? soundMod.debug() : { ctx: actx ? actx.state : "none (waiting for the first touch)" };
      pre.textContent = `v ${V}  sound ${B.store.get("astro.sound") || "on"}  music ${B.store.get("astro.music") || "on"}  sfx ${B.store.get("astro.sfx") || "on"}\n` +
        Object.entries(d).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join("\n");
    }, 500);
  } } catch {}
  /* a soft tap for the room's own buttons (a station's object has its own sound) */
  root.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b && !b.closest(".ch-item, .rv-hs") && b.id !== "chPlaque") sound.play("tap"); });
  scroller.addEventListener("click", (e) => { if (e.target.closest(".seg button, .ch-tabs button, #chPClose")) sound.play("tap"); });
  /* each station's own sound when it opens */
  const OPEN_FX = { advisor: "candle", sphere: "shimmer", dream: "page", chart: "page" };
  async function openStage(id) {
    if (engine.tier !== "full" || !STAGES[id]) return false;
    const [mod] = await Promise.all([load(STAGES[id]), engine.focus(id, "stage")]);
    const hud = $("#chHud"); hud.replaceChildren(); hud.hidden = false; root.classList.add("stage-on");
    const ui = {
      hud, T, layer: root,   // the stage's own overlays live in the room's layer (never on <body>): one stacking order with the list and the panel
      panel(nodes, title) { $("#chPanel").replaceChildren(...[].concat(nodes)); engine.refocus("panel"); B.go("chamber"); if (title) $("#chPTitle").textContent = title; },
      hidePanel,
      sound: (name) => sound.play(name),
      coinsTarget: () => $("#chCoins"),
    };
    const stage = mod.createStage({ THREE: engine.THREE, engine, room: engine.room, station: engine.room.stations.get(id), B, T, ui, F: engine.F, X: engine.X });
    state.stage = stage; engine.setStage(stage); await stage.start(); syncBack();
    return true;
  }

  /* ── opening a station ── */
  async function open(id) {
    if (state.opening) return; const s = byId(id); if (!s) return;
    if (id === "tarot") return openTarot();   // the ritual replaces the table's stage and panel
    if (id === "sphere") return openSphere();   // so does Medea's ball
    if (SCENE2[id]) return openScene(id);   // and her other stations: the old panels are no longer reached
    if (state.tarot) closeTarot(false); if (state.sphere) closeSphere(false); if (state.scene) closeScene(false);
    state.opening = true; B.haptic.tap(); sound.play(OPEN_FX[id] || "pick");
    oneSheet("station");   // one sheet at a time: the list of practices and a bottom sheet close first
    if (id !== "profile") leaveRoom();   // e.g. chosen from the compass over the Room (the profile opens over the Room)
    if (state.stage || (state.panel && state.station !== id)) leaveCurrent();   // e.g. another object chosen from the compass
    state.station = id;
    if (["tarot", "horo", "moon"].includes(id)) B.store.set("astro.chSeen." + id, B.todayKey());
    try {
      if (id === "profile") { B.go("profile"); return; }
      if (await openStage(id)) return;
      const glide = engine.focus(id, "panel");
      await new Promise((r) => setTimeout(r, B.reduced ? 0 : 380));   // the panel rises while the camera arrives
      if (id === "gift") { B.renderGift(); $("#chPanel").replaceChildren(giftBox); B.go("chamber"); }
      else B.go(s.view);
      if (id === "num") { const n = numbers(); if (n) { engine.react("num", n); awake(3500); } }
      await glide;
    } finally { state.opening = false; }
  }

  /* the room is covered: a panel, a stage, the list of practices, the first-visit card, a bottom sheet or the birth-date
     sheet. Then the room's own overlays (the dome's labels, a stage's chips and glyphs) never show over or through it */
  function covered() { return state.room || state.tarot || state.sphere || !!state.scene || state.panel || !!state.stage || state.compass || state.intro || !!B.S.sheetOpen || !!B.S.onboarding; }

  /* ── compass (direct access, also for screen readers) ── */
  /* only one sheet is ever open: the list of practices, a station's panel (or stage) and a bottom sheet (a planet) close
     each other; `who` is the one about to open */
  function oneSheet(who) {
    if (who !== "compass") closeCompass();
    if (who !== "sheet" && B.S.sheetOpen && B.Sheet) B.Sheet.close();
    if (who === "compass" && (state.panel || state.stage || engine.focused)) closeAll();
  }
  B.S.onSheetOpen = () => oneSheet("sheet");
  function openCompass() { oneSheet("compass"); state.compass = true; root.classList.add("compass-on"); const c = $("#chCompass"); c.hidden = false; requestAnimationFrame(() => c.classList.add("on")); refreshNew(); syncBack();
    setTimeout(() => { const f = c.querySelector(".ch-item"); f && f.focus({ preventScroll: true }); }, 60); }
  function closeCompass() { if (!state.compass) return; state.compass = false; root.classList.remove("compass-on"); const c = $("#chCompass"); c.classList.remove("on"); setTimeout(() => { if (!state.compass) c.hidden = true; }, 300); syncBack(); $("#chCompassBtn").focus({ preventScroll: true }); }

  /* ── first visit: a short guided intro; a floating light visits the main objects ── */
  let introStep = 0;
  function showIntro() { state.intro = true; introStep = 0; root.classList.add("intro-on"); $("#chIntro").hidden = false; requestAnimationFrame(() => $("#chIntro").classList.add("on")); introRender(); syncBack(); }
  function introRender() {
    $("#chIntroText").textContent = T("intro" + (introStep + 1));
    $("#chIntroDots").replaceChildren(...[0, 1, 2].map((i) => el("i", i === introStep ? "on" : "")));
    $("#chIntroSkip").textContent = T("skip"); $("#chIntroNext").textContent = introStep === 2 ? T("begin") : T("next");
    engine.guide(introStep);
  }
  function endIntro() { state.intro = false; root.classList.remove("intro-on"); B.store.set("astro.chIntro", "1"); $("#chIntro").classList.remove("on"); setTimeout(() => { $("#chIntro").hidden = true; }, 300); engine.endGuide(); syncBack(); plaque(); }
  $("#chIntroNext").addEventListener("click", () => { B.haptic.tap(); if (introStep < 2) { introStep++; introRender(); } else endIntro(); });
  $("#chIntroSkip").addEventListener("click", () => { B.haptic.tap(); endIntro(); });

  /* ── wiring ── */
  $("#chCompassBtn").addEventListener("click", () => (state.compass ? closeCompass() : openCompass()));
  $("#chCompassX").addEventListener("click", closeCompass);
  $("#chCompass").addEventListener("click", (e) => { if (e.target.id === "chCompass") closeCompass(); });
  $("#chMe").addEventListener("click", () => open("profile"));
  $("#chRoomBtn").addEventListener("click", () => { B.haptic.tap(); goRoom(); });
  $("#chPlaque").addEventListener("click", () => open(engine.up ? "horo" : STATIONS[engine.index()].id));
  $("#chPrev").addEventListener("click", () => { B.haptic.tap(); engine.step(-1); });
  $("#chNext").addEventListener("click", () => { B.haptic.tap(); engine.step(1); });
  $("#chCatch").addEventListener("click", () => B.go("home"));
  $("#chPClose").addEventListener("click", () => B.go("home"));
  { let y0 = null; phead.addEventListener("pointerdown", (e) => { if (e.target.closest("button")) return; y0 = e.clientY; scroller.classList.add("ch-drag"); try { phead.setPointerCapture(e.pointerId); } catch {} });
    phead.addEventListener("pointermove", (e) => { if (y0 == null) return; const d = Math.max(0, e.clientY - y0); scroller.style.transform = `translateY(${d}px)`; });
    const end = (e) => { if (y0 == null) return; const d = e.clientY - y0; y0 = null; scroller.classList.remove("ch-drag"); scroller.style.transform = ""; if (d > 90) B.go("home"); };
    phead.addEventListener("pointerup", end); phead.addEventListener("pointercancel", end); }
  addEventListener("keydown", (e) => {
    if (state.room || state.panel || state.compass || state.intro || /input|textarea/i.test((e.target.tagName || ""))) return;
    if (e.key === "ArrowLeft") engine.step(-1); else if (e.key === "ArrowRight") engine.step(1);
    else if (e.key === "ArrowUp") engine.lookUp(true); else if (e.key === "ArrowDown") engine.lookUp(false);
    else if (e.key === "Enter" && e.target === document.body) open(engine.up ? "horo" : STATIONS[engine.index()].id);
  });
  /* scrolling a sheet: the room behind it holds its last frame (the GPU is left to the scrolling) */
  scroller.addEventListener("scroll", () => { if (state.panel && engine.hold) engine.hold(220); }, { passive: true });
  /* the room keeps rendering for a moment when something reacts behind the panel (the oracle thinking, a reading) */
  function awake(ms) { engine.pause(false); clearTimeout(pauseTimer); pauseTimer = setTimeout(() => { if (state.panel && !state.busy) engine.pause(true); }, ms); }
  document.addEventListener("astro:busy", (e) => { state.busy = Math.max(0, state.busy + (e.detail.on ? 1 : -1)); engine.setBusy(state.busy > 0, e.detail.path);
    if (!e.detail.on && /^\/api\/(advisor|compatibility|dreams\/analyze)/.test(e.detail.path || "")) sound.play("reveal");   // a reading arrives: bells, the music ducks
    if (state.panel) awake(state.busy ? 60000 : 1500); });
  document.addEventListener("astro:vision", () => sound.play("reveal"));
  document.addEventListener("astro:vision", (e) => { if (e.detail.kind === "aura") { engine.react("aura", e.detail.reading.colors); if (state.panel) awake(5000); } });
  document.addEventListener("astro:compat", () => { engine.react("compat"); if (state.panel) awake(9000); });
  { const d = $("#dreamText"); if (d) d.addEventListener("input", () => { engine.react("quill"); if (state.panel) awake(1200); }); }
  function numbers() {   // life path, personal year (birth day + month + this year, reduced) and the first number of the day
    const u = B.S.user || {}; if (!u.birth_date) return null;
    const [, m, d] = u.birth_date.split("-").map(Number); let py = [...`${d}${m}${new Date().getFullYear()}`].reduce((a, c) => a + +c, 0);
    while (py > 9) py = [...String(py)].reduce((a, c) => a + +c, 0);
    return { lp: u.life_path, py, lucky: B.S.energy && B.S.energy.lucky_numbers ? B.S.energy.lucky_numbers[0] : null };
  }
  document.addEventListener("astro:energy", refreshNew);
  const skyNow = () => { if (B.S.sky) engine.setSky(B.S.sky); }; skyNow(); document.addEventListener("astro:sky", skyNow);
  // the language can change in the Profile panel: re-label the chamber
  new MutationObserver(texts).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });

  texts(); syncBack(); B.S.syncBack = syncBack;
  // the first visit: in Room v2 the guide spirit shows the way (ghost.js); the old intro only without it
  if (!B.store.get("astro.chIntro")) roomP.then((r) => { if (r) B.store.set("astro.chIntro", "1"); else setTimeout(showIntro, 700); });
  const day = B.todayKey();
  if (engine.room && engine.room.birthday && B.store.get("astro.chBday") !== day) { B.store.set("astro.chBday", day); setTimeout(() => B.toast(T("birthday")), 1600); }

  // scripts (demo only) can drive the chamber
  if (B.S.demo) window.__chamber = { open, close: () => B.go("home"), turn: (i) => engine.turnTo(i), up: (on) => engine.lookUp(on), get engine() { return engine; },
    compass: () => openCompass(), room: () => goRoom(), get roomView() { return rview; }, get tarot2() { return tarot2; }, tarotScene, get sphere2() { return sphere2; }, sphereScene, scenes, stationScene, openScene, closeScene, SCENE2, state, tier: () => engine.tier, why: () => liteWhy, STATIONS, get sound() { return soundMod; }, get audio() { return actx; } };
  performance.mark("chamber-ready");
  return { tier: engine.tier };
}

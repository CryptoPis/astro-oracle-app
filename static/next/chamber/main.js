/* Astro Room: entry point, loaded by frontend/app.html at boot. The Room (room2.js: the living painting of the tower
   room, a video loop over its poster) is the whole interface; every practice is an object in it and opens Medea's own
   scene (tarot2, sphere2 and station2.js with one module each). The profile opens in the glass panel over the Room: the
   app's own views (its API, auth, i18n, economy and readings), which this module never duplicates. */

const V = new URL(import.meta.url).searchParams.get("v") || "dev";
const load = (name) => import(new URL(`./${name}.js?v=${V}`, import.meta.url).href);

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
export function chooseTier(B) {   // { tier, why }: why says what chose LITE (diagnostics)
  let forced = null; try { if (B.S.demo) forced = new URLSearchParams(location.search).get("tier"); } catch {}
  if (forced === "full" || forced === "lite") return { tier: forced, forced: true, why: "forced" };
  if (B.reduced) return { tier: "lite", why: "reduced" };
  if (["tdesktop", "macos", "weba", "webk", "web", "unigram"].includes(B.PERF.plat)) return { tier: "lite", why: "desktop" };
  if (!(B.tg && B.tg.initData) && matchMedia("(pointer: fine)").matches) return { tier: "lite", why: "desktop" };
  if ((navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 3) return { tier: "lite", why: "weak" };
  if (!webglOK()) return { tier: "lite", why: "noWebgl" };
  return { tier: "full" };
}

/* While the first-entry language picker is up (app.html), the Room's painting comes ahead: its poster always, its video
   only where the Room would play it (FULL, no Data Saver, no reduced motion), into the HTTP cache under the very URLs
   living.js asks for, so the Room is ready right after the tap. Resolves to the poster's URL (the picker's blurred
   backdrop) or null; never throws: the picker works without any of it. */
const ROOM_NAME = "room3";   // the start room, as room2.js names it
let warmVideo = null;
export async function preload(B) {   // /next: the canary room's poster (its loops are the room player's own downloads)
  try {
    const M = (await import(new URL(`./media.js${new URL(import.meta.url).search}`, import.meta.url).href)).default;
    const poster = `/static/canary/media/${M.room.poster}`;
    const l = document.createElement("link"); l.rel = "preload"; l.as = "image"; l.href = poster; document.head.append(l);
    return poster;
  } catch (e) { console.warn("room preload", e); return null; }
}
function dropWarmVideo() {   // the Room's own video has the bytes now: the warm-up one goes, decoder and buffers with it
  const v = warmVideo; warmVideo = false; if (!v) return;
  try { v.querySelectorAll("source").forEach((s) => s.remove()); v.removeAttribute("src"); v.load(); } catch {}
}

const ICON = {
  compass: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="7" stroke-opacity=".4"/><path d="M12 4.5l2.2 7.5L12 19.5 9.8 12z" fill="currentColor" fill-opacity=".25"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2"/></svg>',
  coin: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#e2bd6a"/><circle cx="12" cy="12" r="8.2" fill="none" stroke="#7d5c24" stroke-width=".8"/><path d="M12 6.5l1.4 4.1 4.1 1.4-4.1 1.4L12 17.5l-1.4-4.1L6.5 12l4.1-1.4z" fill="#5b3f12"/></svg>',
  x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  room: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.5 21V10.5a7.5 7.5 0 0 1 15 0V21"/><path d="M9 21v-7a3 3 0 0 1 6 0v7"/><path d="M2.5 21h19"/><path d="M12 3.2v-1"/></svg>',
};

/* Telegram full screen (Bot API 8.0) on every client that has it, whatever its platform: asked here, after boot's ready()
   and expand(). Telegram answers fullscreenChanged, or fullscreenFailed { error }: UNSUPPORTED (this client cannot) and
   ALREADY_FULLSCREEN end it, any other refusal is asked once more. Without full screen the layout is the same, below
   Telegram's header. What happened is kept in window.__tgfs and logged ("[tgfs]") for a phone's remote console. */
function fullscreen(tg) {
  const log = window.__tgfs = { version: tg.version, platform: tg.platform, sdk: typeof tg.requestFullscreen, at: Math.round(performance.now()),
    was: tg.isFullscreen, asked: 0, failed: [], now: tg.isFullscreen };
  const ask = () => { log.asked++; try { tg.requestFullscreen(); } catch (e) { log.failed.push(String((e && e.message) || e)); } };
  const say = (what) => { try { console.info("[tgfs]", what, JSON.stringify(log)); } catch {} };
  if (tg.isFullscreen || typeof tg.requestFullscreen !== "function" || !(tg.isVersionAtLeast && tg.isVersionAtLeast("8.0"))) return say("not asked");
  try {
    tg.onEvent("fullscreenChanged", () => { log.now = !!tg.isFullscreen; say("changed"); });
    tg.onEvent("fullscreenFailed", (e) => { const err = (e && e.error) || "?"; log.failed.push(err); say("failed");
      if (log.asked < 2 && err !== "UNSUPPORTED" && err !== "ALREADY_FULLSCREEN") setTimeout(ask, 500); });
  } catch {}
  ask(); say("asked");
}

export async function start(B) {
  performance.mark("chamber-start");
  const [st, BG] = await Promise.all([load("stations"), load("budget"), css()]);
  const { STATIONS, EXTRA, STEP, byId, stationOfView, makeT, newYearOn } = st;
  const nyOn = () => !!(newYearOn && newYearOn(B));   // the New Year season (stations.js): the chest, the room's dress
  const T = makeT(B), $ = B.$, el = B.el, html = document.documentElement;
  try { $("#splashText").textContent = T("loading"); } catch {}
  const choice = chooseTier(B);
  html.dataset.ctier = choice.tier;
  let liteWhy = choice.tier === "lite" ? choice.why : null;

  /* ── Telegram: full screen where supported, our colours, no swipe-to-close ── */
  const tg = B.tg;
  try { if (tg && tg.initData) { tg.setHeaderColor("#0d0a24"); tg.setBackgroundColor("#0d0a24"); tg.disableVerticalSwipes && tg.disableVerticalSwipes(); fullscreen(tg); } } catch {}
  /* inside Telegram its own Back (in its header) is the only back: our "<" arrow is hidden (html[data-tgback]); in a
     plain browser the arrow stays. Both run the same path (B.S.onBack: the station's own step back first, then out) */
  try { if (tg && tg.initData && tg.BackButton && tg.isVersionAtLeast && tg.isVersionAtLeast("6.1")) html.dataset.tgback = "1"; } catch {}
  /* Telegram's insets (Bot API 8.0+): the device's (status bar, cutout) and its own header's in full screen. They come
     late and change (full screen on/off, a turn), so they are written here as the --tg-* variables --ch-top is made of
     (the SDK writes the same ones; an older SDK does not) and every change becomes one "resize", which every scene,
     station and the room already follow to lay out again (her lines, the medallions, the tour's bubble) */
  if (tg && tg.initData) {
    let key = "";
    const syncInsets = () => {
      try {
        const s = tg.safeAreaInset || {}, c = tg.contentSafeAreaInset || {}, v = [];
        for (const [p, o] of [["safe", s], ["content-safe", c]]) for (const k of ["top", "bottom", "left", "right"])
          if (Number.isFinite(o[k])) { html.style.setProperty(`--tg-${p}-area-inset-${k}`, Math.max(0, o[k]) + "px"); v.push(o[k]); }
        html.toggleAttribute("data-tgfull", !!tg.isFullscreen);
        const k = v.join() + (tg.isFullscreen ? "f" : ""); if (k !== key) { key = k; requestAnimationFrame(() => dispatchEvent(new Event("resize"))); }
      } catch {}
    };
    syncInsets();
    for (const ev of ["safeAreaChanged", "contentSafeAreaChanged", "fullscreenChanged", "viewportChanged"]) try { tg.onEvent(ev, syncInsets); } catch {}
  }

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
    <button class="ch-catch" id="chCatch" type="button" hidden></button>
    <div class="ch-compass" id="chCompass" role="dialog" aria-modal="true" hidden>
      <div class="ch-compass-in"><div class="ch-compass-head"><h2 id="chCompassTitle"></h2><button class="ch-btn" id="chCompassX" type="button">${ICON.x}</button></div>
      <div class="ch-list" id="chList"></div><button class="ch-replay" id="chReplay" type="button"></button></div>
    </div>`;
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
     the tarot ritual hold this proxy from the start.
     sound.js SOUND_MODE "owl-only" (MODE.eager false): no touch makes the context except an owl tap, which is itself the
     gesture: the proxy makes and unlocks it there, then the hoot plays once the two owl files are decoded */
  let soundMod = null, actx = null, soundLoading = null, sceneNow = "room", eager = false;
  const sound = { play(n, o) { if (soundMod) soundMod.play(n, o); else if (!eager && n === "owl" && !(o && o.call)) { const p = unlock(); if (p) p.then(() => soundMod && soundMod.play(n, o)); } },
    hold(n) { return soundMod ? soundMod.hold(n) : { stop() {} }; },
    hum() { return soundMod ? soundMod.hum() : { set() {}, stop() {} }; },
    setScene(s) { sceneNow = s; if (soundMod) soundMod.setScene(s); } };

  /* ── the Room (the start screen, room2.js): the living painting of the tower room, its objects open the stations.
     If it cannot load, the list of practices is the way in ── */
  const conn = BG.connection(navigator.connection);
  const lifeLevel = () => B.reduced || conn === "save" || ["weak", "noWebgl"].includes(liteWhy)
    ? "static" : html.dataset.ctier === "full" ? "full" : "lite";
  /* the tour (tour.js) lives in the room only, and shows itself only when nothing else is over the room */
  const canTour = () => state.room && !state.tarot && !state.sphere && !state.scene && !state.panel && !state.stage && !state.compass && !state.intro && !B.S.sheetOpen && !B.S.onboarding;
  const roomP = Promise.all([load("room2"), load("living"), load("tour")])
    .then(([RV, L, TR]) => RV.createRoom2({ root, B, T, V, L, TR, life: lifeLevel(), conn, onPick: pickFromRoom, onWarm: (id) => warmScene(id, true), onPrep: prepScene, onCool: (id) => { if (!busyPick(id)) warmScene(id, false); }, onDown: (id) => sound.play(OPEN_FX[id] || "pick", { open: true }), onMenu: () => openCompass(), sound, canTour }))
    .catch((e) => { console.warn("room view", e); return null; });
  let rview = null;

  /* ── what is open ── */
  const state = { station: null, panel: false, compass: false, intro: false, busy: 0, opening: false, room: false, tarot: false, sphere: false, scene: null };
  /* Medea's other stations (station2.js): id -> its module; made scenes, and their promises */
  const SCENE2 = { gift: "gift2", coffee: "coffee2", advisor: "advisor2", dream: "dream2", moon: "moon2", aura: "aura2", horo: "horo2", num: "num2", chart: "chart2", candles: "candles2", cat: "cat2", wish: "wish2", fate: "fate2", academy: "academy2", meditation: "meditation2", chinese: "chinese2", rituals: "rituals2", letters: "letters2", newyear: "newyear2" }, scenes = {}, sceneP = {};
  /* Two candles: the token of a friend's link (startapp=c_<token>; app-next.html sends it once the person has a birth date)
     opens the pair; with the station already open, it switches to that pair */
  document.addEventListener("astro:candle", (e) => { const tok = e.detail && e.detail.token; if (!tok) return;
    if (state.scene === "candles" && scenes.candles) return scenes.candles.openPair(tok);
    B.S.candleToken = tok; openScene("candles"); });
  /* the veil (the splash with its seal) stays until the first station's painting is decoded and on the GPU, 2.5 s at most:
     the first thing seen is the painted room, not the plate's stand-in */
  /* with the Room, the veil waits for its painting instead (2.5 s at most: then its small first paint shows while the rest
     arrives); a painting that fails drops the Room and the veil waits for the station as before */
  rview = await roomP;
  if (rview) {
    const r = await Promise.race([rview.ready, new Promise((res) => setTimeout(() => res(null), 2500))]);
    if (r === false) { rview.dispose(); rview = null; }
    else { showRoom(); rview.ready.then((ok) => { if (!ok) dropRoom(); }); }
  }
  setTimeout(dropWarmVideo, 4000);
  /* the New Year season: the room's dress (festive.js: snow, a garland, the ornament that opens the chest) */
  let festive = null;
  if (rview && nyOn()) rview.ready.then((ok) => { if (!ok || !rview) return;
    load("festive").then((m) => { festive = m.decorate({ B, T, rv: $("#chRoom"), life: lifeLevel(), onOpen: () => open("newyear") }); })
      .catch((e) => console.warn("festive", e)); });
  /* the stations' seals (magic.js) in the list of practices */
  let sealOf = null;
  load("magic").then((m) => { sealOf = m.seal; document.querySelectorAll("#chList [data-seal]").forEach((p) => p.setAttribute("d", sealOf(p.dataset.seal))); })
    .catch((e) => console.warn("seals", e));

  /* ── the Room: in, out ── */
  function showRoom(o) {
    if (!rview) return; state.room = true; root.classList.add("room-on"); rview.show(o); $("#chRoomBtn").hidden = false; syncBack();
  }
  function leaveRoom() { if (!state.room) return; state.room = false; root.classList.remove("room-on"); rview.hide(); syncBack(); }
  /* the Room button and Back from a station: whatever is open closes, the Room comes back */
  async function goRoom() {
    if (!rview || state.room) return;
    closeCompass(); if (B.S.sheetOpen && B.Sheet) B.Sheet.close();
    showRoom();
    if (state.panel) await closeAll();
  }
  /* a tap in the Room: the camera walks into the object (room2.js), then its station opens as from the compass; the
     tarot table opens the tarot ritual */
  /* the finger is down on a station's object in the Room: its video starts downloading (living.warm); not completed: it goes */
  const sceneOf = (id) => (id === "tarot" ? tarot2 : id === "sphere" ? sphere2 : scenes[id]);
  const busyPick = (id) => state.tarot && id === "tarot" || state.sphere && id === "sphere" || state.scene === id;
  const makeScene = (id) => (id === "tarot" ? tarotScene() : id === "sphere" ? sphereScene() : SCENE2[id] ? stationScene(id) : null);
  /* the finger on an object: its scene is made now if the room's idle did not (its json and poster), its video starts downloading */
  function warmScene(id, on) { const s = sceneOf(id); if (s && s.living) s.living[on ? "warm" : "cool"](); else if (on) { const p = makeScene(id); if (p) p.catch(() => {}); } }
  /* the tap: the scene is laid out now, unseen, while the room glows and before the walk moves (show() mid-walk was the stutter) */
  function prepScene(id) { const p = makeScene(id); if (p) p.then((s) => s && s.prime && s.prime()).catch(() => {}); }
  function pickFromRoom(id) {
    sound.setScene(id);   // her room's own bed fades in as the walk begins, not when her scene has shown
    if (id === "tarot") return openTarot();   // the Room stays under her scene until it has faded in
    if (id === "sphere") return openSphere();
    if (SCENE2[id]) return openScene(id);   // the chest, the cup, the candle...: her other stations
    open(id);
  }

  /* ── the tarot ritual (tarot2.js): its own living scene over everything; Back closes its scroll, then walks back
     out into the Room ── */
  let tarot2 = null, tarotP = null;
  /* made while the Room idles (its poster decoded, its video buffering, hidden): a tap on the table crossfades straight
     into it */
  if (rview) rview.ready.then((ok) => { if (ok) setTimeout(() => tarotScene().catch(() => { tarotP = null; }), 1800); });
  function tarotScene() {
    if (!tarotP) tarotP = Promise.all([load("tarot2"), load("living"), load("station2")])
      .then(([M, L, St]) => (tarot2 = M.createTarot2({ root, B, T, V, L, St, life: lifeLevel(), conn, sound, onClose: () => closeTarot() })));
    return tarotP;
  }
  async function openTarot() {
    if (state.tarot) return; if (state.sphere) closeSphere(false); if (state.scene) closeScene(false); state.tarot = true;
    closeCompass(); if (B.S.sheetOpen && B.Sheet) B.Sheet.close();
    if (state.panel) await closeAll();
    B.store.set("astro.chSeen.tarot", B.todayKey());
    syncBack();
    try { const t = await tarotScene(); if (state.tarot) await t.show(); }
    catch (e) { console.warn("tarot scene", e); state.tarot = false; if (rview) showRoom(); syncBack(); return false; }
    /* the Room (tapped, or under the list) goes only now: under her scene's fade only the Room is ever seen */
    if (state.room) { state.room = false; root.classList.remove("room-on"); rview.hide(); }
    syncBack(); return true;
  }
  async function closeTarot(toRoom = true) {
    if (!state.tarot) return; state.tarot = false; syncBack();
    const under = toRoom && rview ? () => showRoom({ instant: true }) : null;   // /next: under the colour her scene fades to, at once
    if (tarot2) await tarot2.hide(under); else if (under) under();
    syncBack();
  }
  /* ── the crystal ball (sphere2.js): Medea's second scene, the same way: made while the Room idles (after hers at the
     table), a tap on the ball walks in and crossfades straight into it; Back walks back out into the Room ── */
  let sphere2 = null, sphereP = null;
  if (rview) rview.ready.then((ok) => { if (ok) setTimeout(() => sphereScene().catch(() => { sphereP = null; }), 3400); });
  function sphereScene() {
    if (!sphereP) sphereP = Promise.all([load("sphere2"), load("living"), load("station2")])
      .then(([M, L, St]) => (sphere2 = M.createSphere2({ root, B, T, V, L, St, life: lifeLevel(), conn, sound, onClose: () => closeSphere() })));
    return sphereP;
  }
  async function openSphere() {
    if (state.sphere) return; if (state.tarot) closeTarot(false); if (state.scene) closeScene(false); state.sphere = true;
    closeCompass(); if (B.S.sheetOpen && B.Sheet) B.Sheet.close();
    if (state.panel) await closeAll();
    syncBack();
    try { const s = await sphereScene(); if (state.sphere) await s.show(); }
    catch (e) { console.warn("sphere scene", e); state.sphere = false; if (rview) showRoom(); syncBack(); return false; }
    if (state.room) { state.room = false; root.classList.remove("room-on"); rview.hide(); }   // only now: under its fade only the Room is seen
    syncBack(); return true;
  }
  async function closeSphere(toRoom = true) {
    if (!state.sphere) return; state.sphere = false; syncBack();
    const under = toRoom && rview ? () => showRoom({ instant: true }) : null;   // /next: under the colour, at once
    if (sphere2) await sphere2.hide(under); else if (under) under();
    syncBack();
  }
  /* ── Medea's other stations (station2.js + one module each): the same way as the ball. Each is made while the Room
     idles, one after another after hers (only its json and poster come then: its video on its first show); a tap on the
     object in the Room walks in and crossfades straight into it, the list of practices opens it too; Back walks out ── */
  /* not all of them: only the stations most likely next (what is new today, the last one opened; two at most) are made
     while the room idles, when the browser is idle, at low priority: ~250 KB, not every poster (~1.3 MB). Any other is
     made when the finger touches its object (onWarm) or on the tap (onPrep), the ~700 ms before her scene is due */
  function likely() { const m = newMap(), last = B.store.get("astro.lastStation");
    return [...new Set([...(SCENE2[last] ? [last] : []), ...Object.keys(m).filter((k) => m[k] && SCENE2[k])])].slice(0, 2); }
  const idle = window.requestIdleCallback || ((f) => setTimeout(f, 1500));
  if (rview) rview.ready.then((ok) => { if (ok) likely().forEach((id, i) => setTimeout(() => idle(() => stationScene(id).catch(() => { delete sceneP[id]; }), { timeout: 3000 }), 4400 + i * 900)); });
  function stationScene(id) {
    if (!sceneP[id]) sceneP[id] = Promise.all([load(SCENE2[id]), load("living"), load("station2")])
      .then(([M, L, St]) => (scenes[id] = M.create({ root, B, T, V, L, St, life: lifeLevel(), conn, sound, onClose: () => closeScene() })));
    return sceneP[id];
  }
  async function openScene(id) {
    if (state.scene === id) return; if (state.scene) closeScene(false); if (state.tarot) closeTarot(false); if (state.sphere) closeSphere(false);
    state.scene = id; closeCompass(); if (B.S.sheetOpen && B.Sheet) B.Sheet.close();
    if (state.panel) await closeAll();
    if (["horo", "moon", "newyear"].includes(id)) B.store.set("astro.chSeen." + id, B.todayKey());
    B.store.set("astro.lastStation", id);   // made first while the room idles next time
    syncBack();
    try { const s = await stationScene(id); if (state.scene === id) await s.show(); }
    catch (e) { console.warn("station scene", id, e); if (state.scene === id) state.scene = null; if (rview) showRoom(); syncBack(); return false; }
    if (state.room) { state.room = false; root.classList.remove("room-on"); rview.hide(); }   // only now: under its fade only the Room is seen
    syncBack(); return true;
  }
  async function closeScene(toRoom = true) {
    const id = state.scene; if (!id) return; state.scene = null; syncBack();
    const under = toRoom && rview ? () => showRoom({ instant: true }) : null;   // /next: under the colour, at once
    if (scenes[id]) await scenes[id].hide(under); else if (under) under();
    refreshNew(); syncBack();
  }
  function dropRoom() {   // the painting failed after all: the room as before
    if (!rview) return; const was = state.room; if (festive) { festive.dispose(); festive = null; } rview.dispose(); rview = null; state.room = false;
    root.classList.remove("room-on"); $("#chRoomBtn").hidden = true; syncBack(); if (was) openCompass();   // the list of practices stands in
  }

  /* ── labels ── */
  const stationName = (s) => T("st_" + s.id);
  function texts() {
    $("#chCompassBtn").setAttribute("aria-label", T("compass")); $("#chCompassTitle").textContent = T("compass"); $("#chReplay").textContent = T("tour_replay");
    $("#chCompassX").setAttribute("aria-label", T("close")); $("#chPClose").setAttribute("aria-label", T("toRoom"));
    $("#chMe").setAttribute("aria-label", T("profile"));
    $("#chCatch").setAttribute("aria-label", T("toRoom"));
    $("#chRoomLbl").textContent = T("room"); $("#chRoomBtn").setAttribute("aria-label", T("toRoom")); if (rview) rview.setTexts();
    $("#chList").replaceChildren(...[...STATIONS, ...EXTRA].filter((s) => s.season !== "newyear" || nyOn()).map((s) => {
      /* a gilded card: the practice in a medallion, its name, its motto (the mystical line) and what it does, a price badge
         (a placeholder: the prices come with the coin economy) and the station's seal faint in the corner */
      const b = el("button", "ch-item"); b.type = "button"; b.dataset.id = s.id;
      const art = el("span", "ch-item-art ch-medal"); art.innerHTML = B.practiceArt(s.art, { draw: false, glow: "#e2bd6a" });
      const motto = T("motto_" + s.id), txt = el("span", "ch-item-txt");
      txt.append(el("b", null, stationName(s)), ...(motto && motto !== "motto_" + s.id ? [el("i", null, motto)] : []), el("small", null, T("sub_" + s.id)));
      const price = el("span", "ch-price"); price.dataset.price = PRICE_OF[s.id] || ""; price.setAttribute("aria-hidden", "true");
      const seal = document.createElementNS("http://www.w3.org/2000/svg", "svg"); seal.setAttribute("class", "ch-seal"); seal.setAttribute("viewBox", "0 0 100 100"); seal.setAttribute("aria-hidden", "true");
      seal.innerHTML = `<circle cx="50" cy="50" r="44"/><path data-seal="${s.id}" d="${sealOf ? sealOf(s.id) : ""}"/>`;
      const dot = el("i", "ch-item-new"); dot.setAttribute("aria-label", T("newToday"));
      b.append(seal, art, txt, price, dot); b.addEventListener("click", () => { closeCompass(); open(s.id); }); return b; }));
    refreshNew(); syncPrices();
    if (tarot2) tarot2.setTexts(); if (sphere2) sphere2.setTexts(); Object.values(scenes).forEach((s) => s.setTexts());
    if (festive) festive.setTexts();
  }

  /* ── the price pills in the list of practices: from the server's wallet (B.Wallet), never decided here ── */
  const PRICE_OF = { tarot: "tarot_daily", sphere: "sphere", advisor: "advisor", dream: "dream", num: "numerology", chart: "kundli", aura: "aura", coffee: "coffee", horo: "horoscope_day" };
  function syncPrices() {
    document.querySelectorAll("#chList .ch-price").forEach((p) => { const g = B.Wallet && B.Wallet.tag(p.dataset.price); p.hidden = !g; if (!g) return;
      p.classList.toggle("free", !!g.free); if (g.free) p.textContent = T("x2_free"); else p.innerHTML = `${ICON.coin}<b>${g.price}</b>`; });
  }
  document.addEventListener("astro:wallet", syncPrices);
  /* the "not enough coins" parchment's ways: the chest, the profile */
  document.addEventListener("astro:open", (e) => { if (e.detail) open(e.detail); });
  /* /next: the room panel's packs slot (shown only with STARS_ENABLED): the same parchment, over the room, no price */
  let purse = null;
  document.addEventListener("astro:packs", () => load("station2").then((St) => { purse = purse || St.needCoins({ B, T, host: root, play: sound.play }); purse.open({}); }));

  /* ── "something new today" glow ── */
  function newMap() {
    const u = B.S.user || {}, day = B.todayKey(), seen = (k) => B.store.get("astro.chSeen." + k) === day;
    return { gift: u.daily_reward_available !== false, tarot: !seen("tarot"), horo: !!u.birth_date && !seen("horo"), moon: !seen("moon"),
      newyear: nyOn() && !seen("newyear") };
  }
  function refreshNew() {
    const m = newMap(); if (rview) rview.setNew(m);
    document.querySelectorAll("#chList .ch-item").forEach((b) => b.classList.toggle("is-new", !!m[b.dataset.id]));
  }

  /* ── panel ── */
  function setPanelHead(name, s) {
    $("#chPTitle").textContent = s ? stationName(s) : "";
    const tabs = $("#chTabs"); tabs.hidden = !(s && s.id === "chart");
    if (!tabs.hidden) tabs.replaceChildren(...[["kundli", "tabKundli"], ["compat", "tabCompat"]].map(([v, k]) => {
      const b = el("button", null, T(k)); b.type = "button"; b.setAttribute("aria-pressed", String(name === v)); b.addEventListener("click", () => B.go(v)); return b; }));
  }
  function openPanel(name, s) {
    setPanelHead(name, s);
    if (!state.panel) { state.panel = true; scroller.scrollTop = 0; requestAnimationFrame(() => scroller.classList.add("ch-open")); $("#chCatch").hidden = false; root.classList.add("panel-on"); }
    syncBack();
  }
  /* end whatever is open (the panel) */
  function leaveCurrent() {
    if (state.panel) { state.panel = false; scroller.classList.remove("ch-open"); $("#chCatch").hidden = true; root.classList.remove("panel-on"); }
  }
  async function closeAll() {
    if (state.closing) return; state.closing = true;
    leaveCurrent();
    state.station = null; state.closing = false;
    refreshNew(); syncBack();
  }
  B.S.onGo = (name) => {
    if (name === "home") { closeAll(); return; }
    const s = name === "chamber" ? byId(state.station) : stationOfView(name);
    openPanel(name, s);
  };
  B.S.onBack = () => {
    if (state.compass) { closeCompass(); return true; }
    if (state.tarot || state.sphere || state.scene) B.haptic.tap();   // as our arrow did
    if (state.tarot) { if (!(tarot2 && tarot2.back())) closeTarot(); return true; }
    if (state.sphere) { closeSphere(); return true; }
    if (state.scene) { const s = scenes[state.scene]; if (!(s && s.back())) closeScene(); return true; }
    // panel -> station (the app's go("home") closes it) -> the Room; never out of the app before the Room
    if (rview && !state.room && !state.panel) { goRoom(); return true; }
    return false;   // the app then calls go("home"), which closes everything
  };
  function syncBack() {
    const show = state.tarot || state.sphere || !!state.scene || state.panel || state.compass || (!state.room && !!rview);
    try { if (show) tg.BackButton.show(); else tg.BackButton.hide(); } catch {}
  }

  const mix = () => ({ music: B.store.get("astro.music") !== "off", sfx: B.store.get("astro.sfx") !== "off" });
  function unlock() {
    if (B.store.get("astro.sound") === "off") return;
    try {
      if (!actx) {
        actx = window.__astroAudio && window.__astroAudio.ctx;   // made by the gate (app.html) inside the first gesture, the picker's tap included
        if (!actx) { try { if (navigator.audioSession) navigator.audioSession.type = "ambient"; } catch {}
          actx = new (window.AudioContext || window.webkitAudioContext)();
          const b = actx.createBuffer(1, 1, 22050), src = actx.createBufferSource(); src.buffer = b; src.connect(actx.destination); src.start(0); }
        actx.addEventListener("statechange", audioState);
      }
      if (actx.state !== "running") actx.resume();
    } catch { return; }
    audioState(); return soundOn();
  }
  /* what the sound button shows (a faint pulse until the audio runs): html[data-audio] and astro:audio */
  function audioState() { const s = actx ? actx.state : "none"; if (html.dataset.audio !== s) { html.dataset.audio = s; document.dispatchEvent(new CustomEvent("astro:audio", { detail: s })); } }
  /* /next has no fire bed (and no rain): in "full" nothing is fetched before the first gesture (the music, the gusts and
     the effects' files come with it); "owl-only" fetches the list and the two owl files (22 KB, cached a week) once the
     room is up, so the first owl tap only makes the context and decodes 2.4 s of audio */
  const audioUrl = (f) => new URL(`../../chamber/audio/${f}?v=${V}`, import.meta.url).href;   // the same URLs sound.js fetches
  let filesP = null;
  const soundFiles = () => filesP || (filesP = fetch(audioUrl("audio.json")).then((r) => r.json()).catch(() => { filesP = null; return {}; }));
  async function soundOn() {
    if (!actx) return unlock();
    if (!soundLoading) soundLoading = (async () => {
      const [mod, BG, files] = await Promise.all([load("sound"), load("budget"), soundFiles()]);
      soundMod = mod.createSound({ ctx: actx, B, conn: BG.connection(navigator.connection), files });
      if (sceneNow !== "room") soundMod.setScene(sceneNow);
    })();
    await soundLoading; await soundMod.enable(mix());
  }
  const firstTouch = () => { unlock(); if (actx && actx.state === "running") { removeEventListener("pointerdown", firstTouch, true); removeEventListener("touchend", firstTouch, true); } };
  /* the mode, from sound.js (its code only, 13 KB, once the room is up): "full" arms the first-touch unlock and the gate;
     "owl-only" leaves both off. html[data-sound-mode] hides the profile's music/effects switches and the button's pulse */
  roomP.then(() => load("sound")).then((m) => {
    eager = !!m.MODE.eager; html.dataset.soundMode = m.SOUND_MODE; if (window.__astroAudio) window.__astroAudio.eager = eager;
    document.dispatchEvent(new CustomEvent("astro:audio", { detail: html.dataset.audio || "none" }));
    if (!eager) { if (conn !== "save") soundFiles().then((f) => (f.owl || []).forEach((e) => fetch(audioUrl(e.file)).catch(() => {}))); return; }
    addEventListener("pointerdown", firstTouch, true); addEventListener("touchend", firstTouch, true);
    document.addEventListener("astro:gesture", () => unlock());
    if (window.__astroAudio && window.__astroAudio.ctx) unlock();   // a gesture before the room was ready (the language picker's tap): start now
  }).catch(() => {});
  document.addEventListener("astro:sound", (e) => { if (e.detail) { if (eager || soundMod) unlock(); } else if (soundMod) soundMod.disable(); });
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
  /* each station's own sound when it opens ("full" only: "calm" plays its signature as the scene settles, sound.js SIG) */
  const OPEN_FX = { newyear: "chime", cat: "purr", wish: "candle", fate: "page", academy: "page", meditation: "candle", chinese: "page", rituals: "page", letters: "page", advisor: "candle", sphere: "shimmer", dream: "page", chart: "page" };
  /* ── opening a station ── */
  async function open(id) {
    if (state.opening) return; const s = byId(id); if (!s) return;
    if (id === "tarot") return openTarot();   // the ritual replaces the table's stage and panel
    if (id === "sphere") return openSphere();   // so does Medea's ball
    if (SCENE2[id]) return openScene(id);   // and her other stations: the old panels are no longer reached
    if (state.tarot) closeTarot(false); if (state.sphere) closeSphere(false); if (state.scene) closeScene(false);
    state.opening = true; B.haptic.tap(); sound.play(OPEN_FX[id] || "pick", { open: true });
    oneSheet("station");   // one sheet at a time: the list of practices and a bottom sheet close first
    if (id !== "profile") leaveRoom();   // e.g. chosen from the compass over the Room (the profile opens over the Room)
    if (state.panel && state.station !== id) leaveCurrent();   // e.g. another object chosen from the compass
    state.station = id;
    if (["tarot", "horo", "moon"].includes(id)) B.store.set("astro.chSeen." + id, B.todayKey());
    try {
      if (id === "profile") { B.go("profile"); return; }
      if (id === "gift") { B.renderGift(); $("#chPanel").replaceChildren(giftBox); B.go("chamber"); }
      else B.go(s.view);
    } finally { state.opening = false; }
  }


  /* ── compass (direct access, also for screen readers) ── */
  /* only one sheet is ever open: the list of practices, a station's panel (or stage) and a bottom sheet (a planet) close
     each other; `who` is the one about to open */
  function oneSheet(who) {
    if (who !== "compass") closeCompass();
    if (who !== "sheet" && B.S.sheetOpen && B.Sheet) B.Sheet.close();
    if (who === "compass" && state.panel) closeAll();
  }
  B.S.onSheetOpen = () => oneSheet("sheet");
  function openCompass() { oneSheet("compass"); state.compass = true; root.classList.add("compass-on"); const c = $("#chCompass"); c.hidden = false; requestAnimationFrame(() => c.classList.add("on")); refreshNew(); syncBack();
    setTimeout(() => { const f = c.querySelector(".ch-item"); f && f.focus({ preventScroll: true }); }, 60); }
  function closeCompass() { if (!state.compass) return; state.compass = false; root.classList.remove("compass-on"); const c = $("#chCompass"); c.classList.remove("on"); setTimeout(() => { if (!state.compass) c.hidden = true; }, 300); syncBack(); $("#chCompassBtn").focus({ preventScroll: true }); }


  /* ── wiring ── */
  $("#chReplay").addEventListener("click", async () => {   // the finger guide again, in the room
    closeCompass(); if (!state.room) await goRoom();
    const go = () => rview && rview.replayTour && rview.replayTour(); setTimeout(go, 500);
  });
  $("#chCompassBtn").addEventListener("click", () => (state.compass ? closeCompass() : openCompass()));
  $("#chCompassX").addEventListener("click", closeCompass);
  $("#chCompass").addEventListener("click", (e) => { if (e.target.id === "chCompass") closeCompass(); });
  $("#chMe").addEventListener("click", () => open("profile"));
  $("#chRoomBtn").addEventListener("click", () => { B.haptic.tap(); goRoom(); });
  $("#chCatch").addEventListener("click", () => B.go("home"));
  $("#chPClose").addEventListener("click", () => B.go("home"));
  { let y0 = null; phead.addEventListener("pointerdown", (e) => { if (e.target.closest("button")) return; y0 = e.clientY; scroller.classList.add("ch-drag"); try { phead.setPointerCapture(e.pointerId); } catch {} });
    phead.addEventListener("pointermove", (e) => { if (y0 == null) return; const d = Math.max(0, e.clientY - y0); scroller.style.transform = `translateY(${d}px)`; });
    const end = (e) => { if (y0 == null) return; const d = e.clientY - y0; y0 = null; scroller.classList.remove("ch-drag"); scroller.style.transform = ""; if (d > 90) B.go("home"); };
    phead.addEventListener("pointerup", end); phead.addEventListener("pointercancel", end); }
  document.addEventListener("astro:busy", (e) => { state.busy = Math.max(0, state.busy + (e.detail.on ? 1 : -1));
    if (!e.detail.on && /^\/api\/(advisor|compatibility|dreams\/analyze)/.test(e.detail.path || "")) sound.play("reveal"); });   // a reading arrives: bells, the music ducks
  document.addEventListener("astro:vision", () => sound.play("reveal"));
  document.addEventListener("astro:energy", refreshNew);
  /* the keyboard: iOS lays it over the page (the layout keeps its height), Android may too. The parchment that holds the
     focused field (a question, a dream) rises by the covered part only, never under the top bar; back down when it
     closes. `translate` composes with the parchments' own transforms (their unroll and tilt) */
  const vv = window.visualViewport;
  if (vv) {
    let lifted = null, kbT = 0;
    const lift = () => {
      const f = document.activeElement, field = f && /^(INPUT|TEXTAREA)$/.test(f.tagName) && f.type !== "file" && root.contains(f) ? f : null;
      const box = field ? field.closest(".t2-ask, .x2-parch") || field : null;
      if (lifted && lifted !== box) { lifted.style.removeProperty("translate"); lifted = null; }
      if (!box) return;
      const was = lifted === box ? parseFloat(box.dataset.kb || "0") : 0, r = box.getBoundingClientRect();
      const bottom = r.bottom + was, top = r.top + was, visible = vv.offsetTop + vv.height;
      if (bottom > innerHeight + 2) { box.style.removeProperty("translate"); lifted = null; return; }   // still rising into view: never chase it
      const up = Math.max(0, Math.min(bottom + 10 - visible, top - vv.offsetTop - 64));
      box.dataset.kb = String(up); box.style.translate = up ? `0 ${-up}px` : ""; lifted = up ? box : null;
    };
    const soon = () => { clearTimeout(kbT); kbT = setTimeout(lift, 60); };
    vv.addEventListener("resize", soon); vv.addEventListener("scroll", soon);
    root.addEventListener("focusin", soon); root.addEventListener("focusout", soon);
  }
  // the language can change in the Profile panel: re-label the chamber
  new MutationObserver(texts).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });

  texts(); syncBack(); B.S.syncBack = syncBack;
  const day = B.todayKey();
  const bd = (B.S.user || {}).birth_date || "", now = new Date();
  const birthday = bd.slice(5) === `${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  if (birthday && B.store.get("astro.chBday") !== day) { B.store.set("astro.chBday", day); setTimeout(() => B.toast(T("birthday")), 1600); }
  if (!rview) openCompass();   // the Room could not load: the list of practices is the way in

  /* ?debug=vp: the viewport / horoscope-scene readout (a phone test); never loaded otherwise */
  try { if (/(^|&)debug=vp(&|$)/.test(location.search.slice(1))) load("vpdebug").then((m) => m.startVpDebug()).catch(() => {}); } catch {}

  // scripts (demo only) can drive the chamber
  if (B.S.demo) window.__chamber = { open, close: () => B.go("home"),
    compass: () => openCompass(), room: () => goRoom(), get roomView() { return rview; }, get snd() { return { ctx: actx && actx.state, mod: soundMod }; }, get tarot2() { return tarot2; }, tarotScene, get sphere2() { return sphere2; }, sphereScene, scenes, stationScene, openScene, closeScene, SCENE2, state, tier: () => html.dataset.ctier, why: () => liteWhy, STATIONS, get sound() { return soundMod; }, get audio() { return actx; } };
  performance.mark("chamber-ready");
  return { tier: html.dataset.ctier };
}

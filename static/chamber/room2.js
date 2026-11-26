/* The Room (v2), the start screen: inside the witch's tower room. The painting lives (living.js): an AI-animated
   intro (room2/room3/room3.webm|mp4 over its first frame, the poster) played once, then its sharp last frame held for
   good (no idle loop), shifting gently with the phone's tilt, its candles flickering in code (stillLife). LITE, Data Saver, reduced motion or a refused autoplay: the poster alone. No
   labels, no buttons on the painting: only a small menu and a sound icon in a corner.
   - touching an object lights a soft rim round it (its json shape: an ellipse or a polygon in its box); on the very
     first visit every object glows once, in turn;
   - a long press shows its name (HTML in the person's language, fading in like smoke);
   - a tap: the object glows, the camera walks into it (the dolly), then its station opens (onPick; the tarot table
     opens the tarot ritual, the crystal ball Medea's ball). The way back walks out again (show() after a pick);
   - the cat: a tap, its eyes catch the light and it purrs. The raven, rarely, caws; a tap: it caws.
   Screen readers get one hidden button per object. The same interface as the room before it (main.js): ready, show,
   hide, layout, setTexts, setNew, setLife, dispose.
   The tour (tour.js, TR) lives here: the finger guide that points at each object in turn with a whispered line; never in a station. */

const ICON = {
  menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><path d="M5 7.5h14M7 12h10M9 16.5h6"/></svg>',
  sound: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.5 9.5h3l4-3.5v12l-4-3.5h-3z"/><path class="on" d="M15 9.2a4 4 0 0 1 0 5.6M17.4 7a7.2 7.2 0 0 1 0 10"/><path class="off" d="M15.5 9.5l5 5M20.5 9.5l-5 5"/></svg>',
};
const NAME = (h) => (h.station ? "st_" + h.station : "obj_" + h.id);
const HOLD_MS = 520;
const SCENES = new Set(["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]);   // Medea's own scenes: the walk crossfades straight into them

export function createRoom2({ root, B, T, V, L, TR, life, conn, onPick, onMenu, sound, canTour = () => true, onWarm = () => {}, onCool = () => {}, onDown = () => {}, onPrep = () => {} }) {
  const el = B.el;
  const rv = el("div", "r2"); rv.id = "chRoom"; rv.hidden = true;
  root.querySelector(".ch-stage").after(rv);
  const lv = L.createLiving({ B, V, name: "room3", life, host: rv, conn, cover: true, idle: false });   // the wider room: room2/room3 + room3.json; its intro once, then the held still (no idle loop)
  const touch = el("div", "r2-touch"), name = el("div", "r2-name"), sr = el("div", "r2-sr");
  const ui = el("div", "r2-ui"), mute = el("button", "r2-ic"), menu = el("button", "r2-ic");
  mute.type = menu.type = "button"; mute.innerHTML = ICON.sound; menu.innerHTML = ICON.menu;
  ui.append(mute, menu); name.setAttribute("aria-hidden", "true");
  rv.append(touch, name, ui, sr);
  /* the corner icons: top right, under the insets. Where that covers a thing of the room (Telegram full screen's tall
     header brings them down over the raven), they go low, to the bare floor's right corner (above the home bar);
     if that is no better, they stay */
  const covers = (u) => !!lv.json && lv.json.hotspots.some((h) => { const a = lv.toScreen(h.x, h.y), b = lv.toScreen(h.x + h.w, h.y + h.h);
    return a.x < u.right && u.left < b.x && a.y < u.bottom && u.top < b.y; });
  function placeUi() {
    if (rv.hidden || !lv.json) return;
    ui.classList.remove("low"); if (!covers(ui.getBoundingClientRect())) return;
    ui.classList.add("low"); if (covers(ui.getBoundingClientRect())) ui.classList.remove("low");
  }
  addEventListener("resize", () => requestAnimationFrame(placeUi));
  lv.ready.then(() => requestAnimationFrame(placeUi));
  const hotRim = (id, on) => { const h = lv.json && lv.json.hotspots.find((x) => x.id === id); if (h) rim(h, on); };
  const tour = TR ? TR.createTour({ host: rv, B, T, lv, sound, glow: hotRim, life, openAt: (x, y) => { const p = lv.toArt(x, y), h = lv.hitAt(p.x, p.y); if (h) tap(h); }, canShow: () => canTour() && !busy && rv.classList.contains("on"), onTourEnd: () => pulseAll() }) : null;

  /* ── the creatures ── */
  let glintAt = -1e9;
  lv.ready.then((ok) => {
    if (!ok) return; const J = lv.json;
    lv.onDraw((c, t, { aw, ah, off, S, still }) => {
      const [bx, by] = off("plate");
      if (J.ball) { const k = .7 + .3 * Math.sin(t * 1.25) + .06 * Math.sin(t * 5.1), r = J.ball.r * aw * 2.2;   // the crystal ball's glow
        c.globalAlpha = (still ? .3 : .26 * k); c.drawImage(S.violet, J.ball.x * aw + bx - r, J.ball.y * ah + by - r, r * 2, r * 2); }
      if (J.moon) { const r = J.moon.r * aw * 3.4; c.globalAlpha = .18 + (still ? 0 : .05 * Math.sin(t * .3)); c.drawImage(S.cold, J.moon.x * aw - r, J.moon.y * ah - r, r * 2, r * 2); }
      stillLife(c, t, aw, ah, bx, by, S, still, lv.flames);
      const g = (performance.now() - glintAt) / 700;   // the cat's eyes catch the light
      if (g >= 0 && g < 1 && J.eyes) { const a = Math.sin(g * Math.PI);
        for (const e of J.eyes) { const r = Math.max(5, aw * .012) * (.6 + .6 * a); c.globalAlpha = .95 * a; c.drawImage(S.dot, e.x * aw + bx - r, e.y * ah + by - r, r * 2, r * 2); } }
    });
  });
  /* the held still's life (no video plays: the intro is over, or LITE / static never had one): a warm flickering core
     on each candle flame (its own smooth phase, never off: no blinking), a slow soft haze over the candle groups and the
     ball, a few embers rising off the biggest flames. Fades in over ~1.5 s after the intro hands over to its last frame.
     LITE: the 6 biggest flames, 4 embers; reduced motion / static: a calm steady glow, nothing moves */
  const core = (() => { const n = 64, cc = document.createElement("canvas"); cc.width = cc.height = n; const x = cc.getContext("2d"), gr = x.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
    gr.addColorStop(0, "rgba(255,226,170,.95)"); gr.addColorStop(.3, "rgba(255,170,80,.42)"); gr.addColorStop(1, "rgba(255,130,40,0)"); x.fillStyle = gr; x.fillRect(0, 0, n, n); return cc; })();
  const HAZE = [[.13, .5, .2], [.72, .44, .16], [.38, .48, .13]];   // x, y, radius (per width): the left candles, the right ones, the middle
  let fa = 0, lastT = 0, embers = [];
  function stillLife(c, t, aw, ah, bx, by, S, still, fl) {
    const dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t;
    fa += ((lv.video ? 0 : 1) - fa) * Math.min(1, dt * 1.6); if (fa < .01) return;
    const J = lv.json, lite = lv.life !== "full";
    for (const [i, [x, y, r]] of [...HAZE, ...(J.ball ? [[J.ball.x, J.ball.y + .02, .12]] : [])].entries()) {   // the haze: big, faint, slow
      const dx = still ? 0 : Math.sin(t * .05 + i * 2.1) * .012, dy = still ? 0 : Math.sin(t * .037 + i) * .008, R = r * aw * (still ? 1 : 1 + .06 * Math.sin(t * .11 + i));
      c.globalAlpha = fa * (i === 3 ? .035 : .045); c.drawImage(i === 3 ? S.violet : S.light, (x + dx) * aw + bx - R, (y + dy) * ah + by - R, R * 2, R * 2);
    }
    for (const f of fl) {   // the flames' cores: their pool's flicker (f.k, smooth), a little taller than wide
      const R = Math.max(4, f.s * ah * 2.4) * (.94 + .1 * f.k), a = still ? .24 : clamp(.24 + .8 * (f.k - 1), .14, .36);
      c.globalAlpha = fa * a; c.drawImage(core, f.x * aw + bx - R, f.y * ah + by - R * 1.5, R * 2, R * 2.6);
    }
    const n = still ? 0 : lite ? 4 : 9, src = fl.slice(0, 8);
    if (embers.length > n) embers.length = n;
    while (embers.length < n && src.length) { const f = src[Math.floor(Math.random() * src.length)];
      embers.push({ x: f.x + (Math.random() - .5) * .01, y: f.y - f.s * .5, T: 4 + Math.random() * 3.5, a: -Math.random() * 4, ph: Math.random() * 6.3, r: .7 + Math.random() * .7 }); }
    for (const e of embers) {   // rising, swaying, fading in and out (never a blink)
      e.a += dt; if (e.a < 0) continue; const p = e.a / e.T;
      if (p >= 1) { const f = src[Math.floor(Math.random() * src.length)]; Object.assign(e, { x: f.x + (Math.random() - .5) * .01, y: f.y - f.s * .5, a: 0, T: 4 + Math.random() * 3.5 }); continue; }
      const x = (e.x + Math.sin(t * .7 + e.ph) * .006 * p) * aw + bx, y = (e.y - .07 * p) * ah + by, r = e.r * aw / 380;
      c.globalAlpha = fa * .5 * Math.sin(Math.PI * p) ** 2; c.drawImage(S.dot, x - r * 2, y - r * 2, r * 4, r * 4);
    }
  }
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  let creatureT = 0, cawT = 0;
  function creatures(on) {
    clearTimeout(creatureT); clearTimeout(cawT); if (!on || lv.life === "static") return;
    const glint = () => { creatureT = setTimeout(() => { glintAt = performance.now(); glint(); }, 6000 + Math.random() * 9000); };
    const caw = () => { cawT = setTimeout(() => { if (Math.random() < .5) ravenCaw(); caw(); }, 45000 + Math.random() * 70000); };   // rare
    glint(); caw();
  }
  function ravenCaw() { if (sound) sound.play("raven", { gain: .55, pan: .4 }); }

  /* ── touch: a rim of light, a long press for the name, a tap ── */
  /* each station's glow colour (data driven: the object's role, from stations.js); k: the look */
  const LOOKS = {
    tarot: { k: "halo", p: ["ember", 4] },     // the round table: a warm candle halo, embers rising
    advisor: { k: "flame", p: ["ember", 3] },  // the black candle (Medea's counsellor): a dark flame, violet-gold, a few embers
    sphere: { k: "pulse", p: ["orbit", 3] },   // the crystal ball: a violet breath, tiny sparks orbiting
    gift: { k: "seam", p: ["mote", 3] },       // the chest: light leaking from the lid's seam, gold motes (the only gold)
    coffee: { k: "steam", p: ["wisp", 3] },    // the cup: thin amber steam
    dream: { k: "page", p: ["lift", 4] },      // the open book: silver-blue sparks lifting off the page
    moon: { k: "glass", p: ["dust", 3] },      // the moon window: a cool shimmer on the glass, moonbeam dust
    aura: { k: "iris", p: ["spark", 3] },      // the mirror: an iridescent violet-teal ripple
    horo: { k: "stars", p: ["star", 4] },      // the dome: star twinkles, a slow thin constellation line
    num: { k: "brass", p: ["glint", 3] },      // the armillary: thin brass ring glints, turning
    chart: { k: "ink", p: ["ink", 3] },        // the scroll: sepia-gold ink shimmer along its edge
  };
  const glows = new Map();   // a soft glow in the object's box, invisible at rest
  function makeHint(h) {
    const look = LOOKS[h.station] || { k: "plain" }, g = el("i", `r2-glow hk-${look.k}`); g.dataset.k = h.station || h.id;
    Object.assign(g.style, { left: h.x * 100 + "%", top: h.y * 100 + "%", width: h.w * 100 + "%", height: h.h * 100 + "%" });
    lv.groups.plate.append(g); glows.set(h.id, g); return g;
  }
  lv.ready.then((ok) => { if (ok) for (const h of lv.json.hotspots) if (h.station) makeHint(h); });
    function rim(h, on) {
    if (!h) return;
    const g = glows.get(h.id) || makeHint(h);
    g.classList.toggle("on", on);
  }
  let down = null, holdT = 0, nameT = 0, busy = false, last = null;
  function showName(h) {
    const { x, y } = lv.toScreen(h.x + h.w / 2, h.y), r = rv.getBoundingClientRect();
    name.textContent = T(NAME(h)); name.style.left = Math.max(70, Math.min(r.width - 70, x - r.left)) + "px";
    name.style.top = Math.max(r.top + lv.safeTop() + 70, y - r.top - 8) + "px";   // under the insets and the header
    name.classList.remove("on"); void name.offsetWidth; name.classList.add("on");
    clearTimeout(nameT); nameT = setTimeout(() => name.classList.remove("on"), 2200);
  }
  touch.addEventListener("pointerdown", (e) => {
    if (busy) return; const p = lv.toArt(e.clientX, e.clientY), h = lv.hitAt(p.x, p.y);
    down = { h, x: e.clientX, y: e.clientY, held: false }; if (!h) return;
    rim(h, true); try { touch.setPointerCapture(e.pointerId); } catch {}
    if (h.station) { onWarm(h.station); onDown(h.station); }   // the glow starts: the station's video starts downloading (cancelled if the tap is not completed), its own sound at once
    holdT = setTimeout(() => { if (down && down.h === h) { down.held = true; B.haptic.soft && B.haptic.soft(); showName(h); } }, HOLD_MS);
  });
  touch.addEventListener("pointermove", (e) => { if (down && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 12) { clearTimeout(holdT); rim(down.h, false); if (down.h.station) onCool(down.h.station); down = null; } });
  const up = (e, cancel) => {
    clearTimeout(holdT); const d = down; down = null; if (!d || !d.h) return;
    setTimeout(() => rim(d.h, false), d.held ? 900 : 260);
    if (!cancel && !d.held) tap(d.h); else if (d.h.station) onCool(d.h.station);
  };
  touch.addEventListener("pointerup", (e) => up(e, false)); touch.addEventListener("pointercancel", (e) => up(e, true));
  touch.addEventListener("contextmenu", (e) => e.preventDefault());

  function tap(h) {
    if (busy || !rv.classList.contains("on")) return;
    if (h.id === "cat") { B.haptic.soft && B.haptic.soft(); glintAt = performance.now(); if (sound) sound.play("purr", { gain: .8, pan: -.5 }); return; }
    if (h.id === "raven") { B.haptic.tap(); ravenCaw(); return; }
    pick(h);
  }
  /* an opening in flight (`going`); `gen` moves on when Back cancels it, so each step after an await checks it is still
     the current one and never hides the room behind a station that was closed meanwhile */
  let going = null, gen = 0;
  async function pick(h) {
    const g = ++gen; going = h;
    busy = true; last = h; onPrep(h.station); B.haptic.tap(); rim(h, true); if (sound) sound.play("whoosh"); if (tour) { tour.opened(h.station); tour.stop(); }
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 220));
    if (g !== gen) return;
    if (SCENES.has(h.station)) return into(h, g);
    await lv.dolly(h.x + h.w / 2, h.y + h.h / 2, 1);
    if (g !== gen) return;
    rim(h, false); onPick(h.station);
    rv.classList.add("out");
    setTimeout(() => { if (g !== gen) return; going = null; rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); busy = false; }, B.reduced ? 0 : 380);
  }
  /* Back during the opening: it is cancelled, the walk turns round from where it is (the room never went) */
  function abort() {
    const h = going; if (!h) return null; going = null; gen++; last = null;
    rim(h, false); rv.classList.remove("out"); if (sound && sound.setScene) sound.setScene("room");
    return h;
  }
  function walkOut(h) {
    const p = aim(h); busy = true;
    lv.dolly(p.x, p.y, -1, 1050, SCENES.has(h.station) ? 0 : 1).then(() => { if (!going) busy = false; });
  }

  /* the tarot table and the crystal ball: the walk never goes dark; over its second half Medea's scene (made while the
     room idled: main.js) crossfades in over the zoomed object, so nothing else is ever seen between the two. The room
     goes only once she is there (onPick's promise); if she cannot come, the camera walks back out */
  const aim = (h) => (h.station === "sphere" && lv.json.ball ? lv.json.ball : h.station === "moon" && lv.json.moon ? lv.json.moon   // the ball: into the glass itself; the window: into the moon
    : { x: h.x + h.w / 2, y: h.y + h.h / 2 });
  async function into(h, g) {
    const { x, y } = aim(h), walk = lv.dolly(x, y, 1, 1050, 0);
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 520));
    if (g !== gen) return;   // Back in the walk: before her scene was asked for
    const ok = await onPick(h.station); await walk;
    if (g !== gen) return;   // Back while her scene came: closed again, the room is back (show())
    rim(h, false);
    if (ok === false) { going = null; last = null; if (sound && sound.setScene) sound.setScene("room"); await lv.dolly(x, y, -1, 1050, 0); busy = false; return; }
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 720));   // her scene is fully opaque before the room goes (a slow frame must never show a gap between the two)
    if (g !== gen) return;
    going = null; rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); busy = false;
  }

  /* the hidden buttons (screen readers, keyboards, the scripts) */
  const buttons = new Map();
  lv.ready.then((ok) => { if (!ok) return;
    for (const h of lv.json.hotspots) { const b = el("button"); b.type = "button"; b.dataset.id = h.id; b.addEventListener("click", () => tap(h)); sr.append(b); buttons.set(h.id, b); }
    setTexts(); });
  function setTexts() {
    for (const [id, b] of buttons) { const h = lv.json.hotspots.find((x) => x.id === id); b.textContent = T(NAME(h)); }
    menu.setAttribute("aria-label", T("compass")); syncMute(); if (tour) tour.setTexts();
  }
  /* a faint pulse on the sound button until the audio runs (a muted profile has none) */
  const waiting = () => B.store.get("astro.sound") !== "off" && document.documentElement.dataset.audio !== "running";
  document.addEventListener("astro:audio", () => mute.classList.toggle("wait", waiting()));
  function syncMute() { const on = B.store.get("astro.sound") !== "off"; mute.classList.toggle("muted", !on); mute.classList.toggle("wait", waiting()); mute.setAttribute("aria-label", T(on ? "soundOff" : "soundOn")); mute.setAttribute("aria-pressed", String(!on)); }
  mute.addEventListener("click", () => { const on = B.store.get("astro.sound") === "off"; B.store.set("astro.sound", on ? "on" : "off"); B.haptic.tap(); syncMute();
    document.dispatchEvent(new CustomEvent("astro:sound", { detail: on })); });
  menu.addEventListener("click", () => { B.haptic.tap(); onMenu(); });

  /* the first visit: every object glows once, in turn, to show it is alive */
  function pulseAll(delay = 300) { if (lv.json) lv.json.hotspots.forEach((h, i) => setTimeout(() => { rim(h, true); setTimeout(() => rim(h, false), 650); }, delay + i * 140)); }
  function firstPulse() {   // with the tour still to come, the glow waits for its last word ("touch anything that glows")
    if (B.store.get("astro.r2Seen") || !lv.json) return; B.store.set("astro.r2Seen", "1");
    if (!(tour && !B.store.get("astro.ghTour"))) pulseAll(900);
  }

  return {
    el: rv, ready: lv.ready, setTexts, layout: () => lv.layout(), living: lv,
    get visible() { return !rv.hidden; },
    get opening() { return !!going; },   // a tap's walk in, her scene not yet over the room (main.js: Back cancels it)
    get busy() { return busy; },   // a walk in or out: taps wait
    /* instant: at once, no fade in (under a scene that fades out over it: nothing behind the room is ever seen).
       During an opening (Back): the opening is cancelled and the camera walks back out from where it is */
    show({ instant } = {}) {
      const was = abort();
      if (!rv.hidden) { if (was) walkOut(was); return; }
      rv.hidden = false; lv.show(); placeUi(); syncMute(); creatures(true); if (tour) lv.ready.then(() => { if (!rv.hidden) tour.start(); });
      if (instant) { rv.style.transition = "none"; rv.classList.add("on"); void rv.offsetWidth; rv.style.transition = ""; }
      else requestAnimationFrame(() => rv.classList.add("on"));
      const h = was || last;
      if (h) { last = null; walkOut(h); }
      else lv.ready.then(firstPulse);
    },
    hide() { rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); if (tour) tour.stop(); },
    get tour() { return tour; },
    replayTour() { if (tour) { tour.replay(); return true; } return false; },
    setNew() {},   // no badges on the painting: what is new today glows when the room is first touched
    setLife(level) { lv.setLife(level); if (tour) tour.setLife(level); },
    tap(id) { const h = lv.json && lv.json.hotspots.find((x) => x.id === id); if (h) tap(h); },   // scripts and tests
    dispose() { creatures(false); if (tour) tour.dispose(); lv.dispose(); rv.remove(); },
  };
}

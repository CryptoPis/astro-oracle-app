/* The Room (v2), the start screen: inside the witch's tower room. The painting lives (living.js): an AI-animated,
   seamless video loop (room2/room3/room3.webm|mp4 over its first frame, the poster) that shifts gently with the phone's
   tilt, its candles' light flickering. LITE, Data Saver, reduced motion or a refused autoplay: the poster alone. No
   labels, no buttons on the painting: only a small menu and a sound icon in a corner.
   - touching an object lights a soft rim round it (its json shape: an ellipse or a polygon in its box); on the very
     first visit every object glows once, in turn;
   - a long press shows its name (HTML in the person's language, fading in like smoke);
   - a tap: the object glows, the camera walks into it (the dolly), then its station opens (onPick; the tarot table
     opens the tarot ritual, the crystal ball Medea's ball). The way back walks out again (show() after a pick);
   - the cat: a tap, its eyes catch the light and it purrs. The raven, rarely, caws; a tap: it caws.
   Screen readers get one hidden button per object. The same interface as the room before it (main.js): ready, show,
   hide, layout, setTexts, setNew, setLife, dispose.
   The tour (tour.js, TR) lives here: Medea's first-visit bubbles with a small wisp of light at each object; never in a station. */

const ICON = {
  menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><path d="M5 7.5h14M7 12h10M9 16.5h6"/></svg>',
  sound: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.5 9.5h3l4-3.5v12l-4-3.5h-3z"/><path class="on" d="M15 9.2a4 4 0 0 1 0 5.6M17.4 7a7.2 7.2 0 0 1 0 10"/><path class="off" d="M15.5 9.5l5 5M20.5 9.5l-5 5"/></svg>',
};
const NAME = (h) => (h.station ? "st_" + h.station : "obj_" + h.id);
const SVG = "http://www.w3.org/2000/svg";
const HOLD_MS = 520;
const SCENES = new Set(["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]);   // Medea's own scenes: the walk crossfades straight into them

export function createRoom2({ root, B, T, V, L, TR, life, conn, onPick, onMenu, sound, canTour = () => true, onWarm = () => {}, onCool = () => {}, onDown = () => {} }) {
  const el = B.el;
  const rv = el("div", "r2"); rv.id = "chRoom"; rv.hidden = true;
  root.querySelector(".ch-stage").after(rv);
  const lv = L.createLiving({ B, V, name: "room3", life, host: rv, conn });   // the wider room: room2/room3 + room3.json
  const touch = el("div", "r2-touch"), name = el("div", "r2-name"), sr = el("div", "r2-sr");
  const ui = el("div", "r2-ui"), mute = el("button", "r2-ic"), menu = el("button", "r2-ic");
  mute.type = menu.type = "button"; mute.innerHTML = ICON.sound; menu.innerHTML = ICON.menu;
  ui.append(mute, menu); name.setAttribute("aria-hidden", "true");
  rv.append(touch, name, ui, sr);
  const hotRim = (id, on) => { const h = lv.json && lv.json.hotspots.find((x) => x.id === id); if (h) rim(h, on); };
  const tour = TR ? TR.createTour({ host: rv, B, T, lv, sound, glow: hotRim, life, canShow: () => canTour() && !busy && rv.classList.contains("on"), onTourEnd: () => pulseAll() }) : null;

  /* ── the creatures ── */
  let glintAt = -1e9;
  lv.ready.then((ok) => {
    if (!ok) return; const J = lv.json;
    lv.onDraw((c, t, { aw, ah, off, S, still }) => {
      const [bx, by] = off("plate");
      if (J.ball) { const k = .7 + .3 * Math.sin(t * 1.25) + .06 * Math.sin(t * 5.1), r = J.ball.r * aw * 2.2;   // the crystal ball's glow
        c.globalAlpha = (still ? .3 : .26 * k); c.drawImage(S.violet, J.ball.x * aw + bx - r, J.ball.y * ah + by - r, r * 2, r * 2); }
      if (J.moon) { const r = J.moon.r * aw * 3.4; c.globalAlpha = .18 + (still ? 0 : .05 * Math.sin(t * .3)); c.drawImage(S.cold, J.moon.x * aw - r, J.moon.y * ah - r, r * 2, r * 2); }
      const g = (performance.now() - glintAt) / 700;   // the cat's eyes catch the light
      if (g >= 0 && g < 1 && J.eyes) { const a = Math.sin(g * Math.PI);
        for (const e of J.eyes) { const r = Math.max(5, aw * .012) * (.6 + .6 * a); c.globalAlpha = .95 * a; c.drawImage(S.dot, e.x * aw + bx - r, e.y * ah + by - r, r * 2, r * 2); } }
    });
  });
  let creatureT = 0, cawT = 0;
  function creatures(on) {
    clearTimeout(creatureT); clearTimeout(cawT); if (!on || lv.life === "static") return;
    const glint = () => { creatureT = setTimeout(() => { glintAt = performance.now(); glint(); }, 6000 + Math.random() * 9000); };
    const caw = () => { cawT = setTimeout(() => { if (Math.random() < .5) ravenCaw(); caw(); }, 45000 + Math.random() * 70000); };   // rare
    glint(); caw();
  }
  function ravenCaw() { if (sound) sound.play("raven", { gain: .55, pan: .4 }); }

  /* ── touch: a rim of light, a long press for the name, a tap ── */
  /* each station's own magic (data driven: the object's role, from stations.js): a thin cue that follows the object's outline
     (its json shape: an ellipse or a polygon in its box; never a fill), at most .3 opaque at rest and full on a finger or the
     tour, with 2-4 small particles. CSS transform and opacity only (chamber.css, "station hints"); LITE: one soft pulse, no
     particles; reduced motion: a still soft glow. k: the look, p: [the particle kind, how many] */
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
  const seed = (id) => [...id].reduce((a, c) => a + c.charCodeAt(0), 0);
  const glows = new Map();   // a hint in the object's shape
  function makeHint(h) {
    const look = LOOKS[h.station] || { k: "plain", p: null }, g = el("i", `r2-glow hk-${look.k}`); g.dataset.k = h.station || h.id;
    Object.assign(g.style, { left: h.x * 100 + "%", top: h.y * 100 + "%", width: h.w * 100 + "%", height: h.h * 100 + "%" });
    const svg = document.createElementNS(SVG, "svg"); svg.setAttribute("viewBox", "0 0 100 100"); svg.setAttribute("preserveAspectRatio", "none");
    const poly = Array.isArray(h.shape), shape = (cls) => {
      const s = document.createElementNS(SVG, poly ? "polygon" : "ellipse"); s.setAttribute("class", cls);
      if (poly) s.setAttribute("points", h.shape.map(([x, y]) => `${(4 + x * 92).toFixed(1)},${(4 + y * 92).toFixed(1)}`).join(" "));
      else { s.setAttribute("cx", "50"); s.setAttribute("cy", "50"); s.setAttribute("rx", "46"); s.setAttribute("ry", "46"); }
      s.setAttribute("vector-effect", "non-scaling-stroke"); return s;
    };
    svg.append(shape("hk-edge"));
    if (look.k === "iris") svg.append(shape("hk-edge hk-b"), shape("hk-ring"));   // the second colour, and a ripple going out
    if (look.k === "stars") { const l = document.createElementNS(SVG, "polyline"); l.setAttribute("class", "hk-line"); l.setAttribute("points", "16,64 34,38 52,50 70,22 86,34"); l.setAttribute("vector-effect", "non-scaling-stroke"); svg.append(l); }
    g.append(svg);
    if (look.p) { const [kind, n] = look.p, sd = seed(h.id + (h.station || ""));
      for (let i = 0; i < n; i++) { const p = el("b", `pt ${kind}`);
        p.style.cssText = `--x:${14 + (i * 37 + sd * 13) % 70}%;--y:${22 + (i * 29 + sd * 7) % 56}%;--d:${(-(i * 1.3 + sd % 3)).toFixed(1)}s;--t:${(3.6 + ((i + sd) % 4) * .6).toFixed(1)}s;--a:${(i * 360 / n).toFixed(0)}deg`;
        g.append(p); } }
    lv.groups.plate.append(g); glows.set(h.id, g); return g;
  }
  lv.ready.then((ok) => { if (ok) for (const h of lv.json.hotspots) if (h.station) makeHint(h); });
  document.addEventListener("visibilitychange", () => rv.classList.toggle("still", document.hidden));   // the cues rest while the app is hidden
  function rim(h, on) {
    if (!h) return;
    const g = glows.get(h.id) || makeHint(h);
    g.classList.toggle("on", on);
  }
  let down = null, holdT = 0, nameT = 0, busy = false, last = null;
  function showName(h) {
    const { x, y } = lv.toScreen(h.x + h.w / 2, h.y), r = rv.getBoundingClientRect();
    name.textContent = T(NAME(h)); name.style.left = Math.max(70, Math.min(r.width - 70, x - r.left)) + "px";
    name.style.top = Math.max(r.top + 70, y - r.top - 8) + "px";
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
  async function pick(h) {
    busy = true; last = h; B.haptic.tap(); rim(h, true); if (sound) sound.play("whoosh"); if (tour) tour.stop();
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 220));
    if (SCENES.has(h.station)) return into(h);
    await lv.dolly(h.x + h.w / 2, h.y + h.h / 2, 1);
    rim(h, false); onPick(h.station);
    rv.classList.add("out");
    setTimeout(() => { rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); busy = false; }, B.reduced ? 0 : 380);
  }

  /* the tarot table and the crystal ball: the walk never goes dark; over its second half Medea's scene (made while the
     room idled: main.js) crossfades in over the zoomed object, so nothing else is ever seen between the two. The room
     goes only once she is there (onPick's promise); if she cannot come, the camera walks back out */
  const aim = (h) => (h.station === "sphere" && lv.json.ball ? lv.json.ball : h.station === "moon" && lv.json.moon ? lv.json.moon   // the ball: into the glass itself; the window: into the moon
    : { x: h.x + h.w / 2, y: h.y + h.h / 2 });
  async function into(h) {
    const { x, y } = aim(h), walk = lv.dolly(x, y, 1, 1050, 0);
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 520));
    const ok = await onPick(h.station); await walk; rim(h, false);
    if (ok === false) { last = null; if (sound && sound.setScene) sound.setScene("room"); await lv.dolly(x, y, -1, 1050, 0); busy = false; return; }
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 720));   // her scene is fully opaque before the room goes (a slow frame must never show a gap between the two)
    rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); busy = false;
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
    /* instant: at once, no fade in (under a scene that fades out over it: nothing behind the room is ever seen) */
    show({ instant } = {}) {
      if (!rv.hidden) return; rv.hidden = false; lv.show(); syncMute(); creatures(true); if (tour) lv.ready.then(() => { if (!rv.hidden) tour.start(); });
      if (instant) { rv.style.transition = "none"; rv.classList.add("on"); void rv.offsetWidth; rv.style.transition = ""; }
      else requestAnimationFrame(() => rv.classList.add("on"));
      if (last) { const h = last, p = aim(h); last = null; busy = true; lv.dolly(p.x, p.y, -1, 1050, SCENES.has(h.station) ? 0 : 1).then(() => { busy = false; }); }
      else lv.ready.then(firstPulse);
    },
    hide() { rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); if (tour) tour.stop(); },
    get tour() { return tour; },
    setNew() {},   // no badges on the painting: what is new today glows when the room is first touched
    setLife(level) { lv.setLife(level); if (tour) tour.setLife(level); },
    tap(id) { const h = lv.json && lv.json.hotspots.find((x) => x.id === id); if (h) tap(h); },   // scripts and tests
    dispose() { creatures(false); if (tour) tour.dispose(); lv.dispose(); rv.remove(); },
  };
}

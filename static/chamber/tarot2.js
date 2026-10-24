/* The tarot ritual (Room v2): across the table sits Medea, the hostess, veiled, a raven on the shelf behind her. The
   scene lives (living.js): an AI-animated seamless video loop (room2/tarot/tarot.webm|mp4 over its first frame, the
   poster; LITE, Data Saver, reduced motion or a refused autoplay: the poster alone), fitted to the screen's width like
   the room. Its candlelight is real: no light drawn over it. She speaks in short lines that rise like smoke (i18n, no
   text boxes) in the dark window at her side (tarot.json `say`), never over her face.
   Everything happens on the velvet, in perspective (a CSS 3D plane matched to the video's table: tarot.json `table`):
     choose  "One card, or three?": on the velvet, left of the deck one face-down card, right of it three slightly
             fanned; a faint gold glow passes once over each; tap one (a long press names it)
     ask     (three cards) an optional question on a small parchment that slides out
     hold    press and hold the deck: the cards riffle, the shuffle sounds while held, the phone ticks
     cut     swipe the deck into three piles (a tap cuts too), then tap one
     fan     the cards spread in a fan; tap or drag up one card (or three): they slide to their places
     wait    the server draws (POST /api/tarot/draw, the same call and the same daily-card rule as before)
     flip    tap each card: it turns over and rises, a breath of light; tap a turned card: it lifts toward you, its name
             under it (HTML: the new deck's images carry no text), again: back
     read    all turned: a touch on a turned card unrolls her reading (by itself after 9 s)
   The cards lie still: nothing floats or breathes (the scene's camera stays put too: living.js `camera: false`); a card
   moves only under a finger, lifted a little over a soft shadow. Faces: the new deck (static/img/tarot2/, deck.json,
   scripts/tarot_deck_assets.py) where it has the card, else the old face aged (dark antique: muted, sepia-gold, a
   vignette, a worn-gold frame, paper grain). The back, on every card (the choices, the deck, the fan, the
   drawn cards before they turn): the new deck's back.webp, else the app's ornate back.
     read    her reading unrolls on an aged parchment scroll from the bottom; a reward glints softly
   Back: the scroll closes first, then the scene (main.js walks back into the room).
   The way: during the first 3 rituals a ghost hand (gold line art, a soft glow) shows each step's gesture on its object,
   2-3 words under it; after that only when a step is left untouched for 5 s; any touch hides it at once. Five small
   moons at the top (new to full) fill as the steps are done: question, shuffle, cut, draw, reveal (a long press names
   one). Her lines are whispers: short phrases, one line at a time, two at most. */

const ICON = {
  back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.5 5.5L8 12l6.5 6.5"/></svg>',
  quill: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" aria-hidden="true"><path d="M19.5 4.5c-6 1-10 5.5-11.5 12l-1.5 3M8 16.5c3.5-.5 6.5-3 8-6.5"/></svg>',
};
const N = 22, HOLD_NEED = 1500, PILES = [.32, .5, .68], SLOT_V = .8;
let PLANE = { front: .875, tilt: 80, h: .857, w: 1.5, persp: 3, oy: .4 }, DECK = { u: .5, v: .45 };   // tarot.json's, once read

export function createTarot2({ root, B, T, V, L, life, conn, sound, onClose }) {
  const el = B.el, play = (n, o) => sound && sound.play(n, o);
  const t2 = el("div", "t2"); t2.id = "chTarot"; t2.hidden = true; t2.setAttribute("role", "dialog"); t2.setAttribute("aria-modal", "true");
  root.append(t2);
  const lv = L.createLiving({ B, V, name: "tarot", life, host: t2, conn, camera: false });   // no veils: the video lives; no drift: the cards lie still on its table
  const touch = el("div", "t2-touch"), stage = el("div", "t2-stage"), persp = el("div", "t2-persp"), plane = el("div", "t2-plane");
  const say = el("p", "t2-say"), back = el("button", "t2-back"), scroll = el("section", "t2-scroll"), parch = el("div", "t2-ask");
  back.type = "button"; back.innerHTML = ICON.back; say.setAttribute("aria-live", "polite");
  persp.append(plane); stage.append(persp); t2.append(touch, stage, say, parch, scroll, back);

  /* ── the table's things: the two choices (face-down cards), 22 cards (one deck, piles, fan and slots by turns), a ring for the hold ── */
  const backImgs = [];   // every back is the deck's own image: the new deck's (deck.json), else the app's ornate back
  const backNode = () => { const b = el("span", "t2-bk"), i = el("img"); i.alt = ""; i.draggable = false; i.decoding = "async"; b.append(i); backImgs.push(i); return b; };
  const tip = el("p", "t2-tip"); tip.setAttribute("aria-hidden", "true"); t2.append(tip);
  let tipT = 0;
  function showTip(node, text, below) {   // a name in HTML by a thing on the table, in the screen's plane
    clearTimeout(tipT); tip.textContent = text; const r = node.getBoundingClientRect(), H = t2.clientHeight;
    const y = below && r.bottom + 44 < H ? r.bottom + 8 : Math.max(8, r.top - 40);
    Object.assign(tip.style, { left: r.left + r.width / 2 + "px", top: y + "px" }); tip.classList.add("on");
  }
  function hideTip(ms = 0) { clearTimeout(tipT); tipT = setTimeout(() => tip.classList.remove("on"), ms); }
  let press = null;
  const choices = ["daily", "three"].map((v) => {
    const b = el("button", "t2-choice"); b.type = "button"; b.dataset.v = v;
    for (let k = 0; k < (v === "three" ? 3 : 1); k++) { const m = el("span", "t2-cb"); m.style.setProperty("--k", v === "three" ? k - 1 : 0); m.append(backNode()); b.append(m); }
    b.addEventListener("pointerdown", () => { clearTimeout(press && press.t);   // a long press names it; a tap chooses
      press = { b, long: false, t: setTimeout(() => { press.long = true; B.haptic.tap(); showTip(b, T(v === "three" ? "t2_three" : "t2_one")); }, 480) }; });
    const up = () => { if (press && press.b === b) { clearTimeout(press.t); if (press.long) hideTip(1400); } };
    b.addEventListener("pointerup", up); b.addEventListener("pointercancel", up); b.addEventListener("pointerleave", up);
    b.addEventListener("click", () => { const long = press && press.b === b && press.long; press = null; if (!long) choose(v); });
    b.addEventListener("contextmenu", (e) => e.preventDefault());
    plane.append(b); return b;
  });
  const ring = el("i", "t2-ring"); ring.innerHTML = '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46"/></svg>'; plane.append(ring);
  const cards = Array.from({ length: N }, (_, i) => {
    const c = el("button", "t2-card"); c.type = "button"; c.tabIndex = -1; c.dataset.i = i;
    const cin = el("span", "t2-cin"), face = el("span", "t2-face"), fi = el("img");
    fi.draggable = false; fi.alt = ""; face.append(fi); cin.append(backNode(), face); c.append(cin); plane.append(c);
    cin.style.setProperty("--d", (i % 2 ? 1 : -1) * (.6 + (i % 5) * .1)); cin.style.animationDelay = `${-(i % 6) * 47}ms`;
    return { el: c, cin, face, img: fi, i, pile: 1, slot: -1, flipped: false, card: null };
  });
  const deckZone = el("button", "t2-deck"); deckZone.type = "button"; plane.append(deckZone);   // the deck's own touch area (hold, swipe)
  const pileZones = PILES.map((u, k) => { const b = el("button", "t2-pile"); b.type = "button"; b.dataset.k = k; b.style.setProperty("--u", u); b.addEventListener("click", () => takePile(k)); plane.append(b); return b; });
  Promise.resolve(B.DECK2).then((d) => { const src = (d && d.back) || B.BACK_IMG; B.preload && B.preload([src]); backImgs.forEach((i) => { i.src = src; }); });
  const qIn = el("textarea", "t2-q"); qIn.maxLength = 300; qIn.rows = 3; const quill = el("span", "t2-quill"); quill.innerHTML = ICON.quill; parch.append(quill, qIn);
  qIn.addEventListener("input", () => { hideHint(); hintLater(5000); }); qIn.addEventListener("blur", () => hintLater());

  /* ── the plane's size follows the painting's box ── */
  let PW = 400, PH = 300, CW = 70, CH = 104;
  function place() {
    const b = lv.box; if (!b.aw) return;
    Object.assign(stage.style, { left: b.ax + "px", top: b.ay + "px", width: b.aw + "px", height: b.ah + "px" });
    persp.style.perspective = b.aw * PLANE.persp + "px"; persp.style.perspectiveOrigin = `50% ${PLANE.oy * 100}%`;
    PW = b.aw * PLANE.w; PH = b.ah * PLANE.h; CW = b.aw * .26; CH = CW * 1.47;   // the near edge on the velvet's front edge
    Object.assign(plane.style, { width: PW + "px", height: PH + "px", left: (b.aw - PW) / 2 + "px", bottom: b.ah * (1 - PLANE.front) + "px", transform: `rotateX(${PLANE.tilt}deg)` });
    for (const [k, v] of [["--cw", CW], ["--ch", CH], ["--pw", PW], ["--ph", PH], ["--tilt", PLANE.tilt]]) t2.style.setProperty(k, k === "--tilt" ? v + "deg" : v + "px");
    t2.style.setProperty("--dv", DECK.v);
    const W = t2.clientWidth, z = (lv.json && lv.json.say) || { x: .05, y: .06, w: .36 };   // her lines: never over her face
    Object.assign(say.style, { left: Math.max(16, b.ax + b.aw * z.x) + "px", top: Math.max(b.ay + b.ah * z.y, 64) + "px", width: Math.min(W - 32, b.aw * z.w) + "px" });
    layoutCards(true);
  }
  addEventListener("resize", () => { if (!t2.hidden) requestAnimationFrame(place); });

  /* a card's place on the plane: u across (0..1 of the plane), v from the far edge (0) to the near (1), r turned (deg), z lifted (px) */
  function put(c, u, v, r = 0, z = 0, instant) {
    c.el.style.transition = instant ? "none" : "";
    c.el.style.transform = `translate3d(${(u * PW - CW / 2).toFixed(1)}px, ${(v * PH - CH / 2).toFixed(1)}px, ${z.toFixed(1)}px) rotateZ(${r.toFixed(1)}deg)`;
  }
  let state = "off", spread = "daily", order = cards.slice(), picked = [], reading = null, gen = 0, held = 0, pileTop = 1;
  const need = () => (spread === "three" ? 3 : 1);
  const slotU = (k) => (need() === 3 ? [.3, .5, .7][k] : .5);
  function layoutCards(instant) {
    order.forEach((c, k) => {
      if (c.slot >= 0) return put(c, slotU(c.slot), SLOT_V, 0, 2, instant);
      if (state === "piles") return put(c, PILES[c.pile], DECK.v, (c.pile - 1) * 3, k * .35, instant);
      if (state === "fan") { const free = order.filter((x) => x.slot < 0), j = free.indexOf(c), n = free.length, a = n > 1 ? j / (n - 1) * 2 - 1 : 0;
        return put(c, .5 + a * .27, .42 + a * a * .1, a * 24, j * .2, instant); }
      if (state === "wait" || state === "flip" || state === "read") return put(c, .5, .14, 0, k * .3, instant);   // the rest of the deck, far
      put(c, DECK.u, DECK.v - k * .0012, (k % 3 - 1) * .6, k * .5, instant);   // the deck: its edges show its thickness
    });
    choices.forEach((b, k) => { b.style.transform = `translate3d(${(DECK.u + (k ? .235 : -.215)) * PW - CW / 2}px, ${DECK.v * PH - CH / 2}px, 1px)`; });   // one at the deck's left, three at its right
    ring.style.transform = `translate3d(${DECK.u * PW}px, ${DECK.v * PH}px, 1px)`;
    deckZone.style.transform = `translate3d(${DECK.u * PW - CW * 1.3}px, ${DECK.v * PH - CH * .8}px, 12px)`;
    deckZone.style.width = CW * 2.6 + "px"; deckZone.style.height = CH * 1.6 + "px";
  }

  /* ── her voice: a whisper. Short phrases (the text's "|"), one line at a time, each from a blur into focus; two lines
     at most (the older fades before a third); a new word from her clears the old first; she falls silent after a while ── */
  let sayT = [], sayGen = 0;
  function speak(key, vars) {
    const lines = T(key, vars).split("|").map((x) => x.trim()).filter(Boolean), g = ++sayGen, old = [...say.children];
    sayT.forEach(clearTimeout); sayT = []; old.forEach((n) => n.classList.add("off"));
    const at = (ms, f) => sayT.push(setTimeout(() => { if (g === sayGen) f(); }, ms));
    let t = old.length ? 520 : 0;
    at(t, () => old.forEach((n) => n.remove()));
    lines.forEach((text, i) => {
      if (i >= 2) { at(t, () => { const n = say.querySelector(".t2-line:not(.off)"); if (n) n.classList.add("off"); }); t += 560; }
      at(t, () => say.append(el("span", "t2-line", text))); t += 1500;
    });
    at(t + 4200, () => [...say.children].forEach((n) => n.classList.add("off")));
  }
  function setState(s) { state = s; t2.dataset.state = s; layoutCards(); moonsTo(s); hideHint(); hintLater(); }

  /* ── the moons: the ritual's five steps, new moon to full, filled as each is done ── */
  const STEPS = ["ask", "hold", "cut", "draw", "flip"], DONE = { choose: 0, ask: 0, hold: 1, cut: 2, piles: 2, deck2: 2, fan: 3, wait: 4, flip: 4, read: 5 };
  const moons = el("div", "t2-moons"); moons.setAttribute("aria-hidden", "true"); t2.append(moons);
  STEPS.forEach((k, i) => {   // the lit part of phase i/4: the right limb, back along the terminator (a crescent bulges out, a gibbous in)
    const f = i / 4, rx = (9 * Math.abs(1 - 2 * f)).toFixed(2), m = el("i", "t2-moon"); m.dataset.k = k;
    const lit = f === 1 ? '<circle class="l" cx="12" cy="12" r="9"/>' : f ? `<path class="l" d="M12 3A9 9 0 0 1 12 21A${rx} 9 0 0 ${f < .5 ? 0 : 1} 12 3Z"/>` : "";
    m.innerHTML = `<svg viewBox="0 0 24 24"><circle class="o" cx="12" cy="12" r="9"/>${lit}</svg>`; moons.append(m);
  });
  function moonsTo(s) { const n = DONE[s] || 0; [...moons.children].forEach((m, i) => m.classList.toggle("done", i < n)); }
  let moonT = 0;
  moons.addEventListener("pointerdown", (e) => { const m = e.target.closest(".t2-moon"); if (!m) return; clearTimeout(moonT);
    moonT = setTimeout(() => { B.haptic.tap(); showTip(m, T("t2_s_" + m.dataset.k), true); }, 480); });
  for (const ev of ["pointerup", "pointercancel", "pointerleave"]) moons.addEventListener(ev, () => { clearTimeout(moonT); hideTip(1400); });
  moons.addEventListener("contextmenu", (e) => e.preventDefault());

  /* ── the ghost hand: it shows the step's gesture on its object (a tap, a press held while a ring fills, a swipe, a pull),
     its words under it; three rounds, then it rests. The first 3 rituals: at each step; then only after 5 s untouched ── */
  const RITUALS = "astro.t2Rituals", teaching = () => (+B.store.get(RITUALS) || 0) < 3;
  const hint = el("div", "t2-hint"), hand = el("i", "t2-hand"), hcap = el("p", "t2-hcap"); hint.setAttribute("aria-hidden", "true");
  hand.innerHTML = '<b class="t2-hdot"></b><svg class="t2-hring" viewBox="0 0 100 100"><circle cx="50" cy="50" r="44"/></svg>'
    + '<svg class="t2-hsvg" viewBox="0 0 64 80"><path d="M16 44V11a6 6 0 0 1 12 0v21c0-3 2.4-5 5-5s5 2 5 5v2c0-3 2.4-5 5-5s5 2 5 5v3c0-2.6 2.1-4.5 4.5-4.5S57 34.4 57 37v15c0 10.5-7.5 19-18.5 19h-5c-6.5 0-10.5-2.5-14.5-8L5.5 49c-1.9-2.7-1.3-6.2 1.3-7.7s6-.8 7.8 1.7z"/><path class="t2-hk" d="M28 32v6M38 34v5M48 37v4"/></svg>';
  hint.append(hand, hcap); t2.append(hint);
  const HINT = {   // per step: the gesture, the object(s) it is shown on in turn, the words
    choose: () => ({ g: "tap", at: [choices[0], choices[1]], k: "t2_h_choose" }),
    ask: () => ({ g: "tap", at: [parch, deckZone], k: "t2_h_ask" }),   // write, or skip: touch the deck
    hold: () => ({ g: "hold", at: [deckZone], k: "t2_h_hold" }),
    cut: () => ({ g: "swipe", at: [deckZone], k: "t2_h_swipe" }),
    piles: () => ({ g: "tap", at: [pileZones[1]], k: "t2_h_pile" }),
    fan: () => { const free = order.filter((c) => c.slot < 0), n = need() - picked.length;
      return n > 0 && free.length && { g: "pull", at: [free[free.length >> 1].el], k: n === 1 ? "t2_h_draw1" : "t2_h_drawN", v: { n }, fy: .3 }; },
    flip: () => { const c = picked.find((x) => !x.flipped); return c && { g: "tap", at: [c.el], k: "t2_h_flip" }; },
    read: () => { const c = picked.find((x) => x.flipped); return c && !scroll.classList.contains("on") && { g: "tap", at: [c.el], k: "t2_h_read" }; },
  };
  let hintT = 0, hintOn = null, finger = false;
  function hintLater(ms) {
    clearTimeout(hintT); if (t2.hidden || !HINT[state]) return;
    hintT = setTimeout(showHint, ms != null ? ms : teaching() ? 1500 : 5000);
  }
  function showHint() {
    const h = !t2.hidden && HINT[state] && HINT[state]();
    if (!h || finger || document.activeElement === qIn || scroll.classList.contains("on")) return;
    hintOn = { ...h, n: 0 }; hcap.textContent = T(h.k, h.v); hint.classList.add("on"); demo();
  }
  function demo() {   // one gesture on the next object; on its end, the next; after three rounds the hand rests
    const h = hintOn; if (!h) return;
    if (h.n >= h.at.length * 3) { hideHint(); return hintLater(5000); }
    const node = h.at[h.n++ % h.at.length], r = node.getBoundingClientRect(), R = t2.getBoundingClientRect();
    const x = r.left + r.width / 2 - R.left, y = r.top + r.height * (h.fy || .5) - R.top, cy = y + 66 > R.height - 26 ? r.top - R.top - 30 : y + 66;   // no room under it: over the object
    Object.assign(hand.style, { left: x + "px", top: y + "px" }); Object.assign(hcap.style, { left: x + "px", top: cy + "px" });
    hand.className = "t2-hand"; void hand.offsetWidth; hand.className = "t2-hand g-" + h.g;
  }
  hand.addEventListener("animationend", (e) => { if (e.target === hand) demo(); });
  function hideHint() { clearTimeout(hintT); hintOn = null; hint.classList.remove("on"); hand.className = "t2-hand"; }
  /* any touch: the hand goes at once; it may come back once the finger has left and the step still waits */
  t2.addEventListener("pointerdown", () => { finger = true; hideHint(); }, true);
  for (const ev of ["pointerup", "pointercancel"]) t2.addEventListener(ev, () => { finger = false; hintLater(teaching() ? 3000 : 5000); }, true);
  t2.addEventListener("keydown", () => { hideHint(); hintLater(5000); }, true);

  /* ── a) choose ── */
  function choose(v) {
    if (state !== "choose") return; spread = v; B.S.spread = v; B.haptic.tap(); play("pick"); hideTip();
    choices.forEach((b) => b.classList.toggle("chosen", b.dataset.v === v));
    if (v === "three") { setState("ask"); parch.classList.add("on"); speak("t2_ask"); }
    else { setState("hold"); speak("t2_hold"); }
  }
  /* ── c) hold the deck: shuffle while held ── */
  let holdAt = 0, holdSnd = null, tickT = 0, dz = null;
  function holdStart(e) {
    if (state === "ask") { if (document.activeElement === qIn) qIn.blur(); parch.classList.remove("on"); setState("hold"); }   // the keyboard goes when the deck is taken
    if (state !== "hold") return;
    holdAt = performance.now(); t2.classList.add("riffle"); holdSnd = sound ? sound.hold("shuffle") : null;
    const tick = () => { try { B.tg.HapticFeedback.selectionChanged(); } catch {} ring.style.setProperty("--p", Math.min(1, (held + performance.now() - holdAt) / HOLD_NEED));
      if (held + performance.now() - holdAt >= HOLD_NEED) return holdEnd(true); tickT = setTimeout(tick, 110); };
    tick();
  }
  function holdEnd(done) {
    if (!holdAt) return; clearTimeout(tickT); held += performance.now() - holdAt; holdAt = 0; t2.classList.remove("riffle");
    if (holdSnd) { holdSnd.stop(); holdSnd = null; }
    if (held >= HOLD_NEED || done) { held = 0; ring.style.setProperty("--p", 0); B.haptic.flip(); play("pick"); setState("cut"); speak("t2_cut"); }
    else speak("t2_holdMore");
  }
  /* ── d) cut: a swipe (or a tap) splits the deck in three; a tap on a pile takes it ── */
  function cut() {
    if (state !== "cut") return; B.haptic.tap(); play("shuffle");
    order.forEach((c, k) => { c.pile = k % 3; }); setState("piles"); speak("t2_pile");
  }
  function takePile(k) {
    if (state !== "piles") return; B.haptic.tap(); play("pick");
    order = [...order.filter((c) => c.pile !== k), ...order.filter((c) => c.pile === k)];   // the chosen pile goes on top
    order.forEach((c) => { c.pile = 1; }); setState("deck2");
    setTimeout(() => { if (state !== "deck2") return; setState("fan"); play("whoosh"); speak(need() === 3 ? "t2_pick3" : "t2_pick1"); }, 520);
  }
  deckZone.addEventListener("pointerdown", (e) => { dz = { x: e.clientX, y: e.clientY, from: state }; try { deckZone.setPointerCapture(e.pointerId); } catch {} if (state === "hold" || state === "ask") { e.preventDefault(); holdStart(e); } });
  deckZone.addEventListener("pointerup", () => { const d = dz; dz = null; if (state === "hold" && holdAt) return holdEnd(false); if (state === "cut" && d && d.from === "cut") cut(); });   // the press that finished the shuffle never cuts
  deckZone.addEventListener("pointercancel", () => { dz = null; if (holdAt) holdEnd(false); });
  deckZone.addEventListener("pointermove", (e) => { if (dz && state === "cut" && Math.abs(e.clientX - dz.x) > 36) { dz = null; cut(); } });
  deckZone.addEventListener("contextmenu", (e) => e.preventDefault());
  deckZone.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); if (state === "hold" || state === "ask") { holdStart(); setTimeout(() => holdEnd(true), 300); } else if (state === "cut") cut(); } });

  /* ── e) the fan: tap or drag a card up ── */
  let drag = null;
  cards.forEach((c) => {
    c.el.addEventListener("pointerdown", (e) => { if (state !== "fan" || c.slot >= 0) return; drag = { c, y: e.clientY, moved: false }; c.el.classList.add("lift"); try { c.el.setPointerCapture(e.pointerId); } catch {} });
    c.el.addEventListener("pointermove", (e) => { if (drag && drag.c === c && drag.y - e.clientY > 24 && !drag.moved) { drag.moved = true; pull(c); } });
    const end = () => { if (drag && drag.c === c) { c.el.classList.remove("lift"); if (!drag.moved) pull(c); drag = null; } };
    c.el.addEventListener("pointerup", end); c.el.addEventListener("pointercancel", () => { c.el.classList.remove("lift"); drag = null; });
    c.el.addEventListener("click", () => { if ((state === "flip" || state === "read") && c.slot >= 0) {
      if (state === "read" && c.flipped && !scroll.classList.contains("on")) read(); else if (c.flipped) lift(c); else flip(c); } });
    c.el.addEventListener("keydown", (e) => { if (e.key !== "Enter" && e.key !== " ") return; e.preventDefault(); if (state === "fan") pull(c); else if (state === "flip") flip(c); });
  });
  function pull(c) {
    if (state !== "fan" || c.slot >= 0 || picked.length >= need()) return;
    c.el.classList.remove("lift"); c.el.classList.add("slot"); c.slot = picked.length; picked.push(c); B.haptic.tap(); play("pick"); layoutCards();
    if (picked.length === need()) draw(); else hintLater();
  }
  /* ── the server draws ── */
  async function draw() {
    const g = gen; setState("wait"); speak("t2_wait"); t2.classList.add("waiting");
    try {
      const q = qIn.value.trim();
      const [r] = await Promise.all([B.api("POST", "/api/tarot/draw", { spread, question: spread === "three" && q ? q : null }), new Promise((res) => setTimeout(res, 900))]);
      if (g !== gen) return;
      reading = r; B.store.set("astro.chSeen.tarot", B.todayKey()); await B.DECK2;   // the new deck's faces, where it has them
      await Promise.all(r.cards.map((card, k) => new Promise((res) => { const c = picked[k]; if (!c) return res();
        c.card = card; c.el.classList.toggle("rev", !!card.reversed); const src = B.TAROT_IMG[card.id];
        c.face.classList.toggle("aged", !(src && src.includes("/tarot2/"))); if (!src) return res();
        c.img.onload = c.img.onerror = () => res(); c.img.src = src; })));
      t2.classList.remove("waiting"); setState("flip"); speak(r.repeated ? "t2_again" : "t2_flip");
      picked.forEach((c) => { c.el.tabIndex = 0; });
    } catch (e) { t2.classList.remove("waiting"); B.showError(e); if (g === gen) reset(); }
  }
  /* ── f) flip ── */
  const flashes = [];
  lv.onDraw((c, t, { aw, ah, S }) => {   // a breath of light where a card turned
    const now = performance.now();
    for (let i = flashes.length - 1; i >= 0; i--) { const f = flashes[i], k = (now - f.at) / 1300; if (k >= 1) { flashes.splice(i, 1); continue; }
      const r = aw * (.16 + .2 * k); c.globalAlpha = .55 * Math.sin(Math.PI * Math.min(1, k * 1.6)) * (1 - k); c.drawImage(S.light, f.x * aw - r, f.y * ah - r, r * 2, r * 2); }
  });
  function flip(c) {
    if (c.flipped || !c.card) return; c.flipped = true; c.el.classList.add("flipped"); B.haptic.flip(); play("flip"); setTimeout(() => play("breath"), 160);
    const b = c.el.getBoundingClientRect(), p = lv.toArt(b.left + b.width / 2, b.top + b.height / 2); flashes.push({ x: p.x, y: p.y, at: performance.now() });
    if (picked.every((x) => x.flipped)) { setState("read"); readT = setTimeout(read, 9000); }
    else hintLater();
  }
  /* all turned: a touch on a turned card (or 9 s) unrolls the reading */
  let readT = 0;
  function read() { clearTimeout(readT); if (state !== "read" || scroll.classList.contains("on")) return; B.haptic.tap(); speak("t2_read"); openScroll(); }
  /* a turned card lifts toward the viewer (it faces you, larger, over the table); a second tap lays it back */
  function lift(c) {
    if (!c.flipped) return; const up = !c.el.classList.contains("up");
    picked.forEach((x) => x.el.classList.remove("up")); c.el.classList.toggle("up", up); B.haptic.tap(); play(up ? "pick" : "wipe");
    hideTip(); if (up) tipT = setTimeout(() => { if (c.el.classList.contains("up")) showTip(c.face, B.cardName(c.card.id), true); }, B.reduced ? 0 : 700);   // its name, once it stands
  }
  /* ── g) the reading on a scroll ── */
  function openScroll() {
    if (!reading) return;
    const out = el("div", "cards-text"), ink = el("div", "ch-parch ch-ink t2-ink"); B.renderTarotText(out, reading); ink.append(out);
    const row = el("div", "t2-row"), again = el("button", "t2-link", T("t2_againBtn")); again.type = "button";
    again.addEventListener("click", () => { closeScroll(); reset(); });
    row.append(again); ink.append(row);
    const n = reading.reward && reading.reward.coins_earned;
    if (n > 0) { const gl = el("span", "t2-glint", `+${n}`); gl.setAttribute("aria-label", `+${n} $AST`); ink.prepend(gl); }
    scroll.replaceChildren(ink); scroll.scrollTop = 0;
    scroll.classList.add("on"); play("page"); setTimeout(() => ink.classList.add("on"), 450);
    hideHint(); B.store.set(RITUALS, String((+B.store.get(RITUALS) || 0) + 1));   // a ritual completed
  }
  function closeScroll() { if (!scroll.classList.contains("on")) return false; scroll.classList.remove("on"); play("page"); return true; }

  /* ── reset: back to the choice ── */
  function reset() {
    gen++; reading = null; picked = []; held = 0; holdAt = 0; clearTimeout(readT); t2.classList.remove("riffle", "waiting");
    for (const c of cards) { c.slot = -1; c.flipped = false; c.card = null; c.pile = 1; c.el.tabIndex = -1; c.el.classList.remove("flipped", "rev", "lift", "slot", "up"); c.img.removeAttribute("src"); }
    order = cards.slice().sort(() => Math.random() - .5);
    choices.forEach((b) => b.classList.remove("chosen")); parch.classList.remove("on"); ring.style.setProperty("--p", 0); hideTip();
    setState("choose"); speak("t2_choose");
  }

  /* ── Medea and the raven: the video's own; a tap on her, a whisper; on the raven, a caw ── */
  lv.ready.then((ok) => {
    if (!ok) return; const J = lv.json;
    if (J.table) PLANE = { ...PLANE, ...J.table }; if (J.deck) DECK = { ...DECK, ...J.deck };
    place();
  });
  let whisper = 0;
  touch.addEventListener("click", (e) => {
    const p = lv.toArt(e.clientX, e.clientY), h = lv.hitAt(p.x, p.y); if (!h) return;
    if (h.id === "woman") { speak("t2_whisper" + (whisper++ % 3 + 1)); play("breath"); }
    if (h.id === "raven") play("raven", { gain: .5, pan: .5 });
  });
  back.addEventListener("click", () => { B.haptic.tap(); if (!closeScroll()) onClose(); });

  function setTexts() {
    t2.setAttribute("aria-label", T("t2_name")); back.setAttribute("aria-label", T("toRoom")); qIn.placeholder = T("t2_qPh"); qIn.setAttribute("aria-label", T("t2_qPh"));
    choices[0].setAttribute("aria-label", T("t2_one")); choices[1].setAttribute("aria-label", T("t2_three"));
    deckZone.setAttribute("aria-label", T("t2_deck")); pileZones.forEach((b, k) => b.setAttribute("aria-label", T("t2_pileN", { n: k + 1 })));
    cards.forEach((c, k) => c.el.setAttribute("aria-label", T("t2_cardN", { n: k + 1 })));
  }
  setTexts();

  return {
    el: t2, ready: lv.ready, setTexts, living: lv,
    get state() { return state; }, get open() { return !t2.hidden; }, get hint() { return hintOn && hintOn.k; },
    async show() {
      if (!t2.hidden) return; t2.hidden = false; lv.show(); await lv.ready; place();
      if (sound && sound.setScene) sound.setScene("tarot");
      if (state === "off") { reset(); speak("t2_hello"); setTimeout(() => { if (state === "choose") speak("t2_choose"); }, 2800); }
      await new Promise((r) => requestAnimationFrame(() => { t2.classList.add("on"); setTimeout(r, B.reduced ? 0 : 440); }));   // in, over the room
      hintLater();
    },
    /* Back: the scroll first; false = nothing left to close here */
    back() { return closeScroll(); },
    async hide() {
      if (t2.hidden) return; t2.classList.remove("on"); if (sound && sound.setScene) sound.setScene("room");
      if (holdAt) holdEnd(false); scroll.classList.remove("on"); hideTip(); hideHint();
      await new Promise((r) => setTimeout(r, B.reduced ? 0 : 380)); t2.hidden = true; lv.hide();
      if (state === "read" || state === "flip" || state === "wait") reset();   // a fresh table next time
    },
    setLife(level) { lv.setLife(level); },
    dispose() { lv.dispose(); t2.remove(); },
  };
}

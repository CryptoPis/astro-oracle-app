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
   The cards lie still: nothing floats or breathes (the scene's camera stays put too: living.js `camera: false`); a card
   moves only under a finger, lifted a little over a soft shadow. Faces: the new deck (static/img/tarot2/, deck.json,
   scripts/tarot_deck_assets.py) where it has the card, else the old face aged (dark antique: muted, sepia-gold, a
   vignette, a worn-gold frame, paper grain). The back: the new deck's, else black with a fine gold engraved border and
   a small gold crescent, drawn here.
     read    her reading unrolls on an aged parchment scroll from the bottom; a reward glints softly
   Back: the scroll closes first, then the scene (main.js walks back into the room). */

const ICON = {
  back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.5 5.5L8 12l6.5 6.5"/></svg>',
  /* the card back until the new deck brings its own: black, a fine engraved gold border, a small gold crescent */
  back: '<svg viewBox="0 0 68 100" aria-hidden="true"><rect width="68" height="100" rx="4" fill="#0a0808"/>'
    + '<g fill="none" stroke="#b08a46"><rect x="3.4" y="3.4" width="61.2" height="93.2" rx="2.6" stroke-width=".8"/><rect x="5.4" y="5.4" width="57.2" height="89.2" rx="1.6" stroke-width=".35" stroke-dasharray="1.2 .9"/>'
    + '<path d="M5.4 12.4l7-7M62.6 12.4l-7-7M5.4 87.6l7 7M62.6 87.6l-7 7" stroke-width=".4"/><circle cx="34" cy="50" r="14.5" stroke-width=".35"/><circle cx="34" cy="50" r="16.2" stroke-width=".2"/>'
    + '<path d="M34 30v4.5M34 65.5V70M14 50h4.5M49.5 50H54" stroke-width=".35"/></g>'
    + '<path d="M33.15 41.04A9 9 0 1 0 42.47 53.03A7.6 7.6 0 1 1 33.15 41.04Z" fill="#c9a45a"/><g fill="#c9a45a"><circle cx="34" cy="24" r=".7"/><circle cx="34" cy="76" r=".7"/></g></svg>',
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
  const backNode = () => { const b = el("span", "t2-bk"); b.innerHTML = ICON.back; return b; };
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
  Promise.resolve(B.DECK2).then((d) => { if (!d || !d.back) return;   // the new deck's own back
    t2.querySelectorAll(".t2-bk").forEach((n) => { const i = el("img"); i.src = d.back; i.alt = ""; i.draggable = false; n.replaceChildren(i); }); });
  const qIn = el("textarea", "t2-q"); qIn.maxLength = 300; qIn.rows = 3; const quill = el("span", "t2-quill"); quill.innerHTML = ICON.quill; parch.append(quill, qIn);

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

  /* ── her voice: a short line rising like smoke ── */
  let sayT = 0;
  function speak(key, vars) {
    const text = T(key, vars); clearTimeout(sayT); say.classList.remove("on");
    sayT = setTimeout(() => { say.replaceChildren(...text.split(" ").map((w, i) => { const s = el("span", null, w); s.style.animationDelay = `${i * 70}ms`; return s; }));
      void say.offsetWidth; say.classList.add("on"); }, say.textContent ? 360 : 0);
  }
  function setState(s) { state = s; t2.dataset.state = s; layoutCards(); }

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
    if (state === "ask") { parch.classList.remove("on"); setState("hold"); }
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
    c.el.addEventListener("click", () => { if ((state === "flip" || state === "read") && c.slot >= 0) { if (c.flipped) lift(c); else flip(c); } });
    c.el.addEventListener("keydown", (e) => { if (e.key !== "Enter" && e.key !== " ") return; e.preventDefault(); if (state === "fan") pull(c); else if (state === "flip") flip(c); });
  });
  function pull(c) {
    if (state !== "fan" || c.slot >= 0 || picked.length >= need()) return;
    c.el.classList.remove("lift"); c.el.classList.add("slot"); c.slot = picked.length; picked.push(c); B.haptic.tap(); play("pick"); layoutCards();
    if (picked.length === need()) draw();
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
    if (picked.every((x) => x.flipped)) { setState("read"); setTimeout(() => { if (state === "read") { speak("t2_read"); openScroll(); } }, B.reduced ? 0 : 2300); }
  }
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
  }
  function closeScroll() { if (!scroll.classList.contains("on")) return false; scroll.classList.remove("on"); play("page"); return true; }

  /* ── reset: back to the choice ── */
  function reset() {
    gen++; reading = null; picked = []; held = 0; holdAt = 0; t2.classList.remove("riffle", "waiting");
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
    get state() { return state; }, get open() { return !t2.hidden; },
    async show() {
      if (!t2.hidden) return; t2.hidden = false; lv.show(); await lv.ready; place();
      if (sound && sound.setScene) sound.setScene("tarot");
      if (state === "off") { reset(); speak("t2_hello"); setTimeout(() => { if (state === "choose") speak("t2_choose"); }, 2800); }
      requestAnimationFrame(() => t2.classList.add("on"));
    },
    /* Back: the scroll first; false = nothing left to close here */
    back() { return closeScroll(); },
    async hide() {
      if (t2.hidden) return; t2.classList.remove("on"); if (sound && sound.setScene) sound.setScene("room");
      if (holdAt) holdEnd(false); scroll.classList.remove("on"); hideTip();
      await new Promise((r) => setTimeout(r, B.reduced ? 0 : 380)); t2.hidden = true; lv.hide();
      if (state === "read" || state === "flip" || state === "wait") reset();   // a fresh table next time
    },
    setLife(level) { lv.setLife(level); },
    dispose() { lv.dispose(); t2.remove(); },
  };
}

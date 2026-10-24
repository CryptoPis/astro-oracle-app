/* The tarot ritual (Room v2): across the table sits the veiled reader, a raven on the shelf behind her. The scene lives
   (living.js): candles, their light, smoke and a low fog; she breathes, the candlelight flickers on her, her veil barely
   stirs; the raven turns its head now and then. She speaks in short lines that rise like smoke (i18n, no text boxes).
   Everything happens on the velvet, in perspective (a CSS 3D plane matched to the photo's table):
     choose  two engraved tokens: the card of the day, or three cards
     ask     (three cards) an optional question on a small parchment that slides out
     hold    press and hold the deck: the cards riffle, the shuffle sounds while held, the phone ticks
     cut     swipe the deck into three piles (a tap cuts too), then tap one
     fan     the cards spread in a fan; tap or drag up one card (or three): they slide to their places
     wait    the server draws (POST /api/tarot/draw, the same call and the same daily-card rule as before)
     flip    tap each card: it turns over and rises, a breath of light
     read    her reading unrolls on a parchment scroll from the bottom; a reward glints softly
   Back: the scroll closes first, then the scene (main.js walks back into the room). */

const ICON = {
  back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.5 5.5L8 12l6.5 6.5"/></svg>',
  one: '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46" class="rim"/><circle cx="50" cy="50" r="39" class="ring"/><rect x="38" y="28" width="24" height="44" rx="3" class="glyph"/><path d="M50 40l3 7 7 3-7 3-3 7-3-7-7-3 7-3z" class="star"/></svg>',
  three: '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46" class="rim"/><circle cx="50" cy="50" r="39" class="ring"/><rect x="21" y="33" width="17" height="32" rx="2.5" class="glyph" transform="rotate(-12 29 49)"/><rect x="41.5" y="30" width="17" height="34" rx="2.5" class="glyph"/><rect x="62" y="33" width="17" height="32" rx="2.5" class="glyph" transform="rotate(12 71 49)"/></svg>',
  quill: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" aria-hidden="true"><path d="M19.5 4.5c-6 1-10 5.5-11.5 12l-1.5 3M8 16.5c3.5-.5 6.5-3 8-6.5"/></svg>',
};
const N = 22, HOLD_NEED = 1500, PLANE = { tilt: 75, h: .75, w: 1.5, persp: 1.25 };   // the eye at 45 % of the painting: the far edge falls on the velvet's back edge
const DECK = { u: .5, v: .44 }, PILES = [.3, .5, .7], SLOT_V = .8;

export function createTarot2({ root, B, T, V, L, life, conn, sound, onClose }) {
  const el = B.el, play = (n, o) => sound && sound.play(n, o);
  const t2 = el("div", "t2"); t2.id = "chTarot"; t2.hidden = true; t2.setAttribute("role", "dialog"); t2.setAttribute("aria-modal", "true");
  root.append(t2);
  const veils = [
    { n: "smoke", g: "mid", rect: [0, .26, .5, .34], op: .24, cls: "lv-soft" },     // over the tall candles
    { n: "fog", g: "near", rect: [0, .64, 1, .36], op: .16, cls: "lv-low lv-drift" },
  ];
  const lv = L.createLiving({ B, V, name: "tarot", life, host: t2, conn, veils });
  const touch = el("div", "t2-touch"), stage = el("div", "t2-stage"), persp = el("div", "t2-persp"), plane = el("div", "t2-plane");
  const say = el("p", "t2-say"), back = el("button", "t2-back"), scroll = el("section", "t2-scroll"), parch = el("div", "t2-ask");
  back.type = "button"; back.innerHTML = ICON.back; say.setAttribute("aria-live", "polite");
  persp.append(plane); stage.append(persp); t2.append(touch, stage, say, parch, scroll, back);

  /* ── the table's things: two tokens, 22 cards (one deck, piles, fan and slots by turns), a ring for the hold ── */
  const tokens = ["daily", "three"].map((v, i) => { const b = el("button", "t2-token"); b.type = "button"; b.dataset.v = v; b.innerHTML = ICON[i ? "three" : "one"];
    b.style.setProperty("--u", i ? .64 : .36); b.addEventListener("click", () => choose(v)); plane.append(b); return b; });
  const ring = el("i", "t2-ring"); ring.innerHTML = '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46"/></svg>'; plane.append(ring);
  const cards = Array.from({ length: N }, (_, i) => {
    const c = el("button", "t2-card"); c.type = "button"; c.tabIndex = -1; c.dataset.i = i;
    const cin = el("span", "t2-cin"), bk = el("img", "t2-bk"), face = el("span", "t2-face"), fi = el("img");
    bk.src = B.BACK_IMG; bk.alt = ""; bk.draggable = fi.draggable = false; fi.alt = ""; face.append(fi); cin.append(bk, face); c.append(cin); plane.append(c);
    cin.style.setProperty("--d", (i % 2 ? 1 : -1) * (.6 + (i % 5) * .1)); cin.style.animationDelay = `${-(i % 6) * 47}ms`;
    return { el: c, cin, img: fi, i, pile: 1, slot: -1, flipped: false, card: null };
  });
  const deckZone = el("button", "t2-deck"); deckZone.type = "button"; plane.append(deckZone);   // the deck's own touch area (hold, swipe)
  const pileZones = PILES.map((u, k) => { const b = el("button", "t2-pile"); b.type = "button"; b.dataset.k = k; b.style.setProperty("--u", u); b.addEventListener("click", () => takePile(k)); plane.append(b); return b; });
  const qIn = el("textarea", "t2-q"); qIn.maxLength = 300; qIn.rows = 3; const quill = el("span", "t2-quill"); quill.innerHTML = ICON.quill; parch.append(quill, qIn);

  /* ── the plane's size follows the painting's box ── */
  let PW = 400, PH = 300, CW = 70, CH = 104;
  function place() {
    const b = lv.box; if (!b.aw) return;
    Object.assign(stage.style, { left: b.ax + "px", top: b.ay + "px", width: b.aw + "px", height: b.ah + "px" });
    persp.style.perspective = b.aw * PLANE.persp + "px";
    PW = b.aw * PLANE.w; PH = b.ah * PLANE.h; CW = b.aw * .2; CH = CW * 1.47;
    Object.assign(plane.style, { width: PW + "px", height: PH + "px", left: (b.aw - PW) / 2 + "px", transform: `rotateX(${PLANE.tilt}deg)` });
    for (const [k, v] of [["--cw", CW], ["--ch", CH], ["--pw", PW], ["--ph", PH]]) t2.style.setProperty(k, v + "px");
    const W = t2.clientWidth;
    Object.assign(say.style, { left: Math.max(16, b.ax + b.aw * .05) + "px", top: b.ay + b.ah * .17 + "px", width: Math.min(W - 32, b.aw * .4) + "px" });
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
    if (state !== "choose") return; spread = v; B.S.spread = v; B.haptic.tap(); play("pick");
    tokens.forEach((t) => t.classList.toggle("chosen", t.dataset.v === v));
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
    c.el.addEventListener("click", () => { if (state === "flip" && c.slot >= 0) flip(c); });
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
      reading = r; B.store.set("astro.chSeen.tarot", B.todayKey());
      await Promise.all(r.cards.map((card, k) => new Promise((res) => { const c = picked[k]; if (!c) return res();
        c.card = card; c.el.classList.toggle("rev", !!card.reversed); const src = B.TAROT_IMG[card.id]; if (!src) return res();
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
  /* ── g) the reading on a scroll ── */
  function openScroll() {
    if (!reading) return;
    const out = el("div", "cards-text"), ink = el("div", "ch-parch ch-ink t2-ink"); B.renderTarotText(out, reading); ink.append(out);
    const row = el("div", "t2-row"), again = el("button", "t2-link", T("t2_againBtn")); again.type = "button";
    again.addEventListener("click", () => { closeScroll(); reset(); });
    row.append(again); ink.append(row);
    const n = reading.reward && reading.reward.coins_earned;
    if (n > 0) { const gl = el("span", "t2-glint", `+${n}`); gl.setAttribute("aria-label", `+${n} $AST`); ink.prepend(gl); }
    scroll.replaceChildren(el("i", "t2-roll"), ink, el("i", "t2-roll low")); scroll.scrollTop = 0;
    scroll.classList.add("on"); play("page"); setTimeout(() => ink.classList.add("on"), 450);
  }
  function closeScroll() { if (!scroll.classList.contains("on")) return false; scroll.classList.remove("on"); play("page"); return true; }

  /* ── reset: back to the tokens ── */
  function reset() {
    gen++; reading = null; picked = []; held = 0; holdAt = 0; t2.classList.remove("riffle", "waiting");
    for (const c of cards) { c.slot = -1; c.flipped = false; c.card = null; c.pile = 1; c.el.tabIndex = -1; c.el.classList.remove("flipped", "rev", "lift", "slot"); c.img.removeAttribute("src"); }
    order = cards.slice().sort(() => Math.random() - .5);
    tokens.forEach((t) => t.classList.remove("chosen")); parch.classList.remove("on"); ring.style.setProperty("--p", 0);
    setState("choose"); speak("t2_choose");
  }

  /* ── she and the raven ── */
  let ravenT = 0, warm = null, head = null;
  lv.ready.then((ok) => {
    if (!ok) return; const w = lv.imgs.get("woman"), r = lv.imgs.get("raven");
    if (w) { w.classList.add("t2-woman");
      const veil = w.cloneNode(); veil.className = "lv-layer t2-veil"; w.after(veil);   // her hood and veil, barely stirring
      warm = el("i", "t2-warm"); warm.style.cssText = w.style.cssText; warm.style.setProperty("--m", `url("${w.src}")`); veil.after(warm); }
    if (r) { head = r.cloneNode(); head.className = "lv-layer t2-rhead"; r.after(head); }
    lv.onTick(() => {   // the candlelight on her follows the candles at her left
      if (!warm) return; const f = lv.flames.slice(0, 4); if (!f.length) return;
      warm.style.opacity = (.32 + f.reduce((a, x) => a + (x.k - 1), 0) / f.length * 2.2).toFixed(3);
    });
    place();
  });
  function ravenTurn() { if (!head) return; head.classList.remove("turn"); void head.offsetWidth; head.classList.add("turn"); }
  function creatures(on) {
    clearTimeout(ravenT); if (!on || lv.life === "static") return;
    const next = () => { ravenT = setTimeout(() => { ravenTurn(); next(); }, 6000 + Math.random() * 9000); }; next();
  }
  let whisper = 0;
  touch.addEventListener("click", (e) => {
    const p = lv.toArt(e.clientX, e.clientY), h = lv.hitAt(p.x, p.y); if (!h) return;
    if (h.id === "woman") { speak("t2_whisper" + (whisper++ % 3 + 1)); play("breath"); }
    if (h.id === "raven") { ravenTurn(); play("raven", { gain: .5, pan: .5 }); }
  });
  back.addEventListener("click", () => { B.haptic.tap(); if (!closeScroll()) onClose(); });

  function setTexts() {
    back.setAttribute("aria-label", T("toRoom")); qIn.placeholder = T("t2_qPh"); qIn.setAttribute("aria-label", T("t2_qPh"));
    tokens[0].setAttribute("aria-label", T("t2_one")); tokens[1].setAttribute("aria-label", T("t2_three"));
    deckZone.setAttribute("aria-label", T("t2_deck")); pileZones.forEach((b, k) => b.setAttribute("aria-label", T("t2_pileN", { n: k + 1 })));
    cards.forEach((c, k) => c.el.setAttribute("aria-label", T("t2_cardN", { n: k + 1 })));
  }
  setTexts();

  return {
    el: t2, ready: lv.ready, setTexts, living: lv,
    get state() { return state; }, get open() { return !t2.hidden; },
    async show() {
      if (!t2.hidden) return; t2.hidden = false; lv.show(); await lv.ready; place(); creatures(true);
      if (sound && sound.setScene) sound.setScene("tarot");
      if (state === "off") { reset(); speak("t2_hello"); setTimeout(() => { if (state === "choose") speak("t2_choose"); }, 2800); }
      requestAnimationFrame(() => t2.classList.add("on"));
    },
    /* Back: the scroll first; false = nothing left to close here */
    back() { return closeScroll(); },
    async hide() {
      if (t2.hidden) return; t2.classList.remove("on"); creatures(false); if (sound && sound.setScene) sound.setScene("room");
      if (holdAt) holdEnd(false); scroll.classList.remove("on");
      await new Promise((r) => setTimeout(r, B.reduced ? 0 : 380)); t2.hidden = true; lv.hide();
      if (state === "read" || state === "flip" || state === "wait") reset();   // a fresh table next time
    },
    setLife(level) { lv.setLife(level); },
    dispose() { creatures(false); lv.dispose(); t2.remove(); },
  };
}

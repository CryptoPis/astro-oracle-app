/* The tarot ritual (Room v2): across the table sits Medea, the hostess, veiled, a raven on the shelf behind her. The
   scene lives (living.js): an AI-animated seamless video loop (room2/tarot/tarot.webm|mp4 over its first frame, the
   poster; LITE, Data Saver, reduced motion or a refused autoplay: the poster alone), fitted to the screen's width like
   the room. Its candlelight is real: no light drawn over it. She speaks in short lines that rise like smoke (i18n, no
   text boxes) in the dark window at her side (tarot.json `say`), never over her face.
   Three steps, the first two on the velvet, in perspective (a CSS 3D plane matched to the video's table: tarot.json `table`):
     choose  "One card, or three?": on the velvet, left of the deck one face-down card, right of it three slightly
             fanned; a faint gold glow passes once over each; tap one (a long press names it). A small quill on the
             table's corner slides out a parchment for a question (three cards): never a required step
     hold    press and hold the deck about 1.5 s: a gold ring fills, the cards riffle, the shuffle loops, the phone ticks;
             let go early and nothing happens (the ring empties, a hint shows)
     reveal  the server draws (POST /api/tarot/draw, the same call and the same daily-card rule as before); the card(s)
             fly from the deck one by one to the centre of the screen, big (~80% of its width, the card's ratio),
             turning over in the air (a real 3D turn), a breath of light, the flip; under it its name and three
             keywords, "reversed" softly (the face turned 180°). Three cards: one at a time at full size, the position
             above (Past / Present / Future), a swipe between them, three dots. A touch (or a swipe up) unrolls her
             reading on an aged parchment scroll; closing it lays the cards down on the table in perspective (small, a
             memory) and she says her last line; a touch on a laid card brings them back up.
   The cards lie still: nothing floats or breathes (the scene's camera stays put too: living.js `camera: false`). Faces:
   the new deck (static/img/tarot2/, deck.json, scripts/tarot_deck_assets.py) where it has the card, else the old face
   aged (dark antique: muted, sepia-gold, a vignette, a worn-gold frame, paper grain). The back, on every card: the new
   deck's back.webp, else the app's ornate back.
   Back: the scroll closes first, then the scene (main.js walks back into the room).
   The way: during the first 3 rituals a ghost hand (gold line art, a soft glow) shows each step's gesture on its object,
   2-3 words under it (choose, hold the deck, swipe between the cards, touch to read); after that only when a step is
   left untouched for 5 s; any touch hides it at once. Three small moons at the top (new, half, full) fill as the steps
   are done: choose, shuffle, reveal (a long press names one). Her lines are whispers: short phrases, one line at a
   time, two at most. */

const ICON = {
  back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.5 5.5L8 12l6.5 6.5"/></svg>',
  quill: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" aria-hidden="true"><path d="M19.5 4.5c-6 1-10 5.5-11.5 12l-1.5 3M8 16.5c3.5-.5 6.5-3 8-6.5"/></svg>',
};
const N = 22, HOLD_NEED = 1500, SLOT_V = .8, RATIO = 1.47, FLY_MS = 1150;
let PLANE = { front: .875, tilt: 80, h: .857, w: 1.5, persp: 3, oy: .4 }, DECK = { u: .5, v: .45 };   // tarot.json's, once read

export function createTarot2({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el, play = (n, o) => sound && sound.play(n, o);
  const t2 = el("div", "t2"); t2.id = "chTarot"; t2.hidden = true; t2.setAttribute("role", "dialog"); t2.setAttribute("aria-modal", "true");
  root.append(t2);
  /* the price at the start (the day's card: free today; one card or three: the server's price) and "not enough coins" */
  const purse = St.needCoins({ B, T, host: t2, play }), tag = St.priceTag({ B, T, host: t2, onShort: (d) => purse.open(d) });
  const item = () => (spread === "daily" ? "tarot_daily" : "tarot_" + spread);
  const spent = (c) => { const n = c && c.charged; if (!(n > 0)) return null; const g = el("span", "t2-spent", `−${n}`); g.setAttribute("aria-label", T("x2_coinsAria", { n: -n })); return g; };
  const lv = L.createLiving({ B, V, name: "tarot", life, host: t2, conn, camera: false, lazy: true });
  let turn = 0;   // show/hide in flight: a later one wins
  const pre = St.primer(t2, lv, () => place());   // the tap in the room: laid out unseen before the walk moves   // no veils: the video lives; no drift: the cards lie still on its table; made while the room idles: its poster only, the video on the first show
  const touch = el("div", "t2-touch"), stage = el("div", "t2-stage"), persp = el("div", "t2-persp"), plane = el("div", "t2-plane");
  const say = el("p", "t2-say"), back = el("button", "t2-back"), scroll = el("section", "t2-scroll"), parch = el("div", "t2-ask");
  back.type = "button"; back.innerHTML = ICON.back; say.setAttribute("aria-live", "polite");
  persp.append(plane); stage.append(persp); t2.append(touch, stage, say, parch, scroll, back);

  /* ── the table's things: the two choices (face-down cards), 22 cards (the deck, and the drawn ones laid down at the end), a ring for the hold ── */
  const backImgs = [];   // every back is the deck's own image: the new deck's (deck.json), else the app's ornate back
  const backNode = () => { const b = el("span", "t2-bk"), i = el("img"); i.alt = ""; i.draggable = false; i.decoding = "async"; b.append(i); backImgs.push(i); return b; };
  /* /next: the tip's centre, kept so the whole tip stays on screen (10 px from each edge) */
  const tipX = (tip, box, r) => { tip.style.left = "0px"; const W = box.clientWidth, w = Math.min(tip.offsetWidth, W - 20); return Math.max(10 + w / 2, Math.min(W - 10 - w / 2, r.left + r.width / 2)); };
  const tip = el("p", "t2-tip"); tip.setAttribute("aria-hidden", "true"); t2.append(tip);
  let tipT = 0;
  function showTip(node, text, below) {   // a name in HTML by a thing on the table, in the screen's plane
    clearTimeout(tipT); Object.assign(tip.style, { whiteSpace: "", maxWidth: "" }); tip.textContent = text; const r = node.getBoundingClientRect(), H = t2.clientHeight;
    const y = below && r.bottom + 44 < H ? r.bottom + 8 : Math.max(8, r.top - 40);
    Object.assign(tip.style, { left: tipX(tip, t2, r) + "px", top: y + "px" }); tip.classList.add("on"); L.clampTip(tip);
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
    return { el: c, cin, face, img: fi, i, slot: -1, card: null };
  });
  const deckZone = el("button", "t2-deck"); deckZone.type = "button"; plane.append(deckZone);   // the deck's own touch area (the hold)
  Promise.resolve(B.DECK2).then((d) => { const src = (d && d.back) || B.BACK_IMG; B.preload && B.preload([src]); backImgs.forEach((i) => { i.src = src; }); });
  /* the question: a quill on the table's corner slides the parchment out; never a step of its own */
  const qIn = el("textarea", "t2-q"); qIn.maxLength = 300; qIn.rows = 3; const quill = el("span", "t2-quill"); quill.innerHTML = ICON.quill; parch.append(quill, qIn);
  const qBtn = el("button", "t2-qbtn"); qBtn.type = "button"; qBtn.innerHTML = ICON.quill; t2.append(qBtn);
  qBtn.addEventListener("click", () => { B.haptic.tap(); play("page"); const on = !parch.classList.contains("on"); parch.classList.toggle("on", on);
    if (on) { speak("t2_ask"); setTimeout(() => { try { qIn.focus({ preventScroll: true }); } catch {} }, 420); } else qIn.blur(); });
  qIn.addEventListener("input", () => { qBtn.classList.toggle("has", !!qIn.value.trim()); hideHint(); hintLater(5000); }); qIn.addEventListener("blur", () => hintLater());

  /* ── the reveal: big cards in the screen's plane (over a soft dark), one at a time, a swipe between them ── */
  const rv = el("div", "t2-rv"), rvBg = el("i", "t2-rvbg"), track = el("div", "t2-track"), pos = el("p", "t2-pos"), info = el("div", "t2-info");
  const nm = el("p", "t2-nm"), kw = el("p", "t2-kw"), rvs = el("p", "t2-rev"), dots = el("div", "t2-dots"), cue = el("p", "t2-cue");
  info.append(nm, kw, rvs); rv.append(rvBg, track, pos, info, dots, cue); t2.append(rv);
  pos.setAttribute("aria-live", "polite"); info.setAttribute("aria-live", "polite"); dots.setAttribute("aria-hidden", "true");
  const bigs = [0, 1, 2].map((k) => {
    const b = el("div", "t2-big"); b.style.setProperty("--k", k); const bin = el("span", "t2-bin"), face = el("span", "t2-face"), img = el("img");
    img.alt = ""; img.draggable = false; face.append(img); bin.append(backNode(), face); b.append(bin); track.append(b); return { el: b, bin, face, img };
  });

  /* ── the plane's size follows the painting's box; the big card's, the screen's (under her lines, over the bottom) ── */
  let PW = 400, PH = 300, CW = 70, CH = 104, BW = 300, BH = 440, CY = 400;
  function place() {
    const b = lv.box; if (!b.aw) return;
    Object.assign(stage.style, { left: b.ax + "px", top: b.ay + "px", width: b.aw + "px", height: b.ah + "px" });
    persp.style.perspective = b.aw * PLANE.persp + "px"; persp.style.perspectiveOrigin = `50% ${PLANE.oy * 100}%`;
    PW = b.aw * PLANE.w; PH = b.ah * PLANE.h; CW = b.aw * .26; CH = CW * RATIO;   // the near edge on the velvet's front edge
    Object.assign(plane.style, { width: PW + "px", height: PH + "px", left: (b.aw - PW) / 2 + "px", bottom: b.ah * (1 - PLANE.front) + "px", transform: `rotateX(${PLANE.tilt}deg)` });
    for (const [k, v] of [["--cw", CW], ["--ch", CH], ["--pw", PW], ["--ph", PH], ["--tilt", PLANE.tilt]]) t2.style.setProperty(k, k === "--tilt" ? v + "deg" : v + "px");
    t2.style.setProperty("--dv", DECK.v);
    const W = t2.clientWidth, H = t2.clientHeight, z = (lv.json && lv.json.say) || { x: .05, y: .06, w: .36 };   // her lines: never over her face
    const sayTop = Math.max(b.ay + b.ah * z.y, L.safeTop() + 64);   // under the insets and our top controls (the back arrow, the moons)
    Object.assign(say.style, { left: Math.max(16, b.ax + b.aw * z.x) + "px", top: sayTop + "px", width: Math.min(W - 32, b.aw * z.w) + "px" });
    Object.assign(qBtn.style, { left: Math.max(12, b.ax + b.aw * .06) + "px", top: Math.min(H - 64, b.ay + b.ah * PLANE.front - 50) + "px" });   // the table's near-left corner
    const top = sayTop + 44 + 30, bottom = H - 128;   // the position over the card, its name, keywords, dots and the cue under it
    BH = Math.max(200, Math.min(W * .8 * RATIO, bottom - top)); BW = BH / RATIO; CY = top + BH / 2;
    for (const [k, v] of [["--bw", BW], ["--bh", BH], ["--cy", CY], ["--sw", W]]) t2.style.setProperty(k, v + "px");
    layoutCards(true); slide(cur, true);
  }
  addEventListener("resize", () => { if (!t2.hidden) requestAnimationFrame(place); });

  /* a card's place on the plane: u across (0..1 of the plane), v from the far edge (0) to the near (1), r turned (deg), z lifted (px) */
  function put(c, u, v, r = 0, z = 0, instant) {
    c.el.style.transition = instant ? "none" : "";
    c.el.style.transform = `translate3d(${(u * PW - CW / 2).toFixed(1)}px, ${(v * PH - CH / 2).toFixed(1)}px, ${z.toFixed(1)}px) rotateZ(${r.toFixed(1)}deg)`;
  }
  let state = "off", spread = "daily", order = cards.slice(), picked = [], reading = null, gen = 0, cur = 0, swiped = false;
  const need = () => (spread === "three" ? 3 : 1);
  const slotU = (k) => (need() === 3 ? [.3, .5, .7][k] : .5);
  function layoutCards(instant) {
    order.forEach((c, k) => {
      if (c.slot >= 0 && state === "rest") return put(c, slotU(c.slot), SLOT_V, 0, 2, instant);   // laid down: a memory on the velvet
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
  function setState(s) { state = s; t2.dataset.state = s; layoutCards(); moonsTo(s); hideHint(); hintLater(); tag.set(s === "hold" ? item() : null); }

  /* ── the moons: the ritual's three steps, new moon to full, filled as each is done ── */
  const STEPS = ["choose", "hold", "flip"], DONE = { choose: 0, hold: 1, wait: 2, reveal: 2, shown: 3, rest: 3 };
  const moons = el("div", "t2-moons"); moons.setAttribute("aria-hidden", "true"); t2.append(moons);
  STEPS.forEach((k, i) => {   // the lit part of phase i/2: the right limb, back along the terminator (a crescent bulges out, a gibbous in)
    const f = i / 2, rx = (9 * Math.abs(1 - 2 * f)).toFixed(2), m = el("i", "t2-moon"); m.dataset.k = k;
    const lit = f === 1 ? '<circle class="l" cx="12" cy="12" r="9"/>' : f ? `<path class="l" d="M12 3A9 9 0 0 1 12 21A${rx} 9 0 0 ${f < .5 ? 0 : 1} 12 3Z"/>` : "";
    m.innerHTML = `<svg viewBox="0 0 24 24"><circle class="o" cx="12" cy="12" r="9"/>${lit}</svg>`; moons.append(m);
  });
  function moonsTo(s) { const n = DONE[s] || 0; [...moons.children].forEach((m, i) => m.classList.toggle("done", i < n)); }
  let moonT = 0;
  moons.addEventListener("pointerdown", (e) => { const m = e.target.closest(".t2-moon"); if (!m) return; clearTimeout(moonT);
    moonT = setTimeout(() => { B.haptic.tap(); showTip(m, T("t2_s_" + m.dataset.k), true); }, 480); });
  for (const ev of ["pointerup", "pointercancel", "pointerleave"]) moons.addEventListener(ev, () => { clearTimeout(moonT); hideTip(1400); });
  moons.addEventListener("contextmenu", (e) => e.preventDefault());

  /* ── the ghost hand: it shows the step's gesture on its object (a tap, a press held while a ring fills, a swipe),
     its words under it; three rounds, then it rests. The first 3 rituals: at each step; then only after 5 s untouched ── */
  const RITUALS = "astro.t2Rituals", teaching = () => (+B.store.get(RITUALS) || 0) < 3;
  const hint = el("div", "t2-hint"), hand = el("i", "t2-hand"), hcap = el("p", "t2-hcap"); hint.setAttribute("aria-hidden", "true");
  hand.innerHTML = '<b class="t2-hdot"></b><svg class="t2-hring" viewBox="0 0 100 100"><circle cx="50" cy="50" r="44"/></svg>'
    + '<svg class="t2-hsvg" viewBox="0 0 64 80"><path d="M16 44V11a6 6 0 0 1 12 0v21c0-3 2.4-5 5-5s5 2 5 5v2c0-3 2.4-5 5-5s5 2 5 5v3c0-2.6 2.1-4.5 4.5-4.5S57 34.4 57 37v15c0 10.5-7.5 19-18.5 19h-5c-6.5 0-10.5-2.5-14.5-8L5.5 49c-1.9-2.7-1.3-6.2 1.3-7.7s6-.8 7.8 1.7z"/><path class="t2-hk" d="M28 32v6M38 34v5M48 37v4"/></svg>';
  hint.append(hand, hcap); t2.append(hint);
  const HINT = {   // per step: the gesture, the object(s) it is shown on in turn, the words
    choose: () => ({ g: "tap", at: [choices[0], choices[1]], k: "t2_h_choose" }),
    hold: () => ({ g: "hold", at: [deckZone], k: "t2_h_hold" }),
    shown: () => (need() === 3 && !swiped ? { g: "swipe", at: [bigs[cur].el], k: "t2_h_swipe", fy: .62 } : { g: "tap", at: [bigs[cur].el], k: "t2_h_read", fy: .62 }),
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

  /* ── 1) choose ── */
  function choose(v) {
    if (state !== "choose") return; spread = v; B.S.spread = v; t2.dataset.spread = v; B.haptic.tap(); play("pick"); hideTip();
    choices.forEach((b) => b.classList.toggle("chosen", b.dataset.v === v));
    if (v !== "three") { parch.classList.remove("on"); qIn.blur(); }   // the question belongs to the three cards
    setState("hold"); speak("t2_hold");
  }
  /* ── 2) hold the deck: shuffle while held; let go early and the ring empties ── */
  let holdAt = 0, holdSnd = null, tickT = 0;
  function holdStart() {
    if (state !== "hold" || holdAt) return;
    if (document.activeElement === qIn) qIn.blur(); parch.classList.remove("on");   // the keyboard goes when the deck is taken
    holdAt = performance.now(); t2.classList.add("riffle"); ring.classList.add("live"); holdSnd = sound ? sound.hold("shuffle") : null;
    const tick = () => { try { B.tg.HapticFeedback.selectionChanged(); } catch {} const p = Math.min(1, (performance.now() - holdAt) / HOLD_NEED); ring.style.setProperty("--p", p);
      if (p >= 1) return holdEnd(true); tickT = setTimeout(tick, 110); };
    tick();
  }
  function holdEnd(done) {
    if (!holdAt) return; clearTimeout(tickT); holdAt = 0; t2.classList.remove("riffle"); ring.classList.remove("live");
    if (holdSnd) { holdSnd.stop(); holdSnd = null; }
    ring.style.setProperty("--p", 0);
    if (done) { B.haptic.flip(); play("whoosh"); draw(); }
    else { speak("t2_holdMore"); hideHint(); hintLater(700); }   // too soon: nothing happens, the hand shows the way again
  }
  deckZone.addEventListener("pointerdown", (e) => { if (state !== "hold") return; e.preventDefault(); try { deckZone.setPointerCapture(e.pointerId); } catch {} holdStart(); });
  for (const ev of ["pointerup", "pointercancel"]) deckZone.addEventListener(ev, () => { if (holdAt) holdEnd(false); });
  deckZone.addEventListener("contextmenu", (e) => e.preventDefault());
  deckZone.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && state === "hold") { e.preventDefault(); holdStart(); setTimeout(() => holdEnd(true), 300); } });

  /* ── the server draws ── */
  async function draw() {
    const g = gen; picked = order.slice(-need()).reverse(); picked.forEach((c, k) => { c.slot = k; });   // the top of the deck
    setState("wait"); speak("t2_wait"); t2.classList.add("waiting");
    try {
      const q = qIn.value.trim();
      const [r] = await Promise.all([B.api("POST", "/api/tarot/draw", { spread, question: spread === "three" && q ? q : null }), new Promise((res) => setTimeout(res, 700))]);
      if (g !== gen) return;
      reading = r; B.store.set("astro.chSeen.tarot", B.todayKey()); await B.DECK2;   // the new deck's faces, where it has them
      await Promise.all(r.cards.map((card, k) => new Promise((res) => { const c = picked[k], b = bigs[k]; if (!c) return res();
        c.card = card; const src = B.TAROT_IMG[card.id], aged = !(src && src.includes("/tarot2/"));
        for (const x of [c, b]) { x.el.classList.toggle("rev", !!card.reversed); x.face.classList.toggle("aged", aged); }
        if (!src) return res();
        let n = 2; const one = () => { if (--n <= 0) res(); };
        for (const i of [c.img, b.img]) { i.onload = i.onerror = one; i.src = src; } })));
      if (g !== gen) return;
      t2.classList.remove("waiting"); reveal(g);
    } catch (e) { t2.classList.remove("waiting");
      if (e && e.code === "not_enough_coins") { if (g === gen) reset(); speak("x2_e_coins"); purse.open(e.detail); return; }   // her parchment
      B.showError(e); if (g === gen) reset(); }
  }

  /* ── 3) the reveal: each card flies from the deck to the centre, turning over in the air ── */
  const wait = (ms) => new Promise((r) => setTimeout(r, B.reduced ? Math.min(ms, 60) : ms));
  function slide(k, instant) {   // the track: card k in the middle
    cur = k; track.style.transition = instant ? "none" : ""; track.style.transform = `translate3d(${-k * (t2.clientWidth || 390)}px, 0, 0)`;
    bigs.forEach((b, i) => b.el.classList.toggle("cur", i === k));
    [...dots.children].forEach((d, i) => d.classList.toggle("on", i === k));
  }
  function caption(k) {   // the position over it, the name, three keywords, "reversed" softly
    const c = reading && reading.cards[k]; if (!c) return;
    info.classList.remove("on"); pos.classList.remove("on");
    requestAnimationFrame(() => {
      pos.textContent = need() === 3 ? T(c.position) || c.position : ""; nm.textContent = B.cardName(c.id);
      kw.textContent = (c.keywords || []).slice(0, 3).join(" · "); rvs.textContent = c.reversed ? T("reversed") : ""; rvs.hidden = !c.reversed;
      void info.offsetWidth; info.classList.add("on"); pos.classList.add("on");
    });
  }
  async function reveal(g) {
    setState("reveal"); swiped = false; rv.hidden = false; dots.replaceChildren(...(need() === 3 ? [0, 1, 2].map(() => el("i")) : []));
    bigs.forEach((b, i) => { b.el.hidden = i >= need(); b.el.classList.remove("open", "lit", "in"); b.el.style.opacity = ""; });
    slide(0, true); void rv.offsetWidth; rv.classList.add("on");
    for (let k = 0; k < need(); k++) {
      if (k) { await wait(900); if (g !== gen) return; slide(k); await wait(420); if (g !== gen) return; }
      await fly(k); if (g !== gen) return;
      caption(k);
    }
    setState("shown"); speak(reading.repeated ? "t2_again" : "t2_shown");
    cue.classList.add("on"); picked.forEach((c) => { c.el.tabIndex = 0; }); rv.tabIndex = 0;
  }
  function fly(k) {   // from the deck's top card to the middle: the flight on the card, the turn on its inner
    const b = bigs[k], c = picked[k], r = c.el.getBoundingClientRect(), W = t2.clientWidth;
    const dx = r.left + r.width / 2 - W / 2, dy = r.top + r.height / 2 - CY, s = Math.max(.12, r.width / BW);
    c.el.classList.add("gone"); b.el.classList.add("in"); B.haptic.tap();
    if (B.reduced || !b.el.animate) { b.el.classList.add("open"); flipped(b); return wait(60); }
    const fl = b.el.animate([
      { transform: `perspective(1600px) translate3d(${dx}px, ${dy}px, 0) scale(${s}) rotateX(${PLANE.tilt * .7}deg)`, opacity: .6 },
      { transform: `perspective(1600px) translate3d(${dx * .35}px, ${dy * .35 - 46}px, 0) scale(${(s + 1) * .48}) rotateX(18deg)`, opacity: 1, offset: .5 },
      { transform: "perspective(1600px) translate3d(0, 0, 0) scale(1) rotateX(0deg)", opacity: 1 },
    ], { duration: FLY_MS, easing: "cubic-bezier(.25,.7,.25,1)" });
    const tn = b.bin.animate([{ transform: "rotateY(0deg)" }, { transform: "rotateY(0deg)", offset: .22 }, { transform: "rotateY(180deg)" }],
      { duration: FLY_MS, easing: "cubic-bezier(.45,.05,.3,1)" });
    setTimeout(() => { play("flip"); }, FLY_MS * .45);
    return new Promise((res) => { tn.onfinish = () => { b.el.classList.add("open"); tn.cancel(); fl.cancel(); flipped(b); res(); }; });
  }
  function flipped(b) {   // a breath of light behind the turned card, a soft breath of sound
    b.el.classList.remove("lit"); void b.el.offsetWidth; b.el.classList.add("lit"); B.haptic.flip(); setTimeout(() => play("breath"), 60);
  }
  function go(k) {   // a swipe: the next card, or the one before
    if (state !== "shown") return; k = Math.max(0, Math.min(need() - 1, k));
    if (k !== cur) { swiped = true; B.haptic.tap(); play("wipe"); caption(k); }
    slide(k); hideHint(); hintLater();
  }
  let rvDown = null;
  rv.addEventListener("pointerdown", (e) => { if (state !== "shown" || scroll.classList.contains("on")) return; rvDown = { x: e.clientX, y: e.clientY, id: e.pointerId }; try { rv.setPointerCapture(e.pointerId); } catch {} });
  rv.addEventListener("pointermove", (e) => {
    if (!rvDown || need() < 3) return; const dx = e.clientX - rvDown.x;
    if (Math.abs(dx) > 8) { track.style.transition = "none"; track.style.transform = `translate3d(${-cur * t2.clientWidth + dx * (cur === 0 && dx > 0 || cur === 2 && dx < 0 ? .3 : 1)}px, 0, 0)`; }
  });
  const rvUp = (e, cancel) => {
    const d = rvDown; rvDown = null; if (!d || state !== "shown") return;
    const dx = e.clientX - d.x, dy = e.clientY - d.y;
    if (cancel) return slide(cur);
    if (need() === 3 && Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy)) return go(cur + (dx < 0 ? 1 : -1));
    slide(cur);
    if (dy < -60 || Math.hypot(dx, dy) < 12) read();   // a swipe up, or a touch: her reading
  };
  rv.addEventListener("pointerup", (e) => rvUp(e, false)); rv.addEventListener("pointercancel", (e) => rvUp(e, true));
  rv.addEventListener("keydown", (e) => {
    if (state !== "shown") return;
    if (e.key === "ArrowRight") go(cur + 1); else if (e.key === "ArrowLeft") go(cur - 1); else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); read(); }
  });
  function read() { if (state !== "shown" || scroll.classList.contains("on")) return; B.haptic.tap(); speak("t2_read"); cue.classList.remove("on"); openScroll(); }

  /* ── the reading on a scroll ── */
  function openScroll() {
    if (!reading) return;
    const out = el("div", "cards-text"), ink = el("div", "ch-parch ch-ink t2-ink"); B.renderTarotText(out, reading); ink.append(out);
    const row = el("div", "t2-row"), again = el("button", "t2-link", T("t2_againBtn")); again.type = "button";
    again.addEventListener("click", () => { scroll.classList.remove("on"); play("page"); reset(); });
    row.append(again); ink.append(row);
    const sp = spent(reading.charge); if (sp) ink.prepend(sp);   // a paid reading: a quiet ink mark
    scroll.replaceChildren(ink); scroll.scrollTop = 0;
    scroll.classList.add("on"); play("page"); setTimeout(() => ink.classList.add("on"), 450);
    hideHint(); B.store.set(RITUALS, String((+B.store.get(RITUALS) || 0) + 1));   // a ritual completed
  }
  /* closing the scroll lays the cards down on the table: the big one flies down onto its place, small, in perspective */
  function closeScroll() {
    if (!scroll.classList.contains("on")) return false;
    scroll.classList.remove("on"); play("page"); layDown(); return true;
  }
  async function layDown() {
    if (state !== "shown") return; const g = gen;
    setState("rest"); picked.forEach((c) => { c.el.classList.remove("gone"); c.el.classList.add("slot", "laid"); });
    layoutCards(true); await new Promise((r) => requestAnimationFrame(r));
    const b = bigs[cur], c = picked[cur], r = c.el.getBoundingClientRect(), W = t2.clientWidth;
    rv.classList.remove("on"); cue.classList.remove("on"); info.classList.remove("on"); pos.classList.remove("on");
    if (!B.reduced && b.el.animate) {
      const dx = r.left + r.width / 2 - W / 2, dy = r.top + r.height / 2 - CY, s = Math.max(.12, r.width / BW);
      await b.el.animate([{ transform: "perspective(1600px) translate3d(0, 0, 0) scale(1) rotateX(0deg)", opacity: 1 }, { transform: `perspective(1600px) translate3d(${dx}px, ${dy}px, 0) scale(${s}) rotateX(${PLANE.tilt * .75}deg)`, opacity: 0 }],
        { duration: 760, easing: "cubic-bezier(.5,0,.3,1)", fill: "forwards" }).finished.catch(() => {});
    }
    if (g !== gen) return;
    rv.hidden = true; bigs.forEach((x) => { x.el.getAnimations().forEach((a) => a.cancel()); });
    picked.forEach((x) => x.el.classList.add("show")); B.haptic.tap(); play("pick");
    speak("t2_bye");
  }
  /* a touch on a laid card: they rise again, at that card */
  function rise(k) {
    if (state !== "rest") return; B.haptic.tap(); play("whoosh");
    picked.forEach((c) => c.el.classList.remove("show", "laid", "slot")); picked.forEach((c) => c.el.classList.add("gone"));
    setState("shown"); rv.hidden = false; slide(k, true); caption(k); void rv.offsetWidth; rv.classList.add("on"); cue.classList.add("on");
    bigs.forEach((b) => { b.el.style.opacity = ""; });
  }
  cards.forEach((c) => {
    c.el.addEventListener("click", () => { if (state === "rest" && c.slot >= 0) rise(c.slot); });
    c.el.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && state === "rest" && c.slot >= 0) { e.preventDefault(); rise(c.slot); } });
  });

  /* ── reset: back to the choice ── */
  function reset() {
    gen++; reading = null; picked = []; holdAt = 0; cur = 0; clearTimeout(tickT); t2.classList.remove("riffle", "waiting");
    if (holdSnd) { holdSnd.stop(); holdSnd = null; }
    for (const c of cards) { c.slot = -1; c.card = null; c.el.tabIndex = -1; c.el.classList.remove("rev", "slot", "gone", "laid", "show"); c.img.removeAttribute("src"); }
    bigs.forEach((b) => { b.el.getAnimations && b.el.getAnimations().forEach((a) => a.cancel()); b.el.classList.remove("open", "lit", "in", "rev"); b.img.removeAttribute("src"); });
    rv.classList.remove("on"); rv.hidden = true; cue.classList.remove("on"); info.classList.remove("on"); pos.classList.remove("on");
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
  back.addEventListener("click", () => { B.haptic.tap(); if (!(purse.close() || closeScroll())) onClose(); });   // the same path as Telegram's Back

  function setTexts() {
    t2.setAttribute("aria-label", T("t2_name")); back.setAttribute("aria-label", T("toRoom")); qIn.placeholder = T("t2_qPh"); qIn.setAttribute("aria-label", T("t2_qPh"));
    qBtn.setAttribute("aria-label", T("t2_quill")); choices[0].setAttribute("aria-label", T("t2_one")); choices[1].setAttribute("aria-label", T("t2_three"));
    deckZone.setAttribute("aria-label", T("t2_deck")); cue.textContent = T("t2_h_read"); rv.setAttribute("aria-label", T("t2_h_read"));
    cards.forEach((c, k) => c.el.setAttribute("aria-label", T("t2_cardN", { n: k + 1 })));
    if (reading && (state === "shown" || state === "reveal")) caption(cur);
  }
  setTexts();

  let giveBack = null;
  return {
    el: t2, ready: lv.ready, setTexts, living: lv,
    get state() { return state; }, get open() { return !t2.hidden && !pre.on; }, prime: () => pre.prime(), get hint() { return hintOn && hintOn.k; }, get cur() { return cur; },
    async show() {
      if (!t2.hidden && !pre.take()) return; t2.hidden = false; lv.show(); await lv.ready; place();
      if (sound && sound.setScene) sound.setScene("tarot");
      if (state === "off") { reset(); speak("t2_hello"); setTimeout(() => { if (state === "choose") speak("t2_choose"); }, 2800); }
      const my = ++turn;
      await St.cut.cover(lv.bar, t2.parentElement, B.reduced);   // the zoomed room fades to the bar colour
      if (my !== turn) return;   // Back already
      t2.classList.add("on");   // at once, under the colour
      await St.cut.reveal(B.reduced);   // the scene comes out of the colour
      if (my !== turn) return;
      lv.go();   // her video only now, once it can play on
      { const prev = document.activeElement; t2.tabIndex = -1; try { t2.focus({ preventScroll: true }); } catch {}   // focus goes in, and back out on hide
        giveBack = () => { if (prev && prev !== document.body && prev.isConnected) { try { prev.focus({ preventScroll: true }); } catch {} } giveBack = null; }; }
      hintLater();
    },
    /* Back: the scroll first; false = nothing left to close here */
    back() { return purse.close() || closeScroll(); },
    /* under: shows the room (main.js), called once the colour covers the scene */
    async hide(under) {
      if (t2.hidden) { if (under) under(); return; }
      const my = ++turn, seen = !pre.take();   // only primed (laid out unseen): nothing to fade
      if (sound && sound.setScene) sound.setScene("room");
      if (holdAt) holdEnd(false); scroll.classList.remove("on"); purse.close(); hideTip(); hideHint();
      if (seen) await St.cut.cover(lv.bar, t2.parentElement, B.reduced);   // the scene fades to its bar colour
      t2.classList.remove("on"); t2.hidden = true; lv.hide();
      if (under) under();   // the room, at once, under the colour
      if (giveBack) giveBack();
      if (seen && my === turn) await St.cut.reveal(B.reduced);   // then the room's own walk out, out of the colour
      if (["wait", "reveal", "shown", "rest"].includes(state)) reset();   // a fresh table next time
    },
    setLife(level) { lv.setLife(level); },
    dispose() { lv.dispose(); t2.remove(); },
  };
}

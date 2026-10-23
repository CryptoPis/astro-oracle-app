/* Oracle chamber (FULL): the tarot table. The painted deck is the deck: the stage lays real cards over it as HTML (gilded
   edges, a true 3D turn in CSS), anchored to the painting so they ride its parallax and the camera's glide. Swipe across
   the deck to shuffle (a riffle; the station's shuffle clip plays over the painting when it has one), the cards fan out
   in an arc, drag a card up (or touch it) to draw it (one, or three for past/present/future), then turn each card over
   by hand. The cards are drawn by the server (POST /api/tarot/draw, the same call as the classic UI); reversed cards
   land upside down. The reading appears as ink on parchment; the box of revealed cards keeps the collection. */

const TX = {
  ka: { shuffle: "გადაუსვი თითი დასტას და აურიე კარტები", fanOne: "კარტები გაიშალა: ერთი კარტი ზემოთ ამოწიე",
    fanThree: "ამოწიე სამი კარტი: წარსული, აწმყო, მომავალი", speaking: "კარტები ლაპარაკობენ…", flip: "შეეხე კარტს და გადმოაბრუნე",
    box: "გამოვლენილი კარტების ყუთი", boxHint: "აქ ინახება ყველა კარტი, რომელიც უკვე გაგიშლია.", shuffleBtn: "არევა", readAgain: "განმარტების ჩვენება",
    choose: "ამირჩიე შენ", turn: "კარტის გადმობრუნება", boxBtn: "კარტების ყუთი" },
  en: { shuffle: "Swipe across the deck to shuffle the cards", fanOne: "The cards are fanned: drag one card up",
    fanThree: "Drag three cards up: past, present, future", speaking: "The cards are speaking…", flip: "Touch a card to turn it over",
    box: "The box of revealed cards", boxHint: "Every card you have drawn is kept here.", shuffleBtn: "Shuffle", readAgain: "Show the reading",
    choose: "Choose for me", turn: "Turn a card over", boxBtn: "Box of cards" },
  ru: { shuffle: "Проведи по колоде, чтобы перетасовать карты", fanOne: "Карты разложены веером: вытяни одну карту вверх",
    fanThree: "Вытяни три карты: прошлое, настоящее, будущее", speaking: "Карты говорят…", flip: "Коснись карты, чтобы перевернуть её",
    box: "Шкатулка открытых карт", boxHint: "Здесь хранятся все карты, которые ты уже открыл.", shuffleBtn: "Перетасовать", readAgain: "Показать толкование",
    choose: "Выбери за меня", turn: "Перевернуть карту", boxBtn: "Шкатулка карт" },
};
const ID = "tarot", N = 18, FAN = 9, EASE = "cubic-bezier(.2,.7,.1,1)";

export function createStage({ engine, B, ui }) {
  const tx = (k) => (TX[B.S.lang] || TX.en)[k];
  const { el } = B, sc = engine.scenes, P = sc.plates[ID];

  /* ── the table: a layer pinned to the painted deck (its centre follows the plate every frame) ── */
  const table = el("div", "tt"); table.setAttribute("aria-hidden", "true"); ui.layer.append(table);
  let cw = 0, ch = 0;
  const size = () => { cw = Math.round(Math.max(54, Math.min(innerWidth * .18, 92))); ch = Math.round(cw / .67);
    table.style.setProperty("--cw", cw + "px"); table.style.setProperty("--ch", ch + "px"); };
  size();
  B.preload && B.preload([B.BACK_IMG]);   // the ornate back: an <img> of the app's own asset (a url() in a CSS variable resolved against chamber.css and 404ed)
  function makeCard(i) {
    const c = el("div", "tt-card"), inn = el("div", "tt-in"), back = el("div", "tt-back"), face = el("div", "tt-face"), img = el("img");
    img.alt = ""; img.decoding = "async"; img.draggable = false; face.append(img);
    const bimg = el("img"); bimg.alt = ""; bimg.decoding = "async"; bimg.draggable = false; bimg.src = B.BACK_IMG; back.append(bimg);
    inn.append(back, face); c.append(inn); table.append(c);
    const o = { i, el: c, inn, img, x: 0, y: 0, r: 0, z: i, flipped: false, reversed: false, card: null };
    c.addEventListener("pointerdown", (e) => cardDown(e, o)); return o;
  }
  const cards = Array.from({ length: N }, (_, i) => makeCard(i));
  /* a card's place relative to the deck's centre (px), its turn (rad) and its layer; a transition of `dur` ms after `delay` */
  function place(o, { x = o.x, y = o.y, r = o.r, z = o.z, lift = 0 }, dur = 420, delay = 0) {
    Object.assign(o, { x, y, r, z }); const ms = B.reduced ? 1 : dur;
    o.el.style.transition = `transform ${ms}ms ${EASE} ${B.reduced ? 0 : delay}ms`;
    o.el.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) rotate(${r.toFixed(3)}rad) scale(${1 + lift * .06})`;
    o.el.style.zIndex = z;
    return new Promise((res) => setTimeout(res, ms + (B.reduced ? 0 : delay)));
  }
  const deckAt = (o, k) => place(o, { x: 0, y: -k * .9, r: 0, z: k }, 0);
  cards.forEach(deckAt);

  /* ── state ── */
  let mode = "deck", spread = B.S.spread === "three" ? "three" : "daily", order = cards.slice(), fan = [], picked = [], slots = [], reading = null, busy = false;
  /* every new deal (a reset, a shuffle) takes a new number: an animation of an older one, finishing late, changes nothing */
  let gen = 0;
  const need = () => (spread === "three" ? 3 : 1);
  const slotXY = (k) => ({ x: spread === "three" ? (k - 1) * cw * 1.14 : 0, y: -ch * .15 });

  /* ── HUD: spread switch, question, hint, the gesture's button, the box ── */
  const seg = el("div", "seg ch-seg"), qIn = el("input", "field ch-q"), hint = el("p", "ch-stage-hint"), act = el("button", "btn ghost ch-act"), boxBtn = el("button", "btn ghost ch-act tt-boxbtn", tx("boxBtn"));
  [["daily", "sDaily"], ["three", "sThree"]].forEach(([v, k]) => { const b = el("button", null, B.t(k)); b.type = "button"; b.dataset.v = v;
    b.addEventListener("click", () => { if (busy || spread === v) return; spread = v; B.S.spread = v; B.haptic.tap(); reset(); }); seg.append(b); });
  qIn.maxLength = 300; qIn.placeholder = B.t("questionPh"); act.type = boxBtn.type = "button";
  act.addEventListener("click", () => {   // every gesture has a button too (keyboard, screen readers, a tired hand)
    if (mode === "deck") shuffle();
    else if (mode === "fan" && !busy) { const free = fan.slice(); while (picked.length < need() && free.length) take(free.splice((Math.random() * free.length) | 0, 1)[0]); }
    else if (mode === "flip") { const c = slots.find((x) => !x.flipped); if (c) flip(c); }
    else if (mode === "read" && reading) showReading(); });
  boxBtn.addEventListener("click", openBox);
  hint.setAttribute("aria-live", "polite");
  ui.hud.append(seg, qIn, hint, act);
  const foot = el("div", "ch-hud-foot"); foot.append(boxBtn); ui.layer.append(foot);
  function syncHud() {
    seg.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === spread)));
    qIn.hidden = !(spread === "three" && (mode === "deck" || mode === "fan"));
    hint.textContent = mode === "deck" ? tx("shuffle") : mode === "fan" ? tx(spread === "three" ? "fanThree" : "fanOne") : mode === "wait" ? tx("speaking") : mode === "flip" ? tx("flip") : "";
    act.hidden = mode === "wait" || (mode === "read" && !reading); hint.hidden = !hint.textContent;
    act.textContent = mode === "deck" ? tx("shuffleBtn") : mode === "fan" ? tx("choose") : mode === "flip" ? tx("turn") : tx("readAgain");
    seg.hidden = mode === "wait" || mode === "flip";
    table.classList.toggle("waiting", mode === "wait");
  }

  /* ── shuffle: split the deck, riffle the halves back together, fan out ── */
  async function shuffle() {
    if (busy || (mode !== "deck" && mode !== "fan")) return; busy = true; B.haptic.soft(); ui.sound("shuffle");
    const g = ++gen;
    sc.clip(ID, "action");   // the station's shuffle clip over the painting, when it has one
    if (mode === "fan") await gather(g);
    if (g !== gen) return;
    const half = order.length >> 1;
    await Promise.all(order.map((c, i) => { const left = i < half, k = left ? i : i - half;
      return place(c, { x: (left ? -.62 : .62) * cw, y: -k * .9 - 4, r: left ? -.1 : .1, z: k }, 280, i * 8); }));
    const mixed = []; for (let i = 0; i < half; i++) { mixed.push(order[i]); if (order[half + i]) mixed.push(order[half + i]); }
    if (g !== gen) return;
    order = mixed;
    await Promise.all(order.map((c, i) => place(c, { x: (Math.random() - .5) * 3, y: -i * .9, r: (Math.random() - .5) * .03, z: i }, 260, i * 16)));
    if (g !== gen) return;
    B.haptic.tap();
    await fanOut(g);
  }
  async function fanOut(g) {
    fan = order.slice(-FAN).reverse(); mode = "fan"; syncHud();
    const R = cw * 2.9;
    await Promise.all(fan.map((c, i) => { const a = (i - (FAN - 1) / 2) * .15;
      return place(c, { x: Math.sin(a) * R, y: -ch * 1.18 + (1 - Math.cos(a)) * R, r: a, z: 40 + i }, 460, i * 40); }));
    if (g === gen) busy = false;   // the fan is open: cards can be drawn
  }
  async function gather(g = gen) {
    fan = []; mode = "deck"; syncHud();
    await Promise.all(order.map((c, i) => place(c, { x: 0, y: -i * .9, r: 0, z: i }, 380, i * 8)));
    return g === gen;
  }

  /* ── drawing: drag a fanned card up (or touch it) and it goes to the next slot; touching a slotted card turns it ── */
  let drag = null;
  function cardDown(e, o) {
    e.stopPropagation(); if (busy && mode !== "flip") return;
    if (mode === "deck") { drag = { kind: "shuffle", x: e.clientX, y: e.clientY }; }
    else if (mode === "fan" && fan.includes(o)) { drag = { kind: "pull", o, x: e.clientX, y: e.clientY, x0: o.x, y0: o.y, moved: false }; B.haptic.tap(); place(o, { lift: 1, z: 90 }, 120); }
    else if (mode === "flip" && slots.includes(o) && !o.flipped) { flip(o); return; }
    else return;
    try { o.el.setPointerCapture(e.pointerId); } catch {}
    const mv = (ev) => cardMove(ev), end = (ev) => { o.el.removeEventListener("pointermove", mv); o.el.removeEventListener("pointerup", end); o.el.removeEventListener("pointercancel", end); cardUp(ev); };
    o.el.addEventListener("pointermove", mv); o.el.addEventListener("pointerup", end); o.el.addEventListener("pointercancel", end);
  }
  function cardMove(e) {
    if (!drag || drag.kind !== "pull") return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    drag.moved = drag.moved || Math.hypot(dx, dy) > 8;
    const o = drag.o; o.el.style.transition = "none"; o.x = drag.x0 + dx; o.y = drag.y0 + dy;
    o.el.style.transform = `translate3d(${o.x}px, ${o.y}px, 0) rotate(${(o.r * .5).toFixed(3)}rad) scale(1.06)`;
  }
  function cardUp(e) {
    const d = drag; drag = null; if (!d) return;
    if (d.kind === "shuffle") { shuffle(); return; }
    const pulled = !d.moved || e.clientY - d.y < -36;
    if (pulled && picked.length < need()) take(d.o); else place(d.o, { x: d.x0, y: d.y0, z: d.o.z }, 280);
  }
  /* a swipe on the painting itself (the canvas) shuffles too */
  let sw = null;
  function down(e) { if (!busy && (mode === "deck" || mode === "fan")) sw = { x: e.clientX, y: e.clientY }; return true; }
  function move() { return true; }
  function up(e) { const s = sw; sw = null; if (s && (Math.abs(e.clientX - s.x) > 40 || Math.abs(e.clientY - s.y) > 60)) shuffle(); return true; }

  async function take(o) {
    const k = picked.length; picked.push(o); fan = fan.filter((x) => x !== o); B.haptic.soft(); ui.sound("pick");
    const s = slotXY(k); await place(o, { x: s.x, y: s.y - ch * .08, r: 0, z: 70 + k, lift: 1 }, 420); await place(o, { y: s.y }, 200);
    if (picked.length === need()) draw();
  }

  /* ── the server draws the cards; the slotted cards shimmer while it does ── */
  async function draw() {
    if (mode !== "fan") return;   // several cards may land at once: draw exactly one time
    busy = true; mode = "wait"; slots = picked.slice(); syncHud(); const g = gen;
    const rest = order.filter((c) => !slots.includes(c));
    await Promise.all(rest.map((c, i) => place(c, { x: 0, y: ch * .95 - i * .9, r: 0, z: i }, 380, i * 14)));   // the rest of the deck lies below
    rest.forEach((c) => c.el.classList.add("tt-rest"));
    try {
      const q = qIn.value.trim();
      const r = await B.api("POST", "/api/tarot/draw", { spread, question: spread === "three" && q ? q : null });
      if (g !== gen) return;   // the table was reset meanwhile
      reading = r; B.store.set("astro.chSeen.tarot", B.todayKey());
      if (r.repeated) B.toast(B.t("dailyDone"));
      await Promise.all(r.cards.map((c, i) => new Promise((res) => { const s = slots[i]; if (!s) return res();
        s.card = c; s.reversed = !!c.reversed; s.el.classList.toggle("rev", s.reversed);
        const src = B.TAROT_IMG[c.id]; if (!src) return res();
        s.img.onload = s.img.onerror = () => res(); s.img.src = src; })));
      mode = "flip"; busy = false; syncHud();
    } catch (e) { busy = false; B.showError(e); reset(); }
  }
  async function flip(o) {
    if (o.flipped) return; o.flipped = true; B.haptic.flip(); ui.sound("flip");
    o.el.classList.add("flipped");   // the 3D turn over the long edge, lifted (chamber.css)
    setTimeout(() => o.el.classList.add("shine"), B.reduced ? 0 : 520);
    if (slots.every((s) => s.flipped)) { mode = "read"; syncHud(); setTimeout(showReading, B.reduced ? 0 : 1300); }
  }

  /* ── the reading: ink on parchment, in the glass panel ── */
  async function showReading() {
    if (!reading) return;
    const box = el("div", "ch-parch ch-ink"), out = el("div", "cards-text"); B.renderTarotText(out, reading);
    const again = el("button", "btn wide", B.t("drawAgain")); again.type = "button";
    again.addEventListener("click", async () => { await ui.hidePanel(); reset(); });
    box.append(out); ui.panel([box, again]); ui.sound("reveal");
    requestAnimationFrame(() => box.classList.add("on"));
  }
  async function openBox() {
    B.haptic.tap(); ui.sound("pick"); const wrap = el("div", "ch-coll"), grid = el("div", "coll"), head = el("div", "sec-head");
    head.append(el("h2", null, tx("box")), el("span", null, "…")); wrap.append(head, el("p", "muted", tx("boxHint")), grid);
    ui.panel([wrap]);
    try { const r = await B.api("GET", "/api/tarot/collection"), owned = r.owned || {};
      head.lastChild.textContent = `${Object.keys(owned).length} / ${B.ARCANA.length}`;
      grid.replaceChildren(...B.ARCANA.map(([id]) => { const f = el("figure", owned[id] ? "" : "off"), img = el("img"); img.alt = ""; img.decoding = "async"; img.loading = "lazy";
        img.src = owned[id] && B.TAROT_IMG[id] ? B.TAROT_IMG[id] : B.BACK_IMG; f.append(img, el("figcaption", null, owned[id] ? B.cardName(id) : B.t("locked")));
        if (owned[id] > 1) f.append(el("b", null, `×${owned[id]}`)); return f; }));
    } catch (e) { B.showError(e); }
  }

  /* back to a fresh deck: the drawn faces are released */
  function reset() {
    reading = null; picked = []; fan = [];
    for (const c of cards) { c.flipped = false; c.reversed = false; c.card = null; c.el.classList.remove("flipped", "shine", "rev", "tt-rest"); c.img.removeAttribute("src"); }
    slots = []; busy = false; gen++; gather();
  }

  /* the table follows the painted deck (the camera's glide, the parallax) without a layout read per frame */
  let lx = null, ly = null, ls = null;
  const onResize = () => { size(); lx = null; }; addEventListener("resize", onResize);
  return {
    debug: () => { const mid = (c) => { const r = c.el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; };
      return { mode, busy, deck: sc.toScreen(ID, P.anchor[0], P.anchor[1]), fan: fan.map(mid), slots: slots.map(mid) }; },
    async start() { syncHud(); },
    down, move, up,
    update() {
      const p = sc.toScreen(ID, P.anchor[0], P.anchor[1]); if (!p) return;
      if (lx !== null && Math.abs(p.x - lx) < .3 && Math.abs(p.y - ly) < .3 && ls === p.scale) return;
      lx = p.x; ly = p.y; ls = p.scale; table.style.transform = `translate3d(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px, 0)`;
    },
    end() { sc.rest(ID); removeEventListener("resize", onResize); table.remove(); foot.remove(); ui.hud.replaceChildren(); },
  };
}

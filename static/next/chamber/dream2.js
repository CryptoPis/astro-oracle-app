/* The dream book (Room v2): veiled Medea at the glowing book on its lectern, a white owl beside it (room2/dream: a
   living video loop, station2.js the frame). The book (dream.json `book`) is where it happens:
     tell     she asks for the dream; a page slides up to write on (a quill, the dream in the person's words, 10-2000
              letters), and an inked "keep it in my book" to tick (the request's `save`)
     give     written: "hold the page to give it to the book" (the ghost hand; a gold ring fills on the page's seal)
     mist     the words dissolve and rise as silver mist out of the book (drawn on the scene's light, from the book);
              POST /api/dreams/analyze { text, save }
     meaning  the reading as new parchment pages on the scroll (the app's own dream fields: mood, title, symbols,
              interpretation, tags, advice), a reward glints
   The journal: a ribbon bookmark on the book opens the kept dreams as pages (GET /api/dreams; a swipe or the arrows turn
   them; a small wax seal deletes one, after a word of confirmation: DELETE /api/dreams/{id}). Moons: tell, give, meaning. */

const HOLD_NEED = 1500;
export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { hello: 0, tell: 0, give: 1, mist: 2, meaning: 3, done: 3, journal: 0 };
  let seal, qIn, ribbon;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "dream", px: "d2", steps: ["tell", "give", "meaning"], done: DONE, price: (s) => (["hello", "tell", "give"].includes(s) ? "dream" : null),
    hints: (s) => (s === "tell" ? { g: "tap", at: [qIn], k: "d2_h_tell", up: true } : s === "give" ? { g: "hold", at: [seal], k: "d2_h_give", up: true }
      : s === "done" ? { g: "tap", at: [ribbon], k: "d2_h_journal", wait: 8000 } : null),
    creatures: { owl: () => { S.play("breath"); S.speak("d2_owl"); } } });
  const host = S.el, play = S.play;

  /* the page: the quill, the dream, "keep it in my book", the seal to hold */
  const page = el("div", "x2-parch d2-page"), quill = el("span", "t2-quill"), keep = el("button", "d2-keep"), count = el("span", "d2-count");
  qIn = el("textarea", "t2-q d2-q"); qIn.maxLength = 2000; qIn.rows = 4; quill.innerHTML = S.ICON.quill; keep.type = "button";
  seal = el("button", "s2-orb d2-seal"); seal.type = "button";
  seal.innerHTML = '<svg viewBox="0 0 100 100" aria-hidden="true"><circle class="tr" cx="50" cy="50" r="48"/><circle class="fl" cx="50" cy="50" r="48"/></svg><i class="d2-mark"></i>';
  const foot = el("div", "d2-foot"); foot.append(keep, count);
  page.append(quill, qIn, foot, seal);
  ribbon = el("button", "d2-ribbon"); ribbon.type = "button";
  ribbon.innerHTML = '<svg viewBox="0 0 20 64" aria-hidden="true"><path d="M3 0h14v58l-7-7-7 7z"/><path class="ln" d="M5.5 4v44M14.5 4v44"/></svg>';
  /* the journal: one kept dream per page */
  const jr = el("div", "x2-parch d2-journal"), jPage = el("div", "d2-jpage"), jNav = el("div", "d2-jnav"), prev = el("button", "d2-turn", "‹"), next = el("button", "d2-turn", "›"), jPos = el("span", "d2-jpos");
  prev.type = next.type = "button"; jNav.append(prev, jPos, next); jr.append(jPage, jNav);
  host.append(ribbon, page, jr);

  let BK = { x: .3, y: .54, w: .66, h: .18 };
  S.onPlace((b, J, W, H) => {
    if (J.book) BK = J.book;
    const pw = Math.min(W - 24, 380); Object.assign(page.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
    Object.assign(jr.style, { width: pw + "px", left: (W - pw) / 2 + "px", maxHeight: Math.round(H * .62) + "px" });
    const r = S.at(BK.x + BK.w * .9, BK.y + BK.h * .02), rw = Math.max(16, S.wpx(.04));
    Object.assign(ribbon.style, { left: r.x - rw / 2 + "px", top: r.y + "px", width: rw + "px", height: rw * 3.2 + "px" });
  });

  /* ── the silver mist rising out of the book ── */
  const MIST = (() => { const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d");
    const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, "rgba(232,238,255,.6)"); gr.addColorStop(.5, "rgba(200,212,245,.2)"); gr.addColorStop(1, "rgba(190,200,240,0)");
    g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return c; })();
  let energy = 0, aim = 0, lastT = 0, wisps = [];
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    const dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t; energy += (aim - energy) * Math.min(1, dt * 1.8);
    if (energy < .01 && !wisps.length) return;
    const x0 = BK.x * aw, y0 = BK.y * ah, w = BK.w * aw, h = BK.h * ah;
    c.globalAlpha = Math.min(1, .22 * energy); c.drawImage(SP.cold, x0 + w * .1, y0 - h * .35, w * .8, h * 1.1);   // the pages glow silver
    if (still || S.lv.life === "static") return;
    if (energy > .2 && Math.random() < dt * (S.lv.life === "full" ? 10 : 5) * energy)
      wisps.push({ x: x0 + w * (.2 + .6 * Math.random()), y: y0 + h * .4, vx: (Math.random() - .5) * w * .1, s: .6 + Math.random() * .8, a: Math.random() * 6.3, t: 0, life: 2.2 + Math.random() * 1.2 });
    for (const p of wisps) { p.t += dt; p.y -= dt * h * (.32 + p.s * .22); p.x += (p.vx + Math.sin(p.a + p.t * 1.5) * w * .05) * dt; }
    wisps = wisps.filter((p) => p.t < p.life);
    for (const p of wisps) { const k = p.t / p.life, R = h * (.2 + k * .6) * p.s;   // thin, cold, gone before it reaches her
      c.globalAlpha = Math.sin(Math.PI * k) * .16 * energy; c.drawImage(MIST, p.x - R, p.y - R, R * 2, R * 2);
      c.globalAlpha = Math.sin(Math.PI * k) * .55 * energy; c.drawImage(SP.star, p.x - 2.5, p.y - 2.5, 5, 5); }
  });

  /* ── a) tell ── */
  const KEEP = "astro.d2Keep", keeping = () => B.store.get(KEEP) !== "0";
  function syncKeep() { keep.classList.toggle("on", keeping()); keep.setAttribute("aria-pressed", String(keeping())); }
  keep.addEventListener("click", () => { B.haptic.tap(); B.store.set(KEEP, keeping() ? "0" : "1"); syncKeep(); });
  function syncText() {
    const n = qIn.value.trim().length; count.textContent = n ? `${n} / 2000` : "";
    if (S.state === "tell" && n >= 10) S.setState("give"); else if (S.state === "give" && n < 10) S.setState("tell");
  }
  qIn.addEventListener("input", syncText);
  function tell(key) { page.classList.remove("gone", "dissolve"); page.classList.add("on"); S.setState("tell"); syncText(); if (key) S.speak(key); }

  /* ── b) give: hold the page's seal ── */
  let held = 0, holdAt = 0, tickT = 0, nextTick = 0, full = false, gen = 0;
  function holdStart() {
    if (S.state !== "give" || holdAt) return;
    if (document.activeElement === qIn) qIn.blur();
    S.calmError(); holdAt = performance.now(); host.classList.add("holding"); aim = .3;
    const tick = () => {
      const now = performance.now(); held += now - holdAt; holdAt = now;
      const p = Math.min(1, held / HOLD_NEED); seal.style.setProperty("--p", p); aim = .3 + .5 * p;
      if (now >= nextTick) { try { B.tg.HapticFeedback.selectionChanged(); } catch {} nextTick = now + 200 - 120 * p; }
      if (p >= 1 && !full) { full = true; seal.classList.add("full"); B.haptic.flip(); give(); return; }
      tickT = setTimeout(tick, 60);
    };
    tick();
  }
  function holdEnd() {
    if (!holdAt) return; clearTimeout(tickT); holdAt = 0; host.classList.remove("holding");
    if (!full) { aim = 0; S.speak("d2_holdMore"); }
  }
  /* ── c) the words dissolve into the book; d) the meaning ── */
  async function give(retryText) {
    const text = retryText || qIn.value.trim(), my = ++gen;
    clearTimeout(tickT); holdAt = 0; host.classList.remove("holding");
    S.setState("mist"); aim = 1; play("shimmer"); S.speak("d2_mist");
    page.classList.add("dissolve"); setTimeout(() => { if (my === gen) page.classList.add("gone"); }, B.reduced ? 0 : 1400);
    let r = null, err = null;
    try { [r] = await Promise.all([B.api("POST", "/api/dreams/analyze", { text, save: keeping() }), new Promise((res) => setTimeout(res, B.reduced ? 0 : 2600))]); }
    catch (e) { err = e; }
    if (my !== gen) return;
    full = false; held = 0; seal.classList.remove("full"); seal.style.setProperty("--p", 0); aim = .2;
    if (err) { qIn.value = text; page.classList.remove("dissolve", "gone"); S.setState("give"); S.oops(err, err.code === "daily_quota" ? null : () => give(text)); return; }
    qIn.value = ""; syncText(); play("reveal"); jCache = null;
    const a = r.analysis, head = el("div", "view-head");
    head.append(el("span", "label", a.mood), el("h2", null, a.title));
    S.setState("meaning"); S.speak("d2_meaning");
    S.openScroll([head, B.dreamBody(a)], { again: () => tell("d2_again"), againKey: "d2_againBtn", reward: r.charge });
    S.ritual();
  }
  S.onRolled(() => { if (S.state === "meaning") { S.setState("done"); aim = .15; } });
  for (const n of [seal]) { n.addEventListener("pointerdown", (e) => { e.preventDefault(); if (S.state !== "give") { if (S.state === "tell") S.speak("d2_short"); return; } try { n.setPointerCapture(e.pointerId); } catch {} holdStart(); });
    n.addEventListener("pointerup", holdEnd); n.addEventListener("pointercancel", holdEnd); n.addEventListener("contextmenu", (e) => e.preventDefault()); }
  seal.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && S.state === "give") { e.preventDefault(); holdStart(); held = HOLD_NEED; } });

  /* ── the journal: a ribbon opens the kept dreams as pages ── */
  let jCache = null, jAt = 0, jFrom = null;
  async function journal() {
    if (S.state === "mist") return;
    B.haptic.tap(); play("page"); jFrom = S.state; page.classList.remove("on"); S.setState("journal");
    jr.classList.add("on"); jPage.replaceChildren(el("p", "d2-jempty", "…"));
    try { if (!jCache) jCache = (await B.api("GET", "/api/dreams?limit=30")).items || []; }
    catch (e) { jr.classList.remove("on"); S.oops(e, () => journal()); return closeJournal(); }
    if (S.state !== "journal") return;
    jAt = 0; turn(0);
    if (!jCache.length) S.speak("d2_empty");
  }
  function turn(d) {
    if (!jCache || !jCache.length) { jPage.replaceChildren(el("p", "d2-jempty", T("d2_none"))); jPos.textContent = ""; prev.hidden = next.hidden = true; return; }
    jAt = Math.max(0, Math.min(jCache.length - 1, jAt + d)); const x = jCache[jAt];
    const head = el("div", "d2-jhead"), del = el("button", "d2-wax"); del.type = "button"; del.innerHTML = S.ICON.seal; del.setAttribute("aria-label", T("d2_delete"));
    head.append(el("small", null, B.fmtDate(new Date(x.created_at), { day: "numeric", month: "long" })), del);
    const body = el("div", "d2-jbody"); body.append(el("h3", null, x.title), el("p", "d2-jtext", x.text), B.dreamBody(x));
    del.addEventListener("click", () => confirmDelete(x, head));
    jPage.replaceChildren(head, body); jPage.scrollTop = 0; jPage.classList.remove("flip"); void jPage.offsetWidth; if (d) { jPage.classList.add("flip"); play("page"); }
    jPos.textContent = `${jAt + 1} / ${jCache.length}`; prev.hidden = next.hidden = false; prev.disabled = jAt === 0; next.disabled = jAt === jCache.length - 1;
  }
  function confirmDelete(x, head) {
    B.haptic.tap(); if (head.querySelector(".d2-ask")) return;
    const ask = el("span", "d2-ask"), yes = el("button", "d2-yes", T("d2_yes")), no = el("button", "d2-no", T("d2_no")); yes.type = no.type = "button";
    ask.append(T("d2_sure") + " ", yes, " · ", no); head.append(ask);
    no.addEventListener("click", () => ask.remove());
    yes.addEventListener("click", async () => {
      try { await B.api("DELETE", `/api/dreams/${x.id}`); jCache = jCache.filter((d) => d.id !== x.id); play("wipe"); S.speak("d2_gone"); turn(0); }
      catch (e) { ask.remove(); S.oops(e); }
    });
  }
  function closeJournal() {
    if (S.state !== "journal") return false;
    jr.classList.remove("on"); play("page");
    if (jFrom === "tell" || jFrom === "give") { page.classList.add("on"); S.setState(jFrom); syncText(); } else S.setState(jFrom === "meaning" ? "done" : jFrom || "done");
    return true;
  }
  ribbon.addEventListener("click", () => (S.state === "journal" ? closeJournal() : journal()));
  prev.addEventListener("click", () => { B.haptic.tap(); turn(-1); }); next.addEventListener("click", () => { B.haptic.tap(); turn(1); });
  let sx = null;
  jPage.addEventListener("pointerdown", (e) => { sx = e.clientX; }, { passive: true });
  jPage.addEventListener("pointerup", (e) => { if (sx == null) return; const d = e.clientX - sx; sx = null; if (Math.abs(d) > 50) turn(d < 0 ? 1 : -1); }, { passive: true });

  function calm() { gen++; clearTimeout(tickT); holdAt = 0; full = false; held = 0; aim = 0; energy = 0; wisps = []; host.classList.remove("holding");
    seal.classList.remove("full"); seal.style.setProperty("--p", 0); page.classList.remove("on", "dissolve", "gone"); jr.classList.remove("on"); }
  return S.face({
    async onShow() {
      calm(); syncKeep(); S.speak("d2_hello"); S.setState("hello");
      setTimeout(() => { if (S.state === "hello" && !host.hidden) tell(); }, B.reduced ? 500 : 2800);
    },
    onHide: calm,
    back: closeJournal,
    setTexts() { qIn.placeholder = T("d2_ph"); qIn.setAttribute("aria-label", T("d2_ph")); keep.textContent = T("d2_keep"); seal.setAttribute("aria-label", T("d2_seal"));
      ribbon.setAttribute("aria-label", T("d2_journal")); prev.setAttribute("aria-label", T("d2_prev")); next.setAttribute("aria-label", T("d2_next")); },
    extra: { get seal() { const r = seal.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; } },
  });
}

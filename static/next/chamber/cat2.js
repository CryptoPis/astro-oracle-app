/* The cat (knowledge/claude/ROOM_OBJECTS.md): a yes/no oracle on the moonlit sill. Its scene is its own Flow loop
   (static/next/media/cat-loop.*.mp4: the cat breathes, the tail sways, the moonstone shimmers, the candle flickers).
     ask     her line; the parchment: a question (typed, or kept in the heart), "Ask the cat", the questions left today.
             A tap on the cat itself asks too.
     think   the cat's eyes catch the light, a purr; the answer comes (POST /api/cat; never sooner than 1.4 s)
     answer  the moonstone glows for yes, the obsidian for no; the word in gold and one playful line (ct_yes0..3,
             ct_no0..3: the server only names which); "Ask another", or the cat curls up for the day
     sleep   three questions a day: come back tomorrow
   Free, no AI. The same typed question on the same day keeps its answer (the server remembers it). Moons: ask, answer. */

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { ask: 0, think: 1, answer: 2, sleep: 2 };
  let catBtn, gen = 0, left = 3, max = 3, T0 = [];
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "cat", px: "ct", steps: ["ask", "answer"], done: DONE,
    hints: (s) => (s === "ask" ? { g: "tap", at: [catBtn], k: "ct_h_ask", up: true } : null) });
  const host = S.el, play = S.play;

  /* the light: the cat's eyes while it thinks, then the moonstone (yes, cold silver-blue) or the obsidian (no, violet) */
  let P = { yes: { x: .345, y: .824 }, no: { x: .462, y: .829 }, eyes: [{ x: .486, y: .363 }, { x: .597, y: .374 }], r: .045 };
  const aim = { eyes: 0, yes: 0, no: 0 }, lit = { eyes: 0, yes: 0, no: 0 };
  let flash = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    for (const k of ["eyes", "yes", "no"]) lit[k] += (aim[k] - lit[k]) * (still ? 1 : .07);
    const fl = Math.max(0, 1 - (performance.now() - flash) / 1800), br = still ? 1 : .9 + .1 * Math.sin(t * 2.1);
    if (lit.eyes > .01) for (const e of P.eyes) {
      const R = P.r * .5 * aw * (1 + lit.eyes) * br; c.globalAlpha = Math.min(1, .8 * lit.eyes);
      c.drawImage(SP.light, e.x * aw - R, e.y * ah - R, R * 2, R * 2);
    }
    for (const k of ["yes", "no"]) if (lit[k] > .01) {
      const p = P[k], R = P.r * aw * (1.2 + 2.2 * lit[k] + 1.6 * fl) * br;
      c.globalAlpha = Math.min(1, .25 + .7 * lit[k] + .3 * fl); c.drawImage(k === "yes" ? SP.cold : SP.violet, p.x * aw - R, p.y * ah - R, R * 2, R * 2);
    }
    c.globalAlpha = 1;
  });

  /* the interface: a tap area over the cat; the answer word in gold; the parchment */
  catBtn = el("button", "ct-cat"); catBtn.type = "button";
  const word = el("p", "ct-word"), parch = el("div", "x2-parch ct-parch");
  word.setAttribute("aria-live", "polite");
  const q = el("input", "ct-q"); q.type = "text"; q.maxLength = 200; q.autocomplete = "off"; q.enterKeyHint = "send";
  host.append(catBtn, word, parch);
  let wordAt = { x: .5, y: .62 };
  S.onPlace((b, J, W) => {
    if (J.stones) P = J.stones;
    const c = J.cat || { x: .17, y: .3, w: .52, h: .5 }, a = S.at(c.x, c.y);
    Object.assign(catBtn.style, { left: a.x + "px", top: a.y + "px", width: S.wpx(c.w) + "px", height: c.h * b.ah + "px" });
    if (J.word) wordAt = J.word; const w = S.at(wordAt.x, wordAt.y); Object.assign(word.style, { left: w.x + "px", top: w.y + "px" });
    const pw = Math.min(W - 24, 360); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  const later = (ms, f) => { const my = gen; T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 250) : ms)); };
  const btn = (cls, key, f) => { const b = el("button", cls, T(key)); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(); }); return b; };
  const leftLine = () => el("p", "ct-left", T("ct_left", { n: left, max }));
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); }
  function quiet() { aim.eyes = aim.yes = aim.no = 0; word.classList.remove("on", "yes", "no"); }

  /* ── ask ── */
  function askView(keep) {
    gen++; quiet(); catBtn.disabled = false; S.setState("ask"); S.calmError();
    if (!keep) q.value = "";
    q.placeholder = T("ct_ph"); q.setAttribute("aria-label", T("ct_ph"));
    show([el("p", "ct-line", T("ct_intro")), q, btn("c2-go ct-go", "ct_ask", ask), leftLine(), el("p", "ct-note", T("ct_note"))]);
  }
  q.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); ask(); } });

  async function ask() {
    if (S.state !== "ask") return;
    if (left <= 0) return sleep();
    const my = ++gen, question = q.value.trim(); q.blur(); catBtn.disabled = true;
    S.setState("think"); parch.classList.remove("on"); S.speak("ct_think"); aim.eyes = 1;
    play("purr", { gain: .8 }); B.haptic.soft && B.haptic.soft();
    const t0 = performance.now();
    let r; try { r = await B.api("POST", "/api/cat", question ? { question } : {}); }
    catch (e) { if (my !== gen) return; catBtn.disabled = false; aim.eyes = 0;
      if (e.code === "cat_sleeps") { left = 0; return sleep(); }
      askView(true); q.value = question; S.oops(e, ask); return; }
    const wait = Math.max(0, 1400 - (performance.now() - t0));
    later(wait, () => { if (my === gen) answer(r); });
  }

  /* ── the answer ── */
  function answer(r) {
    left = r.left; max = r.max || max; const yes = r.answer === "yes";
    aim.eyes = 0; aim.yes = yes ? 1 : 0; aim.no = yes ? 0 : 1; flash = performance.now();
    play("chime"); B.haptic.ok && B.haptic.ok(); S.ritual(); S.setState("answer");
    word.textContent = T(yes ? "ct_yes" : "ct_no"); word.classList.remove("yes", "no"); word.classList.add("on", yes ? "yes" : "no");
    S.speak(r.repeat ? "ct_repeat" : `ct_${r.answer}${r.line}`);
    const nodes = [el("p", "ct-ans", T(`ct_${r.answer}${r.line}`).replace(/\|/g, " "))];
    if (r.repeat) nodes.push(el("p", "ct-note", T("ct_repeatLine")));
    nodes.push(left > 0 ? btn("c2-go ct-go", "ct_again", () => askView()) : el("p", "ct-line", T("ct_lastLine")), leftLine());
    later(900, () => { show(nodes); catBtn.disabled = left <= 0; });
  }
  function sleep() {
    gen++; quiet(); catBtn.disabled = true; S.setState("sleep"); S.speak("ct_sleeps");
    show([el("p", "ct-line", T("ct_sleepsLine")), el("p", "ct-note", T("ct_note"))]);
  }
  catBtn.addEventListener("click", () => { B.haptic.tap(); if (S.state === "ask") ask(); else if (S.state === "answer" && left > 0) askView(); });

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; parch.classList.remove("on"); quiet(); }
  return S.face({
    async onShow() {
      calm(); S.speak("ct_hello"); askView();
      try { const r = await B.api("GET", "/api/cat"); left = r.left; max = r.max || max; } catch { return; }
      if (S.state !== "ask") return;
      if (left <= 0) sleep(); else { const n = parch.querySelector(".ct-left"); if (n) n.replaceWith(leftLine()); }
    },
    onHide: calm,
    back: () => false,
    setTexts() { catBtn.setAttribute("aria-label", T("ct_cat")); q.placeholder = T("ct_ph"); q.setAttribute("aria-label", T("ct_ph")); },
  });
}

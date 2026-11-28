/* The crystal ball (Room v2), Medea's second station: she sits in her deep violet-black hood behind the glowing ball,
   a raven on the shelf. The scene lives (living.js): an AI-animated seamless video loop (room2/sphere/sphere.webm|mp4 over
   its first frame, the poster; LITE, Data Saver, reduced motion or a refused autoplay: the poster alone), fitted to the
   screen's width like the room, still (camera: false: what is laid over the glass stays on it). Her lines are whispers
   (the tarot's: short phrases, one line at a time, two at most) in the window at her side (sphere.json `say`), never
   over her hood. The ball's circle (sphere.json `ball`) is the interface:
     ask     she invites; a small parchment slides out: write the question, or keep it in the heart (its button), or
             simply lay the hands on the glass
     hold    press and hold the ball, one finger or two (two: faster): a gold ring fills round it, the mist inside
             swirls faster and brighter (drawn on the scene's light canvas, clipped to the glass, added to its light: it
             comes from inside), a low hum swells, the phone ticks quicker. Let go too soon: the ring waits where it is
     reveal  the ring full (the server is asked then: POST /api/sphere, its daily limit and reward as before), let go: a
             flash inside the glass, a soft chime; the answer's letters rise out of the mist over the ball and settle,
             glowing in its tone (yes warm gold, wait silver-violet, no deep red); she adds one line in that tone; the
             topic's advice unrolls on a small parchment under the ball's stand (sphere.json `answer`), a reward glints
     again   a touch on the glass: the letters sink, the parchment comes back for a new question. At the day's limit she
             says so softly and the glass dims (remembered for the day)
   The way: the tarot's ghost hand (gold line art) and its three moons here: question, hands, answer. Back closes the
   scene (main.js walks back into the room). */

const ICON = {
  back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.5 5.5L8 12l6.5 6.5"/></svg>',
  quill: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" aria-hidden="true"><path d="M19.5 4.5c-6 1-10 5.5-11.5 12l-1.5 3M8 16.5c3.5-.5 6.5-3 8-6.5"/></svg>',
};
const HOLD_NEED = 2400, IDLE = .14;
const TONES = { yes: ["255,226,160", "255,176,70"], wait: ["226,214,255", "160,128,250"], no: ["255,120,120", "190,20,40"] };   // the glow inside the glass: core, rim

function glowSprite(core, rim, size = 128) {   // a radial light in the answer's tone, drawn once and scaled
  const c = document.createElement("canvas"); c.width = c.height = size; const g = c.getContext("2d"), r = size / 2;
  const gr = g.createRadialGradient(r, r, 0, r, r, r); gr.addColorStop(0, `rgba(${core},.95)`); gr.addColorStop(.35, `rgba(${rim},.42)`); gr.addColorStop(1, `rgba(${rim},0)`);
  g.fillStyle = gr; g.fillRect(0, 0, size, size); return c;
}
function swirlSprite(size = 256) {   // the mist: soft violet wisps along four log spirals, brighter toward the middle
  const c = document.createElement("canvas"); c.width = c.height = size; const g = c.getContext("2d"), r = size / 2;
  g.translate(r, r); g.globalCompositeOperation = "lighter";
  for (let arm = 0; arm < 4; arm++) for (let k = 0; k < 70; k++) {
    const f = k / 70, a = arm * Math.PI / 2 + f * 4.2, d = r * (.08 + .86 * f), s = r * (.2 - .12 * f), x = Math.cos(a) * d, y = Math.sin(a) * d;
    const gr = g.createRadialGradient(x, y, 0, x, y, s); gr.addColorStop(0, `rgba(${210 - 50 * f | 0},${170 - 90 * f | 0},255,${.11 * (1 - f * .7)})`); gr.addColorStop(1, "rgba(120,60,220,0)");
    g.fillStyle = gr; g.fillRect(x - s, y - s, s * 2, s * 2);
  }
  return c;
}

export function createSphere2({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el, play = (n, o) => sound && sound.play(n, o);
  const s2 = el("div", "s2"); s2.id = "chSphere"; s2.hidden = true; s2.setAttribute("role", "dialog"); s2.setAttribute("aria-modal", "true");
  /* the price at the start ("free today" for the day's first question, then the server's price) and "not enough coins" */
  const purse = St.needCoins({ B, T, host: s2, play }), tag = St.priceTag({ B, T, host: s2, onShort: (d) => purse.open(d) });
  const spent = (c) => { const n = c && c.charged; if (!(n > 0)) return null; const g = el("span", "t2-spent", `−${n}`); g.setAttribute("aria-label", T("x2_coinsAria", { n: -n })); return g; };
  root.append(s2);
  const lv = L.createLiving({ B, V, name: "sphere", life, host: s2, conn, camera: false, lazy: true });   // no drift: the light stays on the glass; its poster only until it opens
  const touch = el("div", "t2-touch"), dim = el("i", "s2-dim"), ans = el("p", "s2-ans"), orb = el("button", "s2-orb");
  const say = el("p", "t2-say"), back = el("button", "t2-back"), parch = el("div", "t2-ask s2-ask"), adv = el("div", "s2-adv");
  orb.type = back.type = "button"; back.innerHTML = ICON.back; say.setAttribute("aria-live", "polite"); ans.setAttribute("aria-live", "polite");
  orb.innerHTML = '<svg viewBox="0 0 100 100" aria-hidden="true"><circle class="tr" cx="50" cy="50" r="48"/><circle class="fl" cx="50" cy="50" r="48"/></svg>';
  dim.setAttribute("aria-hidden", "true");
  s2.append(touch, dim, ans, orb, say, parch, adv, back);
  /* /next: the tip's centre, kept so the whole tip stays on screen (10 px from each edge) */
  const tipX = (tip, box, r) => { tip.style.left = "0px"; const W = box.clientWidth, w = Math.min(tip.offsetWidth, W - 20); return Math.max(10 + w / 2, Math.min(W - 10 - w / 2, r.left + r.width / 2)); };
  const tip = el("p", "t2-tip"); tip.setAttribute("aria-hidden", "true"); s2.append(tip);
  let tipT = 0;
  function showTip(node, text) { clearTimeout(tipT); Object.assign(tip.style, { whiteSpace: "", maxWidth: "" }); tip.textContent = text; const r = node.getBoundingClientRect();
    Object.assign(tip.style, { left: tipX(tip, s2, r) + "px", top: r.bottom + 8 + "px" }); tip.classList.add("on"); L.clampTip(tip); }
  function hideTip(ms = 0) { clearTimeout(tipT); tipT = setTimeout(() => tip.classList.remove("on"), ms); }

  /* the question's parchment: a line, the quill, the text, and the button that keeps it in the heart (or, written, goes on) */
  const qLabel = el("p", "s2-qlabel"), qIn = el("textarea", "t2-q"), keep = el("button", "s2-keep"), quill = el("span", "t2-quill");
  qIn.maxLength = 200; qIn.rows = 2; keep.type = "button"; quill.innerHTML = ICON.quill; parch.append(quill, qLabel, qIn, keep);
  const syncKeep = () => { keep.textContent = T(qIn.value.trim() ? "s2_qDone" : "s2_qKeep"); };
  qIn.addEventListener("input", () => { syncKeep(); hideHint(); hintLater(5000); }); qIn.addEventListener("blur", () => hintLater());
  keep.addEventListener("click", () => { B.haptic.tap(); play("page"); toHands(); });

  /* ── the glass's place follows the painting's box ── */
  let BALL = { x: .507, y: .652, r: .178 }, R = 60;
  function place() {
    const b = lv.box; if (!b.aw) return; const J = lv.json || {};
    if (J.ball) BALL = J.ball;
    const cx = b.ax + BALL.x * b.aw, cy = b.ay + BALL.y * b.ah, W = s2.clientWidth, H = s2.clientHeight; R = BALL.r * b.aw;
    const at = (n, k) => Object.assign(n.style, { left: cx - R * k + "px", top: cy - R * k + "px", width: R * 2 * k + "px", height: R * 2 * k + "px" });
    at(orb, 1.12); at(dim, 1.5);
    Object.assign(ans.style, { left: cx + "px", top: cy + "px", width: Math.min(W - 24, R * 2.7) + "px" }); s2.style.setProperty("--fs", Math.max(17, Math.min(26, R * .25)) + "px");
    const a = J.answer || { y: .855, w: .74 }, aw = Math.min(W - 24, b.aw * a.w);
    Object.assign(adv.style, { left: (W - aw) / 2 + "px", width: aw + "px", top: Math.min(b.ay + a.y * b.ah, H - 150) + "px" });
    const z = J.say || { x: .03, y: .21, w: .33 };   // her lines: never over her hood
    Object.assign(say.style, { left: Math.max(16, b.ax + b.aw * z.x) + "px", top: Math.max(b.ay + b.ah * z.y, L.safeTop() + 64) + "px", width: Math.min(W - 32, b.aw * z.w) + "px" });
  }
  addEventListener("resize", () => { if (!s2.hidden) requestAnimationFrame(place); });

  /* ── her voice: a whisper (the tarot's): short phrases ("|"), one line at a time, two at most ── */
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
  let state = "off";
  function setState(s) { state = s; s2.dataset.state = s; moonsTo(s); hideHint(); hintLater(); tag.set(["hello", "ask", "hold"].includes(s) ? "sphere" : null); }

  /* ── the moons: question, hands, answer ── */
  const STEPS = ["ask", "hold", "answer"], DONE = { ask: 0, hold: 1, reveal: 2, limit: 2, answer: 3 };
  const moons = el("div", "t2-moons"); moons.setAttribute("aria-hidden", "true"); s2.append(moons);
  STEPS.forEach((k, i) => {   // new, half, full
    const f = i / 2, m = el("i", "t2-moon"); m.dataset.k = k;
    const lit = f === 1 ? '<circle class="l" cx="12" cy="12" r="9"/>' : f ? '<path class="l" d="M12 3A9 9 0 0 1 12 21A0 9 0 0 1 12 3Z"/>' : "";
    m.innerHTML = `<svg viewBox="0 0 24 24"><circle class="o" cx="12" cy="12" r="9"/>${lit}</svg>`; moons.append(m);
  });
  function moonsTo(s) { const n = DONE[s] || 0; [...moons.children].forEach((m, i) => m.classList.toggle("done", i < n)); }
  let moonT = 0;
  moons.addEventListener("pointerdown", (e) => { const m = e.target.closest(".t2-moon"); if (!m) return; clearTimeout(moonT);
    moonT = setTimeout(() => { B.haptic.tap(); showTip(m, T("s2_s_" + m.dataset.k)); }, 480); });
  for (const ev of ["pointerup", "pointercancel", "pointerleave"]) moons.addEventListener(ev, () => { clearTimeout(moonT); hideTip(1400); });
  moons.addEventListener("contextmenu", (e) => e.preventDefault());

  /* ── the ghost hand (the tarot's): the first 3 rituals at each step, then only after 5 s untouched; three rounds, then it rests ── */
  const RITUALS = "astro.s2Rituals", teaching = () => (+B.store.get(RITUALS) || 0) < 3;
  const hint = el("div", "t2-hint"), hand = el("i", "t2-hand"), hcap = el("p", "t2-hcap"); hint.setAttribute("aria-hidden", "true");
  hand.innerHTML = '<b class="t2-hdot"></b><svg class="t2-hring" viewBox="0 0 100 100"><circle cx="50" cy="50" r="44"/></svg>'
    + '<svg class="t2-hsvg" viewBox="0 0 64 80"><path d="M16 44V11a6 6 0 0 1 12 0v21c0-3 2.4-5 5-5s5 2 5 5v2c0-3 2.4-5 5-5s5 2 5 5v3c0-2.6 2.1-4.5 4.5-4.5S57 34.4 57 37v15c0 10.5-7.5 19-18.5 19h-5c-6.5 0-10.5-2.5-14.5-8L5.5 49c-1.9-2.7-1.3-6.2 1.3-7.7s6-.8 7.8 1.7z"/><path class="t2-hk" d="M28 32v6M38 34v5M48 37v4"/></svg>';
  hint.append(hand, hcap); s2.append(hint);
  const HINT = {
    ask: () => ({ g: "tap", at: [parch], k: "s2_h_ask" }),
    hold: () => ({ g: "hold", at: [orb], k: "s2_h_hold" }),
    answer: () => ({ g: "tap", at: [orb], k: "s2_h_again", fy: .86, up: true, wait: 9000 }),   // the answer is read first; its words over the glass (the advice lies under it)
  };
  let hintT = 0, hintOn = null, finger = false;
  function hintLater(ms) {
    clearTimeout(hintT); if (s2.hidden || !HINT[state]) return;
    hintT = setTimeout(showHint, ms != null ? ms : HINT[state]().wait || (teaching() ? 1500 : 5000));
  }
  function showHint() {
    const h = !s2.hidden && HINT[state] && HINT[state]();
    if (!h || finger || document.activeElement === qIn) return;
    hintOn = { ...h, n: 0 }; hcap.textContent = T(h.k); hint.classList.add("on"); demo();
  }
  function demo() {
    const h = hintOn; if (!h) return;
    if (h.n >= h.at.length * 3) { hideHint(); return hintLater(h.wait || 5000); }
    const node = h.at[h.n++ % h.at.length], r = node.getBoundingClientRect(), Rr = s2.getBoundingClientRect();
    const x = r.left + r.width / 2 - Rr.left, y = r.top + r.height * (h.fy || .5) - Rr.top, cy = h.up || y + 66 > Rr.height - 26 ? r.top - Rr.top - 30 : y + 66;
    Object.assign(hand.style, { left: x + "px", top: y + "px" }); Object.assign(hcap.style, { left: x + "px", top: cy + "px" });
    hand.className = "t2-hand"; void hand.offsetWidth; hand.className = "t2-hand g-" + h.g;
  }
  hand.addEventListener("animationend", (e) => { if (e.target === hand) demo(); });
  function hideHint() { clearTimeout(hintT); hintOn = null; hint.classList.remove("on"); hand.className = "t2-hand"; }
  s2.addEventListener("pointerdown", () => { finger = true; hideHint(); }, true);
  for (const ev of ["pointerup", "pointercancel"]) s2.addEventListener(ev, () => { finger = false; hintLater(teaching() ? 3000 : 5000); }, true);
  s2.addEventListener("keydown", () => { hideHint(); hintLater(5000); }, true);

  /* ── the light inside the glass: the mist turns (faster as the hands warm it), a glow, the flash, the answer's tone ── */
  const SW = swirlSprite(), TONE_S = Object.fromEntries(Object.entries(TONES).map(([k, [c, r]]) => [k, glowSprite(c, r)])), FLASH = glowSprite("255,255,255", "220,200,255");
  let energy = IDLE, aim = IDLE, spin = 0, lastT = 0, flashAt = -1e9, tone = null, toneA = 0;
  lv.onDraw((c, t, { aw, ah, off, S, still }) => {
    const dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t;
    energy += (aim - energy) * Math.min(1, dt * (aim > energy ? 2.2 : 1.1)); toneA += ((tone ? 1 : 0) - toneA) * Math.min(1, dt * .8);
    if (!still) spin += dt * (.18 + 4.2 * energy * energy);
    const [ox, oy] = off("plate"), x = BALL.x * aw + ox, y = BALL.y * ah + oy, r = BALL.r * aw, e = energy;
    c.save(); c.beginPath(); c.arc(x, y, r * .965, 0, Math.PI * 2); c.clip(); c.translate(x, y);
    c.save(); c.globalAlpha = Math.min(1, .1 + .75 * e); c.rotate(spin); c.drawImage(SW, -r * 1.15, -r * 1.15, r * 2.3, r * 2.3);
    c.globalAlpha = Math.min(1, .5 * e); c.rotate(-spin * 2.8 + 1.3); c.drawImage(SW, -r * .8, -r * .8, r * 1.6, r * 1.6); c.restore();   // a smaller wisp, the other way
    c.globalAlpha = .45 * e; c.drawImage(S.violet, -r, -r, r * 2, r * 2);
    if (toneA > .01 && TONE_S[tone || "wait"]) { c.globalAlpha = toneA * (still ? .5 : .42 + .1 * Math.sin(t * 1.4)); c.drawImage(TONE_S[tone || "wait"], -r * 1.05, -r * 1.05, r * 2.1, r * 2.1); }
    const k = (performance.now() - flashAt) / 1100;
    if (k >= 0 && k < 1) { c.globalAlpha = Math.sin(Math.PI * Math.min(1, k * 3)) * (1 - k) * .95; c.drawImage(FLASH, -r * 1.1, -r * 1.1, r * 2.2, r * 2.2); }
    c.restore();
    if (e > IDLE + .05) { c.globalAlpha = .22 * (e - IDLE); c.drawImage(S.violet, x - r * 2, y - r * 2, r * 4, r * 4); }   // the room catches its light
  });

  /* ── a) the question ── */
  function invite(key) {
    qIn.value = ""; syncKeep(); parch.classList.add("on"); setState("ask"); speak(key);
  }
  function toHands() {
    if (state !== "ask") return; if (document.activeElement === qIn) qIn.blur();
    parch.classList.remove("on"); setState("hold"); speak("s2_hold");
  }
  /* ── b) the hands on the glass: one finger or two ── */
  const fingers = new Set();
  let held = 0, holdAt = 0, tickT = 0, nextTick = 0, hum = null, full = false, pending = null, result = null;
  function holdStart() {
    if (state !== "hold" || holdAt) return;
    holdAt = performance.now(); s2.classList.add("holding"); hum = sound && sound.hum ? sound.hum() : null;
    const tick = () => {
      const now = performance.now(), rate = fingers.size >= 2 ? 1.5 : 1; held += (now - holdAt) * rate; holdAt = now;
      const p = Math.min(1, held / HOLD_NEED); orb.style.setProperty("--p", p); aim = .3 + .7 * p; if (hum) hum.set(p);
      if (now >= nextTick) { try { B.tg.HapticFeedback.selectionChanged(); } catch {} nextTick = now + 190 - 120 * p; }
      if (p >= 1 && !full) { full = true; orb.classList.add("full"); B.haptic.flip(); ask(); speak("s2_letGo"); }
      tickT = setTimeout(tick, 60);
    };
    tick();
  }
  function holdEnd() {
    if (!holdAt) return; clearTimeout(tickT); holdAt = 0; s2.classList.remove("holding"); if (hum) { hum.stop(); hum = null; }
    if (full) return reveal();
    aim = IDLE + .1; speak("s2_holdMore");   // the ring waits where it is
  }
  function ask() {
    const question = qIn.value.trim() || null;
    pending = B.api("POST", "/api/sphere", { question }).then((r) => { result = r; return r; }).catch((e) => ({ error: e }));
  }
  /* ── c) the answer rises out of the mist ── */
  async function reveal() {
    setState("reveal"); flashAt = performance.now(); aim = .55; B.haptic.flip(); play("chime");
    const [r] = await Promise.all([pending, new Promise((res) => setTimeout(res, B.reduced ? 0 : 700))]); pending = null;
    if (state !== "reveal") return;
    full = false; held = 0; orb.classList.remove("full"); orb.style.setProperty("--p", 0);
    if (!r || r.error) { aim = IDLE; const e = r && r.error;
      if (e && e.code === "daily_quota") return limit();
      if (e && e.code === "not_enough_coins") { setState("hold"); speak("x2_e_coins"); purse.open(e.detail); return; }   // her parchment
      B.showError(e || new Error("sphere")); setState("hold"); return; }
    tone = TONES[r.tone] ? r.tone : "wait"; aim = .3; B.store.set("astro.chSeen.sphere", B.todayKey());
    ans.dataset.tone = tone; ans.classList.remove("off"); let i = 0;
    ans.replaceChildren(...r.answer.split(/\s+/).flatMap((w, k) => {   // each letter rises on its own, a word never breaks
      const span = el("span", "w"); for (const ch of Array.from(w)) { const c = el("span", "c", ch); c.style.setProperty("--i", i++); span.append(c); }
      return k ? [document.createTextNode(" "), span] : [span]; }));
    ans.setAttribute("aria-label", r.answer);
    setTimeout(() => { if (state === "reveal") speak("s2_t_" + tone); }, 900);
    setTimeout(() => { if (state === "reveal") showAdvice(r); }, B.reduced ? 0 : 1900);
  }
  function showAdvice(r) {
    adv.replaceChildren();
    if (r.advice) adv.append(el("p", "s2-advtxt", r.advice));
    const sp = spent(r.charge); if (sp) adv.append(sp);   // a paid question: a quiet ink mark
    if (adv.childNodes.length) { adv.classList.add("on"); play("page"); }
    setState("answer"); B.store.set(RITUALS, String((+B.store.get(RITUALS) || 0) + 1));   // a ritual completed
  }
  /* ── d) again: a touch on the glass; the day's limit: the glass dims ── */
  function again() {
    if (state !== "answer") return; B.haptic.tap(); play("wipe");
    ans.classList.add("off"); adv.classList.remove("on"); tone = null; aim = IDLE;
    setTimeout(() => { if (state === "ask") ans.replaceChildren(); }, 900);
    invite("s2_again");
  }
  /* leaving: the hands lifted without an answer, the glass cleared; she greets again next time (unless it is tired) */
  function calm() {
    fingers.clear(); clearTimeout(tickT); holdAt = 0; full = false; held = 0; pending = null; s2.classList.remove("holding"); if (hum) { hum.stop(); hum = null; }
    orb.classList.remove("full"); orb.style.setProperty("--p", 0); ans.replaceChildren(); adv.classList.remove("on"); parch.classList.remove("on");
    tone = null; aim = state === "limit" ? 0 : IDLE; sayGen++; sayT.forEach(clearTimeout); say.replaceChildren();
    if (state !== "limit") { state = "off"; s2.dataset.state = "off"; }
  }
  let limitSaid = 0;
  function limit() {
    B.store.set("astro.s2Limit", B.todayKey()); s2.classList.add("dim"); aim = 0; tone = null; parch.classList.remove("on");
    setState("limit"); speak("s2_limit"); limitSaid = performance.now();
  }

  orb.addEventListener("pointerdown", (e) => {
    e.preventDefault(); if (state === "ask") toHands();
    if (state !== "hold") return; fingers.add(e.pointerId); try { orb.setPointerCapture(e.pointerId); } catch {}
    holdStart();
  });
  const lift = (e) => { if (!fingers.delete(e.pointerId)) return; if (!fingers.size) holdEnd(); };
  orb.addEventListener("pointerup", lift); orb.addEventListener("pointercancel", lift);
  orb.addEventListener("click", () => {
    if (state === "answer") again();
    else if (state === "limit" && performance.now() - limitSaid > 4000) { limitSaid = performance.now(); speak("s2_limit"); }
  });
  orb.addEventListener("contextmenu", (e) => e.preventDefault());
  orb.addEventListener("keydown", (e) => { if (e.key !== "Enter" && e.key !== " ") return; e.preventDefault();   // the keyboard: a press stands for the hold
    if (state === "ask") toHands(); if (state === "hold") { holdStart(); held = HOLD_NEED; setTimeout(() => { if (holdAt) holdEnd(); }, 200); } else orb.click(); });

  /* ── Medea and the raven: a tap on her, a whisper; on the raven, a caw ── */
  let whisper = 0;
  touch.addEventListener("click", (e) => {
    const p = lv.toArt(e.clientX, e.clientY), h = lv.hitAt(p.x, p.y); if (!h) return;
    if (h.id === "woman") { speak("s2_whisper" + (whisper++ % 3 + 1)); play("breath"); }
    if (h.id === "raven") play("raven", { gain: .5, pan: .5 });
  });
  back.addEventListener("click", () => { B.haptic.tap(); if (!purse.close()) onClose(); });   // the same path as Telegram's Back
  lv.ready.then((ok) => { if (ok) place(); });
  let turn = 0;   // show/hide in flight: a later one wins
  const pre = St.primer(s2, lv, place);

  function setTexts() {
    s2.setAttribute("aria-label", T("st_sphere")); back.setAttribute("aria-label", T("toRoom")); orb.setAttribute("aria-label", T("s2_orb"));
    qLabel.textContent = T("s2_qLabel"); qIn.placeholder = T("s2_qPh"); qIn.setAttribute("aria-label", T("s2_qLabel")); syncKeep();
  }
  setTexts();

  let giveBack = null;
  return {
    el: s2, ready: lv.ready, setTexts, living: lv,
    get state() { return state; }, get open() { return !s2.hidden && !pre.on; }, prime: () => pre.prime(), get hint() { return hintOn && hintOn.k; },
    get ball() { const r = orb.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, r: r.width / 2.24 }; },   // scripts
    async show() {
      if (!s2.hidden && !pre.take()) return; s2.hidden = false; lv.show(); await lv.ready; place();
      if (sound && sound.setScene) sound.setScene("sphere");
      const tired = B.store.get("astro.s2Limit") === B.todayKey();
      if (tired) { if (state !== "limit") limit(); }
      else if (state === "off" || state === "limit") { s2.classList.remove("dim"); speak("s2_hello"); setState("hello");
        setTimeout(() => { if (state === "hello" && !s2.hidden) invite("s2_ask"); }, 2400); }
      const my = ++turn;
      await St.cut.cover(lv.bar, s2.parentElement, B.reduced);   // the zoomed room fades to the bar colour
      if (my !== turn) return;   // Back already
      s2.classList.add("on");   // at once, under the colour
      await St.cut.reveal(B.reduced);   // the scene comes out of the colour
      if (my !== turn) return;
      lv.go();   // its video only now, once it can play on
      { const prev = document.activeElement; s2.tabIndex = -1; try { s2.focus({ preventScroll: true }); } catch {}   // focus goes in, and back out on hide
        giveBack = () => { if (prev && prev !== document.body && prev.isConnected) { try { prev.focus({ preventScroll: true }); } catch {} } giveBack = null; }; }
      hintLater();
    },
    back() { return purse.close(); },
    /* under: shows the room (main.js), called once the colour covers the scene */
    async hide(under) {
      if (s2.hidden) { if (under) under(); return; }
      const my = ++turn, seen = !pre.take();   // only primed (laid out unseen): nothing to fade
      if (sound && sound.setScene) sound.setScene("room");
      hideTip(); hideHint(); calm(); purse.close();
      if (seen) await St.cut.cover(lv.bar, s2.parentElement, B.reduced);   // the scene fades to its bar colour
      s2.classList.remove("on"); s2.hidden = true; lv.hide();
      if (under) under();   // the room, at once, under the colour
      if (giveBack) giveBack();
      if (seen && my === turn) await St.cut.reveal(B.reduced);   // then the room's own walk out, out of the colour
    },
    setLife(level) { lv.setLife(level); },
    dispose() { lv.dispose(); s2.remove(); },
  };
}

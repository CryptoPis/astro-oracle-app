/* The black candle (Room v2), the astrologer: hooded Medea, a finger to her lips, the tall black candle burning at her
   side, the raven above (room2/advisor: a living video loop, station2.js the frame). A candlelit conversation, not a chat:
     ask     a small parchment at the bottom with a quill: the question is written there (Enter or the quill sends it);
             under it 2-3 inked suggestions (the reading's follow_ups, the first time a few of the app's own questions)
     wait    POST /api/advisor { message, history (the last 8 turns, the app's own S.chat: the panel and the scene share
             one conversation) }: the candle's flame flares (drawn on the scene's light, on the flame), she says "..."
     answer  her first words as a whisper beside her; the whole answer readable on a dark translucent panel with
             parchment edges over the table (it scrolls), earlier exchanges fading upward over it
   messages_left: a row of small candles on the parchment, one goes out with each question; the day's last: she says
   goodnight until tomorrow and the parchment rests (the 429 daily_quota the same). Moons: ask, wait, answer. */

const MAX = 15;   // the server's AI_DAILY_CAPS["advisor"]: questions a day
export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { hello: 0, ask: 0, wait: 1, answer: 3, limit: 3 };
  let qIn, chipsEl;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "advisor", px: "a2", steps: ["ask", "wait", "answer"], done: DONE, price: (s) => (["hello", "ask"].includes(s) ? "advisor" : null),
    hints: (s) => (s === "ask" ? { g: "tap", at: [qIn], k: "a2_h_ask", up: true }
      : s === "answer" && chipsEl.firstChild ? { g: "tap", at: [chipsEl.firstChild], k: "a2_h_follow", up: true, wait: 9000 } : null) });
  const host = S.el, play = S.play;

  /* the writing parchment: the candles left, the suggestions, the quill and the line */
  const parch = el("div", "x2-parch a2-write"), lights = el("div", "a2-lights"), quill = el("button", "a2-quill"), line = el("div", "a2-line");
  chipsEl = el("div", "a2-chips"); qIn = el("textarea", "t2-q a2-q"); qIn.rows = 1; qIn.maxLength = 500; quill.type = "button"; quill.innerHTML = S.ICON.quill;
  line.append(qIn, quill); parch.append(lights, chipsEl, line);
  const panel = el("div", "x2-panel a2-panel"); panel.setAttribute("aria-live", "polite"); panel.tabIndex = 0;
  host.append(panel, parch);

  let FL = { x: .112, y: .497, r: .045 };
  S.onPlace((b, J, W, H) => {
    if (J.flame) FL = J.flame;
    const pw = Math.min(W - 24, 380); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
    const a = J.answer || { y: .55, w: .9 }, aw = Math.min(W - 24, b.aw * a.w), bottom = parseFloat(getComputedStyle(parch).bottom) || 14;
    const top = Math.max(b.ay + a.y * b.ah, 120), low = H - bottom - parch.offsetHeight - 10;
    Object.assign(panel.style, { left: (W - aw) / 2 + "px", width: aw + "px", top: top + "px", maxHeight: Math.max(120, low - top) + "px" });
  });
  const relayout = () => requestAnimationFrame(S.place);

  /* ── the flame: it flares while she listens to the stars ── */
  let energy = 0, aim = 0, lastT = 0;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    const dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t; energy += (aim - energy) * Math.min(1, dt * (aim > energy ? 3 : 1.2));
    if (energy < .01) return;
    const x = FL.x * aw, y = FL.y * ah, r = FL.r * aw, f = still ? 1 : 1 + .16 * Math.sin(t * 9.1) + .1 * Math.sin(t * 15.7 + 1) + .08 * Math.sin(t * 3.3);
    c.globalAlpha = Math.min(1, energy * f); c.drawImage(SP.light, x - r * 2.4 * f, y - r * 4 * f, r * 4.8 * f, r * 6 * f);   // the flame, taller
    c.globalAlpha = Math.min(1, .55 * energy); c.drawImage(SP.light, x - r * 8, y - r * 7, r * 16, r * 14);                        // its light on the room
  });

  /* ── the candles left today ── */
  const LEFT = "astro.a2Left";
  const leftNow = () => { try { const v = JSON.parse(B.store.get(LEFT) || "null"); return v && v.d === B.todayKey() ? v.n : MAX; } catch { return MAX; } };
  function candles(n, going) {
    lights.replaceChildren(...Array.from({ length: MAX }, (_, i) => { const c = el("i", "a2-c" + (i < n ? " on" : "") + (going && i === n ? " out" : "")); return c; }));
    lights.setAttribute("aria-label", T("a2_left", { n })); lights.title = T("a2_left", { n });
  }
  function setLeft(n) { B.store.set(LEFT, JSON.stringify({ d: B.todayKey(), n })); }

  /* ── the conversation: the app's own (S.chat), the last 8 turns go with each question ── */
  const chat = () => (B.S.chat = B.S.chat || []);
  function suggestions(list) {
    chipsEl.replaceChildren(...list.slice(0, 3).map((q) => { const b = el("button", "a2-chip", q); b.type = "button";
      b.addEventListener("click", () => { B.haptic.tap(); send(q); }); return b; }));
    relayout();
  }
  function thread() {   // the exchanges on the dark panel: the latest whole, the earlier fading upward
    const c = chat(), pairs = [];
    for (let i = 0; i < c.length; i++) if (c[i].role === "user" && c[i + 1] && c[i + 1].role === "assistant") pairs.push([c[i].text, c[i + 1].text]);
    panel.replaceChildren(...pairs.slice(-4).map(([q, a], i, all) => { const ex = el("div", "a2-ex" + (i < all.length - 1 ? " old" : ""));
      ex.append(el("p", "a2-uq", q), el("p", "a2-ans", a)); return ex; }));
    panel.classList.toggle("on", pairs.length > 0);
    const last = panel.lastElementChild; if (last) requestAnimationFrame(() => { panel.scrollTop = last.offsetTop - 8; });
  }
  /* her first words, whispered: the first sentence, in two short phrases */
  function teaser(a) {
    let s = String(a).split(/(?<=[.!?…])\s/)[0].trim(); if (s.length > 96) s = s.slice(0, 90).replace(/\s+\S*$/, "") + "…";
    const mid = s.search(/[,;:—–]\s/); return mid > 12 && mid < s.length - 12 ? s.slice(0, mid + 1) + "|" + s.slice(mid + 2) : s;
  }

  let gen = 0;
  async function send(text) {
    text = String(text || "").trim();
    if (S.state === "wait" || S.state === "limit") return;
    if (text.length < 2) { S.speak("a2_short"); return; }
    const my = ++gen, left = leftNow();
    qIn.value = ""; qIn.blur(); chipsEl.replaceChildren(); S.calmError();
    candles(Math.max(0, left - 1), true); play("candle");
    S.setState("wait"); S.speak("a2_wait"); aim = 1;
    let r = null, err = null;
    try { [r] = await Promise.all([B.api("POST", "/api/advisor", { message: text, history: chat().slice(-8) }), new Promise((res) => setTimeout(res, B.reduced ? 0 : 1400))]); }
    catch (e) { err = e; }
    if (my !== gen) return;
    aim = .12;
    if (err) {
      if (err.code === "daily_quota") { setLeft(0); return limit(); }
      candles(left); S.setState("ask"); qIn.value = text;
      S.oops(err, () => send(text)); return;
    }
    chat().push({ role: "user", text }, { role: "assistant", text: String(r.answer).slice(0, 1500) });
    const n = r.messages_left != null ? r.messages_left : Math.max(0, left - 1); setLeft(n); candles(n);
    thread(); play("reveal"); S.speak("x2_raw", { s: teaser(r.answer) });
    S.setState("answer"); S.ritual();
    if (n <= 0) return setTimeout(() => { if (S.state === "answer") limit(); }, 6500);
    suggestions(r.follow_ups || []);
  }
  function limit() {
    aim = 0; parch.classList.add("rest"); chipsEl.replaceChildren(); candles(0); qIn.blur(); qIn.disabled = true;
    S.setState("limit"); S.speak("a2_limit");
  }
  qIn.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(qIn.value); } });
  qIn.addEventListener("input", () => { qIn.style.height = "auto"; qIn.style.height = Math.min(96, qIn.scrollHeight) + "px"; if (S.state === "answer") S.setState("ask"); relayout(); });
  quill.addEventListener("click", () => { B.haptic.tap(); send(qIn.value); });
  qIn.addEventListener("focus", () => S.hideHint());

  function calm() { gen++; aim = 0; energy = 0; qIn.disabled = false; parch.classList.remove("on", "rest"); }
  return S.face({
    async onShow() {
      calm(); const n = leftNow(); candles(n); thread();
      if (n <= 0) { parch.classList.add("on"); return limit(); }
      S.speak(chat().length ? "a2_back" : "a2_hello"); S.setState("hello");
      setTimeout(() => { if (S.state !== "hello" || host.hidden) return; parch.classList.add("on"); S.setState("ask");
        if (!chipsEl.firstChild) suggestions([T("q1"), T("q2"), T("q3")]); relayout(); }, B.reduced ? 400 : 2600);
    },
    onHide: calm,
    setTexts() { qIn.placeholder = T("a2_ph"); qIn.setAttribute("aria-label", T("a2_ph")); quill.setAttribute("aria-label", T("a2_send")); candles(leftNow()); },
  });
}

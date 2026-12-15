/* The book of fate (knowledge/claude/ROOM_OBJECTS.md, the skull): Medea remembers. Its scene is its own Flow loop
   (static/next/media/fate-loop.*.mp4: Medea in a black hood behind a locked crescent book, the hourglass running).
     remember  she asks about one past reading herself (GET /api/fate `ask`): its date, what was said, "did it come true?"
               yes / partly / no
     open      the book: "came true: N of M", the pages (date, the practice, its line, a mark once answered); a page
               opens on the parchment scroll, with the same three answers while it is unmarked
     answer    her reply to the mark, then the book again
   Free, no AI (app/api/fate.py). Moons: open, remember, answer. */

const MARK = { yes: "✦", partly: "☽", no: "·" };

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { open: 1, remember: 2, answer: 3, empty: 1 };
  let gen = 0, book = null, T0 = [];
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "fate", px: "bf", steps: ["open", "remember", "answer"], done: DONE });
  const host = S.el, play = S.play;

  /* the light: the book's crescent lock and the hourglass glow softly while she remembers */
  let P = { book: { x: .514, y: .82 }, glass: { x: .26, y: .6 }, r: .07 };
  let aim = 0, lit = 0, flash = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    lit += (aim - lit) * (still ? 1 : .05);
    const fl = Math.max(0, 1 - (performance.now() - flash) / 1800), br = still ? 1 : .9 + .1 * Math.sin(t * 1.7);
    if (lit > .01 || fl > 0) {
      const R = P.r * aw * (1 + 1.2 * lit + 1.4 * fl) * br; c.globalAlpha = Math.min(1, .5 * lit + .4 * fl);
      c.drawImage(SP.light, P.book.x * aw - R, P.book.y * ah - R * .6, R * 2, R * 1.2);
      const G = P.r * .7 * aw * (1 + lit) * br; c.globalAlpha = Math.min(1, .35 * lit);
      c.drawImage(SP.light, P.glass.x * aw - G, P.glass.y * ah - G, G * 2, G * 2);
    }
    c.globalAlpha = 1;
  });

  const parch = el("div", "x2-parch bf-parch");
  host.append(parch);
  S.onPlace((b, J, W) => {
    if (J.glow) P = J.glow;
    const pw = Math.min(W - 24, 360); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  const later = (ms, f) => { const my = gen; T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 250) : ms)); };
  const btn = (cls, key, f) => { const b = el("button", cls, T(key)); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(b); }); return b; };
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); parch.scrollTop = 0; }
  const kindName = (p) => T(p.kind === "horoscope" ? `bf_k_horoscope_${p.variant}` : `bf_k_${p.kind}`);
  const when = (p) => { const [y, m, d] = p.day.split("-"); return `${+d}.${m}.${y}`; };   // numeric: the app has no month names in every language yet
  function said(p) {
    const bits = [];
    if (p.question) bits.push(el("p", "bf-q", `“${p.question}”`));
    if (p.cards && p.cards.length) bits.push(el("p", "bf-cards", p.cards.join(" · ")));
    if (p.title) bits.push(el("p", "bf-title", p.title));
    if (p.line) bits.push(el("p", "bf-said", p.line));
    return bits;
  }
  function verdicts(p, after) {
    const row = el("div", "bf-ans");
    for (const k of ["yes", "partly", "no"]) row.append(btn("c2-go bf-a", "bf_v_" + k, (b) => mark(p, k, after)));
    return row;
  }

  async function load() {
    const my = ++gen; let r;
    try { r = await B.api("GET", "/api/fate"); } catch (e) { if (my !== gen) return; S.oops(e, load); return; }
    if (my !== gen) return;
    book = r;
    if (r.ask) remember(r.ask); else open();
  }

  /* ── she remembers one ── */
  function remember(p) {
    aim = 1; S.setState("remember"); S.speak("bf_remember");
    show([el("p", "bf-line", T("bf_rememberLine", { date: when(p), what: kindName(p) })), ...said(p), el("p", "bf-line", T("bf_cameTrue")),
      verdicts(p, open), btn("t2-link c2-back", "bf_later", open)]);
  }

  /* ── the book ── */
  function open() {
    aim = .35; S.closeScroll();
    const items = (book && book.items) || [];
    if (!items.length) { S.setState("empty"); S.speak("bf_empty"); show([el("p", "bf-line", T("bf_emptyLine")), el("p", "bf-note", T("bf_note"))]); return; }
    S.setState("open"); if (!book.ask) S.speak("bf_hello");
    const c = book.counts || {}, marked = (c.yes || 0) + (c.partly || 0) + (c.no || 0);
    const nodes = [el("p", "bf-line", T("bf_intro"))];
    if (marked) nodes.push(el("p", "bf-count", T("bf_counts", { y: c.yes || 0, p: c.partly || 0, n: marked })));
    for (const p of items) {
      const b = el("button", "bf-row"); b.type = "button";
      b.append(el("span", "bf-mark", p.fate ? MARK[p.fate] : ""), el("span", "bf-when", when(p)), el("span", "bf-kind", kindName(p)));
      if (p.title || p.question) b.append(el("span", "bf-sub", p.question ? `“${p.question}”` : p.title));
      b.addEventListener("click", () => { B.haptic.tap(); page(p); }); nodes.push(b);
    }
    nodes.push(el("p", "bf-note", T("bf_note")));
    show(nodes);
  }
  function page(p) {
    play("page");
    const out = el("div", "reading bf-read");
    out.append(el("span", "label center", `${when(p)} · ${kindName(p)}`), ...said(p));
    if (p.fate) out.append(el("p", "advice", T("bf_t_" + p.fate)));
    else if (p.can_mark) out.append(el("p", "bf-line", T("bf_cameTrue")), verdicts(p, open));
    else out.append(el("p", "note", T("bf_tooSoon")));
    S.openScroll(out);
  }

  async function mark(p, k, after) {
    const my = ++gen; host.querySelectorAll(".bf-a").forEach((x) => { x.disabled = true; });
    try { await B.api("POST", `/api/fate/${p.id}`, { verdict: k }); }
    catch (e) { if (my !== gen) return; if (/^fate_/.test(e.code || "")) return load(); host.querySelectorAll(".bf-a").forEach((x) => { x.disabled = false; }); S.oops(e, () => mark(p, k, after)); return; }
    if (my !== gen) return;
    p.fate = k; p.can_mark = false; if (book) { book.counts[k] = (book.counts[k] || 0) + 1; if (book.ask && book.ask.id === p.id) book.ask = null; const it = book.items.find((x) => x.id === p.id); if (it) Object.assign(it, { fate: k, can_mark: false }); }
    S.closeScroll(); S.setState("answer"); flash = performance.now(); play(k === "yes" ? "chime" : "page"); B.haptic.ok && B.haptic.ok(); S.ritual();
    S.speak("bf_r_" + k);
    show([el("p", "bf-line", T("bf_t_" + k))]);
    later(2600, after);
  }

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; parch.classList.remove("on"); aim = 0; }
  return S.face({
    async onShow() { calm(); await load(); },
    onHide: calm,
    back: () => false,
  });
}

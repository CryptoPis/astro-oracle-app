/* The Book of rituals (room object: the hanging herbs and jars; knowledge/claude/ROOM_OBJECTS.md). Its scene is a still
   painting (static/next/media/rituals-poster-*.webp: Medea tying a lavender sachet over the open book, an incense burner).
     intro    her line; "Open the book"
     day      today's moon phase and its ritual: a candle colour, a herb, a crystal, three steps; the day's planet
              (GET /api/rituals: hand-written, no AI)
     herbs / stones / candles   the book's pages: what each one symbolises
   Free. Symbolic only: herbs for scent, a candle or a sachet, never to drink, eat or use as medicine. Moons: day, herbs, stones. */

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { intro: 0, think: 0, day: 1, herbs: 2, stones: 3, candles: 3 };
  let gen = 0, T0 = [], data = null, lang = null;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "rituals", px: "ri", steps: ["day", "herbs", "stones"], done: DONE });
  const host = S.el, play = S.play;

  /* the light: the incense burner always breathing; the book's pages glow while she reads */
  let P = { book: { x: .36, y: .8 }, burner: { x: .12, y: .58 }, r: .22 };
  let aim = 0, lit = 0, flash = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    lit += (aim - lit) * (still ? 1 : .05);
    const fl = Math.max(0, 1 - (performance.now() - flash) / 1800), br = still ? 1 : .93 + .07 * Math.sin(t * 1.3);
    const L2 = P.r * .4 * aw * br; c.globalAlpha = .24; c.drawImage(SP.light, P.burner.x * aw - L2, P.burner.y * ah - L2, L2 * 2, L2 * 2);
    if (lit > .01 || fl > 0) { const R = P.r * aw * (1 + .4 * lit + .5 * fl) * br; c.globalAlpha = Math.min(1, .18 + .4 * lit + .35 * fl);
      c.drawImage(SP.light, P.book.x * aw - R, P.book.y * ah - R * .6, R * 2, R * 1.2); }
    c.globalAlpha = 1;
  });

  const big = el("p", "ri-big"), parch = el("div", "x2-parch ri-parch");
  big.setAttribute("aria-live", "polite");
  host.append(big, parch);
  S.onPlace((b, J, W) => {
    if (J.light) P = J.light;
    const a = S.at(.5, .2); Object.assign(big.style, { left: a.x + "px", top: a.y + "px" });
    const pw = Math.min(W - 24, 360); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  const later = (ms, f) => { const my = gen; T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 250) : ms)); };
  const btn = (cls, key, f) => { const b = el("button", cls, T(key)); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(); }); return b; };
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); parch.scrollTop = 0; }
  const line = (k, v, color) => { const p = el("p", "ri-fact"); if (color) { const d = el("i", "ri-dot"); d.style.background = color; p.append(d); }
    p.append(el("b", null, T(k) + ": "), document.createTextNode(v)); return p; };
  const tabs = (cur) => { const d = el("div", "ri-tabs");
    [["day", "ri_today", day], ["herbs", "ri_herbs", () => page("herbs")], ["stones", "ri_stones", () => page("stones")], ["candles", "ri_candles", () => page("candles")]]
      .forEach(([k, key, f]) => { const b = btn("ri-tab" + (k === cur ? " on" : ""), key, () => { if (k !== cur) { play("page"); f(); } }); if (k === cur) b.setAttribute("aria-current", "page"); d.append(b); });
    return d; };
  const note = () => el("p", "ri-note", (data && data.note) || T("ri_note"));

  function intro() {
    gen++; aim = .15; big.classList.remove("on"); S.setState("intro"); S.calmError();
    show([el("p", "ri-line", T("ri_intro")), btn("c2-go", "ri_open", open), el("p", "ri-note", T("ri_note"))]);
  }

  async function open() {
    const my = ++gen; S.calmError(); parch.classList.remove("on"); S.setState("think"); S.speak("ri_think"); aim = 1; play("page");
    const t0 = performance.now(); let r;
    try { r = (data && lang === B.S.lang) ? data : await B.api("GET", "/api/rituals"); }
    catch (e) { if (my !== gen) return; aim = .15; S.setState("intro"); S.oops(e, open); intro(); return; }
    data = r; lang = B.S.lang;
    later(Math.max(0, 1100 - (performance.now() - t0)), () => { flash = performance.now(); play("chime"); B.haptic.ok && B.haptic.ok(); S.ritual(); day(); });
  }

  function day() {
    const r = data, m = r.moon, ri = r.ritual, d = r.day;
    gen++; aim = .6; S.setState("day"); S.speak("ri_" + (m.waxing ? "grow" : "release"));
    big.textContent = `${m.icon} ${m.name}`; big.classList.add("on");
    const ol = el("ol", "ri-steps"); (ri.steps || []).forEach((s) => ol.append(el("li", null, s)));
    later(500, () => show([
      tabs("day"),
      el("p", "ri-title", ri.title), el("p", "ri-sub", `${m.icon} ${m.name} · ${m.illumination}%`), el("p", "ri-text", m.lore || ""),
      el("p", "ri-h", T("ri_intent") + ": " + ri.intent),
      line("ri_candle", `${ri.candle.name}: ${ri.candle.meaning}`, ri.candle.color),
      line("ri_herb", `${ri.herb.emoji || ""} ${ri.herb.name}: ${ri.herb.meaning}`.trim()),
      line("ri_crystal", `${ri.crystal.emoji || ""} ${ri.crystal.name}: ${ri.crystal.meaning}`.trim()),
      el("p", "ri-h", T("ri_steps")), ol,
      el("p", "ri-h", T("ri_dayOf")), line("ri_color", d.color_name, d.color),
      el("p", "ri-fact", `${d.stone} · ${d.plant}`), el("p", "ri-adv", d.tip || ""),
      note(),
    ]));
  }

  function page(kind) {
    gen++; aim = .4; S.setState(kind); big.classList.remove("on"); S.speak("ri_p_" + kind);
    const list = kind === "herbs" ? data.herbs : kind === "stones" ? data.crystals : data.candles;
    const ul = el("ul", "ri-list");
    list.forEach((it) => { const li = el("li"); if (it.color) { const dt = el("i", "ri-dot"); dt.style.background = it.color; li.append(dt); }
      li.append(el("b", null, `${it.emoji ? it.emoji + " " : ""}${it.name}`), el("span", null, it.meaning)); ul.append(li); });
    show([tabs(kind), el("p", "ri-title", T("ri_" + kind)), ul, note()]);
  }

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; parch.classList.remove("on"); big.classList.remove("on"); aim = 0; }
  return S.face({
    onShow() { calm(); S.speak("ri_hello"); if (data && lang === B.S.lang) day(); else intro(); },
    onHide: calm,
    back: () => { if (["herbs", "stones", "candles"].includes(S.state)) { day(); return true; } return false; },
    setTexts() {},
  });
}

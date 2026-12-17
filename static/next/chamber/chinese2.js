/* The Chinese horoscope (knowledge/claude/CHINESE_STATION.md, v1: the birth date only). Its scene is its own filmed loop
   (static/next/media/chinese-loop-*.mp4: Medea behind a scroll with the twelve animals, a red lantern, incense).
     intro    her line; "Reveal my animal"
     mine     the wheel lights; the animal in gold over it; the parchment: animal, element, yin/yang, the current Chinese
              year and her reading of it (GET /api/chinese: the code decides the facts, the AI only phrases them)
     compat   a second birth date: "Check" (POST /api/chinese/compat): both animals, the percent, a short text
   Free. No birth date yet: she asks, the app's birth-date sheet. For entertainment only. Moons: animal, year, pair. */

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { intro: 0, think: 0, ask: 0, mine: 2, compat: 2, match: 3 };
  let gen = 0, T0 = [], data = null;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "chinese", px: "cn", steps: ["animal", "year", "pair"], done: DONE });
  const host = S.el, play = S.play;

  /* the light: the scroll's wheel while she reads it, the lantern breathing all the time */
  let P = { wheel: { x: .528, y: .71 }, lantern: { x: .133, y: .62 }, r: .2 };
  let aim = 0, lit = 0, flash = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    lit += (aim - lit) * (still ? 1 : .05);
    const fl = Math.max(0, 1 - (performance.now() - flash) / 1800), br = still ? 1 : .92 + .08 * Math.sin(t * 1.7);
    const L2 = P.r * .45 * aw * br; c.globalAlpha = .28; c.drawImage(SP.light, P.lantern.x * aw - L2, P.lantern.y * ah - L2, L2 * 2, L2 * 2);
    if (lit > .01 || fl > 0) { const R = P.r * aw * (1 + .4 * lit + .5 * fl) * br; c.globalAlpha = Math.min(1, .2 + .45 * lit + .35 * fl);
      c.drawImage(SP.light, P.wheel.x * aw - R, P.wheel.y * ah - R * .7, R * 2, R * 1.4); }
    c.globalAlpha = 1;
  });

  const big = el("p", "cn-big"), parch = el("div", "x2-parch cn-parch"), ask = el("button", "x2-retry cn-ask");
  ask.type = "button"; big.setAttribute("aria-live", "polite");
  host.append(big, parch, ask);
  S.onPlace((b, J, W) => {
    if (J.wheel) P = J.wheel;
    const a = S.at(P.wheel.x, P.wheel.y - .1); Object.assign(big.style, { left: a.x + "px", top: a.y + "px" });
    const pw = Math.min(W - 24, 360); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  const later = (ms, f) => { const my = gen; T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 250) : ms)); };
  const btn = (cls, key, f) => { const b = el("button", cls, T(key)); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(); }); return b; };
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); parch.scrollTop = 0; }
  const line = (k, v) => { const p = el("p", "cn-fact"); p.append(el("b", null, T(k) + ": "), document.createTextNode(v)); return p; };
  const who = (f) => `${f.emoji} ${f.element_name} ${f.animal_name}`;

  function intro() {
    gen++; aim = .15; big.classList.remove("on"); S.setState("intro"); S.calmError();
    show([el("p", "cn-line", T("cn_intro")), btn("c2-go", "cn_reveal", reveal), el("p", "cn-note", T("cn_note"))]);
  }

  async function reveal() {
    const my = ++gen; S.calmError(); parch.classList.remove("on"); S.setState("think"); S.speak("cn_think"); aim = 1; play("page");
    const t0 = performance.now(); let r;
    try { r = data || await B.api("GET", "/api/chinese"); }
    catch (e) { if (my !== gen) return; aim = .15; if (e.code === "needs_birth_date") return needDate(); S.setState("intro"); S.oops(e, reveal); intro(); return; }
    data = r;
    later(Math.max(0, 1300 - (performance.now() - t0)), () => mine(r));
  }

  function mine(r) {
    const m = r.me, y = r.year, rd = r.reading || {};
    flash = performance.now(); aim = .6; play("chime"); B.haptic.ok && B.haptic.ok(); S.ritual(); S.setState("mine");
    big.textContent = `${m.emoji} ${m.animal_name}`; big.classList.add("on");
    S.speak("cn_" + r.outlook);
    later(800, () => show([
      el("p", "cn-title", rd.title || who(m)),
      line("cn_animal", `${m.emoji} ${m.animal_name}`), line("cn_element", `${m.element_name} · ${m.yin_yang_name}`),
      line("cn_year", `${y.emoji} ${y.yin_yang_name} ${y.element_name} ${y.animal_name} (${y.starts})`),
      el("p", "cn-text", rd.essence || ""), el("p", "cn-h", T("cn_thisYear")), el("p", "cn-text", rd.year || ""),
      el("p", "cn-text", [rd.love, rd.work].filter(Boolean).join(" ")), el("p", "cn-adv", rd.advice || ""),
      ...nextYear(r.next),
      btn("c2-go", "cn_pair", pairAsk), el("p", "cn-note", T("cn_note")),
    ]));
  }

  /* the coming Chinese year, while its New Year is near (the server sends `next`: 2027's Fire Goat from 6 February) */
  function nextYear(n) {
    if (!n || !n.year) return [];
    const y = n.year, rd = n.reading || {};
    return [el("p", "cn-h", T("cn_next", { y: `${y.emoji} ${y.element_name} ${y.animal_name}`, d: y.starts })),
      el("p", "cn-adv", T("cn_" + n.outlook).replace("|", " ")), el("p", "cn-text", rd.year || ""), el("p", "cn-text", rd.advice || "")];
  }

  /* ── compatibility with another birth date ── */
  const date = el("input", "ct-q cn-date"); date.type = "date"; date.max = new Date().toISOString().slice(0, 10); date.min = "1900-02-01";
  function pairAsk() {
    gen++; S.setState("compat"); S.calmError(); big.classList.remove("on"); aim = .4; S.speak("cn_pairAsk");
    date.setAttribute("aria-label", T("cn_date"));
    show([el("p", "cn-line", T("cn_pairIntro")), date, btn("c2-go", "cn_check", check), btn("t2-link cn-back", "cn_mine", () => mine(data))]);
  }
  async function check() {
    if (!date.value) { date.focus(); return; }
    const my = ++gen; S.calmError(); parch.classList.remove("on"); S.speak("cn_think"); aim = 1; play("page");
    let r; try { r = await B.api("POST", "/api/chinese/compat", { partner_birth_date: date.value }); }
    catch (e) { if (my !== gen) return; if (e.code === "needs_birth_date") return needDate(); S.oops(e, check); pairAsk(); return; }
    if (my !== gen) return;
    later(900, () => {
      flash = performance.now(); aim = .7; play("chime"); S.ritual(); S.setState("match");
      big.textContent = `${r.me.emoji} ${r.percent}% ${r.partner.emoji}`; big.classList.add("on");
      S.speak("cn_rel_" + r.relation);
      show([el("p", "cn-title", (r.reading && r.reading.title) || ""), line("cn_you", who(r.me)), line("cn_them", who(r.partner)),
        line("cn_relation", T("cn_r_" + r.relation)), el("p", "cn-text", (r.reading && r.reading.summary) || ""),
        el("p", "cn-adv", (r.reading && r.reading.advice) || ""), btn("c2-go", "cn_another", pairAsk), btn("t2-link cn-back", "cn_mine", () => mine(data))]);
    });
  }

  /* no birth date yet: she asks; the app's birth-date sheet; once it is saved, on */
  function needDate() {
    S.setState("ask"); S.speak("cn_needDate"); ask.textContent = T("cn_addDate"); ask.classList.add("on");
    ask.onclick = () => {
      B.haptic.tap(); ask.classList.remove("on"); if (!B.showOnboarding) return;
      B.showOnboarding({ canClose: true }); const my = gen;
      const wait = setInterval(() => { if (B.S.onboarding) return; clearInterval(wait); if (my !== gen || host.hidden) return;
        if (B.S.user && B.S.user.birth_date) { data = null; reveal(); } else needDate(); }, 400);
    };
  }

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; parch.classList.remove("on"); ask.classList.remove("on"); big.classList.remove("on"); aim = 0; }
  return S.face({
    onShow() { calm(); S.speak("cn_hello"); if (data) mine(data); else intro(); },
    onHide: calm,
    back: () => { if (S.state === "compat" || S.state === "match") { mine(data); return true; } return false; },
    setTexts() { date.setAttribute("aria-label", T("cn_date")); },
  });
}

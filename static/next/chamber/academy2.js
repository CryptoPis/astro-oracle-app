/* Medea's Academy (knowledge/claude/ROOM_OBJECTS.md, the shelf books). Its scene is its own Flow loop
   (static/next/media/academy-loop.*.mp4: Medea from behind pulls a glowing book from the shelf; the raven, the astrolabe).
     shelf    her level and the next step, today's coins (3 lessons a day earn them), the six courses with their
              progress, "continue" with the next lesson; a course lists its lessons (the tarot course is also the
              22-card collection: a card learned or drawn shows its face, with how many times it was drawn)
     lesson   one lesson from the knowledge base (app/api/academy.py: Waite, Ptolemy, Lilly, Sepharial, Harley, Atkinson,
              Agrippa), then "check yourself": one question, three answers. Wrong: read it again, nothing lost
     passed   her praise, the coins (the server's), a new level when one is reached, "next lesson"
   No AI. Moons: shelf, lesson, passed. */

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { shelf: 1, course: 1, lesson: 2, quiz: 2, passed: 3 };
  let gen = 0, T0 = [], home = null, where = "shelf", course = null, cur = null;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "academy", px: "ac", steps: ["shelf", "lesson", "passed"], done: DONE });
  const host = S.el, play = S.play;

  /* the light: the book she pulls glows brighter while a lesson is open; the open book below flashes on a pass */
  let P = { book: { x: .86, y: .3 }, page: { x: .83, y: .74 }, r: .07 };
  let aim = 0, lit = 0, flash = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    lit += (aim - lit) * (still ? 1 : .05);
    const fl = Math.max(0, 1 - (performance.now() - flash) / 1800), br = still ? 1 : .9 + .1 * Math.sin(t * 1.3);
    if (lit > .01 || fl > 0) {
      const R = P.r * aw * (1 + 1.1 * lit) * br; c.globalAlpha = Math.min(1, .55 * lit);
      c.drawImage(SP.light, P.book.x * aw - R, P.book.y * ah - R, R * 2, R * 2);
      const G = P.r * 1.4 * aw * (1 + 1.5 * fl); c.globalAlpha = Math.min(1, .2 * lit + .6 * fl);
      c.drawImage(SP.light, P.page.x * aw - G, P.page.y * ah - G * .6, G * 2, G * 1.2);
    }
    c.globalAlpha = 1;
  });

  const parch = el("div", "x2-parch ac-parch");
  host.append(parch);
  S.onPlace((b, J, W) => {
    if (J.glow) P = J.glow;
    const pw = Math.min(W - 24, 380); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  const later = (ms, f) => { const my = gen; T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 250) : ms)); };
  const btn = (cls, text, f) => { const b = el("button", cls, text); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(b); }); return b; };
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); parch.scrollTop = 0; }
  const bar = (done, total) => { const b = el("span", "ac-bar"), f = el("i"); f.style.width = Math.round(100 * done / Math.max(1, total)) + "%"; b.append(f); return b; };
  const lvName = (n) => T("ac_lv_" + n);

  /* the small picture of a lesson: the card, the sign's stars, the planet, the moon's phase, a colour */
  function art(kind, key, a) {
    const box = el("span", "ac-art ac-art-" + kind);
    try {
      if (kind === "tarot" && B.TAROT_IMG && B.TAROT_IMG[key]) { const i = el("img"); i.src = B.TAROT_IMG[key]; i.alt = ""; i.decoding = "async"; i.onerror = () => i.remove(); box.append(i); }
      else if (kind === "zodiac" && B.zodiacArt) box.innerHTML = B.zodiacArt(key, { draw: false });
      else if ((kind === "planets" && B.PLANET_TINT && B.PLANET_TINT[key]) || kind === "moon") box.innerHTML = B.planetSvg(kind === "moon" ? "moon" : key, kind === "moon" ? ((a && a.phase) || 0) + .001 : .5);
      else if (a && a.hex) { const d = el("span", "ac-swatch"); d.style.background = a.hex; d.style.boxShadow = `0 0 14px ${a.hex}`; box.append(d); }
      else box.append(el("span", "ac-star", "✦"));
    } catch { box.replaceChildren(el("span", "ac-star", "✦")); }
    return box;
  }

  async function load(then) {
    const my = ++gen; let r;
    try { r = await B.api("GET", "/api/academy"); } catch (e) { if (my !== gen) return; S.oops(e, () => load(then)); return; }
    if (my !== gen) return;
    home = r; (then || shelf)();
  }

  /* ── the shelf ── */
  function shelf(quiet) {
    where = "shelf"; aim = .25; S.setState("shelf"); if (!quiet) S.speak(home.level.done ? "ac_back" : "ac_hello");
    const lv = home.level, nodes = [el("p", "ac-line", T(lv.done ? "ac_intro2" : "ac_intro"))];
    const head = el("div", "ac-level");
    head.append(el("b", null, T("ac_level", { name: lvName(lv.n) })),
      el("span", "ac-sub", lv.next_at ? T("ac_toNext", { n: lv.next_at - lv.done, name: lvName(lv.n + 1) }) : T("ac_allDone")), bar(lv.done, lv.next_at || home.total));
    nodes.push(head);
    const t = home.today; nodes.push(el("p", "ac-today", t.paid < t.cap ? T("ac_today", { n: t.cap - t.paid, c: home.reward }) : T("ac_todayDone")));
    if (home.next) nodes.push(btn("c2-go ac-next", T(lv.done ? "ac_continue" : "ac_begin"), () => lesson(home.next)));
    for (const c of home.courses) {
      const b = el("button", "ac-course"); b.type = "button";
      b.append(el("span", "ac-cname", T("ac_c_" + c.id)), el("span", "ac-cnum", `${c.done}/${c.total}`), bar(c.done, c.total));
      b.addEventListener("click", () => { B.haptic.tap(); openCourse(c.id); }); nodes.push(b);
    }
    nodes.push(el("p", "ac-note", T("ac_note", { b: home.bonus })));
    show(nodes);
  }

  /* ── a course: its lessons (the tarot course: the 22-card collection) ── */
  async function openCourse(id) {
    const my = ++gen; let r;
    try { r = await B.api("GET", "/api/academy/course/" + id); } catch (e) { if (my !== gen) return; S.oops(e, () => openCourse(id)); return; }
    if (my !== gen) return;
    course = r; where = "course"; aim = .35; S.setState("course"); play("page");
    const nodes = [el("p", "ac-ctitle", T("ac_c_" + id))];
    const list = el("div", id === "tarot" ? "ac-cards" : "ac-list");
    for (const it of r.lessons) {
      const b = el("button", (id === "tarot" ? "ac-card" : "ac-row") + (it.done ? " done" : "")); b.type = "button";
      if (id === "tarot") {
        const f = el("span", "ac-face"), src = (it.done || it.drawn) && B.TAROT_IMG && B.TAROT_IMG[it.key];
        const i = el("img"); i.alt = ""; i.decoding = "async"; i.loading = "lazy"; i.src = src || B.BACK_IMG; i.onerror = () => i.remove(); f.append(i);
        b.append(f, el("span", "ac-cardname", it.title));
        if (it.drawn) b.append(el("span", "ac-drawn", "×" + it.drawn));
      } else {
        b.append(el("span", "ac-mark", it.done ? "✦" : ""));
        if (it.hex) { const d = el("span", "ac-dot"); d.style.background = it.hex; b.append(d); }
        b.append(el("span", "ac-rname", it.title));
      }
      b.setAttribute("aria-label", it.title + (it.done ? " ✦" : ""));
      b.addEventListener("click", () => { B.haptic.tap(); lesson(it.id); }); list.append(b);
    }
    nodes.push(list);
    if (id === "tarot") nodes.push(el("p", "ac-note", T("ac_collection")));
    nodes.push(el("p", "ac-src", r.source));
    show(nodes);
  }

  /* ── a lesson, then its question ── */
  async function lesson(lid) {
    const my = ++gen; let r;
    try { r = await B.api("GET", "/api/academy/lesson/" + lid); } catch (e) { if (my !== gen) return; S.oops(e, () => lesson(lid)); return; }
    if (my !== gen) return;
    cur = r; read();
  }
  function read(again) {
    const r = cur; where = "lesson"; aim = 1; S.setState("lesson"); play("page");
    S.speak(again ? "ac_again" : r.done ? "ac_reread" : "ac_read");
    const top = el("div", "ac-top");
    top.append(art(r.course, r.key, r.art), el("div", "ac-head", ""));
    top.lastChild.append(el("span", "ac-kicker", `${T("ac_c_" + r.course)} · ${r.n}/${r.of}`), el("b", "ac-title", r.title));
    const nodes = [top];
    for (const p of r.parts) { const d = el("p", "ac-part"); d.append(el("span", "ac-label", T("ac_p_" + p.k)), document.createTextNode(p.t)); nodes.push(d); }
    if (r.facts.length) { const dl = el("dl", "ac-facts"); for (const f of r.facts) dl.append(el("dt", null, T("ac_f_" + f.k)), el("dd", null, f.v)); nodes.push(dl); }
    nodes.push(el("p", "ac-src", r.source));
    nodes.push(btn("c2-go ac-check", T(r.done ? "ac_checkAgain" : "ac_check"), ask));
    show(nodes);
  }
  function ask() {
    const r = cur; where = "quiz"; S.setState("quiz"); S.speak("ac_ask");
    const nodes = [el("p", "ac-q", T("ac_q_" + r.course, { title: r.title }))];
    r.quiz.options.forEach((o, i) => nodes.push(btn("ac-opt", o, (b) => answer(i, b))));
    nodes.push(btn("t2-link c2-back", T("ac_reread_btn"), () => read(true)));
    show(nodes);
  }
  async function answer(i, b) {
    const my = ++gen, all = parch.querySelectorAll(".ac-opt"); all.forEach((x) => { x.disabled = true; });
    let r;
    try { r = await B.api("POST", "/api/academy/lesson/" + cur.id, { choice: i }); }
    catch (e) { if (my !== gen) return; all.forEach((x) => { x.disabled = false; }); S.oops(e, () => answer(i, b)); return; }
    if (my !== gen) return;
    if (!r.correct) {
      b.classList.add("no"); play("tap"); S.speak("ac_wrong");
      later(1400, () => show([el("p", "ac-line", T("ac_wrongLine")), btn("c2-go", T("ac_reread_btn"), () => read(true))]));
      return;
    }
    b.classList.add("yes"); cur.done = true;
    if (home) { home.level = r.level; home.today = r.today; home.next = r.next; const c = home.courses.find((x) => x.id === r.course.id); if (c) Object.assign(c, r.course); }
    where = "passed"; S.setState("passed"); flash = performance.now(); play("chime"); B.haptic.ok && B.haptic.ok(); S.ritual();
    S.speak(r.leveled ? "ac_levelUp" : r.first ? "ac_right" : "ac_rightAgain", { name: lvName(r.level.n) });
    const nodes = [el("p", "ac-line", T(r.first ? "ac_passed" : "ac_passedAgain", { title: cur.title }))];
    if (r.coins) nodes.push(el("p", "ac-coins", T("ac_coins", { n: r.coins })));
    else if (r.first && !r.bonus) nodes.push(el("p", "ac-today", T("ac_todayDone")));
    if (r.bonus) nodes.push(el("p", "ac-coins", T("ac_bonus", { n: r.bonus, course: T("ac_c_" + r.course.id) })));
    if (r.leveled) nodes.push(el("p", "ac-lvup", T("ac_newLevel", { name: lvName(r.level.n) })));
    if (r.next) nodes.push(btn("c2-go ac-next", T("ac_nextLesson"), () => lesson(r.next)));
    nodes.push(btn("t2-link c2-back", T("ac_toShelf"), () => shelf(true)));
    show(nodes);
  }

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; parch.classList.remove("on"); aim = 0; }
  return S.face({
    async onShow() { calm(); where = "shelf"; await load(); },
    onHide: calm,
    /* Back walks up: an answer or a question to its lesson, a lesson to its course (or the shelf), a course to the shelf */
    back: () => {
      if (!home || where === "shelf") return false;
      gen++; T0.forEach(clearTimeout); T0 = [];
      if (where === "quiz") read();
      else if ((where === "lesson" || where === "passed") && course && cur && course.id === cur.course) openCourse(course.id);
      else shelf(true);
      return true;
    },
  });
}

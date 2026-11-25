/* The star chart (Room v2): veiled Medea tracing lines on a large circular star chart on a parchment, a compass, the
   raven at its corner, the cat on the sill (room2/chart: a living video loop, station2.js the frame). The painted chart
   (chart.json `wheel`) is the interface:
     touch    a touch on the chart (the ghost hand shows it); GET /api/kundli (the sidereal chart, the D9, the moon's
              nakshatra, the Vimshottari dasha and the AI reading; +100 $AST once a day)
     chart    an SVG natal wheel draws itself in glowing gold ink over the painted one: flat, laid on the parchment with
              CSS 3D (perspective-matched: chart.json tilt, persp); the signs as glyphs on its rim, the houses (whole
              signs, from the lagna) numbered inside, the lagna's mark at the left horizon
     planets  the planets ignite one by one at their places (upright glyphs at the projected points, a finger's size);
              a tap on one: a small inked note (its sign, house, meaning); a small engraved switch D1 / D9 moves them
              and the signs; the current dasha as a thin gold timeline on a parchment strip, with "read the stars"
     reading  the AI reading unrolls on the parchment scroll; the day's reward glints softly
   No birth date: she asks and opens the app's birth-date sheet. No birth time or city: the chart still comes (no lagna,
   no houses), and she gently asks for them; the strip's link opens the profile's fields. Moons: chart, planets, reading. */

const PG = { sun: "☉", moon: "☽", mercury: "☿", venus: "♀", mars: "♂", jupiter: "♃", saturn: "♄", rahu: "☊", ketu: "☋" };
const VS = "︎";   // a text glyph, never an emoji
const NS = "http://www.w3.org/2000/svg";
const RAD = Math.PI / 180;

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { hello: 0, touch: 0, ask: 0, chart: 1, planets: 2, reading: 3, done: 3 };
  let disc, ask, readBtn, firstPl = null;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "chart", px: "k2", steps: ["chart", "planets", "reading"], done: DONE, price: (s) => (["hello", "touch"].includes(s) ? "kundli" : null),
    hints: (s) => (s === "touch" ? { g: "tap", at: [disc], k: "k2_h_touch" } : s === "ask" ? { g: "tap", at: [ask], k: "k2_h_date", up: true }
      : s === "planets" ? { g: "tap", at: [firstPl, readBtn], k: "k2_h_planet" } : s === "done" ? { g: "tap", at: [readBtn], k: "k2_h_again", wait: 9000 } : null),
    creatures: { cat: () => cat() } });
  const host = S.el, play = S.play;
  const svgEl = (tag, attrs = {}) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); return n; };

  disc = el("button", "k2-disc"); disc.type = "button";
  const plane = el("div", "k2-plane"), svg = svgEl("svg", { viewBox: "-100 -100 200 200", "aria-hidden": "true" });
  plane.append(svg);
  const pls = el("div", "k2-pls"), note = el("div", "x2-parch k2-note"), sw = el("div", "k2-switch");
  const strip = el("div", "x2-parch k2-strip");
  ask = el("button", "x2-retry k2-ask"); ask.type = "button";
  note.setAttribute("role", "status");
  sw.setAttribute("role", "group");
  const swB = ["D1", "D9"].map((k) => { const b = el("button", null, k); b.type = "button"; b.dataset.k = k; b.setAttribute("aria-pressed", String(k === "D1")); sw.append(b); return b; });
  host.append(plane, disc, pls, sw, strip, note, ask);

  /* ── where: the wheel on the painted chart, and its projection (CSS: perspective(d) rotateX(tilt) about its centre) ── */
  let WH = { x: .677, y: .656, r: .31, tilt: 66, persp: 2.18 }, SW = { x: .13, y: .585 }, P = null;
  function proj(u, v) {   // a point of the flat wheel (u, v in its radii, y down) to the screen (the host's px)
    const z = v * P.R * Math.sin(WH.tilt * RAD), k = P.d / (P.d - z);
    return { x: P.cx + u * P.R * k, y: P.cy + v * P.R * Math.cos(WH.tilt * RAD) * k };
  }
  S.onPlace((b, J, W) => {
    if (J.wheel) WH = J.wheel; if (J.switch) SW = J.switch;
    const c = S.at(WH.x, WH.y); P = { cx: c.x, cy: c.y, R: S.wpx(WH.r), d: S.wpx(WH.persp) };
    Object.assign(plane.style, { left: c.x - P.R + "px", top: c.y - P.R + "px", width: P.R * 2 + "px", height: P.R * 2 + "px",
      transform: `perspective(${P.d.toFixed(1)}px) rotateX(${WH.tilt}deg)` });
    const top = proj(0, -1).y, bot = proj(0, 1).y, l = Math.max(4, c.x - P.R * 1.04), r = Math.min(W - 4, c.x + P.R * 1.04);
    Object.assign(disc.style, { left: l + "px", top: top - 6 + "px", width: r - l + "px", height: bot - top + 12 + "px" });
    const s = S.at(SW.x, SW.y); Object.assign(sw.style, { left: Math.max(44, s.x) + "px", top: s.y + "px" });
    placePlanets(false);
  });

  /* ── the wheel: rings, the sign band (it turns with the lagna), the house numbers, the lagna's mark ── */
  const signs = svgEl("g", { class: "k2-signs" }), ink = svgEl("g", { class: "k2-ink" }), mark = svgEl("g", { class: "k2-asc" });
  svg.append(ink, signs, mark);
  const pt = (deg, r) => [r * Math.cos(deg * RAD), -r * Math.sin(deg * RAD)];   // deg: counterclockwise from the right
  let drawn = [], ascT = null;
  function buildWheel() {
    ink.replaceChildren(); signs.replaceChildren(); mark.replaceChildren(); drawn = [];
    for (const r of [97, 82, 56, 20]) { const c = svgEl("circle", { r, pathLength: 1, class: "dr" }); ink.append(c); drawn.push(c); }
    for (let i = 0; i < 12; i++) {
      const a = 180 + i * 30, [x0, y0] = pt(a, 20), [x1, y1] = pt(a, 97), ln = svgEl("line", { x1: x0, y1: y0, x2: x1, y2: y1, pathLength: 1, class: "dr" });
      signs.append(ln); drawn.push(ln);
      const [gx, gy] = pt(a + 15, 89.5), gl = svgEl("text", { x: gx, y: gy, class: "k2-glyph" }); gl.textContent = B.g(B.SIGNS[i]); signs.append(gl);
      const [hx, hy] = pt(a + 15, 69), hn = svgEl("text", { x: hx, y: hy, class: "k2-house" }); hn.dataset.sign = i; signs.append(hn);
    }
    const [ax, ay] = pt(180, 100), a2 = pt(180, 58), m = svgEl("line", { x1: ax, y1: ay, x2: a2[0], y2: a2[1], pathLength: 1, class: "dr k2-ascl" });
    ascT = svgEl("text", { x: -91, y: -4, class: "k2-asct" }); ascT.textContent = B.t("lagna"); mark.append(m, ascT); drawn.push(m);
    drawn.forEach((n, i) => { n.style.transitionDelay = (B.reduced ? 0 : i * 55) + "ms"; });
  }
  buildWheel();

  /* ── the planets: upright glyphs at their projected places ── */
  let data = null, mode = "D1", btns = [];
  const signIdx = (name) => B.SIGNS.indexOf(name);
  const lonOf = (p) => (mode === "D9" ? (p.lon * 9) % 360 : p.lon);
  const ascLon = () => { const a = data && data.chart.ascendant; return a ? (mode === "D9" ? (a.lon * 9) % 360 : a.lon) : 0; };
  const houseOf = (p) => { const a = data && data.chart.ascendant; if (!a) return null;
    if (mode === "D1") return p.house; const s = Math.floor(lonOf(p) / 30), l = Math.floor(ascLon() / 30); return (s - l + 12) % 12 + 1; };
  function setWheel() {   // the sign band turns so that the lagna sits at the left horizon; the houses count from it
    const asc = ascLon(), has = !!(data && data.chart.ascendant), lagna = Math.floor(asc / 30);
    signs.style.transform = `rotate(${asc.toFixed(2)}deg)`; mark.classList.toggle("on", has);
    signs.querySelectorAll(".k2-house").forEach((n) => { n.textContent = has ? String((+n.dataset.sign - lagna + 12) % 12 + 1) : ""; });
  }
  function radii(list) {   // crowded planets step onto other rings so their glyphs never sit on each other
    const out = new Map(), placed = [];
    for (const p of [...list].sort((a, b) => lonOf(a) - lonOf(b))) {
      const L0 = lonOf(p), near = placed.filter((q) => { const d = Math.abs(L0 - q.L) % 360; return Math.min(d, 360 - d) < 13; });
      const r = [.68, .48, .8, .36].find((x) => !near.some((q) => q.r === x)) || .68;
      placed.push({ L: L0, r }); out.set(p.id, r);
    }
    return out;
  }
  function placePlanets(animate) {
    if (!P || !data) return;
    const rs = radii(data.chart.planets), asc = ascLon();
    const qs = btns.map((b) => { const p = b._p, a = (180 + lonOf(p) - asc) * RAD, r = rs.get(p.id); return proj(r * Math.cos(a), -r * Math.sin(a)); });
    const MIN = 36;   // the wheel is foreshortened: neighbours still crowd on the screen; they step apart there (a finger each)
    for (let k = 0; k < 40; k++) {
      let moved = false;
      for (let i = 0; i < qs.length; i++) for (let j = i + 1; j < qs.length; j++) {
        let dx = qs[j].x - qs[i].x, dy = qs[j].y - qs[i].y, d = Math.hypot(dx, dy);
        if (d >= MIN) continue; if (d < .01) { dx = 1; dy = 0; d = 1; }
        const push = (MIN - d) / 2 + .5; qs[i].x -= dx / d * push; qs[i].y -= dy / d * push; qs[j].x += dx / d * push; qs[j].y += dy / d * push; moved = true;
      }
      if (!moved) break;
    }
    for (const [i, b] of btns.entries()) {
      const p = b._p, q = qs[i];
      b.style.transition = animate ? "" : "none"; Object.assign(b.style, { left: q.x + "px", top: q.y + "px" });
      if (!animate) { void b.offsetWidth; b.style.transition = ""; }
      b.setAttribute("aria-label", label(p));
    }
  }
  const pname = (id) => B.t("pl_" + id);
  function label(p) {
    const s = mode === "D9" ? p.d9 : p.sign, h = houseOf(p);
    return `${pname(p.id)}, ${B.sname(s)}${h ? `, ${B.t("houseL")} ${h}` : ""}`;
  }
  function buildPlanets() {
    pls.replaceChildren(); btns = [];
    for (const p of data.chart.planets) {
      const b = el("button", "k2-pl"); b.type = "button"; b._p = p; b.dataset.id = p.id;
      b.append(el("span", null, (PG[p.id] || "✦") + VS)); if (p.retro && !["rahu", "ketu"].includes(p.id)) b.append(el("i", null, "℞"));
      b.addEventListener("click", (e) => { e.stopPropagation(); open(b); });
      pls.append(b); btns.push(b);
    }
    firstPl = btns.find((b) => b._p.id === "sun") || btns[0] || null;
  }

  /* ── a planet's small inked note ── */
  let noteFor = null;
  function open(b) {
    if (!["planets", "done"].includes(S.state)) return;
    if (noteFor === b) return shut();
    const p = b._p, s = mode === "D9" ? p.d9 : p.sign, h = houseOf(p);
    B.haptic.tap(); play("tap", { gain: .5 }); btns.forEach((x) => x.classList.toggle("sel", x === b)); noteFor = b;
    note.replaceChildren(el("b", null, `${PG[p.id] || ""}${VS} ${pname(p.id)}${p.retro && !["rahu", "ketu"].includes(p.id) ? " ℞" : ""}`),
      el("span", "k2-where", `${B.g(s)} ${B.sname(s)}${mode === "D1" ? ` ${Math.floor(p.degree)}°` : ""}${h ? ` · ${B.t("houseL")} ${h}` : ""}`),
      el("p", null, T("k2_m_" + p.id)));
    const r = b.getBoundingClientRect(), R = host.getBoundingClientRect(), W = R.width;
    note.style.left = Math.max(110, Math.min(W - 110, r.left + r.width / 2 - R.left)) + "px"; note.style.top = r.top - R.top - 6 + "px";
    note.classList.remove("on"); void note.offsetWidth; note.classList.add("on");
  }
  function shut() { if (!noteFor) return false; noteFor = null; note.classList.remove("on"); btns.forEach((x) => x.classList.remove("sel")); return true; }
  host.addEventListener("pointerdown", (e) => { if (noteFor && !e.target.closest(".k2-pl, .k2-note")) shut(); }, true);

  /* ── D1 / D9 ── */
  swB.forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.k === mode || !data) return; B.haptic.tap(); play("tap"); shut(); mode = b.dataset.k;
    swB.forEach((x) => x.setAttribute("aria-pressed", String(x === b))); setWheel(); placePlanets(true);
    S.speak(mode === "D9" ? "k2_d9" : "k2_d1");
  }));

  /* ── the dasha strip: the mahadashas on a thin gold line, the current one bright, today marked ── */
  function buildStrip() {
    const c = data.chart, d = c.dasha, out = [];
    if (d && d.current) {
      const mon = (iso) => (B.monthYear ? B.monthYear(iso) : iso.slice(0, 7));
      out.push(el("p", "k2-now", `${PG[d.current.maha] || ""}${VS} ${pname(d.current.maha)} ${B.t("mahadasha")} · ${PG[d.current.antar] || ""}${VS} ${pname(d.current.antar)} ${B.t("antardasha")}`));
      const ms = d.mahadashas || [], t0 = +new Date(ms[0].start), t1 = +new Date(ms[ms.length - 1].end), line = el("div", "k2-line");
      for (const m of ms) {
        const a = (+new Date(m.start) - t0) / (t1 - t0), w = (+new Date(m.end) - +new Date(m.start)) / (t1 - t0), seg = el("i", m.current ? "cur" : null);
        Object.assign(seg.style, { left: a * 100 + "%", width: w * 100 + "%" });
        if (w > .07) seg.append(el("span", null, (PG[m.lord] || "") + VS));
        line.append(seg);
      }
      const now = Math.max(0, Math.min(1, (Date.now() - t0) / (t1 - t0))), dot = el("b", "k2-dot"); dot.style.left = now * 100 + "%"; line.append(dot);
      const ends = el("div", "k2-ends"); ends.append(el("span", null, ms[0].start.slice(0, 4)), el("span", null, B.t("untilL", { d: mon(d.current.antar_end) })), el("span", null, ms[ms.length - 1].end.slice(0, 4)));
      out.push(line, ends);
    }
    const row = el("div", "t2-row");
    readBtn = el("button", "t2-link", T("k2_read")); readBtn.type = "button"; readBtn.addEventListener("click", () => { B.haptic.tap(); shut(); reading(data, S.state === "done"); });
    row.append(readBtn);
    if (!c.ascendant) { const t = el("button", "t2-link", T("k2_addTime")); t.type = "button"; t.addEventListener("click", toProfile); row.append(t); }
    strip.replaceChildren(...out, row);
  }
  function toProfile() {   // the profile's own fields (time, city): out of the scene, into the app's profile
    B.haptic.tap(); onClose();
    setTimeout(() => { B.go("profile"); const u = B.S.user || {}, f = document.getElementById(u.birth_time ? "birthCity" : "birthTime"); if (f) setTimeout(() => f.focus(), 400); }, B.reduced ? 0 : 450);
  }

  /* ── a) the chart, touched ── */
  let gen = 0, T0 = [];
  const later = (my, ms, f) => T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 300) : ms));
  async function touch() {
    if (!["touch", "done", "ask"].includes(S.state)) return;
    if (S.state === "done" && data) { B.haptic.tap(); play("page"); return reading(data, true); }
    const my = ++gen; B.haptic.tap(); S.calmError(); ask.classList.remove("on"); play("wipe"); S.speak("k2_listen");
    plane.classList.add("wait");
    let r = null, err = null;
    try { [r] = await Promise.all([B.api("GET", "/api/kundli"), new Promise((res) => setTimeout(res, B.reduced ? 0 : 1100))]); }
    catch (e) { err = e; }
    if (my !== gen) return;
    plane.classList.remove("wait");
    if (err && err.code === "needs_birth_date") return needDate();
    if (err) { S.setState("touch"); S.oops(err, () => touch()); return; }
    data = r; B.store.set("astro.chSeen.chart", B.todayKey());
    chart(my);
  }
  function needDate() {
    S.setState("ask"); S.speak("k2_ask"); ask.textContent = T("k2_addDate"); ask.classList.add("on");
  }
  ask.addEventListener("click", () => {
    B.haptic.tap(); ask.classList.remove("on"); S.hideHint();
    if (!B.showOnboarding) return;
    B.showOnboarding({ canClose: true }); const my = gen;
    const wait = setInterval(() => {
      if (B.S.onboarding) return; clearInterval(wait); if (my !== gen || host.hidden) return;
      if (B.S.user && B.S.user.birth_date) { S.setState("touch"); touch(); } else needDate();
    }, 400);
  });

  /* b) the wheel draws itself in gold ink */
  function chart(my) {
    mode = "D1"; swB.forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.k === "D1")));
    setWheel(); plane.classList.remove("on"); void plane.offsetWidth; plane.classList.add("on");
    buildPlanets(); placePlanets(false); buildStrip();
    S.setState("chart"); S.speak("k2_chart"); play("chime", { gain: .6 });
    const start = B.reduced ? 300 : drawn.length * 55 + 1200;
    later(my, start, () => ignite(my, 0));
  }
  /* c) the planets ignite one by one */
  function ignite(my, i) {
    if (i < btns.length) { btns[i].classList.add("on"); play("tap", { gain: .35 }); return later(my, 380, () => ignite(my, i + 1)); }
    S.setState("planets"); sw.classList.add("on"); strip.classList.add("on");
    const c = data.chart;
    S.speak(c.ascendant ? "k2_planets" : "k2_notime", { s: c.ascendant ? B.sname(c.ascendant.sign) : "" });
    if (data.city_not_found) later(my, 5200, () => S.speak("k2_city"));
  }
  /* d) the reading on the scroll */
  function reading(r, again) {
    const a = r.reading || {}, c = r.chart, out = el("div", "reading k2-read");
    out.append(el("h2", "center", a.title || ""));
    const nk = c.moon_nakshatra; if (nk) out.append(el("p", "k2-nak", T("k2_nak", { n: nk.name, p: nk.pada })));
    if (a.overview) out.append(el("p", null, a.overview));
    if (c.ascendant && a.ascendant) out.append(B.block(`${B.t("lagna")} · ${B.g(c.ascendant.sign)} ${B.sname(c.ascendant.sign)}`, a.ascendant));
    for (const [k, v] of [["moonL", a.moon], ["sunL", a.sun], ["navamsa", a.navamsa], ["dashaL", a.dasha]]) if (v) out.append(B.block(B.t(k), v));
    const pair = el("div", "pair"), sx = el("div"), cx = el("div", "dim");
    sx.append(el("span", "label", B.t("strengths")), B.bullets(a.strengths)); cx.append(el("span", "label", B.t("challenges")), B.bullets(a.challenges)); pair.append(sx, cx);
    if ((a.strengths || []).length || (a.challenges || []).length) out.append(pair);
    if (a.advice) out.append(el("p", "advice", a.advice));
    if (r.city_not_found) out.append(el("p", "note", B.t("cityNotFound", { c: (B.S.user && B.S.user.birth_city) || "" })));
    else if (!c.ascendant) out.append(el("p", "note", B.t("noTime")));
    S.setState("reading"); S.openScroll(out, { reward: again ? null : r.charge });
    if (!again) { S.ritual(); later(gen, 1200, () => { if (S.state === "reading") S.speak("k2_reading"); }); }
  }
  S.onRolled(() => { if (S.state === "reading") S.setState("done"); });
  disc.addEventListener("click", touch);

  /* ── the cat: a purr and a word ── */
  let catAt = 0;
  function cat() { if (performance.now() - catAt < 2500) return; catAt = performance.now(); play("purr", { gain: .8, pan: -.5 }); B.haptic.soft && B.haptic.soft(); S.speak("k2_cat"); }

  function calm() {
    gen++; T0.forEach(clearTimeout); T0 = []; shut(); ask.classList.remove("on"); plane.classList.remove("on", "wait");
    sw.classList.remove("on"); strip.classList.remove("on"); pls.replaceChildren(); btns = []; firstPl = null;
  }
  return S.face({
    async onShow() {
      calm(); S.speak("k2_hello"); S.setState("hello");
      setTimeout(() => { if (S.state === "hello" && !host.hidden) S.setState("touch"); }, B.reduced ? 400 : 2400);
    },
    onHide: calm,
    back: () => shut(),
    setTexts() {
      disc.setAttribute("aria-label", T("k2_disc")); sw.setAttribute("aria-label", T("k2_switch")); if (ascT) ascT.textContent = B.t("lagna");
      if (ask.classList.contains("on")) ask.textContent = T("k2_addDate");
      if (data && strip.classList.contains("on")) buildStrip();
    },
    extra: { touch, get data() { return data; }, get mode() { return mode; }, planet: (id) => { const b = btns.find((x) => x._p.id === id); if (b) open(b); } },
  });
}

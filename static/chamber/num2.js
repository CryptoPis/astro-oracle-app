/* The armillary sphere (Room v2): hooded Medea from behind, turning the rings of a glowing brass armillary sphere, the
   raven on top (room2/num: a living video loop, station2.js the frame). The sphere (num.json `sphere`) is the interface:
     touch   a touch on the sphere (the ghost hand shows it): its rings spin faster (golden orbit trails drawn on the
             scene's light, clipped to the sphere); GET /api/numerology (life path + personal year; +35 $AST once a day)
     date    the birth date appears in small gold on a parchment slip on the stand
     number  its digits rise and merge at the sphere's heart: their sum, then the life path number, large and gold; the
             personal year smaller beside it (every digit is HTML, never the video)
     meaning both readings unroll on the parchment scroll; the day's reward glints softly (only when the server gives it)
   No birth date yet: she asks for it and opens the app's birth-date sheet; once it is saved, the touch goes on.
   Moons: date, number, meaning. */

const digitsOf = (n) => [...String(n)].map(Number);
const sum = (ds) => ds.reduce((a, d) => a + d, 0);
function lifePath(iso) {   // the server's own way (app/core/astro.py): every digit of DDMMYYYY, reduced, 11/22/33 kept
  const [y, m, d] = iso.split("-"), all = digitsOf(`${d}${m}${y}`), total = sum(all);
  let n = total; while (n > 9 && ![11, 22, 33].includes(n)) n = sum(digitsOf(n));
  return { all, total, n };
}

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { hello: 0, touch: 0, ask: 0, date: 1, number: 2, meaning: 3, done: 3 };
  let disc, ask;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "num", px: "n2", steps: ["date", "number", "meaning"], done: DONE, price: (s) => (["hello", "touch", "date"].includes(s) ? "numerology" : null),
    hints: (s) => (s === "touch" ? { g: "tap", at: [disc], k: "n2_h_touch" } : s === "ask" ? { g: "tap", at: [ask], k: "n2_h_date", up: true }
      : s === "done" ? { g: "tap", at: [disc], k: "n2_h_again", wait: 9000 } : null) });
  const host = S.el, play = S.play;
  disc = el("button", "n2-disc"); disc.type = "button";
  const slip = el("div", "x2-parch n2-slip"), big = el("div", "n2-num"), yr = el("div", "n2-year"), fly = el("div", "n2-fly");
  ask = el("button", "x2-retry n2-ask"); ask.type = "button";
  for (const n of [slip, big, yr]) n.setAttribute("aria-hidden", "true");
  big.setAttribute("aria-live", "polite");
  host.append(disc, slip, fly, big, yr, ask); S.anchor(disc);   // on the painted sphere: kept under Telegram's header

  let SPH = { x: .743, y: .295, r: .25 }, HEART = { x: .725, y: .32 }, YEAR = { x: .875, y: .405 }, SLIP = { x: .7, y: .56, w: .42 };
  S.onPlace((b, J, W) => {
    if (J.sphere) SPH = J.sphere; if (J.heart) HEART = J.heart; if (J.year) YEAR = J.year; if (J.slip) SLIP = J.slip;
    const c = S.at(SPH.x, SPH.y), r = S.wpx(SPH.r) * .92;
    Object.assign(disc.style, { left: c.x - r + "px", top: c.y - r + "px", width: r * 2 + "px", height: r * 2 + "px" });
    const h = S.at(HEART.x, HEART.y), R = S.wpx(SPH.r);
    Object.assign(big.style, { left: h.x + "px", top: h.y + "px", fontSize: Math.round(R * .8) + "px" });
    const y = S.at(YEAR.x, YEAR.y); Object.assign(yr.style, { left: Math.min(W - 30, y.x) + "px", top: y.y + "px", fontSize: Math.round(R * .26) + "px" });
    const s = S.at(SLIP.x, SLIP.y), w = Math.min(W - 24, Math.max(170, S.wpx(SLIP.w)));
    Object.assign(slip.style, { left: Math.max(12 + w / 2, Math.min(W - 12 - w / 2, s.x)) + "px", top: s.y + "px", width: w + "px" });
  });

  /* ── the rings spin faster: golden orbit trails, clipped to the sphere ── */
  const RINGS = [{ rx: .98, ry: .3, rot: -.32, sp: 1 }, { rx: .94, ry: .58, rot: .55, sp: -.75 }, { rx: .86, ry: .86, rot: 0, sp: .55 }, { rx: .7, ry: .22, rot: 1.15, sp: 1.35 }];
  let spin = 0, aim = 0, phase = 0, lastT = 0, flashAt = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    const dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t; spin += (aim - spin) * Math.min(1, dt * 1.6);
    const k = (performance.now() - flashAt) / 1400, fl = k >= 0 && k < 1 ? Math.sin(Math.PI * Math.min(1, k * 2.5)) * (1 - k) : 0;
    if (spin < .01 && fl <= 0) return;
    if (!still) phase += dt * (.5 + 2.6 * spin);
    const cx = SPH.x * aw, cy = SPH.y * ah, R = SPH.r * aw, N = 16, seg = .085;
    c.save(); c.beginPath(); c.arc(cx, cy, R * 1.02, 0, Math.PI * 2); c.clip(); c.lineCap = "round"; c.globalAlpha = 1;
    RINGS.forEach((g, i) => {
      c.save(); c.translate(cx, cy); c.rotate(g.rot);
      const head = phase * g.sp * 2.2 + i * 1.7, rx = R * g.rx * .9, ry = R * g.ry * .9;
      for (let j = 0; j < N; j++) {   // the trail: a fading arc behind its bright head
        const f = 1 - j / N, a0 = g.sp > 0 ? head - (j + 1) * seg : head + j * seg;
        c.strokeStyle = `rgba(255,${190 + 40 * f | 0},${110 + 60 * f | 0},${(.85 * spin * f ** 1.6).toFixed(3)})`; c.lineWidth = 1 + R * .022 * f;
        c.beginPath(); c.ellipse(0, 0, rx, ry, 0, a0, a0 + seg); c.stroke();
      }
      const hx = Math.cos(head) * rx, hy = Math.sin(head) * ry, hr = R * .07;
      c.globalAlpha = Math.min(1, spin); c.drawImage(SP.dot, hx - hr, hy - hr, hr * 2, hr * 2); c.globalAlpha = 1;
      c.restore();
    });
    const hx = HEART.x * aw, hy = HEART.y * ah, hr = R * (.55 + .5 * fl);
    c.globalAlpha = Math.min(1, .35 * spin + .9 * fl); c.drawImage(SP.light, hx - hr, hy - hr, hr * 2, hr * 2);
    c.restore();
  });

  /* ── a) the sphere, touched ── */
  let gen = 0, data = null, T0 = [];
  const later = (my, ms, f) => T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 300) : ms));
  async function touch() {
    if (!["touch", "done", "ask"].includes(S.state)) return;
    if (S.state === "done" && data) { B.haptic.tap(); flashAt = performance.now(); play("chime"); return meaning(data, true); }
    const my = ++gen; B.haptic.tap(); S.calmError(); ask.classList.remove("on"); aim = 1; play("whoosh"); S.speak("n2_listen");
    let r = null, err = null;
    try { [r] = await Promise.all([B.api("GET", "/api/numerology"), new Promise((res) => setTimeout(res, B.reduced ? 0 : 1300))]); }
    catch (e) { err = e; }
    if (my !== gen) return;
    if (err && err.code === "needs_birth_date") return needDate();
    if (err) { aim = .15; S.setState("touch"); S.oops(err, () => touch()); return; }
    data = r; B.store.set("astro.chSeen.num", B.todayKey());
    showDate(my, r);
  }
  /* no birth date yet: she asks; the app's birth-date sheet; once it is saved, on */
  function needDate() {
    aim = .1; S.setState("ask"); S.speak("n2_ask"); ask.textContent = T("n2_addDate"); ask.classList.add("on");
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

  /* b) the date on its slip */
  function showDate(my, r) {
    const iso = (B.S.user && B.S.user.birth_date) || "", lp = iso ? lifePath(iso) : null;
    slip.replaceChildren(); fly.replaceChildren(); big.classList.remove("on", "sum"); yr.classList.remove("on");
    if (lp) {
      const [y, m, d] = iso.split("-"), row = el("span", "n2-date");
      [d, m, y].forEach((part, i) => { if (i) row.append(el("i", null, "·")); for (const ch of part) row.append(el("b", null, ch)); });
      slip.append(row);
    }
    slip.classList.add("on"); S.setState("date"); S.speak("n2_date");
    later(my, 2000, () => rise(my, r, lp && lp.n === r.life_path ? lp : null));
  }
  /* c) the digits rise into the heart: their sum, then the number */
  function rise(my, r, lp) {
    const hb = host.getBoundingClientRect(), h = S.at(HEART.x, HEART.y), ds = [...slip.querySelectorAll("b")];
    let last = 0;
    if (!B.reduced && ds.length) ds.forEach((d, i) => {
      const b = d.getBoundingClientRect(), x = b.left + b.width / 2 - hb.left, y = b.top + b.height / 2 - hb.top, f = el("span", null, d.textContent);
      Object.assign(f.style, { left: x + "px", top: y + "px" }); fly.append(f); d.classList.add("gone");
      const dx = h.x - x, dy = h.y - y, delay = i * 120, dur = 1400; last = Math.max(last, delay + dur);
      f.animate([{ transform: "translate(-50%,-50%) scale(1)", opacity: 1 },
        { transform: `translate(calc(-50% + ${dx * .45}px), calc(-50% + ${dy * .6 - 30}px)) scale(1.5)`, opacity: 1, offset: .55 },
        { transform: `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) scale(.5)`, opacity: 0 }], { duration: dur, delay, easing: "cubic-bezier(.45,0,.35,1)", fill: "forwards" });
    });
    if (ds.length) play("whoosh", { gain: .5 });
    later(my, last + 60, () => {
      fly.replaceChildren(); flashAt = performance.now(); play("chime");
      if (lp && lp.total !== lp.n) { big.textContent = lp.total; big.classList.add("on", "sum"); later(my, 1000, () => number(my, r)); }
      else number(my, r);
    });
  }
  function number(my, r) {
    flashAt = performance.now(); B.haptic.soft && B.haptic.soft();
    big.textContent = r.life_path; big.classList.remove("sum"); big.classList.add("on"); big.classList.toggle("master", !!r.is_master);
    big.setAttribute("aria-label", `${B.t("lifePath")}: ${r.life_path}`);
    slip.classList.remove("on"); S.setState("number"); S.speak(r.is_master ? "n2_master" : "n2_number", { n: r.life_path });
    later(my, 1900, () => {
      yr.replaceChildren(el("b", null, String(r.personal_year)), el("small", null, String(r.year))); yr.classList.add("on"); play("chime", { gain: .5 });
      S.speak("n2_year", { n: r.personal_year, y: r.year });
    });
    later(my, 4200, () => meaning(r));
  }
  /* d) both readings on the scroll */
  function meaning(r, again) {
    const a = r.reading || {}, y = r.year_reading || {}, out = el("div", "reading n2-read");
    const head = el("div", "n2-head"); head.append(el("b", null, String(r.life_path)), el("span", "label", r.is_master ? `${B.t("lifePath")} · ${B.t("master")}` : B.t("lifePath")));
    out.append(head, el("h2", "center", a.title || ""), el("p", null, a.essence || ""));
    const pair = el("div", "pair"), sx = el("div"), cx = el("div", "dim");
    sx.append(el("span", "label", B.t("strengths")), B.bullets(a.strengths)); cx.append(el("span", "label", B.t("challenges")), B.bullets(a.challenges)); pair.append(sx, cx);
    out.append(pair);
    for (const [k, v] of [["purpose", a.purpose], ["love", a.love], ["career", a.career]]) if (v) out.append(B.block(B.t(k), v));
    if (a.advice) out.append(el("p", "advice", a.advice));
    const yb = el("div", "n2-yr"); yb.append(el("span", "label", B.t("personalYear", { y: r.year })), el("h3", null, `${r.personal_year} · ${y.theme || ""}`), el("p", null, y.text || ""));
    if (y.advice) yb.append(el("p", "note", y.advice));
    out.append(yb);
    S.setState("meaning"); S.openScroll(out, { reward: again ? null : r.charge });
    if (!again) { S.ritual(); later(gen, 1200, () => { if (S.state === "meaning") S.speak("n2_meaning"); }); }
  }
  S.onRolled(() => { if (S.state === "meaning") { S.setState("done"); aim = .3; } });
  disc.addEventListener("click", touch);

  function calm() {
    gen++; T0.forEach(clearTimeout); T0 = []; aim = 0; spin = 0; fly.replaceChildren(); ask.classList.remove("on");
    slip.classList.remove("on", "dim"); big.classList.remove("on", "sum", "master"); yr.classList.remove("on");
  }
  return S.face({
    async onShow() {
      calm(); S.speak("n2_hello"); S.setState("hello");
      setTimeout(() => { if (S.state === "hello" && !host.hidden) { S.setState("touch"); aim = .12; } }, B.reduced ? 400 : 2400);
    },
    onHide: calm,
    back: () => false,
    setTexts() { disc.setAttribute("aria-label", T("n2_disc")); if (ask.classList.contains("on")) ask.textContent = T("n2_addDate"); },
    extra: { touch, get data() { return data; } },
  });
}

/* The star dome (Room v2): Medea from behind, looking up through the round opening at the night sky, the opening framed
   by a stone ring of zodiac medallions (room2/horo: a living video loop, station2.js the frame; horo.json `signs`: each
   sign's medallion on the ring, `stars`: three engraved stars on it, `sky`: a line in the opening).
     period   your sign glows on its medallion (the profile's sign; the app lets any sign be read, so a touch on another
              medallion chooses it; a long press names it). Three small engraved stars on the ring are the period: day,
              week, month (a long press names each)
     reading  a star touched: GET /api/horoscope?period&sign (personal transits when it is your own sign, the "why"
              behind each area: the app's own reading) unrolls on the parchment scroll, the "why" items as small inked
              notes; the period's reward glints when the server gives it
   Over the sky, one silver line from GET /api/sky: the planet of the day, and whatever is retrograde. Moons: period,
   reading. */

const PERIODS = ["day", "week", "month"];
const STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.5l2.6 6.4 6.9.5-5.3 4.4 1.7 6.7L12 16.8l-5.9 3.7 1.7-6.7-5.3-4.4 6.9-.5z"/></svg>';

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { hello: 0, period: 0, wait: 1, reading: 2 };
  const stars = PERIODS.map((p) => { const b = el("button", "h2-star"); b.type = "button"; b.dataset.p = p; b.innerHTML = STAR; return b; });
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "horo", px: "h2", steps: ["period", "reading"], done: DONE,
    hints: (s) => (s === "period" ? { g: "tap", at: [stars[0]], k: "h2_h_period" } : null) });
  const host = S.el, play = S.play;
  const glow = el("i", "h2-sign"), skyLine = el("p", "h2-sky"), medals = el("div", "h2-medals");
  glow.setAttribute("aria-hidden", "true"); skyLine.setAttribute("aria-live", "polite");
  const medal = new Map();
  for (const s of B.SIGNS) { const b = el("button", "h2-medal"); b.type = "button"; b.dataset.sign = s; medals.append(b); medal.set(s, b); }
  host.append(medals, glow, ...stars, skyLine);

  let J = {}, sign = null, period = "day";
  const own = () => { const u = B.S.user || {}; return (u.sign && u.sign.id) || null; };
  S.onPlace((b, j, W) => {
    J = j; const R = (j.medal || .055) * b.aw;
    for (const [s, n] of medal) { const p = j.signs && j.signs[s.toLowerCase()]; if (!p) { n.hidden = true; continue; }
      const c = S.at(p[0], p[1]); Object.assign(n.style, { left: c.x - R + "px", top: c.y - R + "px", width: R * 2 + "px", height: R * 2 + "px" }); }
    (j.stars || []).forEach((p, i) => { const c = S.at(p[0], p[1]), r = Math.max(15, R * .55); Object.assign(stars[i].style, { left: c.x - r + "px", top: c.y - r + "px", width: r * 2 + "px", height: r * 2 + "px" }); });
    const low = j.ringLow != null ? j.ringLow : Math.max(...Object.values(j.signs || {}).map((p) => p[1]), 0);   // the ring's lowest medallion (a moon, no sign): the scroll opens below it
    host.style.setProperty("--h2-top", (S.at(0, low).y + R + 8).toFixed(0) + "px");
    const sk = j.sky ? S.at(j.sky.x, j.sky.y) : { x: W / 2, y: 120 }, ow = j.opening ? S.wpx(j.opening.r * 1.75) : W * .6;
    Object.assign(skyLine.style, { left: Math.max(ow / 2 + 8, Math.min(W - ow / 2 - 8, sk.x)) + "px", top: sk.y + "px", width: ow + "px" });
    mark();
  });
  /* your sign: a gold glow on its medallion and its glyph over it */
  function mark() {
    const n = sign && medal.get(sign); if (!n || n.hidden) { glow.classList.remove("on"); return; }
    Object.assign(glow.style, { left: n.style.left, top: n.style.top, width: n.style.width, height: n.style.height });
    glow.textContent = B.g(sign); glow.classList.remove("on"); void glow.offsetWidth; glow.classList.add("on");
    for (const [s, m] of medal) m.setAttribute("aria-pressed", String(s === sign));
  }
  function choose(s, say = true) {
    if (!B.SIGNS.includes(s)) return; sign = s; B.S.sign = s; mark(); syncCost(); play("shimmer");
    if (say) S.speak(s === own() ? "h2_yours" : "h2_other", { s: B.sname(s) });
  }
  function syncStars() { stars.forEach((b) => { b.classList.toggle("on", b.dataset.p === period); b.setAttribute("aria-pressed", String(b.dataset.p === period)); }); syncCost(); }
  /* the price of your own sign's week and month under their stars (a small coin and the number); nothing when free */
  function syncCost() {
    stars.forEach((b) => { let c = b.querySelector(".x2-mini");
      const g = sign && sign === own() && B.Wallet ? B.Wallet.tag("horoscope_" + b.dataset.p) : null;
      if (!g || g.free) { if (c) c.remove(); return; }
      if (!c) { c = el("span", "x2-mini"); c.setAttribute("aria-hidden", "true"); b.append(c); }
      c.innerHTML = `${S.ICON.coin}<b>${g.price}</b>`; c.classList.toggle("short", !!g.short); });
  }
  document.addEventListener("astro:wallet", syncCost);

  /* ── long presses name things: a star its period, a medallion its sign ── */
  function longPress(n, name) {
    let t = 0, long = false;
    n.addEventListener("pointerdown", () => { long = false; clearTimeout(t); t = setTimeout(() => { long = true; B.haptic.tap(); S.showTip(n, name()); }, 480); });
    for (const ev of ["pointerup", "pointercancel", "pointerleave"]) n.addEventListener(ev, () => { clearTimeout(t); S.hideTip(1400); });
    n.addEventListener("contextmenu", (e) => e.preventDefault());
    return () => long;
  }
  /* a star and a medallion can overlap (Pisces and the month's star): a touch goes to the nearest centre among the
     targets it lies on, never to whichever is on top; a keyboard click (no coordinates) goes to its own target */
  const acts = new Map();
  stars.forEach((b) => { const wasLong = longPress(b, () => T("h2_p_" + b.dataset.p));
    acts.set(b, { wasLong, run: () => { if (S.state === "wait") return; B.haptic.tap(); period = b.dataset.p; syncStars(); read(); } }); });
  for (const [s, b] of medal) { const wasLong = longPress(b, () => `${B.g(s)} ${B.sname(s)}`);
    acts.set(b, { wasLong, run: () => { if (S.state === "wait") return; if (S.state === "reading") S.closeScroll(); B.haptic.tap(); choose(s); } }); }
  /* every target's hit area is a 44 px square (::before) around its centre; on the ring they overlap (the signs are
     33-41 px apart), so a touch goes to the nearest centre among the squares it lies in: no dead zone, no theft */
  function nearest(x, y, own) {
    let best = own, bd = Infinity;
    for (const b of acts.keys()) {
      if (b.hidden || getComputedStyle(b).pointerEvents === "none") continue;
      const r = b.getBoundingClientRect(), cx = r.x + r.width / 2, cy = r.y + r.height / 2;
      if (Math.abs(x - cx) > Math.max(22, r.width / 2) || Math.abs(y - cy) > Math.max(22, r.height / 2)) continue;
      const d = Math.hypot(x - cx, y - cy); if (d < bd) { bd = d; best = b; }
    }
    return best;
  }
  host.addEventListener("click", (e) => {
    const t = e.target.closest(".h2-star, .h2-medal"); if (!t || !acts.has(t)) return;
    if (acts.get(t).wasLong()) return;
    const n = e.clientX || e.clientY ? nearest(e.clientX, e.clientY, t) : t;
    acts.get(n).run();
  });

  /* ── the reading ── */
  let gen = 0;
  async function read() {
    if (S.state === "wait") return;
    const my = ++gen; S.calmError(); S.setState("wait"); S.speak("h2_wait"); play("chime");
    let r = null, err = null;
    try { [r] = await Promise.all([B.api("GET", `/api/horoscope?period=${period}&sign=${sign}`), new Promise((res) => setTimeout(res, B.reduced ? 0 : 900))]); }
    catch (e) { err = e; }
    if (my !== gen) return;
    if (err) { S.setState("period"); S.oops(err, () => read()); return; }
    B.S.period = period; if (r.sign && r.sign.id === own()) B.store.set("astro.chSeen.horo", B.todayKey());
    const out = el("div"); B.renderHoro(out, r);
    S.setState("reading"); S.openScroll([...out.childNodes], { reward: r.charge }); S.ritual();
    setTimeout(() => { if (S.state === "reading") S.speak(r.personal ? "h2_personal" : "h2_read"); }, 900);
  }
  S.onRolled(() => { if (S.state === "reading") S.setState("period"); });

  /* ── the sky: the planet of the day and the retrogrades, one silver line ── */
  async function sky() {
    let s = B.S.sky; if (!s) try { s = B.S.sky = await B.api("GET", "/api/sky"); } catch { return; }
    if (!s || host.hidden) return;
    const parts = [];
    if (s.planet_of_day) parts.push(T("h2_pod", { p: B.pname(s.planet_of_day) }));
    if (s.retrograde && s.retrograde.length) parts.push(T("h2_retro", { p: s.retrograde.map((p) => B.pname(p)).join(", ") }));
    skyLine.textContent = parts.join(" · "); skyLine.classList.toggle("on", parts.length > 0);
  }

  function calm() { gen++; skyLine.classList.remove("on"); }
  return S.face({
    async onShow() {
      calm(); syncStars();
      const mine = own(); choose(B.S.sign && B.SIGNS.includes(B.S.sign) ? B.S.sign : mine || "Aries", false);
      S.speak(mine ? "h2_hello" : "h2_nosign"); S.setState("hello"); sky();
      setTimeout(() => { if (S.state === "hello" && !host.hidden) S.setState("period"); }, B.reduced ? 400 : 2200);
    },
    onHide: calm,
    setTexts() { stars.forEach((b) => b.setAttribute("aria-label", T("h2_p_" + b.dataset.p))); for (const [s, b] of medal) b.setAttribute("aria-label", B.sname(s)); },
    extra: { get sign() { return sign; } },
  });
}

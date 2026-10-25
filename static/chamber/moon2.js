/* The moon window (Room v2): Medea from behind at the tall window, the full moon over the castle, a black cat on the
   sill (room2/moon: a living video loop, station2.js the frame). The moon (moon.json `moon`) is the interface:
     moon    a touch on the moon (the ghost hand shows it): it glows brighter (drawn on the scene's light, clipped to its
             disc, a cold halo round it); GET /api/moon/ritual (today's phase and its ritual; +70 $AST once a day)
     phase   the phase's name and its light (illumination, age) appear in silver over the sky
     ritual  the ritual unrolls on the parchment scroll: its title, its intention, the steps each with a small moon,
             the affirmation and what to avoid; the day's reward glints softly (only when the server gives it)
   The cat: a touch, it purrs (the room's own purr) and Medea tells a small thing about today's moon (the KB's lore for
   the phase: kb.json). Moons: moon, ritual. */

const MOON_ICON = (f) => `<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.2" class="o"/>${f >= 1 ? '<circle cx="8" cy="8" r="6.2" class="l"/>' : f > 0 ? `<path class="l" d="M8 1.8A6.2 6.2 0 0 1 8 14.2A${(6.2 * (1 - 2 * f)).toFixed(2)} 6.2 0 0 ${f < .5 ? 0 : 1} 8 1.8Z"/>` : ""}</svg>`;

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el, url = (f) => new URL(`./${f}` + new URL(import.meta.url).search, import.meta.url).href;
  const DONE = { hello: 0, moon: 0, phase: 1, ritual: 2, done: 2 };
  let disc;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "moon", px: "m2", steps: ["moon", "ritual"], done: DONE,
    hints: (s) => (s === "moon" ? { g: "tap", at: [disc], k: "m2_h_moon" } : s === "done" ? { g: "tap", at: [disc], k: "m2_h_again", wait: 9000 } : null),
    creatures: { cat: () => cat() } });
  const host = S.el, play = S.play;
  disc = el("button", "m2-disc"); disc.type = "button";
  const ph = el("div", "m2-phase"); ph.setAttribute("aria-live", "polite");
  host.append(disc, ph);
  const kb = fetch(url("kb.json")).then((r) => r.json()).catch(() => ({}));

  let MN = { x: .356, y: .184, r: .062 }, SKY = { x: .47, y: .29 };
  S.onPlace((b, J, W) => {
    if (J.moon) MN = J.moon; if (J.sky) SKY = J.sky;
    const c = S.at(MN.x, MN.y), r = S.wpx(MN.r) * 1.5;
    Object.assign(disc.style, { left: c.x - r + "px", top: c.y - r + "px", width: r * 2 + "px", height: r * 2 + "px" });
    const s = S.at(SKY.x, SKY.y); Object.assign(ph.style, { left: Math.max(90, Math.min(W - 90, s.x)) + "px", top: s.y + "px" });
  });

  /* ── the moon brightens ── */
  let energy = 0, aim = 0, lastT = 0, flashAt = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    const dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t; energy += (aim - energy) * Math.min(1, dt * 1.4);
    const k = (performance.now() - flashAt) / 1600, fl = k >= 0 && k < 1 ? Math.sin(Math.PI * Math.min(1, k * 2)) * (1 - k) : 0;
    const e = energy + fl * .8; if (e < .01) return;
    const x = MN.x * aw, y = MN.y * ah, r = MN.r * aw, br = still ? 1 : 1 + .05 * Math.sin(t * .9);
    c.globalAlpha = Math.min(1, .55 * e * br); c.drawImage(SP.cold, x - r * 5, y - r * 5, r * 10, r * 10);           // the halo in the clouds
    c.save(); c.beginPath(); c.arc(x, y, r * 1.02, 0, Math.PI * 2); c.clip();                                       // the disc itself
    c.globalAlpha = Math.min(1, .7 * e); c.drawImage(SP.cold, x - r * 1.4, y - r * 1.4, r * 2.8, r * 2.8); c.restore();
  });

  /* ── a) the moon, touched ── */
  let gen = 0, data = null;
  async function touch() {
    if (S.state !== "moon" && S.state !== "done") return;
    if (S.state === "done" && data) { B.haptic.tap(); flashAt = performance.now(); play("chime"); return ritual(data, true); }
    const my = ++gen; B.haptic.tap(); S.calmError(); flashAt = performance.now(); aim = .6; play("chime"); S.speak("m2_listen");
    let r = null, err = null;
    try { [r] = await Promise.all([B.api("GET", "/api/moon/ritual"), new Promise((res) => setTimeout(res, B.reduced ? 0 : 900))]); }
    catch (e) { err = e; }
    if (my !== gen) return;
    if (err) { aim = .15; S.setState("moon"); S.oops(err, () => touch()); return; }
    data = r; aim = 1; B.store.set("astro.chSeen.moon", B.todayKey());
    /* b) its name and light in silver over the sky */
    const m = r.moon || {}, name = (B.MOON_NAMES[m.code] && B.MOON_NAMES[m.code][B.S.lang]) || m.name || "";
    ph.replaceChildren(el("b", null, name), el("small", null, `${B.t("illum", { n: m.illumination })} · ${B.t("moonAge", { n: m.age_days })}`));
    ph.classList.add("on"); S.setState("phase"); S.speak("m2_phase");
    setTimeout(() => { if (my === gen && S.state === "phase") ritual(r); }, B.reduced ? 300 : 2600);
  }
  /* c) the ritual on the scroll */
  function ritual(r, again) {
    const ri = r.ritual || {}, m = r.moon || {}, f = Math.max(0, Math.min(1, (m.illumination || 0) / 100));
    const out = el("div", "reading m2-ritual"), steps = el("ol", "m2-steps");
    (ri.steps || []).forEach((x) => { const li = el("li"), ic = el("span", "m2-step"); ic.innerHTML = MOON_ICON(f); li.append(ic, el("span", null, x)); steps.append(li); });
    out.append(el("h2", "center", ri.title || ""), el("p", null, ri.intention || ""), el("span", "label", B.t("ritual")), steps);
    if (ri.affirmation) out.append(B.block(B.t("affirmation"), ri.affirmation));
    if (ri.avoid) out.append(el("p", "note", `${B.t("avoid")}: ${ri.avoid}`));
    S.setState("ritual"); S.openScroll(out, { reward: again ? null : r.reward });
    if (!again) { S.ritual(); setTimeout(() => { if (S.state === "ritual") S.speak("m2_ritual"); }, 1200); }
  }
  S.onRolled(() => { if (S.state === "ritual") { S.setState("done"); aim = .35; } });
  disc.addEventListener("click", touch);

  /* ── the cat: a purr, and a small thing about today's moon ── */
  let catAt = 0, catN = 0;
  async function cat() {
    if (performance.now() - catAt < 2500) return; catAt = performance.now();
    play("purr", { gain: .8, pan: -.4 }); B.haptic.soft && B.haptic.soft();
    const K = (await kb).moon || {}, code = (data && data.moon && data.moon.code) || (B.moonNow() || {}).code, P = K[code];
    const lang = P && (P[B.S.lang] || P.en);
    const fact = lang && [lang.lore, lang.advice, lang.supportive].filter(Boolean)[catN++ % 3];
    if (!fact) return S.speak("m2_cat");
    const s = String(fact).trim(), mid = s.search(/[,:;—]\s/);
    S.speak("x2_raw", { s: mid > 14 && mid < s.length - 14 ? s.slice(0, mid + 1) + "|" + s.slice(mid + 2) : s });
  }

  function calm() { gen++; aim = 0; energy = 0; ph.classList.remove("on"); }
  return S.face({
    async onShow() {
      calm(); S.speak("m2_hello"); S.setState("hello");
      setTimeout(() => { if (S.state === "hello" && !host.hidden) { S.setState("moon"); aim = .12; } }, B.reduced ? 400 : 2400);
    },
    onHide: calm,
    setTexts() { disc.setAttribute("aria-label", T("m2_disc")); },
  });
}

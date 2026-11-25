/* The coffee cup (Room v2): Medea in her gold mask lifts and studies the cup (room2/coffee: a living video loop,
   station2.js the frame). The cup and its saucer (coffee.json `cup`, `saucer`) are where it happens:
     photo    she asks: drink your coffee, turn the cup over, show it to me. A parchment slides onto the table: a camera
              (the app's live camera with its round guide, else the phone's) and a gallery, their names under them
     grounds  the photo goes to POST /api/vision/coffee (never stored; at most 8 MB, prepared on the phone as the panel
              does): steam swirls up over the cup, gold dust drifts round it, a soft glow; one patient line from her
     symbols  the shapes she found appear one by one as glowing ink sketches over the saucer (ink2.js), each named
     reading  the reading unrolls on the parchment scroll (the tarot's; the app's own coffee reading inside), a reward
              glints. Closing it leaves the sketches on the saucer; a touch on the cup asks again
   Errors (no cup, too dark, too large, the spirits silent, the day's limit) are her kind words, with a way to try again
   (the same photo when it was fine, a new one when it was not). Moons: photo, grounds, reading. */

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el, url = (f) => new URL(`./${f}` + new URL(import.meta.url).search, import.meta.url).href;
  const DONE = { hello: 0, photo: 0, grounds: 1, symbols: 2, reading: 3, done: 3 };
  let photo, cupBtn;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "coffee", px: "c2", steps: ["photo", "grounds", "reading"], done: DONE, price: (s) => (["hello", "photo"].includes(s) ? "coffee" : null),
    errs: { photo: "c2_e_photo" },
    hints: (s) => (s === "photo" ? { g: "tap", at: [photo.take], k: "c2_h_photo", up: true } : s === "done" ? { g: "tap", at: [cupBtn], k: "c2_h_again", wait: 7000 } : null) });
  const host = S.el, play = S.play;
  photo = S.photoParch({ facing: "environment", shape: "cup", hint: "camHintCup", onBlob: (b) => read(b) });
  photo.el.classList.add("c2-photo");
  cupBtn = el("button", "c2-cup"); cupBtn.type = "button";
  const syms = el("div", "c2-syms"); syms.setAttribute("aria-live", "polite");
  host.append(cupBtn, syms);
  const ink = import(url("ink2.js")).catch(() => null), kb = fetch(url("kb.json")).then((r) => r.json()).catch(() => ({}));

  let CUP = { x: .53, y: .705, r: .07 }, SAU = { x: .515, y: .741, rx: .16, ry: .026 };
  S.onPlace((b, J, W) => {
    if (J.cup) CUP = J.cup; if (J.saucer) SAU = J.saucer;
    const c = S.at(CUP.x, CUP.y), r = S.wpx(CUP.r) * 1.25;
    Object.assign(cupBtn.style, { left: c.x - r + "px", top: c.y - r + "px", width: r * 2 + "px", height: r * 2 + "px" });
    const w = Math.min(W - 24, Math.max(S.wpx(.86), 300)), s = S.at(SAU.x, SAU.y);
    Object.assign(syms.style, { left: (W - w) / 2 + "px", width: w + "px", top: s.y - S.wpx(.04) + "px" });
    const pw = Math.min(W - 40, 320); Object.assign(photo.el.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  /* ── the cup while she reads: steam swirling up, gold dust drifting round, a soft glow ── */
  const SOFT = (() => { const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d");
    const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, "rgba(236,232,240,.55)"); gr.addColorStop(.5, "rgba(220,214,230,.18)"); gr.addColorStop(1, "rgba(210,200,220,0)");
    g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return c; })();
  let energy = 0, aim = 0, lastT = 0, puffs = [], dust = [];
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    const dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t; energy += (aim - energy) * Math.min(1, dt * 1.6);
    const x = CUP.x * aw, y = CUP.y * ah, r = CUP.r * aw, e = energy;
    if (e < .01 && !puffs.length && !dust.length) return;
    c.globalAlpha = Math.min(1, e * (.55 + (still ? 0 : .12 * Math.sin(t * 1.7)))); c.drawImage(SP.light, x - r * 3, y - r * 2.6, r * 6, r * 5);   // the glow
    if (!still && S.lv.life !== "static") {
      const full = S.lv.life === "full";
      if (e > .2 && Math.random() < dt * (full ? 14 : 6) * e) puffs.push({ x: (Math.random() - .5) * 1.3, y: 0, a: Math.random() * 6.28, s: .5 + Math.random() * .5, t: 0, life: 2.4 + Math.random() * 1.4 });
      if (e > .2 && dust.length < (full ? 38 : 14) * e) dust.push({ a: Math.random() * 6.28, d: 1.1 + Math.random() * 1.6, h: -.4 - Math.random() * 2.2, sp: (.3 + Math.random() * .5) * (Math.random() < .5 ? -1 : 1), t: 0, life: 3 + Math.random() * 3 });
      for (const p of puffs) { p.t += dt; p.y -= dt * r * (1.6 + p.s); p.a += dt * 1.3; }
      puffs = puffs.filter((p) => p.t < p.life);
      for (const p of puffs) { const k = p.t / p.life, sway = Math.sin(p.a) * r * (.3 + k * .9), R = r * (.5 + k * 2.4) * (.7 + p.s * .6);   // the steam: rising, turning, widening
        c.globalAlpha = Math.sin(Math.PI * k) * (1 - k * .5) * .4 * e; c.drawImage(SOFT, x + p.x * r + sway - R, y - r * .55 + p.y - R, R * 2, R * 2); }
      for (const d of dust) { d.t += dt; d.a += dt * d.sp * .6; }
      dust = dust.filter((d) => d.t < d.life);
      for (const d of dust) { const k = d.t / d.life, X = x + Math.cos(d.a) * r * d.d, Y = y + d.h * r * .5 + Math.sin(d.a) * r * .35 - k * r * .5, R = Math.max(1.6, r * .06);
        c.globalAlpha = Math.sin(Math.PI * k) * .9 * e; c.drawImage(SP.dot, X - R * 2, Y - R * 2, R * 4, R * 4); }
    }
  });

  /* ── a) the photo ── */
  let blob = null, gen = 0;
  function ask(key) { S.calmError(); photo.el.classList.add("on"); S.setState("photo"); if (key) S.speak(key); }
  /* ── b) the grounds: the photo goes to her ── */
  async function read(b) {
    if (S.state !== "photo") return;
    blob = b; const my = ++gen; photo.el.classList.remove("on"); S.calmError();
    S.setState("grounds"); S.speak("c2_look"); aim = 1; play("shimmer");
    let r = null, err = null;
    try { const fd = new FormData(); fd.append("file", blob, "photo.jpg");
      [r] = await Promise.all([B.api("POST", "/api/vision/coffee", fd), new Promise((res) => setTimeout(res, B.reduced ? 0 : 2600))]); }
    catch (e) { err = e; }
    if (my !== gen || S.state !== "grounds") return;
    aim = .15;
    if (err) {   // the same photo again when it was fine; a new one when it was not
      const fresh = ["bad_photo", "too_large"].includes(err.code); if (fresh) blob = null;
      S.setState("photo"); photo.el.classList.add("on");
      S.oops(err, fresh || err.code === "daily_quota" ? null : () => { photo.el.classList.remove("on"); S.setState("photo"); read(blob); });
      return;
    }
    blob = null;   // used once, then dropped: the phone keeps no copy either
    play("reveal"); B.store.set("astro.chSeen.coffee", B.todayKey());
    showSymbols(r);
  }
  /* ── c) the shapes in the grounds, sketched in glowing ink over the saucer ── */
  async function showSymbols(r) {
    const list = (r.reading && r.reading.symbols) || [], my = gen;
    S.setState("symbols"); syms.replaceChildren();
    if (!list.length) return toReading(r);
    S.speak("c2_symbols");
    const [I, K] = await Promise.all([ink, kb]);
    list.slice(0, 4).forEach((sy, i) => setTimeout(() => {
      if (my !== gen || S.state !== "symbols") return;
      const id = I ? I.sketchFor(sy.symbol, K.coffee) : null, d = (I && (I.SKETCH[id] || I.SWIRL)) || "";
      const n = el("figure", "c2-sym"); n.style.setProperty("--i", i);
      n.innerHTML = `<svg viewBox="0 0 48 48" aria-hidden="true"><path pathLength="1" d="${d}"/></svg>`;
      n.append(el("figcaption", null, sy.symbol)); syms.append(n); play("pick"); B.haptic.soft && B.haptic.soft();
    }, (B.reduced ? 200 : 1100) * i));
    setTimeout(() => { if (my === gen && S.state === "symbols") toReading(r); }, (B.reduced ? 200 : 1100) * Math.min(4, list.length) + 1800);
  }
  /* ── d) the reading on the scroll ── */
  function toReading(r) {
    S.setState("reading");
    S.openScroll(B.coffeeView(r.reading), { again: () => again(), againKey: "c2_againBtn", reward: r.charge });
    S.ritual();
  }
  function again() { gen++; syms.replaceChildren(); aim = 0; ask("c2_again"); }
  S.onRolled(() => { if (S.state === "reading") { S.setState("done"); syms.classList.add("rest"); } });
  cupBtn.addEventListener("click", () => { if (S.state === "done") { B.haptic.tap(); play("wipe"); syms.classList.remove("rest"); again(); } });

  function calm() { gen++; blob = null; aim = 0; energy = 0; puffs = []; dust = []; syms.replaceChildren(); syms.classList.remove("rest"); photo.el.classList.remove("on"); }
  return S.face({
    async onShow() {
      calm(); S.speak("c2_hello"); S.setState("hello");
      setTimeout(() => { if (S.state === "hello" && !host.hidden) ask(); }, B.reduced ? 600 : 3200);
    },
    onHide: calm,
    setTexts() { photo.setTexts(); cupBtn.setAttribute("aria-label", T("c2_cup")); },
  });
}

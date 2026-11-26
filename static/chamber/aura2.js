/* The aura mirror (Room v2): Medea from behind before the tall gilded mirror, her own silhouette in its glass made of
   coloured smoke (room2/aura: a living video loop, station2.js the frame). The glass (aura.json `glass`, arched at its
   top) is where it happens, everything drawn on it clipped to it:
     face     she asks to see your face in the mirror: a parchment with the selfie camera only (the app's live front camera,
              its oval guide; no gallery, no file picker). On the phone she asks you to turn your face slowly to the left,
              then to the right (liveness.js, self-hosted, loaded here only); only the one frontal frame is sent, with
              source=live; a failed check sends nothing and costs nothing
     colours  the photo goes to POST /api/vision/aura (never stored): the colours in the glass swirl faster and brighter
     bands    your aura's colours (the reading's hexes) rise in the glass as glowing bands of smoke, one after another
     reading  the reading unrolls on the parchment scroll (the app's own aura reading); closing it leaves your colours in
              the glass; a touch on the mirror asks again
   Errors are her kind words with a way to try again. Moons: face, colours, reading. */

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { hello: 0, face: 0, colours: 1, bands: 2, reading: 3, done: 3 };
  let photo, glassBtn;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "aura", px: "u2", steps: ["face", "colours", "reading"], done: DONE, price: (s) => (["hello", "face"].includes(s) ? "aura" : null),
    errs: { photo: "u2_e_photo", live: "u2_e_live" },
    hints: (s) => (s === "face" ? { g: "tap", at: [photo.take], k: "u2_h_face", up: true } : s === "done" ? { g: "tap", at: [glassBtn], k: "u2_h_again", wait: 8000 } : null) });
  const host = S.el, play = S.play;
  const base = new URL("./", import.meta.url).href, fake = () => (B.S.demo && window.__astroLiveFake) || null;   // the fake detector: demo builds' tests only
  photo = S.photoParch({ facing: "user", shape: "face", hint: "camHintFace", cam: "selfie", onBlob: (b, m) => read(b, m),
    live: async (c) => { const LV = await import(new URL(`./liveness.js?v=${V}`, import.meta.url).href); return LV.guide(c, { base, v: V, fake: fake() }); } });
  glassBtn = el("button", "u2-glass"); glassBtn.type = "button";
  const names = el("div", "u2-names"); names.setAttribute("aria-live", "polite");
  host.append(glassBtn, names); S.anchor(glassBtn);   // on the painted glass: kept under Telegram's header

  let G = { x: .545, y: .15, w: .4, h: .665 };
  S.onPlace((b, J, W) => {
    if (J.glass) G = J.glass;
    const p = S.at(G.x, G.y); Object.assign(glassBtn.style, { left: p.x + "px", top: p.y + "px", width: S.wpx(G.w) + "px", height: G.h * b.ah + "px" });
    const n = S.at(G.x + G.w / 2, G.y + G.h * .86); Object.assign(names.style, { left: Math.min(W - 70, n.x) + "px", top: n.y + "px", width: Math.min(S.wpx(G.w) * 1.1, 200) + "px" });
    const pw = Math.min(W - 40, 320); Object.assign(photo.el.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  /* ── the glass: the colours swirl (faster while she looks), then yours rise as bands of smoke ── */
  const sprites = new Map();
  const tint = (hex) => { if (sprites.has(hex)) return sprites.get(hex);
    const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d"), m = /^#?([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(hex) || [0, "c0", "a0", "ff"];
    const [r, gg, b] = [1, 2, 3].map((i) => parseInt(m[i], 16)); const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    gr.addColorStop(0, `rgba(${r},${gg},${b},.75)`); gr.addColorStop(.45, `rgba(${r},${gg},${b},.28)`); gr.addColorStop(1, `rgba(${r},${gg},${b},0)`);
    g.fillStyle = gr; g.fillRect(0, 0, 64, 64); sprites.set(hex, c); return c; };
  const SWIRL = ["#8b6cff", "#ff6fae", "#3fb8d8", "#e2bd6a", "#b46cff"];
  let energy = 0, aim = 0, spin = 0, lastT = 0, bands = [], bandsAt = 0;
  S.lv.onDraw((c, t, { aw, ah, still }) => {
    const dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t; energy += (aim - energy) * Math.min(1, dt * 1.6);
    if (energy < .01 && !bands.length) return;
    const x0 = G.x * aw, y0 = G.y * ah, w = G.w * aw, h = G.h * ah, cx = x0 + w / 2, cy = y0 + h * .34;
    if (!still) spin += dt * (.25 + 3.2 * energy * energy);
    c.save(); c.beginPath(); c.moveTo(x0, y0 + h); c.lineTo(x0, y0 + w * .5); c.arc(cx, y0 + w * .5, w / 2, Math.PI, 0); c.lineTo(x0 + w, y0 + h); c.closePath(); c.clip();   // the glass
    if (energy > .01) for (let i = 0; i < 14; i++) {   // the swirl round her silhouette
      const a = spin * (1 + (i % 3) * .35) + i * 2.4, d = w * (.12 + .3 * ((i * .37) % 1)), R = w * (.22 + .1 * Math.sin(t * .7 + i));
      c.globalAlpha = Math.min(1, .3 * energy); c.drawImage(tint(SWIRL[i % SWIRL.length]), cx + Math.cos(a) * d - R, cy + Math.sin(a) * d * 1.6 - R, R * 2, R * 2);
    }
    const kb = Math.min(1, (performance.now() - bandsAt) / 1200);
    bands.forEach((col, i) => {   // your colours: bands of smoke, one above the other, breathing and drifting sideways
      const appear = Math.max(0, Math.min(1, kb * bands.length * 1.2 - i * .9)), yb = y0 + h * (.1 + .42 * (i + .5) / bands.length);   // round her reflection, above the arm that crosses the glass
      for (let k = 0; k < 9; k++) {
        const u = k / 8, X = x0 + w * (.2 + .74 * u) + Math.sin(t * .5 + k + i) * w * .03, Y = yb + Math.sin(t * .8 + u * 5 + i * 2) * h * .03, R = w * (.16 + .05 * Math.sin(t * .6 + k));
        c.globalAlpha = appear * (still ? .55 : .48 + .12 * Math.sin(t * 1.1 + k + i)); c.drawImage(tint(col), X - R, Y - R * .7, R * 2, R * 1.4);
      }
    });
    c.restore();
  });

  /* ── a) the face ── */
  let blob = null, gen = 0;
  function ask(key) { S.calmError(); photo.el.classList.add("on"); S.setState("face"); if (key) S.speak(key); }
  /* ── b) the colours swirl while she looks ── */
  async function read(b, meta) {
    if (S.state !== "face") return;
    blob = b; const my = ++gen; photo.el.classList.remove("on"); S.calmError(); bands = []; names.replaceChildren();
    S.setState("colours"); S.speak("u2_look"); aim = 1; play("shimmer");
    let r = null, err = null;
    try { const fd = new FormData(); fd.append("file", blob, "photo.jpg"); fd.append("source", "live"); fd.append("liveness", (meta && meta.liveness) || "unavailable");
      [r] = await Promise.all([B.api("POST", "/api/vision/aura", fd), new Promise((res) => setTimeout(res, B.reduced ? 0 : 2600))]); }
    catch (e) { err = e; }
    if (my !== gen || S.state !== "colours") return;
    aim = .15;
    if (err) {
      const fresh = ["bad_photo", "too_large"].includes(err.code); if (fresh) blob = null;
      S.setState("face"); photo.el.classList.add("on");
      S.oops(err, fresh || err.code === "daily_quota" ? null : () => { photo.el.classList.remove("on"); S.setState("face"); read(blob, meta); });
      return;
    }
    blob = null;   // used once, then dropped: the phone keeps no copy either
    play("reveal"); B.store.set("astro.chSeen.aura", B.todayKey());
    /* c) your colours rise in the glass */
    const cols = ((r.reading && r.reading.colors) || []).slice(0, 4);
    bands = cols.map((x) => x.hex || "#8b6cff"); bandsAt = performance.now(); aim = .1;
    names.replaceChildren(...cols.map((x, i) => { const n = el("span", "u2-name", x.name); n.style.setProperty("--c", x.hex || "#c8b8ff"); n.style.setProperty("--i", i); return n; }));
    S.setState("bands"); S.speak("u2_colours");
    setTimeout(() => { if (my === gen && S.state === "bands") toReading(r); }, B.reduced ? 400 : 1200 + 700 * cols.length);
  }
  /* ── d) the reading on the scroll ── */
  function toReading(r) {
    S.setState("reading");
    S.openScroll(B.auraView(r.reading), { again: () => again(), againKey: "u2_againBtn", reward: r.charge });
    S.ritual();
  }
  function again() { gen++; bands = []; names.replaceChildren(); aim = 0; ask("u2_again"); }
  S.onRolled(() => { if (S.state === "reading") S.setState("done"); });
  glassBtn.addEventListener("click", () => { if (S.state === "done") { B.haptic.tap(); play("wipe"); again(); } });

  function calm() { gen++; blob = null; aim = 0; energy = 0; bands = []; names.replaceChildren(); photo.el.classList.remove("on"); }
  return S.face({
    async onShow() {
      calm(); S.speak("u2_hello"); S.setState("hello"); aim = .2;
      setTimeout(() => { if (S.state === "hello" && !host.hidden) ask(); }, B.reduced ? 500 : 3000);
    },
    onHide: calm,
    setTexts() { photo.setTexts(); glassBtn.setAttribute("aria-label", T("u2_glass")); },
  });
}

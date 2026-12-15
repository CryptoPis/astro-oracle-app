/* The rug (knowledge/claude/ROOM_OBJECTS.md): a one-minute breathing practice. Its scene is its own Flow loop
   (static/next/media/meditation-loop.*.mp4: Medea seated on the rug from behind, a ring of candles, a violet glow).
     choose   one line from her, 1 or 3 minutes, a quiet count of the days practised (GET /api/meditation)
     breathe  a ring of light over the rug grows and shrinks with the breath: in 4 s, hold 2 s, out 6 s (five breaths a
              minute); the word for each part and the time left; "stop" at any moment, nothing lost
     done     her thanks; the practice is counted (POST /api/meditation), no coins: calm is its own reward
   Not medical advice. Moons: choose, breathe, done. Later: Medea's voice. */

const IN = 4, HOLD = 2, OUT = 6, CYCLE = IN + HOLD + OUT;

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { choose: 1, breathe: 2, done: 3 };
  let gen = 0, T0 = [], raf = 0, t0 = 0, len = 60, info = null, last = "";
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "meditation", px: "md", steps: ["choose", "breathe", "done"], done: DONE });
  const host = S.el, play = S.play;

  /* the breath in the light: the candle ring and the violet glow swell on the in-breath and settle on the out-breath */
  let P = { glow: { x: .5, y: .56 }, ring: { x: .5, y: .8 }, r: .16 };
  let breath = 0, aim = 0, lit = 0;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    lit += (aim - lit) * (still ? 1 : .04);
    if (lit < .01) return;
    const k = .35 + .65 * breath, R = P.r * aw * (.75 + .6 * k);
    c.globalAlpha = Math.min(1, lit * (.25 + .45 * k));
    c.drawImage(SP.light, P.glow.x * aw - R, P.glow.y * ah - R, R * 2, R * 2);
    const G = P.r * 1.9 * aw; c.globalAlpha = Math.min(1, lit * (.12 + .3 * k));
    c.drawImage(SP.light, P.ring.x * aw - G, P.ring.y * ah - G * .4, G * 2, G * .8);
    c.globalAlpha = 1;
  });

  const parch = el("div", "x2-parch md-parch");
  const ring = el("div", "md-ring"), word = el("p", "md-word"), left = el("p", "md-left"), stop = el("button", "t2-link md-stop");
  stop.type = "button"; stop.addEventListener("click", () => { B.haptic.tap(); halt(); choose(true); });
  const breathe = el("div", "md-breathe"); breathe.append(ring, word, left, stop);
  host.append(parch, breathe);
  S.onPlace((b, J, W) => {
    if (J.glow) P = J.glow;
    const pw = Math.min(W - 24, 340); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
    const a = S.at(P.glow.x, P.glow.y); Object.assign(breathe.style, { left: a.x + "px", top: a.y + "px" });
  });

  const btn = (cls, text, f) => { const b = el("button", cls, text); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(b); }); return b; };
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); }
  const days = () => (info && info.days ? T("md_days", { n: info.days, w: info.week_days }) : "");

  async function load() {
    const my = ++gen;
    try { info = await B.api("GET", "/api/meditation"); } catch { info = null; }   // the practice works without the count
    if (my !== gen) return;
    choose();
  }

  /* ── choose ── */
  function choose(quiet) {
    aim = .3; breath = .3; breathe.classList.remove("on"); S.setState("choose"); if (!quiet) S.speak(info && info.days ? "md_back" : "md_hello");
    const nodes = [el("p", "md-line", T("md_intro")), el("div", "md-btns")];
    nodes[1].append(btn("c2-go", T("md_one"), () => start(60)), btn("c2-go md-three", T("md_three"), () => start(180)));
    const d = days(); if (d) nodes.push(el("p", "md-count", d));
    nodes.push(el("p", "md-note", T("md_note")));
    show(nodes);
  }

  /* ── breathe ── */
  function start(sec) {
    gen++; len = sec; last = ""; parch.classList.remove("on"); aim = 1; S.setState("breathe"); S.speak("md_settle");
    stop.textContent = T("md_stop"); breathe.classList.add("on"); play("candle");
    t0 = performance.now() + 2500;   // a moment to settle before the first breath
    word.textContent = T("md_ready"); left.textContent = fmt(sec);
    cancelAnimationFrame(raf); raf = requestAnimationFrame(tick);
  }
  const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.max(0, Math.ceil(s) % 60)).padStart(2, "0")}`;
  function tick(now) {
    if (host.hidden) return;
    const t = (now - t0) / 1000;
    if (t < 0) { breath = .3; ring.style.transform = "translate(-50%,-50%) scale(.55)"; raf = requestAnimationFrame(tick); return; }
    if (t >= len) return finish();
    const c = t % CYCLE;
    let part, k;
    if (c < IN) { part = "in"; k = ease(c / IN); }
    else if (c < IN + HOLD) { part = "hold"; k = 1; }
    else { part = "out"; k = 1 - ease((c - IN - HOLD) / OUT); }
    breath = k;
    ring.style.transform = `translate(-50%,-50%) scale(${(.55 + .45 * k).toFixed(3)})`;
    if (part !== last) { last = part; word.textContent = T("md_" + part); if (part === "in" && B.haptic.soft) B.haptic.soft(); }
    left.textContent = fmt(len - t);
    raf = requestAnimationFrame(tick);
  }
  const ease = (x) => .5 - .5 * Math.cos(Math.PI * x);
  function halt() { cancelAnimationFrame(raf); raf = 0; breathe.classList.remove("on"); }

  /* ── done ── */
  async function finish() {
    halt(); aim = .5; breath = .5; S.setState("done"); play("chime"); B.haptic.ok && B.haptic.ok(); S.ritual(); S.speak("md_thanks");
    show([el("p", "md-line", T("md_done"))]);
    const my = ++gen;
    try { const r = await B.api("POST", "/api/meditation", { minutes: Math.round(len / 60) }); if (my !== gen) return; info = r; } catch { if (my !== gen) return; }
    const nodes = [el("p", "md-line", T("md_done"))], d = days(); if (d) nodes.push(el("p", "md-count", d));
    nodes.push(btn("c2-go", T("md_again"), () => choose(true)));
    show(nodes);
  }

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; halt(); parch.classList.remove("on"); aim = 0; }
  return S.face({
    async onShow() { calm(); await load(); },
    onHide: calm,
    back: () => { if (S.state === "breathe") { halt(); choose(true); return true; } return false; },
  });
}

/* The guide spirit (Room v2): a small, slightly funny sheet ghost who lives in the room (only the room: it is part of
   room2.js's view, so it is never inside a station). Drawn in code: an SVG sheet, two black oval eyes, a soft wavy hem
   (SMIL: its path breathes, iOS included), semi-transparent with a faint cool-white glow, ~80 px tall; it floats with a
   slow bob and tilt, blinks, leans and looks toward what it talks about. Reduced motion: still, fades only; LITE: no
   hem ripple, no glow filter.
   - the first visit (until the tour is done or skipped): it peeks from behind the chest, waves, then floats to the
     tarot table, the crystal ball and the chest, a small speech bubble at each (the object glows softly); a tap
     anywhere: the next; the last: "Touch anything that glows. I'll be around."
   - later: after ~15 s untouched it peeks from behind an object or a screen edge, looks at you, hides (once a minute
     at most)
   - a tap on it: a little jump and a soft "boo" (the effects switch rules it), one bubble: a hint for an object not
     tried yet, or the day's tiny omen (the daily energy the app already loaded: its lucky number or its quote); one
     bubble at a time, gone after 5 s
   - Halloween (Oct 25 - Nov 1, the person's own date): it holds a tiny glowing jack-o'-lantern
   - the profile's "Guide spirit" switch (astro.ghost) turns it off; the tour's end and the tried objects are kept in
     localStorage (B.store: try/catch inside). */

const SVG_GHOST = `<svg class="gh-svg" viewBox="0 0 100 124" aria-hidden="true">
  <defs><radialGradient id="ghFill" cx="40%" cy="28%" r="78%"><stop offset="0" stop-color="#fff"/><stop offset=".6" stop-color="#eef2fb"/><stop offset="1" stop-color="#c3cde6"/></radialGradient></defs>
  <path class="gh-arm gh-arm-l" d="M20 56C9 57 3 65 6 71c3 4 9 1 15-5z"/>
  <g class="gh-arm gh-arm-r"><path d="M80 56c11 1 17 9 14 15-3 4-9 1-15-5z"/>
    <g class="gh-pump"><path class="gh-pst" d="M91 70c0-3 1-5 3-6"/><ellipse cx="91" cy="79" rx="9.5" ry="8"/><ellipse class="gh-pseg" cx="91" cy="79" rx="4.2" ry="8"/>
      <path class="gh-pface" d="M85.6 77.4l2.4-2.6 2.2 2.6zM92 77.4l2.4-2.6 2.2 2.6zM85.4 81.2q5.6 3.6 11.2 0l-2 .6-1.2 1.2-1.4-1-1.4 1-1.4-1-1.4 1-1.2-1.2z"/></g></g>
  <path class="gh-sheet" d="M50 5C27 5 17 25 17 50L14 101Q20 109 26 102Q32 95 38 102Q44 109 50 102Q56 95 62 102Q68 109 74 102Q80 95 86 101L83 50C83 25 73 5 50 5Z">
    <animate attributeName="d" dur="2.6s" repeatCount="indefinite" calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"
      values="M50 5C27 5 17 25 17 50L14 101Q20 109 26 102Q32 95 38 102Q44 109 50 102Q56 95 62 102Q68 109 74 102Q80 95 86 101L83 50C83 25 73 5 50 5Z;M50 5C27 5 17 25 17 50L13 100Q20 95 26 102Q32 109 38 102Q44 95 50 102Q56 109 62 102Q68 95 74 102Q80 109 87 102L83 50C83 25 73 5 50 5Z;M50 5C27 5 17 25 17 50L14 101Q20 109 26 102Q32 95 38 102Q44 109 50 102Q56 95 62 102Q68 109 74 102Q80 95 86 101L83 50C83 25 73 5 50 5Z"/></path>
  <path class="gh-fold" d="M27 68c-2 10-2 20-1 29M73 68c2 10 2 20 1 29"/>
  <g class="gh-look"><g class="gh-eyes"><ellipse cx="39.5" cy="45" rx="5.6" ry="8"/><ellipse cx="60.5" cy="45" rx="5.6" ry="8"/>
    <circle class="gh-glint" cx="41.4" cy="41.6" r="1.7"/><circle class="gh-glint" cx="62.4" cy="41.6" r="1.7"/></g>
    <ellipse class="gh-mouth" cx="50" cy="61" rx="3.4" ry="4.4"/></g>
</svg>`;
const TOUR = ["hi", "tarot", "sphere", "gift", "last"];
const IDLE_MS = 15000, PEEK_GAP = 60000, BUBBLE_MS = 5000;

export function halloween(d = new Date()) { const m = d.getMonth(), day = d.getDate(); return (m === 9 && day >= 25) || (m === 10 && day <= 1); }

export function createGhost({ host, B, T, lv, sound, glow, canShow = () => true, life = "full", onTourEnd = () => {} }) {
  const el = B.el, play = (n, o) => sound && sound.play(n, o);
  const layer = el("div", "gh-layer"), veil = el("div", "gh-tour"), pos = el("div", "gh"), clip = el("div", "gh-clip");
  const body = el("button", "gh-body"), jump = el("span", "gh-jump"), bob = el("span", "gh-bob"), boo = el("span", "gh-boo");
  const bub = el("div", "gh-say"), btx = el("p", "gh-txt"), skip = el("button", "gh-skip");
  body.type = skip.type = "button"; bob.innerHTML = SVG_GHOST; jump.append(bob); body.append(jump, boo); clip.append(body); pos.append(clip);
  bub.append(btx, skip); bub.setAttribute("role", "status"); boo.setAttribute("aria-hidden", "true");
  layer.append(veil, pos, bub); host.append(layer);
  const svg = bob.querySelector("svg"), look = svg.querySelector(".gh-look"), arm = svg.querySelector(".gh-arm-r");
  const reduced = () => !!B.reduced;
  let lite = life !== "full";
  function style() {
    layer.classList.toggle("lite", lite); layer.classList.toggle("still", reduced()); layer.classList.toggle("hw", halloween());
    try { if (reduced() || lite) svg.pauseAnimations(); else svg.unpauseAnimations(); } catch {}
  }
  style();

  /* ── where things are: the room's objects in the screen (the painting's box) ── */
  const spot = (id) => lv.json && lv.json.hotspots.find((h) => h.id === id);
  const W = () => host.clientWidth || 390, H = () => host.clientHeight || 844;
  function screen(h, fx = .5, fy = 0) { const p = lv.toScreen(h.x + h.w * fx, h.y + h.h * fy), r = host.getBoundingClientRect(); return { x: p.x - r.left, y: p.y - r.top }; }
  const clampX = (x) => Math.max(46, Math.min(W() - 46, x)), clampY = (y) => Math.max(150, Math.min(H() - 40, y));

  /* ── its moves: the point is its feet (the hem's middle); the body slides in its clip to peek ── */
  let at = { x: -200, y: -200 }, moving = null;
  function setAt(p) { at = p; pos.style.transform = `translate3d(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px, 0)`; }
  function lookAt(x, y) {   // the eyes (and a lean) toward a point; null: at you
    const dx = x == null ? 0 : x - at.x, dy = y == null ? 0 : y - (at.y - 50), d = Math.hypot(dx, dy) || 1;
    look.style.transform = x == null ? "" : `translate(${(dx / d * 3.2).toFixed(2)}px, ${(dy / d * 2.4).toFixed(2)}px)`;
    pos.style.setProperty("--lean", (x == null ? 0 : Math.max(-11, Math.min(11, dx / d * 11))).toFixed(1) + "deg");
  }
  function sink(p, ms = 600) { body.style.transition = `transform ${reduced() ? 1 : ms}ms var(--ease), opacity ${ms}ms var(--ease)`; body.style.setProperty("--sink", p); }   // 1: hidden under the clip's edge, 0: all out
  async function float(to, ms) {   // along a soft arc; reduced motion: out here, in there
    if (moving) moving.cancel();
    if (reduced() || !pos.animate) { pos.classList.add("fade"); await wait(260); setAt(to); pos.classList.remove("fade"); await wait(260); return; }
    const from = at, mid = { x: (from.x + to.x) / 2, y: Math.min(from.y, to.y) - 40 }, d = Math.hypot(to.x - from.x, to.y - from.y);
    ms = ms || Math.max(900, Math.min(1800, d * 3.2));
    pos.style.setProperty("--lean", (to.x > from.x ? 8 : -8) + "deg");
    moving = pos.animate([{ transform: `translate3d(${from.x}px, ${from.y}px, 0)` }, { transform: `translate3d(${mid.x}px, ${mid.y}px, 0)` }, { transform: `translate3d(${to.x}px, ${to.y}px, 0)` }],
      { duration: ms, easing: "cubic-bezier(.45,.05,.35,1)" });
    setAt(to); await moving.finished.catch(() => {}); moving = null;
  }
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  function wave() { if (reduced()) return; arm.classList.remove("wave"); void arm.getBoundingClientRect(); arm.classList.add("wave"); }

  /* ── the bubble: one at a time; over the ghost (under it if there is no room), kept on the screen ── */
  let bubT = 0, bubOn = false;
  function say(text, { ms = BUBBLE_MS, withSkip = false } = {}) {
    clearTimeout(bubT); btx.textContent = text; skip.hidden = !withSkip; bub.classList.remove("on", "below");
    const w = Math.min(232, W() - 32); bub.style.maxWidth = w + "px";
    requestAnimationFrame(() => {
      const bw = bub.offsetWidth, bh = bub.offsetHeight, top = at.y - 104 - bh, below = top < 64;
      const x = Math.max(16, Math.min(W() - 16 - bw, at.x - bw / 2));
      Object.assign(bub.style, { left: x + "px", top: (below ? at.y + 10 : top) + "px" }); bub.style.setProperty("--tx", (at.x - x).toFixed(0) + "px");
      bub.classList.toggle("below", below); bub.classList.add("on"); bubOn = true;
    });
    if (ms) bubT = setTimeout(hush, ms);
  }
  function hush() { clearTimeout(bubT); bub.classList.remove("on"); bubOn = false; }

  /* ── state: on/off, the tour, the tried objects ── */
  const enabled = () => B.store.get("astro.ghost") !== "off";
  const tourDone = () => !!B.store.get("astro.ghTour");
  const tried = new Set((B.store.get("astro.ghTried") || "").split(",").filter(Boolean));
  let mode = "off", step = -1, gen = 0, lastAct = performance.now(), lastPeek = -1e9, watchT = 0, lit = null, active = false;
  function light(id) { if (lit && lit !== id) glow(lit, false); lit = id; if (id) glow(id, true); }
  function show(on) { layer.classList.toggle("on", on); if (!on) { hush(); light(null); } }

  /* the tour: each step on its object; a tap anywhere (or on the ghost) is the next */
  const STEP_AT = { hi: "gift", tarot: "tarot", sphere: "sphere", gift: "gift", last: "gift" };
  function over(id) {   // above an object, its feet a little over the object's top
    const h = spot(id); if (!h) return { x: W() / 2, y: H() * .5 };
    const o = (lv.json.ghost && lv.json.ghost.perch && lv.json.ghost.perch[id]) || {};   // the room's own spot on the object (fx, fy of its box)
    const p = screen(h, o.fx != null ? o.fx : id === "gift" ? .45 : .5, o.fy != null ? o.fy : id === "tarot" ? .1 : 0);
    return { x: clampX(p.x), y: clampY(p.y + (id === "gift" ? 14 : 4)) };
  }
  async function tour() {
    const g = ++gen; mode = "tour"; step = 0; veil.classList.add("on"); layer.classList.add("touring");
    pos.classList.add("clipped"); sink(1, 1); setAt(over("gift")); lookAt(null); show(true);
    await wait(500); if (g !== gen) return;
    sink(.5, 900); await wait(1300); if (g !== gen) return;     // the eyes over the chest's lid
    sink(0, 700); await wait(650); if (g !== gen) return;
    wave(); play("breath"); say(T("gh_hi"), { ms: 0, withSkip: true });
    autoNext(g);
  }
  let autoT = 0;
  function autoNext(g) { clearTimeout(autoT); autoT = setTimeout(() => { if (g === gen && mode === "tour") next(); }, 9000); }
  async function next() {
    if (mode !== "tour" || moving) return; const g = gen; step++; hush(); B.haptic.tap && B.haptic.tap();
    if (step >= TOUR.length) return finish(true);
    const k = TOUR[step], id = STEP_AT[k];
    pos.classList.remove("clipped"); light(null);
    if (k !== "last") { await float(over(id)); if (g !== gen) return; const h = spot(id), c = h && screen(h, .5, .5); if (c) lookAt(c.x, c.y); light(id); }
    else { lookAt(null); wave(); }
    say(T("gh_" + k), { ms: 0, withSkip: k !== "last" }); autoNext(g);
  }
  async function finish(done) {
    const g = ++gen; clearTimeout(autoT); mode = "out"; hush(); light(null); veil.classList.remove("on"); layer.classList.remove("touring");
    if (done || step >= 0) B.store.set("astro.ghTour", "1");
    lastPeek = performance.now(); lastAct = performance.now();
    await float({ x: W() + 70, y: Math.max(160, at.y - 80) }, 1300); if (g !== gen) return;   // off, by the right edge
    show(false); mode = "idle"; if (done) onTourEnd();
  }
  veil.addEventListener("click", () => next());
  bub.addEventListener("click", () => { if (mode === "tour") next(); });   // a tap on its words goes on too (where a finger lands first)
  skip.addEventListener("click", (e) => { e.stopPropagation(); finish(false); });

  /* later: after 15 s untouched, a peek from behind an object or a screen edge; once a minute at most */
  /* the room's json may list its own (ghost.peeks: an object's id, "left"/"right", or a point in the painting's units:
     {x, y} its feet rising from behind that line, {side, y} in from that screen edge), so that a peek never covers
     another object; else the first room's list */
  const PEEKS = () => (lv.json && lv.json.ghost && lv.json.ghost.peeks) || ["gift", "sphere", "tarot", "coffee", "left", "right"];
  const artY = (y) => { const p = lv.toScreen(.5, y), r = host.getBoundingClientRect(); return p.y - r.top; };
  async function peek(pick) {
    const g = ++gen; mode = "peek"; lastPeek = performance.now();
    const list = PEEKS(), where = pick != null && list[pick] != null ? list[pick] : list[Math.floor(Math.random() * list.length)];
    const side = where === "left" || where === "right" ? where : where && where.side;
    if (side) {
      const y = where.y != null ? artY(where.y) : H() * (.42 + Math.random() * .2), L = side === "left";
      pos.classList.remove("clipped"); sink(0, 1); setAt({ x: L ? -60 : W() + 60, y }); lookAt(null); show(true);
      pos.style.setProperty("--lean", (L ? 16 : -16) + "deg");
      await float({ x: L ? 22 : W() - 22, y }, 900); if (g !== gen) return;
    } else {
      const p = typeof where === "object" ? (() => { const s = lv.toScreen(where.x, where.y), r = host.getBoundingClientRect(); return { x: clampX(s.x - r.left), y: s.y - r.top }; })() : over(where);
      pos.classList.add("clipped"); sink(1, 1); setAt(p); lookAt(null); show(true);
      await wait(80); sink(.5, 900); await wait(950); if (g !== gen) return;
    }
    pos.style.setProperty("--lean", "0deg");
    await wait(2600); if (g !== gen || mode !== "peek") return;
    hide(g);
  }
  async function hide(g) {
    if (pos.classList.contains("clipped")) { sink(1, 700); await wait(720); }
    else { const L = at.x < W() / 2; await float({ x: L ? -60 : W() + 60, y: at.y }, 800); }
    if (g !== gen) return; show(false); mode = "idle";
  }

  /* a tap on it: a jump, a soft boo, one bubble (a hint for an object not tried yet, or the day's omen) */
  body.addEventListener("click", (e) => {
    e.stopPropagation(); if (mode === "tour") return next();
    if (mode !== "peek" && mode !== "boo") return;
    const g = ++gen; mode = "boo"; lastAct = performance.now();
    B.haptic.tap && B.haptic.tap(); play("boo"); lookAt(null);
    jump.classList.remove("on"); boo.classList.remove("on"); void jump.offsetWidth; jump.classList.add("on"); boo.classList.add("on");
    if (pos.classList.contains("clipped")) sink(0, 380);
    else if (at.x < 40 || at.x > W() - 40) float({ x: at.x < W() / 2 ? 50 : W() - 50, y: at.y }, 500);
    const m = message(); setTimeout(() => { if (g !== gen) return; say(m.text); light(m.id || null); }, reduced() ? 0 : 420);
    setTimeout(() => { if (g === gen) { light(null); hide(g); } }, BUBBLE_MS + 500);
  });
  function message() {
    const stations = lv.json ? lv.json.hotspots.filter((h) => h.station).map((h) => h.station) : [];
    const todo = stations.filter((s) => !tried.has(s)), E = B.S && B.S.energy;
    const omen = E && (E.quote && E.quote.length <= 110 && Math.random() < .5 ? T("gh_omen", { q: `“${E.quote}”` })
      : E.lucky_numbers && E.lucky_numbers.length ? T("gh_lucky", { n: E.lucky_numbers[0] }) : null);
    if (todo.length && (!omen || Math.random() < .6)) { const s = todo[Math.floor(Math.random() * todo.length)], h = lv.json.hotspots.find((x) => x.station === s); return { text: T("gh_h_" + s), id: h && h.id }; }
    return { text: omen || T("gh_h_all") };
  }

  /* the watch: the room untouched for 15 s, a peek (not while anything else is over the room) */
  function onAct() { lastAct = performance.now(); }
  host.addEventListener("pointerdown", onAct, true);
  function watch() {
    clearInterval(watchT); watchT = setInterval(() => {
      if (!active || mode !== "idle" || document.hidden || !enabled() || !canShow()) return;
      const now = performance.now(); if (now - lastAct > IDLE_MS && now - lastPeek > PEEK_GAP) peek();
    }, 1000);
  }

  function setTexts() { body.setAttribute("aria-label", T("gh_name")); skip.textContent = T("gh_skip"); boo.textContent = T("gh_boo"); }
  setTexts();

  return {
    el: layer, setTexts,
    get mode() { return mode; }, get step() { return step; },
    /* the room is shown: the tour on the first visit (once nothing else is over the room), the watch after it */
    start() {
      active = true; lastAct = performance.now(); style(); if (!enabled()) return;
      if (!tourDone() && mode !== "tour") {
        const g = gen; const go = () => { if (g !== gen || !active || mode === "tour") return; if (canShow() && lv.json) tour(); else setTimeout(go, 800); };
        setTimeout(go, 1400);
      } else if (mode === "off") mode = "idle";
      watch();
    },
    stop() { active = false; gen++; clearTimeout(autoT); clearInterval(watchT); if (moving) moving.cancel(); moving = null; veil.classList.remove("on"); layer.classList.remove("touring"); show(false); mode = "off"; },
    tried(station) { if (!station || tried.has(station)) return; tried.add(station); B.store.set("astro.ghTried", [...tried].join(",")); },
    setEnabled(on) { if (on) { if (active) { mode = "off"; this.start(); } } else { const a = active; this.stop(); active = a; } },
    setLife(level) { lite = level !== "full"; style(); },
    peek(i) { if (mode === "idle" || mode === "off") peek(i); },   // scripts and tests: i = a place in the room's list (nothing returned: no one waits for the peek to end)
    get peeks() { return PEEKS(); },
    get box() {   // what is seen of it (a peek: the part over its clip's edge)
      const b = body.getBoundingClientRect(); if (!pos.classList.contains("clipped")) return { x0: b.left, y0: b.top, x1: b.right, y1: b.bottom };
      const c = clip.getBoundingClientRect(); return { x0: Math.max(b.left, c.left), y0: Math.max(b.top, c.top), x1: Math.min(b.right, c.right), y1: Math.min(b.bottom, c.bottom) };
    },
    next() { next(); },
    dispose() { this.stop(); host.removeEventListener("pointerdown", onAct, true); layer.remove(); },
  };
}

/* The guide (Room v2): Medea's raven, who lives in the room (only the room: it is part of room2.js's view, so it is never
   inside a station). Six painted sprites (static/chamber/guide/, scripts/raven_assets.py: perched, head tilt, wings half
   open, two flight poses, leaning forward) moved by CSS transforms and the Web Animations API only: no video, no canvas,
   no rAF; the few timers it uses (a fidget now and then, the bubble, the idle watch) are all cleared by stop(). It perches
   with a slow breath, tilts its head, flutters its wings (the half-open pose), flies between its spots (the two flight
   poses alternate along a gentle arc, facing the way it goes) and points at what it talks about (leaning forward, beak
   toward it). ~85 px wide perched. Reduced motion: no fidgets, no flapping, fades only; LITE: the half-size sprites, no
   drop shadow.
   (The code and the key names keep the old "ghost" word: the room's json, the profile switch astro.ghost, the tests.)
   - the first visit (until the tour is done or skipped): it peeks from behind the chest, flutters hello, then flies to the
     tarot table, the crystal ball and the chest, a small speech bubble at each (the object glows softly); a tap
     anywhere: the next; the last: "Touch anything that glows. I'll be around."
   - later: after ~15 s untouched it peeks from behind an object or a screen edge, looks at you, hides (once a minute
     at most)
   - a tap on it: a little hop and a "caw" (the effects switch rules it), one bubble: a hint for an object not
     tried yet, or the day's tiny omen (the daily energy the app already loaded: its lucky number or its quote); one
     bubble at a time, gone after 5 s
   - Halloween (Oct 25 - Nov 1, the person's own date): a tiny glowing jack-o'-lantern sits by its feet
   - the profile's switch (astro.ghost) turns it off; the tour's end and the tried objects are kept in
     localStorage (B.store: try/catch inside). */

/* The sprites' shared canvas (static/chamber/guide/raven.json, made by scripts/raven_assets.py; tests/test_chamber_room.py
   keeps this and the css equal to it): its feet anchor (a fraction of the canvas) and each pose's own box
   [x0, y0, x1, y1] in it. Every pose faces right; a mirror turns it. */
const SPR = { ax: .5287, ay: .9008, poses: {
  perched: [.1451, .1172, .7979, .9023], tilt: [.3575, .0938, .8912, .9023], half: [.0155, .0547, .842, .9023],
  up: [.1373, .0234, .8964, .9141], down: [.1088, .2109, .9845, .9766], lean: [.1218, .3086, .9378, .9023] } };
const POSES = Object.keys(SPR.poses);
const PUMP = `<svg class="gh-pump" viewBox="0 0 20 18" aria-hidden="true"><path class="gh-pst" d="M10 3.6c0-1.6.5-2.6 1.6-3.1"/><ellipse cx="10" cy="11" rx="8.6" ry="6.8"/><ellipse class="gh-pseg" cx="10" cy="11" rx="3.8" ry="6.8"/><path class="gh-pface" d="M5 9.6l2-2.2 1.8 2.2zM11.2 9.6l2-2.2 1.8 2.2zM4.8 12.6q5.2 3.4 10.4 0l-1.8.6-1 1.1-1.3-.9-1.3.9-1.3-.9-1.3.9-1-1.1z"/></svg>`;
const TOUR = ["hi", "tarot", "sphere", "gift", "last"];
const IDLE_MS = 15000, PEEK_GAP = 60000, BUBBLE_MS = 5000;

export function halloween(d = new Date()) { const m = d.getMonth(), day = d.getDate(); return (m === 9 && day >= 25) || (m === 10 && day <= 1); }

export function createGhost({ host, B, T, V = "", lv, sound, glow, canShow = () => true, life = "full", onTourEnd = () => {} }) {
  const el = B.el, play = (n, o) => sound && sound.play(n, o);
  const layer = el("div", "gh-layer"), veil = el("div", "gh-tour"), pos = el("div", "gh"), clip = el("div", "gh-clip"), slide = el("div", "gh-slide");
  const body = el("button", "gh-body"), jump = el("span", "gh-jump"), bob = el("span", "gh-bob"), flip = el("span", "gh-flip"), can = el("span", "gh-can"), boo = el("span", "gh-boo");
  const bub = el("div", "gh-say"), btx = el("p", "gh-txt"), skip = el("button", "gh-skip");
  body.type = skip.type = "button"; boo.setAttribute("aria-hidden", "true");
  const imgs = {};
  for (const p of POSES) { const i = el("img", "gh-i"); i.alt = ""; i.draggable = false; i.decoding = "async"; i.dataset.p = p; imgs[p] = i; can.append(i); }
  can.insertAdjacentHTML("beforeend", PUMP);
  flip.append(can, body); bob.append(flip); jump.append(bob); slide.append(jump, boo); clip.append(slide); pos.append(clip);
  bub.append(btx, skip); bub.setAttribute("role", "status");
  layer.append(veil, pos, bub); host.append(layer);
  const reduced = () => !!B.reduced;
  let lite = life !== "full";
  function style() { layer.classList.toggle("lite", lite); layer.classList.toggle("still", reduced()); layer.classList.toggle("hw", halloween()); }
  style();

  /* ── the sprites: loaded when the guide is first wanted (not at boot), the half-size set for LITE ── */
  let sprites = null, spriteLite = null;
  const src = (p) => new URL(`./guide/raven-${p}${lite ? "-lite" : ""}.webp?v=${V}`, import.meta.url).href;
  function loadSprites() {
    if (sprites && spriteLite === lite) return sprites;
    spriteLite = lite;
    return sprites = Promise.all(POSES.map((p) => new Promise((ok) => { const i = imgs[p]; i.onload = i.onerror = () => ok(); i.src = src(p); })));
  }
  let pose = "perched", base = "perched", fx = 0;   // the pose shown, the pose it returns to, a token for the timed ones
  function setPose(p) { if (p === pose) return; imgs[pose].classList.remove("on"); pose = p; imgs[p].classList.add("on"); }
  setPose("tilt"); setPose("perched");
  let facing = 1;
  function face(dir) { flip.style.setProperty("--dir", dir < 0 ? -1 : 1); facing = dir < 0 ? -1 : 1; trim(); }
  const flap = (on) => bob.classList.toggle("fly", on);

  /* ── where things are: the room's objects in the screen (the painting's box) ── */
  const spot = (id) => lv.json && lv.json.hotspots.find((h) => h.id === id);
  const W = () => host.clientWidth || 390, H = () => host.clientHeight || 844;
  function screen(h, fx = .5, fy = 0) { const p = lv.toScreen(h.x + h.w * fx, h.y + h.h * fy), r = host.getBoundingClientRect(); return { x: p.x - r.left, y: p.y - r.top }; }
  /* its size follows the painting's: about the painted raven's own width, so that "a raven's width apart" is a matter of
     the scene's own scale on any phone (css var --cw, the sprites' canvas width) */
  function fit() { const a = lv.toScreen(1, 0).x - lv.toScreen(0, 0).x; if (a > 0) layer.style.setProperty("--cw", Math.max(96, Math.min(132, a * .26)).toFixed(1) + "px"); }
  /* its tap box (the perched raven's own box, turned with it) never takes a tap meant for an object: where it would lie over
     an object's tap box, the box is cut off above the object's top edge (a clip-path clips the taps too) */
  function trim() {
    const p = SPR.poses.perched, cw = can.offsetWidth, chh = can.offsetHeight, top = at.y - SPR.ay * chh + p[1] * chh, bottom = at.y - SPR.ay * chh + p[3] * chh;
    const x0 = at.x + (facing > 0 ? p[0] - SPR.ax : SPR.ax - p[2]) * cw, x1 = x0 + (p[2] - p[0]) * cw; let cut = 0;
    for (const h of lv.json ? lv.json.hotspots : []) {
      if (!h.station) continue; const a = screen(h, 0, 0), b = screen(h, 1, 1);
      if (a.x < x1 && b.x > x0 && a.y < bottom && b.y > top) cut = Math.max(cut, bottom - Math.max(a.y, top));
    }
    body.style.clipPath = cut > 0 ? `inset(0 0 ${Math.min(cut, bottom - top).toFixed(1)}px 0)` : "";
  }
  const clampX = (x) => Math.max(52, Math.min(W() - 52, x)), clampY = (y) => Math.max(150, Math.min(H() - 40, y));

  /* ── its moves: the point is its feet; the body slides in its clip to peek ── */
  let at = { x: -200, y: -200 }, moving = null;
  function setAt(p) { at = p; trim(); pos.style.transform = `translate3d(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px, 0)`; }
  function aim(x) {   // turns toward a point and leans forward to it (the pointing pose); null: at you (the head tilt)
    if (x == null) { base = "tilt"; setPose("tilt"); return; }
    face(x >= at.x ? 1 : -1); base = "lean"; setPose("lean");
  }
  function settle() { base = "perched"; fx++; setPose("perched"); }
  function sink(p, ms = 600) { slide.style.transition = `transform ${reduced() ? 1 : ms}ms var(--ease), opacity ${ms}ms var(--ease)`; slide.style.setProperty("--sink", p); }   // 1: hidden under the clip's edge, 0: all out
  async function float(to, ms) {   // along a gentle arc, the flight poses alternating, facing the way it goes; reduced motion: out here, in there
    if (moving) moving.cancel();
    if (reduced() || !pos.animate) { pos.classList.add("fade"); await wait(260); setAt(to); pos.classList.remove("fade"); await wait(260); return; }
    const from = at, dx = to.x - from.x, d = Math.hypot(dx, to.y - from.y), rise = Math.min(46, 14 + d * .12);
    ms = ms || Math.max(1000, Math.min(2000, d * 3.4));
    face(dx >= 0 ? 1 : -1); fx++; flap(true); bob.style.setProperty("--lean", (dx >= 0 ? -5 : 5) + "deg");
    const at1 = { x: from.x + dx * .3, y: from.y + (to.y - from.y) * .2 - rise }, at2 = { x: from.x + dx * .68, y: from.y + (to.y - from.y) * .75 - rise * .55 };
    const f = (p) => ({ transform: `translate3d(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px, 0)` });
    const m = moving = pos.animate([f(from), f(at1), f(at2), f(to)], { duration: ms, easing: "cubic-bezier(.4,.05,.35,1)" });
    setAt(to); await m.finished.catch(() => {});
    if (moving !== m) return;   // another move took over
    moving = null; flap(false); bob.style.setProperty("--lean", "0deg");
    if (!reduced()) { setPose("half"); await wait(240); if (moving) return; setPose(base); }   // landing: the wings flare, then fold
  }
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  /* ── the fidgets: while it sits, now and then a head tilt or a flutter of the wings (one timer, cleared by stop) ── */
  async function flutter(n = 2) {
    if (reduced()) return; const t = ++fx;
    for (let i = 0; i < n; i++) { setPose("half"); await wait(280); if (t !== fx) return; setPose(base); await wait(150); if (t !== fx) return; }
  }
  async function tiltHead(ms = 1500) { if (reduced()) return; const t = ++fx; setPose("tilt"); await wait(ms); if (t === fx) setPose(base); }
  let fidT = 0, shown = false;
  function fidget() {
    clearTimeout(fidT); if (!shown || reduced()) return;
    fidT = setTimeout(() => {
      if (shown && !moving && !bubOn && base === "perched" && !pos.classList.contains("clipped")) { if (Math.random() < .55) tiltHead(); else flutter(); }
      fidget();
    }, 2400 + Math.random() * 3200);
  }

  /* ── the bubble: one at a time; over the raven (under it if there is no room), kept on the screen ── */
  let bubT = 0, bubOn = false;
  function say(text, { ms = BUBBLE_MS, withSkip = false } = {}) {
    clearTimeout(bubT); btx.textContent = text; skip.hidden = !withSkip; bub.classList.remove("on", "below");
    const w = Math.min(232, W() - 32); bub.style.maxWidth = w + "px";
    requestAnimationFrame(() => {
      const bw = bub.offsetWidth, bh = bub.offsetHeight, top = at.y - 86 - bh, below = top < 64;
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
  function show(on) { shown = on; if (on) { fit(); trim(); } layer.classList.toggle("on", on); if (!on) { hush(); light(null); clearTimeout(fidT); fx++; flap(false); } else fidget(); }

  /* the tour: each step on its object; a tap anywhere (or on the raven) is the next */
  const STEP_AT = { hi: "gift", tarot: "tarot", sphere: "sphere", gift: "gift", last: "gift" };
  function over(id) {   // above an object, its feet a little over the object's top
    const h = spot(id); if (!h) return { x: W() / 2, y: H() * .5 };
    const o = (lv.json.ghost && lv.json.ghost.perch && lv.json.ghost.perch[id]) || {};   // the room's own spot on the object (fx, fy of its box)
    const p = screen(h, o.fx != null ? o.fx : id === "gift" ? .45 : .5, o.fy != null ? o.fy : id === "tarot" ? .1 : 0);
    return { x: clampX(p.x), y: clampY(p.y + (id === "gift" ? 14 : 4)) };
  }
  async function tour() {
    const g = ++gen; mode = "tour"; step = 0; await loadSprites(); if (g !== gen) return;
    veil.classList.add("on"); layer.classList.add("touring");
    pos.classList.add("clipped"); sink(1, 1); setAt(over("gift")); face(-1); settle(); setPose("tilt"); show(true);
    await wait(500); if (g !== gen) return;
    sink(.5, 900); await wait(1300); if (g !== gen) return;     // the head over the chest's lid
    sink(0, 700); await wait(650); if (g !== gen) return;
    setPose("perched"); flutter(3); play("breath"); say(T("gh_hi"), { ms: 0, withSkip: true });
    autoNext(g);
  }
  let autoT = 0;
  function autoNext(g) { clearTimeout(autoT); autoT = setTimeout(() => { if (g === gen && mode === "tour") next(); }, 9000); }
  async function next() {
    if (mode !== "tour" || moving) return; const g = gen; step++; hush(); B.haptic.tap && B.haptic.tap();
    if (step >= TOUR.length) return finish(true);
    const k = TOUR[step], id = STEP_AT[k];
    pos.classList.remove("clipped"); light(null); settle();
    if (k !== "last") { await float(over(id)); if (g !== gen) return; const h = spot(id), c = h && screen(h, .5, .5); if (c) aim(c.x); light(id); }
    else { aim(null); flutter(2); }
    say(T("gh_" + k), { ms: 0, withSkip: k !== "last" }); autoNext(g);
  }
  async function finish(done) {
    const g = ++gen; clearTimeout(autoT); mode = "out"; hush(); light(null); veil.classList.remove("on"); layer.classList.remove("touring");
    if (done || step >= 0) B.store.set("astro.ghTour", "1");
    lastPeek = performance.now(); lastAct = performance.now(); settle();
    await float({ x: W() + 80, y: Math.max(160, at.y - 80) }, 1400); if (g !== gen) return;   // off, by the right edge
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
  /* which way to face at a peek: toward the room's middle, unless its body would then lie over another object (its own is
     the one it rises from behind): then the other way */
  function faceFor(p, own) {
    const b = SPR.poses.tilt, cw = can.offsetWidth, chh = can.offsetHeight, top = p.y - SPR.ay * chh + b[1] * chh, bottom = p.y;
    const pref = p.x < W() / 2 ? 1 : -1, hots = (lv.json ? lv.json.hotspots : []).filter((h) => h.id !== own);
    const hits = (dir) => {
      const x0 = p.x + (dir > 0 ? b[0] - SPR.ax : SPR.ax - b[2]) * cw, x1 = x0 + (b[2] - b[0]) * cw;
      return hots.some((h) => { const a = screen(h, 0, 0), c = screen(h, 1, 1); return a.x < x1 && c.x > x0 && a.y < bottom && c.y > top; });
    };
    return hits(pref) && !hits(-pref) ? -pref : pref;
  }
  async function peek(pick) {
    const g = ++gen; mode = "peek"; lastPeek = performance.now(); await loadSprites(); if (g !== gen) return;
    const list = PEEKS(), where = pick != null && list[pick] != null ? list[pick] : list[Math.floor(Math.random() * list.length)];
    const side = where === "left" || where === "right" ? where : where && where.side;
    settle();
    if (side) {
      const y = where.y != null ? artY(where.y) : H() * (.42 + Math.random() * .2), L = side === "left";
      pos.classList.remove("clipped"); sink(0, 1); face(L ? 1 : -1); setAt({ x: L ? -80 : W() + 80, y }); show(true);
      await float({ x: L ? 36 : W() - 36, y }, 1000); if (g !== gen) return;
      aim(null); face(L ? 1 : -1);
    } else {
      const p = typeof where === "object" ? (() => { const s = lv.toScreen(where.x, where.y), r = host.getBoundingClientRect(); return { x: clampX(s.x - r.left), y: s.y - r.top }; })() : over(where);
      pos.classList.add("clipped"); sink(1, 1); setAt(p); fit(); face(faceFor(p, typeof where === "string" ? where : null)); show(true);
      await wait(80); sink(.5, 900); await wait(950); if (g !== gen) return;
      aim(null);
    }
    await wait(2600); if (g !== gen || mode !== "peek") return;
    hide(g);
  }
  async function hide(g) {
    settle();
    if (pos.classList.contains("clipped")) { sink(1, 700); await wait(720); }
    else { const L = at.x < W() / 2; await float({ x: L ? -80 : W() + 80, y: at.y }, 900); }
    if (g !== gen) return; show(false); mode = "idle";
  }

  /* a tap on it: a hop, a caw, one bubble (a hint for an object not tried yet, or the day's omen) */
  body.addEventListener("click", (e) => {
    e.stopPropagation(); if (mode === "tour") return next();
    if (mode !== "peek" && mode !== "boo") return;
    const g = ++gen; mode = "boo"; lastAct = performance.now();
    B.haptic.tap && B.haptic.tap(); play("raven", { gain: .45, pan: .5 }); aim(null);
    jump.classList.remove("on"); boo.classList.remove("on"); void jump.offsetWidth; jump.classList.add("on"); boo.classList.add("on");
    if (pos.classList.contains("clipped")) sink(0, 380);
    else if (at.x < 60 || at.x > W() - 60) float({ x: at.x < W() / 2 ? 60 : W() - 60, y: at.y }, 500);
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
      loadSprites();
      if (!tourDone() && mode !== "tour") {
        const g = gen; const go = () => { if (g !== gen || !active || mode === "tour") return; if (canShow() && lv.json) tour(); else setTimeout(go, 800); };
        setTimeout(go, 1400);
      } else if (mode === "off") mode = "idle";
      watch();
    },
    stop() { active = false; gen++; fx++; clearTimeout(autoT); clearTimeout(bubT); clearTimeout(fidT); clearInterval(watchT); if (moving) moving.cancel(); moving = null; flap(false); veil.classList.remove("on"); layer.classList.remove("touring"); show(false); mode = "off"; },
    tried(station) { if (!station || tried.has(station)) return; tried.add(station); B.store.set("astro.ghTried", [...tried].join(",")); },
    setEnabled(on) { if (on) { if (active) { mode = "off"; this.start(); } } else { const a = active; this.stop(); active = a; } },
    setLife(level) { const was = lite; lite = level !== "full"; style(); if (was !== lite && sprites) loadSprites(); },
    peek(i) { if (mode === "idle" || mode === "off") peek(i); },   // scripts and tests: i = a place in the room's list (nothing returned: no one waits for the peek to end)
    get peeks() { return PEEKS(); },
    get pose() { return pose; },
    get unit() { return can.getBoundingClientRect().width * (SPR.poses.perched[2] - SPR.poses.perched[0]); },   // the perched raven's width in px: the measure for "a raven's width apart"
    get box() {   // what is seen of it: the shown pose's own box (a peek: the part over its clip's edge)
      const r = can.getBoundingClientRect(), b = SPR.poses[pose], m = (x) => facing < 0 ? 2 * SPR.ax - x : x;
      const xa = m(b[0]), xb = m(b[2]), x0 = r.left + Math.min(xa, xb) * r.width, x1 = r.left + Math.max(xa, xb) * r.width, y0 = r.top + b[1] * r.height, y1 = r.top + b[3] * r.height;
      if (!pos.classList.contains("clipped")) return { x0, y0, x1, y1 };
      const c = clip.getBoundingClientRect(); return { x0: Math.max(x0, c.left), y0: Math.max(y0, c.top), x1: Math.min(x1, c.right), y1: Math.min(y1, c.bottom) };
    },
    next() { next(); },
    dispose() { this.stop(); host.removeEventListener("pointerdown", onAct, true); layer.remove(); },
  };
}

/* The tour (Room v2): a small pointing hand (the finger guide) that walks from station to station in the room only (part of
   room2.js's view, never inside a station). Inline SVG and CSS, no image, no video, no canvas, no rAF loop; its hand and its
   whisper bubble sit beside an object, never over its middle (the key area), inside the safe area of the phone.
   - the first visit (until the tour is done or ended): the finger walks round the room, clockwise from the star dome, and stops
     at EVERY station (STEPS, then any station of the room's hotspots not listed there), taps gently and the bubble whispers
     that object's line (tour_<id>); every point comes from the room's own hotspots (lv.json), so it holds at any viewport;
     the tour's end is kept in localStorage
     (B.store, key astro.ghTour: the key keeps its old name, so nobody sees the tour twice). The menu can replay it.
   - any tap on the screen ends it at once; a tap on a station opens that station (openAt).
   - the idle nudge: ~25 s without a touch in the room, the finger visits ONE station not opened yet, then fades; at most
     3 nudges per session; never over a station, a sheet, or while the app is hidden.
   Reduced motion and LITE: the finger does not travel or pulse, it only fades out and in at the next object. Every timer is
   cleared on stop() and while the app is hidden. */

/* clockwise round the room from the dome at the top, then spiralling in to the ball in the middle */
const STEPS = ["horo", "num", "dream", "coffee", "gift", "advisor", "chart", "tarot", "moon", "aura", "sphere"];
const ORDER = ["tarot", "sphere", "gift", "coffee", "moon", "dream", "aura", "horo", "num", "chart", "advisor"];   // the friendly order of the nudges too
const HAND_W = 40, HAND_H = 56, GAP = 6, SAFE_TOP = 72, SAFE_BOT = 24, SIDE = 16;
const AUTO_MS = 3800, TRAVEL_MS = 1100, IDLE_MS = 25000, NUDGE_MS = 4600, MAX_NUDGES = 3;
const HAND = '<svg viewBox="0 0 44 60" aria-hidden="true"><path d="M18 5a4 4 0 0 1 8 0v22h1.5a4 4 0 0 1 4-2 4 4 0 0 1 4 2 4 4 0 0 1 4-1.2 4 4 0 0 1 4 4V43c0 9-6 16-15 16h-6c-6 0-10-3.6-13-8.6L6.2 41a3.6 3.6 0 0 1 5.8-4.2l6 5.2z"/><path d="M26 28v10M31.5 27.5v9.5M36 29v8" fill="none" stroke-width="1" opacity=".55"/></svg>';

export function createTour({ host, B, T, lv, sound, glow, openAt = () => {}, canShow = () => true, life = "full", onTourEnd = () => {} }) {
  const el = B.el, play = (n, o) => sound && sound.play(n, o);
  const layer = el("div", "tr-layer"), veil = el("div", "tr-veil"), hand = el("div", "tr-hand"), pose = el("div", "tr-pose");
  const bub = el("div", "tr-say"), btx = el("p", "tr-txt");
  bub.setAttribute("role", "status"); hand.setAttribute("aria-hidden", "true");
  pose.innerHTML = HAND; hand.append(pose); bub.append(btx); layer.append(veil, hand, bub); host.append(layer);
  let level = life;
  const soft = () => B.reduced || level !== "full";   // fade only, no travel and no pulse
  const syncSoft = () => layer.classList.toggle("soft", soft());
  syncSoft();

  const W = () => host.clientWidth || 390, H = () => host.clientHeight || 844;
  const spot = (s) => lv.json && lv.json.hotspots.find((h) => h.station === s || h.id === s);
  const box = (h) => { const a = lv.toScreen(h.x, h.y), b = lv.toScreen(h.x + h.w, h.y + h.h), r = host.getBoundingClientRect();
    return { l: a.x - r.left, t: a.y - r.top, r: b.x - r.left, b: b.y - r.top }; };
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

  /* the fingertip touches the station's own visual anchor (a point of its hit box, fractions of it; the middle when none); the
     hand comes from below (pointing up) or from above (pointing down), whichever keeps the hand and the bubble farther from the
     OTHER stations' middles (their middle half), inside the safe area */
  const ANCHOR = { tarot: [0.38, 0.12], gift: [0.58, 0.46] };   // tarot: the cards on the round table; gift: the lock on the chest front
  const keyOf = (q) => { const w = q.r - q.l, hh = q.b - q.t; return { l: q.l + w / 4, t: q.t + hh / 4, r: q.r - w / 4, b: q.b - hh / 4 }; };
  const cover = (a, k) => a.l < k.r && k.l < a.r && a.t < k.b && k.t < a.b;
  function place(s, text) {
    const h = spot(s); if (!h) return null;
    const q = box(h), an = ANCHOR[s] || [0.5, 0.5];
    const ax = q.l + (q.r - q.l) * an[0], ay = q.t + (q.b - q.t) * an[1], fx = clamp(ax, SIDE + HAND_W / 2, W() - SIDE - HAND_W / 2);
    btx.textContent = text; bub.style.maxWidth = Math.min(232, W() - 2 * SIDE) + "px";
    // measured at the left edge: an absolute box shrinks to fit what is left of the room at its last left (the previous stop's)
    const was = bub.style.left; bub.style.left = "0px";
    const bw = bub.offsetWidth, bh = bub.offsetHeight; bub.style.left = was;
    const bx = clamp(fx - bw / 2, SIDE, W() - SIDE - bw);
    const others = lv.json.hotspots.filter((o) => o.station && o.station !== s).map((o) => keyOf(box(o)));
    const side = (below) => {   // the hand and the bubble for one side, scored: lower is better
      const hy = below ? ay : ay - HAND_H, by = below ? hy + HAND_H + 8 : hy - 8 - bh;
      const hr = { l: fx - HAND_W / 2, t: hy, r: fx + HAND_W / 2, b: hy + HAND_H }, br = { l: bx, t: by, r: bx + bw, b: by + bh };
      const out = Math.max(0, lv.safeTop() + SAFE_TOP - Math.min(hr.t, br.t)) + Math.max(0, Math.max(hr.b, br.b) - (H() - SAFE_BOT));
      const hits = others.reduce((n, k) => n + (cover(hr, k) ? 3 : 0) + (cover(br, k) ? 1 : 0), 0);
      return { hy, by, score: out * 10 + hits };
    };
    const dn = side(true), up = side(false), below = dn.score <= up.score, c = below ? dn : up;
    return { h, fx, hy: c.hy, by: c.by, bx, bw, bh, below };
  }
  let g = 0, timers = [], mode = "off", step = -1, lit = null, active = false, nudges = 0, pending = null;
  const later = (fn, ms) => { const t = setTimeout(() => { timers = timers.filter((x) => x !== t); fn(); }, ms); timers.push(t); return t; };
  const clearAll = () => { timers.forEach(clearTimeout); timers = []; };
  const light = (s) => { const h = s && spot(s); if (lit && lit !== s) { const o = spot(lit); o && glow(o.id, false); } lit = s || null; if (h) glow(h.id, true); };
  const tourDone = () => !!B.store.get("astro.ghTour");
  const opened = () => { try { return JSON.parse(B.store.get("astro.fgOpened") || "[]"); } catch { return []; } };
  const hush = () => bub.classList.remove("on");

  /* the finger goes to the station (travelling, or fading out and in), taps, then the bubble whispers */
  function visit(s, then) {
    const gg = g, text = T("tour_" + s), p = place(s, text); if (!p) return then && then();
    hush(); hand.classList.remove("tap");
    const arrive = () => {
      if (gg !== g) return;
      pose.classList.toggle("up", !p.below);
      hand.style.transform = `translate3d(${(p.fx - HAND_W / 2).toFixed(1)}px, ${p.hy.toFixed(1)}px, 0)`;
      layer.classList.add("lit"); light(s);
      later(() => {
        if (gg !== g) return;
        Object.assign(bub.style, { left: p.bx + "px", top: p.by + "px" }); bub.style.setProperty("--tx", clamp(p.fx - p.bx, 14, p.bw - 14).toFixed(0) + "px");
        bub.classList.toggle("below", p.below); bub.classList.add("on"); hand.classList.add("tap"); play("breath");
        if (then) later(then, AUTO_MS);
      }, soft() ? 380 : TRAVEL_MS);
    };
    if (soft() && layer.classList.contains("lit")) { layer.classList.remove("lit"); later(arrive, 380); } else arrive();
  }

  /* the tour's stops: STEPS in their order, then any station the room has that STEPS forgot, so none is ever skipped */
  let plan = [];
  const stops = () => { const all = lv.json ? lv.json.hotspots.filter((h) => h.station).map((h) => h.station) : [];
    return [...STEPS.filter((s) => all.includes(s)), ...all.filter((s, i) => !STEPS.includes(s) && all.indexOf(s) === i)]; };
  function begin() {
    ++g; clearAll(); mode = "tour"; step = 0; layer.classList.add("on", "touring"); hand.style.transition = "none";
    plan = stops(); const s0 = plan[0]; if (!s0) return finish(true);
    // the first stop is placed where it starts, so the finger never flies in from a corner
    const p = place(s0, T("tour_" + s0)); if (p) hand.style.transform = `translate3d(${(p.fx - HAND_W / 2).toFixed(1)}px, ${p.hy.toFixed(1)}px, 0)`;
    void hand.offsetWidth; hand.style.transition = "";
    go();
  }
  function go() {
    while (step < plan.length && !spot(plan[step])) step++;
    if (step >= plan.length) return finish(true);
    visit(plan[step], () => { step++; if (mode === "tour") go(); });
  }
  function finish(done) {
    ++g; clearAll(); const was = mode; mode = "out"; hush(); light(null); hand.classList.remove("tap"); layer.classList.remove("lit", "touring");
    if (was === "tour") B.store.set("astro.ghTour", "1");
    later(() => { layer.classList.remove("on"); mode = active ? "idle" : "off"; if (done && was === "tour") onTourEnd(); arm(); }, soft() ? 0 : 500);
  }
  veil.addEventListener("click", (e) => { if (mode !== "tour") return; finish(false); openAt(e.clientX, e.clientY); });

  /* the idle nudge: one station not opened yet, then it fades */
  let idleT = 0;
  const arm = () => {
    clearTimeout(idleT); idleT = 0;
    if (!active || document.hidden || mode !== "idle" || !tourDone() || nudges >= MAX_NUDGES) return;
    idleT = setTimeout(nudge, IDLE_MS);
  };
  function nudge() {
    idleT = 0; if (!active || document.hidden || mode !== "idle") return;
    if (!canShow()) return arm();
    const seen = opened(), s = ORDER.find((k) => spot(k) && !seen.includes(k)); if (!s) return;
    nudges++; mode = "nudge"; ++g; layer.classList.add("on");
    hand.style.transition = "none"; const p = place(s, T("tour_" + s)); if (p) hand.style.transform = `translate3d(${(p.fx - HAND_W / 2).toFixed(1)}px, ${p.hy.toFixed(1)}px, 0)`;
    void hand.offsetWidth; hand.style.transition = "";
    visit(s, null);
    later(endNudge, NUDGE_MS + (soft() ? 380 : TRAVEL_MS));
  }
  function endNudge() {
    if (mode !== "nudge") return; ++g; clearAll(); hush(); light(null); hand.classList.remove("tap"); layer.classList.remove("lit");
    later(() => { layer.classList.remove("on"); if (mode === "nudge") mode = "idle"; arm(); }, 500);
  }
  /* any touch in the room: a running nudge ends, the idle count starts again */
  host.addEventListener("pointerdown", () => { if (mode === "nudge") endNudge(); else arm(); }, { capture: true, passive: true });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) return active && !tourDone() && mode === "idle" ? launch(false) : arm();
    clearTimeout(idleT); idleT = 0;
    if (mode === "nudge" || mode === "tour" || mode === "wait") { ++g; clearAll(); hush(); light(null); hand.classList.remove("tap"); layer.classList.remove("on", "lit", "touring"); mode = "idle"; }   // an unfinished tour comes again when the app is back
  });

  function stop() {
    active = false; ++g; clearAll(); clearTimeout(idleT); idleT = 0; hush(); light(null); hand.classList.remove("tap");
    layer.classList.remove("on", "lit", "touring"); mode = "off";
  }
  /* the room is shown: the tour on the first visit (or a replay), once nothing else is over the room */
  function launch(force) {
    active = true; if (!force && tourDone()) { if (mode === "off") mode = "idle"; return arm(); }
    if (mode === "tour") return;
    mode = "wait"; const gg = ++g;
    const tryGo = () => { if (gg !== g || !active) return; if (canShow() && lv.json) begin(); else later(tryGo, 800); };
    later(tryGo, force ? 300 : 1400);
  }

  return {
    el: layer, setTexts() {   // a bubble on screen speaks the new language at once, in its place
      if (!lit || !bub.classList.contains("on")) return; const p = place(lit, T("tour_" + lit)); if (!p) return;
      Object.assign(bub.style, { left: p.bx + "px", top: p.by + "px" }); bub.style.setProperty("--tx", clamp(p.fx - p.bx, 14, p.bw - 14).toFixed(0) + "px"); bub.classList.toggle("below", p.below); },
    get mode() { return mode; }, get step() { return step; }, get plan() { return plan.slice(); }, get hand() { return hand; }, get nudges() { return nudges; },
    start() { launch(false); },
    replay() { if (mode === "tour") return; if (mode === "nudge") endNudge(); launch(true); },
    stop,
    peek(s) { if (!lv.json || !spot(s)) return; ++g; clearAll(); mode = "nudge"; layer.classList.add("on"); visit(s, null); },   // the checks look at any station
    opened(s) { if (!s) return; const l = opened(); if (!l.includes(s)) { l.push(s); B.store.set("astro.fgOpened", JSON.stringify(l)); } },
    setLife(l) { level = l; syncSoft(); },
    next() { if (mode === "tour") finish(false); },
    dispose() { stop(); layer.remove(); },
  };
}

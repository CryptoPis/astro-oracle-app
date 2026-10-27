/* The tour (Room v2): Medea's first-visit walk through the room, in the room only (part of room2.js's view, never inside a
   station). A few speech bubbles, each anchored near the object it talks about, and a small wisp of light (a candle-flame-
   like point, about 16 px, low opacity, breathing and drifting a little) hovering at that object. No character, nothing
   that flies: the wisp only slides to the next object. CSS transitions and animations only: no video, no canvas, no rAF.
   - the first visit (until the tour is done or skipped): hello at the crystal ball, then the tarot table, the ball and the
     chest, a bubble at each (the object glows softly); a tap anywhere: the next; a skip link in every bubble but the last:
     "Touch anything that glows."
   - the tour's end is kept in localStorage (B.store, key astro.ghTour: the key keeps its old name, so nobody sees the tour
     twice); the room's own first glow (onTourEnd) follows it.
   Reduced motion: the wisp does not breathe or drift, it only fades from one object to the next. */

const STEPS = ["hi", "tarot", "sphere", "gift", "last"];
const AT = { hi: "sphere", tarot: "tarot", sphere: "sphere", gift: "gift", last: "gift" };   // the object each step talks about
const AUTO_MS = 9000;

export function createTour({ host, B, T, lv, sound, glow, canShow = () => true, life = "full", onTourEnd = () => {} }) {
  const el = B.el, play = (n, o) => sound && sound.play(n, o);
  const layer = el("div", "tr-layer"), veil = el("div", "tr-veil"), wisp = el("div", "tr-wisp"), core = el("i", "tr-core");
  const bub = el("div", "tr-say"), btx = el("p", "tr-txt"), skip = el("button", "tr-skip");
  skip.type = "button"; bub.setAttribute("role", "status"); wisp.setAttribute("aria-hidden", "true");
  wisp.append(core); bub.append(btx, skip); layer.append(veil, wisp, bub); host.append(layer);
  layer.classList.toggle("lite", life !== "full");

  const W = () => host.clientWidth || 390, H = () => host.clientHeight || 844;
  const spot = (id) => lv.json && lv.json.hotspots.find((h) => h.id === id);
  const screen = (h, fx, fy) => { const p = lv.toScreen(h.x + h.w * fx, h.y + h.h * fy), r = host.getBoundingClientRect(); return { x: p.x - r.left, y: p.y - r.top }; };
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  /* the wisp hovers a little above the object's middle; its bubble sits above it (below, when there is no room) */
  function put(id) {
    const h = spot(id); if (!h) return null;
    const p = screen(h, .5, .2), x = Math.max(24, Math.min(W() - 24, p.x)), y = Math.max(120, p.y);
    wisp.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0)`; layer.classList.add("lit");
    return { x, y };
  }
  let bubT = 0;
  function say(text, at, withSkip) {
    clearTimeout(bubT); btx.textContent = text; skip.hidden = !withSkip; bub.classList.remove("on", "below");
    bub.style.maxWidth = Math.min(232, W() - 32) + "px";
    requestAnimationFrame(() => {
      const bw = bub.offsetWidth, bh = bub.offsetHeight, top = at.y - 30 - bh, below = top < 64;
      const x = Math.max(16, Math.min(W() - 16 - bw, at.x - bw / 2));
      Object.assign(bub.style, { left: x + "px", top: (below ? at.y + 26 : top) + "px" }); bub.style.setProperty("--tx", (at.x - x).toFixed(0) + "px");
      bub.classList.toggle("below", below); bub.classList.add("on");
    });
  }
  const hush = () => { clearTimeout(bubT); bub.classList.remove("on"); };

  let mode = "off", step = -1, gen = 0, autoT = 0, lit = null, active = false;
  const light = (id) => { if (lit && lit !== id) glow(lit, false); lit = id; if (id) glow(id, true); };
  const tourDone = () => !!B.store.get("astro.ghTour");

  function show(k) {
    const id = AT[k], at = put(id) || { x: W() / 2, y: H() * .5 };
    light(k === "last" ? null : id); say(T("tour_" + k), at, k !== "last");
    clearTimeout(autoT); const g = gen; autoT = setTimeout(() => { if (g === gen && mode === "tour") next(); }, AUTO_MS);
  }
  async function begin() {
    const g = ++gen; mode = "tour"; step = 0; layer.classList.add("on", "touring"); play("breath");
    show(STEPS[0]);
    void g;
  }
  function next() {
    if (mode !== "tour") return; step++; hush(); B.haptic.tap && B.haptic.tap();
    if (step >= STEPS.length) return finish(true);
    show(STEPS[step]);
  }
  async function finish(done) {
    const g = ++gen; clearTimeout(autoT); mode = "out"; hush(); light(null); layer.classList.remove("lit", "touring");
    if (done || step >= 0) B.store.set("astro.ghTour", "1");
    await wait(B.reduced ? 0 : 500); if (g !== gen) return;
    layer.classList.remove("on"); mode = "idle"; if (done) onTourEnd();
  }
  veil.addEventListener("click", () => next());
  bub.addEventListener("click", () => { if (mode === "tour") next(); });   // a tap on its words goes on too (where a finger lands first)
  skip.addEventListener("click", (e) => { e.stopPropagation(); finish(false); });

  const setTexts = () => { skip.textContent = T("tour_skip"); };
  setTexts();

  return {
    el: layer, setTexts,
    get mode() { return mode; }, get step() { return step; }, get wisp() { return wisp; },
    /* the room is shown: the tour on the first visit, once nothing else is over the room */
    start() {
      active = true; if (tourDone()) { if (mode === "off") mode = "idle"; return; }
      if (mode === "tour") return;
      const g = gen, go = () => { if (g !== gen || !active || mode === "tour") return; if (canShow() && lv.json) begin(); else setTimeout(go, 800); };
      setTimeout(go, 1400);
    },
    stop() { active = false; gen++; clearTimeout(autoT); clearTimeout(bubT); hush(); light(null); layer.classList.remove("on", "lit", "touring"); mode = "off"; },
    setLife(level) { layer.classList.toggle("lite", level !== "full"); },
    next() { next(); },
    dispose() { this.stop(); layer.remove(); },
  };
}

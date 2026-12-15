/* The wish candle (knowledge/claude/ROOM_OBJECTS.md): a reason to come back tomorrow. Its scene is its own Flow loop
   (static/next/media/wish-loop.*.mp4: a tall black candle in a ring of small ones, a folded wish under it, smoke rising).
     light    her line; the parchment: the wish (written, or kept unspoken), "Light the candle"; below, past wishes
     burning  the flame and the folded wish glow; the time left; the wish in her hand; "Put it out"
     ask      the candle has burned down (24 h): "did it come true?" yes / not yet / no
     thanks   her answer to that; "Light a new candle"
   Free, no AI (app/api/wish.py). The wish text is private. Moons: wish, burn, answer. */

const LEFT = (iso) => Math.max(0, Date.parse(iso) - Date.now());

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { light: 0, burning: 2, ask: 2, thanks: 3 };
  let gen = 0, cur = null, st = null, T0 = [], tick = 0;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "wish", px: "wc", steps: ["wish", "burn", "answer"], done: DONE });
  const host = S.el, play = S.play;

  /* the light: the black candle's flame and the folded wish under it */
  let P = { flame: { x: .494, y: .305 }, note: { x: .5, y: .79 }, r: .06 };
  let aim = 0, lit = 0, flash = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    lit += (aim - lit) * (still ? 1 : .05);
    const fl = Math.max(0, 1 - (performance.now() - flash) / 2000), br = still ? 1 : .88 + .12 * Math.sin(t * 2.7) + .04 * Math.sin(t * 7.3);
    if (lit > .01 || fl > 0) {
      const R = P.r * aw * (1 + 1.6 * lit + 2 * fl) * br; c.globalAlpha = Math.min(1, .2 + .6 * lit + .4 * fl);
      c.drawImage(SP.light, P.flame.x * aw - R, P.flame.y * ah - R * 1.2, R * 2, R * 2);
      const N = P.r * aw * (1.4 + .8 * lit) * br; c.globalAlpha = Math.min(1, .55 * lit + .3 * fl);
      c.drawImage(SP.dot, P.note.x * aw - N, P.note.y * ah - N * .6, N * 2, N * 1.2);
    }
    c.globalAlpha = 1;
  });

  const parch = el("div", "x2-parch wc-parch");
  const w = el("textarea", "wc-in"); w.maxLength = 200; w.rows = 2;
  host.append(parch);
  S.onPlace((b, J, W) => {
    if (J.light) P = J.light;
    const pw = Math.min(W - 24, 360); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  const later = (ms, f) => { const my = gen; T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 250) : ms)); };
  const btn = (cls, key, f) => { const b = el("button", cls, T(key)); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(b); }); return b; };
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); }
  const quote = (s) => el("p", "wc-wish", s ? `“${s}”` : T("wc_unspoken"));
  function hm(ms) { const m = Math.ceil(ms / 6e4); return T("wc_left", { h: Math.floor(m / 60), m: m % 60 }); }

  async function load() {
    const my = ++gen; let r;
    try { r = await B.api("GET", "/api/wish"); } catch (e) { if (my !== gen) return; S.oops(e, load); return; }
    if (my !== gen) return;
    render(r);
  }
  function render(r) {
    st = r; cur = r.current; clearInterval(tick);
    if (!cur) return lightView();
    if (cur.burning) return burning();
    return askView();
  }

  /* ── the wish and the light ── */
  function lightView() {
    aim = .15; S.setState("light"); S.speak("wc_hello"); S.calmError();
    w.value = ""; w.placeholder = T("wc_ph"); w.setAttribute("aria-label", T("wc_ph"));
    const nodes = [el("p", "wc-line", T("wc_intro")), w, btn("c2-go wc-go", "wc_light", light), el("p", "wc-note", T("wc_note"))];
    const h = (st && st.history) || [];
    if (h.length) {
      const c = st.counts || {}; nodes.push(el("p", "c2-h", T("wc_past")), el("p", "wc-count", T("wc_counts", { y: c.yes || 0, n: h.length })));
      for (const x of h.slice(0, 5)) nodes.push(el("p", "wc-row", `${{ yes: "✦", not_yet: "☾", no: "·" }[x.outcome] || "·"} ${x.wish || T("wc_unspoken")}`));
    }
    show(nodes);
  }
  async function light(b) {
    if (S.state !== "light") return;
    const my = ++gen, wish = w.value.trim(); b.disabled = true; w.blur();
    let r; try { r = await B.api("POST", "/api/wish", wish ? { wish } : {}); }
    catch (e) { b.disabled = false; if (my !== gen) return; if (/^wish_/.test(e.code || "")) return load(); S.oops(e, () => light(b)); return; }
    if (my !== gen) return;
    flash = performance.now(); play("candle"); B.haptic.ok && B.haptic.ok(); S.ritual();
    render(r); if (r.current && r.current.burning) S.speak("wc_lit");
  }

  /* ── burning: the time left, the wish ── */
  function burning() {
    aim = 1; S.setState("burning");
    const left = el("p", "wc-time", hm(LEFT(cur.burns_until)));
    show([el("p", "wc-line", T("wc_burnLine")), quote(cur.wish), left, el("p", "wc-note", T("wc_back")), btn("c2-mini dim wc-out", "wc_out", putOut)]);
    tick = setInterval(() => { if (host.hidden) return; const ms = LEFT(cur.burns_until); if (ms <= 0) { clearInterval(tick); load(); } else left.textContent = hm(ms); }, 30000);
  }
  async function putOut(b) {
    if (!cur || S.state !== "burning") return;
    const my = ++gen; b.disabled = true;
    let r; try { r = await B.api("DELETE", `/api/wish/${cur.id}`); } catch (e) { b.disabled = false; if (my !== gen) return; S.oops(e, load); return; }
    if (my !== gen) return;
    play("whoosh"); S.speak("wc_outSay"); render(r);
  }

  /* ── burned down: did it come true? ── */
  function askView() {
    aim = .1; S.setState("ask"); S.speak("wc_ask");
    const row = el("div", "wc-ans");
    for (const k of ["yes", "not_yet", "no"]) row.append(btn("c2-go wc-a", "wc_a_" + k, (b) => answer(k, b)));
    show([el("p", "wc-line", T("wc_askLine")), quote(cur.wish), row]);
  }
  async function answer(k, b) {
    if (!cur || S.state !== "ask") return;
    const my = ++gen; parch.querySelectorAll(".wc-a").forEach((x) => { x.disabled = true; });
    let r; try { r = await B.api("POST", `/api/wish/${cur.id}/answer`, { outcome: k }); }
    catch (e) { if (my !== gen) return; if (/^wish_/.test(e.code || "")) return load(); parch.querySelectorAll(".wc-a").forEach((x) => { x.disabled = false; }); S.oops(e, () => answer(k, b)); return; }
    if (my !== gen) return;
    st = r; cur = null; S.setState("thanks"); play(k === "yes" ? "chime" : "page"); if (k === "yes") flash = performance.now();
    S.speak("wc_t_" + k);
    later(600, () => show([el("p", "wc-line", T("wc_tl_" + k)), btn("c2-go wc-go", "wc_new", () => render(st))]));
  }

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; clearInterval(tick); parch.classList.remove("on"); aim = 0; }
  return S.face({
    async onShow() { calm(); await load(); },
    onHide: calm,
    back: () => false,
    setTexts() { w.placeholder = T("wc_ph"); w.setAttribute("aria-label", T("wc_ph")); },
  });
}

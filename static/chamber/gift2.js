/* The chest (Room v2), Medea's gift: she kneels behind it in her gold mask, a raven on its lid (room2/gift: a living
   video loop, station2.js the frame). The chest is the interface (gift.json `chest`, its lid's glowing seam `lid`):
     closed  hold the chest (one finger): a gold ring fills round its lid, the seam's light swells (drawn on the scene's
             light canvas, clipped to the chest), the phone ticks quicker. Let go too soon: the ring waits where it is
     open    the ring full (POST /api/user/daily-reward then; its streak bonuses and the weekly frost candle as before):
             golden light bursts out of the lid, coins and sparks rise from it, the amount appears in gold over the chest,
             the coin pill counts up with the coin's bells (the app's own reward path)
     reward  a parchment: the streak as a row of small candles (lit: the days of this week's run; the next bonus marked),
             the frost candle when it matters
     tired   already taken today (409 already_claimed, or the profile says so): the chest dims, she says come back
             tomorrow, the parchment counts down to the next gift (the server's day: midnight UTC)
   Moons: open, reward. */

const HOLD_NEED = 1600;
const BONUS = { 3: 100, 7: 300, 30: 1000 };   // the server's STREAK_REWARDS when the economy has not come yet
const CANDLE = (lit, mark) => `<svg viewBox="0 0 20 40" aria-hidden="true">${lit ? '<path class="fl" d="M10 3c2.6 3.4 3.4 6 3.4 8a3.4 3.4 0 0 1-6.8 0c0-2 .8-4.6 3.4-8z"/><circle class="gl" cx="10" cy="11" r="8"/>' : '<path class="wk" d="M10 13.5v-3"/>'}`
  + `<rect class="wx" x="6" y="14" width="8" height="21" rx="1.2"/>${mark ? '<path class="mk" d="M10 37.2l.9 1.5 1.7.1-1.3 1.1.4 1.6L10 40.6l-1.7.9.4-1.6-1.3-1.1 1.7-.1z"/>' : ""}</svg>`;

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { closed: 0, open: 1, reward: 2, tired: 2 };
  let ring, parch;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "gift", px: "g2", steps: ["open", "reward"], done: DONE,
    hints: (s) => (s === "closed" ? { g: "hold", at: [ring], k: "g2_h_hold" } : null) });
  const host = S.el, play = S.play;

  /* the chest's button and its ring; the amount; the dark over a sleeping chest; the parchment */
  ring = el("button", "s2-orb g2-ring"); ring.type = "button";
  ring.innerHTML = '<svg viewBox="0 0 100 100" aria-hidden="true"><circle class="tr" cx="50" cy="50" r="48"/><circle class="fl" cx="50" cy="50" r="48"/></svg>';
  const hit = el("button", "g2-hit"); hit.type = "button"; hit.setAttribute("aria-hidden", "true"); hit.tabIndex = -1;
  const amt = el("p", "g2-amt"), dim = el("i", "s2-dim g2-dim"); amt.setAttribute("aria-live", "polite"); dim.setAttribute("aria-hidden", "true");
  parch = el("div", "x2-parch g2-parch"); const row = el("div", "g2-candles"), line = el("p", "g2-line"), next = el("p", "g2-next"), frz = el("p", "g2-frz"), cd = el("p", "g2-cd");
  parch.append(row, line, next, frz, cd);
  host.append(dim, hit, ring, amt, parch);

  let CH = { x: .28, y: .565, w: .72, h: .31 }, LID = { x: .33, y: .675, w: .66, h: .04 };
  S.onPlace((b, J, W, H) => {
    if (J.chest) CH = J.chest; if (J.lid) LID = J.lid;
    const c = S.at(CH.x, CH.y), w = S.wpx(CH.w), h = CH.h * b.ah;
    Object.assign(hit.style, { left: c.x + "px", top: c.y + "px", width: w + "px", height: h + "px" });
    const cx = b.ax + (LID.x + LID.w / 2) * b.aw, cy = b.ay + (LID.y + LID.h / 2) * b.ah, R = Math.min(w, h) * .5;
    Object.assign(ring.style, { left: cx - R + "px", top: cy - R + "px", width: R * 2 + "px", height: R * 2 + "px" });
    Object.assign(dim.style, { left: c.x - w * .1 + "px", top: c.y - h * .1 + "px", width: w * 1.2 + "px", height: h * 1.2 + "px" });
    const a = J.amount || { x: .64, y: .6 }; Object.assign(amt.style, { left: b.ax + a.x * b.aw + "px", top: b.ay + a.y * b.ah + "px" });
    host.style.setProperty("--fs", Math.max(30, Math.min(48, w * .14)) + "px");
    Object.assign(parch.style, { width: Math.min(W - 32, 340) + "px", left: (W - Math.min(W - 32, 340)) / 2 + "px" });
  });

  /* ── the light: the seam glows, swells while held, bursts; coins and sparks rise out of the lid ── */
  const GOLD = (() => { const c = document.createElement("canvas"); c.width = c.height = 128; const g = c.getContext("2d"), r = 64;
    const gr = g.createRadialGradient(r, r, 0, r, r, r); gr.addColorStop(0, "rgba(255,240,190,.95)"); gr.addColorStop(.3, "rgba(255,196,90,.45)"); gr.addColorStop(1, "rgba(255,150,40,0)");
    g.fillStyle = gr; g.fillRect(0, 0, 128, 128); return c; })();
  const COIN = (() => { const c = document.createElement("canvas"); c.width = c.height = 32; const g = c.getContext("2d");
    const gr = g.createRadialGradient(12, 11, 1, 16, 16, 15); gr.addColorStop(0, "#fff4c8"); gr.addColorStop(.45, "#f0c45a"); gr.addColorStop(.85, "#a8741c"); gr.addColorStop(1, "rgba(120,80,20,0)");
    g.fillStyle = gr; g.beginPath(); g.arc(16, 16, 14, 0, Math.PI * 2); g.fill(); g.strokeStyle = "rgba(255,236,170,.8)"; g.lineWidth = 1.2; g.beginPath(); g.arc(16, 16, 10, 0, Math.PI * 2); g.stroke(); return c; })();
  let energy = .15, aim = .15, burstAt = -1e9, parts = [], lastT = 0;
  function burst() {
    burstAt = performance.now(); if (S.still) return;
    const n = S.lv.life === "full" ? 1 : .4;
    for (let i = 0; i < 26 * n; i++) parts.push({ k: "coin", x: LID.x + LID.w * (.15 + .7 * Math.random()), y: LID.y + LID.h * .5, vx: (Math.random() - .5) * .14, vy: -(.32 + Math.random() * .38), r: .012 + Math.random() * .01, sp: (Math.random() - .5) * 9, a: Math.random() * 6, t: 0, life: 1.7 + Math.random() * .9 });
    for (let i = 0; i < 64 * n; i++) parts.push({ k: "spark", x: LID.x + LID.w * Math.random(), y: LID.y + LID.h * .5, vx: (Math.random() - .5) * .08, vy: -(.12 + Math.random() * .4), r: .003 + Math.random() * .005, t: 0, life: 1 + Math.random() * 1.6 });
  }
  S.lv.onDraw((c, t, { aw, ah, still }) => {
    const dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t; energy += (aim - energy) * Math.min(1, dt * 2.4);
    const x0 = CH.x * aw, y0 = CH.y * ah, w = CH.w * aw, h = CH.h * ah, sx = (LID.x + LID.w / 2) * aw, sy = (LID.y + LID.h / 2) * ah, sw = LID.w * aw;
    const k = (performance.now() - burstAt) / 2600, flash = k >= 0 && k < 1 ? Math.sin(Math.PI * Math.min(1, k * 2.5)) * (1 - k * .6) : 0;
    c.save(); c.beginPath(); c.rect(x0 - w * .02, y0 - h * 1.1, w * 1.04, h * 2.1); c.clip();   // the chest, and the air just over its lid
    const e = energy + flash * 1.4 + (still ? 0 : .04 * Math.sin(t * 2.3));
    c.globalAlpha = Math.min(1, .5 * e); c.drawImage(GOLD, sx - sw * .62, sy - sw * .2, sw * 1.24, sw * .4);   // the seam
    if (e > .3) { c.globalAlpha = Math.min(.9, (e - .3) * .7); c.drawImage(GOLD, sx - sw * .5, sy - sw * .55, sw, sw * .7); }   // it swells
    if (flash > .01) { c.globalAlpha = flash * .85; c.drawImage(GOLD, sx - sw * .75, sy - sw * 1.1, sw * 1.5, sw * 1.3); }   // the burst
    c.restore();
    if (parts.length) {
      for (const p of parts) { p.t += dt; p.x += p.vx * dt; p.y += p.vy * dt * (ah / aw) * .55; p.vy += .1 * dt; if (p.k === "coin") p.a += p.sp * dt; }
      parts = parts.filter((p) => p.t < p.life);
      for (const p of parts) { const f = 1 - p.t / p.life, X = p.x * aw, Y = p.y * ah, r = p.r * aw;
        if (p.k === "coin") { c.globalAlpha = Math.min(1, f * 1.6); c.save(); c.translate(X, Y); c.scale(Math.max(.15, Math.abs(Math.cos(p.a))), 1); c.drawImage(COIN, -r, -r, r * 2, r * 2); c.restore();
          c.globalAlpha = f * .35; c.drawImage(GOLD, X - r * 3, Y - r * 3, r * 6, r * 6); }
        else { c.globalAlpha = f * (.6 + .4 * Math.sin(p.t * 20 + p.x * 50)); c.drawImage(GOLD, X - r * 2, Y - r * 2, r * 4, r * 4); } }
    }
  });

  /* ── the streak: a row of candles on the parchment ── */
  function streakView(streak, { justFroze } = {}) {
    const u = B.S.user || {}, bon = (B.S.economy && B.S.economy.streak_rewards) || BONUS, marks = Object.keys(bon).map(Number).sort((a, b) => a - b);
    const lit = streak ? ((streak - 1) % 7) + 1 : 0, start = streak - lit;   // this week's run: days start+1 .. start+7
    row.replaceChildren(...Array.from({ length: 7 }, (_, i) => { const d = start + i + 1, c = el("i", "g2-c" + (i < lit ? " on" : "") + (marks.includes(d) ? " mk" : ""));
      c.innerHTML = CANDLE(i < lit, marks.includes(d)); c.style.setProperty("--i", i); return c; }));
    row.setAttribute("aria-label", T("g2_streak", { n: streak }));
    line.textContent = T("g2_streak", { n: streak });
    const nx = marks.find((m) => m > streak); next.textContent = nx ? T("g2_next", { d: nx - streak, b: bon[nx] }) : ""; next.hidden = !nx;
    const f = u.streak_freeze;
    frz.textContent = justFroze ? T("g2_frzUsed") : f ? (f.saving ? T("g2_frzSaving") : f.ready ? T("g2_frzReady") : T("g2_frzSpent")) : ""; frz.hidden = !frz.textContent;
  }
  let cdT = 0;
  function countdown(on) {
    clearInterval(cdT); cd.hidden = !on; if (!on) return;
    const tick = () => { const now = new Date(), nxt = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1), s = Math.max(0, Math.round((nxt - now) / 1000));
      const p2 = (v) => String(v).padStart(2, "0"); cd.replaceChildren(T("g2_cd") + " ", el("b", null, `${p2(Math.floor(s / 3600))}:${p2(Math.floor(s / 60) % 60)}:${p2(s % 60)}`)); };
    tick(); cdT = setInterval(tick, 1000);
  }

  /* ── a) the hold ── */
  let held = 0, holdAt = 0, tickT = 0, nextTick = 0, full = false, pending = null;
  function holdStart() {
    if (S.state !== "closed" || holdAt) return;
    S.calmError(); holdAt = performance.now(); host.classList.add("holding");
    const tick = () => {
      const now = performance.now(); held += now - holdAt; holdAt = now;
      const p = Math.min(1, held / HOLD_NEED); ring.style.setProperty("--p", p); aim = .2 + .9 * p;
      if (now >= nextTick) { try { B.tg.HapticFeedback.selectionChanged(); } catch {} nextTick = now + 200 - 130 * p; }
      if (p >= 1 && !full) { full = true; ring.classList.add("full"); B.haptic.flip(); claim(); S.speak("g2_letGo"); }
      tickT = setTimeout(tick, 60);
    };
    tick();
  }
  function holdEnd() {
    if (!holdAt) return; clearTimeout(tickT); holdAt = 0; host.classList.remove("holding");
    if (full) return open();
    aim = .25; S.speak("g2_holdMore");
  }
  function claim() { pending = B.api("POST", "/api/user/daily-reward").then((r) => r).catch((e) => ({ error: e })); }
  /* ── b) the lid opens ── */
  async function open() {
    S.setState("open"); play("chest"); burst(); aim = .6;
    const [r] = await Promise.all([pending, new Promise((res) => setTimeout(res, B.reduced ? 0 : 650))]); pending = null;
    full = false; held = 0; ring.classList.remove("full"); ring.style.setProperty("--p", 0);
    if (!r || r.error) { const e = r && r.error;
      if (e && e.code === "already_claimed") { if (B.S.user) B.S.user.daily_reward_available = false; return tired(); }
      aim = .15; S.setState("closed"); S.oops(e || new Error("gift"), () => S.speak("g2_hold")); return; }
    const w = r.reward, u = B.S.user || {};
    u.daily_reward_available = false; u.streak = w.streak;
    if (u.streak_freeze) u.streak_freeze = { ready: u.streak_freeze.ready && !w.freeze_used, saving: false };
    try { B.renderGift(); } catch {}
    countUp(w.coins_earned);
    S.speak(w.streak_bonus ? "g2_bonus" : "g2_opened", { n: w.coins_earned, d: w.streak, b: w.streak_bonus });
    setTimeout(() => { if (S.state !== "open") return; streakView(w.streak, { justFroze: w.freeze_used }); countdown(false); parch.classList.add("on"); play("page");
      S.setState("reward"); S.ritual(); if (w.freeze_used) setTimeout(() => { if (S.state === "reward") S.speak("g2_frzSaved"); }, 4200); }, B.reduced ? 0 : 1700);
  }
  /* the amount rises out of the light and counts up, a coin's bell at its end */
  function countUp(n) {
    const v = el("span", "c", "+0"); amt.replaceChildren(v); amt.setAttribute("aria-label", `+${n} $AST`); amt.classList.add("on");
    if (B.reduced) { v.textContent = `+${n}`; return; }
    const t0 = performance.now() + 250, dur = 1100;
    const step = (now) => { const k = Math.max(0, Math.min(1, (now - t0) / dur)); v.textContent = `+${Math.round(n * (1 - Math.pow(1 - k, 3)))}`;
      if (k < 1 && amt.classList.contains("on")) requestAnimationFrame(step); else if (k >= 1) play("coin"); };
    requestAnimationFrame(step);
  }
  /* ── c) taken today: the chest sleeps ── */
  function tired() {
    host.classList.add("dim"); aim = 0; amt.classList.remove("on");
    streakView((B.S.user || {}).streak || 0); countdown(true); parch.classList.add("on");
    S.setState("tired"); S.speak("g2_tomorrow");
  }

  ring.addEventListener("pointerdown", (e) => { e.preventDefault(); if (S.state !== "closed") return; try { ring.setPointerCapture(e.pointerId); } catch {} holdStart(); });
  hit.addEventListener("pointerdown", (e) => { if (S.state !== "closed") return; e.preventDefault(); try { hit.setPointerCapture(e.pointerId); } catch {} holdStart(); });
  for (const n of [ring, hit]) { n.addEventListener("pointerup", holdEnd); n.addEventListener("pointercancel", holdEnd); n.addEventListener("contextmenu", (e) => e.preventDefault()); }
  let saidAt = 0;
  const nudge = () => { if (S.state === "tired" && performance.now() - saidAt > 4000) { saidAt = performance.now(); S.speak("g2_tomorrow"); } };
  ring.addEventListener("click", nudge); hit.addEventListener("click", nudge);
  ring.addEventListener("keydown", (e) => { if (e.key !== "Enter" && e.key !== " ") return; e.preventDefault();   // the keyboard: a press stands for the hold
    if (S.state === "closed") { holdStart(); held = HOLD_NEED; setTimeout(() => { if (holdAt) holdEnd(); }, 200); } else nudge(); });

  function calm() {
    clearTimeout(tickT); holdAt = 0; full = false; held = 0; pending = null; host.classList.remove("holding"); countdown(false);
    ring.classList.remove("full"); ring.style.setProperty("--p", 0); amt.classList.remove("on"); parch.classList.remove("on"); parts = [];
  }
  return S.face({
    async onShow() {
      calm(); host.classList.remove("dim");
      if ((B.S.user || {}).daily_reward_available === false) return tired();
      aim = .15; S.speak("g2_hello"); S.setState("closed");
    },
    onHide: calm,
    setTexts() { ring.setAttribute("aria-label", T("g2_chest")); },
    extra: { get ring() { const r = ring.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, r: r.width / 2 }; } },   // scripts
  });
}

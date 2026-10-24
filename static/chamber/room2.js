/* The Room (v2), the start screen: inside the witch's tower room. The painting lives (living.js): depth layers move
   with the phone's tilt, the candles burn, the light breathes, fog and dust drift, clouds cross the moon. No labels, no
   buttons on the painting: only a small menu and a sound icon in a corner.
   - touching an object lights a soft rim round it; on the very first visit every object glows once, in turn;
   - a long press shows its name (HTML in the person's language, fading in like smoke);
   - a tap: the object glows, the camera walks into it (the dolly), then its station opens (onPick; the tarot table
     opens the tarot ritual). The way back walks out again (show() after a pick);
   - the cat: its eyes catch the light and blink now and then; a tap: it purrs. The raven shifts on its beam and, rarely,
     caws; a tap: it caws. The shelves open the list of practices.
   Screen readers get one hidden button per object. The same interface as the room before it (main.js): ready, show,
   hide, layout, setTexts, setNew, setLife, dispose. */

const ICON = {
  menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><path d="M5 7.5h14M7 12h10M9 16.5h6"/></svg>',
  sound: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.5 9.5h3l4-3.5v12l-4-3.5h-3z"/><path class="on" d="M15 9.2a4 4 0 0 1 0 5.6M17.4 7a7.2 7.2 0 0 1 0 10"/><path class="off" d="M15.5 9.5l5 5M20.5 9.5l-5 5"/></svg>',
};
const NAME = (h) => (["cat", "raven", "shelf"].includes(h.id) ? "obj_" + h.id : "st_" + h.station);
const HOLD_MS = 520;

export function createRoom2({ root, B, T, V, L, life, conn, onPick, onMenu, sound }) {
  const el = B.el;
  const rv = el("div", "r2"); rv.id = "chRoom"; rv.hidden = true;
  root.querySelector(".ch-stage").after(rv);
  const veils = [
    { n: "clouds", g: "far", rect: [.05, .148, .14, .15], op: .6, cls: "lv-arch", rate: .6 },    // across the moon, above the cat
    { n: "fog", g: "near", rect: [0, .56, 1, .44], op: .3, cls: "lv-low lv-drift" },             // low over the floor
    { n: "smoke", g: "mid", rect: [0, .3, .55, .3], op: .2, cls: "lv-soft" },                    // over the candles on the left
    { n: "dust", g: "mid", rect: [0, .22, 1, .62], op: .45, cls: "lv-soft" },
  ];
  const lv = L.createLiving({ B, V, name: "room", life, host: rv, conn, veils });
  const touch = el("div", "r2-touch"), name = el("div", "r2-name"), sr = el("div", "r2-sr");
  const ui = el("div", "r2-ui"), mute = el("button", "r2-ic"), menu = el("button", "r2-ic");
  mute.type = menu.type = "button"; mute.innerHTML = ICON.sound; menu.innerHTML = ICON.menu;
  ui.append(mute, menu); name.setAttribute("aria-hidden", "true");
  rv.append(touch, name, ui, sr);

  /* ── the creatures ── */
  const lids = [];
  let glintAt = -1e9;
  lv.ready.then((ok) => {
    if (!ok) return; const J = lv.json;
    for (const e of J.eyes || []) {   // the cat's eyelids: dark, over its eyes, closed for a blink
      const d = el("i", "r2-lid"); Object.assign(d.style, { left: e.x * 100 + "%", top: e.y * 100 + "%" }); lv.groups.mid.append(d); lids.push(d);
    }
    const raven = lv.imgs.get("raven"); if (raven) raven.classList.add("r2-raven");
    lv.onDraw((c, t, { aw, ah, off, S, still }) => {
      const [bx, by] = off("mid");
      if (J.ball) { const k = .7 + .3 * Math.sin(t * 1.25) + .06 * Math.sin(t * 5.1), r = J.ball.r * aw * 3.2;   // the crystal ball's glow
        c.globalAlpha = (still ? .3 : .26 * k); c.drawImage(S.violet, J.ball.x * aw + bx - r, J.ball.y * ah + by - r, r * 2, r * 2); }
      if (J.moon) { const r = J.moon.r * aw * 3.4; c.globalAlpha = .18 + (still ? 0 : .05 * Math.sin(t * .3)); c.drawImage(S.cold, J.moon.x * aw - r, J.moon.y * ah - r, r * 2, r * 2); }
      const g = (performance.now() - glintAt) / 700;   // the cat's eyes catch the light
      if (g >= 0 && g < 1 && J.eyes) { const a = Math.sin(g * Math.PI);
        for (const e of J.eyes) { const r = Math.max(5, aw * .012) * (.6 + .6 * a); c.globalAlpha = .95 * a; c.drawImage(S.dot, e.x * aw + bx - r, e.y * ah + by - r, r * 2, r * 2); } }
    });
  });
  let creatureT = 0, cawT = 0;
  function creatures(on) {
    clearTimeout(creatureT); clearTimeout(cawT); if (!on || lv.life === "static") return;
    const blink = () => { creatureT = setTimeout(() => {
      if (Math.random() < .45) glintAt = performance.now();
      else { lids.forEach((d) => d.classList.add("shut")); setTimeout(() => lids.forEach((d) => d.classList.remove("shut")), 150); }
      blink(); }, 3500 + Math.random() * 6500); };
    const caw = () => { cawT = setTimeout(() => { ravenCaw(Math.random() < .5); caw(); }, 45000 + Math.random() * 70000); };   // rare
    blink(); caw();
  }
  function ravenCaw(voice) {
    const r = lv.imgs.get("raven"); if (!r) return;
    r.classList.remove("caw"); void r.offsetWidth; r.classList.add("caw"); setTimeout(() => r.classList.remove("caw"), 1300);
    if (voice && sound) sound.play("raven", { gain: .55, pan: .4 });
  }

  /* ── touch: a rim of light, a long press for the name, a tap ── */
  const glows = new Map();   // the objects painted into the plate (the dome, the window, the shelves) glow as a soft light
  function rim(h, on) {
    if (!h) return;
    const img = h.layer && lv.imgs.get(h.layer);
    if (img) { img.classList.toggle("r2-rim", on); return; }
    let g = glows.get(h.id);
    if (!g) { g = el("i", "r2-glow"); Object.assign(g.style, { left: h.x * 100 + "%", top: h.y * 100 + "%", width: h.w * 100 + "%", height: h.h * 100 + "%" }); lv.groups.plate.append(g); glows.set(h.id, g); }
    g.classList.toggle("on", on);
  }
  let down = null, holdT = 0, nameT = 0, busy = false, last = null;
  function showName(h) {
    const { x, y } = lv.toScreen(h.x + h.w / 2, h.y), r = rv.getBoundingClientRect();
    name.textContent = T(NAME(h)); name.style.left = Math.max(70, Math.min(r.width - 70, x - r.left)) + "px";
    name.style.top = Math.max(r.top + 70, y - r.top - 8) + "px";
    name.classList.remove("on"); void name.offsetWidth; name.classList.add("on");
    clearTimeout(nameT); nameT = setTimeout(() => name.classList.remove("on"), 2200);
  }
  touch.addEventListener("pointerdown", (e) => {
    if (busy) return; const p = lv.toArt(e.clientX, e.clientY), h = lv.hitAt(p.x, p.y);
    down = { h, x: e.clientX, y: e.clientY, held: false }; if (!h) return;
    rim(h, true); try { touch.setPointerCapture(e.pointerId); } catch {}
    holdT = setTimeout(() => { if (down && down.h === h) { down.held = true; B.haptic.soft && B.haptic.soft(); showName(h); } }, HOLD_MS);
  });
  touch.addEventListener("pointermove", (e) => { if (down && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 12) { clearTimeout(holdT); rim(down.h, false); down = null; } });
  const up = (e, cancel) => {
    clearTimeout(holdT); const d = down; down = null; if (!d || !d.h) return;
    setTimeout(() => rim(d.h, false), d.held ? 900 : 260);
    if (!cancel && !d.held) tap(d.h);
  };
  touch.addEventListener("pointerup", (e) => up(e, false)); touch.addEventListener("pointercancel", (e) => up(e, true));
  touch.addEventListener("contextmenu", (e) => e.preventDefault());

  function tap(h) {
    if (busy || !rv.classList.contains("on")) return;
    if (h.id === "cat") { B.haptic.soft && B.haptic.soft(); glintAt = performance.now(); if (sound) sound.play("purr", { gain: .8, pan: -.5 }); return; }
    if (h.id === "raven") { B.haptic.tap(); ravenCaw(true); return; }
    if (h.station === "compass") { B.haptic.tap(); onMenu(); return; }
    pick(h);
  }
  async function pick(h) {
    busy = true; last = h; B.haptic.tap(); rim(h, true); if (sound) sound.play("whoosh");
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 220));
    await lv.dolly(h.x + h.w / 2, h.y + h.h / 2, 1);
    rim(h, false); onPick(h.station);
    rv.classList.add("out");
    setTimeout(() => { rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); busy = false; }, B.reduced ? 0 : 380);
  }

  /* the hidden buttons (screen readers, keyboards, the scripts) */
  const buttons = new Map();
  lv.ready.then((ok) => { if (!ok) return;
    for (const h of lv.json.hotspots) { const b = el("button"); b.type = "button"; b.dataset.id = h.id; b.addEventListener("click", () => tap(h)); sr.append(b); buttons.set(h.id, b); }
    setTexts(); });
  function setTexts() {
    for (const [id, b] of buttons) { const h = lv.json.hotspots.find((x) => x.id === id); b.textContent = T(NAME(h)); }
    menu.setAttribute("aria-label", T("compass")); syncMute();
  }
  function syncMute() { const on = B.store.get("astro.sound") !== "off"; mute.classList.toggle("muted", !on); mute.setAttribute("aria-label", T(on ? "soundOff" : "soundOn")); mute.setAttribute("aria-pressed", String(!on)); }
  mute.addEventListener("click", () => { const on = B.store.get("astro.sound") === "off"; B.store.set("astro.sound", on ? "on" : "off"); B.haptic.tap(); syncMute();
    document.dispatchEvent(new CustomEvent("astro:sound", { detail: on })); });
  menu.addEventListener("click", () => { B.haptic.tap(); onMenu(); });

  /* the first visit: every object glows once, in turn, to show it is alive */
  function firstPulse() {
    if (B.store.get("astro.r2Seen") || !lv.json) return; B.store.set("astro.r2Seen", "1");
    lv.json.hotspots.forEach((h, i) => setTimeout(() => { rim(h, true); setTimeout(() => rim(h, false), 650); }, 900 + i * 140));
  }

  return {
    el: rv, ready: lv.ready, setTexts, layout: () => lv.layout(), living: lv,
    get visible() { return !rv.hidden; },
    show() {
      if (!rv.hidden) return; rv.hidden = false; lv.show(); syncMute(); creatures(true);
      requestAnimationFrame(() => rv.classList.add("on"));
      if (last) { const h = last; last = null; busy = true; lv.dolly(h.x + h.w / 2, h.y + h.h / 2, -1).then(() => { busy = false; }); }
      else lv.ready.then(firstPulse);
    },
    hide() { rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); },
    setNew() {},   // no badges on the painting: what is new today glows when the room is first touched
    setLife(level) { lv.setLife(level); },
    tap(id) { const h = lv.json && lv.json.hotspots.find((x) => x.id === id); if (h) tap(h); },   // scripts and tests
    dispose() { creatures(false); lv.dispose(); rv.remove(); },
  };
}

/* /next: the living painting on the room player (static/canary/room-player.js, copied unchanged as room-player.js).
   Same interface as static/chamber/living.js (ready, layout, dolly, groups, json, box, toArt, toScreen, hitAt, show,
   hide, prime, warm, cool, onDraw, onTick, dispose), so room2.js and every station keep their UI as it is. */
import { RoomPlayer } from "./room-player.js";
import MEDIA from "./media.js";

const clamp = (v, a = -1, b = 1) => Math.max(a, Math.min(b, v));
const ease = (p) => p * p * (3 - 2 * p);

function sprite(stops, size = 128) {   // a radial light, drawn once and scaled
  const c = document.createElement("canvas"); c.width = c.height = size; const g = c.getContext("2d"), r = size / 2;
  const gr = g.createRadialGradient(r, r, 0, r, r, r); stops.forEach(([o, col]) => gr.addColorStop(o, col)); g.fillStyle = gr; g.fillRect(0, 0, size, size); return c;
}

/* the phone's tilt: Telegram's DeviceOrientation (Bot API 8.0, radians) or the browser's event (degrees). The rest
   position follows the hand slowly, so holding the phone at any angle is the centre. */
/* the top inset in px: --ch-top (the status bar / cutout and Telegram's header in full screen: env safe-area, Telegram's
   safeAreaInset + contentSafeAreaInset, kept live by main.js) read through a padding. Nothing of ours (text, a control)
   starts above it; things laid at a fixed distance from the top add it to that distance */
let tp = null;
export function safeTop() {
  if (typeof document === "undefined") return 0;
  if (!tp || !tp.isConnected) { tp = document.createElement("i"); tp.style.cssText = "position:fixed;left:0;top:0;width:0;height:0;visibility:hidden;pointer-events:none;padding-top:var(--ch-top,0px)"; document.body.append(tp); }
  return parseFloat(getComputedStyle(tp).paddingTop) || 0;
}

/* /next: a tip (a sign's name, a card's, the ball's) is kept inside the LIVE viewport, 12 px from each side: measured as
   drawn (getBoundingClientRect, after its font renders), shifted back by what crosses, wrapped when it is wider than the
   screen. Its parent may be scaled or wider than the screen: the shift is converted into the parent's own px. Re-run while
   it shows: on resize, Telegram's viewportChanged, and when its own size changes (a late font). */
const tips = new Set();
const vw = () => Math.min(document.documentElement.clientWidth || innerWidth, (window.visualViewport && visualViewport.width) || innerWidth, innerWidth, (screen && screen.width) || innerWidth);
export function clampTip(tip, M = 12) {
  if (typeof document === "undefined" || !tip.isConnected) return;
  const W = vw(), p = tip.offsetParent || tip.parentElement, pr = p.getBoundingClientRect(), k = p.offsetWidth ? pr.width / p.offsetWidth : 1;
  tip.style.maxWidth = (W - 2 * M) / k + "px";
  if (tip.scrollWidth > tip.clientWidth + 1) tip.style.whiteSpace = "normal";
  const left = parseFloat(tip.style.left) || 0, r = tip.getBoundingClientRect();
  let dx = 0; if (r.left < M) dx = M - r.left; else if (r.right > W - M) dx = W - M - r.right;
  if (dx) tip.style.left = left + dx / k + "px";
  if (!tips.has(tip)) {
    tips.add(tip);
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(() => tip.classList.contains("on") && clampTip(tip, M)).observe(tip);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => tip.classList.contains("on") && clampTip(tip, M));
  }
  requestAnimationFrame(() => tip.classList.contains("on") && clampTipOnce(tip, M));
}
function clampTipOnce(tip, M) { const r = tip.getBoundingClientRect(), W = vw(); if (r.left < M - 0.5 || r.right > W - M + 0.5) clampTip(tip, M); }

/* /next: her speech lines (.t2-say: station2, tarot2, sphere2) stay inside the LIVE viewport, 12 px from each side.
   placeSay() takes the station's own box (left, top, width) as the base; clampSay() then widens the block when a line's
   longest word (a sign's name: მშვილდოსანი) is wider than it (normal wrapping, never a broken word), at most to the
   screen less the margins, and shifts it back by what its lines (their dark pill and their glyphs, measured as drawn)
   cross. Re-run when a line arrives or grows (Mutation/ResizeObserver), when a font loads, on resize and viewportChanged. */
const says = new Set();
export function placeSay(say, left, top, width, M = 12) {
  Object.assign(say.style, { left: left + "px", top: top + "px", width: width + "px" });
  say.dataset.bl = left; say.dataset.bw = width; clampSay(say, M);
}
function sayEdges(say) {   // the union of the block, its lines' boxes and their text, as drawn
  let l = Infinity, r = -Infinity; const add = (q) => { if (q.width) { l = Math.min(l, q.left); r = Math.max(r, q.right); } };
  add(say.getBoundingClientRect());
  for (const n of say.children) { add(n.getBoundingClientRect()); const g = document.createRange(); g.selectNodeContents(n); add(g.getBoundingClientRect()); }
  return [l, r];
}
export function clampSay(say, M = 12) {
  if (typeof document === "undefined" || !say.isConnected || !say.offsetParent || say.dataset.bw == null) return;
  const W = vw(), p = say.offsetParent, pr = p.getBoundingClientRect(), k = p.offsetWidth ? pr.width / p.offsetWidth : 1;
  const left = +say.dataset.bl; let w = +say.dataset.bw;
  say.style.width = "min-content"; const need = say.getBoundingClientRect().width / k;   // the longest word, with its pill
  say.style.width = w + "px"; say.style.left = left + "px";
  let [l, r] = sayEdges(say); const pad = Math.max(0, (r - l) / k - w);   // what the lines' pills reach past the block
  const most = (W - 2 * M) / k - pad;
  w = Math.min(Math.max(w, need), most);
  say.style.width = w + "px"; say.style.overflowWrap = need > most ? "anywhere" : "";   // a word wider than the screen: never here
  [l, r] = sayEdges(say);
  let dx = 0; if (r > W - M) dx = W - M - r; if (l + dx < M) dx = M - l;
  if (dx) say.style.left = left + dx / k + "px";
  if (!says.has(say)) {
    says.add(say);
    const again = () => requestAnimationFrame(() => clampSay(say, M));
    /* a new line: at once (a mutation's microtask runs before the frame is painted), so no frame shows it crossing */
    if (typeof MutationObserver !== "undefined") new MutationObserver(() => clampSay(say, M)).observe(say, { childList: true, characterData: true, subtree: true });
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(again).observe(say);
    if (document.fonts) { document.fonts.ready.then(again); try { document.fonts.addEventListener("loadingdone", again); } catch {} }
  }
}
if (typeof window !== "undefined") {
  const again = () => { for (const t of tips) if (t.isConnected && t.classList.contains("on")) clampTip(t); for (const s of says) clampSay(s); };
  addEventListener("resize", again);
  try { const tg = window.Telegram && Telegram.WebApp; if (tg && tg.onEvent) tg.onEvent("viewportChanged", again); } catch {}
}

export function tilt(B, onTilt) {
  const tg = B.tg; let base = null, stop = () => {};
  const feed = (beta, gamma) => {
    if (base == null) base = [beta, gamma];
    base[0] += (beta - base[0]) * .01; base[1] += (gamma - base[1]) * .01;
    onTilt(clamp((gamma - base[1]) / .3), clamp((beta - base[0]) / .3));
  };
  try {
    if (tg && tg.DeviceOrientation && tg.isVersionAtLeast && tg.isVersionAtLeast("8.0") && tg.initData) {
      const h = () => { const d = tg.DeviceOrientation; if (d.isStarted && d.beta != null) feed(d.beta, d.gamma); };
      tg.onEvent("deviceOrientationChanged", h); tg.DeviceOrientation.start({ refresh_rate: 40 });
      stop = () => { try { tg.DeviceOrientation.stop(); tg.offEvent("deviceOrientationChanged", h); } catch {} };
    } else if (typeof DeviceOrientationEvent !== "undefined" && typeof DeviceOrientationEvent.requestPermission !== "function") {
      const h = (e) => { if (e.beta != null && e.gamma != null) feed(e.beta * Math.PI / 180, e.gamma * Math.PI / 180); };
      addEventListener("deviceorientation", h); stop = () => removeEventListener("deviceorientation", h);
    }
  } catch {}
  return () => stop();
}


/* ── /next: every scene's moving picture is one RoomPlayer (room-player.js, the /canary player, unchanged) ──
   The room: its loops (media.js room.loops), started once and never recreated; its element stays mounted. A station: its canary
   clip(s), its player made on its first show() and kept. A scene that shows pauses every other scene's player (one
   decoder at a time); the room resumes on Back exactly where it stopped. No held frames, no rest pictures, no actors,
   patches or delta clips, no cross-fades between videos, no blur or blend on the video, no mirror band, no intro.
   Framing: the whole clip is always seen (nothing cut at a side): the clip's 9:16 box takes the screen's full width,
   centred vertically; on a screen wider than 9:16 it takes the full height instead, centred across. Never cropped, never
   zoomed. The band above the picture is one flat colour, the mean of the poster's top rows (media.js `barTop`, made by
   build_next.py), the band below the mean of its bottom rows (`barBottom`); the picture's top and bottom 48 px fade into
   them (static gradients inside the clip's own box, so they follow the fit and the dolly, under every label and tap area;
   no blur, filter or blend), so picture and band read as one painting. Telegram's header takes the top colour, its
   background and bottom bar the bottom one, on every scene change. A scene with painted continuations (media.js
   `extTop` / `extBottom`) shows them in the bands, behind the fades, instead of the flat colour. A scene's json (its tap areas, its overlays) is in the old painting's
   units; its `canary` rect says where that painting lies in the clip (fractions of the clip), so every overlay, tap
   area and the dolly still land on their object. Clip speed: media.js `speed` (every clip); the slowed ones are
   re-encoded at that speed (`baked`), so every clip plays at rate 1. */
const MEDIA_URL = (f) => (f.startsWith("/") ? f : `/static/canary/media/${f}`);   // /next's own clips carry their full path
function paintTg(B, c) {   // c: [top, bottom]
  const tg = B.tg; if (!c || !tg || !tg.initData) return;
  try { tg.setHeaderColor(c[0]); tg.setBackgroundColor(c[1]); tg.setBottomBarColor && tg.setBottomBarColor(c[1]); } catch {}
}
let barNow = null, barHooked = false;   // the colours of the scene on screen; Telegram's theme change repaints them (the app's handler paints its own first)
/* the edge fades: 48 CSS px, an eased ramp (no visible step where it ends), opaque band colour at the picture's edge */
const FADE = 48, RAMP = [[0, 1], [.12, .93], [.26, .78], [.42, .56], [.58, .34], [.74, .16], [.88, .05], [1, 0]];
const rgba = (hex, a) => { const n = parseInt(hex.slice(1, 7), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
const ramp = (c, dir) => `linear-gradient(${dir},${rgba(c, 1)} 0px,${RAMP.map(([o, a]) => `${rgba(c, a)} ${2 + o * FADE}px`).join(",")})`;   // opaque for the 2 px past the edge
const ROOM = "room3";
const ORDER = ["horo", "moon", "aura", "num", "dream", "sphere", "tarot", "coffee", "advisor", "gift", "chart", "cat", "wish", "fate", "academy", "meditation", "chinese", "rituals", "letters"];   // on-screen order, top to bottom (the room's prefetch)
const clipsOf = (m) => (m && (m.clips || (m.clip ? [m.clip] : []))) || [];
/* the room's loops: media.js room.loops, already in play order (scripts/next_media.json `room`, the white-owl set:
   owl, cat-idle, owl, cat-lick, smoke, cat-idle, ball-swirl: never two cat clips in a row, the ball never next to the
   smoke), played in that order, repeating, by room-player.js; the first 3 download before the station clips. The smoke and
   the ball (strong violet glow) are `rare`: each never twice within 6 clips, and never one right after the other (the
   order already keeps each 7 apart; this holds when a clip not yet downloaded is skipped) */
const isRare = (u) => /^(smoke|ball-swirl)/.test(u.split("/").pop());
const players = new Set();   // every scene's control: a scene that shows pauses the others

export function createLiving({ B, V, name, life, host, conn = "ok", lazy = false }) {
  const el = B.el, url = (f) => new URL(`./room2/${f}?v=${V}`, import.meta.url).href;
  const med = name === ROOM ? MEDIA.room : MEDIA.stations[name];
  const loops = name === ROOM ? med.loops : clipsOf(med);
  const root = el("div", "lv lv-video"); root.dataset.life = life; root.setAttribute("aria-hidden", "true");
  const art = el("div", "lv-art"), stage = el("div", "lv-stage"), box9 = el("div", "lv-player");
  const groups = { plate: el("div", "lv-g") };
  for (const g of ["far", "mid", "near", "fg"]) groups[g] = el("div", "lv-g");
  const cv = el("canvas", "lv-fx"), veil = el("div", "lv-veil");
  const top = (med && (med.barTop || med.bar)) || "#07050c", bot = (med && med.barBottom) || top, bars = [top, bot];
  root.style.background = top;   // the bands (layout() sets both): flat colours, no blur, no mirror
  if (med && med.lq) stage.style.background = `${top} url("${med.lq}") center / cover no-repeat`;   // the tiny inline first frame, until the poster
  const paint = () => { barNow = bars; paintTg(B, bars);
    if (!barHooked && B.tg && B.tg.onEvent) { barHooked = true; try { B.tg.onEvent("themeChanged", () => paintTg(B, barNow)); } catch {} } };
  const fl = name === ROOM ? candles(B) : null;
  const fe = name === ROOM ? feathers(B, () => player) : null;
  stage.append(box9); if (fl) stage.append(fl.el); if (fe) stage.append(fe.el);
  /* the painted continuations (optional): full clip width, natural height, against the picture's edge, in the stage so the
     dolly carries them; a missing or broken file leaves the flat band */
  for (const [key, at] of [["extTop", "bottom"], ["extBottom", "top"]]) if (med && med[key]) {
    const im = new Image(); im.alt = ""; im.decoding = "async"; im.className = "lv-band"; im.onerror = () => im.remove();
    im.style.cssText = `position:absolute;left:0;width:100%;height:auto;${at}:100%;pointer-events:none`; im.src = MEDIA_URL(med[key]); stage.prepend(im);
  }
  for (const [c, edge, dir] of [[top, "top", "to bottom"], [bot, "bottom", "to top"]]) {   // 2 px past the edge: no sub-pixel seam
    const f = el("i", "lv-fade"); f.style.cssText = `position:absolute;left:0;right:0;${edge}:-2px;height:${FADE + 2}px;pointer-events:none;background:${ramp(c, dir)}`; stage.append(f);
  }
  groups.plate.append(stage);
  art.append(groups.plate, groups.far, groups.mid, groups.near, cv, groups.fg);
  root.append(art, veil); host.append(root);

  let J = null, IW = 720, IH = 1280, FR = { x: 0, y: 0, w: 1, h: 1 }, box = { ax: 0, ay: 0, aw: 1, ah: 1, W: 0, H: 0 };
  let player = null, visible = false, running = false, raf = 0, t0 = performance.now(), dpr = 1, g2 = null;
  const draws = [], ticks = [], imgs = new Map();
  const S = { light: sprite([[0, "rgba(255,176,92,.9)"], [.25, "rgba(255,140,60,.38)"], [1, "rgba(255,120,40,0)"]]),
    violet: sprite([[0, "rgba(206,150,255,.85)"], [.4, "rgba(150,90,240,.3)"], [1, "rgba(120,60,220,0)"]]),
    cold: sprite([[0, "rgba(220,230,255,.8)"], [.35, "rgba(170,190,255,.22)"], [1, "rgba(150,170,255,0)"]]),
    dot: sprite([[0, "rgba(255,236,190,1)"], [.3, "rgba(255,214,150,.55)"], [1, "rgba(255,200,120,0)"]], 32),
    star: sprite([[0, "rgba(255,255,255,1)"], [.18, "rgba(220,230,255,.75)"], [1, "rgba(200,210,255,0)"]], 32) };
  const moving = () => conn !== "save" && !B.reduced && loops.length > 0;   // Data Saver / reduced motion: the poster only

  function makePlayer() {
    if (player || !moving()) return player;
    const opts = { loops: loops.map(MEDIA_URL), intro: null, poster: MEDIA_URL(med.poster) };
    if (name === ROOM) {
      opts.rare = opts.loops.filter(isRare); opts.rareGap = 6; opts.early = 3;
      opts.prefetch = ORDER.flatMap((id) => clipsOf(MEDIA.stations[id]).map(MEDIA_URL));
    }
    player = new RoomPlayer(box9, opts);
    box9.style.backgroundColor = "transparent";   // the inline first frame shows until the poster has arrived
    return player;
  }
  let started = false;
  function play() {
    const p = makePlayer(); if (!p) return;
    for (const o of players) if (o !== me) o.pause();
    if (!started) { started = true; setTimeout(() => { p.start(); if (!visible) p.pause(); }, 0); }   // the next task: after the room's pause() has let go of the line
    else p.resume();
    if (fl) fl.play(); if (fe) fe.play();
  }
  const me = { pause() { if (player && started) player.pause(); if (fl) fl.pause(); if (fe) fe.pause(); } };
  players.add(me);

  /* ── the scene's data ── */
  const ready = fetch(url(`${name}.json`)).then((r) => r.json()).then(async (j) => {
    J = j; [IW, IH] = j.size; if (j.canary) FR = j.canary;
    if (!moving()) box9.style.background = `url("${MEDIA_URL(med.poster)}") center / cover no-repeat`;
    layout(true);
    /* ready once the poster has arrived (as the old plate's decode): the boot veil waits for the painted room */
    await new Promise((res) => { const i = new Image(); i.onload = i.onerror = res; i.src = MEDIA_URL(med.poster); });
    if (name === ROOM && !started) { makePlayer(); if (player) { started = true; player.start(); if (!visible) player.pause(); } }   // the room: at once, stays mounted
    return true;
  }).catch((e) => { console.warn("living painting", name, e); return false; });

  /* ── layout: the clip's 9:16 box at the screen's full width, centred vertically (full height on a screen wider than
     9:16); the json's painting box inside it. Whole px, so the bars' edges are crisp ── */
  let lkey = "";
  function layout(force) {
    const W = root.clientWidth, H = root.clientHeight; if (!W || !H) return;
    const k = [W, H, J ? 1 : 0].join(); if (k === lkey && force !== true) return; lkey = k;
    /* json `zoom` (the room: 720/650, its door jambs off the screen's sides): only into the empty band above the picture,
       its bottom edge stays where it was (the bottom panel keeps its strip); a screen with no band above: no zoom */
    const v0 = Math.min(W, H * 9 / 16), h0 = v0 * 16 / 9, y0 = (H - h0) / 2, zk = Math.max(1, Math.min((J && J.zoom) || 1, (y0 + h0) / h0));
    const vw = v0 * zk, vh = vw * 16 / 9, vx = Math.round((W - vw) / 2), vy = Math.round(y0 + h0 - vh);
    /* the bands: top colour down to the picture, bottom colour from its end (the switch is hidden behind the picture); beside a
       picture on a wide screen the two blend top to bottom */
    root.style.background = `linear-gradient(${top} 0px,${top} ${vy}px,${bot} ${vy + vh}px,${bot} 100%)`;
    box ={ ax: vx + FR.x * vw, ay: vy + FR.y * vh, aw: FR.w * vw, ah: FR.h * vh, W, H, vy, vh };   // vy/vh: the clip's own box (the room's bottom panel sits under it)
    root.dispatchEvent(new Event("lv-layout"));
    Object.assign(art.style, { left: box.ax + "px", top: box.ay + "px", width: box.aw + "px", height: box.ah + "px" });
    Object.assign(stage.style, { left: -FR.x / FR.w * 100 + "%", top: -FR.y / FR.h * 100 + "%", width: 100 / FR.w + "%", height: 100 / FR.h + "%" });
    dpr = Math.min(devicePixelRatio || 1, 1.5);
    if (draws.length) { cv.width = Math.round(box.aw * dpr); cv.height = Math.round(box.ah * dpr); g2 = cv.getContext("2d"); }
  }
  addEventListener("resize", layout);

  /* ── the dolly: the whole picture scales about a point (compositor transforms only), a black veil at its end ── */
  let dol = { p: 0, x: .5, y: .5, v: 1 }, walk = [];
  const dollyAt = (p, ox, oy) => {
    const k = 1 + .6 * p * p * 1.6 + p * .6, cx = (box.W / 2 - box.ax - ox) * p * .9, cy = (box.H / 2 - box.ay - oy) * p * .9;
    return `translate3d(${cx.toFixed(2)}px, ${cy.toFixed(2)}px, 0) scale(${k.toFixed(4)})`;
  };
  function place() {
    const ox = dol.x * box.aw, oy = dol.y * box.ah;
    for (const n of [groups.plate, cv]) { n.style.transformOrigin = `${ox}px ${oy}px`; n.style.transform = dollyAt(dol.p, ox, oy); }
    veil.style.opacity = String(dol.v * Math.max(0, (dol.p - .55) / .45));
  }
  function dolly(x, y, dir, ms = 1050, v = 1) {
    dol.x = x; dol.y = y; dol.v = v; if (B.reduced) ms = Math.min(ms, 260);
    const from = dol.p, to = dir > 0 ? 1 : 0, at = (k) => from + (to - from) * (dir > 0 ? k * k * k * (k * (6 * k - 15) + 10) : ease(k));
    walk.forEach((a) => a.cancel()); walk = [];
    const ox = dol.x * box.aw, oy = dol.y * box.ah, N = 24, ps = Array.from({ length: N + 1 }, (_, i) => at(i / N));
    const anim = (n, fr) => { try { walk.push(n.animate(fr, { duration: ms, fill: "forwards", easing: "linear" })); } catch {} };
    if (root.animate && box.W) {
      for (const n of [groups.plate, cv]) { n.style.transformOrigin = `${ox}px ${oy}px`; anim(n, ps.map((p) => ({ transform: dollyAt(p, ox, oy) }))); }
      anim(veil, ps.map((p) => ({ opacity: dol.v * Math.max(0, (p - .55) / .45) })));
    }
    return new Promise((res) => setTimeout(() => { dol.p = to; place(); walk.forEach((a) => a.cancel()); walk = []; res(); }, ms));
  }

  /* ── the scenes' own drawing (onDraw) and DOM life (onTick): only while something asks for it ── */
  function frame(now) {
    const t = (now - t0) / 1000;
    for (const f of ticks) f(t, now);
    if (!draws.length || !J) return;
    if (!g2) layout(true);
    const { aw, ah } = box, c = g2; if (!c) return;
    c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, aw, ah); c.globalCompositeOperation = "lighter";
    const off = () => [0, 0], still = life === "static" || !!B.reduced;
    for (const f of draws) f(c, t, { aw, ah, off, S, still, flames: [] });
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  }
  function loop(now) { if (!running) return; frame(now); raf = requestAnimationFrame(loop); }
  function run(on) {
    on = on && visible && !document.hidden && (draws.length > 0 || ticks.length > 0);
    if (on === running) return; running = on;
    if (on) raf = requestAnimationFrame(loop); else cancelAnimationFrame(raf);
  }
  const onVis = () => run(true);
  document.addEventListener("visibilitychange", onVis);

  return {
    el: root, ready, layout: () => layout(true), dolly, imgs, groups, safeTop,
    /* a station: its scene has faded in over the room (station2/tarot2/sphere2 call go() then): only now the room pauses and
       its own player starts, so the room never stands still while it is still seen */
    go() { if (lazy && visible) play(); },
    setLife(level) { root.dataset.life = level; life = level; },
    prime() { if (lazy && med && med.poster) { const i = new Image(); i.src = MEDIA_URL(med.poster); } layout(); },
    warm() {}, cool() {},
    get json() { return J; }, get box() { return box; }, get life() { return life; }, get flames() { return []; },
    get dollied() { return dol.p > .5; }, get video() { return player ? player.front : null; }, get ended() { return false; },
    get player() { return player; },
    get bar() { return `linear-gradient(${top},${bot})`; },   // the scene cut's cover (a CSS background): the two band colours
    onDraw(f) { draws.push(f); run(true); }, onTick(f) { ticks.push(f); run(true); },
    toArt(cx, cy) { const r = root.getBoundingClientRect(); return { x: (cx - r.left - box.ax) / box.aw, y: (cy - r.top - box.ay) / box.ah }; },
    toScreen(x, y) { const r = root.getBoundingClientRect(); return { x: r.left + box.ax + x * box.aw, y: r.top + box.ay + y * box.ah }; },
    hitAt(x, y) {
      if (!J || x < 0 || y < 0 || x >= 1 || y >= 1) return null;
      return J.hotspots.find((h) => x >= h.x && x < h.x + h.w && y >= h.y && y < h.y + h.h) || null;
    },
    show() { visible = true; layout(); paint(); if (!lazy) play(); else makePlayer(); run(true); },   // the room: at once (Back)
    hide() { visible = false; run(false); if (player && started) player.pause(); if (fl) fl.pause(); if (fe) fe.pause(); },
    dispose() { if (fe) fe.dispose(); run(false); visible = false; removeEventListener("resize", layout); document.removeEventListener("visibilitychange", onVis); players.delete(me); if (player) player.destroy(); root.remove(); },
  };
}

/* /next: the room's candles breathe. One small warm radial-gradient glow per visible candle flame of room3 (found on its
   first frame, in the clip's 720x1280 px), each with its own slow random flicker of opacity and scale (Web Animations:
   transform + opacity only, on the compositor). Plain alpha: no blend mode, no blur filter, no video patch. The layer
   sits in the clip's stage right after the player, so it has the video's fit and dolly, above the video and under every
   control; it pauses with the room. Reduced motion: the glows stay, still. */
const FLAMES = [   // x, y (clip px), glow diameter (clip px)
  [47, 486, 40], [64, 490, 30], [361, 446, 34], [654, 446, 36], [540, 499, 32], [114, 599, 28], [129, 599, 28],
  [76, 660, 46], [104, 688, 34], [527, 663, 30], [514, 673, 24], [636, 739, 30], [366, 872, 40], [257, 632, 30],
  [269, 642, 24], [281, 649, 20]];
function candles(B) {
  const el = document.createElement("div"); el.className = "lv-flames";
  el.style.cssText = "position:absolute;inset:0;pointer-events:none;overflow:hidden";
  const anims = [], rnd = (a, b) => a + Math.random() * (b - a);
  for (const [x, y, d] of FLAMES) {
    const g = document.createElement("i"), w = d / 720 * 100, h = d / 1280 * 100;
    g.style.cssText = `position:absolute;left:${x / 7.2 - w / 2}%;top:${y / 12.8 - h * .62}%;width:${w}%;height:${h}%;border-radius:50%;opacity:.6;` +
      "background:radial-gradient(closest-side,rgba(255,226,160,.62),rgba(255,180,90,.3) 42%,rgba(255,140,50,.1) 72%,rgba(255,120,40,0));will-change:transform,opacity";
    el.append(g);
    if (B.reduced || !g.animate) continue;
    const n = 7 + Math.floor(Math.random() * 4), kf = [];
    for (let i = 0; i <= n; i++) {
      const o = i === 0 || i === n ? .62 : rnd(.38, .9), s = i === 0 || i === n ? 1 : rnd(.86, 1.14);
      kf.push({ offset: i / n, opacity: o, transform: `scale(${s.toFixed(3)}, ${(s * rnd(.97, 1.06)).toFixed(3)})`, easing: "ease-in-out" });
    }
    const a = g.animate(kf, { duration: rnd(2600, 5200), iterations: Infinity, delay: -rnd(0, 4000) });
    a.pause(); anims.push(a);
  }
  const b = ballLight(B); el.append(b.el); if (b.anim) anims.push(b.anim);
  return { el, play() { anims.forEach((a) => a.play()); }, pause() { anims.forEach((a) => a.pause()); } };
}

/* /next: the crystal ball's own light in the warm room, so it no longer looks cut out: a soft violet halo around the ball
   (clear in the middle, so the ball keeps its own colours; it starts just inside the ball's edge and softens it), a very
   faint violet sheen on the pedestal's top rim and a faint pool on the rug below it. Radial gradients and plain alpha only
   (no blur, filter or blend), in the candles' layer (the clip's fit and dolly, under every label and tap area; the room
   only, paused with it). One slow breath for all three: opacity 1 -> .88 -> 1 over 6 s. Reduced motion: still.
   Measured on room3's poster (clip px 720x1280): the ball's centre 377,628, radius 54; the rim 376,689; the foot 376,836 */
const BALL = [   // centre x, y, width, height (clip px), gradient
  [377, 628, 250, 250, "rgba(176,120,255,0) 0%,rgba(176,120,255,0) 40%,rgba(170,110,255,.32) 46%,rgba(150,90,240,.16) 61%,rgba(130,70,230,.05) 80%,rgba(120,60,220,0) 100%"],
  [376, 689, 140, 22, "rgba(196,150,255,.22),rgba(170,120,250,.1) 55%,rgba(150,100,240,0)"],
  [376, 836, 210, 46, "rgba(170,120,255,.13),rgba(150,100,240,.06) 55%,rgba(130,80,230,0)"]];
function ballLight(B) {
  const el = document.createElement("div"); el.className = "lv-ball";
  el.style.cssText = "position:absolute;inset:0;pointer-events:none";
  for (const [x, y, w, h, grad] of BALL) {
    const g = document.createElement("i");
    g.style.cssText = `position:absolute;left:${(x - w / 2) / 7.2}%;top:${(y - h / 2) / 12.8}%;width:${w / 7.2}%;height:${h / 12.8}%;border-radius:50%;background:radial-gradient(closest-side,${grad})`;
    el.append(g);
  }
  if (B.reduced || !el.animate) return { el, anim: null };
  const anim = el.animate([{ opacity: 1 }, { opacity: .88 }, { opacity: 1 }], { duration: 6000, iterations: Infinity, easing: "ease-in-out" });
  anim.pause(); return { el, anim };
}

/* /next: the white owl's feathers. In the owl loop (owl.<hash>.mp4, media.js room.loops) the owl spreads its wings at
   about 4.2 s and folds them by 5 s; then a few small white feathers come loose from the wings, are tossed a little
   outward by the beat, fall swaying like a leaf and fade away in the air before they land. Measured on that clip (720x1280
   clip px): the left wing about 495-540 x 235-280, the right wing 590-665 x 195-250, the branch at y 300. The layer sits in
   the clip's stage with the candles (the video's fit and dolly, under every control, no pointer events). The clip's time
   is read from the player's front video (room-player.js tags each element with its clip: dataset.clip) ten times a second
   while the room plays; once per play-through of the clip. Transform + opacity only (Web Animations, on the compositor).
   Reduced motion, Data Saver, the poster: no video, so no feathers. */
const OWL_CLIP = /\/owl(-a)?\.[0-9a-f]+\.mp4$/, OWL_AT = [4.15, 4.75];   // the window in which the wings open (s)
const WINGS = [   // spawn box (clip px): x0, y0, x1, y1, outward direction
  [495, 235, 540, 280, -1], [590, 195, 665, 250, 1]];
const FEATHER = "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 32">' +
  '<path d="M6.2 1C10.4 5.6 11.6 13.4 10 20.6 9 25 7.6 27.6 6.2 29.4 4.7 27.7 3.3 25.1 2.3 20.9.6 13.6 1.9 5.9 6.2 1z" fill="#fff6ea" fill-opacity=".93"/>' +
  '<path d="M3 12.5l2.6 1.6M8.9 10.6l-2.5 1.8M2.6 18.4l3.1 1.5M9.6 17l-3 1.9" stroke="#d9c6b0" stroke-opacity=".55" stroke-width=".5"/>' +
  '<path d="M6.1 31.2L6.3 3" stroke="#cdb79f" stroke-opacity=".8" stroke-width=".6" stroke-linecap="round"/></svg>');
function feathers(B, getPlayer) {
  const el = document.createElement("div"); el.className = "lv-feathers";
  el.style.cssText = "position:absolute;inset:0;pointer-events:none;overflow:hidden";
  const live = new Set(), rnd = (a, b) => a + Math.random() * (b - a);
  let timer = 0, done = false, lastT = 0;
  function one(wing, delay) {
    const [x0, y0, x1, y1, dir] = wing, x = rnd(x0, x1), y = rnd(y0, y1), len = rnd(16, 23), k = (el.clientWidth || 720) / 720;
    const f = document.createElement("i");
    f.style.cssText = `position:absolute;left:${x / 7.2}%;top:${y / 12.8}%;width:${len * 12 / 32 / 7.2}%;height:${len / 12.8}%;` +
      `background:url("${FEATHER}") center / 100% 100% no-repeat;opacity:0;will-change:transform,opacity`;
    el.append(f);
    /* tossed outward and a touch up by the wingbeat, then falling and swaying side to side, the tilt following the sway,
       slower as it goes (air), fading out and shrinking a little on the way down: gone well above the floor */
    const fall = rnd(130, 230), sway = rnd(9, 17), push = dir * rnd(14, 34), spin = rnd(-30, 30), N = 9, kf = [];
    for (let i = 0; i <= N; i++) {
      const p = i / N, ph = p * Math.PI * rnd(2.6, 3.2), up = p < .15 ? -10 * Math.sin(p / .15 * Math.PI / 2) : 0;
      const dx = push * Math.min(1, p / .25) + Math.sin(ph) * sway * Math.min(1, p * 3), dy = up + fall * Math.pow(p, 1.25);
      const rot = spin + Math.cos(ph) * 38 * Math.min(1, p * 3), sc = 1 - .3 * p;
      const op = p === 0 ? 0 : p < .1 ? .95 * p / .1 : p < .5 ? .95 : .95 * Math.max(0, 1 - (p - .5) / .5);
      kf.push({ offset: p, opacity: +op.toFixed(3), transform: `translate(${(dx * k).toFixed(1)}px,${(dy * k).toFixed(1)}px) rotate(${rot.toFixed(1)}deg) scale(${sc.toFixed(3)})` });
    }
    const a = f.animate(kf, { duration: rnd(2600, 3800), delay, easing: "linear", fill: "both" });
    live.add(a); a.onfinish = a.oncancel = () => { live.delete(a); f.remove(); };
  }
  function burst() {
    const n = 5 + Math.floor(Math.random() * 3);
    for (let i = 0; i < n; i++) one(WINGS[i % 2 === 0 ? 1 : 0], i * rnd(70, 130));   // the right wing (nearer, wider) a little more often
  }
  function check() {
    const p = getPlayer(), v = p && p.front; if (!v || v.paused || !OWL_CLIP.test(v.dataset.clip || "")) { done = false; return; }
    const t = v.currentTime;
    if (t < lastT || t < OWL_AT[0] - .5) done = false;   // a new play-through (the clip replayed or came round again)
    lastT = t;
    if (!done && t >= OWL_AT[0] && t <= OWL_AT[1]) { done = true; burst(); }
  }
  const ok = () => !B.reduced && !!el.animate;
  return {
    el,
    play() { if (!ok()) return; live.forEach((a) => a.play()); clearInterval(timer); timer = setInterval(check, 100); },
    pause() { clearInterval(timer); timer = 0; live.forEach((a) => a.pause()); },
    dispose() { clearInterval(timer); live.forEach((a) => a.cancel()); },
    burst,   // the checks (scripts) call it directly
  };
}

/* the visible area changes without a window resize (the browser's toolbar, a zoom, the keyboard, a turn): one listener for the page turns
   a change of the visual viewport into the "resize" every scene and station already follows (layout, medallions, the reading's top) */
if (typeof window !== "undefined" && window.visualViewport && !window.__vvResize) {
  window.__vvResize = true; const v = window.visualViewport; let key = "", raf = 0;
  const now = () => [innerWidth, innerHeight, v.width, v.height, v.offsetTop, v.scale].map((x) => Math.round(x * 10)).join();
  addEventListener("resize", () => { key = now(); });
  const go = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(() => { const k = now(); if (k !== key) { key = k; dispatchEvent(new Event("resize")); } }); };
  v.addEventListener("resize", go); v.addEventListener("scroll", go); addEventListener("orientationchange", () => setTimeout(go, 120));
}

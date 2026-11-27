/* A living painting (the room, Medea's stations): poster, an intro played once (FULL only), then its rest picture
   (held last frame + hd still) LIVES - no frame may look stopped (owner, 2026-11-27):
   - actors (json actors, scripts/actor_patch.py): behaviour patches that start and end on the rest pose, masked; one
     scheduler each: idle (or the plate) 2-8 s, a weighted pick preloaded meanwhile, a hard cut on the shared pose (a
     3-frame fade only for a measured mismatch); a tap can ask for one;
   - code life: flame light on the walls, floor mist, dust, the room's moonbeam, clouds and tonight's moon phase, every
     60-120 s a candle snuffed and relit or a shadow past the window, rare creaks and whispers (sound.js);
   - the tilt (askTilt on iOS) moves the painting 6 px at most, pinned things with it.
   LITE: fewer particles, no tilt, no actors; static: calm. All paused while hidden. Room framing: coverBox; a station:
   the screen's width, the band below filled by drawExt. */

const clamp = (v, a = -1, b = 1) => Math.max(a, Math.min(b, v));
const rnd = (a, b) => a + Math.random() * (b - a);

function sprite(stops, size = 128) {
  const c = document.createElement("canvas"); c.width = c.height = size; const g = c.getContext("2d"), r = size / 2;
  const gr = g.createRadialGradient(r, r, 0, r, r, r); stops.forEach(([o, col]) => gr.addColorStop(o, col)); g.fillStyle = gr; g.fillRect(0, 0, size, size); return c;
}

/* the top inset in px: --ch-top (status bar, cutout, Telegram's header; kept live by main.js) */
let tp = null;
export function safeTop() {
  if (typeof document === "undefined") return 0;
  if (!tp || !tp.isConnected) { tp = document.createElement("i"); tp.style.cssText = "position:fixed;left:0;top:0;width:0;height:0;visibility:hidden;pointer-events:none;padding-top:var(--ch-top,0px)"; document.body.append(tp); }
  return parseFloat(getComputedStyle(tp).paddingTop) || 0;
}

/* the phone's tilt: Telegram's DeviceOrientation (8.0) or the browser's event; the rest position follows the hand
   slowly. iOS Safari: only once askTilt() was granted inside a touch (asked once; a refusal is final) */
const tgTilt = (tg) => !!(tg && tg.DeviceOrientation && tg.isVersionAtLeast && tg.isVersionAtLeast("8.0") && tg.initData);
let tiltOK = false, asked = false;
export function askTilt(B) {
  const D = typeof DeviceOrientationEvent !== "undefined" ? DeviceOrientationEvent : null;
  if (asked || !D || typeof D.requestPermission !== "function" || tgTilt(B && B.tg)) return;
  asked = true;
  try { D.requestPermission().then((s) => { if (s === "granted") { tiltOK = true; dispatchEvent(new Event("lv-tilt")); } }, () => {}); } catch {}
}
export function tilt(B, onTilt) {
  const tg = B.tg; let base = null, stop = () => {};
  const feed = (beta, gamma) => {
    if (base == null) base = [beta, gamma];
    base[0] += (beta - base[0]) * .01; base[1] += (gamma - base[1]) * .01;
    onTilt(clamp((gamma - base[1]) / .3), clamp((beta - base[0]) / .3));
  };
  try {
    if (tgTilt(tg)) {
      const h = () => { const d = tg.DeviceOrientation; if (d.isStarted && d.beta != null) feed(d.beta, d.gamma); };
      tg.onEvent("deviceOrientationChanged", h); tg.DeviceOrientation.start({ refresh_rate: 40 });
      stop = () => { try { tg.DeviceOrientation.stop(); tg.offEvent("deviceOrientationChanged", h); } catch {} };
    } else if (typeof DeviceOrientationEvent !== "undefined" && (typeof DeviceOrientationEvent.requestPermission !== "function" || tiltOK)) {
      const h = (e) => { if (e.beta != null && e.gamma != null) feed(e.beta * Math.PI / 180, e.gamma * Math.PI / 180); };
      addEventListener("deviceorientation", h); stop = () => removeEventListener("deviceorientation", h);
    }
  } catch {}
  return () => stop();
}

/* one intro decodes at a time (a weak phone): a painting whose intro starts playing pauses the others' intros */
const paintings = new Set();

/* the moon's shadow tonight on a disc at (x, y) radius r: f = the lit fraction, wax: lit on the right */
function phaseShade(c, x, y, r, f, wax, col) {
  if (f > .97) return;
  const k = 1 - 2 * f; c.save(); c.translate(x, y); if (!wax) c.scale(-1, 1);
  c.beginPath(); c.arc(0, 0, r, -Math.PI / 2, Math.PI / 2, true); c.ellipse(0, 0, Math.abs(k) * r + .01, r, 0, Math.PI / 2, -Math.PI / 2, k > 0);
  c.fillStyle = col; c.globalAlpha = .9; c.filter = "blur(.6px)"; c.fill(); c.restore();
}

/* lazy: a station's video comes on its first show() or warm() (the finger on its object in the room) */
export function createLiving({ B, V, name, life, host, conn = "ok", camera = true, lazy = false, cover = false, sound = null }) {
  const el = B.el, url = (f) => new URL(`./room2/${f}?v=${V}`, import.meta.url).href;
  const root = el("div", "lv"); root.dataset.life = life; root.setAttribute("aria-hidden", "true");
  const bgImg = el("img", "lv-bg"), art = el("div", "lv-art"), lq = el("img", "lv-lq"), plate = el("img", "lv-plate"), last = el("img", "lv-last");
  bgImg.alt = lq.alt = plate.alt = last.alt = ""; plate.decoding = "async";
  bgImg.src = lq.src = url(`${name}/plate-lq.webp`); plate.src = url(`${name}/plate.webp`);
  const groups = { plate: el("div", "lv-g") };
  groups.plate.append(lq, plate, last);
  art.append(groups.plate);
  const cv = el("canvas", "lv-fx");
  art.append(cv);
  root.append(bgImg, art);
  host.append(root);

  let J = null, IW = 941, IH = 1672, box = { ax: 0, ay: 0, aw: 1, ah: 1 }, base = null, par = -.15;
  let ext = null, vig = null, vA = 0, lift = 0;
  let ground = null, GH = 0, groundOk = false;
  const draws = [], ticks = [], pins = [];
  let dpr = 1, g2 = null, flames = [], motes = [], running = false, raf = 0, t0 = performance.now(), visible = false, shown = false;
  let painted = false, warmed = false, yielded = false, done = false;
  const me = {
    yield() { if (base && !base.paused) { base.pause(); yielded = true; } },
    resume() { if (yielded) { yielded = false; if (running) playVideos(true); } },
  };
  paintings.add(me);
  const S = { light: sprite([[0, "rgba(255,176,92,.9)"], [.25, "rgba(255,140,60,.38)"], [1, "rgba(255,120,40,0)"]]),
    violet: sprite([[0, "rgba(206,150,255,.85)"], [.4, "rgba(150,90,240,.3)"], [1, "rgba(120,60,220,0)"]]),
    cold: sprite([[0, "rgba(220,230,255,.8)"], [.35, "rgba(170,190,255,.22)"], [1, "rgba(150,170,255,0)"]]),
    dot: sprite([[0, "rgba(255,236,190,1)"], [.3, "rgba(255,214,150,.55)"], [1, "rgba(255,200,120,0)"]], 32),
    star: sprite([[0, "rgba(255,255,255,1)"], [.18, "rgba(220,230,255,.75)"], [1, "rgba(200,210,255,0)"]], 32),
    mist: sprite([[0, "rgba(150,160,192,.5)"], [.6, "rgba(130,140,175,.18)"], [1, "rgba(120,130,170,0)"]], 64) };

  /* ── the scene's data and layers ── */
  const ready = fetch(url(`${name}.json`)).then((r) => r.json()).then(async (j) => {
    J = j; [IW, IH] = j.size;
    if (j.video) { par = 1;
      root.classList.add("lv-video"); ext = el("canvas", "lv-ext"); vig = el("div", "lv-vig"); art.after(ext, vig); }
    if (j.floor) {
      GH = j.floor.h; ground = el("img", "lv-ground"); ground.alt = ""; ground.decoding = "async"; ground.draggable = false;
      ground.style.height = GH * 100 + "%"; ground.onload = () => { groundOk = true; drawExt(); };
      ground.src = url(`${name}/${j.floor.file}`); groups.plate.append(ground);
    }
    setLife(life, true);
    layout();
    await (plate.decode ? plate.decode() : new Promise((res, rej) => { plate.onload = res; plate.onerror = rej; }));
    art.classList.add("loaded"); drawExt(); moonBuild();
    requestAnimationFrame(() => { painted = true; if (!lazy) hdLoad(); baseVideo(wantVideo()); if (running) playVideos(true); });
    return true;
  }).catch((e) => { console.warn("living painting", name, e); return false; });

  /* ── layout: cover the host (contain when cover would hide over a fifth: desktop, landscape) ── */
  let lkey = "";
  function layout(force) {
    const W = root.clientWidth, H = root.clientHeight; if (!W || !H) return;
    const vv = window.visualViewport, k = [W, H, IW, IH, J ? 1 : 0, root.dataset.life, Math.round(safeTop()), vv ? Math.round(vv.offsetTop) : 0].join();
    if (k === lkey && force !== true) return; lkey = k;
    let s = Math.max(W / IW, H / IH);
    if (1 - W / (IW * s) > .22 || 1 - H / (IH * s) > .22) s = Math.min(W / IW, H / IH);
    s *= 1.03;
    if (J && J.video) s = Math.min(W / IW, H / IH * 1.1) * 1.015;
    let aw = IW * s, ah = IH * s; box = { ax: (W - aw) / 2, ay: (H - ah) / 2, aw, ah, W, H };
    if (J && J.pin === "top") {
      const v = window.visualViewport, H0 = H, vt = v ? Math.min(Math.max(0, v.offsetTop), H0) : 0;
      const ys = Object.values(J.signs || {}).map((p) => p[1]), top0 = J.ringTop != null ? J.ringTop * ah : (ys.length ? Math.min(...ys) : 0) * ah - (J.medal || 0) * aw;
      const st = vt + safeTop(), medTop = ys.length ? Math.min(...ys) * ah - (J.medal || 0) * aw : top0;
      const want = Math.max(st + 10 - top0, st + (J.pinClear || 0) - medTop);
      box.ay = ah > H0 ? want : Math.max(0, want);
    }
    else if (J && J.video && cover && H / W > IH / IW) ({ aw, ah } = Object.assign(box, coverBox(W, H)));
    else if (J && J.video && ah < H) box.ay = Math.min(lift, H - ah);
    vA = Math.max(0, Math.min(6, aw * .009, Math.min(-box.ax, box.ax + aw - W) - aw * .0027));
    Object.assign(art.style, { left: box.ax + "px", top: box.ay + "px", width: aw + "px", height: ah + "px" });
    dpr = Math.min(devicePixelRatio || 1, root.dataset.life === "full" ? 1.5 : 1);
    cv.width = Math.round(aw * dpr); cv.height = Math.round(ah * dpr); g2 = cv.getContext("2d");
    if (sh) { sh.width = Math.max(1, Math.round(shR.w * aw)); sh.height = Math.max(1, Math.round(shR.h * ah)); }
    drawExt();
  }
  /* cover (the room): the screen's height, the sides cropped only as far as every hotspot stays whole */
  function coverBox(W, H) {
    const hs = J.hotspots || [], x0 = hs.length ? Math.min(...hs.map((h) => h.x)) : 0, x1 = hs.length ? Math.max(...hs.map((h) => h.x + h.w)) : 1;
    const s = Math.max(W / IW * 1.015, Math.min(H / IH, (W - 8) / ((x1 - x0) * IW)));
    const aw = IW * s, ah = IH * s, ax = Math.min(0, Math.max(W - aw, W / 2 - (x0 + x1) / 2 * aw));
    return { ax, ay: 0, aw, ah };
  }
  /* above and below a width-fitted video: its edges mirrored, blurred and darkened (CSS), melting into the picture */
  function drawExt() {
    if (!ext || !plate.naturalWidth || !box.W) return;
    const { W, H, ax, ay, aw, ah } = box, k = .25, c = ext.getContext("2d"), gh = groundOk ? ah * GH : 0, top = Math.max(0, ay), bot = Math.max(0, H - ay - ah - gh), r = IH / ah;
    const o = 16;
    ext.width = Math.ceil((W + 2 * o) * k); ext.height = Math.ceil((H + 2 * o) * k); c.setTransform(k, 0, 0, k, o * k, o * k);
    const P0 = last.classList.contains("on") && last.naturalWidth ? last : plate;
    const cs = Math.max(W / IW, H / IH) * 1.1; c.drawImage(P0, (W - IW * cs) / 2, (H - IH * cs) / 2, IW * cs, IH * cs);
    c.drawImage(P0, ax, ay, aw, ah); if (gh) c.drawImage(ground, ax, ay + ah, aw, gh);
    if (top && !cover && J.video) { c.fillStyle = "#0b0810"; c.fillRect(-o, -o, W + 2 * o, top + o + 2); }
    else if (top) { c.save(); c.translate(0, ay); c.scale(1, -1); c.drawImage(P0, 0, 0, IW, Math.min(IH, (top + 8) * r), ax, 0, aw, Math.min(ah, top + 8)); c.restore(); }
    if (bot && gh) { c.save(); c.translate(0, ay + ah + gh); c.scale(1, -1); const h = Math.min(gh, bot + 8), q = ground.naturalHeight / gh;
      c.drawImage(ground, 0, ground.naturalHeight - h * q, ground.naturalWidth, h * q, ax, -h, aw, h); c.restore(); }
    else if (bot) { c.save(); c.translate(0, ay + ah); c.scale(1, -1); const h = Math.min(ah, bot + 8); c.drawImage(P0, 0, IH - h * r, IW, h * r, ax, -h, aw, h); c.restore(); }
    const f = Math.max(24, ah * .05), m = `linear-gradient(to bottom, ${top ? `#000 0, #000 ${top + o}px, transparent ${top + o + f}px` : "transparent 0"}, transparent ${H + o - bot - f}px, ${bot ? `#000 ${H + o - bot}px, #000 100%` : "transparent 100%"})`;
    ext.style.webkitMaskImage = ext.style.maskImage = top || bot ? m : "linear-gradient(transparent, transparent)";
    const P = "7,5,12";
    const st = safeTop(), hi = top ? `rgba(${P},.62) 0, rgba(${P},.12) ${top}px, rgba(${P},0) ${top + f}px`
      : cover ? `rgba(${P},.42) 0, rgba(${P},.14) ${st}px, rgba(${P},0) ${st + 28}px` : `rgba(${P},.4) 0, rgba(${P},.14) ${Math.min(st, 72)}px, rgba(${P},0) ${Math.min(90, st + 18)}px`;
    vig.style.background = `linear-gradient(to bottom, ${hi}, rgba(${P},0) ${Math.max(top + f, H - bot - f)}px, rgba(${P},.12) ${H - bot}px, rgba(${P},.62) ${H}px), radial-gradient(ellipse at 50% 50%, rgba(${P},0) 60%, rgba(${P},.32))`;
  }
  addEventListener("resize", layout);

  /* ── life: the light, the particles, the intro ── */
  let mist = [], beam = [], clouds = [], smoke = [];
  function setLife(level, first) {
    if (!first && root.dataset.life === level) return; root.dataset.life = level; life = level;
    if (!J) return;
    const src = J.flames && J.flames.length ? J.flames : (J.life && J.life.flames) || [], room = src === J.flames;
    const all = src.map((f, i) => ({ ...f, i })).sort((a, b) => b.s - a.s);
    flames = (level === "full" ? all : all.slice(0, 6)).map((f, i) => ({ ...f, ph: Math.random() * 100, sp: .8 + Math.random() * .5,
      k: 1, o: 1, a: room ? 1 : .55, R: room ? 9 : 4 }));
    const q = level === "full" ? 1 : level === "lite" ? .4 : 0;
    motes = Array.from({ length: Math.round((room ? 34 : 16) * q) }, () => ({ x: .08 + Math.random() * .84, y: .2 + Math.random() * .75, ph: Math.random() * 6.3, sp: .004 + Math.random() * .006, r: .6 + Math.random() * 1.2 }));
    mist = Array.from({ length: Math.round(7 * q) }, (_, i) => ({ x: Math.random(), y: rnd(.8, .97), w: rnd(.4, .75), sp: rnd(.004, .01) * (i % 2 ? 1 : -1), ph: rnd(0, 6.3) }));
    beam = cover && J.moon ? Array.from({ length: Math.round(16 * q) }, () => ({ u: Math.random(), v: Math.random(), sp: rnd(.006, .016), ph: rnd(0, 6.3) })) : [];
    clouds = J.moon ? [0, 1].map((i) => ({ u: -1.6 + i * 1.7, sp: rnd(.035, .06), y: rnd(-.7, .7), s: rnd(.9, 1.4) })) : [];
    baseVideo(wantVideo()); lifeSync();
    if (running) playVideos(true);
    if (level !== "full") aStop(); else aGo();
  }
  /* a scene's intro: once (until done). LITE / Data Saver / reduced motion: never */
  function wantVideo() {
    if (!(painted && life === "full" && conn !== "save" && !B.reduced)) return false;
    return !done && (!lazy || shown || warmed);
  }
  /* the intro over its poster: shown from its first presented frame (the poster is that frame: no flash, no jump) */
  function baseVideo(on) {
    if (!J || !J.video || !!base === on) return;
    if (!on) { release(base); base = null; yielded = false; for (const o of paintings) if (o !== me) o.resume(); return; }
    if (done) return;
    const v = base = video(`${name}/${J.video.file}`, ""); v.className = "lv-base";
    v.addEventListener("playing", lastSrc, { once: true });
    v.addEventListener("ended", () => finish(v));
    v.addEventListener("waiting", () => setTimeout(() => { if (v.classList.contains("on") && v.readyState < 3) finish(v); }, 1500));
    const on1 = () => { if (base === v) v.classList.add("on"); };
    v.addEventListener("playing", () => (v.requestVideoFrameCallback ? v.requestVideoFrameCallback(on1) : on1()), { once: true });
    v.addEventListener("playing", () => { if (base === v) for (const o of paintings) if (o !== me) o.yield(); });
    base.addEventListener("error", () => finish(v), true);
    floor().after(base);
  }
  /* the sharp plate (json hd): over = a cinemagraph still ABOVE the video and the held frame, else a plate under it */
  let hd = null, hdP = null;
  function hdLoad() {
    if (hd || !J || !J.hd || conn === "save" || life === "static") return;
    hd = el("img", "lv-hd"); hd.alt = ""; hd.decoding = "async"; hd.draggable = false;
    hdP = new Promise((res) => {
      hd.onload = () => (hd.decode ? hd.decode() : Promise.resolve()).then(() => hd.classList.add("on"), () => hd.classList.add("on")).then(res);
      hd.onerror = () => { hd.remove(); res(); }; });
    if (J.hd.over) last.after(hd); else plate.after(hd);
    hd.src = url(`${name}/${J.hd.file}`);
  }
  const floor = () => (hd && J.hd && !J.hd.over && hd.isConnected ? hd : plate);
  /* the intro is over (or left): its last frame is the rest picture, the decoder goes, the actors take over */
  const lastSrc = () => { if (J.video.last && !last.src) { last.decoding = "async"; last.src = url(`${name}/${J.video.last}`); } };
  function finish(v) {
    if (base !== v) return;
    done = true; lastSrc();
    const f = J.video.fade * 1e3 || 0;   // frozen_rest.py: the intro's end cross-fades into a clean rest (no smoke held)
    const hold = () => { if (base !== v) return; last.style.transition = f ? `opacity ${f}ms` : ""; last.classList.add("on"); drawExt(); lifeSync(); setTimeout(() => requestAnimationFrame(() => { if (base !== v) return; release(base); base = null; yielded = false; for (const o of paintings) if (o !== me) o.resume(); aGo(); }), f); };
    const decoded = () => (last.decode ? last.decode() : Promise.resolve()).then(hold, hold);
    if (!J.video.last) return hold();
    if (last.complete && last.naturalWidth) decoded();
    else last.addEventListener("load", decoded, { once: true });
  }
  function holdLast() {
    if (!J.video.last || last.classList.contains("on")) return;
    lastSrc();
    const on = () => { if (done && !base) { last.classList.add("on"); drawExt(); } };
    if (last.complete && last.naturalWidth) on(); else last.addEventListener("load", on, { once: true });
  }
  /* a video let go: its decoder goes now (sources out, load()) */
  function release(v) {
    try { v.pause(); v.querySelectorAll("source").forEach((x) => x.remove()); v.removeAttribute("src"); v.load(); } catch {}
    v.remove();
  }
  function video(n, dir = "") {
    const v = document.createElement("video"); v.muted = true; v.loop = false; v.playsInline = true; v.preload = "auto"; v.setAttribute("muted", ""); v.setAttribute("playsinline", "");
    v.disableRemotePlayback = true;
    const w = document.createElement("source"); w.src = url(`${dir}${n}.webm`); w.type = 'video/webm; codecs="vp9"';
    const m = document.createElement("source"); m.src = url(`${dir}${n}.mp4`); m.type = "video/mp4";
    v.append(w, m); return v;
  }
  /* held until go(), which plays at once (a paused video may have loaded nothing: iOS, cellular) */
  let held = false;
  function go() { held = false; if (running) playVideos(true); }
  /* a refused play() (iOS Low Power) or no frame in 5 s: the rest picture */
  function playVideos(on) {
    if (!base || base.ended) return;
    if (on && held) return;
    if (on) { yielded = false; const v = base, p = v.play(); if (p && p.catch) p.catch((e) => { if (e.name !== "AbortError") finish(v); });
      setTimeout(() => { if (running && !held && !yielded && !v.classList.contains("on")) finish(v); }, 5000); }
    else { base.pause(); for (const o of paintings) if (o !== me) o.resume(); }
  }

  /* ── actors (actor_patch.py): shown from a real frame, hidden at the cut; error/stall/refusal: dropped; <= 2 videos play ── */
  const acts = [], stats = { swaps: [], ends: [], events: [] };
  let actHost = null, mc = null; const mk = new Map();
  const aOK = () => running && done && !base && J && J.actors && life === "full" && conn !== "save" && !B.reduced;
  function aGo() {
    if (!aOK()) return;
    if (!actHost) { actHost = el("div", "lv-acts"); groups.plate.append(actHost); for (const [id, A] of Object.entries(J.actors)) acts.push({ id, A }); }
    for (const a of acts) if (!a.on && !a.dead) { a.on = true; rest(a, true); }
  }
  function clear(a) {
    a.on = false; clearTimeout(a.t); a.t = 0;
    for (const v of [a.cur, a.pend, a.nxt && a.nxt.v]) if (v) { v.style.transition = "none"; v.classList.remove("on"); release(v); }
    a.cur = a.pend = a.nxt = a.q = null;
  }
  const aStop = () => acts.forEach(clear), drop = (a) => { clear(a); a.dead = true; };
  function pick(a) {
    const b = a.A.b, ks = Object.keys(b).filter((k) => k !== "idle"); if (!ks.length) return b.idle ? "idle" : null;
    let r = Math.random() * ks.reduce((s, k) => s + (b[k].w || 1), 0);
    for (const k of ks) if ((r -= b[k].w || 1) < 0) return k; return ks[0];
  }
  function prep(a, k) {
    const b = a.A.b[k], v = video(`${name}/${b.file}`), [x, y, w, h] = b.box; v.className = "lv-act";
    Object.assign(v.style, { left: x * 100 + "%", top: y * 100 + "%", width: w * 100 + "%", height: h * 100 + "%" });
    if (b.mask !== false && b.rms) { const m = url(`${name}/${b.file}-m.webp`); v.style.webkitMaskImage = v.style.maskImage = `url("${m}")`;
      if (window.__lvMeasure && !mk.has(b.file)) mk.set(b.file, Object.assign(new Image(), { src: m })); }
    if (b.blend) v.style.transition = `opacity ${Math.round(b.blend * 1000 / 24)}ms linear`;
    actHost.append(v); return { k, v };
  }
  function rest(a, first) {
    a.mode = "rest"; const ms = first ? rnd(600, 2600) : rnd(2000, 8000); a.until = performance.now() + ms;
    if (!a.nxt) { const k = pick(a); if (k && k !== "idle") a.nxt = prep(a, k); }
    if (a.A.b.idle) return play(a, "idle");
    if (a.cur) { const o = a.cur; a.cur = null; o.classList.remove("on"); setTimeout(() => release(o), 200); }   // the cut
    a.t = setTimeout(() => { a.t = 0; if (a.on) act(a); }, ms);
  }
  function act(a) { a.mode = "act"; const k = (a.nxt && a.nxt.k) || pick(a); if (k) play(a, k); }
  function next(a) {
    if (a.q) { const k = a.q; a.q = null; a.mode = "act"; return play(a, k); }
    if (a.mode === "rest" && a.k === "idle" && performance.now() < a.until) return play(a, "idle");
    if (a.mode === "rest") return act(a);
    rest(a);
  }
  const playing = () => [...document.querySelectorAll("video")].filter((x) => !x.paused && !x.ended).length;
  function play(a, k) {
    clearTimeout(a.t); a.t = 0;
    if (playing() >= 2) { a.t = setTimeout(() => { a.t = 0; if (a.on) act(a); }, 3000); return; }
    a.k = k;
    const n = a.nxt && a.nxt.k === k ? a.nxt : prep(a, k), v = n.v, b = a.A.b[k]; if (a.nxt === n) a.nxt = null;
    if (a.pend && a.pend !== v) release(a.pend); a.pend = v;
    const bad = () => { if (a.on && (a.pend === v || a.cur === v)) drop(a); };
    const seen = () => { a.fr = performance.now(); if (a.cur === v && v.requestVideoFrameCallback) v.requestVideoFrameCallback(seen); };
    const show = () => { if (a.pend !== v) return; const o = a.cur; a.pend = null; v.classList.add("on"); a.cur = v; seen();
      if (window.__lvMeasure) stats.swaps.push({ id: a.id, k, from: o ? "clip" : "plate", rms: seam(v, b) });
      if (o && o !== v) requestAnimationFrame(() => release(o)); };
    v.addEventListener("playing", () => (v.requestVideoFrameCallback ? v.requestVideoFrameCallback(show)
      : v.addEventListener("timeupdate", function f() { if (v.currentTime > 0) { v.removeEventListener("timeupdate", f); v.ontimeupdate = () => { a.fr = performance.now(); }; show(); } })), { once: true });
    v.addEventListener("ended", () => { if (window.__lvMeasure) stats.ends.push({ id: a.id, k, rms: seam(v, b) }); if (a.cur === v && a.on) next(a); });
    v.addEventListener("error", bad, true); v.addEventListener("waiting", () => { if (a.cur === v) bad(); }); v.addEventListener("emptied", () => { if (a.cur === v) bad(); });
    setTimeout(() => { if (a.pend === v) bad(); }, 6000);
    if (a.on) v.play().catch(bad);
  }
  /* living_check's measure (window.__lvMeasure): RMS 0-255, rest picture vs a clip's frame in its box, by its mask */
  function seam(v, b) {
    try { const n = 32, c = mc || (mc = document.createElement("canvas")); c.width = n * 3; c.height = n; const x = c.getContext("2d", { willReadFrequently: true });
      const sm = (im, f) => { let s = 512, a = document.createElement("canvas"); a.width = a.height = s; const w = im.naturalWidth || im.videoWidth, h = im.naturalHeight || im.videoHeight;
        a.getContext("2d").drawImage(im, ...(f ? [b.box[0] * w, b.box[1] * h, b.box[2] * w, b.box[3] * h] : [0, 0, w, h]), 0, 0, s, s);
        while (s > n) { const d = document.createElement("canvas"); s /= 2; d.width = d.height = s; d.getContext("2d").drawImage(a, 0, 0, s, s); a = d; } return a; };   // halving: an area average (no aliasing)
      x.clearRect(0, 0, 3 * n, n); x.drawImage(sm(last.classList.contains("on") ? last : plate, 1), 0, 0); if (hd && J.hd.over && hd.classList.contains("on")) x.drawImage(sm(hd, 1), 0, 0);
      x.drawImage(sm(v), n, 0); const mi = mk.get(b.file), mo = mi && mi.complete; if (mo) x.drawImage(sm(mi), 2 * n, 0);
      const d = x.getImageData(0, 0, 3 * n, n).data; let s = 0, W = 0;
      for (let p = 0; p < n * n; p++) { const i = (Math.floor(p / n) * 3 * n + p % n) * 4, j = i + n * 4, w = mo ? d[i + 8 * n + 3] / 255 : 1;
        for (let q = 0; q < 3; q++) s += w * (d[i + q] - d[j + q]) ** 2; W += 3 * w; }
      return +Math.sqrt(s / Math.max(W, 1)).toFixed(1); } catch { return -1; }
  }

  /* ── a station's CSS life (json life): flame flicker, glow breath, motes; LITE less; static one calm glow ── */
  let lifeEl = null;
  const LIFE_MAX = { flames: 8, glows: 3, motes: 10 };
  function lifeBuild() {
    const L = J && J.life; if (lifeEl || !L) return;
    lifeEl = el("div", "lv-life"); lifeEl.setAttribute("aria-hidden", "true");
    const at = (x, y, w, k) => { const i = el("i", k); i.style.cssText = `left:${(x * 100).toFixed(2)}%;top:${(y * 100).toFixed(2)}%;width:${(w * 100).toFixed(2)}%`; lifeEl.append(i); return i; };
    (L.glows || []).slice(0, LIFE_MAX.glows).forEach((q, i) => { const e = at(q.x, q.y, q.r * 3.4, "lg " + q.kind); e.style.animationDelay = `${(-i * 2.3).toFixed(1)}s`; });
    const fl = (L.flames || []).slice(0, LIFE_MAX.flames);
    [fl.filter((f) => f.x < .5), fl.filter((f) => f.x >= .5)].filter((g) => g.length).forEach((g, i) => {
      const e = at(g.reduce((s, f) => s + f.x, 0) / g.length, g.reduce((s, f) => s + f.y, 0) / g.length, .38, "lh"); e.style.animationDelay = `${-i * 17}s`; });
    fl.forEach((f, i) => { const e = at(f.x, f.y, Math.max(.05, f.s * IH / IW * 5), "lf" + (i >= 4 ? " x" : ""));
      e.style.animationDuration = `${(.9 + (i * .37) % .9).toFixed(2)}s`; e.style.animationDelay = `${(-(i * .53) % 1.7).toFixed(2)}s`; });
    (L.motes || []).slice(0, LIFE_MAX.motes).forEach((m, i) => { const e = at(m.x, m.y, .007, "lm" + (i >= 3 ? " x" : "")); e.style.setProperty("--dx", `${(m.dx * 100).toFixed(1)}vw`); e.style.setProperty("--dy", `${(-m.dy * 100).toFixed(1)}vh`);
      e.style.animationDuration = `${m.t}s`; e.style.animationDelay = `${-m.d}s`; });
    groups.plate.append(lifeEl);
  }
  function lifeSync() {
    if (!J || !J.video || !J.life) return; lifeBuild();
    const calm = life === "static" || B.reduced, lite = !calm && life !== "full", on = calm || lite || done;
    lifeEl.dataset.mode = calm ? "calm" : lite ? "lite" : "alive"; lifeEl.classList.toggle("on", on); lifeEl.classList.toggle("off", !(running || calm));
  }

  /* ── the moon (json moon): tonight's phase (the room), clouds, a passing shadow: a small normal-blend canvas ── */
  let sh = null, shR = null, sky = "16,22,46", cloudS = null, ph = null, outEl = null;
  function moonBuild() {
    if (!J.moon || sh) return; const m = J.moonDisc || J.moon, w = J.hotspots.find((h) => h.id === "moon" && cover);
    shR = w ? { x: w.x, y: w.y, w: w.w, h: w.h } : { x: m.x - m.r * 2.6, y: m.y - m.r * 2.6 * IW / IH, w: m.r * 5.2, h: m.r * 5.2 * IW / IH };
    try { const c = document.createElement("canvas"); c.width = c.height = 1; const x = c.getContext("2d", { willReadFrequently: true });
      x.drawImage(plate, (m.x - m.r * 1.2) * plate.naturalWidth, (m.y - m.r * 1.25 * IW / IH) * plate.naturalHeight, 3, 3, 0, 0, 1, 1); const d = x.getImageData(0, 0, 1, 1).data; sky = `${d[0]},${d[1]},${d[2]}`; } catch {}
    cloudS = sprite([[0, `rgba(${sky},.95)`], [.45, `rgba(${sky},.6)`], [1, `rgba(${sky},0)`]], 64);
    if (cover && B.moonNow) try { const n = B.moonNow(); ph = { f: n.illumination / 100, wax: n.age_days < 14.77 }; } catch {}
    sh = el("canvas", "lv-sh"); Object.assign(sh.style, { left: shR.x * 100 + "%", top: shR.y * 100 + "%", width: shR.w * 100 + "%", height: shR.h * 100 + "%" });
    groups.plate.append(sh); layout(true);
  }
  function shDraw(dt, still) {
    const x = sh.getContext("2d"), W = sh.width, H = sh.height, m = J.moonDisc || J.moon, k = W / shR.w;
    x.clearRect(0, 0, W, H); x.globalAlpha = 1;
    const mx = (m.x - shR.x) * k, my = (m.y - shR.y) / shR.h * H, mr = m.r * k;
    if (ph) phaseShade(x, mx, my, mr * 1.04, ph.f, ph.wax, `rgb(${sky.split(",").map((v) => Math.round(v * .7))})`);
    for (const c of clouds) {
      if (!still) { c.u += c.sp * dt; if (c.u > 2.2) Object.assign(c, { u: -2.2, y: rnd(-.7, .7), s: rnd(.9, 1.4) }); }
      const w = mr * 2.6 * c.s, h = mr * 1.05 * c.s; x.globalAlpha = .7; x.drawImage(cloudS, mx + c.u * mr * 2.4 - w, my + c.y * mr - h, w * 2, h * 2);
    }
    if (ev && ev.kind === "shadow") {
      const p = (lt - ev.t0) / 1.7, bx = -W * .3 + p * W * 1.6, by = H * (.25 + .3 * p * p), s = W * .26;
      x.globalAlpha = .7 * Math.sin(Math.PI * clamp(p, 0, 1)); x.fillStyle = "#050308"; x.filter = "blur(2px)";
      x.beginPath(); x.ellipse(bx, by, s, s * .22, -.15 + .25 * Math.sin(p * 18), 0, Math.PI * 2); x.ellipse(bx + s * .2, by - s * .05, s * .3, s * .2, 0, 0, Math.PI * 2); x.fill(); x.filter = "none";
    }
  }

  /* ── rare events (every 60-120 s of life on screen) and sounds (a creak, a whisper: every 45-100 s) ── */
  let lt = 0, lastT = 0, ev = null, evAt = rnd(60, 120), sndAt = rnd(45, 100);
  function spook(kind) {
    const ks = []; if (flames.length) ks.push("candle"); if (sh && cover) ks.push("shadow");
    kind = kind || ks[Math.floor(Math.random() * ks.length)]; if (!ks.includes(kind) || ev) return false;
    ev = { kind, t0: lt, f: kind === "candle" ? flames[Math.floor(Math.random() * Math.min(6, flames.length))] : null }; stats.events.push(kind);
    if (sound) sound.play(kind === "candle" ? "puff" : "whisper");
    if (ev.f) { if (!outEl) { outEl = el("i", "lv-out"); groups.plate.append(outEl); } const f = ev.f, h = Math.max(.012, f.s * (f.R > 4 ? 1.9 : .9));
      Object.assign(outEl.style, { left: f.x * 100 + "%", top: f.y * 100 + "%", width: h * .62 * IH / IW * 100 + "%", height: h * 100 + "%" }); }
    return true;
  }
  function events(dt, c, aw, ah) {
    if (lt > evAt) { evAt = lt + rnd(60, 120); spook(); }
    if (lt > sndAt) { sndAt = lt + rnd(45, 100); if (sound) sound.play(Math.random() < .55 ? "creak" : "whisper"); }
    if (!ev) return;
    const d = lt - ev.t0;
    if (ev.kind === "shadow") { if (d > 1.7) ev = null; return; }
    const f = ev.f, o = d < .3 ? 1 - d / .3 : d < 2.4 ? 0 : d < 2.8 ? (d - 2.4) / .4 * 1.35 : d < 3.4 ? 1.35 - .35 * (d - 2.8) / .6 : 1;
    f.o = o; outEl.style.opacity = String(clamp(1 - o, 0, 1));
    const lf = lifeEl && lifeEl.querySelectorAll(".lf")[f.i]; if (lf) lf.style.opacity = String(clamp(o, 0, 1));
    if (d > 2.4 && !ev.lit) { ev.lit = 1; if (sound) sound.play("candle"); }
    if (d > .25 && d < 2.2 && Math.random() < dt * 9) smoke.push({ x: f.x, y: f.y - .004, a: 0, sw: rnd(0, 6.3) });
    if (d > 3.4) { f.o = 1; if (lf) lf.style.opacity = ""; outEl.style.opacity = "0"; ev = null; }
  }

  /* ── the tilt: the gyroscope when it speaks (FULL), else a slow drift (the room only) ── */
  let tx = 0, ty = 0, gx = 0, gy = 0, gyroAt = -1e9, untilt = null, shift = 0, pinAt = "";
  function gyro(on) {
    if (on && !untilt && life === "full") untilt = tilt(B, (x, y) => { gx = x; gy = y; gyroAt = performance.now(); });
    if (!on && untilt) { untilt(); untilt = null; }
  }
  const reTilt = () => { if (running) { gyro(false); gyro(true); } };
  addEventListener("lv-tilt", reTilt);
  function place(node, px, py) { node.style.transform = `translate3d(${px.toFixed(2)}px, ${py.toFixed(2)}px, 0)`; }

  /* ── the frame ── */
  function frame(now) {
    const t = (now - t0) / 1000, { aw, ah } = box, dt = Math.min(.1, Math.max(0, t - lastT)); lastT = t; lt += dt;
    const still = life === "static" || B.reduced, live = life === "full" && !still && now - gyroAt < 1500, fixed = still || !camera;
    const dx = live ? gx : fixed ? 0 : Math.sin(t * .21) * .55 + Math.sin(t * .077) * .35, dy = live ? gy : fixed ? 0 : Math.sin(t * .17 + 1) * .35;
    tx += (dx - tx) * (live ? .12 : .04); ty += (dy - ty) * (live ? .12 : .04);
    const A = J && J.video ? vA : aw * .012, ky = J && J.video ? 0 : .6, br = fixed ? 0 : Math.sin(t * Math.PI * 2 / 9.5);
    art.style.transform = `scale(${(1 + (J && J.video ? .005 : .006) * br).toFixed(4)})`;
    shift = -tx * A * par; const sy = -ty * A * par * ky; place(groups.plate, shift, sy); place(cv, shift, sy);
    const pv = `${shift.toFixed(1)}px ${sy.toFixed(1)}px`; if (pv !== pinAt) { pinAt = pv; for (const n of pins) n.style.translate = pv; }
    for (const f of ticks) f(t, now);
    for (const a of acts) if (a.cur && !a.cur.ended && now - a.fr > 800) drop(a);
    if (!g2 || !J) return;
    if (!still) events(dt);
    if (sh) shDraw(dt, still);
    // the light
    const c = g2; c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, aw, ah); c.globalCompositeOperation = "lighter";
    const off = () => [0, 0];   // the canvas moves with the frame
    for (const f of flames) {
      f.k = 1 + (still ? .05 * Math.sin(t * .9 + f.ph) : .09 * Math.sin(t * 7.3 * f.sp + f.ph) + .06 * Math.sin(t * 13.7 * f.sp + f.ph * 2) + .04 * Math.sin(t * 2.1 + f.ph));
      const x = f.x * aw, y = f.y * ah, R = Math.max(26, Math.min(f.s * ah * f.R, ah * .14)) * (.92 + .12 * f.k);
      c.globalAlpha = clamp(.2 * f.k, 0, .4) * f.a * Math.min(1, f.o); c.drawImage(S.light, x - R, y - R * 1.15, R * 2, R * 2);
    }
    for (const m of motes) {
      m.y -= m.sp * .016; m.x += Math.sin(t * .4 + m.ph) * .00012; if (m.y < .12) { m.y = .95; m.x = .08 + Math.random() * .84; }
      let L = 0; for (const f of flames) { const d2 = (f.x - m.x) ** 2 + ((f.y - m.y) * IH / IW) ** 2; L += Math.min(f.s, .03) * 9 / (d2 * 140 + .04); }
      c.globalAlpha = clamp(L * .55, 0, .85) * (.6 + .4 * Math.sin(t * 1.3 + m.ph)); const r = m.r * aw / 380;
      c.drawImage(S.dot, m.x * aw - r * 2, m.y * ah - r * 2, r * 4, r * 4);
    }
    for (const m of mist) {
      m.x += m.sp * dt; if (m.x > 1.4) m.x = -.4; if (m.x < -.4) m.x = 1.4;
      const w = m.w * aw, h = w * .22; c.globalAlpha = .2 + .08 * Math.sin(t * .23 + m.ph); c.drawImage(S.mist, m.x * aw - w / 2, m.y * ah - h / 2, w, h);
    }
    if (beam.length) {
      const P = (u, v) => [((1 - u) * (.075 + .155 * v) + u * (.24 + .3 * v)) * aw, ((1 - u) * .35 + u * .9) * ah];
      const q = [P(0, 0), P(0, 1), P(1, 1), P(1, 0)], gr = c.createLinearGradient(0, q[0][1], 0, q[2][1]);
      gr.addColorStop(0, "rgba(160,180,255,.07)"); gr.addColorStop(1, "rgba(160,180,255,0)"); c.globalAlpha = .7 + .3 * Math.sin(t * .17); c.fillStyle = gr;
      c.beginPath(); q.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); c.fill();
      for (const b of beam) { b.u -= b.sp * dt * .25; b.v += Math.sin(t * .5 + b.ph) * dt * .02; if (b.u < 0) { b.u = 1; b.v = Math.random(); }
        const [x, y] = P(b.u, clamp(b.v, 0, 1)), r = aw / 260; c.globalAlpha = .55 * Math.sin(Math.PI * b.u) * (.5 + .5 * Math.sin(t * 1.7 + b.ph)) * (1 - Math.abs(2 * b.v - 1));
        c.drawImage(S.star, x - r * 2, y - r * 2, r * 4, r * 4); }
    }
    for (let i = smoke.length - 1; i >= 0; i--) {
      const p = smoke[i]; p.a += dt / 2.2; if (p.a >= 1) { smoke.splice(i, 1); continue; }
      const r = aw * (.004 + .012 * p.a); c.globalAlpha = .3 * (1 - p.a); c.drawImage(S.mist, (p.x + Math.sin(p.a * 5 + p.sw) * .008) * aw - r, (p.y - .05 * p.a) * ah - r, r * 2, r * 2);
    }
    if (J.stars && !still) for (let i = 0; i < J.stars.length; i++) {
      const s = J.stars[i], w = Math.pow(Math.max(0, Math.sin(t * (.6 + (i % 7) * .13) + i * 1.7)), 6);
      if (w < .02) continue; const r = (2.2 + 3 * w) * aw / 470;
      c.globalAlpha = w * (.5 + .5 * s.b); c.drawImage(S.star, s.x * aw - r, s.y * ah - r, r * 2, r * 2);
    }
    for (const f of draws) f(c, t, { aw, ah, off, S, still, flames });
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  }
  function loop(now) { if (!running) return; frame(now); raf = requestAnimationFrame(loop); }
  function run(on) {
    on = on && visible && !document.hidden;
    if (on === running) return; running = on; lifeSync();
    if (on) { lastT = (performance.now() - t0) / 1000; raf = requestAnimationFrame(loop); playVideos(true); gyro(true); aGo(); }
    else { cancelAnimationFrame(raf); playVideos(false); gyro(false); aStop(); }
  }
  const onVis = () => run(true);
  document.addEventListener("visibilitychange", onVis);
  try { if (B.tg && B.tg.onEvent) { B.tg.onEvent("deactivated", () => run(false)); B.tg.onEvent("activated", onVis); } } catch {}

  return {
    el: root, ready, layout: () => layout(true), setLife, groups, safeTop, go,
    prime() { if (lazy && !shown) { hdLoad(); if (!warmed) { warmed = true; baseVideo(wantVideo()); } layout(); } },
    get json() { return J; }, get box() { return box; }, get ground() { return groundOk ? GH : 0; }, get life() { return life; }, get flames() { return flames; },
    get video() { return base; }, get ended() { return done; }, get shift() { return shift; }, get stats() { return { ...stats, actors: acts.map((a) => ({ id: a.id, on: !!a.on, k: a.k, mode: a.mode, playing: !!(a.cur && !a.cur.paused && !a.cur.ended) })), lt }; },
    onDraw(f) { draws.push(f); }, onTick(f) { ticks.push(f); },
    pin(n) { pins.push(n); n.style.translate = pinAt; },
    actor(id, k) { const a = acts.find((x) => x.id === id); if (!a || !a.on) return false; k = k || a.A.tap; if (!k || !a.A.b[k]) return false;
      if (a.mode === "rest" && !a.cur && !a.pend) { a.mode = "act"; play(a, k); } else a.q = k; return true; },
    spook,
    hold() { held = true; if (base && !base.paused) base.pause(); },
    toArt(cx, cy) { const r = root.getBoundingClientRect(); return { x: (cx - r.left - box.ax) / box.aw, y: (cy - r.top - box.ay) / box.ah }; },
    toScreen(x, y) { const r = root.getBoundingClientRect(); return { x: r.left + box.ax + x * box.aw, y: r.top + box.ay + y * box.ah }; },
    hitAt(x, y) {
      if (!J || x < 0 || y < 0 || x >= 1 || y >= 1) return null;
      return J.hotspots.find((h) => x >= h.x && x < h.x + h.w && y >= h.y && y < h.y + h.h) || null;   // boxes
    },
    show() { visible = true; hdLoad(); if (!J) ready.then(() => { if (visible) hdLoad(); });
      if (lazy && !shown) { shown = true; warmed = false; held = true; for (const o of paintings) if (o !== me) o.yield();
        if (done) { if (!base) holdLast(); } else baseVideo(wantVideo());
        lifeSync(); }
      layout(); run(true); },
    hide() { visible = false; run(false); if (lazy && shown) { shown = false; if (base && base.classList.contains("on")) finish(base); else baseVideo(false); } else if (!lazy && base) finish(base); },
    setLift(px) { px = Math.max(0, Math.round(px)); if (px === lift) return false; lift = px; layout(true); return true; },
    get lift() { return lift; },
    /* the picture it shows first, decoded: a scene fades in only over this */
    decoded() {
      const cap = (p, ms) => Promise.race([p, new Promise((r) => setTimeout(r, ms))]);
      const sharp = () => Promise.all([hdP ? cap(hdP, 400) : null,
        base && base.readyState < 2 ? cap(new Promise((r) => { base.addEventListener("loadeddata", r, { once: true }); base.addEventListener("error", r, { once: true }); }), 350) : null]);
      return ready.then((ok) => { if (!ok || !J || !J.video) return; const s = sharp();
        if (!J.video.last || !done) return s;
        lastSrc();
        return Promise.all([last.decode ? last.decode().catch(() => {}) : null, s]); });
    },
    warm() { if (lazy && !shown && !warmed) { warmed = true; hdLoad(); baseVideo(wantVideo()); } },
    cool() { if (warmed && !shown) { warmed = false; baseVideo(false); } },
    dispose() { run(false); aStop(); removeEventListener("resize", layout); removeEventListener("lv-tilt", reTilt); document.removeEventListener("visibilitychange", onVis); paintings.delete(me); if (base) release(base); root.remove(); },
  };
}

/* a visual viewport change (toolbar, zoom, keyboard, turn) becomes the "resize" every scene follows */
if (typeof window !== "undefined" && window.visualViewport && !window.__vvResize) {
  window.__vvResize = true; const v = window.visualViewport; let key = "", raf = 0;
  const now = () => [innerWidth, innerHeight, v.width, v.height, v.offsetTop, v.scale].map((x) => Math.round(x * 10)).join();
  addEventListener("resize", () => { key = now(); });
  const go = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(() => { const k = now(); if (k !== key) { key = k; dispatchEvent(new Event("resize")); } }); };
  v.addEventListener("resize", go); v.addEventListener("scroll", go); addEventListener("orientationchange", () => setTimeout(go, 120));
}

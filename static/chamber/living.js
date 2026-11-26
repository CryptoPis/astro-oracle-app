/* A living painting (Room v2: the tower room and the tarot table). The painting is cut into depth layers
   (scripts/room2_assets.py: the plate, then far / mid / near / fg), plain <img>s moved by CSS transforms only (no
   per-pixel depth warping):
   - parallax: the phone's tilt (Telegram's DeviceOrientation, else the browser's deviceorientation) moves each depth by
     its own amount; without a gyroscope (or on LITE) a slow idle drift does. The camera breathes (a slow scale).
   - light: one canvas over the layers, screen-blended: a real flame (a short video loop on black) on every detected
     candle, each with its own start, speed, size and mirror; a warm pool of light round each flame that flickers with
     it; dust motes lit by the nearest flames; the dome's stars twinkle; glows pulse (the crystal ball). Scenes add their
     own drawing (onDraw) and DOM life (onTick).
   - a tap: hitAt() reads a tiny map of which object is under each point (nearest first).
   - the dolly: dolly(x, y, 1) "walks" into a point: the layers scale about it at different speeds (the near ones
     faster, the door frame flies past), then a black veil; dolly(x, y, -1) walks back out.
   life: "full" (everything), "lite" (6 light pools, no gyro, no video), "static" (reduced motion, Data Saver, weak
   phones: the still painting, only the light breathes, nothing downloaded beyond the images). Everything pauses
   while the page or the scene is hidden.
   A scene whose json names a `video` (the room) has no layers: the painting itself is a seamless video loop (muted,
   inline, looped) over its first frame (plate.webp, the poster). The whole frame moves with the tilt (a little
   overscaled), the dolly zooms into the point, the light pools flicker on its candles (no flame sprites: the video's
   own flames burn). FULL only and never on Data Saver or reduced motion; until it plays (or if it never may) the
   poster is the room. The tap areas are boxes (json hotspots), no hit map.
   The room (cover: true) is framed by coverBox() instead: the screen's full height, the sides cropped no further than its
   hotspots allow, under Telegram's header. A station's framing, on every phone: fitted to the screen's WIDTH (under 2.5% of it ever off screen: the cat and the moon
   window stay whole: 1.5% spare for the look around), the height left over above and below filled by its own edges mirrored, blurred and darkened
   (one small static canvas from the poster, over the picture, fading into it across the seam) under a vignette, so no
   band and no edge shows. The "look around" (tilt or drift) is
   horizontal only and never wider than the margin: it never shows an edge. The poster has the very same frame. */

const PAR = { plate: -.15, far: 0, mid: .45, near: .85, fg: 1.35 };     // parallax per depth (x the amplitude)
const DOL = { plate: 1, far: 1.1, mid: 1.38, near: 1.85, fg: 3.4 };     // how fast each depth grows in the dolly
const VPAR = { plate: 1 }, VDOL = { plate: 1.6 };                       // a video scene: one depth, the whole frame
const GROUPS = ["far", "mid", "near", "fg"];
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

/* one video decodes at a time (a weak phone): a painting whose video starts playing pauses the others' videos; they
   play again when it lets go (its scene hides, or its video goes) */
const paintings = new Set();

/* lazy: a station made while the room idles downloads only its json and poster; its video is made (and downloaded) on
   its first show(), or a little earlier on warm() (the finger on its object in the room), over the poster that is
   already there (the video fades in on its first presented frame) */
export function createLiving({ B, V, name, life, host, conn = "ok", camera = true, lazy = false, cover = false, idle = true }) {   // idle: false = the intro once, then its held still for good (the room); camera: false = no drift, no breath (things laid over the scene stay put on it); cover: the room's framing (coverBox)
  const el = B.el, url = (f) => new URL(`./room2/${f}?v=${V}`, import.meta.url).href;
  const root = el("div", "lv"); root.dataset.life = life; root.setAttribute("aria-hidden", "true");
  const bgImg = el("img", "lv-bg"), art = el("div", "lv-art"), lq = el("img", "lv-lq"), plate = el("img", "lv-plate"), last = el("img", "lv-last");
  bgImg.alt = lq.alt = plate.alt = last.alt = ""; plate.decoding = "async";
  bgImg.src = lq.src = url(`${name}/plate-lq.webp`); plate.src = url(`${name}/plate.webp`);
  const groups = { plate: el("div", "lv-g") };
  groups.plate.append(lq, plate, last);
  art.append(groups.plate);
  for (const g of GROUPS) groups[g] = el("div", "lv-g");
  const cv = el("canvas", "lv-fx"), veil = el("div", "lv-veil");
  art.append(groups.far, groups.mid, groups.near);
  art.append(cv, groups.fg);
  root.append(bgImg, art, veil);
  host.append(root);

  let J = null, IW = 941, IH = 1672, box = { ax: 0, ay: 0, aw: 1, ah: 1 }, hit = null, base = null, par = PAR, dolk = DOL, fxg = "mid";
  let ext = null, vig = null, vA = 0;   // a video scene: the extension above and below, the vignette, the drift's reach
  let ground = null, GH = 0, groundOk = false;   // the room's static floor under the painting (json floor), its height per the painting's
  const imgs = new Map(), draws = [], ticks = [];
  let dpr = 1, g2 = null, flames = [], motes = [], running = false, raf = 0, t0 = performance.now(), visible = false, shown = false;
  let painted = false, warmed = false, yielded = false, done = false;   // done: the video played once to its end, its last frame (last.webp) is the scene now
    // painted: the poster decoded and laid out (no video before it)
  const me = {
    yield() { if (base && !base.paused) { base.pause(); yielded = true; } },
    resume() { if (yielded) { yielded = false; if (running) playVideos(true); } },
  };
  paintings.add(me);
  const S = { light: sprite([[0, "rgba(255,176,92,.9)"], [.25, "rgba(255,140,60,.38)"], [1, "rgba(255,120,40,0)"]]),
    violet: sprite([[0, "rgba(206,150,255,.85)"], [.4, "rgba(150,90,240,.3)"], [1, "rgba(120,60,220,0)"]]),
    cold: sprite([[0, "rgba(220,230,255,.8)"], [.35, "rgba(170,190,255,.22)"], [1, "rgba(150,170,255,0)"]]),
    dot: sprite([[0, "rgba(255,236,190,1)"], [.3, "rgba(255,214,150,.55)"], [1, "rgba(255,200,120,0)"]], 32),
    star: sprite([[0, "rgba(255,255,255,1)"], [.18, "rgba(220,230,255,.75)"], [1, "rgba(200,210,255,0)"]], 32) };

  /* ── the scene's data and layers ── */
  const ready = fetch(url(`${name}.json`)).then((r) => r.json()).then(async (j) => {
    J = j; [IW, IH] = j.size;
    if (j.video) { par = { ...PAR, ...VPAR }; dolk = { ...DOL, ...VDOL }; fxg = "plate";
      root.classList.add("lv-video"); ext = el("canvas", "lv-ext"); vig = el("div", "lv-vig"); art.after(ext, vig); }
    for (const l of j.layers) {
      const i = el("img", "lv-layer"); i.alt = ""; i.decoding = "async"; i.draggable = false; i.dataset.id = l.id;
      Object.assign(i.style, { left: l.x * 100 + "%", top: l.y * 100 + "%", width: l.w * 100 + "%", height: l.h * 100 + "%" });
      i.src = url(`${name}/${l.file}`); groups[l.group].append(i); imgs.set(l.id, i);
    }
    /* the room's floor (json floor: an outpaint of the painting, downward): a still under the painting's bottom edge, its
       width, in the plate group (the drift and the dolly move it with the painting). Only the video's area moves; the
       picture above that edge is untouched, so every hotspot and the cinemagraph stay where they are */
    if (j.floor) {
      GH = j.floor.h; ground = el("img", "lv-ground"); ground.alt = ""; ground.decoding = "async"; ground.draggable = false;
      ground.style.height = GH * 100 + "%"; ground.onload = () => { groundOk = true; drawExt(); };
      ground.src = url(`${name}/${j.floor.file}`); groups.plate.append(ground);
    }
    if (j.hit) hit = await new Promise((res) => {   // the hit map: one byte per 4x4 painting pixels, the object's index x 16
      const im = new Image(); im.onload = () => { try { const c = document.createElement("canvas"); c.width = im.width; c.height = im.height;
        const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(im, 0, 0); const d = x.getImageData(0, 0, im.width, im.height).data;
        const a = new Uint8Array(im.width * im.height); for (let k = 0; k < a.length; k++) a[k] = Math.round(d[k * 4] / 16);
        res({ w: im.width, h: im.height, a }); } catch { res(null); } };
      im.onerror = () => res(null); im.src = url(`${name}/${j.hit.file}`);
    });
    setLife(life, true);
    layout();
    await (plate.decode ? plate.decode() : new Promise((res, rej) => { plate.onload = res; plate.onerror = rej; }));
    art.classList.add("loaded"); drawExt();
    /* the video only now, a frame after the poster is on screen: on a slow link its bytes never compete with the
       poster, the json or the modules (perf report fix 2); the poster stays until the video's first frame is shown */
    requestAnimationFrame(() => { painted = true; if (!lazy) hdLoad(); baseVideo(wantVideo()); if (running) playVideos(true); });
    return true;
  }).catch((e) => { console.warn("living painting", name, e); return false; });

  /* ── layout: cover the host (contain when cover would hide over a fifth: desktop, landscape), a little extra for the parallax ── */
  let lkey = "";   // what the last layout was for: the same again (a show after the tap's prime) costs nothing
  function layout(force) {
    const W = root.clientWidth, H = root.clientHeight; if (!W || !H) return;
    const vv = window.visualViewport, k = [W, H, IW, IH, J ? 1 : 0, root.dataset.life, Math.round(safeTop()), vv ? Math.round(vv.offsetTop) : 0].join();
    if (k === lkey && force !== true) return; lkey = k;
    let s = Math.max(W / IW, H / IH);
    if (1 - W / (IW * s) > .22 || 1 - H / (IH * s) > .22) s = Math.min(W / IW, H / IH);
    s *= 1.03;   // the margin the tilt moves in
    if (J && J.video) s = Math.min(W / IW, H / IH * 1.1) * 1.015;   // the width, 1.5% spare (a screen wider than the video: its height)
    let aw = IW * s, ah = IH * s; box = { ax: (W - aw) / 2, ay: (H - ah) / 2, aw, ah, W, H };
    if (J && J.pin === "top") {   // a scene whose important part is at its top (the star dome's ring): the ring's first medallion is always inside the VISIBLE area, whatever the screen
      const v = window.visualViewport, H0 = H, vt = v ? Math.min(Math.max(0, v.offsetTop), H0) : 0;   // the visible band starts at the visual viewport's top (a zoom, a keyboard, a toolbar), not always at 0
      const ys = Object.values(J.signs || {}).map((p) => p[1]), top0 = J.ringTop != null ? J.ringTop * ah : (ys.length ? Math.min(...ys) : 0) * ah - (J.medal || 0) * aw;   // the ring's highest edge inside the picture (ringTop: its painted rim, above medallions that are no sign)
      const st = vt + safeTop(), medTop = ys.length ? Math.min(...ys) * ah - (J.medal || 0) * aw : top0;
      const want = Math.max(st + 10 - top0, st + (J.pinClear || 0) - medTop);   // under the status bar / cutout (env safe-area, Telegram's insets) and 10 px of air; the topmost sign medallion also below the station's top controls (pinClear px)
      box.ay = ah > H0 ? want : Math.max(box.ay, want);   // short screen: cut from the bottom, never the top; a tall one stays centred unless that would hide the ring
    }
    /* a width-fitted video shorter than the screen: as low as it may go while its top stays under the top bar (the status
       bar / Telegram's header + the scene's own top row, 56 px): the band left over goes up there, under the controls,
       not to an empty dark bottom (Sprint 1). Telegram full screen: no band at the bottom at all on a 360x716 phone */
    else if (J && J.video && cover && H / W > IH / IW) ({ aw, ah } = Object.assign(box, coverBox(W, H)));
    else if (J && J.video && ah < H) box.ay = Math.min(H - ah, Math.max(box.ay, safeTop() + 56));
    vA = Math.max(0, Math.min(aw * .009, Math.min(-box.ax, box.ax + aw - W) - aw * .0027));   // the drift's reach: inside the narrower side margin, the breath too
    Object.assign(art.style, { left: box.ax + "px", top: box.ay + "px", width: aw + "px", height: ah + "px" });
    dpr = Math.min(devicePixelRatio || 1, root.dataset.life === "full" ? 1.5 : 1);
    cv.width = Math.round(aw * dpr); cv.height = Math.round(ah * dpr); g2 = cv.getContext("2d");
    drawExt();
  }
  /* cover (the room, a portrait screen taller than the painting): as tall as the screen, cropping the sides only as far
     as every hotspot box stays whole on screen (4 px of air, the drift stays inside it), centred on the hotspots, not
     the picture. The top is the screen's top: the painting goes under the status bar and Telegram's header (only our
     controls keep to the insets). A screen too tall for that (the hotspots span 92.5% of the width: past ~1.92 tall
     per wide) keeps the widest crop and the rest is the room's floor (json floor, 30% of the painting's height: enough
     to ~2.5 tall per wide), past it a short fill at the bottom (drawExt) */
  function coverBox(W, H) {
    const hs = J.hotspots || [], x0 = hs.length ? Math.min(...hs.map((h) => h.x)) : 0, x1 = hs.length ? Math.max(...hs.map((h) => h.x + h.w)) : 1;
    const s = Math.max(W / IW * 1.015, Math.min(H / IH, (W - 8) / ((x1 - x0) * IW)));
    const aw = IW * s, ah = IH * s, ax = Math.min(0, Math.max(W - aw, W / 2 - (x0 + x1) / 2 * aw));
    return { ax, ay: 0, aw, ah };
  }
  /* above and below a width-fitted video: the picture mirrored at its edges (the edge row meets the picture), blurred
     and darkened by CSS; drawn over the picture, its mask opaque on the extensions and fading out a little way into the
     picture, so the seam melts. Under the sides of a screen wider than the video: the poster, cover */
  function drawExt() {
    if (!ext || !plate.naturalWidth || !box.W) return;
    const { W, H, ax, ay, aw, ah } = box, k = .25, c = ext.getContext("2d"), gh = groundOk ? ah * GH : 0, top = Math.max(0, ay), bot = Math.max(0, H - ay - ah - gh), r = IH / ah;   // gh: the floor under the painting (once it is there)
    const o = 16;   // drawn past the screen's edges: the blur never fades them
    ext.width = Math.ceil((W + 2 * o) * k); ext.height = Math.ceil((H + 2 * o) * k); c.setTransform(k, 0, 0, k, o * k, o * k);
    const P0 = last.classList.contains("on") && last.naturalWidth ? last : plate;   // the picture as it is now: the held last frame once the video is done
    const cs = Math.max(W / IW, H / IH) * 1.1; c.drawImage(P0, (W - IW * cs) / 2, (H - IH * cs) / 2, IW * cs, IH * cs);
    c.drawImage(P0, ax, ay, aw, ah); if (gh) c.drawImage(ground, ax, ay + ah, aw, gh);
    if (top) { c.save(); c.translate(0, ay); c.scale(1, -1); c.drawImage(P0, 0, 0, IW, Math.min(IH, (top + 8) * r), ax, 0, aw, Math.min(ah, top + 8)); c.restore(); }
    if (bot && gh) { c.save(); c.translate(0, ay + ah + gh); c.scale(1, -1); const h = Math.min(gh, bot + 8), q = ground.naturalHeight / gh;   // past the floor (a screen taller still): the floor mirrored
      c.drawImage(ground, 0, ground.naturalHeight - h * q, ground.naturalWidth, h * q, ax, -h, aw, h); c.restore(); }
    else if (bot) { c.save(); c.translate(0, ay + ah); c.scale(1, -1); const h = Math.min(ah, bot + 8); c.drawImage(P0, 0, IH - h * r, IW, h * r, ax, -h, aw, h); c.restore(); }
    const f = Math.max(24, ah * .05), m = `linear-gradient(to bottom, ${top ? `#000 0, #000 ${top + o}px, transparent ${top + o + f}px` : "transparent 0"}, transparent ${H + o - bot - f}px, ${bot ? `#000 ${H + o - bot}px, #000 100%` : "transparent 100%"})`;
    ext.style.webkitMaskImage = ext.style.maskImage = top || bot ? m : "linear-gradient(transparent, transparent)";
    const P = "7,5,12";   // the vignette: darker toward the screen's ends, a little at the sides
    /* no fill above (cover): only a light shade under the status bar and Telegram's header, for their buttons */
    const st = safeTop(), hi = top || !cover ? `rgba(${P},.62) 0, rgba(${P},.12) ${top}px, rgba(${P},0) ${top + f}px` : `rgba(${P},.42) 0, rgba(${P},.14) ${st}px, rgba(${P},0) ${st + 28}px`;
    vig.style.background = `linear-gradient(to bottom, ${hi}, rgba(${P},0) ${Math.max(top + f, H - bot - f)}px, rgba(${P},.12) ${H - bot}px, rgba(${P},.62) ${H}px), radial-gradient(ellipse at 50% 50%, rgba(${P},0) 60%, rgba(${P},.32))`;
  }
  addEventListener("resize", layout);

  /* ── life: the light pools, motes, the video ── */
  function setLife(level, first) {
    if (!first && root.dataset.life === level) return; root.dataset.life = level; life = level;
    if (!J) return;
    const all = (J.flames || []).slice().sort((a, b) => b.s - a.s);
    flames = (level === "full" ? all : all.slice(0, 6)).map((f, i) => ({ ...f, ph: Math.random() * 100, sp: .8 + Math.random() * .5, sc: .85 + Math.random() * .35,
      flip: Math.random() < .5, v: i % 2, k: 1, layer: f.layer, g: f.layer ? (J.layers.find((l) => l.id === f.layer) || {}).group || "plate" : "plate" }));
    const n = level === "full" ? 34 : level === "lite" ? 10 : 0;
    motes = Array.from({ length: n }, () => ({ x: .08 + Math.random() * .84, y: .2 + Math.random() * .75, ph: Math.random() * 6.3, sp: .004 + Math.random() * .006, r: .6 + Math.random() * 1.2 }));
    baseVideo(wantVideo()); lifeSync();
    if (running) playVideos(true);
  }
  /* a scene's video: its intro once (until done), then its idle tail (J.video.idle, a seamless loop: the scene stays alive) while the
     scene is on screen. LITE / Data Saver / reduced motion: neither, the still and the CSS life layer */
  const hasIdle = () => !!(idle && J && J.video && J.video.idle);
  function wantVideo() {
    if (!(painted && life === "full" && conn !== "save" && !B.reduced)) return false;
    return done ? hasIdle() && visible && (!lazy || shown) : (!lazy || shown || warmed);
  }
  /* the video painting over its poster: shown from its first presented frame (the poster is that frame: no flash, no
     jump), gone on LITE */
  function baseVideo(on) {
    if (!J || !J.video || !!base === on) return;
    if (!on) { if (tail) { release(tail); tail = null; } release(base); base = null; yielded = false; for (const o of paintings) if (o !== me) o.resume(); return; }
    if (done) return idleVideo(null);   // the intro is over (the room coming back): the tail alone, under the held last frame
    const v = base = video(`${name}/${J.video.file}`, ""); v.className = "lv-base";
    const fetchLast = () => { if (J.video.last && !last.src) { last.decoding = "async"; last.src = url(`${name}/${J.video.last}`); } };
    v.addEventListener("playing", fetchLast, { once: true });   // the held frame is fetched once the video plays: never beside the video's own first bytes
    v.addEventListener("ended", () => { fetchLast(); if (base !== v) return; done = true; if (wantVideo()) idleVideo(v); else finish(v); });
    v.addEventListener("timeupdate", () => { if (!tail && hasIdle() && v.duration - v.currentTime < 1.4) tail = idleEl(); });   // the tail is fetched just before the intro ends (paused: one frame decoded)
    const on1 = () => { if (base === v) v.classList.add("on"); };
    v.addEventListener("playing", () => (v.requestVideoFrameCallback ? v.requestVideoFrameCallback(on1) : on1()), { once: true });
    v.addEventListener("playing", () => { if (base === v) for (const o of paintings) if (o !== me) o.yield(); });
    base.addEventListener("error", () => baseVideo(false), true);   // a source failed: the poster stays
    floor().after(base);
  }
  /* the sharp plate (json hd, Sprint 1): over: true = a cinemagraph's still layer (the art original where nothing ever
     moves, transparent and feathered where the clip moves) laid ABOVE the video and the held frame; over: false = a
     full plate (general-x4v3) under the video, over the 720 poster. Fetched after the poster, with the scene's video (a
     lazy station: at its tap), never on Data Saver or the static life; it fades in over its own picture (no jump) */
  let hd = null;
  function hdLoad() {
    if (hd || !J || !J.hd || conn === "save" || life === "static") return;
    hd = el("img", "lv-hd"); hd.alt = ""; hd.decoding = "async"; hd.draggable = false;
    hd.onload = () => (hd.decode ? hd.decode() : Promise.resolve()).then(() => hd.classList.add("on"), () => hd.classList.add("on"));
    hd.onerror = () => { hd.remove(); };
    if (J.hd.over) last.after(hd); else plate.after(hd);
    hd.src = url(`${name}/${J.hd.file}`);
  }
  const floor = () => (hd && J.hd && !J.hd.over && hd.isConnected ? hd : plate);   // what a video lies on
  /* the video's one forward play is over: its last frame (a still) holds the scene, the video and its decoder go.
     Nothing ever plays again backwards, loops or restarts by itself; play-once (idle: false, every scene since 2026-11-26):
     a station's next visit shows the same held frame */
  /* the idle tail: loops forever (the file's last frame flows into its first), starts where the intro ended. from: the ended
     intro, which holds its last frame until the tail shows its first, then goes (one decoder at a time) */
  let tail = null;
  function idleEl() {
    const t = video(`${name}/${J.video.idle.file}`, ""); t.loop = true; t.className = "lv-base"; t.dataset.idle = "1"; t.preload = "auto";
    if (base) base.after(t); else floor().after(t); return t;
  }
  function idleVideo(from) {
    const t = tail || idleEl(); tail = null; base = t;
    const first = () => { if (base !== t) return; if (from) t.style.transition = "none"; t.classList.add("on");
      requestAnimationFrame(() => { if (from) release(from); for (const o of paintings) if (o !== me) o.yield(); lifeSync(); }); };
    t.addEventListener("playing", () => (t.requestVideoFrameCallback ? t.requestVideoFrameCallback(first) : first()), { once: true });
    t.addEventListener("error", () => { if (base !== t) return; if (from) { release(t); base = from; finish(from); } else baseVideo(false); lifeSync(); }, true);
    if (!from) for (const o of paintings) if (o !== me) o.yield();   // the room coming back: the station it left stops its tail now
    if (running || from) { const p = t.play(); if (p && p.catch) p.catch(() => {}); }
    if (from) done = true;
  }
  function finish(v) {
    if (base !== v) return;
    done = true;
    const hold = () => { if (base !== v) return; last.classList.add("on"); drawExt(); lifeSync(); requestAnimationFrame(() => { if (base !== v) return; release(base); base = null; yielded = false; for (const o of paintings) if (o !== me) o.resume(); }); };
    const decoded = () => (last.decode ? last.decode() : Promise.resolve()).then(hold, hold);
    if (!J.video.last) return hold();
    if (last.complete && last.naturalWidth) decoded();
    else last.addEventListener("load", decoded, { once: true });   // a slow link: the ended video holds its own last frame until the still is there
  }
  /* a play-once station coming back: its held frame (already decoded, or still on its way: the poster until it is there) */
  function holdLast() {
    if (!J.video.last || last.classList.contains("on")) return;
    if (!last.src) { last.decoding = "async"; last.src = url(`${name}/${J.video.last}`); }
    const on = () => { if (done && !base) { last.classList.add("on"); drawExt(); } };
    if (last.complete && last.naturalWidth) on(); else last.addEventListener("load", on, { once: true });
  }
  /* a video let go: paused, its sources out and load(), so the decoder and its buffers go now, not at some later GC */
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
  /* held: a station's video waits, downloaded but not played, until its scene has faded in over the room (go()):
     its first decoded frames never compete with the walk in or the fade; the poster is that first frame, so the
     wait is never seen */
  let held = false;
  function go() {
    held = false; const v = base; if (!v || !running) return;
    if (v.readyState >= 3) playVideos(true);
    else v.addEventListener("canplay", () => { if (base === v && running && !held) playVideos(true); }, { once: true });   // only when it can play on
  }
  function playVideos(on) {
    if (!base || base.ended) return;
    if (on && held) return;
    if (on) { yielded = false; const p = base.play(); if (p && p.catch) p.catch(() => {}); }
    else { base.pause(); for (const o of paintings) if (o !== me) o.resume(); }
  }

  /* ── the held frame's life (a station's json `life`: flames, glows, motes found on its last frame) ──
     CSS transform/opacity only, no canvas: soft candle flicker at the flames, a slow glow breath on the lit windows and
     the crystal, a few drifting dust motes (at most 8 / 3 / 10). It shows once the video is done (the scene is then a
     still); on LITE or reduced motion it is one calm static glow at once and no motes. Paused when the app is hidden.
     It never takes a tap (pointer-events: none) and sits under every control. */
  let lifeEl = null;
  const LIFE_MAX = { flames: 8, glows: 3, motes: 10 };
  function lifeBuild() {
    const L = J && J.life; if (lifeEl || !L) return;
    lifeEl = el("div", "lv-life"); lifeEl.setAttribute("aria-hidden", "true");
    const at = (x, y, w, k) => { const i = el("i", k); i.style.cssText = `left:${(x * 100).toFixed(2)}%;top:${(y * 100).toFixed(2)}%;width:${(w * 100).toFixed(2)}%`; lifeEl.append(i); return i; };
    (L.glows || []).slice(0, LIFE_MAX.glows).forEach((q, i) => { const e = at(q.x, q.y, q.r * 3.4, "lg " + q.kind); e.style.animationDelay = `${(-i * 2.3).toFixed(1)}s`; });
    const fl = (L.flames || []).slice(0, LIFE_MAX.flames);
    /* the room's candle haze (room2.js stillLife), only where the scene has candles: a big faint warm breath over each
       side's flames (their centre), drifting very slowly */
    [fl.filter((f) => f.x < .5), fl.filter((f) => f.x >= .5)].filter((g) => g.length).forEach((g, i) => {
      const e = at(g.reduce((s, f) => s + f.x, 0) / g.length, g.reduce((s, f) => s + f.y, 0) / g.length, .38, "lh"); e.style.animationDelay = `${-i * 17}s`; });
    fl.forEach((f, i) => { const e = at(f.x, f.y, Math.max(.05, f.s * IH / IW * 5), "lf" + (i >= 4 ? " x" : ""));   // x: not on LITE
      e.style.animationDuration = `${(.9 + (i * .37) % .9).toFixed(2)}s`; e.style.animationDelay = `${(-(i * .53) % 1.7).toFixed(2)}s`; });
    (L.motes || []).slice(0, LIFE_MAX.motes).forEach((m, i) => { const e = at(m.x, m.y, .007, "lm" + (i >= 3 ? " x" : "")); e.style.setProperty("--dx", `${(m.dx * 100).toFixed(1)}vw`); e.style.setProperty("--dy", `${(-m.dy * 100).toFixed(1)}vh`);
      e.style.animationDuration = `${m.t}s`; e.style.animationDelay = `${-m.d}s`; });
    groups.plate.append(lifeEl);
  }
  /* the layer's state: full + the video done = alive; LITE = less (4 flames flicker, 3 motes, the haze; no video, so at
     once); static / reduced motion = one calm static glow; else hidden */
  function lifeSync() {
    if (!J || !J.video || !J.life) return; lifeBuild();
    const calm = life === "static" || B.reduced, lite = !calm && life !== "full", on = calm || lite || (done && !(base && base.dataset.idle));
    lifeEl.dataset.mode = calm ? "calm" : lite ? "lite" : "alive"; lifeEl.classList.toggle("on", on); lifeEl.classList.toggle("off", !(running || calm));
  }

  /* ── the tilt: the gyroscope when it speaks, else a slow drift ── */
  let tx = 0, ty = 0, gx = 0, gy = 0, gyroAt = -1e9, untilt = null;
  function gyro(on) {
    if (on && !untilt && life === "full") untilt = tilt(B, (x, y) => { gx = x; gy = y; gyroAt = performance.now(); });
    if (!on && untilt) { untilt(); untilt = null; }
  }

  /* ── the dolly ── */
  let dol = { p: 0, x: .5, y: .5, v: 1 }, walk = [], dolN = 0;
  function dolly(x, y, dir, ms = 1050, veil = 1) {   // veil: how dark the end of the walk goes (0: none, the next scene crossfades over it)
    dol.x = x; dol.y = y; dol.v = veil;
    if (B.reduced || life === "static") ms = Math.min(ms, 260);
    const from = dol.p, to = dir > 0 ? 1 : 0, t1 = performance.now(), n = ++dolN;   // a newer walk (Back mid-walk: it turns round, from here) ends this one
    const at = (k) => from + (to - from) * (dir > 0 ? k * k * k * (k * (6 * k - 15) + 10) : ease(k));
    compositorWalk(at, ms);
    return new Promise((res) => {
      const step = () => { if (n !== dolN) { res(); return; } const k = Math.min(1, (performance.now() - t1) / ms); dol.p = at(k);
        if (!running) frame(performance.now()); if (k < 1) requestAnimationFrame(step); else { frame(performance.now()); walk.forEach((a) => a.cancel()); walk = []; res(); } };
      requestAnimationFrame(step);
    });
  }
  /* the walk runs on the compositor: the same transforms and fades frame() writes, sampled into Web Animations (they
     win over the inline styles while they run), so a busy main thread (a station being laid out, a video starting)
     never stalls the zoom. frame() takes over again, at the same place, when it ends */
  function compositorWalk(at, ms) {
    walk.forEach((a) => a.cancel()); walk = [];
    if (!box.W || !root.animate) return;
    const N = 24, ox = dol.x * box.aw, oy = dol.y * box.ah, A = J && J.video ? vA : box.aw * .012, ky = J && J.video ? 0 : .6;
    const ps = Array.from({ length: N + 1 }, (_, i) => at(i / N));
    const anim = (node, frames) => { try { walk.push(node.animate(frames, { duration: ms, fill: "forwards", easing: "linear" })); } catch {} };
    const nodes = [...["plate", ...GROUPS].filter((g) => g === "plate" || groups[g].childElementCount).map((g) => [groups[g], g, -tx * A * par[g], -ty * A * par[g] * ky]),
      [cv, fxg, fxg === "plate" ? -tx * A * par.plate : 0, fxg === "plate" ? -ty * A * par.plate * ky : 0]];
    for (const [node, g, px, py] of nodes) { node.style.transformOrigin = `${ox}px ${oy}px`; anim(node, ps.map((p) => ({ transform: dollyAt(p, g, ox, oy, px, py) }))); }
    if (vig) { anim(vig, ps.map((p) => ({ opacity: 1 - p }))); anim(ext, ps.map((p) => ({ opacity: 1 - p }))); }
    if (groups.fg.childElementCount) anim(groups.fg, ps.map((p) => ({ opacity: 1 - Math.min(1, p * 1.6) })));
    anim(veil, ps.map((p) => ({ opacity: dol.v * Math.max(0, (p - .55) / .45) })));
  }
  function dollyAt(p, g, ox, oy, px, py) {
    const k = 1 + (dolk[g] - 1) * p * p * 1.6 + p * .6;
    const cx = (box.W / 2 - box.ax - ox) * p * .9, cy = (box.H / 2 - box.ay - oy) * p * .9;
    return `translate3d(${(px + cx).toFixed(2)}px, ${(py + cy).toFixed(2)}px, 0) scale(${k.toFixed(4)})`;
  }
  function place(node, g, ox, oy, px, py) {
    node.style.transformOrigin = `${ox}px ${oy}px`;
    node.style.transform = dollyAt(dol.p, g, ox, oy, px, py);
  }

  /* ── the frame ── */
  function frame(now) {
    const t = (now - t0) / 1000, { aw, ah } = box;
    // the hand's tilt when it speaks (eased), else the drift; the camera breathes
    const live = life === "full" && now - gyroAt < 1500;
    const dx = live ? gx : Math.sin(t * .21) * .55 + Math.sin(t * .077) * .35, dy = live ? gy : Math.sin(t * .17 + 1) * .35;
    const still = life === "static" || B.reduced, fixed = still || !camera;
    tx += ((fixed ? 0 : dx) - tx) * (live ? .12 : .04); ty += ((fixed ? 0 : dy) - ty) * (live ? .12 : .04);
    const A = J && J.video ? vA : aw * .012, ky = J && J.video ? 0 : .6, br = fixed ? 0 : Math.sin(t * Math.PI * 2 / 9.5);
    art.style.transform = `scale(${(1 + (J && J.video ? .005 : .006) * br).toFixed(4)})`;
    const ox = dol.x * aw, oy = dol.y * ah;
    for (const g of ["plate", ...GROUPS]) place(groups[g], g, ox, oy, -tx * A * par[g], -ty * A * par[g] * ky);
    place(cv, fxg, ox, oy, fxg === "plate" ? -tx * A * par.plate : 0, fxg === "plate" ? -ty * A * par.plate * ky : 0);
    if (vig) vig.style.opacity = ext.style.opacity = String(1 - dol.p);
    groups.fg.style.opacity = String(1 - Math.min(1, dol.p * 1.6));
    veil.style.opacity = String(dol.v * Math.max(0, (dol.p - .55) / .45));
    for (const f of ticks) f(t, now);
    if (!g2 || !J) return;
    // the light
    const c = g2; c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, aw, ah); c.globalCompositeOperation = "lighter";
    const off = (g) => (fxg === "plate" ? [0, 0] : [-tx * A * par[g], -ty * A * par[g] * .6]);   // a flame rides on its layer (a video scene: the canvas moves with the frame)
    for (const f of flames) {
      f.k = 1 + (still ? .05 * Math.sin(t * .9 + f.ph) : .09 * Math.sin(t * 7.3 * f.sp + f.ph) + .06 * Math.sin(t * 13.7 * f.sp + f.ph * 2) + .04 * Math.sin(t * 2.1 + f.ph));
      const [ox2, oy2] = off(f.g), x = f.x * aw + ox2, y = f.y * ah + oy2, R = Math.max(26, f.s * ah * 9) * (.92 + .12 * f.k);
      c.globalAlpha = clamp(.2 * f.k, 0, .4); c.drawImage(S.light, x - R, y - R * 1.15, R * 2, R * 2);
    }
    for (const m of motes) {   // dust in the candlelight
      m.y -= m.sp * .016; m.x += Math.sin(t * .4 + m.ph) * .00012; if (m.y < .12) { m.y = .95; m.x = .08 + Math.random() * .84; }
      let L = 0; for (const f of flames) { const d2 = (f.x - m.x) ** 2 + ((f.y - m.y) * IH / IW) ** 2; L += f.s * 9 / (d2 * 140 + .04); }
      c.globalAlpha = clamp(L * .55, 0, .85) * (.6 + .4 * Math.sin(t * 1.3 + m.ph)); const r = m.r * aw / 380;
      c.drawImage(S.dot, m.x * aw - r * 2, m.y * ah - r * 2, r * 4, r * 4);
    }
    if (J.stars && !still) for (let i = 0; i < J.stars.length; i++) {   // the dome's stars
      const s = J.stars[i], w = Math.pow(Math.max(0, Math.sin(t * (.6 + (i % 7) * .13) + i * 1.7)), 6);
      if (w < .02) continue; const r = (2.2 + 3 * w) * aw / 470;
      const [ox2, oy2] = off("plate"); c.globalAlpha = w * (.5 + .5 * s.b); c.drawImage(S.star, s.x * aw + ox2 - r, s.y * ah + oy2 - r, r * 2, r * 2);
    }
    for (const f of draws) f(c, t, { aw, ah, off, S, still, flames });
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  }
  function loop(now) { if (!running) return; frame(now); raf = requestAnimationFrame(loop); }
  function run(on) {
    on = on && visible && !document.hidden;
    if (on === running) return; running = on; lifeSync();
    if (on) { raf = requestAnimationFrame(loop); playVideos(true); gyro(true); }
    else { cancelAnimationFrame(raf); playVideos(false); gyro(false); }
  }
  const onVis = () => run(true);
  document.addEventListener("visibilitychange", onVis);
  try { if (B.tg && B.tg.onEvent) { B.tg.onEvent("deactivated", () => run(false)); B.tg.onEvent("activated", onVis); } } catch {}

  return {
    el: root, ready, layout: () => layout(true), setLife, dolly, imgs, groups, safeTop, go,
    /* a lazy station, the tap in the room (its host shown but unseen): laid out now and its video downloading, while the
       room only glows; its show() then has nothing heavy left to do during the walk */
    prime() { if (lazy && !shown) { hdLoad(); if (!warmed) { warmed = true; baseVideo(wantVideo()); } layout(); } },
    get json() { return J; }, get box() { return box; }, get ground() { return groundOk ? GH : 0; }, get life() { return life; }, get flames() { return flames; },
    get dollied() { return dol.p > .5; }, get video() { return base; }, get ended() { return done; },
    onDraw(f) { draws.push(f); }, onTick(f) { ticks.push(f); },
    /* the painting's units under a screen point, and the object there (nearest first) */
    toArt(cx, cy) { const r = root.getBoundingClientRect(); return { x: (cx - r.left - box.ax) / box.aw, y: (cy - r.top - box.ay) / box.ah }; },
    toScreen(x, y) { const r = root.getBoundingClientRect(); return { x: r.left + box.ax + x * box.aw, y: r.top + box.ay + y * box.ah }; },
    hitAt(x, y) {
      if (!J || x < 0 || y < 0 || x >= 1 || y >= 1) return null;
      if (!hit) return J.hotspots.find((h) => x >= h.x && x < h.x + h.w && y >= h.y && y < h.y + h.h) || null;   // boxes (a video scene)
      const i = hit.a[Math.floor(y * hit.h) * hit.w + Math.floor(x * hit.w)] - 1; return i >= 0 ? J.hotspots[i] || null : null;
    },
    show() { visible = true; hdLoad(); if (lazy && !shown) { shown = true; warmed = false; held = true; for (const o of paintings) if (o !== me) o.yield();   // one decoder: the room's tail waits for the station's video
 if (done && !idle) { if (!base) holdLast(); } else { done = false; last.classList.remove("on"); baseVideo(wantVideo()); }   // play-once (idle: false): seen once, its held frame for good (no restart, no fetch)
 lifeSync(); } else if (!lazy && done) baseVideo(wantVideo()); layout(); run(true); },
    /* a station's video goes; play-once (idle: false), once it has shown a frame, it jumps to its held last frame like the
       room's (coming back it is never replayed); else (an idle scene, or a video that never showed) it plays again on the next show */
    hide() { visible = false; run(false); if (lazy && shown) { shown = false; if (!idle && base && !base.dataset.idle && base.classList.contains("on")) finish(base); else baseVideo(false); } else if (!lazy && base) { if (base.dataset.idle) { baseVideo(false); lifeSync(); } else finish(base); } },
    /* a lazy station, before its show(): the finger is down on its object in the room (the glow), so its video starts
       downloading now (not played: only the room's video decodes); cool(): the tap was not completed, it goes again */
    warm() { if (lazy && !shown && !warmed) { warmed = true; hdLoad(); baseVideo(wantVideo()); } },
    cool() { if (warmed && !shown) { warmed = false; baseVideo(false); } },
    dispose() { run(false); removeEventListener("resize", layout); document.removeEventListener("visibilitychange", onVis); paintings.delete(me); if (base) release(base); root.remove(); },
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

/* The Room (v2), the start screen: inside the witch's tower room. The painting lives (living.js): an AI-animated,
   seamless video loop (room2/room3/room3.webm|mp4 over its first frame, the poster) that shifts gently with the phone's
   tilt, its candles' light flickering. LITE, Data Saver, reduced motion or a refused autoplay: the poster alone. No
   labels, no buttons on the painting: only a small menu and a sound icon in a corner.
   - touching an object lights a soft rim round it (its json shape: an ellipse or a polygon in its box); on the very
     first visit every object glows once, in turn;
   - a long press shows its name (HTML in the person's language, fading in like smoke);
   - a tap: the object glows, the camera walks into it (the dolly), then its station opens (onPick; the tarot table
     opens the tarot ritual, the crystal ball Medea's ball). The way back walks out again (show() after a pick);
   - the cat: a station (cat2.js, the yes/no oracle); pressing it purrs. The white owl, rarely, hoots; a tap: it hoots (sound.js owl(): a recorded tawny owl, owl-1/owl-2.m4a). sound.js "owl-only": the owl tap alone sounds.
   Screen readers get one hidden button per object. The same interface as the room before it (main.js): ready, show,
   hide, layout, setTexts, setNew, setLife, dispose.
   The tour (tour.js, TR) lives here: the finger guide that points at three objects with a whispered line; never in a station.
   Finding the rest (the person's own discovery): every station not opened yet breathes a faint glow of its own colour (opacity
   only, out of step with the others) until its first opening (astro.fgOpened, shared with the tour's nudges); the "?" button in
   the top corner shows how many are found ("4/12", gone once all are) and, tapped, names every object with one line of what it
   does (hint_<station>) over the dimmed room; a tap on a name opens that station, a tap anywhere else closes it. */

const ICON = {
  menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><path d="M5 7.5h14M7 12h10M9 16.5h6"/></svg>',
  sound: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.5 9.5h3l4-3.5v12l-4-3.5h-3z"/><path class="on" d="M15 9.2a4 4 0 0 1 0 5.6M17.4 7a7.2 7.2 0 0 1 0 10"/><path class="off" d="M15.5 9.5l5 5M20.5 9.5l-5 5"/></svg>',
};
ICON.help = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M9.2 9.3a2.9 2.9 0 1 1 4.1 2.6c-.8.4-1.3 1-1.3 1.9v.6"/><path d="M12 17.6v.1" stroke-width="2.2"/></svg>';
const NAME = (h) => (h.station ? "st_" + h.station : "obj_" + h.id);
const HOLD_MS = 520;
const SCENES = new Set(["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart", "candles", "cat", "wish", "fate", "academy", "meditation", "chinese", "rituals", "letters"]);   // Medea's own scenes: the walk crossfades straight into them

export function createRoom2({ root, B, T, V, L, TR, life, conn, onPick, onMenu, sound, canTour = () => true, onWarm = () => {}, onCool = () => {}, onDown = () => {}, onPrep = () => {} }) {
  const el = B.el;
  const rv = el("div", "r2"); rv.id = "chRoom"; rv.hidden = true;
  root.querySelector(".ch-stage").after(rv);
  const lv = L.createLiving({ B, V, name: "room3", life, host: rv, conn });   // the wider room: room2/room3 + room3.json
  const touch = el("div", "r2-touch"), name = el("div", "r2-name"), sr = el("div", "r2-sr");
  const mute = el("button", "r2-ic"), menu = el("button", "r2-ic");
  mute.type = menu.type = "button"; mute.innerHTML = ICON.sound; menu.innerHTML = ICON.menu;
  name.setAttribute("aria-hidden", "true");
  const panel = createPanel({ B, T, lv, mute, menu, openTarot: () => { const h = lv.json && lv.json.hotspots.find((x) => x.station === "tarot"); if (h) tap(h); } });
  const ui = el("div", "r2-ui"), help = el("button", "r2-ic r2-help"), count = el("span", "r2-count"), legend = el("div", "r2-legend");
  help.type = "button"; help.innerHTML = ICON.help; help.append(count); ui.append(help); legend.hidden = true;
  rv.append(touch, name, panel.el, legend, ui, sr);
  const hotRim = (id, on) => { const h = lv.json && lv.json.hotspots.find((x) => x.id === id); if (h) rim(h, on); };
  const tour = TR ? TR.createTour({ host: rv, B, T, lv, sound, glow: hotRim, life, openAt: (x, y) => { const p = lv.toArt(x, y), h = lv.hitAt(p.x, p.y); if (h) tap(h); }, canShow: () => canTour() && !busy && !legendOn() && rv.classList.contains("on"), onTourEnd: () => { pulseAll(); hintHelp(); } }) : null;

  /* ── the creatures ── */
  let glintAt = -1e9;
  /* /next: no drawing over the video (the canary loops carry their own light and the cat moves) */
  let creatureT = 0, cawT = 0;
  function creatures(on) {
    clearTimeout(creatureT); clearTimeout(cawT); if (!on || lv.life === "static") return;
    const call = () => { cawT = setTimeout(() => { if (Math.random() < .5) owlHoot(.5, true); call(); }, 45000 + Math.random() * 70000); };   // rare, 6 dB under a tap's hoot
    call();
  }
  function owlHoot(gain = 1, call = false) { if (sound) sound.play("owl", { gain, call }); }   // recorded (audio.json "owl"); call: unprompted (sound.js "owl-only" plays taps only); sfx-raven.m4a is the stations' raven only

  /* ── touch: a rim of light, a long press for the name, a tap ── */
  /* each station's glow colour (data driven: the object's role, from stations.js); k: the look */
  const LOOKS = {
    tarot: { k: "halo", p: ["ember", 4] },     // the round table: a warm candle halo, embers rising
    advisor: { k: "flame", p: ["ember", 3] },  // the black candle (Medea's counsellor): a dark flame, violet-gold, a few embers
    sphere: { k: "pulse", p: ["orbit", 3] },   // the crystal ball: a violet breath, tiny sparks orbiting
    gift: { k: "seam", p: ["mote", 3] },       // the chest: light leaking from the lid's seam, gold motes (the only gold)
    coffee: { k: "steam", p: ["wisp", 3] },    // the cup: thin amber steam
    dream: { k: "page", p: ["lift", 4] },      // the open book: silver-blue sparks lifting off the page
    moon: { k: "glass", p: ["dust", 3] },      // the moon window: a cool shimmer on the glass, moonbeam dust
    aura: { k: "iris", p: ["spark", 3] },      // the mirror: an iridescent violet-teal ripple
    horo: { k: "stars", p: ["star", 4] },      // the dome: star twinkles, a slow thin constellation line
    num: { k: "brass", p: ["glint", 3] },      // the armillary: thin brass ring glints, turning
    chart: { k: "ink", p: ["ink", 3] },        // the scroll: sepia-gold ink shimmer along its edge
    cat: { k: "glass", p: ["dust", 3] },       // the cat on the moonlit sill: a cool moonlight shimmer (its yes/no oracle: cat2.js)
    wish: { k: "flame", p: ["ember", 3] },     // the wish candle: a warm flame glow, a few embers (wish2.js)
    fate: { k: "plain", p: ["dust", 3] },      // the skull: the book of fate, a pale glow (fate2.js)
    academy: { k: "ink", p: ["glint", 3] },    // the shelf books: Medea's Academy, a gold glint along the spines (academy2.js)
    meditation: { k: "plain", p: ["ember", 2] },   // the rug: a slow violet-warm glow (meditation2.js)
    chinese: { k: "flame", p: ["ember", 2] },
    rituals: { k: "flame", p: ["ember", 2] },
    letters: { k: "flame", p: ["ember", 2] },  // the white owl: Medea's letters, one a week (letters2.js)  // the hanging herbs right: the Book of rituals, a soft candle warmth (rituals2.js)  // the hanging bundles: the Chinese horoscope, a red-lantern warmth (chinese2.js)
  };
  const glows = new Map();   // a soft glow in the object's box, invisible at rest
  function makeHint(h) {
    const look = LOOKS[h.station] || { k: "plain" }, g = el("i", `r2-glow hk-${look.k}`); g.dataset.k = h.station || h.id;
    Object.assign(g.style, { left: h.x * 100 + "%", top: h.y * 100 + "%", width: h.w * 100 + "%", height: h.h * 100 + "%" });
    lv.groups.plate.append(g); glows.set(h.id, g); return g;
  }
  lv.ready.then((ok) => { if (ok) { for (const h of lv.json.hotspots) if (h.station) makeHint(h); syncFound(); } });

  /* ── finding the room: the unfound objects breathe, the "?" counts them ── */
  const opened = () => { try { return JSON.parse(B.store.get("astro.fgOpened") || "[]"); } catch { return []; } };
  const stationsAll = () => (lv.json ? lv.json.hotspots.filter((h) => h.station) : []);
  function syncFound() {
    const seen = opened(), all = stationsAll(), n = all.filter((h) => seen.includes(h.station)).length;
    all.forEach((h, i) => { const g = glows.get(h.id); if (!g) return;
      g.classList.toggle("fresh", !seen.includes(h.station)); g.style.animationDelay = (-(i * 1.37) % 4.2).toFixed(2) + "s"; });
    const done = all.length > 0 && n >= all.length;
    count.textContent = all.length ? `${n}/${all.length}` : ""; count.hidden = done || !all.length;
    help.setAttribute("aria-label", T("hint_help") + (all.length ? ". " + (done ? T("hint_allFound") : T("hint_found", { n, all: all.length })) : ""));
  }
  function found(s) {
    if (!s) return; const l = opened(); if (l.includes(s)) return;
    l.push(s); B.store.set("astro.fgOpened", JSON.stringify(l)); syncFound();
  }
  /* the "?" glows softly after the tour (or on a visit with the tour already done) until it is used once */
  function hintHelp() { if (!B.store.get("astro.helpSeen")) help.classList.add("hint"); }

  /* ── the "?": every object's name and what it does, over the dimmed room ── */
  const legendOn = () => !legend.hidden;
  function openLegend() {
    if (busy || !lv.json) return;
    if (tour && tour.mode === "tour") tour.next(); else if (tour) tour.stop();
    help.classList.remove("hint"); B.store.set("astro.helpSeen", "1");
    legend.replaceChildren(); const r = rv.getBoundingClientRect(), W = r.width, H = r.height, top = lv.safeTop() + 64, seen = opened();
    const note = el("p", "r2-lg-note"); note.textContent = T("hint_close"); legend.append(note);
    legend.hidden = false;
    const placed = [], BOTTOM = () => (panel.el.offsetHeight || 0);
    // the lower objects first: their labels sit on the object, the ones above move up out of the way if they would meet
    const list = stationsAll().slice().sort((a, b) => (b.y + b.h / 2) - (a.y + a.h / 2));
    for (const h of list) {
      const b = el("button", "r2-lg" + (seen.includes(h.station) ? "" : " new")); b.type = "button";
      const t = el("b"), d = el("span"); t.textContent = T(NAME(h)); d.textContent = T("hint_" + h.station); b.append(t, d);
      b.addEventListener("click", (e) => { e.stopPropagation(); closeLegend(); tap(h); });
      legend.append(b);
      const c = lv.toScreen(h.x + h.w / 2, h.y + h.h / 2), bw = b.offsetWidth, bh = b.offsetHeight;
      let x = Math.max(8, Math.min(W - 8 - bw, c.x - r.left - bw / 2)), y = Math.max(top, Math.min(H - 12 - bh - BOTTOM(), c.y - r.top - bh / 2));   // above the bottom panel
      // the nearest free spot: the label's own column first, then the left and right edges; up or down in 6 px steps
      const free = (px, py) => !placed.some((q) => px < q.x + q.w + 4 && q.x < px + bw + 4 && py < q.y + q.h + 4 && q.y < py + bh + 4);
      const lo = top, hi = Math.max(top, H - 12 - bh - BOTTOM()); let best = null;
      for (const px of [x, 8, W - 8 - bw]) for (let d = 0; d <= hi - lo; d += 6) {
        const hit = [y - d, y + d].find((py) => py >= lo && py <= hi && free(px, py));
        if (hit != null) { if (!best || d + (px === x ? 0 : 30) < best.d) best = { x: px, y: hit, d: d + (px === x ? 0 : 30) }; break; }
      }
      if (best) { x = best.x; y = best.y; }
      b.style.transform = `translate3d(${x.toFixed(0)}px, ${y.toFixed(0)}px, 0)`; placed.push({ x, y, w: bw, h: bh });
    }
    B.haptic.tap(); requestAnimationFrame(() => legend.classList.add("on"));
  }
  function closeLegend() { if (legend.hidden) return; legend.classList.remove("on"); legend.hidden = true; legend.replaceChildren(); }
  legend.addEventListener("click", () => { closeLegend(); if (tour) tour.start(); });
  help.addEventListener("click", () => (legendOn() ? closeLegend() : openLegend()));

    function rim(h, on) {
    if (!h) return;
    const g = glows.get(h.id) || makeHint(h);
    g.classList.toggle("on", on);
  }
  let down = null, holdT = 0, nameT = 0, busy = false, last = null;
  function showName(h) {
    const { x, y } = lv.toScreen(h.x + h.w / 2, h.y), r = rv.getBoundingClientRect();
    name.textContent = T(NAME(h)); name.style.left = Math.max(70, Math.min(r.width - 70, x - r.left)) + "px";
    name.style.top = Math.max(r.top + lv.safeTop() + 70, y - r.top - 8) + "px";   // under the insets and the header
    name.classList.remove("on"); void name.offsetWidth; name.classList.add("on");
    clearTimeout(nameT); nameT = setTimeout(() => name.classList.remove("on"), 2200);
  }
  touch.addEventListener("pointerdown", (e) => {
    if (busy) return; const p = lv.toArt(e.clientX, e.clientY), h = lv.hitAt(p.x, p.y);
    down = { h, x: e.clientX, y: e.clientY, held: false }; if (!h) return;
    rim(h, true); try { touch.setPointerCapture(e.pointerId); } catch {}
    if (h.station) { onWarm(h.station); onDown(h.station); }   // the glow starts: the station's video starts downloading (cancelled if the tap is not completed), its own sound at once
    holdT = setTimeout(() => { if (down && down.h === h) { down.held = true; B.haptic.soft && B.haptic.soft(); showName(h); } }, HOLD_MS);
  });
  touch.addEventListener("pointermove", (e) => { if (down && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 12) { clearTimeout(holdT); rim(down.h, false); if (down.h.station) onCool(down.h.station); down = null; } });
  const up = (e, cancel) => {
    clearTimeout(holdT); const d = down; down = null; if (!d || !d.h) return;
    setTimeout(() => rim(d.h, false), d.held ? 900 : 260);
    if (!cancel && !d.held) tap(d.h); else if (d.h.station) onCool(d.h.station);
  };
  touch.addEventListener("pointerup", (e) => up(e, false)); touch.addEventListener("pointercancel", (e) => up(e, true));
  touch.addEventListener("contextmenu", (e) => e.preventDefault());

  function tap(h) {
    if (busy || !rv.classList.contains("on")) return;
    if (h.id === "owl") { owlHoot(); if (!h.station) { B.haptic.tap(); return; } }   // the owl hoots, then brings the week's letter (letters2.js)
    pick(h);
  }
  async function pick(h) {
    busy = true; last = h; panel.off(true); onPrep(h.station); B.haptic.tap(); rim(h, true); if (sound) sound.play("whoosh"); if (tour) { tour.opened(h.station); tour.stop(); } found(h.station);
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 220));
    if (SCENES.has(h.station)) return into(h);
    await lv.dolly(h.x + h.w / 2, h.y + h.h / 2, 1);
    rim(h, false); onPick(h.station);
    rv.classList.add("out");
    setTimeout(() => { rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); busy = false; }, B.reduced ? 0 : 380);
  }

  /* the tarot table and the crystal ball: the walk never goes dark; over its second half Medea's scene (made while the
     room idled: main.js) crossfades in over the zoomed object, so nothing else is ever seen between the two. The room
     goes only once she is there (onPick's promise); if she cannot come, the camera walks back out */
  const aim = (h) => (h.station === "sphere" && lv.json.ball ? lv.json.ball : h.station === "moon" && lv.json.moon ? lv.json.moon   // the ball: into the glass itself; the window: into the moon
    : { x: h.x + h.w / 2, y: h.y + h.h / 2 });
  async function into(h) {
    const { x, y } = aim(h), walk = lv.dolly(x, y, 1, 1050, 0);
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 520));
    const ok = await onPick(h.station); await walk; rim(h, false);
    if (ok === false) { last = null; if (sound && sound.setScene) sound.setScene("room"); await lv.dolly(x, y, -1, 1050, 0); busy = false; panel.off(false); return; }
    await new Promise((r) => setTimeout(r, B.reduced ? 0 : 720));   // her scene is fully opaque before the room goes (a slow frame must never show a gap between the two)
    rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); busy = false;
  }

  /* the hidden buttons (screen readers, keyboards, the scripts) */
  const buttons = new Map();
  lv.ready.then((ok) => { if (!ok) return;
    for (const h of lv.json.hotspots) { const b = el("button"); b.type = "button"; b.dataset.id = h.id; b.addEventListener("click", () => tap(h)); sr.append(b); buttons.set(h.id, b); }
    setTexts(); });
  function setTexts() {
    for (const [id, b] of buttons) { const h = lv.json.hotspots.find((x) => x.id === id); b.textContent = T(NAME(h)); }
    menu.setAttribute("aria-label", T("compass")); syncMute(); panel.setTexts(); syncFound(); if (tour) tour.setTexts();
  }
  /* a faint pulse on the sound button until the audio runs (a muted profile has none) */
  const waiting = () => document.documentElement.dataset.soundMode !== "owl-only" && B.store.get("astro.sound") !== "off" && document.documentElement.dataset.audio !== "running";   // "owl-only": nothing to wait for
  document.addEventListener("astro:audio", () => mute.classList.toggle("wait", waiting()));
  function syncMute() { const on = B.store.get("astro.sound") !== "off"; mute.classList.toggle("muted", !on); mute.classList.toggle("wait", waiting()); mute.setAttribute("aria-label", T(on ? "soundOff" : "soundOn")); mute.setAttribute("aria-pressed", String(!on)); }
  mute.addEventListener("click", () => { const on = B.store.get("astro.sound") === "off"; B.store.set("astro.sound", on ? "on" : "off"); B.haptic.tap(); syncMute();
    document.dispatchEvent(new CustomEvent("astro:sound", { detail: on })); });
  menu.addEventListener("click", () => { B.haptic.tap(); onMenu(); });

  /* the first visit: every object glows once, in turn, to show it is alive */
  function pulseAll(delay = 300) { if (lv.json) lv.json.hotspots.forEach((h, i) => setTimeout(() => { rim(h, true); setTimeout(() => rim(h, false), 650); }, delay + i * 140)); }
  function firstPulse() {   // with the tour still to come, the glow waits for its last word ("touch anything that glows")
    if (B.store.get("astro.r2Seen") || !lv.json) return; B.store.set("astro.r2Seen", "1");
    if (!(tour && !B.store.get("astro.ghTour"))) pulseAll(900);
  }

  return {
    el: rv, ready: lv.ready, setTexts, layout: () => lv.layout(), living: lv,
    get visible() { return !rv.hidden; },
    /* instant: at once, no fade in (under a scene that fades out over it: nothing behind the room is ever seen) */
    show({ instant } = {}) {
      if (!rv.hidden) return; rv.hidden = false; lv.show(); syncMute(); creatures(true); panel.on(); if (tour) lv.ready.then(() => { if (!rv.hidden) tour.start(); });
      if (instant) { rv.style.transition = "none"; rv.classList.add("on"); void rv.offsetWidth; rv.style.transition = ""; }
      else requestAnimationFrame(() => rv.classList.add("on"));
      if (last) { const h = last, p = aim(h); last = null; busy = true; lv.dolly(p.x, p.y, -1, 1050, SCENES.has(h.station) ? 0 : 1).then(() => { busy = false; }); }
      else lv.ready.then(firstPulse);
      lv.ready.then(() => { syncFound(); if (B.store.get("astro.ghTour")) hintHelp(); });
    },
    openLegend, closeLegend, get legendOn() { return legendOn(); },   // scripts and tests
    hide() { closeLegend(); rv.classList.remove("on", "out"); rv.hidden = true; lv.hide(); creatures(false); panel.stop(); if (tour) tour.stop(); },
    get panel() { return panel; },
    get tour() { return tour; },
    replayTour() { if (tour) { tour.replay(); return true; } return false; },
    setNew() {},   // no badges on the painting: what is new today glows when the room is first touched
    setLife(level) { lv.setLife(level); if (tour) tour.setLife(level); },
    tap(id) { const h = lv.json && lv.json.hotspots.find((x) => x.id === id); if (h) tap(h); },   // scripts and tests
    dispose() { creatures(false); if (tour) tour.dispose(); lv.dispose(); rv.remove(); },
  };
}

/* ── /next: the room's own bottom panel. On a tall phone the 9:16 picture leaves a strip under it (Telegram full screen
   on a 1080x2412 phone: ~10% of the screen); the panel fills it, from the picture's bottom to the bottom safe area (the
   gesture bar), at least 56 px. A smaller strip: a slim bar over the picture's bottom edge, lowered (36 px at least)
   until it covers no hotspot; `touches` lists any it still would. It holds the sound and menu buttons (no longer at the
   top), the balance, one line of Medea's own offers turning every ~6 s (a tap opens it) and, only when the server says
   STARS_ENABLED, the slot of the coin packs and Medea's Circle. No images, no network of its own, no sound. ── */
const COIN = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#e2bd6a"/><circle cx="12" cy="12" r="8.2" fill="none" stroke="#7d5c24" stroke-width=".8"/><path d="M12 6.5l1.4 4.1 4.1 1.4-4.1 1.4L12 17.5l-1.4-4.1L6.5 12l4.1-1.4z" fill="#5b3f12"/></svg>';
const PN_MIN = 56, PN_SLIM = 44, PN_LOW = 36, PN_TURN = 6000;
function createPanel({ B, T, lv, mute, menu, openTarot }) {
  const el = B.el, pn = el("div", "r2-pn"), coins = el("span", "r2-pn-coins"), val = el("b"), slot = el("button", "r2-pn-slot"), msg = el("button", "r2-pn-msg"), txt = el("span");
  msg.type = slot.type = "button"; coins.innerHTML = COIN; coins.append(val); slot.innerHTML = COIN + "<i>+</i>"; slot.hidden = true; msg.append(txt);
  pn.append(mute, coins, slot, msg, menu);
  /* the balance mirrors the app's coin pill (#chCoinVal: setCoins writes it, its count-up included) */
  const src = document.getElementById("chCoinVal");
  const syncCoins = () => { val.textContent = src && src.textContent ? src.textContent : String((B.S.user && B.S.user.coins) || 0); };
  if (src && typeof MutationObserver !== "undefined") new MutationObserver(syncCoins).observe(src, { childList: true, characterData: true, subtree: true });
  const openLink = (url) => { try { if (B.tg && B.tg.openTelegramLink && /^https:\/\/t\.me\//.test(url)) return B.tg.openTelegramLink(url); } catch {} window.open(url, "_blank", "noopener"); };
  let items = [], i = 0, timer = 0, live = false, joined = false, touches = [], hgt = 0;
  /* the offers: the free card of the day (the tarot table), an invite (the invite share), the channel (only when the
     server lists that quest: QUEST_CHANNEL set; first a tap opens the channel, then a tap collects) */
  function build() {
    const w = (B.Wallet && B.Wallet.w) || {}, e = w.earn || {}, out = [{ id: "card", text: T("pn_card"), go: openTarot }];
    if (e.invite) out.push({ id: "invite", text: T("pn_invite", { a: e.invite.reward, b: e.invite.friend_reward }),
      go: () => openLink(`https://t.me/share/url?url=${encodeURIComponent(e.invite.link)}&text=${encodeURIComponent(T("x2_nc_inviteText"))}`) });
    const q = (e.quests || []).find((x) => x.id === "channel" && x.url && !x.done);
    if (q) out.push({ id: "channel", text: T(joined ? "pn_collect" : "pn_channel", { n: q.reward }), go: () => channel(q) });
    items = out; slot.hidden = !(w.stars && w.stars.enabled);
  }
  async function channel(q) {
    if (!joined) { joined = true; openLink(q.url); build(); put(); return; }
    try { await B.api("POST", "/api/quests/channel/claim"); await B.Wallet.refresh(); }
    catch (err) { B.toast(err.code === "not_ready" ? T("x2_nc_notyet") : B.errText(err)); }
  }
  function put() { if (!items.length) return; i %= items.length; const it = items[i]; txt.textContent = it.text; msg.dataset.id = it.id; msg.setAttribute("aria-label", it.text); }
  function turn() {
    clearTimeout(timer); if (!live || items.length < 2) return;
    timer = setTimeout(() => { msg.classList.add("fade"); timer = setTimeout(() => { i = (i + 1) % items.length; put(); msg.classList.remove("fade"); turn(); }, B.reduced ? 0 : 420); }, PN_TURN);
  }
  msg.addEventListener("click", () => { const it = items[i]; if (!it || !live) return; B.haptic.tap(); it.go(); });
  slot.addEventListener("click", () => { B.haptic.tap(); document.dispatchEvent(new CustomEvent("astro:packs")); });
  document.addEventListener("astro:wallet", () => { build(); put(); turn(); });
  /* the height: the strip under the clip's own box (living.js box.vy/vh) above the bottom safe area (the padding) */
  function fit() {
    const b = lv.box; if (!b || !b.H || b.vh == null) return;
    const safe = parseFloat(getComputedStyle(pn).paddingBottom) || 0, strip = Math.floor(b.H - (b.vy + b.vh) - safe), spots = lv.json ? lv.json.hotspots : [];
    const hits = (h) => spots.filter((s) => b.ay + (s.y + s.h) * b.ah > b.H - safe - h && b.ax + (s.x + s.w) * b.aw > 0 && b.ax + s.x * b.aw < b.W).map((s) => s.id);
    let h = strip, slim = strip < PN_MIN;
    if (slim) { h = PN_SLIM; const lowest = Math.max(0, ...spots.filter((s) => hits(h).includes(s.id)).map((s) => b.ay + (s.y + s.h) * b.ah));
      if (lowest) h = Math.max(PN_LOW, Math.floor(b.H - safe - lowest)); }
    touches = hits(h); hgt = h;
    pn.style.height = h + safe + "px"; pn.classList.toggle("slim", slim); pn.dataset.h = h;
  }
  lv.el.addEventListener("lv-layout", fit);
  try { const tg = B.tg; if (tg && tg.onEvent) for (const ev of ["viewportChanged", "safeAreaChanged", "contentSafeAreaChanged"]) tg.onEvent(ev, () => requestAnimationFrame(fit)); } catch {}
  lv.ready.then(() => { fit(); build(); put(); });
  function setTexts() { slot.setAttribute("aria-label", T("pn_packs")); coins.setAttribute("aria-label", T("pn_coins")); build(); put(); }
  return {
    el: pn, fit, setTexts,
    on() { live = true; pn.classList.remove("off"); syncCoins(); build(); put(); fit(); requestAnimationFrame(fit); turn(); },
    off(x) { if (!x) return this.on(); live = false; clearTimeout(timer); msg.classList.remove("fade"); pn.classList.add("off"); },
    stop() { live = false; clearTimeout(timer); pn.classList.add("off"); },
    get items() { return items.map((x) => x.id); }, get current() { return items[i] ? items[i].id : null; },
    get touches() { return touches; }, get height() { return hgt; },
  };
}

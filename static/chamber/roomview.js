/* The Room: the start screen. One painting of the whole room (scene/room.webp) covers the screen; every object in it is
   a tap area (room-hotspots.js) with a soft gold ring and its name in the person's language (HTML, never text in the
   image). A tap zooms toward the object and hands over to the station (main.js opens it exactly as from the compass).
   Idle life is CSS only (flames, glows, the dome's stars, drifting motes): "full" on FULL, a few on LITE, none ("static")
   on Data Saver, weak phones and reduced motion. If the painting cannot load, `ready` resolves false and the room stays
   as before (main.js). */

const IW = 941, IH = 1672;   // the painting's size (scripts/room_assets.py)
const MIN = 44;              // the smallest tap area, css px
const ZOOM_MS = 460;

export function createRoomView({ root, B, T, V, H, life, onPick }) {
  const el = B.el, url = (f) => new URL(`./scene/${f}?v=${V}`, import.meta.url).href;
  const rv = el("div", "rv"); rv.id = "chRoom"; rv.dataset.life = life; rv.hidden = true;
  const back = el("img", "rv-back"), art = el("div", "rv-art"), lq = el("img", "rv-lq"), img = el("img", "rv-img");
  back.alt = lq.alt = img.alt = ""; back.setAttribute("aria-hidden", "true"); lq.setAttribute("aria-hidden", "true");
  img.decoding = "async"; back.src = lq.src = url("room-lq.webp"); img.src = url("room.webp");
  const lifeBox = el("div", "rv-life"); lifeBox.setAttribute("aria-hidden", "true");
  art.append(lq, img, lifeBox);
  const spots = el("div", "rv-spots");
  rv.append(back, art, spots);
  root.querySelector(".ch-stage").after(rv);

  /* ── idle life: positions in the painting's units, as % of the art box ── */
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const dot = (cls, x, y, style = "") => { const i = el("i", cls); i.style.cssText = `left:${(x * 100).toFixed(2)}%;top:${(y * 100).toFixed(2)}%;${style}`; return i; };
  function buildLife(level) {
    lifeBox.replaceChildren(); if (level === "static") return;
    const full = level === "full";
    for (const f of H.FLAMES.slice(0, full ? H.FLAMES.length : 5)) lifeBox.append(dot("rv-fl", f.x, f.y, `--s:${f.s};animation-delay:${(-rnd() * 3).toFixed(2)}s;animation-duration:${(1.6 + rnd() * 1.4).toFixed(2)}s`));
    for (const g of H.GLOWS.slice(0, full ? H.GLOWS.length : 1)) lifeBox.append(dot("rv-glow " + g.c, g.x, g.y, `--s:${g.s};animation-delay:${(-rnd() * 5).toFixed(2)}s`));
    for (let k = 0; k < (full ? 14 : 6); k++) lifeBox.append(dot("rv-star", H.SKY.x + rnd() * H.SKY.w, H.SKY.y + rnd() * H.SKY.h, `animation-delay:${(-rnd() * 6).toFixed(2)}s;animation-duration:${(3 + rnd() * 4).toFixed(2)}s`));
    if (full) for (let k = 0; k < 8; k++) lifeBox.append(dot("rv-mote", .15 + rnd() * .7, .45 + rnd() * .45, `--dx:${((rnd() - .5) * 60).toFixed(0)}px;animation-delay:${(-rnd() * 18).toFixed(2)}s;animation-duration:${(14 + rnd() * 10).toFixed(2)}s`));
  }
  buildLife(life);

  /* ── the tap areas ── */
  const buttons = new Map();
  for (const h of H.HOTSPOTS) {
    const b = el("button", "rv-hs"); b.type = "button"; b.dataset.id = h.id;
    b.append(el("i", "rv-ring"), el("span", "rv-name"));
    b.addEventListener("click", () => pick(h.id));
    spots.append(b); buttons.set(h.id, b);
  }
  function setTexts() {
    for (const [id, b] of buttons) { b.querySelector(".rv-name").textContent = T("st_" + id); b.setAttribute("aria-label", `${T("st_" + id)}: ${T("sub_" + id)}`); }
  }
  setTexts();

  /* ── layout: cover the screen (contain when cover would hide over a fifth of the painting: desktop, landscape) ── */
  let box = null;
  function layout() {
    if (rv.hidden) return;
    const W = rv.clientWidth, Hh = rv.clientHeight; if (!W || !Hh) return;
    let s = Math.max(W / IW, Hh / IH);
    if (1 - W / (IW * s) > .2 || 1 - Hh / (IH * s) > .2) s = Math.min(W / IW, Hh / IH);
    const aw = IW * s, ah = IH * s, ax = (W - aw) / 2, ay = (Hh - ah) / 2;
    box = { ax, ay, aw, ah };
    Object.assign(art.style, { left: ax + "px", top: ay + "px", width: aw + "px", height: ah + "px" });
    const top = root.querySelector(".ch-top"), y0 = top ? top.getBoundingClientRect().bottom + 4 : 0, y1 = Hh - 4;
    for (const h of H.HOTSPOTS) {
      let l = Math.max(0, ax + h.x * aw), r = Math.min(W, ax + (h.x + h.w) * aw);
      let t = Math.max(y0, ay + h.y * ah), b = Math.min(y1, ay + (h.y + h.h) * ah);
      if (b - t < MIN && h.grow && ay + h.y * ah < y0) { l = ax + h.grow[0] * aw; r = ax + h.grow[1] * aw; t = y0; b = y0 + MIN; }   // under the top bar
      if (r - l < MIN) { const c = (l + r) / 2; l = c - MIN / 2; r = c + MIN / 2; }
      if (b - t < MIN) { const c = (t + b) / 2; t = c - MIN / 2; b = c + MIN / 2; }
      Object.assign(buttons.get(h.id).style, { left: l + "px", top: t + "px", width: r - l + "px", height: b - t + "px" });
    }
    // a name near the screen's edge slides in to stay whole (measured on show and resize only)
    for (const b of buttons.values()) {
      const n = b.querySelector(".rv-name"); n.style.marginLeft = "";
      const q = n.getBoundingClientRect(), over = q.right - (W - 6), under = 6 - q.left;
      if (over > 0) n.style.marginLeft = -over + "px"; else if (under > 0) n.style.marginLeft = under + "px";
    }
  }
  addEventListener("resize", layout);

  /* ── a tap: zoom toward the object, then the station ── */
  let busy = false;
  function pick(id) {
    if (busy || !rv.classList.contains("on")) return; busy = true;
    const b = buttons.get(id).getBoundingClientRect(), cx = b.left + b.width / 2, cy = b.top + b.height / 2;
    if (box) art.style.transformOrigin = `${cx - box.ax}px ${cy - box.ay}px`;
    rv.classList.add("out"); onPick(id);
    setTimeout(() => { rv.classList.remove("on", "out"); rv.hidden = true; art.style.transformOrigin = ""; busy = false; }, B.reduced ? 0 : ZOOM_MS);
  }

  const ready = (img.decode ? img.decode() : new Promise((res, rej) => { img.onload = res; img.onerror = rej; }))
    .then(() => { art.classList.add("loaded"); return true; }, () => false);

  return {
    el: rv, ready, setTexts, layout,
    get visible() { return !rv.hidden; },
    show() { if (!rv.hidden) return; rv.hidden = false; layout(); requestAnimationFrame(() => rv.classList.add("on")); },
    hide() { rv.classList.remove("on", "out"); rv.hidden = true; },
    setNew(map) { for (const [id, b] of buttons) b.classList.toggle("is-new", !!map[id]); },
    setLife(level) { if (rv.dataset.life === level) return; rv.dataset.life = level; buildLife(level); },
    dispose() { removeEventListener("resize", layout); rv.remove(); },
  };
}

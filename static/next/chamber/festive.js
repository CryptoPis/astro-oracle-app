/* The room's New Year dress (the season: 20 December .. 14 January, stations.js newYearOn): snow falling over the painted
   room, a fir garland with small lights along the top, and a gold ornament beside the "?" that opens Medea's New Year
   chest (newyear2.js). Drawn over the room only: nothing touches the painting, the objects or their tap areas
   (pointer-events: none); the ornament is a real button. Reduced motion, Data Saver or a weak phone ("static"): the snow
   lies still and the lights do not twinkle. The snow sleeps while the room is not on screen.
   decorate({ B, T, rv, life, onOpen }) -> { setTexts(), dispose() } */

const STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1.8l2.5 6.4 6.9.5-5.3 4.4 1.7 6.7L12 16.1l-5.8 3.7 1.7-6.7-5.3-4.4 6.9-.5z" fill="currentColor"/><circle cx="12" cy="12" r="2.2" fill="#fff6d8"/></svg>';
const LIGHTS = ["#f6d27a", "#e0584e", "#fff3d6", "#7fc3a2", "#f6d27a", "#c98cf0"];

export function decorate({ B, T, rv, life, onOpen }) {
  const el = B.el, still = life === "static" || !!B.reduced;
  const wrap = el("div", "ny-dress"); wrap.setAttribute("aria-hidden", "true");
  const cv = el("canvas", "ny-snow"), garland = el("div", "ny-garland");
  wrap.append(cv, garland); rv.append(wrap);

  /* the ornament: in the room's top corner, beside the "?" */
  const orn = el("button", "r2-ic ny-orn"); orn.type = "button"; orn.innerHTML = STAR;
  const year = new Date().getMonth() === 11 ? new Date().getFullYear() + 1 : new Date().getFullYear();
  if (B.store.get("astro.nySeen") !== String(year)) orn.classList.add("hint");
  orn.addEventListener("click", (e) => { e.stopPropagation(); B.haptic.tap(); orn.classList.remove("hint"); B.store.set("astro.nySeen", String(year)); onOpen(); });
  const ui = rv.querySelector(".r2-ui"); if (ui) ui.prepend(orn); else rv.append(orn);

  /* ── the garland: swags of fir between hooks, small lights along each swag, a star at every hook ── */
  function drawGarland(W) {
    const n = Math.max(3, Math.round(W / 95)), sw = W / n, dip = 22, H = 46, ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg"); svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("width", W); svg.setAttribute("height", H);
    let d = "", lights = "", stars = "";
    for (let i = 0; i < n; i++) {
      const x0 = i * sw, x1 = x0 + sw, cx = x0 + sw / 2;
      d += `M${x0.toFixed(1)} 6 Q${cx.toFixed(1)} ${6 + dip * 2} ${x1.toFixed(1)} 6 `;
      for (let k = 1; k <= 4; k++) {   // along the curve: B(t) of the quadratic, t = k/5
        const t = k / 5, x = (1 - t) * (1 - t) * x0 + 2 * (1 - t) * t * cx + t * t * x1, y = 6 + 2 * (1 - t) * t * dip * 2 + 3;
        lights += `<circle class="ny-l" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.6" fill="${LIGHTS[(i * 4 + k) % LIGHTS.length]}" style="animation-delay:${(-((i * 4 + k) * .37) % 2.4).toFixed(2)}s"/>`;
      }
      stars += `<path transform="translate(${x0.toFixed(1)} 6) scale(.55)" d="M0 -9l2.3 5.6 6 .4-4.6 3.8 1.5 5.8L0 3.4l-5.2 3.2 1.5-5.8L-8.3 -3l6-.4z" fill="#e8c473"/>`;
    }
    svg.innerHTML = `<path d="${d}" fill="none" stroke="#123a26" stroke-width="9" stroke-linecap="round"/>`
      + `<path d="${d}" fill="none" stroke="#2c6b45" stroke-width="5" stroke-linecap="round" stroke-dasharray="2 3"/>`
      + `<path d="${d}" fill="none" stroke="#5f9c6c" stroke-width="1.4" stroke-linecap="round" stroke-dasharray="1 5" opacity=".8"/>` + lights + stars;
    garland.replaceChildren(svg);
  }

  /* ── the snow ── */
  let flakes = [], W = 0, H = 0, dpr = 1, ctx = null, raf = 0, poll = 0, t0 = performance.now(), gone = false;
  function layout() {
    const r = rv.getBoundingClientRect(); if (!r.width || !r.height) return false;
    if (r.width === W && r.height === H && ctx) return true;
    W = r.width; H = r.height; dpr = Math.min(devicePixelRatio || 1, 1.5);
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); ctx = cv.getContext("2d");
    const n = Math.round(W * (life === "full" ? .2 : .11));
    flakes = Array.from({ length: n }, () => ({ x: Math.random() * W, y: Math.random() * H, r: .7 + Math.random() * 2.1, v: 14 + Math.random() * 26,
      a: .35 + Math.random() * .5, w: Math.random() * 6.28, s: .4 + Math.random() * .9 }));
    drawGarland(Math.round(W));
    if (still) paint(0);
    return true;
  }
  function paint(t) {
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    for (const f of flakes) {
      const y = still ? f.y : (f.y + t * f.v) % (H + 10) - 5, x = f.x + (still ? 0 : Math.sin(t * f.s + f.w) * 9);
      ctx.globalAlpha = f.a; ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(x, y, f.r, 0, 6.283); ctx.fill();
      if (f.r > 2) { ctx.globalAlpha = f.a * .25; ctx.beginPath(); ctx.arc(x, y, f.r * 2.4, 0, 6.283); ctx.fill(); }
    }
    ctx.globalAlpha = 1;
  }
  const visible = () => !gone && !rv.hidden && !document.hidden && rv.getBoundingClientRect().width > 0;
  function frame(now) {
    raf = 0; if (gone) return;
    if (!visible()) { poll = setTimeout(() => { raf = requestAnimationFrame(frame); }, 600); return; }   // asleep: a look twice a second
    if (layout()) paint((now - t0) / 1000);
    raf = requestAnimationFrame(frame);
  }
  const onResize = () => { W = 0; layout(); };
  addEventListener("resize", onResize);
  requestAnimationFrame(() => { layout(); if (!still) raf = requestAnimationFrame(frame); });
  if (still) rv.addEventListener("transitionend", () => layout(), { passive: true });

  function setTexts() { orn.setAttribute("aria-label", T("ny_open")); orn.title = T("st_newyear"); }
  setTexts();
  return {
    setTexts,
    dispose() { gone = true; cancelAnimationFrame(raf); clearTimeout(poll); removeEventListener("resize", onResize); wrap.remove(); orn.remove(); },
  };
}

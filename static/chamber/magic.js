/* Astro Room: the magic layer over the room (HTML and SVG, both tiers; never text inside an image).
   - the arch: under the top bar, a faint ring of the zodiac's signs turning very slowly, and inside it the station's
     motto written along the arc in the person's language (it changes with the station, a slow crossfade);
   - the sigil: each station's own seal (a star polygon {n/k} in a circle, made here, not drawn by hand) above its name
     on the plaque; it draws itself when the station comes into view;
   - the frame: a thin gilded double rule round the screen with a flourish in each corner, the same on every station;
   - parallax: the arch and the sigil drift a few pixels with the tilt or the finger, against the painting (none with
     reduced motion). */
const NS = "http://www.w3.org/2000/svg";
/* the seal of each station: {n/k} star polygon, the inner mark (0 dot, 1 crescent, 2 cross, 3 eye) */
const SEALS = { tarot: [7, 3, 3], sphere: [5, 2, 0], moon: [6, 2, 1], advisor: [3, 1, 0], dream: [8, 3, 1], num: [9, 4, 0],
  chart: [4, 1, 2], aura: [7, 2, 3], coffee: [6, 1, 0], gift: [5, 1, 2], horo: [12, 5, 0], profile: [6, 1, 3] };

const gcd = (a, b) => (b ? gcd(b, a % b) : a);
/* the SVG path of a seal in a 100 x 100 box (centre 50, 50) */
export function sealPath(n, k, mark) {
  const R = 33, pt = (j) => { const a = -Math.PI / 2 + j * 2 * Math.PI / n; return [50 + R * Math.cos(a), 50 + R * Math.sin(a)]; };
  let d = "";
  for (let s = 0; s < gcd(n, k); s++) {   // a compound star ({6/2}: two triangles) is drawn loop by loop
    const loop = []; let j = s; do { loop.push(pt(j)); j = (j + k) % n; } while (j !== s);
    d += loop.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(2)} ${y.toFixed(2)}`).join("") + "Z";
  }
  if (mark === 1) d += "M56 41A10 10 0 1 0 56 59A8 8 0 1 1 56 41Z";                       // a crescent
  else if (mark === 2) d += "M50 39V61M39 50H61";                                         // a cross
  else if (mark === 3) d += "M38 50Q50 40 62 50Q50 60 38 50ZM50 47.5A2.5 2.5 0 1 0 50 52.5A2.5 2.5 0 1 0 50 47.5Z";   // an eye
  else d += "M50 47A3 3 0 1 0 50 53A3 3 0 1 0 50 47Z";                                    // a dot
  return d;
}

export function createMagic({ root, B, T, engine }) {
  const el = (tag, attrs = {}) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };

  /* ── the arch ── */
  const arch = el("svg", { class: "ch-arch", viewBox: "0 0 400 150", preserveAspectRatio: "xMidYMin meet", "aria-hidden": "true" });
  const C = [200, -150];   // the ring's centre, above the screen: only its lower arc shows
  const ring = el("g", { class: "ch-arch-ring" });
  /* two bands that never meet: the signs ride the outer ring (r 256..280), the motto sits well inside it (r <= 226, its
     tallest letters reach ~212): 30 units of clear night between them at every angle */
  ring.append(el("circle", { cx: C[0], cy: C[1], r: 280, class: "ln" }), el("circle", { cx: C[0], cy: C[1], r: 256, class: "ln dash" }));
  (B.SIGNS || []).forEach((s, i) => {
    const a = (i / 12) * Math.PI * 2, t = el("text", { x: C[0] + Math.cos(a) * 268, y: C[1] + Math.sin(a) * 268, class: "gl",
      transform: `rotate(${(a * 180 / Math.PI - 90).toFixed(1)} ${(C[0] + Math.cos(a) * 268).toFixed(1)} ${(C[1] + Math.sin(a) * 268).toFixed(1)})` });
    t.textContent = B.g ? B.g(s) : ""; ring.append(t);
  });
  const spin = el("g", { class: "ch-arch-spin" }); spin.append(ring);
  const r2 = 226, a0 = 40 * Math.PI / 180, x1 = C[0] - r2 * Math.sin(a0), y1 = C[1] + r2 * Math.cos(a0), x2 = C[0] + r2 * Math.sin(a0);
  const path = el("path", { id: "chArchPath", d: `M${x1.toFixed(1)} ${y1.toFixed(1)}A${r2} ${r2} 0 0 0 ${x2.toFixed(1)} ${y1.toFixed(1)}`, fill: "none" });
  const motto = el("text", { class: "ch-motto" }), tp = el("textPath", { href: "#chArchPath", startOffset: "50%", "text-anchor": "middle" });
  motto.append(tp);
  arch.append(el("defs"), spin, path, motto);
  arch.querySelector("defs").append(path);

  /* ── the sigil on the plaque ── */
  const sig = el("svg", { class: "ch-sigil", viewBox: "0 0 100 100", "aria-hidden": "true" });
  const sigC = el("circle", { cx: 50, cy: 50, r: 44, class: "o" }), sigP = el("path", { class: "s" });
  sig.append(sigC, sigP);
  const plaque = root.querySelector("#chPlaque"); if (plaque) plaque.prepend(sig);
  /* ── the frame ── */
  const frame = document.createElement("div"); frame.className = "ch-frame"; frame.setAttribute("aria-hidden", "true");
  for (const c of ["tl", "tr", "bl", "br"]) { const f = el("svg", { class: c, viewBox: "0 0 46 46" });
    f.append(el("path", { d: "M1 38V11Q1 1 11 1H38M6 28V13Q6 6 13 6H28M17 1Q17 9 9 9" }), el("circle", { cx: 11, cy: 11, r: 1.8 })); frame.append(f); }
  root.prepend(frame);
  root.append(arch);

  let cur = null, swap = 0;
  function show(id) {
    if (id === cur) return; cur = id;
    const seal = SEALS[id] || SEALS.tarot; sigP.setAttribute("d", sealPath(...seal));
    sig.classList.remove("draw"); void sig.getBBox; requestAnimationFrame(() => sig.classList.add("draw"));
    const text = T("motto_" + id); clearTimeout(swap);
    motto.classList.add("out");
    swap = setTimeout(() => { tp.textContent = text && text !== "motto_" + id ? text : ""; motto.style.fontSize = "";
      /* a long motto (Georgian runs longer) shrinks to the arc's visible part rather than running off it */
      try { const room = path.getTotalLength() * .9, w = motto.getComputedTextLength(); if (w > room) motto.style.fontSize = `${(13.5 * room / w).toFixed(2)}px`; } catch {}
      motto.classList.remove("out"); }, cur ? 260 : 0);
  }

  /* ── parallax: a few pixels with the tilt or the finger ── */
  let off = null;
  if (!B.reduced && engine && engine.onFrame) {
    let lx = 0, ly = 0;
    off = engine.onFrame(() => { const p = engine.parallax; if (!p) return; if (Math.abs(p.x - lx) + Math.abs(p.y - ly) < .002) return; lx = p.x; ly = p.y;
      root.style.setProperty("--px", lx.toFixed(3)); root.style.setProperty("--py", ly.toFixed(3)); });
  }
  return { show, seal: (id) => sealPath(...(SEALS[id] || SEALS.tarot)), dispose() { off && off(); arch.remove(); sig.remove(); frame.remove(); } };
}

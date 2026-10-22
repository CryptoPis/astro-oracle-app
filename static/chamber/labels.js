/* Oracle chamber: real HTML text over 3D points (the zodiac on the dome, the signs of the horoscope wheel). Text is
   never painted into a texture: the labels are DOM nodes in the person's language, moved with transform only (no layout),
   and only while their points are in view. items: [{ text, title?, cls? }]; update(points, project, on): points in world
   space, project(v) -> { x, y } in CSS pixels (engine.project), on: whether the set is shown at all. */

/* bounds: () => [top, bottom] in CSS pixels, the band where labels may show (not under the top bar or the name plaque) */
export function createLabels(host, items, { cls = "ch-zl", fade = true, bounds = null } = {}) {
  const box = document.createElement("div"); box.className = `${cls}-box`; box.setAttribute("aria-hidden", "true");
  const nodes = items.map((it) => { const n = document.createElement("span"); n.className = cls + (it.cls ? " " + it.cls : ""); n.textContent = it.text;
    if (it.title) n.title = it.title; n.style.opacity = "0"; box.append(n); return { n, x: -1e4, y: -1e4, shown: false }; });   // hidden until placed
  host.append(box);
  let visible = false;
  return {
    nodes: nodes.map((x) => x.n),
    /* behind: a point behind the eye (project gives nonsense there) is hidden */
    update(points, project, on, behind = () => false) {
      if (on !== visible) { visible = on; box.classList.toggle("on", on); }
      if (!on && fade) return;
      const [top, bottom] = bounds ? bounds() : [-20, innerHeight + 20];
      for (let i = 0; i < nodes.length; i++) { const it = nodes[i], p = points[i]; if (!p) continue;
        const hide = behind(p), s = hide ? null : project(p), show = !!s && s.x > 30 && s.x < innerWidth - 30 && s.y > top && s.y < bottom;
        if (show !== it.shown) { it.shown = show; it.n.style.opacity = show ? "" : "0"; }
        if (show && (Math.abs(s.x - it.x) > .3 || Math.abs(s.y - it.y) > .3)) { it.x = s.x; it.y = s.y; it.n.style.transform = `translate3d(${s.x.toFixed(1)}px, ${s.y.toFixed(1)}px, 0) translate(-50%, -50%)`; } }
    },
    setTexts(texts) { texts.forEach((t, i) => { if (nodes[i]) nodes[i].n.textContent = t; }); },
    dispose() { box.remove(); },
  };
}

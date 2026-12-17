/* Astro Room: the stations' seals (in the list of practices): each one a star polygon {n/k} in a circle, made here,
   not drawn by hand. */
/* the seal of each station: {n/k} star polygon, the inner mark (0 dot, 1 crescent, 2 cross, 3 eye) */
const SEALS = { tarot: [7, 3, 3], sphere: [5, 2, 0], moon: [6, 2, 1], advisor: [3, 1, 0], dream: [8, 3, 1], num: [9, 4, 0],
  chart: [4, 1, 2], aura: [7, 2, 3], coffee: [6, 1, 0], gift: [5, 1, 2], horo: [12, 5, 0], profile: [6, 1, 3], cat: [5, 2, 1], wish: [8, 3, 0], fate: [7, 3, 3], academy: [9, 2, 3], meditation: [8, 1, 1], chinese: [6, 2, 0], rituals: [7, 2, 1], letters: [6, 2, 2] };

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

export const seal = (id) => sealPath(...(SEALS[id] || SEALS.tarot));

/* Oracle chamber (FULL tier): textures. Procedural ones are drawn once on canvases at boot (never any text): stone,
   dark wood, the rug, velvet, parchment, a star chart, glows, smoke and gold engravings made from the
   app's own line art (practiceArt). The room's photographic set (img/*.webp, built by scripts/chamber_assets.py) is
   loaded after the first frames with load(); the shell shows the procedural stand-ins until then. */

const V = new URL(import.meta.url).searchParams.get("v") || "dev";

export function makeTextures(THREE, B) {
  const made = [];
  const canvas = (w, h = w) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return [c, c.getContext("2d")]; };
  const tex = (c, { repeat = null, srgb = true, mips = true } = {}) => {
    const t = new THREE.CanvasTexture(c);
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(repeat[0], repeat[1]); }
    t.anisotropy = 4; if (!mips) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; }
    made.push(t); return t;
  };

  /* small seeded value noise with octaves (fast enough for 256-512 px, done once) */
  function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  function noise(seed, size = 64) {
    const r = rng(seed), g = new Float32Array(size * size); for (let i = 0; i < g.length; i++) g[i] = r();
    const at = (x, y) => g[((y % size + size) % size) * size + ((x % size + size) % size)];
    const sm = (t) => t * t * (3 - 2 * t);
    const v = (x, y) => { const xi = Math.floor(x), yi = Math.floor(y), xf = sm(x - xi), yf = sm(y - yi);
      const a = at(xi, yi), b = at(xi + 1, yi), c = at(xi, yi + 1), d = at(xi + 1, yi + 1);
      return a + (b - a) * xf + (c - a) * yf + (a - b - c + d) * xf * yf; };
    return (x, y, oct = 4) => { let s = 0, amp = .5, f = 1; for (let o = 0; o < oct; o++) { s += v(x * f, y * f) * amp; amp *= .5; f *= 2; } return s; };
  }
  function pixels(w, h, fn) {
    const [c, x] = canvas(w, h), img = x.createImageData(w, h), d = img.data;
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const [r, g, b, a = 255] = fn(i, j), k = (j * w + i) * 4; d[k] = r; d[k + 1] = g; d[k + 2] = b; d[k + 3] = a; }
    x.putImageData(img, 0, 0); return [c, x];
  }

  /* dark ashlar stone: blocks in rows, mortar lines, soft noise; deep indigo-grey */
  function stone() {
    const S = 256, n = noise(3), r = rng(5), rows = 4, rh = S / rows, blocks = [];
    for (let row = 0; row < rows; row++) { let x = row % 2 ? -20 : 0; while (x < S) { const w = 40 + r() * 45; blocks.push([x, row * rh, w, rh, .82 + r() * .3]); x += w; } }
    const shade = new Float32Array(S * S).fill(1), edge = new Float32Array(S * S);
    for (const [bx, by, bw, bh, s] of blocks) for (let j = Math.max(0, by | 0); j < Math.min(S, by + bh); j++) for (let i = Math.max(0, bx | 0); i < Math.min(S, bx + bw); i++) {
      const k = j * S + i, dx = Math.min(i - bx, bx + bw - i), dy = Math.min(j - by, by + bh - j);
      shade[k] = s; edge[k] = Math.min(dx, dy); }
    const [c] = pixels(S, S, (i, j) => { const k = j * S + i, nn = n(i / 24, j / 24, 3), fine = n(i / 5 + 50, j / 5, 1), e = edge[k];
      const mortar = e < 1.4 ? .45 : e < 3 ? .74 + e * .08 : 1;
      const v = shade[k] * mortar * (.78 + nn * .35 + fine * .12);
      return [46 * v, 41 * v, 64 * v]; });
    return c;
  }
  /* dark wood planks with grain */
  function wood(tone = [70, 46, 30]) {
    const S = 256, n = noise(9), r = rng(4), pw = 32, offs = Array.from({ length: 9 }, () => r() * 400), shades = offs.map(() => .8 + r() * .35);
    const [c] = pixels(S, S, (i, j) => { const p = Math.floor(i / pw), x = i - p * pw, y = j + offs[p];
      const grain = .5 + .5 * Math.sin((y * .09 + n(x / 15 + p * 7, y / 60, 3) * 9) * 1.4);
      const seam = x < 1 || x > pw - 1 ? .45 : 1, v = shades[p] * seam * (.7 + grain * .25 + n(i / 7, j / 30, 1) * .2);
      return [tone[0] * v, tone[1] * v, tone[2] * v]; });
    return c;
  }
  /* the round rug: deep burgundy and indigo, gold rings, an eight-pointed star; transparent outside the circle */
  function rug() {
    const S = 512, [c, x] = canvas(S), cx = S / 2, R = S / 2 - 4;
    const g = x.createRadialGradient(cx, cx, 0, cx, cx, R); g.addColorStop(0, "#3a1630"); g.addColorStop(.55, "#2a1238"); g.addColorStop(1, "#1a0f33");
    x.fillStyle = g; x.beginPath(); x.arc(cx, cx, R, 0, 7); x.fill();
    x.strokeStyle = "rgba(226,189,106,.75)"; x.lineWidth = 3;
    for (const rr of [R - 10, R - 24, R * .62, R * .6, R * .3]) { x.beginPath(); x.arc(cx, cx, rr, 0, 7); x.stroke(); }
    x.lineWidth = 1.5; x.strokeStyle = "rgba(226,189,106,.55)";
    for (let i = 0; i < 48; i++) { const a = i * Math.PI / 24, r1 = R - 24, r2 = R * .62; x.beginPath(); x.moveTo(cx + Math.cos(a) * r1, cx + Math.sin(a) * r1);
      x.lineTo(cx + Math.cos(a + Math.PI / 48) * (r1 + r2) / 2, cx + Math.sin(a + Math.PI / 48) * (r1 + r2) / 2); x.lineTo(cx + Math.cos(a) * r2, cx + Math.sin(a) * r2); x.stroke(); }
    x.beginPath(); for (let i = 0; i < 16; i++) { const a = i * Math.PI / 8 - Math.PI / 2, rr = i % 2 ? R * .12 : R * .29; x.lineTo(cx + Math.cos(a) * rr, cx + Math.sin(a) * rr); }
    x.closePath(); x.fillStyle = "rgba(226,189,106,.16)"; x.fill(); x.lineWidth = 2.5; x.strokeStyle = "rgba(226,189,106,.8)"; x.stroke();
    const r = rng(2); x.fillStyle = "rgba(0,0,0,.18)"; for (let i = 0; i < 1500; i++) x.fillRect(r() * S, r() * S, 1, 1);   // pile
    return c;
  }
  function velvet() {
    const S = 256, [c, x] = canvas(S), g = x.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2);
    g.addColorStop(0, "#2d2160"); g.addColorStop(.85, "#17113a"); g.addColorStop(1, "#100c2a"); x.fillStyle = g; x.fillRect(0, 0, S, S);
    x.strokeStyle = "rgba(226,189,106,.8)"; x.lineWidth = 3; x.beginPath(); x.arc(S / 2, S / 2, S / 2 - 8, 0, 7); x.stroke();
    x.lineWidth = 1; x.setLineDash([2, 5]); x.beginPath(); x.arc(S / 2, S / 2, S / 2 - 16, 0, 7); x.stroke(); return c;
  }
  function parchment(S = 256, seed = 7) {
    const n = noise(seed);
    const [c] = pixels(S, S, (i, j) => { const u = i / S - .5, v = j / S - .5, vig = 1 - Math.min(1, (u * u + v * v) * 1.6);
      const b = .72 + n(i / 30, j / 30, 3) * .3 + n(i / 4, j / 4, 1) * .06, k = (.55 + vig * .45) * b;
      return [226 * k, 204 * k, 160 * k]; });
    return c;
  }
  const upscale = (src, S) => { const [, x] = canvas(S); x.imageSmoothingQuality = "high"; x.drawImage(src, 0, 0, S, S); return x; };
  /* a star chart on parchment: circles, dots and constellation lines in brown ink; no letters */
  function starChart() {
    const S = 512, x = upscale(parchment(256, 11), S), r = rng(31), cx = S / 2;
    x.strokeStyle = "rgba(70,44,22,.55)"; x.lineWidth = 1.4;
    for (const rr of [220, 170, 110]) { x.beginPath(); x.arc(cx, cx, rr, 0, 7); x.stroke(); }
    for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6; x.beginPath(); x.moveTo(cx + Math.cos(a) * 110, cx + Math.sin(a) * 110); x.lineTo(cx + Math.cos(a) * 220, cx + Math.sin(a) * 220); x.stroke(); }
    x.fillStyle = "rgba(60,36,18,.85)";
    for (let k = 0; k < 7; k++) { const a = r() * 6.28, d = 40 + r() * 160, pts = [];
      for (let i = 0; i < 4 + (r() * 3 | 0); i++) pts.push([cx + Math.cos(a) * d + (r() - .5) * 90, cx + Math.sin(a) * d + (r() - .5) * 90]);
      x.beginPath(); pts.forEach(([px, py], i) => (i ? x.lineTo(px, py) : x.moveTo(px, py))); x.stroke();
      pts.forEach(([px, py]) => { x.beginPath(); x.arc(px, py, 2 + r() * 2.5, 0, 7); x.fill(); }); }
    for (let i = 0; i < 160; i++) { x.globalAlpha = .3 + r() * .5; x.beginPath(); x.arc(r() * S, r() * S, .6 + r(), 0, 7); x.fill(); }
    x.globalAlpha = 1; return x.canvas;
  }
  function glow(core = "255,248,225", edge = "255,214,150") {
    const S = 128, [c, x] = canvas(S), g = x.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2);
    g.addColorStop(0, `rgba(${core},1)`); g.addColorStop(.18, `rgba(${edge},.55)`); g.addColorStop(.5, `rgba(${edge},.12)`); g.addColorStop(1, `rgba(${edge},0)`);
    x.fillStyle = g; x.fillRect(0, 0, S, S); return c;
  }
  /* a soft gold ring (the "new today" mark on the floor round an object): a gaussian annulus, a faint fill inside */
  function ring() {
    const S = 256, [c, x] = canvas(S), img = x.createImageData(S, S), d = img.data;
    for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { const r = Math.hypot(i - S / 2 + .5, j - S / 2 + .5) / (S / 2), k = (j * S + i) * 4;
      const a = Math.exp(-(((r - .78) / .07) ** 2)) + Math.exp(-(((r - .9) / .025) ** 2)) * .5 + Math.max(0, .78 - r) * .12 * (r < .78 ? 1 : 0);
      d[k] = 255; d[k + 1] = 214; d[k + 2] = 150; d[k + 3] = Math.min(255, a * 255 * (r < 1 ? 1 : 0)); }
    x.putImageData(img, 0, 0); return c;
  }
  function smoke() {
    const S = 128, n = noise(17);
    const [c] = pixels(S, S, (i, j) => { const u = i / S - .5, v = j / S - .5, d = Math.sqrt(u * u + v * v) * 2, f = Math.max(0, 1 - d);
      const a = Math.max(0, n(i / 20, j / 20, 3) - .35) * f * f * 330; return [205, 195, 230, Math.min(255, a)]; });
    return c;
  }
  /* a gold engraving from the app's line art (SVG -> image -> canvas). Resolves to a texture. */
  function engraving(art, size = 256) {
    const svg = B.practiceArt(art, { draw: false, glow: "#e2bd6a" }).replace(/<svg class="[^"]*"/, `<svg width="${size}" height="${size}"`);
    const [c, x] = canvas(size), t = tex(c);
    const img = new Image(); img.decoding = "async";
    img.onload = () => { x.clearRect(0, 0, size, size); x.drawImage(img, 0, 0, size, size); t.needsUpdate = true; };
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    return t;
  }
  const T = {
    stone: tex(stone(), { repeat: [12, 3] }), floor: tex(wood(), { repeat: [8, 8] }), table: tex(wood([58, 36, 26]), { repeat: [1, 1] }),
    rug: tex(rug()), velvet: tex(velvet()), parchment: tex(parchment()), chart: tex(starChart()),   // (the metals are lit PBR now: no matcaps)
    glow: tex(glow(), { srgb: false }), glowCool: tex(glow("235,240,255", "170,190,255"), { srgb: false }),
    glowViolet: tex(glow("240,230,255", "139,108,255"), { srgb: false }), smoke: tex(smoke(), { srgb: false }), ring: tex(ring(), { srgb: false }),
    flatN: (() => { const [c, x] = canvas(4); x.fillStyle = "rgb(128,128,255)"; x.fillRect(0, 0, 4, 4); return tex(c, { srgb: false, mips: false }); })(),   // a flat normal map until the real one arrives
  };
  /* a runtime image (img/<name>.webp), decoded off the main thread where the browser can; sRGB for colour maps */
  function load(name, { srgb = true } = {}) {
    const img = new Image(); img.decoding = "async"; img.src = new URL(`./img/${name}.webp?v=${V}`, import.meta.url).href;
    return img.decode().then(() => { const t = new THREE.Texture(img); if (srgb) t.colorSpace = THREE.SRGBColorSpace;
      t.anisotropy = 4; t.needsUpdate = true; made.push(t); return t; });
  }
  /* a page of the book of dreams, made for the page itself (not a tiling detail map): warm parchment with fibres and
     clouding, foxing towards the edges, faint ruling in sepia ink for the dreams to come, a double ink frame and a
     small crescent with a star at the head, in faded gold. Never any letters or digits. Bug 3d (2026-10-22): the pages
     tiled the 512 / 256 px parchment detail map over 27 cm and looked blurry and low-resolution close up. */
  function page(size = 1024, seed = 23) {
    const W = size, H = Math.round(size * 1.37), [c, x] = canvas(W, H), r = rng(seed), u = W / 1024;
    const base = x.createRadialGradient(W * .5, H * .46, W * .1, W * .5, H * .5, W * .85);
    base.addColorStop(0, "#efe2c4"); base.addColorStop(.7, "#e3d1aa"); base.addColorStop(1, "#cdb383");
    x.fillStyle = base; x.fillRect(0, 0, W, H);
    for (let i = 0; i < 46; i++) { const px = r() * W, py = r() * H, rad = (60 + r() * 220) * u, g = x.createRadialGradient(px, py, 0, px, py, rad);   // clouding
      const dark = r() < .55; g.addColorStop(0, dark ? "rgba(150,112,62,.07)" : "rgba(255,248,226,.08)"); g.addColorStop(1, "rgba(0,0,0,0)"); x.fillStyle = g; x.fillRect(px - rad, py - rad, rad * 2, rad * 2); }
    x.lineCap = "round";
    for (let i = 0; i < 2600; i++) { const px = r() * W, py = r() * H, a = r() * Math.PI, l = (4 + r() * 18) * u;   // fibres
      x.strokeStyle = r() < .5 ? `rgba(120,88,48,${(.03 + r() * .05).toFixed(3)})` : `rgba(255,250,232,${(.04 + r() * .06).toFixed(3)})`;
      x.lineWidth = (.6 + r() * .9) * u; x.beginPath(); x.moveTo(px, py); x.lineTo(px + Math.cos(a) * l, py + Math.sin(a) * l); x.stroke(); }
    for (let i = 0; i < 26; i++) { const edge = r(), px = edge < .5 ? (r() < .5 ? r() * W * .12 : W - r() * W * .12) : r() * W, py = edge >= .5 ? (r() < .5 ? r() * H * .1 : H - r() * H * .1) : r() * H;   // foxing
      const rad = (3 + r() * 14) * u, g = x.createRadialGradient(px, py, 0, px, py, rad); g.addColorStop(0, "rgba(128,78,32,.28)"); g.addColorStop(.6, "rgba(140,92,40,.12)"); g.addColorStop(1, "rgba(0,0,0,0)");
      x.fillStyle = g; x.fillRect(px - rad, py - rad, rad * 2, rad * 2); }
    const ink = "rgba(92,58,30,", m = W * .085;
    x.strokeStyle = ink + ".32)"; x.lineWidth = 1.6 * u; x.strokeRect(m, m, W - 2 * m, H - 2 * m);   // the double frame
    x.strokeStyle = ink + ".2)"; x.lineWidth = 1 * u; x.strokeRect(m + 9 * u, m + 9 * u, W - 2 * m - 18 * u, H - 2 * m - 18 * u);
    x.strokeStyle = ink + ".13)"; x.lineWidth = 1.1 * u;   // the ruling, waiting for the dreams
    for (let y = H * .26; y < H - m - 30 * u; y += 46 * u) { x.beginPath(); x.moveTo(m + 34 * u, y + (r() - .5) * u); x.lineTo(W - m - 34 * u, y + (r() - .5) * u); x.stroke(); }
    { const cx = W / 2, cy = H * .155, R = 52 * u;   // the crescent and a star in faded gold
      { const [mc, mx] = canvas(Math.ceil(R * 2 + 4)), o = R + 2;   // a thin crescent: the moon, its shadow cut away (never a ring that could read as a letter)
        mx.fillStyle = "rgba(176,128,52,.55)"; mx.beginPath(); mx.arc(o, o, R, 0, Math.PI * 2); mx.fill();
        mx.globalCompositeOperation = "destination-out"; mx.beginPath(); mx.arc(o + R * .42, o - R * .22, R * .86, 0, Math.PI * 2); mx.fill();
        x.drawImage(mc, cx - 10 * u - o, cy - o); }
      x.fillStyle = "rgba(176,128,52,.55)";
      const st = (sx, sy, s) => { x.beginPath(); for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4 - Math.PI / 2, rr = k % 2 ? s * .32 : s; x.lineTo(sx + Math.cos(a) * rr, sy + Math.sin(a) * rr); } x.closePath(); x.fill(); };
      st(cx + 44 * u, cy - 22 * u, 15 * u); st(cx - 66 * u, cy + 26 * u, 8 * u); st(cx + 60 * u, cy + 34 * u, 6 * u);
      x.strokeStyle = "rgba(176,128,52,.4)"; x.lineWidth = 1.2 * u; x.beginPath(); x.moveTo(cx - 170 * u, cy + 78 * u); x.lineTo(cx + 170 * u, cy + 78 * u); x.stroke();
      x.fillStyle = "rgba(176,128,52,.5)"; x.beginPath(); x.arc(cx, cy + 78 * u, 3.2 * u, 0, Math.PI * 2); x.fill(); }
    for (const [x0, y0, x1, y1] of [[0, 0, W * .07, 0], [W, 0, W * .93, 0], [0, 0, 0, H * .05], [0, H, 0, H * .95]]) {   // the edges darken and brown
      const g = x.createLinearGradient(x0, y0, x1, y1); g.addColorStop(0, "rgba(120,82,40,.28)"); g.addColorStop(1, "rgba(120,82,40,0)"); x.fillStyle = g; x.fillRect(0, 0, W, H); }
    const t = tex(c); t.anisotropy = 8; return t;
  }
  const track = (t) => { made.push(t); return t; };
  const release = (t) => { if (!t) return; const i = made.indexOf(t); if (i >= 0) made.splice(i, 1); t.dispose(); };
  return { T, tex, engraving, page, load, track, release, canvas, rng, dispose() { made.forEach((t) => t.dispose()); made.length = 0; } };
}

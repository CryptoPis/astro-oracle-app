/* Oracle chamber: the download budget of the hero assets, free of the DOM so it can be tested (tests/test_chamber_budget.py).
   The room first shows its simple objects (the first paint and the photographic set are already counted in `spent`);
   then the hero assets come one station at a time, the one in view first, then its neighbours, until the level's cap.
   Caps (gzip bytes, everything the chamber downloads): High 4 MB, Medium 1.5 MB. On a saving or slow connection nothing
   is fetched (the simple objects stay); on 3G High plans like Medium. Every byte counted is what the server sends (gzip). */

export const CAP = { high: 4000000, medium: 1500000 };
export const FIRST_PAINT_CAP = { high: 1500000, medium: 800000 };

/* the connection: "save" (Data Saver or 2G: nothing), "slow" (3G: plan as Medium), "ok" (also when the browser does not say) */
export function connection(c) {
  if (!c) return "ok";
  if (c.saveData) return "save";
  const t = c.effectiveType || "";
  if (t === "slow-2g" || t === "2g") return "save";
  if (t === "3g" || (typeof c.downlink === "number" && c.downlink > 0 && c.downlink < 1.2)) return "slow";
  return "ok";
}

/* what one downloaded resource cost, as the real server sends it (PerformanceResourceTiming-like { name, transferSize,
   encodedBodySize, decodedBodySize, initiatorType }): a cached file costs 0; a text file that came uncompressed (a
   dev server without gzip) counts as the server's gzip would send it (about 28 %), so the plan is the same in both */
export const GZIP_RATIO = .28, PAGE_MAX = 160000;
export function sentBytes(e) {
  const t = e.transferSize || 0; if (!t) return 0;
  const text = e.initiatorType === "navigation" || /\.(m?js|css|json|html?)(\?|#|$)/.test(e.name || "");
  const raw = e.encodedBodySize > 0 && e.encodedBodySize >= (e.decodedBodySize || 0), b = text && raw ? Math.round(t * GZIP_RATIO) : t;
  // the page itself is about 100 KB as the server sends it; the demo build inlines its images into the page (2.3 MB),
  // which would starve the plan there: the page counts at most PAGE_MAX
  return e.initiatorType === "navigation" ? Math.min(b, PAGE_MAX) : b;
}

/* the stations in loading order: the one in view, then alternately its right and left neighbours on the ring of ten */
export function stationOrder(slots, facing) {
  const out = [], n = slots.length; if (!n) return out;
  const at = (k) => slots.find((s) => s.slot === ((k % 10) + 10) % 10);
  const first = at(facing); if (first) out.push(first.id);
  for (let d = 1; d <= 5; d++) for (const k of [facing + d, facing - d]) { const s = at(k); if (s && !out.includes(s.id)) out.push(s.id); }
  for (const s of slots) if (!out.includes(s.id)) out.push(s.id);
  return out;
}

/* the plan: { variant, maps: size, items: [{ kind: "loader"|"map"|"asset", path, gzip, name? }], total, skipped: [names] }.
   manifest: as written by scripts/hero/build.mjs; level: "high"|"medium"; spent: gzip bytes already downloaded;
   order: station ids in loading order (stationOrder) */
export function plan(manifest, level, { conn = "ok", spent = 0, order = [] } = {}) {
  const out = { variant: null, maps: 0, items: [], total: spent, skipped: [] };
  if (conn === "save" || !manifest || !manifest.assets) { out.skipped = (manifest && manifest.assets || []).map((a) => a.name); return out; }
  const lv = level === "high" && conn !== "slow" ? "high" : "medium";
  out.variant = lv; out.maps = lv === "high" ? 512 : 256;
  const cap = CAP[level === "high" ? "high" : "medium"], maps = new Map((manifest.maps[out.maps] || manifest.maps[String(out.maps)] || []).map((m) => [m.path, m]));
  const taken = new Set();
  const byStation = [...manifest.assets].sort((a, b) => rank(a.station) - rank(b.station));
  function rank(id) { const i = order.indexOf(id); return i < 0 ? 99 : i; }
  for (const a of byStation) {
    const need = [];
    if (!out.items.length) need.push({ kind: "loader", path: manifest.loader.path, gzip: manifest.loader.gzip });
    for (const m of a.mats || []) for (const k of ["c", "n", "r"]) { const p = `tex/${m}_${k}_${out.maps}.webp`; if (maps.has(p) && !taken.has(p)) need.push({ kind: "map", path: p, gzip: maps.get(p).gzip }); }
    const file = a[lv]; need.push({ kind: "asset", name: a.name, station: a.station, path: file.path, gzip: file.gzip });
    const cost = need.reduce((s, x) => s + x.gzip, 0);
    if (out.total + cost > cap) { out.skipped.push(a.name); continue; }
    for (const x of need) { out.items.push(x); if (x.kind === "map") taken.add(x.path); }
    out.total += cost;
  }
  return out;
}

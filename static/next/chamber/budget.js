/* Astro Room: the connection, free of the DOM so it can be tested (tests/test_chamber_budget.py): "save" (Data Saver,
   2G) keeps the paintings still, "slow" (3G or under ~1.2 Mbit/s) and "ok". */
export function connection(c) {
  if (!c) return "ok";
  if (c.saveData) return "save";
  const t = c.effectiveType || "";
  if (t === "slow-2g" || t === "2g") return "save";
  if (t === "3g" || (typeof c.downlink === "number" && c.downlink > 0 && c.downlink < 1.2)) return "slow";
  return "ok";
}

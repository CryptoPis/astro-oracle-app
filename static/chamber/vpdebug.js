/* ?debug=vp: a tiny live readout of the viewport and of the horoscope scene's geometry (a phone test of "the top is cut off").
   Never loaded without the flag. No dependencies; the text is selectable; tap the title line to hide/show the body. */
export function startVpDebug() {
  const pre = document.createElement("pre");
  pre.id = "vpDebug"; pre.setAttribute("aria-hidden", "true");
  pre.style.cssText = "position:fixed;z-index:2147483647;left:4px;right:4px;bottom:4px;margin:0;padding:6px 8px;max-height:55vh;overflow:auto;" +
    "font:11px/1.35 ui-monospace,Menlo,Consolas,monospace;color:#bfffcf;background:rgba(0,0,0,.82);border:1px solid #3a6;border-radius:6px;" +
    "white-space:pre-wrap;word-break:break-all;user-select:text;-webkit-user-select:text;pointer-events:auto;touch-action:pan-y";
  document.body.append(pre);
  /* the safe-area insets are only readable through a probe's padding */
  const probe = document.createElement("div");
  probe.style.cssText = "position:fixed;left:0;top:0;width:0;height:0;visibility:hidden;pointer-events:none;" +
    "padding:env(safe-area-inset-top,0px) env(safe-area-inset-right,0px) env(safe-area-inset-bottom,0px) env(safe-area-inset-left,0px)";
  document.body.append(probe);
  const f = (n) => (typeof n === "number" && isFinite(n) ? Math.round(n * 10) / 10 : "-");
  let hidden = false; pre.addEventListener("click", (e) => { if (window.getSelection && String(window.getSelection())) return; hidden = !hidden; tick(); });
  function tick() {
    const vv = window.visualViewport, de = document.documentElement, cs = getComputedStyle(probe), tg = window.Telegram && window.Telegram.WebApp;
    const L = [`[vp] tap = hide/show`];
    if (hidden) { pre.textContent = L[0] + " (hidden)"; return; }
    L.push(`inner ${innerWidth}x${innerHeight}  client ${de.clientWidth}x${de.clientHeight}  outer ${outerWidth}x${outerHeight}`);
    L.push(vv ? `visualViewport ${f(vv.width)}x${f(vv.height)}  offTop ${f(vv.offsetTop)}  offLeft ${f(vv.offsetLeft)}  scale ${f(vv.scale)}  pageTop ${f(vv.pageTop)}` : "visualViewport: none");
    L.push(`screen ${screen.width}x${screen.height}  dpr ${devicePixelRatio}  scrollY ${f(scrollY)}`);
    L.push(`safe top ${cs.paddingTop} bottom ${cs.paddingBottom}  --ch-top ${getComputedStyle(de).getPropertyValue("--ch-top").trim() || "-"}`);
    L.push(tg ? `Telegram viewportH ${f(tg.viewportHeight)} stableH ${f(tg.viewportStableHeight)}` : "Telegram.WebApp: none");
    const host = document.querySelector("#chHoro2:not([hidden])"), lv = host && host.querySelector(".lv"), art = host && host.querySelector(".lv-art");
    if (!host || !lv) { L.push("horoscope scene: not open"); pre.textContent = L.join("\n"); return; }
    const r = lv.getBoundingClientRect(), a = art.getBoundingClientRect();
    L.push(`scene .lv top ${f(r.top)} bottom ${f(r.bottom)} h ${f(r.height)}  (host client ${lv.clientWidth}x${lv.clientHeight})`);
    L.push(`art top ${f(a.top)} bottom ${f(a.bottom)} h ${f(a.height)} w ${f(a.width)}  -> ${a.height > r.height + 1 ? "taller than the scene by " + f(a.height - r.height) + " (cut from the " + (a.top >= r.top - 1 ? "bottom" : "top") + ")" : "fits"}`);
    L.push(`pan: NONE (a static scene, no drag/pan)  offset ${f(a.top - r.top)}  min ${f(Math.min(0, r.height - a.height))}  max 0  (top reachable: ${a.top - r.top <= 1 ? "yes" : "no"})`);
    const bad = [];
    for (const b of host.querySelectorAll(".h2-medal")) {
      if (b.hidden) continue; const m = b.getBoundingClientRect(), cut = m.top < 0 || m.bottom > innerHeight;
      if (cut) bad.push(b.dataset.sign); L.push(`${cut ? "!! " : "   "}${b.dataset.sign.padEnd(11)} top ${f(m.top).toString().padStart(6)}  bottom ${f(m.bottom).toString().padStart(6)}`);
    }
    L.push(bad.length ? `CUT: ${bad.join(", ")}` : "all 12 medallions inside 0.." + innerHeight);
    pre.textContent = L.join("\n");
  }
  tick(); setInterval(tick, 400);
  for (const t of ["resize", "orientationchange"]) addEventListener(t, tick);
  if (window.visualViewport) for (const t of ["resize", "scroll"]) window.visualViewport.addEventListener(t, tick);
}

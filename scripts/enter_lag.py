"""Entering a station from the room, as a person does (dev tool, the demo build): the tap, the walk in (the zoom),
the station over it. 412x915, 4x CPU slowdown, Fast 4G (165 ms, ~8 Mbit/s), a cold cache per run.

    python -m scripts.build_frontend
    python -m scripts.enter_lag                 # -> dist/measure/enter_lag.json, a table on stdout
    python -m scripts.enter_lag moon gift       # only these stations

Two moments per station: "early" (the tap 2.5 s after the room is shown: what was made while it idled is little) and
"idle" (after 15 s). From the tap: the longest frame gap and the frames over 50 ms in the first 3 s (the stutter),
when the station is first seen (its host shown at opacity > 0.05), whether its sharp poster (plate.webp) was decoded
by then or the soft LQ / nothing was under it, when it is fully over the room, when its video plays; and the bytes
fetched before the tap (what idling downloaded).
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import serve

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "measure"
VP = {"width": 412, "height": 915}
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
NET = {"offline": False, "latency": 165, "downloadThroughput": 1012500, "uploadThroughput": 168750}
STATIONS = ["moon", "gift", "horo", "num", "coffee", "tarot", "sphere"]
MOMENTS = {"early": 2500, "idle": 15000}
HOST = {"tarot": "#chTarot", "sphere": "#chSphere"}
LS = "try { localStorage.setItem('astro.lang', 'en'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); localStorage.setItem('astro.r2Seen', '1'); } catch (e) {}"

WATCH = """([sel, id]) => new Promise((done) => {
  const t0 = performance.now(), r = { gaps: [], seen: null, sharp: null, sharpAtSeen: null, lqAtSeen: null, over: null, playing: null };
  let last = t0;
  const tick = (t) => {
    const now = performance.now(), d = now - last; last = now; if (d > 50) r.gaps.push([Math.round(now - t0 - d), Math.round(d)]);
    const h = document.querySelector(sel), el = (t) => now - t0;
    if (h && !h.hidden) {
      const op = +getComputedStyle(h).opacity, art = h.querySelector('.lv-art'), plate = h.querySelector('.lv-plate'), v = h.querySelector('video.lv-base.on');
      const sharp = !!(art && art.classList.contains('loaded') && plate && plate.complete && plate.naturalWidth);
      if (r.seen == null && op > 0.05) { r.seen = Math.round(el(0)); r.sharpAtSeen = sharp; const lq = h.querySelector('.lv-lq'); r.lqAtSeen = !!(lq && lq.complete && lq.naturalWidth); }
      if (r.sharp == null && sharp) r.sharp = Math.round(el(0));
      if (r.over == null && op > 0.99 && h.classList.contains('on')) r.over = Math.round(el(0));
      if (r.playing == null && v && !v.paused && v.readyState >= 3) r.playing = Math.round(el(0));
    }
    if (now - t0 < 3000 || (now - t0 < 12000 && r.playing == null)) requestAnimationFrame(tick);
    else { r.gapMax = Math.max(0, ...r.gaps.map((g) => g[1])); r.jank = r.gaps.length; done(r); }
  };
  window.__chamber.roomView.tap(id); requestAnimationFrame(tick);
})"""


def host_of(sid):
    return HOST.get(sid) or f"#ch{sid[0].upper()}{sid[1:]}2"


def drawn(raw):
    """What the screen showed: the frames the compositor drew and swapped (a zoom on the compositor goes on while the
    main thread is busy; a gap here is a freeze a person sees). The longest gap and the gaps over 50 ms, first 2.5 s."""
    data = json.loads(raw)
    ev = data["traceEvents"] if isinstance(data, dict) else data
    ts = sorted(e["ts"] / 1000 for e in ev if e.get("name") == "Graphics.Pipeline.DrawAndSwap" and e.get("ph") in ("b", "B", "X"))
    ts = [t for t in ts if t - ts[0] <= 2500] if ts else []
    gaps = [round(b - a) for a, b in zip(ts, ts[1:])]
    return {"drawnMax": max(gaps, default=0), "drawnJank": sum(1 for g in gaps if g > 50), "drawnFrames": len(ts)}


def one(browser, base, sid, wait):
    ctx = browser.new_context(viewport=VP, device_scale_factor=2.6, is_mobile=True, has_touch=True, user_agent=UA)
    ctx.add_init_script(LS)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    cdp.send("Network.enable"); cdp.send("Network.setCacheDisabled", {"cacheDisabled": False})
    cdp.send("Network.emulateNetworkConditions", NET)
    got = {"bytes": 0}
    cdp.on("Network.loadingFinished", lambda e: got.__setitem__("bytes", got["bytes"] + e.get("encodedDataLength", 0)))
    page.goto(base)
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=120000, polling=100)
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    b0 = got["bytes"]
    page.wait_for_timeout(wait)
    idle_bytes = got["bytes"] - b0
    browser.start_tracing(page=page, categories=["viz", "benchmark"])
    r = page.evaluate(WATCH, [host_of(sid), sid])
    r.update(drawn(browser.stop_tracing()))
    r["idleKB"] = round(idle_bytes / 1024)
    ctx.close()
    return r


def main() -> int:
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    sids = only or STATIONS
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1&tier=full"
    rows = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        try:
            for moment, wait in MOMENTS.items():
                for sid in sids:
                    r = one(browser, base, sid, wait); rows[f"{moment} {sid}"] = r
                    print(f"{moment:5} {sid:7} drawn gap max {r['drawnMax']:4} ms (>50ms {r['drawnJank']}, frames {r['drawnFrames']}), main-thread gap max {r['gapMax']:4} ms, seen {r['seen']} ms sharp={r['sharpAtSeen']} lq={r['lqAtSeen']}, "
                          f"sharp {r['sharp']}, over {r['over']}, playing {r['playing']}, idle {r['idleKB']} KB", flush=True)
                    if "-v" in sys.argv:
                        print("      gaps [at, ms]:", r["gaps"], flush=True)
        finally:
            browser.close()
            httpd.shutdown()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "enter_lag.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for m in MOMENTS:
        rs = [v for k, v in rows.items() if k.startswith(m)]
        if rs:
            print(f"{m}: drawn gap max (median) {sorted(x['drawnMax'] for x in rs)[len(rs) // 2]} ms, worst {max(x['drawnMax'] for x in rs)} ms; "
                  f"main-thread gap max (median) {sorted(x['gapMax'] for x in rs)[len(rs) // 2]} ms, worst {max(x['gapMax'] for x in rs)} ms; "
                  f"sharp when seen {sum(1 for x in rs if x['sharpAtSeen'])}/{len(rs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

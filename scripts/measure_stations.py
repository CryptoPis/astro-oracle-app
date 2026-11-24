"""How long the room and each station take to show (dev tool): the real static/index.html (demo mode in a plain
browser) served the way app/main.py serves it (gzip, the same Cache-Control rules, Range requests), 412x915, 4x CPU
slowdown, one network profile per run, a cold cache.

    python -m scripts.measure_stations            # none, fast3g, fast4g -> dist/measure/stations.json
    python -m scripts.measure_stations fast3g

Load: first paint, the room's poster painted, the room interactive (splash gone), the room's video first frame.
Per station (after the room idled and made every station): open -> interactive (the station shown), open -> its
video's first decoded frame (loadeddata) and played frame (playing), the video bytes fetched by then; Back -> the room
shown, -> the room's video playing again; long tasks (> 50 ms) and the longest frame gap in each window. Then two
stations again: what a second visit downloads.
"""
import json
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from scripts.chamber_check import ARGS

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
OUT = ROOT / "dist" / "measure"
VP = {"width": 412, "height": 915}
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
# Chrome DevTools presets (its "Slow 4G" is the old "Fast 3G": the same numbers)
CACHE_MEDIA = "--cache-media" in sys.argv
NO_CACHE_MEDIA = "--no-cache-media" in sys.argv   # the "before" numbers: media without a Cache-Control
DISK = "--disk" in sys.argv
NETS = {"none": None,
        "fast3g": {"latency": 562.5, "downloadThroughput": 180000, "uploadThroughput": 84375},
        "fast4g": {"latency": 165, "downloadThroughput": 1012500, "uploadThroughput": 168750}}

PROBE = """(() => {
  const M = window.__pm = { lt: [], gaps: [], marks: {} };
  try { new PerformanceObserver((l) => { for (const e of l.getEntries()) M.lt.push([Math.round(e.startTime), Math.round(e.duration)]); })
    .observe({ type: "longtask", buffered: true }); } catch (e) {}
  let last = 0; const f = (t) => { if (last && t - last > 50) M.gaps.push([Math.round(last), Math.round(t - last)]); last = t; requestAnimationFrame(f); };
  requestAnimationFrame(f);
  const mark = (k, ok) => { if (!(k in M.marks) && ok()) M.marks[k] = Math.round(performance.now()); };
  const iv = setInterval(() => {
    const sp = document.getElementById("splash");
    mark("poster", () => !!document.querySelector(".lv-art.loaded"));
    mark("ready", () => window.__chamber && sp && sp.hidden && window.__chamber.state.room);
    mark("video", () => !!document.querySelector("video.lv-base.on"));
    if ("ready" in M.marks && "video" in M.marks) clearInterval(iv);
  }, 15);
})();"""

ENTER = """async (id) => {
  const C = window.__chamber, sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const before = new Set(document.querySelectorAll("video")), t0 = performance.now(), r = {};
  const p = C.open(id).then(() => { r.interactive = Math.round(performance.now() - t0); });
  let v = null;
  while (performance.now() - t0 < 60000) {
    if (!v) { v = [...document.querySelectorAll("video.lv-base")].find((x) => !before.has(x)) || null;
      if (v) { r.created = Math.round(performance.now() - t0);
        v.addEventListener("loadeddata", () => { r.decoded = Math.round(performance.now() - t0); }, { once: true });
        v.addEventListener("playing", () => { r.playing = Math.round(performance.now() - t0); }, { once: true });
        r.src = (v.currentSrc || "").split("/").pop(); } }
    if (v && !r.src && v.currentSrc) r.src = v.currentSrc.split("/").pop().split("?")[0];
    if ("interactive" in r && "playing" in r) break;
    await sleep(10);
  }
  await p; r.src = v ? (v.currentSrc || "").split("/").pop().split("?")[0] : null; r.t0 = Math.round(t0); r.t1 = Math.round(performance.now());
  return r;
}"""

# --tap: a real finger on the object in the room (pointerdown, 60 ms, pointerup): the walk-in, the station's own
# warm-up on pointerdown (fix 4), the crossfade. t0 is the pointerdown; "interactive" = the room has gone, the station is up.
TAP = """async (id) => {
  const C = window.__chamber, sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const lv = C.roomView.living, h = lv.json.hotspots.find((x) => x.station === id), pt = lv.toScreen(h.x + h.w / 2, h.y + h.h / 2);
  const touch = document.querySelector(".r2-touch"), before = new Set(document.querySelectorAll("video")), r = {};
  const ev = (type) => new PointerEvent(type, { clientX: pt.x, clientY: pt.y, pointerId: 7, pointerType: "touch", bubbles: true, isPrimary: true });
  const t0 = performance.now(); touch.dispatchEvent(ev("pointerdown")); await sleep(60); touch.dispatchEvent(ev("pointerup"));
  let v = null;
  while (performance.now() - t0 < 60000) {
    if (!v) { v = [...document.querySelectorAll("video.lv-base")].find((x) => !before.has(x)) || null;
      if (v) { r.created = Math.round(performance.now() - t0);
        v.addEventListener("loadeddata", () => { r.decoded = Math.round(performance.now() - t0); }, { once: true });
        v.addEventListener("playing", () => { r.playing = Math.round(performance.now() - t0); }, { once: true }); } }
    if (!("interactive" in r) && !C.state.room && C.state.busy === 0 && (C.state.tarot || C.state.sphere || C.state.scene)) r.interactive = Math.round(performance.now() - t0);
    if ("interactive" in r && "playing" in r) break;
    await sleep(10);
  }
  r.playingVideos = [...document.querySelectorAll("video")].filter((x) => !x.paused).length;
  r.src = v ? (v.currentSrc || "").split("/").pop().split("?")[0] : null; r.t0 = Math.round(t0); r.t1 = Math.round(performance.now());
  return r;
}"""

LEAVE = """async () => {
  const C = window.__chamber, sleep = (ms) => new Promise((r) => setTimeout(r, ms)), t0 = performance.now(), r = {};
  for (let i = 0; i < 6 && !C.state.room; i++) { window.__astro.back(); if (!C.state.room) await sleep(300); }
  r.room = Math.round(performance.now() - t0);
  const rv = C.roomView && C.roomView.living && C.roomView.living.video;
  while (performance.now() - t0 < 15000) { if (!rv || (!rv.paused && rv.readyState >= 3)) break; await sleep(10); }
  r.roomVideo = rv ? Math.round(performance.now() - t0) : null;
  await sleep(500);   // the station's fade out (380 ms) and its video let go
  r.t0 = Math.round(t0); r.t1 = Math.round(performance.now());
  return r;
}"""


def serve():
    """static/index.html at / and static/ at /static, with app/main.py's gzip and Cache-Control rules"""
    async def index(_):
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})
    app = Starlette(routes=[Route("/", index), Mount("/static", StaticFiles(directory=STATIC))])

    async def headers(request, call_next):
        res = await call_next(request); p = request.url.path
        if p.startswith("/static/img/"):
            res.headers["Cache-Control"] = "public, max-age=604800, stale-while-revalidate=86400"
        elif p.startswith("/static/chamber/") and p.endswith((".js", ".css", ".json")):
            res.headers["Cache-Control"] = "no-cache"
        elif (CACHE_MEDIA or not NO_CACHE_MEDIA) and p.startswith("/static/chamber/") and p.endswith((".mp4", ".webm", ".webp", ".m4a")) and request.query_params.get("v"):
            res.headers["Cache-Control"] = "public, max-age=604800"   # as app/main.py does for versioned chamber media
        return res
    app.add_middleware(BaseHTTPMiddleware, dispatch=headers)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    threading.Thread(target=srv.run, kwargs={"sockets": [sock]}, daemon=True).start()
    while not srv.started:
        time.sleep(.05)
    return srv, f"http://127.0.0.1:{port}"


def window(pm, a, b):
    lt = [d for s, d in pm["lt"] if a <= s <= b]
    gaps = [d for s, d in pm["gaps"] if a <= s <= b]
    return {"long_n": len(lt), "long_max": max(lt, default=0), "long_sum": sum(lt), "gap_max": max(gaps, default=0)}


def run(make, base, net):
    ctx = make()
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
    ctx.add_init_script(PROBE)
    page = ctx.new_page(); cdp = ctx.new_cdp_session(page)
    cdp.send("Network.enable"); cdp.send("Network.setBlockedURLs", {"urls": ["*telegram.org*"]})   # not ctx.route: routing turns the HTTP cache off
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    if NETS[net]:
        cdp.send("Network.emulateNetworkConditions", {"offline": False, **NETS[net]})
    url, got, cached = {}, {}, set()
    cdp.on("Network.requestWillBeSent", lambda e: url.__setitem__(e["requestId"], e["request"]["url"].split("?")[0].rsplit("/", 1)[-1]))
    cdp.on("Network.dataReceived", lambda e: got.__setitem__(e["requestId"], got.get(e["requestId"], 0) + e.get("encodedDataLength", 0)))
    cdp.on("Network.requestServedFromCache", lambda e: cached.add(e["requestId"]))
    resp = {}
    cdp.on("Network.responseReceived", lambda e: resp.__setitem__(e["requestId"], (e["response"]["status"], e["response"].get("fromDiskCache", False),
                                                                                  e["response"].get("headers", {}).get("content-range", ""))))

    def bytes_of(name):
        return sum(n for r, n in got.items() if url.get(r) == name)

    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)[:160]))
    page.goto(base + "/?tier=full")
    page.wait_for_function("window.__pm.marks.ready", timeout=180000, polling=100)
    try:
        page.wait_for_function("window.__pm.marks.video", timeout=120000, polling=100)
    except Exception:  # noqa: BLE001 - no room video in time is a finding
        pass
    load = page.evaluate("({ ...window.__pm.marks, fcp: Math.round((performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime || 0) })")
    load["bytes_at_ready"] = sum(got.values())
    per = {}
    for r, n in got.items():
        per[url.get(r, "?")] = per.get(url.get(r, "?"), 0) + n
    load["requests_at_ready"] = len(got)
    load["js_css_at_ready"] = sorted(u for r, u in url.items() if r in got and u.endswith((".js", ".css")))
    load["top_at_ready_kb"] = {k: round(v / 1024) for k, v in sorted(per.items(), key=lambda x: -x[1])[:8]}
    # the room idles: tarot (1.8 s), sphere (3.4 s) and the two likeliest others are made; here every station is made
    # too (as a finger on each would), so the per-station numbers below are for a station whose poster is there
    t_idle = time.time()
    page.wait_for_function("window.__chamber && window.__chamber.state.room", timeout=60000)
    page.evaluate("Object.keys(window.__chamber.SCENE2).forEach((k) => window.__chamber.stationScene(k))")
    page.wait_for_function("""(() => { const C = window.__chamber; return C.tarot2 && C.sphere2 && Object.keys(C.SCENE2).every((k) => C.scenes[k])
      && [...document.querySelectorAll('img.lv-plate')].every((i) => i.complete); })()""", timeout=240000, polling=250)
    load["idle_s"] = round(time.time() - t_idle, 1)
    page.wait_for_timeout(int(os.environ.get("MEASURE_SETTLE_MS", 3000)))   # a longer settle: the room video has finished downloading
    load["bytes_idle"] = sum(got.values())
    load["room_ready_window"] = window(page.evaluate("window.__pm"), 0, load.get("ready", 0))
    rows = []
    for sid in STATIONS + ["gift", "tarot"]:
        mark = dict(got)
        e = page.evaluate(TAP if "--tap" in sys.argv else ENTER, sid)
        vb = bytes_of(e["src"]) if e.get("src") else 0
        reqs = [resp.get(r) for r in url if url[r] == e.get("src") and r not in mark]
        vb_new = sum(n - mark.get(r, 0) for r, n in got.items() if url.get(r) == e.get("src"))
        page.wait_for_timeout(1200)
        l = page.evaluate(LEAVE)
        pm = page.evaluate("window.__pm")
        rows.append({"id": sid, **{k: e.get(k) for k in ("interactive", "created", "decoded", "playing", "src")},
                     "video_kb_at_frame": round(vb_new / 1024), "video_reqs": reqs, "enter": window(pm, e["t0"], e["t1"]),
                     "leave_room": l["room"], "leave_room_video": l["roomVideo"], "leave": window(pm, l["t0"], l["t1"])})
        print(net, sid, rows[-1]["interactive"], rows[-1]["decoded"], rows[-1]["playing"], rows[-1]["video_kb_at_frame"], "KB", l["room"], flush=True)
        page.wait_for_timeout(800)
    ctx.close()
    return {"net": net, "load": load, "stations": rows, "errors": errors[:10]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    nets = [a for a in sys.argv[1:] if a in NETS] or list(NETS)
    srv, base = serve()
    out = {}
    with sync_playwright() as pw:
        opts = dict(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2)
        b = None if DISK else pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for n in nets:
            if DISK:   # a real profile on disk (a normal tab); the default is an incognito-like context (memory cache)
                make = lambda: pw.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="ms-"), channel="chrome", headless=True, args=ARGS, **opts)
            else:
                make = lambda: b.new_context(**opts)
            out[n] = run(make, base, n)
            print(n, "load", out[n]["load"], flush=True)
        if b:
            b.close()
    srv.should_exit = True
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / ("stations.json" if len(nets) == len(NETS) else f"stations-{'-'.join(nets)}.json")
    if CACHE_MEDIA or DISK:
        f = f.with_name(f.stem + ("-cachemedia" if CACHE_MEDIA else "") + ("-disk" if DISK else "") + ".json")
    f.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("->", f)


if __name__ == "__main__":
    main()

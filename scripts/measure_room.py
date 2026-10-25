"""The room's weight and staying power (dev tool, the demo build): the same method before and after a change.

    python -m scripts.build_frontend
    python -m scripts.measure_room before            # -> dist/measure/before.json (+ the URLs every run requested)
    python -m scripts.measure_room after --rounds 20

Load (412x915, 4x CPU slowdown, FULL and LITE, a cold cache): bytes over the network until the room is interactive
(its painting shown, the splash gone) and after 12 s of idling (the stations' posters come then), the JS and CSS in
that, the time to the room. Endurance (FULL, no slowdown): every station entered and left `rounds` times through the
app's own Back, then the heap after a garbage collection, the DOM nodes, the live event listeners, the timers still
pending (timeouts, intervals, animation frames) and the videos still decoding.
"""
import json
import sys
import time

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import DIST, serve

VP = {"width": 412, "height": 915}
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
LIVE = """(() => { const live = { t: new Set(), i: new Set(), r: new Set() };
  const st = setTimeout, ct = clearTimeout, si = setInterval, ci = clearInterval, raf = requestAnimationFrame, caf = cancelAnimationFrame;
  window.setTimeout = function (f, d, ...a) { const id = st(function () { live.t.delete(id); if (typeof f === "function") return f.apply(this, arguments); }, d, ...a); live.t.add(id); return id; };
  window.clearTimeout = (id) => { live.t.delete(id); return ct(id); };
  window.setInterval = function (f, d, ...a) { const id = si(f, d, ...a); live.i.add(id); return id; };
  window.clearInterval = (id) => { live.i.delete(id); return ci(id); };
  window.requestAnimationFrame = (f) => { const id = raf((t) => { live.r.delete(id); f(t); }); live.r.add(id); return id; };
  window.cancelAnimationFrame = (id) => { live.r.delete(id); return caf(id); };
  window.__live = () => ({ timeouts: live.t.size, intervals: live.i.size, frames: live.r.size,
    videos: document.querySelectorAll("video").length,
    playing: [...document.querySelectorAll("video")].filter((v) => !v.paused && (v.currentSrc || v.src)).length,
    loaded: [...document.querySelectorAll("video")].filter((v) => v.readyState > 0).length }); })();"""
READY = "window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room"


def context(browser):
    ctx = browser.new_context(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
    ctx.add_init_script(LIVE)
    return ctx


def load(browser, base, tier):
    ctx = context(browser); page = ctx.new_page(); cdp = ctx.new_cdp_session(page)
    cdp.send("Network.enable"); cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    req, size, errors = {}, {}, []
    bad = []
    cdp.on("Network.responseReceived", lambda e: (req.__setitem__(e["requestId"], (e["response"]["url"], e["response"].get("mimeType", ""))),
                                                  e["response"]["status"] >= 400 and bad.append(f'{e["response"]["status"]} {e["response"]["url"]}')))
    cdp.on("Network.loadingFinished", lambda e: size.__setitem__(e["requestId"], e.get("encodedDataLength", 0)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function(READY, timeout=90000, polling=50)
    tti = page.evaluate("performance.now()")
    at_tti = dict(size)
    page.wait_for_timeout(12000)

    def kind(u, m):
        u = u.split("?")[0]
        return "js" if u.endswith(".js") or "javascript" in m else "css" if u.endswith(".css") or "css" in m else \
            "video" if u.endswith((".mp4", ".webm")) else "image" if u.endswith((".webp", ".png", ".jpg", ".svg")) else \
            "model" if u.endswith((".glb", ".gltf", ".ktx2", ".bin")) else "audio" if u.endswith((".ogg", ".mp3", ".m4a", ".opus")) else "other"

    def sums(sz):
        out = {}
        for rid, n in sz.items():
            u, m = req.get(rid, ("?", ""))
            out[kind(u, m)] = out.get(kind(u, m), 0) + n
        return out
    urls = sorted({req[r][0].split("?")[0].split("/", 3)[-1] for r in size if r in req and req[r][0].startswith("http")})
    res = {"tier": page.evaluate("window.__chamber.tier()"), "tti_ms": round(tti), "bytes_tti": sum(at_tti.values()),
           "bytes_idle": sum(size.values()), "by_kind_tti": sums(at_tti), "by_kind_idle": sums(size),
           "requests_idle": len(size), "errors": errors, "failed": bad, "urls": urls}
    ctx.close()
    return res


def endurance(browser, base, rounds):
    ctx = context(browser); page = ctx.new_page(); cdp = ctx.new_cdp_session(page)
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.goto(f"{base}&tier=full")
    page.wait_for_function(READY, timeout=60000)
    page.wait_for_timeout(15000)   # every station made while the room idles

    def snap():
        cdp.send("HeapProfiler.enable"); cdp.send("HeapProfiler.collectGarbage"); page.wait_for_timeout(600)
        cdp.send("Performance.enable")
        m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        return {"heap_mb": round(m["JSHeapUsedSize"] / 2**20, 1), "nodes": int(m["Nodes"]), "listeners": int(m["JSEventListeners"]),
                **page.evaluate("window.__live()")}
    first = snap()
    stuck, t0 = [], time.time()
    for r in range(rounds):
        for sid in STATIONS:
            try:
                page.evaluate(f"window.__chamber.open('{sid}')")
                flag = "state.tarot" if sid == "tarot" else "state.sphere" if sid == "sphere" else f"state.scene === '{sid}'"
                page.wait_for_function(f"window.__chamber.{flag} && !window.__chamber.state.room", timeout=15000)
                page.wait_for_timeout(700)
                for _ in range(6):
                    if page.evaluate("window.__chamber.state.room"):
                        break
                    page.evaluate("window.__astro.back()"); page.wait_for_timeout(450)
                page.wait_for_function("window.__chamber.state.room", timeout=8000)
            except Exception as e:  # noqa: BLE001 - a stall is a finding, the run goes on
                stuck.append(f"round {r} {sid}: {str(e).splitlines()[0][:120]}")
                page.evaluate("window.__astro.back()"); page.wait_for_timeout(1500)
        if r == 0:
            one = snap()
    page.wait_for_timeout(3000)
    last = snap()
    ctx.close()
    return {"rounds": rounds, "minutes": round((time.time() - t0) / 60, 1), "start": first, "after_1": one,
            f"after_{rounds}": last, "stuck": stuck, "errors": errors[:20], "error_count": len(errors)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    label = next((a for a in sys.argv[1:] if not a.startswith("--")), "run")
    rounds = int(sys.argv[sys.argv.index("--rounds") + 1]) if "--rounds" in sys.argv else 20
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    out = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for tier in ("full", "lite"):
            out[f"load_{tier}"] = load(b, base, tier)
            r = out[f"load_{tier}"]
            print(tier, "tti", r["tti_ms"], "ms · bytes at room", r["bytes_tti"], "· after idle", r["bytes_idle"],
                  "· js+css at room", r["by_kind_tti"].get("js", 0) + r["by_kind_tti"].get("css", 0), "· errors", len(r["errors"]))
        if "--no-endurance" not in sys.argv:
            out["endurance"] = endurance(b, base, rounds)
            e = out["endurance"]
            print("endurance", {k: e[k] for k in ("start", "after_1", f"after_{rounds}")}, "stuck", len(e["stuck"]), "errors", e["error_count"])
        b.close()
    httpd.shutdown()
    d = DIST / "measure"; d.mkdir(parents=True, exist_ok=True)
    (d / f"{label}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("->", d / f"{label}.json")


if __name__ == "__main__":
    main()

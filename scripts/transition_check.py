"""Into a station and back out, timed (dev tool, the demo build): no zoom, a short fade over a decoded poster, an instant
way back. 412x915, dpr 2.6, 4x CPU slowdown; FULL and LITE (each on a fresh Chrome).

    python -m scripts.build_frontend
    python -m scripts.transition_check [full|lite] [--report] [--only=tarot,moon]   # exit code 1 on a failure (--report: numbers only)

Every station, twice (its first visit, then again: the held frame), entered by a real tap on its object in the room
(pointer down, 80 ms, up) and left with the app's Back. Measured in the page: from the pointer down, when the station is
first seen (its host's opacity > .05) and fully over the room (>= .99); whether the picture under it was decoded when
first seen; the room's zoom (its painting's scale) during the way in and out; the longest frame gap and the long tasks
(> 50 ms) from the tap until it is over; after Back, when the room is fully shown again on its held frame.
Rules: no zoom (scale <= 1.01) either way; the fade (seen -> over, CSS 180 ms): <= 220 ms on every visit after the
first, median <= 200 ms over the first visits, none over 420 ms (a first visit's first paint can cost one long frame at
4x CPU: which station varies run to run); the picture decoded when first seen; the room fully back <= 120 ms after Back,
on its held frame (FULL). The numbers: dist/measure/transitions-<tier>.json.
"""
import json
import sys

from scripts.chamber_check import STATIONS
from scripts.devserver import DIST, serve
from scripts.pwrun import finish, parts
from scripts.tg_insets_check import UA
from scripts.video_once_check import HELD

VP = {"width": 412, "height": 915}
LS = "try { localStorage.setItem('astro.lang', 'en'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); localStorage.setItem('astro.r2Seen', '1'); } catch (e) {}"
ROOM = "window.__chamber.roomView.living"
HOSTSEL = "(sid) => sid === 'tarot' ? '#chTarot' : sid === 'sphere' ? '#chSphere' : '#ch' + sid[0].toUpperCase() + sid.slice(1) + '2'"

# a point on the object that the room's hit map gives to this station
AIM = """(sid) => { const lv = window.__chamber.roomView.living, h = lv.json.hotspots.find((x) => x.station === sid);
  for (const fy of [.5, .4, .6, .3, .7]) for (const fx of [.5, .4, .6, .3, .7]) { const x = h.x + h.w * fx, y = h.y + h.h * fy, o = lv.hitAt(x, y);
    if (o && o.station === sid) { const p = lv.toScreen(x, y); if (p.x > 4 && p.y > 4 && p.x < innerWidth - 4 && p.y < innerHeight - 4) return [p.x, p.y]; } }
  const p = lv.toScreen(h.x + h.w / 2, h.y + h.h / 2); return [p.x, p.y]; }"""

# watches from now (the pointer down comes right after): frames, long tasks, the room's scale, the station's opacity
ENTER = """(sel) => { const t0 = performance.now(), r = { gaps: [], lt: [], seen: null, over: null, zoom: 1, decoded: null }; window.__tx = r;
  try { const po = new PerformanceObserver((l) => { for (const e of l.getEntries()) if (e.startTime >= t0) r.lt.push(Math.round(e.duration)); }); po.observe({ type: 'longtask', buffered: false }); r.po = po; } catch (e) {}
  const scale = () => { let m = 1; for (const n of document.querySelectorAll('#chRoom .lv-g, #chRoom .lv-art')) { const t = getComputedStyle(n).transform; if (t && t !== 'none') { const v = t.match(/matrix\\(([^,]+),\\s*([^,]+)/); if (v) m = Math.max(m, Math.hypot(+v[1], +v[2])); } } return m; };
  let last = t0;
  const tick = () => { const now = performance.now(), d = now - last; last = now; if (d > 50) r.gaps.push(Math.round(d));
    const h = document.querySelector(sel), room = document.getElementById('chRoom');
    if (room && !room.hidden) r.zoom = Math.max(r.zoom, scale());
    if (h && !h.hidden) { const op = +getComputedStyle(h).opacity;
      if (r.seen == null && op > .05) { r.seen = Math.round(now - t0); const im = [...h.querySelectorAll('.lv-last.on, .lv-plate')][0], v = h.querySelector('.lv-art.loaded');
        r.decoded = !!(v && im && im.complete && im.naturalWidth); }
      if (r.over == null && op >= .99) r.over = Math.round(now - t0); }
    if (r.over == null ? now - t0 < 8000 : now - t0 < r.over + 400) requestAnimationFrame(tick); else { if (r.po) r.po.disconnect(); delete r.po; r.done = true; } };
  requestAnimationFrame(tick); return true; }"""

EXIT = """(sel) => { const t0 = performance.now(), r = { back: null, zoom: 1, gone: null }; window.__tx = r;
  const scale = () => { let m = 1; for (const n of document.querySelectorAll('#chRoom .lv-g, #chRoom .lv-art')) { const t = getComputedStyle(n).transform; if (t && t !== 'none') { const v = t.match(/matrix\\(([^,]+),\\s*([^,]+)/); if (v) m = Math.max(m, Math.hypot(+v[1], +v[2])); } } return m; };
  const tick = () => { const now = performance.now(), room = document.getElementById('chRoom'), h = document.querySelector(sel);
    if (room && !room.hidden) { r.zoom = Math.max(r.zoom, scale()); if (r.back == null && +getComputedStyle(room).opacity >= .99) r.back = Math.round(now - t0); }
    if (r.gone == null && (!h || h.hidden || +getComputedStyle(h).opacity < .05)) r.gone = Math.round(now - t0);
    if (now - t0 < 1800) requestAnimationFrame(tick); else r.done = true; };
  window.__astro.back(); requestAnimationFrame(tick); return true; }"""


def run(browser, base, tier, judge, only=None):
    fails, rows = [], {}
    ctx = browser.new_context(viewport=VP, device_scale_factor=2.6, is_mobile=True, has_touch=True, user_agent=UA)
    ctx.add_init_script(LS)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    if tier == "full":
        page.wait_for_function(HELD % ROOM, timeout=20000)
    page.wait_for_timeout(1500)
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    sel_of = lambda sid: page.evaluate(f"({HOSTSEL})({sid!r})")   # noqa: E731
    for visit in ("first", "again"):
        for sid in only or STATIONS:
            tag = f"{tier} {sid} {visit}"
            page.wait_for_function("window.__chamber.state.room && !window.__chamber.roomView.busy", timeout=8000)
            page.wait_for_timeout(700)
            x, y = page.evaluate(AIM, sid)
            sel = sel_of(sid)
            page.evaluate(ENTER, sel)
            page.mouse.move(x, y); page.mouse.down(); page.wait_for_timeout(80); page.mouse.up()
            try:
                page.wait_for_function("window.__tx.done", timeout=12000)
            except Exception:   # noqa: BLE001
                fails.append(f"{tag}: never fully over the room"); page.wait_for_timeout(500)
            e = page.evaluate("window.__tx")
            page.wait_for_timeout(1200)   # her scene settles (her first line)
            page.evaluate(EXIT, sel)
            page.wait_for_function("window.__tx.done", timeout=6000)
            x_ = page.evaluate("window.__tx")
            held = page.evaluate(HELD % ROOM) if tier == "full" else True
            fade = (e["over"] - e["seen"]) if e["over"] is not None and e["seen"] is not None else None
            rows[tag] = {"seen": e["seen"], "over": e["over"], "fade": fade, "decoded": e["decoded"], "zoomIn": round(e["zoom"], 3), "gapMax": max(e["gaps"], default=0),
                         "longTasks": len(e["lt"]), "longMax": max(e["lt"], default=0), "back": x_["back"], "gone": x_["gone"], "zoomOut": round(x_["zoom"], 3), "held": held}
            r = rows[tag]
            print(f"  {tag:22s} seen {r['seen']} over {r['over']} fade {r['fade']} decoded {r['decoded']} zoom {r['zoomIn']}/{r['zoomOut']}"
                  f" gap {r['gapMax']} lt {r['longTasks']}x<={r['longMax']} | back: room {r['back']} station gone {r['gone']} held {held}", flush=True)
            if judge:
                if r["zoomIn"] > 1.01 or r["zoomOut"] > 1.01:
                    fails.append(f"{tag}: the room zooms ({r['zoomIn']} in, {r['zoomOut']} out)")
                if fade is None or fade > (420 if visit == "first" else 220):
                    fails.append(f"{tag}: the fade takes {fade} ms")
                if not r["decoded"]:
                    fails.append(f"{tag}: the picture was not decoded when first seen")
                if r["back"] is None or r["back"] > 120:
                    fails.append(f"{tag}: the room back after {r['back']} ms")
                if not held:
                    fails.append(f"{tag}: the room is not on its held frame after Back")
            for _ in range(3):
                if page.evaluate("window.__chamber.state.room"):
                    break
                page.evaluate("window.__astro.back()"); page.wait_for_timeout(400)
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
    out = DIST / "measure"; out.mkdir(parents=True, exist_ok=True)
    (out / f"transitions-{tier}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for visit in ("first", "again"):
        rs = [v for k, v in rows.items() if k.endswith(visit)]
        med = lambda k: sorted(v[k] if v[k] is not None else 99999 for v in rs)[len(rs) // 2]   # noqa: E731
        if judge and rs and visit == "first" and med("fade") > 200:
            fails.append(f"{tier} first visits: median fade {med('fade')} ms")
        print(f"{tier} {visit}: median tap->seen {med('seen')} ms, ->over {med('over')} ms, fade {med('fade')} ms, back->room {med('back')} ms;"
              f" worst gap {max(v['gapMax'] for v in rs)} ms, long tasks {sum(v['longTasks'] for v in rs)} (max {max(v['longMax'] for v in rs)} ms),"
              f" decoded when seen {sum(1 for v in rs if v['decoded'])}/{len(rs)}, zoom max {max(max(v['zoomIn'], v['zoomOut']) for v in rs)}", flush=True)
    ctx.close()
    return fails


def main():
    judge = "--report" not in sys.argv
    words = [a for a in sys.argv[1:] if not a.startswith("--")]
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--only=")), None)   # e.g. --only=tarot,moon
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    fails = parts(("full", "lite"), lambda b, tier: run(b, base, tier, judge, only), words=words, limit=600)
    finish(fails, "into every station without a zoom, a short fade over a decoded picture; back to the held room at once")


if __name__ == "__main__":
    main()

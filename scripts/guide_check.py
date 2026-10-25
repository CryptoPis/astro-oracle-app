"""The guide raven in the Room (dev tool, the demo build).

    python -m scripts.build_frontend
    python -m scripts.guide_check        # 360x780 and 412x915, FULL and LITE

Per phone and tier: the six sprites load (LITE: the half-size ones), no console or page errors; the first visit's tour
runs to its end and is remembered; on every peek of the room's list no object's tap box lies under the raven's tap box
(the raven's own box is the only part of it that takes a tap), and a real finger on an object while the raven peeks
opens that object; leaving the room (the raven mid-flight) leaves no timer or interval made by the guide running, and rounds of leaving
and coming back grow neither the DOM nor the event listeners; disposing it removes its listeners. Exit code 1 if anything fails.
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import serve
from scripts.measure_room import LIVE

PHONES = [{"width": 360, "height": 780}, {"width": 412, "height": 915}]
READY = "window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room && window.__chamber.roomView.living.json"
SPRITES = "[...document.querySelectorAll('.gh-i')].map((i) => [i.naturalWidth, i.currentSrc])"
GHOST = "window.__chamber.roomView.ghost"
# the stations' tap boxes sampled on a 5 x 5 grid: is the raven's tap box what a finger would hit there?
HITS = """() => { const lv = window.__chamber.roomView.living, bad = [];
  for (const h of lv.json.hotspots) { if (!h.station) continue;
    for (let i = 0; i < 5; i++) for (let j = 0; j < 5; j++) {
      const p = lv.toScreen(h.x + h.w * (.1 + .2 * i), h.y + h.h * (.1 + .2 * j)), e = document.elementFromPoint(p.x, p.y);
      if (e && e.closest('.gh-body')) { bad.push(h.id); i = j = 9; } } }
  return bad; }"""


# the timers made by ghost.js itself (by the stack that created them): still pending = left running
OWN = r"""(() => { const st = window.setTimeout, ct = window.clearTimeout, si = window.setInterval, ci = window.clearInterval, own = new Set(), mine = () => /ghost\.js/.test(new Error().stack);
  window.setTimeout = function (f, d, ...a) { const m = mine(); const id = st(function () { own.delete(id); return f.apply(this, arguments); }, d, ...a); if (m) own.add(id); return id; };
  window.clearTimeout = (id) => { own.delete(id); return ct(id); };
  window.setInterval = function (f, d, ...a) { const id = si(f, d, ...a); if (mine()) own.add(id); return id; };
  window.clearInterval = (id) => { own.delete(id); return ci(id); };
  window.__own = () => own.size; })();"""


def fresh(browser, base, vp, tier, tour=False, ghost=True, reduced=False):
    ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2, reduced_motion="reduce" if reduced else "no-preference")
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); "
                        + ("" if tour else "localStorage.setItem('astro.ghTour', '1'); ") + ("" if ghost else "localStorage.setItem('astro.ghost', 'off'); ") + "} catch (e) {}")
    ctx.add_init_script(LIVE); ctx.add_init_script(OWN)
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function(READY, timeout=60000)
    return ctx, page, errors


def listeners(page, cdp):
    cdp.send("HeapProfiler.enable"); cdp.send("HeapProfiler.collectGarbage"); page.wait_for_timeout(400); cdp.send("Performance.enable")
    m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
    return int(m["JSEventListeners"]), int(m["Nodes"])


def check(browser, base, vp, tier):
    tag = f"{vp['width']}x{vp['height']} {tier.upper()}"
    fails = []

    # the first visit: the tour, to its end
    ctx, page, errors = fresh(browser, base, vp, tier, tour=True)
    try:
        page.wait_for_function(f"{GHOST}.mode === 'tour'", timeout=15000)
        sp = page.evaluate(SPRITES)
        if len(sp) != 6 or any(w == 0 for w, _ in sp) or any(("-lite" in u) != (tier == "lite") for _, u in sp):
            fails.append(f"{tag}: the sprites: {sp}")
        for _ in range(5):   # the first word, then the table, the ball, the chest, the last word: one more tap ends it
            page.wait_for_timeout(2800)
            page.evaluate(f"{GHOST}.next()")
        page.wait_for_function(f"{GHOST}.mode === 'idle'", timeout=8000)
        if not page.evaluate("localStorage.getItem('astro.ghTour')"):
            fails.append(f"{tag}: the tour's end is not remembered")
        if page.evaluate("document.querySelector('.gh-layer').classList.contains('on')"):
            fails.append(f"{tag}: the raven is still over the room after the tour")
    except Exception as e:
        fails.append(f"{tag}: the tour: {str(e).splitlines()[0]}")
    fails += [f"{tag}: error: {e}" for e in errors]
    ctx.close()

    # a returning person: every peek, then a real finger on an object
    ctx, page, errors = fresh(browser, base, vp, tier)
    try:
        page.wait_for_function(f"{SPRITES}.length === 6 && {SPRITES}.every(([w]) => w > 0)", timeout=15000)
        for i in range(page.evaluate(f"{GHOST}.peeks.length")):
            page.evaluate(f"{GHOST}.peek({i})")
            page.wait_for_timeout(2000)
            bad = page.evaluate(HITS)
            if bad:
                fails.append(f"{tag}: peek {i}: the raven takes the taps meant for {sorted(set(bad))}")
            page.wait_for_function(f"{GHOST}.mode === 'idle'", timeout=9000)
        page.evaluate(f"{GHOST}.peek(0)"); page.wait_for_timeout(2000)
        p = page.evaluate("(() => { const lv = window.__chamber.roomView.living, h = lv.json.hotspots.find((x) => x.id === 'tarot'); const q = lv.toScreen(h.x + h.w * .5, h.y + h.h * .5); return [q.x, q.y]; })()")
        page.touchscreen.tap(p[0], p[1])
        page.wait_for_function("window.__chamber.state.tarot", timeout=5000)
    except Exception as e:
        fails.append(f"{tag}: the peeks: {str(e).splitlines()[0]}")
    fails += [f"{tag}: error: {e}" for e in errors]
    ctx.close()

    # leaving the room mid-flight: nothing of the raven's is left running
    ctx, page, errors = fresh(browser, base, vp, tier)
    cdp = ctx.new_cdp_session(page)
    try:
        page.wait_for_function(f"{SPRITES}.every(([w]) => w > 0)", timeout=15000)
        page.evaluate(f"{GHOST}.peek(4)"); page.wait_for_timeout(800)   # in from the left edge: in flight
        if not page.evaluate("document.querySelector('.gh-bob').classList.contains('fly')"):
            fails.append(f"{tag}: the raven is not flying 0.8 s into a side peek")
        if not page.evaluate("window.__own()"):
            fails.append(f"{tag}: the census sees no timer of ghost.js while the raven flies (the check would pass for nothing)")
        page.evaluate("window.__chamber.roomView.hide()"); page.wait_for_timeout(3500)
        own = page.evaluate("window.__own()")
        if own:
            fails.append(f"{tag}: {own} timer(s) made by ghost.js still pending 3.5 s after leaving the room")
        if page.evaluate(f"{GHOST}.mode") != "off" or page.evaluate("document.querySelector('.gh-bob').classList.contains('fly')"):
            fails.append(f"{tag}: the raven did not stop (mode {page.evaluate(f'{GHOST}.mode')})")
        rounds = []
        for r in range(14):   # the first rounds still warm the room's own caches (its listeners plateau by the sixth); after that, nothing may grow
            page.evaluate("window.__chamber.roomView.show({ instant: true })"); page.wait_for_timeout(500)
            page.evaluate(f"{GHOST}.peek({r % 3})"); page.wait_for_timeout(900)
            page.evaluate("window.__chamber.roomView.hide()"); page.wait_for_timeout(400)
            if r in (7, 13):
                rounds.append(listeners(page, cdp))
        if rounds[1][0] > rounds[0][0] + 2 or rounds[1][1] > rounds[0][1] + 40:
            fails.append(f"{tag}: seven more rounds of leaving and coming back grew it: listeners/nodes {rounds[0]} -> {rounds[1]}")
        before = listeners(page, cdp)
        page.evaluate(f"{GHOST}.dispose()")
        after = listeners(page, cdp)
        if after[0] >= before[0] or page.evaluate("!!document.querySelector('.gh-layer')"):
            fails.append(f"{tag}: dispose() left its listeners or its layer: {before} -> {after}")
    except Exception as e:
        fails.append(f"{tag}: leaving: {str(e).splitlines()[0]}")
    fails += [f"{tag}: error: {e}" for e in errors]
    ctx.close()
    print(f"{tag}: sprites, tour, peeks, tap, timers, listeners checked", flush=True)
    return fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    bad = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for vp in PHONES:
            for tier in ("full", "lite"):
                bad += check(browser, base, vp, tier)
        browser.close()
    httpd.shutdown()
    for f in bad:
        print("FAIL", f)
    print("guide ok" if not bad else f"{len(bad)} failures")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

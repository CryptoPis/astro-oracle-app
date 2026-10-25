"""Astro Room smoke test (dev tool, the demo build).

    python -m scripts.build_frontend
    python -m scripts.chamber_check            # FULL and LITE, 390x844, Georgian

Per tier: the Room shows (FULL: its video plays, LITE: its still poster); the list of practices opens over it, every
station opens from it and comes back with the app's Back (the same handler as Telegram's BackButton) into the Room; the
profile opens over the Room and closes; no console or page errors. After 10 rounds of visits: the heap (after a garbage
collection), the DOM and the event listeners do not grow, no more than one station's video is still loaded, and no
timers or animation loops are left running. Exit code 1 if anything fails.
"""
import json
import sys

from playwright.sync_api import sync_playwright

from scripts.devserver import serve

VP = {"width": 390, "height": 844}
ARGS = ["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=d3d11", "--enable-unsafe-swiftshader"]
STATIONS = ["tarot", "sphere", "gift", "coffee", "advisor", "dream", "moon", "aura", "horo", "num", "chart"]
ROUNDS = 10


def flag(sid):
    return "state.tarot" if sid == "tarot" else "state.sphere" if sid == "sphere" else f"state.scene === '{sid}'"


def back_to_room(page):
    for _ in range(6):
        if page.evaluate("window.__chamber.state.room && !window.__chamber.state.panel"):
            return
        page.evaluate("window.__astro.back()"); page.wait_for_timeout(450)
    page.wait_for_function("window.__chamber.state.room && !window.__chamber.state.panel", timeout=6000)


def visit(page, sid, from_list=False):
    if from_list:
        page.evaluate("window.__chamber.compass()")
        page.wait_for_function("window.__chamber.state.compass", timeout=4000)
        page.evaluate(f"document.querySelector('#chList .ch-item[data-id=\"{sid}\"]').click()")
    else:
        page.evaluate(f"window.__chamber.open('{sid}')")
    page.wait_for_function(f"window.__chamber.{flag(sid)} && !window.__chamber.state.room", timeout=15000)
    page.wait_for_timeout(600)
    back_to_room(page)


def check(browser, base, tier):
    from scripts.measure_room import LIVE   # the timers' and videos' census
    ctx = browser.new_context(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
    ctx.add_init_script(LIVE)
    page = ctx.new_page(); cdp = ctx.new_cdp_session(page)
    errors, fails = [], []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    page.wait_for_timeout(3000)
    got = page.evaluate("window.__chamber.tier()")
    if got != tier:
        fails.append(f"tier {got}, asked {tier}")
    vid = page.evaluate("(() => { const v = document.querySelector('#chRoom video.lv-base'); return v ? { playing: !v.paused, ready: v.readyState } : null; })()")
    if tier == "full" and not (vid and vid["playing"]):
        fails.append(f"the room's video does not play: {vid}")
    if tier == "lite" and vid:
        fails.append("LITE loads the room's video")

    def snap():
        cdp.send("HeapProfiler.enable"); cdp.send("HeapProfiler.collectGarbage"); page.wait_for_timeout(500)
        cdp.send("Performance.enable")
        m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
        return {"heap": m["JSHeapUsedSize"] / 2**20, "nodes": int(m["Nodes"]), "listeners": int(m["JSEventListeners"]), **page.evaluate("window.__live()")}

    for sid in STATIONS:   # every station from the list of practices, Back into the Room
        try:
            visit(page, sid, from_list=True)
        except Exception as e:  # noqa: BLE001
            fails.append(f"{sid} from the list: {str(e).splitlines()[0][:120]}")
    try:   # the profile over the Room, then closed
        page.evaluate("window.__chamber.open('profile')")
        page.wait_for_function("window.__chamber.state.panel && !document.getElementById('v-profile').hidden", timeout=6000)
        back_to_room(page)
    except Exception as e:  # noqa: BLE001
        fails.append(f"profile: {str(e).splitlines()[0][:120]}")
    one = snap()
    for _ in range(ROUNDS - 1):
        for sid in STATIONS:
            try:
                visit(page, sid)
            except Exception as e:  # noqa: BLE001
                fails.append(f"{sid}: {str(e).splitlines()[0][:120]}"); break
    page.wait_for_timeout(2500)
    end = snap()
    if end["heap"] - one["heap"] > 3: fails.append(f"heap grew {one['heap']:.1f} -> {end['heap']:.1f} MB")
    if end["nodes"] - one["nodes"] > 300: fails.append(f"DOM grew {one['nodes']} -> {end['nodes']}")
    if end["listeners"] - one["listeners"] > 30: fails.append(f"listeners grew {one['listeners']} -> {end['listeners']}")
    if end["loaded"] > 1 + (tier == "full"): fails.append(f"{end['loaded']} videos still loaded in the Room")
    if end["intervals"] > one["intervals"] or end["frames"] > max(1, one["frames"]): fails.append(f"timers left running: {one} -> {end}")
    fails += [f"console: {e}" for e in errors]
    print(f"{tier}: {'ok' if not fails else 'FAIL'} · heap {one['heap']:.1f} -> {end['heap']:.1f} MB · nodes {one['nodes']} -> {end['nodes']}"
          f" · listeners {one['listeners']} -> {end['listeners']} · videos loaded {end['loaded']} · timers {end['timeouts']}/{end['intervals']}/{end['frames']}")
    for f in fails:
        print("   ", f)
    ctx.close()
    return not fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ok = all([check(b, base, "full"), check(b, base, "lite")])
        b.close()
    httpd.shutdown()
    print("\nall chamber checks passed" if ok else "\nchamber check FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

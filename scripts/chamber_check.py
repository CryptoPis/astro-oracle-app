"""Oracle chamber smoke test + performance probe (dev tool, uses the demo build).

    python -m scripts.build_frontend
    python -m scripts.chamber_check            # FULL and LITE, 390x844, Georgian
    python -m scripts.chamber_check --perf     # also FPS / first-interactive / memory on a 4x throttled CPU,
                                               # FULL at both graphics levels (High, Medium) and LITE

Checks per tier: every station opens from the compass and closes with the back action (the same handler as
Telegram's BackButton), no console errors, no WebGL context loss, no memory growth after 10 station visits; FULL:
the photographic textures load without a failure (the memory baseline is taken after they are on the GPU).
Exit code 1 if anything fails.
"""
import json
import sys

from playwright.sync_api import sync_playwright

from scripts.devserver import serve

VP = {"width": 390, "height": 844}
ARGS = ["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=d3d11", "--enable-unsafe-swiftshader"]


def open_page(browser, base, tier, throttle=None, gfx=None):
    ctx = browser.new_context(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1') } catch (e) {}")
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text and "404" not in m.text else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    cdp = ctx.new_cdp_session(page)
    if throttle:
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": throttle})
    page.add_init_script("""window.__lost = 0; document.addEventListener('webglcontextlost', () => window.__lost++, true);
      window.__t0 = performance.now();""")
    page.goto(f"{base}&tier={tier}" + (f"&gfx={gfx}" if gfx else ""))
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
    first = page.evaluate("""() => { const s = performance.getEntriesByName('chamber-start')[0], r = performance.getEntriesByName('chamber-ready')[0],
      nav = performance.getEntriesByType('navigation')[0];
      return { total: Math.round(performance.now()), dom: Math.round(nav.domInteractive), chamber: s && r ? Math.round(r.startTime - s.startTime) : null }; }""")
    return ctx, page, cdp, errors, first


def heap(page, cdp):
    cdp.send("HeapProfiler.collectGarbage")
    page.wait_for_timeout(300)
    cdp.send("HeapProfiler.collectGarbage")
    return page.evaluate("""() => { const e = window.__chamber.engine, r = e.renderer;
      return { heap: performance.memory ? performance.memory.usedJSHeapSize : 0,
        geometries: r ? r.info.memory.geometries : 0, textures: r ? r.info.memory.textures : 0, nodes: document.getElementsByTagName('*').length }; }""")


def smoke(page, cdp, tier, errors):
    fails = []
    ids = page.evaluate("[...document.querySelectorAll('#chList .ch-item')].map((b) => b.dataset.id)")
    if len(ids) < 12:
        fails.append(f"compass lists {len(ids)} items")
    before = None
    for rnd in range(2):          # first round: every station; second: 10 more visits for the memory check
        for i, sid in enumerate(ids if rnd == 0 else ids[:10]):
            page.evaluate("window.__chamber.compass()")
            page.wait_for_timeout(350)
            page.click(f"#chList .ch-item[data-id='{sid}']")
            page.wait_for_timeout(1700)
            opened = page.evaluate("document.getElementById('scroller').classList.contains('ch-open') || !!window.__chamber.state.stage")
            if not opened:
                fails.append(f"{tier}: {sid} did not open")
            page.evaluate("window.__astro.back()")
            page.wait_for_timeout(1300)
            if page.evaluate("!!window.__chamber.state.stage"):     # a stage: the first back closed its panel only
                page.evaluate("window.__astro.back()")
                page.wait_for_timeout(1300)
            closed = page.evaluate("!document.getElementById('scroller').classList.contains('ch-open') && !window.__chamber.engine.focused")
            if not closed:
                fails.append(f"{tier}: {sid} did not close with back")
        if rnd == 0:
            if tier == "full":   # jumping from one stage straight to another must end the first one
                page.evaluate("window.__chamber.open('tarot')")
                page.wait_for_timeout(2500)
                page.evaluate("window.__chamber.compass()")
                page.wait_for_timeout(400)
                page.click("#chList .ch-item[data-id='sphere']")
                page.wait_for_timeout(2600)
                hud = page.evaluate("[...document.querySelectorAll('#chHud > *')].map((n) => n.className).join(' ')")
                if "ch-seg" in hud or "ch-q" not in hud or page.evaluate("document.querySelectorAll('.ch-answer').length") != 1:
                    fails.append(f"{tier}: the tarot stage survived a jump to the sphere ({hud})")
                page.evaluate("window.__astro.back()")
                page.wait_for_timeout(1500)
            before = heap(page, cdp)   # after a warm-up: every object has been drawn once (GPU uploads are lazy)
    after = heap(page, cdp)
    grow = (after["heap"] - before["heap"]) / max(1, before["heap"])
    mem = {"before": before, "after": after, "heap_growth": round(grow, 3)}
    if grow > .15:
        fails.append(f"{tier}: heap grew {grow:.0%} after 10 visits")
    if after["geometries"] > before["geometries"] or after["textures"] > before["textures"]:
        fails.append(f"{tier}: GPU objects grew {before['geometries']}/{before['textures']} -> {after['geometries']}/{after['textures']}")
    if page.evaluate("window.__lost"):
        fails.append(f"{tier}: WebGL context lost")
    fails += [f"{tier}: console: {e}" for e in errors]
    return fails, mem


OVER_SHEET = """() => {   // the room's overlays that would be seen over the open list of practices
  const sheet = document.querySelector('#chCompass .ch-compass-in').getBoundingClientRect(), out = [];
  for (const n of document.querySelectorAll('.ch-zl, .ch-hz, .ch-hud-foot, .ch-hud > *, .ch-symbols span, .ch-answer')) {
    const r = n.getBoundingClientRect(); if (!r.width || !r.height) continue;
    let e = n, shown = true; while (e && e !== document) { const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity < .05) { shown = false; break; } e = e.parentElement; }
    if (!shown) continue;
    const hit = document.elementFromPoint(Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2)));
    const overList = r.bottom > sheet.top && r.top < sheet.bottom;
    if (overList || (hit && n.contains(hit))) out.push((n.className || n.tagName) + ' ' + (n.textContent || '').trim().slice(0, 24)); }
  return out; }"""


def overlays_over_sheets(page, tier):
    """Bug report 2026-10-22 (Android 360x800): zodiac glyphs and transit chips ("Jupiter ☌ your Sun") were drawn over the
    services list. With the dome in view, and with the horoscope stage running, the list must cover all of the room."""
    fails = []
    for setup, undo in (("window.__chamber.up(true)", "window.__chamber.up(false)"), ("window.__chamber.open('horo')", "window.__astro.back(); window.__astro.back()")):
        page.evaluate(setup)
        page.wait_for_timeout(3200)
        page.evaluate("window.__chamber.compass()")
        page.wait_for_timeout(700)
        seen = page.evaluate(OVER_SHEET)
        if seen:
            fails.append(f"{tier}: shown over the list ({setup}): {seen[:6]}")
        page.evaluate("window.__astro.back()")   # closes the list
        page.wait_for_timeout(500)
        for part in undo.split("; "):
            page.evaluate(part)
            page.wait_for_timeout(1300)
    return fails


CLOTH = .836   # the tarot table's velvet surface (static/chamber/room.js, scripts/hero/assets/tarot.mjs)
CARD_WATCH = """() => { const e = window.__chamber.engine, T = e.THREE, v = new T.Vector3(); window.__cardLow = 9; window.__cardWatch = true;
  const tick = () => { e.scene.traverse((o) => { const u = o.userData; if (!u || !u.face || !u.body || !u.card) return;   // the drawn cards
      const edge = u.body.children[0]; if (!edge.geometry.boundingBox) edge.geometry.computeBoundingBox(); const bb = edge.geometry.boundingBox;
      for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) {
        v.set(x, y, z).applyMatrix4(edge.matrixWorld); window.__cardLow = Math.min(window.__cardLow, v.y); } });
    if (window.__cardWatch) requestAnimationFrame(tick); };
  requestAnimationFrame(tick); }"""


def deep_tarot(page, cdp):
    """Three full tarot draws (shuffle, pull, server draw, flips, reading) then back: card faces must be released, and no
    drawn card may dip into the cloth at any frame (bug 2026-10-22: a face-up card sank and lost a corner under the velvet)."""
    from scripts.chamber_videos import tarot_flow
    base = heap(page, cdp)
    page.evaluate(CARD_WATCH)
    for k in range(3):
        tarot_flow(page, three=k % 2 == 0)
        for _ in range(2):                                          # the reading panel, then the table
            page.evaluate("window.__astro.back()")
            page.wait_for_timeout(1400)
    low = page.evaluate("(() => { window.__cardWatch = false; return window.__cardLow; })()")
    after = heap(page, cdp)
    ok = after["textures"] <= base["textures"] and after["geometries"] <= base["geometries"]
    return ok, base, after, low


def fps(page, seconds=5, turning=True):
    """FPS, the worst frame and the long frames (over 33 ms: a dropped frame at 60 Hz twice over; over 50 ms: a visible hitch)"""
    return page.evaluate("""async ([ms, turning]) => { let n = 0, worst = 0, l33 = 0, l50 = 0, last = performance.now(); const t0 = last;
      let i = 0; const turn = turning ? setInterval(() => window.__chamber.turn(++i % 10), 900) : 0;
      await new Promise((res) => { const f = (now) => { n++; const d = now - last; worst = Math.max(worst, d); if (d > 33) l33++; if (d > 50) l50++; last = now; if (now - t0 < ms) requestAnimationFrame(f); else res(); }; requestAnimationFrame(f); });
      clearInterval(turn); window.__chamber.turn(0); return { fps: Math.round(n / (ms / 1000) * 10) / 10, worst_ms: Math.round(worst), over33: l33, over50: l50 }; }""", [seconds * 1000, turning])


def scroll_fps(page, station="num", seconds=4):
    """A station's glass sheet scrolled up and down by a finger's pace (40 px per frame) while the room is behind it"""
    page.evaluate(f"window.__chamber.open('{station}')")
    page.wait_for_timeout(2500)
    r = page.evaluate("""async (ms) => { const sc = document.getElementById('scroller'); let n = 0, worst = 0, l33 = 0, l50 = 0, dir = 1, last = performance.now(); const t0 = last;
      await new Promise((res) => { const f = (now) => { n++; const d = now - last; worst = Math.max(worst, d); if (d > 33) l33++; if (d > 50) l50++; last = now;
        sc.scrollTop += dir * 40; if (sc.scrollTop <= 0 || sc.scrollTop + sc.clientHeight >= sc.scrollHeight - 2) dir = -dir;
        if (now - t0 < ms) requestAnimationFrame(f); else res(); }; requestAnimationFrame(f); });
      return { fps: Math.round(n / (ms / 1000) * 10) / 10, worst_ms: Math.round(worst), over33: l33, over50: l50, height: sc.scrollHeight }; }""", seconds * 1000)
    page.evaluate("window.__astro.back()")
    page.wait_for_timeout(1300)
    return r


def heroes(page, timeout_ms=90000):
    """wait for the hero assets (FULL); their report and when they were all in (ms since the page started)"""
    return page.evaluate("""async (ms) => { const e = window.__chamber.engine; if (!e.heroes) return null;
      const r = await Promise.race([e.heroes, new Promise((res) => setTimeout(() => res({ timeout: true }), ms))]);
      return { ...r, done_ms: Math.round(performance.now()) }; }""", timeout_ms)


def budget():
    """the download budget from the files: first paint (gzip), the photographic sets, the hero plans (budget.js in Node)"""
    import gzip
    import shutil
    import subprocess
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    ch = root / "static" / "chamber"
    boot = ["main", "stations", "tier", "adapt", "tex", "fx", "room", "full", "post", "shell"]
    files = [root / "static" / "index.html", root / "static" / "vendor" / "three-0.160.0.module.min.js", ch / "chamber.css"] + [ch / f"{m}.js" for m in boot]
    fp = sum(len(gzip.compress(f.read_bytes(), 9)) for f in files)
    photo = {"high": sum((ch / "img" / f).stat().st_size for f in ["stone_1024.webp", "floor_1024.webp", "rug_768.webp", "velvet_768.webp", "stone_n_512.webp", "floor_n_512.webp", "window_1024.webp", "moon_512.webp", "dome_512.webp"]),
             "medium": sum((ch / "img" / f).stat().st_size for f in ["stone_512.webp", "floor_512.webp", "rug_512.webp", "velvet_512.webp", "stone_n_512.webp", "floor_n_512.webp", "window_512.webp", "moon_512.webp", "dome_512.webp"])}
    out = {"first_paint_gzip": fp, "photo_set": photo}
    node = shutil.which("node")
    if node:
        for lv in ("high", "medium"):
            js = (f"import * as G from {json.dumps((ch / 'budget.js').as_uri())}; import {{ readFileSync }} from 'node:fs';"
                  f"const m = JSON.parse(readFileSync(new URL({json.dumps((ch / 'hero' / 'manifest.json').as_uri())}), 'utf8'));"
                  f"const order = ['tarot', 'sphere', 'gift', 'moon', 'coffee', 'advisor', 'aura', 'dream', 'chart', 'num'];"
                  f"const p = G.plan(m, '{lv}', {{ spent: {fp + photo[lv]}, order }});"
                  f"console.log(JSON.stringify({{ total: p.total, hero: p.total - {fp + photo[lv]}, assets: p.items.filter((x) => x.kind === 'asset').map((x) => x.name), skipped: p.skipped }}));")
            r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True, timeout=30)
            out[lv] = json.loads(r.stdout) if r.returncode == 0 else r.stderr
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    perf = "--perf" in sys.argv
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    all_fails, report = [], {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for tier in ("full", "lite"):
            ctx, page, cdp, errors, first = open_page(browser, base, tier)
            got = page.evaluate("window.__chamber.tier()")
            if got != tier:
                all_fails.append(f"asked for {tier}, got {got}")
            if tier == "full":   # the level chosen from frames 10-50, and the lazy texture set
                tex = page.evaluate("Promise.race([window.__chamber.engine.texReady, new Promise((r) => setTimeout(() => r(null), 30000))])")
                h = heroes(page)
                if h:
                    print(f"full: hero models {h.get('loaded')} failed {h.get('failed')} in at {h.get('done_ms')} ms")
                    if h.get("failed") or h.get("timeout"):
                        all_fails.append(f"full: hero models failed: {h}")
                lvl = page.evaluate("({ gfx: window.__chamber.engine.gfx, ms: window.__chamber.engine.gfxMeasuredMs, windows: window.__chamber.engine.gfxMeasures })")
                print(f"full: auto level {lvl['gfx']} (measured windows {lvl['windows']}) · textures {tex}")
                if not tex or tex["failed"]:
                    all_fails.append(f"full: textures did not load: {tex}")
                report["full_auto"] = {**lvl, "textures": tex}
            fails, mem = smoke(page, cdp, tier, errors)
            fails += overlays_over_sheets(page, tier)
            if tier == "full":
                ok, b0, b1, low = deep_tarot(page, cdp)
                print(f"full: 3 tarot draws · GPU geometries/textures {b0['geometries']}/{b0['textures']} -> {b1['geometries']}/{b1['textures']}"
                      f" · lowest card corner {low:.4f} m (cloth {CLOTH})")
                if not ok:
                    fails.append("full: tarot draws leaked GPU objects")
                if low < CLOTH:
                    fails.append(f"full: a drawn card went {1000 * (CLOTH - low):.1f} mm into the cloth")
                if page.evaluate("document.getElementById('chCoinVal').textContent") == "1,250":
                    fails.append("full: tarot draws paid no reward")
            all_fails += fails
            report[tier] = {"smoke": "ok" if not fails else fails, "memory": mem}
            print(f"{tier}: {'ok' if not fails else fails} · heap {mem['before']['heap'] // 1024} -> {mem['after']['heap'] // 1024} KB"
                  f" · GPU geometries/textures {mem['after']['geometries']}/{mem['after']['textures']}")
            ctx.close()
            for gfx in (("high", "medium") if tier == "full" else (None,)) if perf else ():
                name = f"{tier}-{gfx}" if gfx else tier
                ctx, page, cdp, errors, first = open_page(browser, base, tier, throttle=4, gfx=gfx)
                hero = None
                if gfx:   # measure the finished room: the textures and the hero models are on the GPU
                    page.evaluate("Promise.race([window.__chamber.engine.texReady, new Promise((r) => setTimeout(r, 30000))])")
                    hero = heroes(page)
                page.wait_for_timeout(1500)
                idle = fps(page, 4, turning=False)
                moving = fps(page, 6, turning=True)
                scrolling = scroll_fps(page)
                gpu = page.evaluate("(() => { const r = window.__chamber.engine.renderer; return r ? { dpr: r.getPixelRatio(), calls: r.info.render.calls, triangles: r.info.render.triangles, textures: r.info.memory.textures } : null; })()")
                report[name] = {**report.get(name, {}), "perf_4x_cpu": {"first_interactive_ms": first, "idle": idle, "turning": moving, "scrolling": scrolling, "gpu": gpu,
                                                                       "heroes": hero and {k: hero.get(k) for k in ("loaded", "failed", "done_ms", "bytes", "plan")}}}
                print(f"{name} @4x CPU: interactive at {first['total']} ms (page parsed {first['dom']} ms, chamber boot {first['chamber']} ms)"
                      f" · idle {idle} · turning {moving} · scrolling {scrolling} · {gpu}"
                      + (f" · heroes {len(hero.get('loaded') or [])} in at {hero.get('done_ms')} ms" if hero else ""))
                ctx.close()
        browser.close()
    httpd.shutdown()
    if perf:
        report["budget"] = budget()
    print(json.dumps(report, ensure_ascii=False, indent=1) if perf else "")
    if all_fails:
        print("FAILED:\n- " + "\n- ".join(all_fails))
        sys.exit(1)
    print("all chamber checks passed")


if __name__ == "__main__":
    main()

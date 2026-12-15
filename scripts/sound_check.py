"""Sound starts with the first gesture (regression).

    python -m scripts.build_frontend
    python -m scripts.sound_check     # 360x780, FULL and LITE; exit code 1 on a failure

- a returning person's first touch anywhere makes the one AudioContext "running" and starts the room's ambience (the fire
  loop playing): FULL (the bed was fetched and decoded while the room idled) within 300 ms of the gesture, LITE (fetched on
  the gesture) within 4 s;
- the language picker's tap is a gesture too: the context exists and the ambience plays right after it;
- the sound button pulses (class "wait") until the audio runs, then stops; a muted profile never makes a context and never
  pulses, and the choice survives a reload;
- a finger down on a station's object plays its sound at once (before any video): the sound module's `played` list;
- the tower's omens (whisper, creak, far bell) and the magic moments (singing bowl, crystal: reveal, chime, chest) play
  without an error, and the omen timer is armed once the ambience runs.
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import serve
from scripts.room_flows import tap

VP = {"width": 360, "height": 780}
INIT = "try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); %s } catch (e) {}"


def ctx_for(browser, extra=""):
    c = browser.new_context(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2)
    c.add_init_script(INIT % extra)
    return c


def room_ready(page):
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)


def fire_playing(page):
    return page.evaluate("(() => { const a = window.__chamber.snd; return !!(a.mod && a.ctx === 'running' && String(a.mod.debug().loops.fire || '').startsWith('playing')); })()")


EMPTY = """(() => { const r = window.__chamber.roomView.living;   // a point on the painting with no object under it
  for (let y = 560; y > 120; y -= 20) for (let x = 40; x < 330; x += 20) { const p = r.toArt(x, y); if (!r.hitAt(p.x, p.y)) return [x, y]; } return [200, 300]; })()"""


def returning(browser, base, tier):
    fails, tag = [], f"{tier} returning"
    ctx = ctx_for(browser); page = ctx.new_page(); errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}&tier={tier}"); room_ready(page)
    if tier == "full":   # the room idles: the bed is fetched and decoded before any gesture
        try:
            page.wait_for_function("(() => { const p = window.__chamber.snd.pre; return p.size >= 2; })()", timeout=20000)
            page.wait_for_function("(async () => { const p = window.__chamber.snd.pre; return (await p.get('fire')) !== null && (await p.get('rain')) !== null; })()", timeout=20000)
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: the room's bed was not decoded while idle")
    if page.evaluate("document.documentElement.dataset.audio") == "running":
        fails.append(f"{tag}: the audio ran before any gesture")
    if not page.evaluate("document.querySelector('.r2-ic').classList.contains('wait')"):
        fails.append(f"{tag}: the sound button does not pulse before the audio runs")
    page.wait_for_timeout(300)
    ex, ey = page.evaluate(EMPTY)
    t0 = page.evaluate("performance.now()")
    tap(page, ex, ey)   # the first touch anywhere (no object under it)
    ms = None
    for _ in range(400):
        if fire_playing(page):
            ms = page.evaluate("performance.now()") - t0; break
        page.wait_for_timeout(15)
    limit = 300 + 60 if tier == "full" else 4000   # + the tap's own 60 ms hold
    if ms is None:
        fails.append(f"{tag}: the ambience never started after the first touch")
    elif ms > limit:
        fails.append(f"{tag}: the ambience took {ms:.0f} ms after the first touch (limit {limit})")
    page.wait_for_timeout(300)
    if page.evaluate("document.querySelector('.r2-ic').classList.contains('wait')"):
        fails.append(f"{tag}: the sound button still pulses with the audio running")
    # a finger down on an object: its sound at once
    page.wait_for_function("window.__chamber.roomView && window.__chamber.roomView.living.json")
    x, y = page.evaluate("""(() => { const r = window.__chamber.roomView.living, h = r.json.hotspots.find((h) => h.station === 'sphere'); const p = r.toScreen(h.x + h.w / 2, h.y + h.h / 2); return [p.x, p.y]; })()""")
    page.mouse.move(x, y); page.mouse.down(); page.wait_for_timeout(250)
    played = page.evaluate("window.__chamber.snd.mod ? window.__chamber.snd.mod.debug().played : []")
    page.mouse.up()
    if "shimmer" not in played:
        fails.append(f"{tag}: a finger on the ball did not play its sound at once ({played})")
    print(f"{tag}: ambience {'%.0f ms' % ms if ms is not None else 'never'}, played {played}", flush=True)
    if errors:
        fails.append(f"{tag}: page errors {errors[:2]}")
    ctx.close()
    return fails


def first_visit(browser, base, tier):
    fails, tag = [], f"{tier} language picker"
    c = browser.new_context(viewport=VP, is_mobile=True, has_touch=True, device_scale_factor=2)
    c.add_init_script("try { localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
    page = c.new_page()
    page.goto(f"{base}&tier={tier}")
    page.wait_for_selector("#langPick.on", timeout=30000)
    page.wait_for_timeout(1500)
    if page.evaluate("!!window.__astroAudio.ctx"):
        fails.append(f"{tag}: a context existed before the tap")
    r = page.locator("#langPick .lp-opt[data-lang=en]").bounding_box()
    tap(page, r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
    if not page.evaluate("!!window.__astroAudio.ctx"):
        fails.append(f"{tag}: the picker's tap did not make the audio context")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
    try:
        page.wait_for_function("(() => { const a = window.__chamber.snd; return !!(a.mod && a.ctx === 'running' && String(a.mod.debug().loops.fire || '').startsWith('playing')); })()", timeout=20000)
    except Exception:   # noqa: BLE001
        fails.append(f"{tag}: the ambience did not start after the picker's tap ({page.evaluate('window.__chamber.snd.ctx')})")
    print(f"{tag}: ctx {page.evaluate('window.__chamber.snd.ctx')}", flush=True)
    c.close()
    return fails


def muted(browser, base):
    fails, tag = [], "muted"
    ctx = ctx_for(browser, "localStorage.setItem('astro.sound', 'off');"); page = ctx.new_page()
    page.goto(f"{base}&tier=full"); room_ready(page)
    tap(page, *page.evaluate(EMPTY)); page.wait_for_timeout(1500)
    if page.evaluate("!!window.__astroAudio.ctx") or page.evaluate("document.querySelector('.r2-ic').classList.contains('wait')"):
        fails.append(f"{tag}: a muted profile made a context or pulsed")
    page.reload(); room_ready(page)
    if page.evaluate("localStorage.getItem('astro.sound')") != "off" or not page.evaluate("document.querySelector('.r2-ic').classList.contains('muted')"):
        fails.append(f"{tag}: the mute choice did not survive a reload")
    print(f"{tag}: ok", flush=True)
    ctx.close()
    return fails


def voices(browser, base):
    fails, tag = [], "voices"
    ctx = ctx_for(browser); page = ctx.new_page(); errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}&tier=full"); room_ready(page)
    tap(page, *page.evaluate(EMPTY))
    page.wait_for_function("(() => { const a = window.__chamber.snd; return !!(a.mod && a.ctx === 'running'); })()", timeout=8000)
    page.evaluate("""(() => { const m = window.__chamber.sound; ['whisper', 'creak', 'bell'].forEach((n) => m.omen(n));
      ['reveal', 'chime', 'chest', 'bowl', 'shimmer'].forEach((n) => m.play(n)); })()""")
    page.wait_for_timeout(1500)
    played = page.evaluate("window.__chamber.sound.debug().played")
    if errors: fails.append(f"{tag}: page errors {errors}")
    if "bowl" not in played: fails.append(f"{tag}: the bowl did not play ({played})")
    print(f"{tag}: played {played}", flush=True)
    ctx.close()
    return fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    fails = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        for tier in ("full", "lite"):
            fails += returning(browser, base, tier)
            fails += first_visit(browser, base, tier)
        fails += muted(browser, base)
        fails += voices(browser, base)
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or "sound starts with the first gesture, in FULL and LITE")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

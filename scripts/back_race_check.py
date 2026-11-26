"""Back while a station is still opening (dev tool, the demo build): the opening is cancelled cleanly, the room comes back
on its held frame, and the next taps work. Rapid open / back / open sequences too.

    python -m scripts.build_frontend
    python -m scripts.back_race_check          # 360x780, 412x915, 358x800, FULL and LITE; exit code 1 on a failure
    python -m scripts.back_race_check 360 full # one phone, one tier (~2 min)
    BR_ONE=1 python -m scripts.back_race_check # one phone, FULL only (quick)

The bug (2026-11-26, on main too): a tap on a station, then Back ~2 s later while her scene was still fading in, left
the room hidden (her scene gone too) and every later tap did nothing. Three back paths, each at several moments of the
opening (in the walk, before her scene exists; her scene loading / fading in; the room's last 720 ms under her):
  app   window.__astro.back() (the app's goBack: Telegram's Back outside Telegram, the hardware back in the demo)
  tg    a stand-in Telegram.WebApp, its BackButton's onClick (the real path inside Telegram)
  arrow her scene's own "<" (.t2-back), tapped as soon as it is on screen (plain browser only: Telegram hides it)
After each back: the room is on (state, class, not hidden), no scene left on screen, the veil clear, the room's
painting held (FULL), the room's touch layer under the finger, Telegram's BackButton hidden; the next tap is taken.
Then a real tap opens a station to the end, and its Back brings the room back again.
"""
import os
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import serve
from scripts.room_flows import tap
from scripts.tg_insets_check import FAKE_TG, UA
from scripts.video_once_check import HELD, PHONES

LS = "try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}"
DELAYS = (300, 900, 2000, 2700)   # ms after the tap: in the walk / her scene loading / fading in / the room's last 720 ms
STATIONS = ("coffee", "tarot", "sphere")   # a station2 scene, the tarot ritual, the crystal ball (three open paths)
ROOM = "window.__chamber.roomView.living"
HOSTS = "[c.tarot2 && c.tarot2.el, c.sphere2 && c.sphere2.el, ...Object.values(c.scenes || {}).map((s) => s && s.el)].filter(Boolean)"

# what is wrong with the room right now ([] = the room is back, whole)
ROOM_BAD = """(full) => { const c = window.__chamber, rv = c.roomView, r = rv.el, lv = rv.living, bad = [];
  if (!c.state.room) bad.push('state.room false'); if (c.state.scene || c.state.tarot || c.state.sphere) bad.push('a scene still open: ' + (c.state.scene || (c.state.tarot ? 'tarot' : 'sphere')));
  if (r.hidden) bad.push('room hidden'); if (!r.classList.contains('on')) bad.push('room not on');
  if (rv.opening) bad.push('room still opening'); if (rv.busy) bad.push('room busy (a walk)');
  const veil = r.querySelector('.lv-veil'); if (veil && +getComputedStyle(veil).opacity > .05) bad.push('veil ' + (+getComputedStyle(veil).opacity).toFixed(2));
  for (const h of %s) if (!h.hidden && getComputedStyle(h).visibility !== 'hidden') bad.push('a scene on screen: ' + h.className);
  if (full && !(%s)) bad.push('room painting not held');
  const J = lv.json, s = J && J.hotspots.find((x) => x.station === 'gift');
  if (s) { const p = lv.toScreen(s.x + s.w / 2, s.y + s.h / 2), n = document.elementFromPoint(p.x, p.y); if (!n || !r.contains(n)) bad.push('the finger lands on ' + (n ? n.tagName + '.' + n.className : 'nothing')); }
  if (window.Telegram && Telegram.WebApp.BackButton.isVisible) bad.push("Telegram's BackButton shown in the room");
  return bad; }""".replace("%s", HOSTS, 1).replace("%s", HELD % ROOM, 1)
OPENED = """(sid) => { const c = window.__chamber, s = sid === 'tarot' ? c.tarot2 : sid === 'sphere' ? c.sphere2 : (c.scenes || {})[sid];
  const on = sid === 'tarot' ? c.state.tarot : sid === 'sphere' ? c.state.sphere : c.state.scene === sid;
  return !!(on && s && !s.el.hidden && s.el.classList.contains('on') && !c.state.room && c.roomView.el.hidden && !c.roomView.opening); }"""
HOST = "(sid) => { const c = window.__chamber; const s = sid === 'tarot' ? c.tarot2 : sid === 'sphere' ? c.sphere2 : (c.scenes || {})[sid]; return s && s.el; }"


def do_back(page, mode, sid=None):
    if mode == "tg":
        page.evaluate("window.__tgBack()")
    elif mode == "arrow":   # her own arrow, as soon as it is on screen
        page.wait_for_function(f"(() => {{ const h = ({HOST})({sid!r}); return !!h && !h.hidden && h.classList.contains('on'); }})()", timeout=10000, polling="raf")
        page.evaluate(f"(({HOST})({sid!r})).querySelector('.t2-back').click()")
    else:
        page.evaluate("window.__astro.back()")


def room_ok(page, full, timeout=4000):
    """the room whole again within `timeout` ms; else what is wrong"""
    t = 0
    while True:
        bad = page.evaluate(ROOM_BAD, full)
        if not bad or t >= timeout:
            return bad
        page.wait_for_timeout(150); t += 150


def real_tap(page, sid):
    x, y = page.evaluate(f"""(() => {{ const lv = {ROOM}, h = lv.json.hotspots.find((h) => h.station === {sid!r});
      const p = lv.toScreen(h.x + h.w / 2, h.y + h.h / 2); return [p.x, p.y]; }})()""")
    tap(page, x, y)


def open_to_end(page, full, mode, sid, tag, fails, real=True):
    """a tap opens `sid` to its end, then Back (this mode) brings the room back whole"""
    if real:
        real_tap(page, sid)
    else:
        page.evaluate(f"window.__chamber.roomView.tap({sid!r})")
    try:
        page.wait_for_function(f"({OPENED})({sid!r})", timeout=12000)
    except Exception:   # noqa: BLE001
        fails.append(f"{tag}: a tap on {sid} did not open it: {page.evaluate(ROOM_BAD, full)}"); return False
    page.wait_for_timeout(600)
    for _ in range(4):   # her own steps back first, then the room
        if page.evaluate("window.__chamber.state.room"):
            break
        page.evaluate("window.__tgBack()" if mode == "tg" else "window.__astro.back()"); page.wait_for_timeout(500)
    bad = room_ok(page, full)
    if bad:
        fails.append(f"{tag}: {sid} opened to its end, then Back: {bad}")
    return not bad


def run(browser, base, vp, tier, tg):
    tag0, fails = f"{vp['width']}x{vp['height']} {tier}{' telegram' if tg else ''}", []
    ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2, **({"user_agent": UA} if tg else {}))
    ctx.add_init_script(LS)
    if tg:
        ctx.add_init_script(FAKE_TG % (24, 48))
    page = ctx.new_page(); errors = []
    page.on("console", lambda m: errors.append(m.text + " " + str((m.location or {}).get("url", ""))) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    full = tier == "full"
    page.goto(f"{base}&tier={tier}")
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room && window.__chamber.roomView.living.json", timeout=30000)
    if full:
        page.wait_for_function(HELD % ROOM, timeout=20000)
    page.wait_for_timeout(800)
    modes = ("tg",) if tg else ("app", "arrow")
    for mode in modes:
        cases = [(s, None) for s in STATIONS] if mode == "arrow" else [(s, d) for s in STATIONS for d in DELAYS]
        for sid, d in cases:
            tag = f"{tag0} {mode} {sid}@{d if d is not None else 'arrow'}"
            if room_ok(page, full, 6000):
                fails.append(f"{tag}: the room was not whole before the tap: {page.evaluate(ROOM_BAD, full)}"); break
            page.evaluate(f"window.__chamber.roomView.tap({sid!r})")
            page.wait_for_timeout(60)
            if page.evaluate("window.__chamber.roomView.opening === false"):
                fails.append(f"{tag}: the tap was not taken"); continue
            if d is not None:
                page.wait_for_timeout(d)
            do_back(page, mode, sid)
            bad = room_ok(page, full)
            if bad:
                fails.append(f"{tag}: back during the opening: {bad}"); break
        else:
            open_to_end(page, full, mode, "gift", f"{tag0} {mode} after", fails)
    # rapid: open / back / open / back / open, then the last one to its end and back
    if not fails:
        b = "window.__tgBack()" if tg else "window.__astro.back()"
        for sid, wait in (("coffee", 250), ("coffee", 120), ("tarot", 1300), ("sphere", 80), ("gift", 2100)):
            page.evaluate(f"window.__chamber.roomView.tap({sid!r})"); page.wait_for_timeout(wait); page.evaluate(b); page.wait_for_timeout(90)
        bad = room_ok(page, full)
        if bad:
            fails.append(f"{tag0} rapid: {bad}")
        else:
            open_to_end(page, full, "tg" if tg else "app", "coffee", f"{tag0} rapid then", fails, real=True)
    if errors:
        fails.append(f"{tag0}: console errors: {errors[:3]}")
    print(f"{tag0}: {'ok' if not fails else len(fails)}", flush=True)
    ctx.close()
    return fails


def main():
    """a fresh browser for each phone / tier / Telegram (one long-lived headless Chrome crashes its renderer after many
    pages on the dev machine); a crash is a failure, and the exit never waits on a crashed browser's teardown"""
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    fails = []
    one, want = os.environ.get("BR_ONE"), sys.argv[1:]   # e.g. `360 full`: one phone, one tier
    phones = [p for p in PHONES if not want or str(p["width"]) == want[0]]
    tiers = [t for t in ("full", "lite") if len(want) < 2 or t == want[1]]
    with sync_playwright() as pw:
        for vp in phones[:1] if one else phones:
            for tier in ("full",) if one else tiers:
                for tg in (False, True):
                    browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
                    try:
                        fails += run(browser, base, vp, tier, tg)
                        browser.close()
                    except Exception as e:   # noqa: BLE001
                        fails.append(f"{vp['width']}x{vp['height']} {tier}{' telegram' if tg else ''}: crashed: {str(e).splitlines()[0][:160]}")
                        print(fails[-1], flush=True)
    print("\n".join(fails) or "back during a station's opening cancels it: the room comes back held, and taps work", flush=True)
    os._exit(1 if fails else 0)


if __name__ == "__main__":
    main()

"""Telegram full-screen check (dev tool, the demo build): one back, and nothing of ours under Telegram's header.

    python -m scripts.build_frontend
    python -m scripts.tg_insets_check          # exit code 1 if something fails

A stand-in Telegram.WebApp (Bot API 8.0, Android) is put on the page before it loads: initData set, a BackButton,
requestFullscreen() that answers late (300 ms) with safeAreaInset top 24 and contentSafeAreaInset top 48 or 90 and fires
fullscreenChanged / safeAreaChanged / contentSafeAreaChanged, as the real client does. The device's own env(safe-area)
top is 24 too (CDP override). dist/preview.html stays in demo mode under it (PREVIEW). Then, at 360x740 and 412x915:

1. Inside Telegram our "<" arrow (.t2-back) is never shown, in the room or in any of the 11 stations, and Telegram's
   BackButton is shown in a station and hidden in the room; Telegram's Back walks out of every station to the room.
   In a plain browser (no Telegram) the arrow is shown in a station.
2. In the room and in every station (after her first line): no text and no control starts above
   safe + content top (Telegram's header and the status bar), and her lines (.t2-say) overlap no control.
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS, STATIONS, flag
from scripts.devserver import serve

UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
SIZES = [(360, 740), (412, 915)]
CONTENT = [48, 90]
SAFE = 24

FAKE_TG = """(() => {
  const SAFE = %d, CONTENT = %d, h = {}, fire = (e) => (h[e] || []).forEach((f) => { try { f(); } catch (x) { console.error(x); } });
  const zero = () => ({ top: 0, bottom: 0, left: 0, right: 0 });
  const BackButton = { isVisible: false, show() { this.isVisible = true; }, hide() { this.isVisible = false; }, onClick(f) { h.__back = f; }, offClick() {} };
  const W = {
    initData: "query_id=check&user=%%7B%%22id%%22%%3A1%%7D&auth_date=1&hash=0", initDataUnsafe: { user: { id: 1, first_name: "Check", language_code: "en" } },
    platform: "android", version: "8.0", isVersionAtLeast: (v) => parseFloat(v) <= 8.0, colorScheme: "dark", themeParams: {},
    isExpanded: true, isFullscreen: false, viewportHeight: innerHeight, viewportStableHeight: innerHeight,
    safeAreaInset: zero(), contentSafeAreaInset: zero(), BackButton,
    HapticFeedback: { impactOccurred() {}, notificationOccurred() {}, selectionChanged() {} },
    ready() {}, expand() {}, close() {}, disableVerticalSwipes() {}, enableClosingConfirmation() {}, disableClosingConfirmation() {},
    setHeaderColor() {}, setBackgroundColor() {}, setBottomBarColor() {}, onEvent(e, f) { (h[e] = h[e] || []).push(f); }, offEvent() {},
    requestFullscreen() { setTimeout(() => { W.isFullscreen = true; fire("fullscreenChanged");
      W.safeAreaInset = { ...zero(), top: SAFE }; fire("safeAreaChanged");
      W.contentSafeAreaInset = { ...zero(), top: CONTENT }; fire("contentSafeAreaChanged"); }, 300); },
  };
  window.Telegram = { WebApp: W }; window.__tgBack = () => h.__back && h.__back();
})();"""

LS = "try { localStorage.setItem('astro.lang', 'en'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}"

# what is on screen in the open scene: text (an element with its own text) and controls; the back arrows; her lines
PROBE = """(host) => {
  const root = host ? document.querySelector(host) : document.getElementById('ch');
  const shown = (n) => { const r = n.getBoundingClientRect(), cs = getComputedStyle(n);
    return r.width >= 1 && r.height >= 1 && cs.visibility !== 'hidden' && cs.display !== 'none' && +cs.opacity > 0.05
      && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth && !n.closest('[hidden], .r2-sr'); };
  const fade = (n) => { for (let p = n; p && p !== document.body; p = p.parentElement) if (+getComputedStyle(p).opacity < 0.05) return true; return false; };
  const box = (n) => { const r = n.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom }; };
  const tag = (n) => n.tagName.toLowerCase() + (n.id ? '#' + n.id : '') + [...n.classList].slice(0, 2).map((c) => '.' + c).join('');
  const ctl = 'button, a[href], input:not([type=hidden]), textarea, select, [role=button], .t2-moons, .x2-price';
  const items = [];
  const scope = host ? [root] : [document.querySelector('.ch-top'), root.querySelector('.r2-ui')].filter(Boolean);
  for (const s of scope) for (const n of s.querySelectorAll('*')) {
    if (!shown(n) || fade(n)) continue;
    const own = [...n.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim());
    const isCtl = n.matches(ctl);
    if (!own && !isCtl) continue;
    const r = n.getBoundingClientRect(); if (r.width > innerWidth * 0.9 && r.height > innerHeight * 0.5) continue;   // a full-screen layer
    const round = isCtl && parseFloat(getComputedStyle(n).borderTopLeftRadius) >= Math.min(r.width, r.height) / 2 - 0.5;   // a round control (the moon, the orb): a circle, not its box
    items.push({ tag: tag(n), ctl: isCtl, round, say: !!n.closest('.t2-say'), text: (n.textContent || '').trim().slice(0, 24), ...box(n) });
  }
  const top = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--tg-content-safe-area-inset-top')) || 0;
  const probe = document.createElement('i'); probe.style.cssText = 'position:fixed;top:0;padding-top:var(--ch-top,0px)'; document.body.append(probe);
  const chTop = parseFloat(getComputedStyle(probe).paddingTop) || 0; probe.remove();
  const sayEl = host && root.querySelector('.t2-say');
  return { items, chTop, content: top, tgBack: !!(window.Telegram && Telegram.WebApp.BackButton.isVisible),
           arrows: [...document.querySelectorAll('.t2-back')].filter((n) => shown(n)).length,
           sayTop: sayEl ? sayEl.getBoundingClientRect().top : null, lines: sayEl ? sayEl.querySelectorAll('.t2-line').length : 0 };
}"""

HOST = {"tarot": "#chTarot", "sphere": "#chSphere"}


def host_of(sid):
    return HOST.get(sid) or f"#ch{sid[0].upper()}{sid[1:]}2"


def cross(a, b):
    """a (a text box) overlaps b (a control): boxes; a round control as its circle, 3 px of grace for its soft edge."""
    if not (a["l"] < b["r"] - 0.5 and b["l"] < a["r"] - 0.5 and a["t"] < b["b"] - 0.5 and b["t"] < a["b"] - 0.5):
        return False
    if not b.get("round"):
        return True
    cx, cy, r = (b["l"] + b["r"]) / 2, (b["t"] + b["b"]) / 2, min(b["r"] - b["l"], b["b"] - b["t"]) / 2
    nx, ny = min(max(cx, a["l"]), a["r"]), min(max(cy, a["t"]), a["b"])
    return ((nx - cx) ** 2 + (ny - cy) ** 2) ** 0.5 < r - 3


def judge(tag, g, floor, fails):
    for it in g["items"]:
        if it["t"] < floor - 0.5:
            fails.append(f"{tag}: {it['tag']} '{it['text']}' top {it['t']:.0f} is under Telegram's header (floor {floor:.0f})")
    if g["sayTop"] is not None and g["sayTop"] < floor - 0.5:
        fails.append(f"{tag}: her lines start at {g['sayTop']:.0f}, under Telegram's header (floor {floor:.0f})")
    for s in (i for i in g["items"] if i["say"]):
        for c in (i for i in g["items"] if i["ctl"] and not i["say"]):
            if cross(s, c):
                fails.append(f"{tag}: her line '{s['text']}' overlaps {c['tag']}")


def run_tg(browser, base, w, h, content):
    tag0, fails = f"{w}x{h} content{content}", []
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2.6, is_mobile=True, has_touch=True, user_agent=UA)
    ctx.add_init_script(LS)
    ctx.add_init_script(FAKE_TG % (SAFE, content))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    ctx.new_cdp_session(page).send("Emulation.setSafeAreaInsetsOverride", {"insets": {"top": SAFE, "bottom": 0, "left": 0, "right": 0}})
    page.goto(base)
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    page.wait_for_function(f"Telegram.WebApp.isFullscreen && document.documentElement.dataset.tgback === '1'", timeout=5000)
    page.wait_for_timeout(500)
    floor = SAFE + content
    g = page.evaluate(PROBE, None)
    if abs(g["chTop"] - floor) > 0.5:
        fails.append(f"{tag0}: --ch-top is {g['chTop']:.0f}, not safe {SAFE} + content {content}")
    if g["tgBack"]:
        fails.append(f"{tag0} room: Telegram's BackButton is shown in the room")
    if g["arrows"]:
        fails.append(f"{tag0} room: our back arrow is shown inside Telegram")
    judge(f"{tag0} room", g, floor, fails)
    for sid in STATIONS:
        tag = f"{tag0} {sid}"
        page.evaluate(f"window.__chamber.open('{sid}')")
        try:
            page.wait_for_function(f"window.__chamber.{flag(sid)} && !window.__chamber.state.room", timeout=20000)
            page.wait_for_function(f"(() => {{ const s = document.querySelector('{host_of(sid)} .t2-say'); return s && s.querySelector('.t2-line'); }})()", timeout=6000)
        except Exception:
            pass   # a station that says nothing at once: its empty line box is still checked
        page.wait_for_timeout(1300)   # her line in focus (1.2 s)
        g = page.evaluate(PROBE, host_of(sid))
        if g["arrows"]:
            fails.append(f"{tag}: our back arrow is shown inside Telegram")
        if not g["tgBack"]:
            fails.append(f"{tag}: Telegram's BackButton is hidden in a station")
        judge(tag, g, floor, fails)
        print(f"  {tag}: {len(g['items'])} items, lines {g['lines']}, say top {g['sayTop'] if g['sayTop'] is None else round(g['sayTop'])}", flush=True)
        for _ in range(6):   # Telegram's Back, as a person taps it: the station's own step back first, then the room
            if page.evaluate("window.__chamber.state.room && !window.__chamber.state.panel"):
                break
            page.evaluate("window.__tgBack()"); page.wait_for_timeout(500)
        try:
            page.wait_for_function("window.__chamber.state.room && !window.__chamber.state.tarot && !window.__chamber.state.sphere && !window.__chamber.state.scene", timeout=6000)
            page.wait_for_timeout(450)
            if page.evaluate("Telegram.WebApp.BackButton.isVisible"):
                fails.append(f"{tag}: Telegram's BackButton still shown after coming back to the room")
        except Exception:
            fails.append(f"{tag}: Telegram's Back did not bring the room back")
    fails += [f"{tag0}: page error {e}" for e in errs]
    ctx.close()
    return fails


def run_browser(browser, base):
    """No Telegram: the arrow is ours, shown in a station, under the env inset."""
    fails = []
    ctx = browser.new_context(viewport={"width": 360, "height": 740}, device_scale_factor=2.6, is_mobile=True, has_touch=True, user_agent=UA)
    ctx.add_init_script(LS)
    page = ctx.new_page()
    page.goto(base)
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && window.__chamber.state.room", timeout=30000)
    for sid in ("moon", "sphere", "tarot"):
        page.evaluate(f"window.__chamber.open('{sid}')")
        page.wait_for_function(f"window.__chamber.{flag(sid)} && !window.__chamber.state.room", timeout=20000)
        page.wait_for_timeout(900)
        if page.evaluate(PROBE, host_of(sid))["arrows"] != 1:
            fails.append(f"browser {sid}: our back arrow is not shown in a plain browser")
        page.evaluate(f"document.querySelector('{host_of(sid)} .t2-back').click()")
        page.wait_for_timeout(300)
        page.evaluate("(() => { for (let i = 0; i < 3; i++) if (!window.__chamber.state.room) window.__astro.back(); })()")
        page.wait_for_function("window.__chamber.state.room", timeout=6000)
    ctx.close()
    return fails


def main() -> int:
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1&tier=full"
    fails = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        try:
            for w, h in SIZES:
                for c in CONTENT:
                    f = run_tg(browser, base, w, h, c); fails += f
                    print(f"telegram {w}x{h} content {c}: {'ok' if not f else str(len(f)) + ' problems'}", flush=True)
            f = run_browser(browser, base); fails += f
            print(f"plain browser: {'ok' if not f else str(len(f)) + ' problems'}", flush=True)
        finally:
            browser.close()
            httpd.shutdown()
    for x in fails:
        print("FAIL", x)
    print("tg_insets_check:", "OK" if not fails else f"{len(fails)} FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

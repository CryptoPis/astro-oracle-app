"""The cat (yes/no oracle): the /next station on a phone (Pixel 7), in the demo and against a local server.

    python -m scripts.cat_check http://127.0.0.1:8765 OUT_DIR [ka]

The server must run this checkout with BOT_TOKEN=123456:CANDLE-TEST, AI_PROVIDER=mock, BOT_ENABLED=false and a throwaway
SQLite DATABASE_URL (never port 8000, never production).
Parts:
  demo   /next demo: tap the cat in the room, the station opens; ask a typed question (an answer word, a line, 2 left);
         the same question again keeps its answer; two more, then the cat sleeps
  real   a user with signed initData against /api/cat: the same flow on the real server
Screenshots: OUT_DIR/cat-*.png. Prints PASS or FAIL with the reasons.
"""
import json
import os
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

BASE, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
LANG = sys.argv[3] if len(sys.argv) > 3 else "en"
TOKEN = "123456:CANDLE-TEST"
fails: list[str] = []
LS = (f"try{{localStorage.setItem('astro.lang','{LANG}');localStorage.setItem('astro.chIntro','1');"
      "localStorage.setItem('astro.ghTour','1');localStorage.setItem('astro.r2Seen','1');}catch(e){}")


def check(ok, msg):
    if not ok:
        fails.append(msg)
        print("  FAIL", msg)


def init_data(uid: int, name: str, start: str | None = None) -> str:
    from app.security import sign_init_data
    f = {"user": {"id": uid, "first_name": name, "language_code": "en"}, "auth_date": int(time.time()), "query_id": "AAC"}
    if start:
        f["start_param"] = start
    return sign_init_data(f, TOKEN)


def api(uid: int, name: str, method: str, path: str, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "tma " + init_data(uid, name), "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"null")


def fake_tg(data: str, uid: int, name: str, start: str | None) -> str:
    unsafe = {"user": {"id": uid, "first_name": name, "language_code": "en"}, **({"start_param": start} if start else {})}
    return """(() => { const h = {};
  const W = { initData: %s, initDataUnsafe: %s, platform: "android", version: "8.0", isVersionAtLeast: (v) => parseFloat(v) <= 8.0,
    colorScheme: "dark", themeParams: {}, isExpanded: true, isFullscreen: false, viewportHeight: innerHeight, viewportStableHeight: innerHeight,
    safeAreaInset: { top: 0, bottom: 0, left: 0, right: 0 }, contentSafeAreaInset: { top: 0, bottom: 0, left: 0, right: 0 },
    BackButton: { isVisible: false, show() { this.isVisible = true; }, hide() { this.isVisible = false; }, onClick() {}, offClick() {} },
    HapticFeedback: { impactOccurred() {}, notificationOccurred() {}, selectionChanged() {} },
    ready() {}, expand() {}, close() {}, disableVerticalSwipes() {}, enableClosingConfirmation() {}, disableClosingConfirmation() {},
    setHeaderColor() {}, setBackgroundColor() {}, setBottomBarColor() {}, onEvent(e, f) { (h[e] = h[e] || []).push(f); }, offEvent() {},
    requestFullscreen() {}, openTelegramLink(u) { (window.__tgLinks = window.__tgLinks || []).push(u); }, openLink(u) {} };
  window.Telegram = { WebApp: W }; })();""" % (json.dumps(data), json.dumps(unsafe))


def boot(pg, url):
    pg.goto(url, wait_until="domcontentloaded")
    pg.wait_for_selector("#splash", state="hidden", timeout=60000)


def launch(p):
    return p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)   # CHROMIUM: a browser other than Playwright's own


def phone(p, browser, extra=None):
    ctx = browser.new_context(**p.devices["Pixel 7"])
    ctx.add_init_script(LS)
    if extra:
        ctx.add_init_script(extra)
        ctx.route("https://telegram.org/**", lambda r: r.fulfill(status=200, content_type="text/javascript", body="/* stand-in */"))
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, pg, errs


def shot(pg, name):
    pg.wait_for_timeout(900)
    pg.screenshot(path=f"{OUT}/cat-{name}.png")


def parch(pg):
    return pg.evaluate("(document.querySelector('.ct-parch.on') || {}).innerText || ''")


def ask(pg, q):
    pg.wait_for_selector(".ct-parch.on .ct-q", timeout=15000)
    pg.wait_for_timeout(700)
    pg.fill(".ct-q", q)
    pg.locator(".ct-parch.on .ct-go").click()
    pg.wait_for_selector(".ct-word.on", timeout=15000)
    pg.wait_for_selector(".ct-parch.on .ct-ans", timeout=15000)
    return pg.inner_text(".ct-word"), parch(pg)


def flow(pg, errs, tag):
    pg.wait_for_selector("#chRoom.on .r2-sr button[data-id=cat]", state="attached", timeout=30000)   # (window.__chamber is the demo's only)
    pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('.r2-sr button[data-id=cat]').click()")
    pg.wait_for_function("(() => { const h = document.getElementById('chCat2'); return h && !h.hidden && h.classList.contains('on'); })()", timeout=20000)
    pg.wait_for_selector(".ct-parch.on .ct-go", timeout=10000)
    shot(pg, f"{tag}-ask")
    w1, t1 = ask(pg, "Will the trip go well?")
    shot(pg, f"{tag}-answer")
    check(w1 and "2" in t1, f"{tag}: first answer {w1!r} {t1!r}")
    pg.locator(".ct-parch.on .ct-go").click()
    w2, t2 = ask(pg, "will the trip go well")
    check(w2 == w1 and "2" in t2, f"{tag}: the same question kept its answer {w1!r} -> {w2!r}, {t2!r}")
    for q in ("Second?", "Third?"):
        pg.locator(".ct-parch.on .ct-go").click()
        ask(pg, q)
    check(pg.locator(".ct-parch.on .ct-go").count() == 0, f"{tag}: no 'ask another' after the third")
    shot(pg, f"{tag}-last")
    check(not errs, f"{tag}: page errors {errs[:3]}")


def main():
    with sync_playwright() as p:
        browser = launch(p)
        print("demo")
        ctx, pg, errs = phone(p, browser)
        boot(pg, BASE + "/next?chosen")
        flow(pg, errs, "demo")
        ctx.close()
        print("real")
        uid = 880000 + int(time.time()) % 100000   # a fresh person each run (three questions a day)
        api(uid, "Nino", "POST", "/api/auth/verify")
        api(uid, "Nino", "PATCH", "/api/user/profile", {"birth_date": "1994-05-02", "lang": LANG})
        ctx, pg, errs = phone(p, browser, fake_tg(init_data(uid, "Nino"), uid, "Nino", None))
        boot(pg, BASE + "/next")
        flow(pg, errs, "real")
        ctx.close()
        browser.close()
    print("FAIL" if fails else "PASS", *fails, sep="\n  ")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

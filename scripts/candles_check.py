"""Two candles: the /next station on a phone (Pixel 7), in the demo and with two real users against a local server.

    python -m scripts.candles_check http://127.0.0.1:8765 OUT_DIR

The server must run this checkout with BOT_TOKEN=123456:CANDLE-TEST, AI_PROVIDER=mock, BOT_ENABLED=false and a throwaway
SQLite DATABASE_URL (never port 8000, never production). Telegram is a stand-in (telegram.org's script is blocked): each
user gets initData signed with that test token, so the app talks to the real /api/candles.

Parts:
  demo-inviter  /next demo: open the station, light my candle, the share screen has a startapp=c_ link
  demo-friend   /next demo with ?startapp=c_<token>: the pair opens by itself, light the second, the percent, the deep reading
  demo-new      a new person by the link: the birth date first, then the pair
  real          two users: A lights a candle and sends it (t.me/share link recorded), B (new, no birth date) opens the link,
                onboards, lights the second; both see the same percent; A pays the deep reading (40), B opens it free;
                nothing B receives carries A's birth date
Screenshots: OUT_DIR/candles-*.png. Prints PASS or FAIL with the reasons.
"""
import json
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

BASE, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
TOKEN = "123456:CANDLE-TEST"
LS = ("try{localStorage.setItem('astro.lang','en');localStorage.setItem('astro.chIntro','1');"
      "localStorage.setItem('astro.ghTour','1');localStorage.setItem('astro.r2Seen','1');}catch(e){}")
fails: list[str] = []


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


def phone(p, browser, extra_init=None):
    ctx = browser.new_context(**p.devices["Pixel 7"])
    ctx.add_init_script(LS)
    if extra_init:
        ctx.add_init_script(extra_init)
        ctx.route("https://telegram.org/**", lambda r: r.fulfill(status=200, content_type="text/javascript", body="/* stand-in */"))
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, pg, errs


def shot(pg, name):
    pg.wait_for_timeout(700)
    pg.screenshot(path=f"{OUT}/candles-{name}.png")


def station_open(pg):
    pg.wait_for_function("(() => { const h = document.getElementById('chCandles2'); return h && !h.hidden && h.classList.contains('on'); })()", timeout=20000)


def parch_text(pg):
    return pg.evaluate("(document.querySelector('.c2-parch.on') || {}).innerText || ''")


def click_go(pg, text=None):
    loc = pg.locator(".c2-parch.on .c2-go") if text is None else pg.locator(".c2-parch.on .c2-go", has_text=text)
    loc.first.wait_for(state="visible", timeout=15000)
    pg.wait_for_timeout(800)   # the parchment's slide-in
    loc.first.click()


def boot(pg, url):
    pg.goto(url, wait_until="domcontentloaded")
    pg.wait_for_selector("#splash", state="hidden", timeout=60000)


def type_date(pg, d, m, y):
    pg.wait_for_selector("#onboard:not([hidden])", timeout=20000)
    pg.locator("#obD").click()
    pg.keyboard.type(d + m + y)
    pg.locator("#obForm button").first.click()


FRIEND_TOK = "DemoFriendToken1234567"   # 22 url-safe chars


def demo(p, browser):
    print("demo-inviter")
    ctx, pg, errs = phone(p, browser)
    boot(pg, BASE + "/next?chosen")
    pg.wait_for_function("window.__chamber && window.__chamber.state.room", timeout=30000)
    pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('.r2-sr button[data-id=candles]').click()")
    station_open(pg)
    pg.wait_for_selector(".c2-parch.on .c2-go", timeout=10000)
    shot(pg, "demo-intro")
    check("Light mine" in parch_text(pg), f"intro text: {parch_text(pg)!r}")
    click_go(pg, "Light mine")
    pg.wait_for_selector(".c2-link", timeout=10000)
    link = pg.inner_text(".c2-link")
    check("startapp=c_" in link, f"share link {link!r}")
    shot(pg, "demo-share")
    check(not errs, f"demo-inviter page errors {errs[:3]}")
    ctx.close()

    print("demo-friend")
    ctx, pg, errs = phone(p, browser)
    boot(pg, BASE + f"/next?chosen&startapp=c_{FRIEND_TOK}")
    station_open(pg)
    pg.wait_for_selector(".c2-parch.on .c2-go", timeout=10000)
    check("Nino" in parch_text(pg), f"invite text: {parch_text(pg)!r}")
    shot(pg, "demo-invite")
    click_go(pg, "Light the second candle")
    pg.wait_for_selector(".c2-pct.on", timeout=10000)
    pg.wait_for_timeout(1800)
    pct = pg.inner_text(".c2-pct")
    check(pct.endswith("%") and 35 <= int(pct[:-1]) <= 97, f"percent {pct!r}")
    check("Nino" in parch_text(pg) and "Pisces" in parch_text(pg), f"result text: {parch_text(pg)!r}")
    shot(pg, "demo-result")
    click_go(pg, "Deeper reading")
    pg.wait_for_selector(".x2-scroll.on .c2-read", timeout=10000)
    shot(pg, "demo-deep")
    check(not errs, f"demo-friend page errors {errs[:3]}")
    ctx.close()

    print("demo-new")
    ctx, pg, errs = phone(p, browser)
    boot(pg, BASE + f"/next?new&chosen&startapp=c_{FRIEND_TOK}")
    check(not pg.evaluate("!!document.getElementById('chCandles2') && !document.getElementById('chCandles2').hidden"),
          "the pair opened before the birth date")
    shot(pg, "demo-new-onboard")
    type_date(pg, "25", "03", "1992")
    station_open(pg)
    pg.wait_for_selector(".c2-parch.on .c2-go", timeout=10000)
    check("Nino" in parch_text(pg), f"after onboarding: {parch_text(pg)!r}")
    shot(pg, "demo-new-invite")
    check(not errs, f"demo-new page errors {errs[:3]}")
    ctx.close()


def real(p, browser):
    print("real: two users")
    a, b = 900000000 + int(time.time()) % 100000, 910000000 + int(time.time()) % 100000
    api(a, "Ana", "POST", "/api/auth/verify")
    api(a, "Ana", "PATCH", "/api/user/profile", {"birth_date": "1990-08-15", "lang": "en"})
    # A: the room, the shelf's candles, light mine, send
    ctx_a, pa, errs_a = phone(p, browser, fake_tg(init_data(a, "Ana"), a, "Ana", None))
    boot(pa, BASE + "/")
    pa.wait_for_selector(".r2-sr button[data-id=candles]", state="attached", timeout=30000)
    pa.wait_for_timeout(2500)
    pa.evaluate("document.querySelector('.r2-sr button[data-id=candles]').click()")
    station_open(pa)
    click_go(pa, "Light mine")
    pa.wait_for_selector(".c2-link", timeout=10000)
    link = "https://" + pa.inner_text(".c2-link")
    tok = link.split("startapp=c_")[1]
    pa.locator(".c2-parch.on .c2-go", has_text="Send").click()
    sent = pa.evaluate("window.__tgLinks || []")
    check(any(u.startswith("https://t.me/share/url?url=") and f"c_{tok}" in u for u in sent), f"share link not opened: {sent}")
    shot(pa, "real-a-share")

    # B: new, by the link: onboarding, then the pair
    ctx_b, pb, errs_b = phone(p, browser, fake_tg(init_data(b, "Beka", f"c_{tok}"), b, "Beka", f"c_{tok}"))
    bodies = []
    pb.on("response", lambda r: bodies.append(r.text()) if "/api/candles" in r.url and r.status == 200 else None)
    boot(pb, BASE + "/")
    shot(pb, "real-b-onboard")
    type_date(pb, "25", "03", "1992")
    station_open(pb)
    pb.wait_for_selector(".c2-parch.on .c2-go", timeout=15000)
    check("Ana" in parch_text(pb), f"B invite: {parch_text(pb)!r}")
    shot(pb, "real-b-invite")
    click_go(pb, "Light the second candle")
    pb.wait_for_selector(".c2-pct.on", timeout=15000)
    pb.wait_for_timeout(2000)
    pct_b = pb.inner_text(".c2-pct")
    shot(pb, "real-b-result")

    # A: the list shows the lit pair; its result is the same percent; A pays the deep reading
    pa.reload(wait_until="domcontentloaded")
    pa.wait_for_selector("#splash", state="hidden", timeout=60000)
    pa.wait_for_selector(".r2-sr button[data-id=candles]", state="attached", timeout=30000)
    pa.wait_for_timeout(2500)
    pa.evaluate("document.querySelector('.r2-sr button[data-id=candles]').click()")
    station_open(pa)
    pa.locator(".c2-parch.on .c2-item").first.wait_for(state="visible", timeout=15000)
    check("Beka" in parch_text(pa), f"A list: {parch_text(pa)!r}")
    pa.wait_for_timeout(800)
    pa.locator(".c2-parch.on .c2-item").first.click()
    pa.wait_for_selector(".c2-pct.on", timeout=15000)
    pct_a = pa.inner_text(".c2-pct")
    check(pct_a == pct_b, f"A sees {pct_a}, B sees {pct_b}")
    before = api(a, "Ana", "GET", "/api/user/wallet")["balance"]
    click_go(pa, "Deeper reading")
    pa.wait_for_selector(".x2-scroll.on .c2-read", timeout=15000)
    shot(pa, "real-a-deep")
    after = api(a, "Ana", "GET", "/api/user/wallet")["balance"]
    check(before - after == 40, f"A paid {before - after}, not 40")

    # B opens the deep reading free
    b_before = api(b, "Beka", "GET", "/api/user/wallet")["balance"]
    pb.reload(wait_until="domcontentloaded")
    pb.wait_for_selector("#splash", state="hidden", timeout=60000)
    station_open(pb)   # the link's token is still in initData: the pair opens again
    click_go(pb, "Open the deeper reading")
    pb.wait_for_selector(".x2-scroll.on .c2-read", timeout=15000)
    check("gift from Ana" in pb.inner_text(".x2-scroll.on"), "B's deep reading does not say it was a gift from A")
    shot(pb, "real-b-deep")
    check(api(b, "Beka", "GET", "/api/user/wallet")["balance"] == b_before, "B was charged for the deep reading")
    blob = " ".join(bodies)
    for leak in ("1990-08-15", "1990", str(a), "birth"):
        check(leak not in blob, f"B received {leak!r}")
    check(not errs_a and not errs_b, f"page errors A {errs_a[:3]} B {errs_b[:3]}")
    ctx_a.close()
    ctx_b.close()


with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", args=["--autoplay-policy=no-user-gesture-required"])
    try:
        demo(p, br)
        real(p, br)
    finally:
        br.close()
print("FAIL" if fails else "PASS")
for f in fails:
    print(" -", f)

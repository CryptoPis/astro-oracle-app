"""The wish candle: the /next station on a phone (Pixel 7), in the demo and against a local server.

    python -m scripts.wish_check http://127.0.0.1:8765 OUT_DIR [ka]

Server as for scripts.cat_check (BOT_TOKEN=123456:CANDLE-TEST, AI_PROVIDER=mock, BOT_ENABLED=false, a throwaway SQLite).
Parts:
  demo       tap the wish candle in the room; write a wish and light it: the burning view (time left, the wish)
  demo-done  /next?wishdone (the demo lights it already burned down): "did it come true?", answer yes, light a new one
  real       a signed-in user against /api/wish: light (the wish comes back), put it out, the wish view again
Screenshots: OUT_DIR/wish-*.png. Prints PASS or FAIL with the reasons.
"""
import sys
import time

from playwright.sync_api import sync_playwright

from scripts.cat_check import BASE, LANG, OUT, api, boot, check, fails, fake_tg, init_data, launch, phone


def shot(pg, name):
    pg.wait_for_timeout(900)
    pg.screenshot(path=f"{OUT}/wish-{name}.png")


def parch(pg):
    return pg.evaluate("(document.querySelector('.wc-parch.on') || {}).innerText || ''")


def enter(pg):
    pg.wait_for_selector("#chRoom.on .r2-sr button[data-id=wish]", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('.r2-sr button[data-id=wish]').click()")
    pg.wait_for_function("(() => { const h = document.getElementById('chWish2'); return h && !h.hidden && h.classList.contains('on'); })()", timeout=20000)
    pg.wait_for_selector(".wc-parch.on .wc-in", timeout=10000)
    pg.wait_for_timeout(800)


def light(pg, wish):
    pg.fill(".wc-in", wish)
    pg.locator(".wc-parch.on .wc-go").click()


def main():
    with sync_playwright() as p:
        browser = launch(p)
        print("demo")
        ctx, pg, errs = phone(p, browser)
        boot(pg, BASE + "/next?chosen")
        enter(pg)
        shot(pg, "demo-light")
        light(pg, "A trip to the sea")
        pg.wait_for_selector(".wc-parch.on .wc-time", timeout=10000)
        shot(pg, "demo-burning")
        check("A trip to the sea" in parch(pg), f"burning view {parch(pg)!r}")
        check(not errs, f"demo: page errors {errs[:3]}")
        ctx.close()

        print("demo-done")
        ctx, pg, errs = phone(p, browser)
        boot(pg, BASE + "/next?chosen&wishdone")
        enter(pg)
        light(pg, "A new job")
        pg.wait_for_selector(".wc-parch.on .wc-a", timeout=10000)
        shot(pg, "demo-ask")
        pg.wait_for_timeout(600)
        pg.locator(".wc-parch.on .wc-a").first.click()
        pg.wait_for_selector(".wc-parch.on .wc-go", timeout=10000)
        shot(pg, "demo-thanks")
        pg.locator(".wc-parch.on .wc-go").click()
        pg.wait_for_selector(".wc-parch.on .wc-row", timeout=10000)
        check("A new job" in parch(pg), f"history {parch(pg)!r}")
        shot(pg, "demo-history")
        check(not errs, f"demo-done: page errors {errs[:3]}")
        ctx.close()

        print("real")
        uid = 870000 + int(time.time()) % 100000
        api(uid, "Nino", "POST", "/api/auth/verify")
        api(uid, "Nino", "PATCH", "/api/user/profile", {"birth_date": "1994-05-02", "lang": LANG})
        ctx, pg, errs = phone(p, browser, fake_tg(init_data(uid, "Nino"), uid, "Nino", None))
        boot(pg, BASE + "/next")
        enter(pg)
        light(pg, "Real wish")
        pg.wait_for_selector(".wc-parch.on .wc-time", timeout=10000)
        shot(pg, "real-burning")
        s = api(uid, "Nino", "GET", "/api/wish")
        check(s["current"] and s["current"]["wish"] == "Real wish" and s["current"]["burning"], f"server state {s}")
        pg.wait_for_timeout(600)
        pg.locator(".wc-parch.on .wc-out").click()
        pg.wait_for_selector(".wc-parch.on .wc-in", timeout=10000)
        check(api(uid, "Nino", "GET", "/api/wish")["current"] is None, "put out")
        check(not errs, f"real: page errors {errs[:3]}")
        ctx.close()
        browser.close()
    print("FAIL" if fails else "PASS", *fails, sep="\n  ")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

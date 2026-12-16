"""The book of fate: the /next station on a phone (Pixel 7), in the demo and against a local server.

    python -m scripts.fate_check http://127.0.0.1:8765 OUT_DIR [ka]

Server as for scripts.cat_check (BOT_TOKEN=123456:CANDLE-TEST, AI_PROVIDER=mock, BOT_ENABLED=false, a throwaway SQLite).
Parts:
  demo   tap the skull in the room: Medea remembers the 12-day-old tarot reading, "it did"; the book with its pages;
         a page opens on the scroll
  empty  /next?fateempty: the empty book says how it fills
  real   a signed-in user: the book is empty; after a card of the day (the mock AI) it lists that reading (too soon to mark)
Screenshots: OUT_DIR/fate-*.png. Prints PASS or FAIL with the reasons.
"""
import sys
import time

from playwright.sync_api import sync_playwright

from scripts.cat_check import BASE, LANG, OUT, api, boot, check, fails, fake_tg, init_data, launch, phone


def shot(pg, name):
    pg.wait_for_timeout(900)
    pg.screenshot(path=f"{OUT}/fate-{name}.png")


def parch(pg):
    return pg.evaluate("(document.querySelector('.bf-parch.on') || {}).innerText || ''")


def enter(pg):
    pg.wait_for_selector("#chRoom.on .r2-sr button[data-id=fate]", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('.r2-sr button[data-id=fate]').click()")
    pg.wait_for_function("(() => { const h = document.getElementById('chFate2'); return h && !h.hidden && h.classList.contains('on'); })()", timeout=20000)
    pg.wait_for_selector(".bf-parch.on", timeout=10000)
    pg.wait_for_timeout(900)


def main():
    with sync_playwright() as p:
        browser = launch(p)
        print("demo")
        ctx, pg, errs = phone(p, browser)
        boot(pg, BASE + "/next?chosen")
        enter(pg)
        shot(pg, "demo-remember")
        check(pg.locator(".bf-parch.on .bf-a").count() == 3, f"remember view {parch(pg)!r}")
        pg.locator(".bf-parch.on .bf-a").first.click()
        pg.wait_for_selector(".bf-parch.on .bf-row", timeout=10000)
        shot(pg, "demo-book")
        check(pg.locator(".bf-parch.on .bf-row").count() == 3, f"book rows {parch(pg)!r}")
        pg.wait_for_timeout(600)
        pg.locator(".bf-parch.on .bf-row").nth(2).click()
        pg.wait_for_timeout(1200)
        shot(pg, "demo-page")
        check(not errs, f"demo: page errors {errs[:3]}")
        ctx.close()

        print("empty")
        ctx, pg, errs = phone(p, browser)
        boot(pg, BASE + "/next?chosen&fateempty")
        enter(pg)
        check(pg.locator(".bf-parch.on .bf-row").count() == 0 and len(parch(pg)) > 40, f"empty book {parch(pg)!r}")
        shot(pg, "empty")
        ctx.close()

        print("real")
        uid = 860000 + int(time.time()) % 100000
        api(uid, "Nino", "POST", "/api/auth/verify")
        api(uid, "Nino", "PATCH", "/api/user/profile", {"birth_date": "1994-05-02", "lang": LANG})
        check(api(uid, "Nino", "GET", "/api/fate")["items"] == [], "a new person's book is empty")
        api(uid, "Nino", "POST", "/api/tarot/draw", {"spread": "three", "question": "Real question?"})
        b = api(uid, "Nino", "GET", "/api/fate")
        check(len(b["items"]) == 1 and b["items"][0]["question"] == "Real question?" and not b["items"][0]["can_mark"], f"after a draw {b}")
        ctx, pg, errs = phone(p, browser, fake_tg(init_data(uid, "Nino"), uid, "Nino", None))
        boot(pg, BASE + "/next")
        enter(pg)
        check("Real question?" in parch(pg), f"real book {parch(pg)!r}")
        shot(pg, "real-book")
        check(not errs, f"real: page errors {errs[:3]}")
        ctx.close()
        browser.close()
    print("FAIL" if fails else "PASS", *fails, sep="\n  ")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

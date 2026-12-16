"""Medea's Academy: the /next station on a phone (Pixel 7), in the demo and against a local server.

    python -m scripts.academy_check http://127.0.0.1:8765 OUT_DIR [ka]

Server as for scripts.cat_check (BOT_TOKEN=123456:CANDLE-TEST, AI_PROVIDER=mock, BOT_ENABLED=false, a throwaway SQLite).
Parts:
  demo   tap the shelf books in the room: the shelf (level, six courses); the first lesson; a wrong answer, read again,
         the right one; the tarot course as the 22-card collection
  real   a signed-in user: the shelf, the first lesson (the Fool, from the knowledge base) and its question answered
         right through the page; the coins are the server's (+2), the level counts one lesson
Screenshots: OUT_DIR/academy-*.png. Prints PASS or FAIL with the reasons.
"""
import sys
import time

from playwright.sync_api import sync_playwright

from scripts.cat_check import BASE, LANG, OUT, api, boot, check, fails, fake_tg, init_data, launch, phone


def shot(pg, name):
    pg.wait_for_timeout(900)
    pg.screenshot(path=f"{OUT}/academy-{name}.png")


def parch(pg):
    return pg.evaluate("(document.querySelector('.ac-parch.on') || {}).innerText || ''")


def coins(uid):
    r = api(uid, "Nino", "GET", "/api/user/profile")
    return (r.get("user") or r).get("coins")


def enter(pg):
    pg.wait_for_selector("#chRoom.on .r2-sr button[data-id=academy]", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('.r2-sr button[data-id=academy]').click()")
    pg.wait_for_function("(() => { const h = document.getElementById('chAcademy2'); return h && !h.hidden && h.classList.contains('on'); })()", timeout=20000)
    pg.wait_for_selector(".ac-parch.on .ac-course", timeout=10000)
    pg.wait_for_timeout(900)


def main():
    with sync_playwright() as p:
        browser = launch(p)
        print("demo")
        ctx, pg, errs = phone(p, browser)
        boot(pg, BASE + "/next?chosen")
        enter(pg)
        shot(pg, "demo-shelf")
        check(pg.locator(".ac-parch.on .ac-course").count() == 6, f"six courses {parch(pg)!r}")
        pg.locator(".ac-parch.on .ac-next").click()
        pg.wait_for_selector(".ac-parch.on .ac-check", timeout=10000)
        shot(pg, "demo-lesson")
        check(pg.locator(".ac-parch.on .ac-part").count() >= 2, f"lesson {parch(pg)!r}")
        pg.locator(".ac-parch.on .ac-check").click()
        pg.wait_for_selector(".ac-parch.on .ac-opt", timeout=10000)
        pg.locator(".ac-parch.on .ac-opt").nth(2).click()          # the demo's right answer is the first
        pg.wait_for_selector(".ac-parch.on .ac-opt.no", timeout=5000)
        pg.wait_for_selector(".ac-parch.on .ac-line", timeout=8000)
        shot(pg, "demo-wrong")
        pg.locator(".ac-parch.on .c2-go").click()
        pg.wait_for_selector(".ac-parch.on .ac-check", timeout=10000)
        pg.locator(".ac-parch.on .ac-check").click()
        pg.wait_for_selector(".ac-parch.on .ac-opt", timeout=10000)
        pg.locator(".ac-parch.on .ac-opt").first.click()
        pg.wait_for_selector(".ac-parch.on .ac-coins", timeout=8000)
        shot(pg, "demo-passed")
        check("+2" in parch(pg), f"passed {parch(pg)!r}")
        pg.locator(".ac-parch.on .c2-back").click()                # to the shelf
        pg.wait_for_selector(".ac-parch.on .ac-course", timeout=8000)
        pg.locator(".ac-parch.on .ac-course").first.click()       # the tarot course: the collection
        pg.wait_for_selector(".ac-parch.on .ac-card", timeout=8000)
        shot(pg, "demo-collection")
        check(pg.locator(".ac-parch.on .ac-card").count() == 22 and pg.locator(".ac-parch.on .ac-card.done").count() == 1, "22 cards, one learned")
        check(pg.locator(".ac-parch.on .ac-drawn").count() == 1, "the drawn card carries its count")
        check(not errs, f"demo: page errors {errs[:3]}")
        ctx.close()

        print("real")
        from app.api import academy
        uid = 870000 + int(time.time()) % 100000
        api(uid, "Nino", "POST", "/api/auth/verify")
        api(uid, "Nino", "PATCH", "/api/user/profile", {"birth_date": "1994-05-02", "lang": LANG})
        o = api(uid, "Nino", "GET", "/api/academy")
        check(o["level"]["done"] == 0 and o["next"] == "tarot.fool", f"a new person's shelf {o}")
        coins0 = coins(uid)
        ctx, pg, errs = phone(p, browser, fake_tg(init_data(uid, "Nino"), uid, "Nino", None))
        boot(pg, BASE + "/next")
        enter(pg)
        shot(pg, "real-shelf")
        pg.locator(".ac-parch.on .ac-next").click()
        pg.wait_for_selector(".ac-parch.on .ac-check", timeout=10000)
        shot(pg, "real-lesson")
        check(academy.title("tarot", "fool", LANG) in parch(pg), f"the Fool's lesson {parch(pg)[:200]!r}")
        pg.locator(".ac-parch.on .ac-check").click()
        pg.wait_for_selector(".ac-parch.on .ac-opt", timeout=10000)
        right = academy.quiz(uid, "tarot", "fool", LANG)[1]
        pg.locator(".ac-parch.on .ac-opt").nth(right).click()
        pg.wait_for_selector(".ac-parch.on .ac-coins", timeout=8000)
        shot(pg, "real-passed")
        o = api(uid, "Nino", "GET", "/api/academy")
        coins1 = coins(uid)
        check(o["level"]["done"] == 1 and o["today"]["paid"] == 1 and coins1 == coins0 + 2, f"after the pass {o} {coins0}->{coins1}")
        check(not errs, f"real: page errors {errs[:3]}")
        ctx.close()
        browser.close()
    print("FAIL" if fails else "PASS", *fails, sep="\n  ")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

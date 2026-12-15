"""The rug: the /next breathing practice on a phone (Pixel 7), in the demo and against a local server.

    python -m scripts.meditation_check http://127.0.0.1:8765 OUT_DIR [ka]

Server as for scripts.cat_check (BOT_TOKEN=123456:CANDLE-TEST, AI_PROVIDER=mock, BOT_ENABLED=false, a throwaway SQLite).
Parts:
  demo   tap the rug in the room: the choice; one minute of breathing (the ring grows and shrinks, the words change);
         "stop" returns to the choice; the done view after a whole minute
  real   a signed-in user: a whole minute through the page is counted by the server (today 1, days 1), no coins
Takes about three minutes. Screenshots: OUT_DIR/meditation-*.png. Prints PASS or FAIL with the reasons.
"""
import sys
import time

from playwright.sync_api import sync_playwright

from scripts.cat_check import BASE, LANG, OUT, api, boot, check, fails, fake_tg, init_data, launch, phone


def shot(pg, name):
    pg.wait_for_timeout(700)
    pg.screenshot(path=f"{OUT}/meditation-{name}.png")


def parch(pg):
    return pg.evaluate("(document.querySelector('.md-parch.on') || {}).innerText || ''")


def enter(pg):
    pg.wait_for_selector("#chRoom.on .r2-sr button[data-id=meditation]", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('.r2-sr button[data-id=meditation]').click()")
    pg.wait_for_function("(() => { const h = document.getElementById('chMeditation2'); return h && !h.hidden && h.classList.contains('on'); })()", timeout=20000)
    pg.wait_for_selector(".md-parch.on .md-btns", timeout=10000)
    pg.wait_for_timeout(900)


def breathe_a_minute(pg, name):
    pg.locator(".md-parch.on .md-btns .c2-go").first.click()
    pg.wait_for_selector(".md-breathe.on", state="attached", timeout=5000)
    words, scales = set(), set()
    for i in range(26):                                  # about 65 s: the settling moment + one minute
        pg.wait_for_timeout(2500)
        words.add(pg.inner_text(".md-word"))
        scales.add(pg.evaluate("getComputedStyle(document.querySelector('.md-ring')).transform"))
        if i == 3:
            shot(pg, name)
        if pg.locator(".md-parch.on .c2-go").count():
            break
    pg.wait_for_selector(".md-parch.on .c2-go", timeout=15000)
    return words, scales


def coins(uid):
    r = api(uid, "Nino", "GET", "/api/user/profile")
    return (r.get("user") or r).get("coins")


def main():
    with sync_playwright() as p:
        browser = launch(p)
        print("demo")
        ctx, pg, errs = phone(p, browser)
        boot(pg, BASE + "/next?chosen")
        enter(pg)
        shot(pg, "demo-choose")
        check(pg.locator(".md-parch.on .md-btns .c2-go").count() == 2, f"choice {parch(pg)!r}")
        pg.locator(".md-parch.on .md-btns .c2-go").first.click()
        pg.wait_for_timeout(4000)
        pg.locator(".md-stop").click()                     # stop: back to the choice, nothing lost
        pg.wait_for_selector(".md-parch.on .md-btns", timeout=5000)
        check(not pg.locator(".md-breathe.on").count(), "stop hides the ring")
        words, scales = breathe_a_minute(pg, "demo-breathe")
        check(len(words) >= 3 and len(scales) >= 4, f"the breath moves: {words} {len(scales)}")
        shot(pg, "demo-done")
        check(not errs, f"demo: page errors {errs[:3]}")
        ctx.close()

        print("real")
        uid = 880000 + int(time.time()) % 100000
        api(uid, "Nino", "POST", "/api/auth/verify")
        api(uid, "Nino", "PATCH", "/api/user/profile", {"birth_date": "1994-05-02", "lang": LANG})
        c0 = coins(uid)
        ctx, pg, errs = phone(p, browser, fake_tg(init_data(uid, "Nino"), uid, "Nino", None))
        boot(pg, BASE + "/next")
        enter(pg)
        breathe_a_minute(pg, "real-breathe")
        shot(pg, "real-done")
        s = api(uid, "Nino", "GET", "/api/meditation")
        check(s["today"] == 1 and s["days"] == 1 and coins(uid) == c0, f"counted, no coins {s}")
        check(not errs, f"real: page errors {errs[:3]}")
        ctx.close()
        browser.close()
    print("FAIL" if fails else "PASS", *fails, sep="\n  ")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

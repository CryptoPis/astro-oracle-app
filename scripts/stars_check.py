"""The coin-pack buttons (dev tool, the demo build). With the demo opened with `&stars` (the server's STARS_ENABLED=true) the
"not enough coins" parchment shows four pack buttons and a tap buys one; without it nothing can be pressed ("coming soon").
Medea's Circle is never for sale either way.

    python -m scripts.build_frontend
    python -m scripts.stars_check            # exit code 1 on a failure
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.pwrun import guard
from scripts.devserver import serve
from scripts.room_flows import back, tap
from scripts.room2_stations import center, wait_state

VP = {"width": 360, "height": 780}


def parchment(browser, base, stars: bool):
    ctx = browser.new_context(viewport=VP, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try { localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); localStorage.setItem('astro.lang', 'en'); } catch (e) {}")
    page = ctx.new_page(); errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}&coins=0" + ("&stars=1" if stars else ""))
    page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && document.getElementById('langPick').hidden", timeout=40000)
    page.evaluate("window.__chamber.open('dream')")
    wait_state(page, "dream", "tell", 30000)
    page.wait_for_function("(() => { const t = document.querySelector('#chDream2 .x2-price'); return t && !t.hidden; })()", timeout=8000)
    x, y = center(page, "#chDream2 .x2-price"); tap(page, x, y)
    page.wait_for_selector("#chDream2 .x2-need.on", timeout=5000)
    page.wait_for_timeout(900)
    return ctx, page, errors


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1&tier=lite"
    fails = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        count = "(() => { const s = document.querySelector('#chDream2 .x2-need'); return { buy: s.querySelectorAll('button.x2-buy').length, packs: s.querySelectorAll('.x2-pack').length, soon: s.querySelectorAll('.x2-soon').length }; })()"

        ctx, page, errors = parchment(browser, base, stars=False)
        off = page.evaluate(count)
        print("flag off:", off)
        if off != {"buy": 0, "packs": 4, "soon": 2}:   # four packs and the Circle, both marked "coming soon"
            fails.append(f"flag off: {off}")
        ctx.close()

        ctx, page, errors = parchment(browser, base, stars=True)
        on = page.evaluate(count)
        print("flag on:", on)
        if on["buy"] != 4 or on["soon"] != 1:   # four real buttons; only the Circle stays "coming soon"
            fails.append(f"flag on: {on}")
        labels = page.evaluate("[...document.querySelectorAll('#chDream2 button.x2-buy')].map((b) => b.getAttribute('aria-label'))")
        if not all("coins for" in (l or "") for l in labels):
            fails.append(f"pack labels: {labels}")
        h = page.evaluate("Math.min(...[...document.querySelectorAll('#chDream2 button.x2-buy')].map((b) => b.getBoundingClientRect().height))")
        if h < 34:
            fails.append(f"pack buttons are {h:.0f}px tall")
        before = page.evaluate("window.__chamber && document.getElementById('chCoinVal').textContent.trim()")
        page.locator("#chDream2 button.x2-buy").nth(1).click()   # 150 stars -> 330 coins
        page.wait_for_function("document.getElementById('chCoinVal').textContent.trim() === '330'", timeout=12000)
        print(f"bought a pack: {before} -> 330 coins")
        if errors:
            fails.append(f"page errors: {errors[:2]}")
        ctx.close()
        browser.close()
    httpd.shutdown()
    print("stars check:", "FAIL " + "; ".join(fails) if fails else "ok")
    return 1 if fails else 0


if __name__ == "__main__":
    guard(main)

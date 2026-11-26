"""Offline / error states (dev tool, the demo build): with the network down every station answers in Medea's voice, throws no
uncaught error or unhandled rejection, and always leaves a way back to the room.

    python -m scripts.build_frontend
    python -m scripts.offline_check            # exit code 1 if something fails

The demo build can make its API fail on demand (`window.__astro.offline(true)`): the same ApiError("network") the real
fetch raises. Stations that read when they open (moon, numerology, chart, horoscope) are opened offline; the ones that
wait for an action (the astrologer's question, the dream's seal, a photo) get it offline.
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.pwrun import guard
from scripts.devserver import serve
from scripts.room_flows import back
from scripts.room2_stations import S, center, give_photo, hold, live_selfie, wait_state

VP = {"width": 360, "height": 780}
WATCH = ("window.__bad = []; addEventListener('error', (e) => window.__bad.push('error: ' + e.message));"
         "addEventListener('unhandledrejection', (e) => window.__bad.push('rejection: ' + (e.reason && (e.reason.message || e.reason.code || e.reason))));")


def to_room(page):
    for _ in range(5):
        if page.evaluate("window.__chamber.state.room && !window.__chamber.state.scene && !window.__chamber.state.sphere && !window.__chamber.state.tarot"):
            return True
        back(page)
        page.wait_for_timeout(900)
    return False


def says(page, sid):
    return page.evaluate("(sid) => { const h = document.querySelector('.x2-' + sid); return h ? (h.querySelector('.t2-say') || {}).innerText || '' : ''; }", sid)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1&tier=lite"
    fails: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = browser.new_context(viewport=VP, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script("try { localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); localStorage.setItem('astro.lang', 'en'); } catch (e) {}" + WATCH)
        page = ctx.new_page()
        page.goto(base)
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && document.getElementById('langPick').hidden", timeout=40000)
        page.wait_for_timeout(1500)

        def check(name, ok, why=""):
            print(f"{name}: {'ok' if ok else 'FAIL ' + why}", flush=True)
            if not ok:
                fails.append(f"{name}: {why}")

        for sid, mode in (("moon", "open"), ("num", "open"), ("chart", "open"), ("horo", "open"), ("advisor", "ask"), ("dream", "seal"), ("aura", "photo")):
            page.evaluate("window.__astro.offline(true)")
            try:
                page.evaluate(f"window.__chamber.open('{sid}')")
                if mode == "open":
                    page.wait_for_timeout(5000)
                elif mode == "ask":
                    wait_state(page, sid, ["ask", "limit"], 30000)
                    page.click(".a2-q"); page.keyboard.type("Will it work out?", delay=10); page.keyboard.press("Enter")
                    page.wait_for_timeout(4500)
                elif mode == "seal":
                    wait_state(page, sid, "tell", 30000)
                    page.click(".d2-q"); page.keyboard.type("I walked through a silver forest at night.", delay=5)
                    wait_state(page, sid, "give", 4000)
                    page.evaluate("document.activeElement.blur()")
                    sp = page.evaluate(f"{S(sid)}.seal")
                    page.evaluate(f"window.__fired = false; setInterval(() => {{ if ({S(sid)}.state !== 'give') window.__fired = true; }}, 4)")   # offline, the mist is over in a blink
                    hold(page, sp["x"], sp["y"], "window.__fired || !!document.querySelector('.x2-dream .x2-retry.on')", timeout=12000)
                    page.wait_for_timeout(4000)
                else:
                    wait_state(page, sid, "face", 30000)
                    page.wait_for_timeout(800)
                    live_selfie(page, sid) if sid == "aura" else give_photo(page, sid)
                    page.wait_for_timeout(5000)
                line = says(page, sid)
                check(f"{sid} offline: says something calm", bool(line.strip()), "Medea said nothing")
            except Exception as e:   # noqa: BLE001 - a stall is a failure of the station, reported and moved past
                check(f"{sid} offline", False, str(e).splitlines()[0])
            page.evaluate("window.__astro.offline(false)")
            check(f"{sid} offline: a way back to the room", to_room(page), "Back did not return to the room")
            bad = page.evaluate("window.__bad.splice(0)")
            check(f"{sid} offline: no uncaught error or rejection", not bad, str(bad[:2]))
        ctx.close()
        browser.close()
    httpd.shutdown()
    print("offline check:", "FAIL" if fails else "ok", len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    guard(main)

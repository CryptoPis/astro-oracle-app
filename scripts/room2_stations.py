"""Room v2: Medea's other stations (station2.js), recorded and checked (dev tool, demo build, Georgian UI).

    python -m scripts.build_frontend
    python -m scripts.room2_stations gift coffee      # room -> station + one whole ritual, phone size, each recorded:
                                                      #   dist/motion/room2/room2-<station>.webm, shots/<station>-*.png,
                                                      #   room2-<station>-transition.json (every frame covered)
    python -m scripts.room2_stations --check          # the regression: 360x780 and 412x915, FULL and LITE, the room and
                                                      #   every station (tarot, sphere and these) in, one ritual, out;
                                                      #   no console errors, no uncovered frame; exit code 1 on a failure;
                                                      #   then the coin economy at 0 coins (economy_check)
    python -m scripts.room2_stations --check --economy   # the coin economy alone, the same phones and tiers

Real pointer taps and holds, so the rings fill as a finger fills them.
"""
import json
import shutil
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.room_flows import TX_WATCH, back, sphere_flow, tap, tarot_flow
from scripts.devserver import DIST, serve

ROOM2 = DIST / "motion" / "room2"
SHOTS = ROOM2 / "shots"
VP = {"width": 390, "height": 844}


def S(sid):
    return f"window.__chamber.scenes.{sid}"


def wait_state(page, sid, states, timeout=20000):
    states = [states] if isinstance(states, str) else states
    page.wait_for_function(f"{S(sid)} && {json.dumps(states)}.includes({S(sid)}.state)", timeout=timeout)


def center(page, sel):
    return page.evaluate(f"(() => {{ const r = document.querySelector({json.dumps(sel)}).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()")


def hold(page, x, y, until, timeout=8000, shot=None, mid=None):
    """A finger on (x, y) until `until` (a JS condition) is true, then lifted."""
    page.mouse.move(x, y); page.mouse.down()
    if mid:
        page.wait_for_timeout(mid); shot and shot("holding")
    page.wait_for_function(until, timeout=timeout)
    page.wait_for_timeout(300)
    if shot:
        shot("full")
    page.mouse.up()


# ───────────── the rituals (one each) ─────────────
def gift_flow(page, sid, shot, hint):
    wait_state(page, sid, ["closed", "tired"])
    if page.evaluate(f"{S(sid)}.state") == "tired":
        page.wait_for_timeout(2500); shot("tired"); return
    hint and hint("hold")
    shot("closed")
    r = page.evaluate(f"{S(sid)}.ring")
    hold(page, r["x"], r["y"], "document.querySelector('.g2-ring').classList.contains('full')", shot=shot, mid=800)
    page.wait_for_timeout(500); shot("burst")
    wait_state(page, sid, "reward", 10000)
    page.wait_for_timeout(1600); shot("reward")
    page.wait_for_timeout(1500)


def photo_file(sid):
    """A JPEG to hand the gallery input (the demo's reading does not look at it): the station's own poster."""
    from PIL import Image
    out = ROOM2 / f"_{sid}.jpg"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.open(DIST.parent / "static" / "chamber" / "room2" / sid / "plate.webp").convert("RGB").save(out, "JPEG", quality=80)
    return str(out)


def live_selfie(page, sid):
    """The aura selfie is the live camera only, checked by a head turn: Chrome's fake camera and a fake detector (the demo build's
    test hook, scripts/aura_check.py) whose face turns left, then right. Returns when the camera has closed with the frame."""
    from scripts.aura_check import FAKE, TURN
    page.evaluate("(() => {" + (FAKE % "{}") + f"; window.__astroLiveFake.sched = {TURN}; }})()")
    page.locator(f"#{watch_id(sid)} .x2-photo .x2-pick").first.click()
    page.wait_for_selector("#cam.on.auto", timeout=8000)
    page.wait_for_function("!document.querySelector('#cam.on')", timeout=20000)


def give_photo(page, sid):
    page.set_input_files(f"#{watch_id(sid)} .x2-photo input[type=file]:not([capture])", photo_file(sid))


def coffee_flow(page, sid, shot, hint):
    wait_state(page, sid, "photo")
    page.wait_for_timeout(900)
    hint and hint("photo")
    shot("photo")
    give_photo(page, sid)
    wait_state(page, sid, "grounds", 5000)
    page.wait_for_timeout(1500); shot("grounds")
    wait_state(page, sid, "symbols", 12000)
    page.wait_for_timeout(3000); shot("symbols")
    wait_state(page, sid, "reading", 12000)
    page.wait_for_timeout(1800); shot("reading")
    back(page)                                  # Back: the scroll first; the sketches stay on the saucer
    wait_state(page, sid, "done", 5000)
    page.wait_for_timeout(1200); shot("done")


def advisor_flow(page, sid, shot, hint, question="სიყვარული მელოდება ამ თვეში?"):
    wait_state(page, sid, ["ask", "limit"])
    if page.evaluate(f"{S(sid)}.state") == "limit":
        page.wait_for_timeout(2500); shot("limit"); return
    page.wait_for_timeout(900)
    hint and hint("ask")
    shot("ask")
    page.click(".a2-q"); page.keyboard.type(question, delay=35)
    page.wait_for_timeout(400); shot("written")
    page.keyboard.press("Enter")
    wait_state(page, sid, "wait", 5000)
    page.wait_for_timeout(700); shot("wait")
    wait_state(page, sid, "answer", 12000)
    page.wait_for_timeout(2600); shot("answer")
    page.click(".a2-chip")                       # a follow-up: the first exchange fades upward
    wait_state(page, sid, "answer", 12000)
    page.wait_for_function(f"{S(sid)}.state === 'answer' && document.querySelectorAll('.a2-ex').length >= 2", timeout=12000)
    page.wait_for_timeout(2600); shot("thread")


def dream_flow(page, sid, shot, hint, text="ღამით ძველ სახლში ვიყავი, კიბეზე ავდიოდი და ფანჯრიდან თეთრი ბუ შემომხედავდა."):
    wait_state(page, sid, "tell")
    page.wait_for_timeout(900)
    hint and hint("tell")
    shot("tell")
    page.click(".d2-q"); page.keyboard.type(text, delay=12)
    wait_state(page, sid, "give", 4000)
    page.evaluate("document.activeElement.blur()")
    hint and hint("give")
    shot("written")
    s = page.evaluate(f"{S(sid)}.seal")
    hold(page, s["x"], s["y"], f"{S(sid)}.state === 'mist'", shot=shot, mid=700)
    page.wait_for_timeout(1300); shot("mist")
    wait_state(page, sid, "meaning", 12000)
    page.wait_for_timeout(1800); shot("meaning")
    back(page)                                   # the scroll closes: the ribbon waits
    wait_state(page, sid, "done", 5000)
    x, y = center(page, ".d2-ribbon"); tap(page, x, y)   # it sways (never "stable" for a click)
    wait_state(page, sid, "journal", 5000)
    page.wait_for_timeout(1500); shot("journal")
    back(page)                                   # Back closes the journal first
    page.wait_for_timeout(800)


def moon_flow(page, sid, shot, hint):
    wait_state(page, sid, "moon")
    hint and hint("moon")
    shot("moon")
    x, y = center(page, ".m2-disc"); tap(page, x, y)
    wait_state(page, sid, "phase", 8000)
    page.wait_for_timeout(1500); shot("phase")
    wait_state(page, sid, "ritual", 8000)
    page.wait_for_timeout(1800); shot("ritual")
    back(page)                                   # the scroll closes
    wait_state(page, sid, "done", 5000)
    x, y = page.evaluate("""(() => { const lv = window.__chamber.scenes.moon.living, h = lv.json.hotspots.find((h) => h.id === 'cat');
      const p = lv.toScreen(h.x + h.w / 2, h.y + h.h / 2); return [p.x, p.y]; })()""")
    tap(page, x, y)                              # the cat: a purr and a small thing about tonight's moon
    page.wait_for_timeout(2600); shot("cat")



def aura_flow(page, sid, shot, hint):
    wait_state(page, sid, "face")
    page.wait_for_timeout(900)
    hint and hint("face")
    shot("face")
    live_selfie(page, sid)
    wait_state(page, sid, "colours", 5000)
    page.wait_for_timeout(1500); shot("colours")
    wait_state(page, sid, "bands", 12000)
    page.wait_for_timeout(2400); shot("bands")
    wait_state(page, sid, "reading", 12000)
    page.wait_for_timeout(1800); shot("reading")
    back(page)                                   # the scroll closes: your colours stay in the glass
    wait_state(page, sid, "done", 5000)
    page.wait_for_timeout(1500); shot("done")



def horo_flow(page, sid, shot, hint):
    wait_state(page, sid, "period")
    hint and hint("period")
    shot("period")
    x, y = center(page, ".h2-star[data-p='week']"); tap(page, x, y)
    wait_state(page, sid, "reading", 12000)
    page.wait_for_timeout(2000); shot("reading")
    page.evaluate("document.querySelector('#chHoro2 .x2-scroll').scrollTop = 520"); page.wait_for_timeout(500); shot("why")
    back(page)                                   # the scroll closes: the ring again
    wait_state(page, sid, "period", 5000)
    x, y = center(page, ".h2-medal[data-sign='Libra']"); tap(page, x, y)   # another sign on the ring
    page.wait_for_timeout(1600); shot("libra")


def num_flow(page, sid, shot, hint):
    wait_state(page, sid, "touch")
    hint and hint("touch")
    shot("touch")
    x, y = center(page, ".n2-disc"); tap(page, x, y)
    page.wait_for_timeout(900); shot("spin")                # the rings spin: golden orbit trails
    wait_state(page, sid, "date", 8000)
    page.wait_for_timeout(1200); shot("date")
    page.wait_for_timeout(1300); shot("rise")                # the digits rising into the heart
    wait_state(page, sid, "number", 8000)
    page.wait_for_timeout(700); shot("number")
    page.wait_for_timeout(1900); shot("year")
    wait_state(page, sid, "meaning", 9000)
    page.wait_for_timeout(1800); shot("meaning")
    back(page)                                   # the scroll closes: the numbers stay in the sphere
    wait_state(page, sid, "done", 5000)
    page.wait_for_timeout(800); shot("done")


def chart_flow(page, sid, shot, hint):
    wait_state(page, sid, "touch")
    hint and hint("touch")
    shot("touch")
    x, y = center(page, ".k2-disc"); tap(page, x, y)
    wait_state(page, sid, "chart", 9000)
    page.wait_for_timeout(1400); shot("draw")                # the wheel draws itself in gold ink
    wait_state(page, sid, "planets", 12000)
    page.wait_for_timeout(1000); shot("planets")
    x, y = center(page, "#chChart2 .k2-pl[data-id='moon']"); tap(page, x, y)
    page.wait_for_timeout(700); shot("note")                 # the planet's inked note
    x, y = center(page, "#chChart2 .k2-switch button[data-k='D9']"); tap(page, x, y)
    page.wait_for_timeout(1700); shot("d9")
    x, y = center(page, "#chChart2 .k2-strip .t2-link"); tap(page, x, y)
    wait_state(page, sid, "reading", 5000)
    page.wait_for_timeout(1800); shot("reading")
    back(page)                                   # the scroll closes: the chart stays
    wait_state(page, sid, "done", 5000)
    page.wait_for_timeout(800); shot("done")


FLOWS = {"gift": gift_flow, "coffee": coffee_flow, "advisor": advisor_flow, "dream": dream_flow, "moon": moon_flow, "aura": aura_flow, "horo": horo_flow,
         "num": num_flow, "chart": chart_flow}


def watch_id(sid):
    return "ch" + sid[0].upper() + sid[1:] + "2"


def station_scene(page, sid, shot=None, hint_shots=True, record_tx=True):
    """The room idle (the station made as a finger on its object makes it), a real tap on its object, the walk in (each frame covered by
    the room or the station), the ritual, Back into the room. Returns the uncovered frames."""
    shot = shot or (lambda name: None)
    page.wait_for_function("window.__chamber.roomView && window.__chamber.state.room", timeout=20000)
    # made on demand, as a finger on the object does (onWarm): only the likely stations are made while the room idles
    page.evaluate(f"window.__chamber.stationScene({json.dumps(sid)})")
    page.wait_for_function(f"{S(sid)} && {S(sid)}.living.json", timeout=30000)
    page.wait_for_timeout(1200)
    x, y = page.evaluate(f"""(() => {{ const r = window.__chamber.roomView.living, J = r.json, h = J.hotspots.find((h) => h.station === {json.dumps(sid)});
      const p = r.toScreen(h.x + h.w / 2, h.y + h.h / 2); return [p.x, p.y]; }})()""")
    if record_tx:
        page.evaluate(TX_WATCH.replace("'chTarot'", f"'{watch_id(sid)}'"))
    tap(page, x, y)
    page.wait_for_timeout(700); shot("dolly")
    page.wait_for_timeout(2200)
    bad = []
    if record_tx:
        tx = page.evaluate("window.__tx")
        bad = [f for f in tx if f["room"] < .999 and f["tarot"] < .999]
        posters = sorted({f["poster"] for f in tx if f["tarot"] > 0})
        out = ROOM2 / f"room2-{sid}-transition.json"; out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"frames": len(tx), "uncovered": bad, "posters": posters, "log": tx}, indent=1), encoding="utf-8")
        print(f"{sid} transition: {len(tx)} frames, uncovered {len(bad)}, posters {posters}")
    sel = f"#{watch_id(sid)}"

    def hint(name):   # the ghost hand, mid-gesture
        if not hint_shots:
            return
        page.wait_for_selector(f"{sel} .t2-hint.on", timeout=9000)
        page.wait_for_function(f"+getComputedStyle(document.querySelector('{sel} .t2-hand')).opacity > .95", timeout=9000, polling="raf")
        page.wait_for_timeout(250); shot("hint-" + name)
    FLOWS[sid](page, sid, shot, hint)
    back(page); page.wait_for_timeout(600)
    if page.evaluate("!!window.__chamber.state.scene"):
        back(page)
    page.wait_for_timeout(1500); shot("back-in-room")
    page.wait_for_function("window.__chamber.state.room && !window.__chamber.state.scene", timeout=8000)
    return bad


def context(browser, vp=VP, video_dir=None):
    kw = {"viewport": vp, "is_mobile": True, "has_touch": True, "device_scale_factor": 2}
    if video_dir:
        kw.update(record_video_dir=str(video_dir), record_video_size=vp)
    ctx = browser.new_context(**kw)
    ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
    return ctx


def record(browser, base, sids):
    tmp = ROOM2 / "_raw"; SHOTS.mkdir(parents=True, exist_ok=True)
    for sid in sids:
        ctx = context(browser, video_dir=tmp)
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.goto(f"{base}&tier=full")
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
        n = [0]

        def shot(name, sid=sid, n=n, page=page):
            n[0] += 1; page.screenshot(path=str(SHOTS / f"{sid}-{n[0]:02d}-{name}.png"))
        for old in SHOTS.glob(f"{sid}-*.png"):
            old.unlink()
        station_scene(page, sid, shot)
        video = page.video.path()
        ctx.close()
        dest = ROOM2 / f"room2-{sid}.webm"
        shutil.move(video, dest)
        print(f"{dest.relative_to(DIST.parent)}: {dest.stat().st_size // 1024} KB; console errors: {errors or 'none'}")
    shutil.rmtree(tmp, ignore_errors=True)


# ───────────── the regression: every station, two phones, both tiers ─────────────
PHONES = ({"width": 360, "height": 780}, {"width": 412, "height": 915}, {"width": 358, "height": 800})   # the last: Chrome on Android with its toolbar
if "--phone" in sys.argv:   # --phone 358x800: only that one (the full regression takes about 25 minutes)
    _w, _h = sys.argv[sys.argv.index("--phone") + 1].split("x")
    PHONES = tuple(p for p in PHONES if (p["width"], p["height"]) == (int(_w), int(_h)))


def tour_walk(page):
    """The first visit: the finger guide (tour.js) starts with a bubble; any tap ends it at once (its own checks: finger_check)."""
    tr = "window.__chamber.roomView.tour"
    page.wait_for_function(f"window.__chamber.roomView && {tr} && {tr}.mode === 'tour'", timeout=20000)
    page.wait_for_selector(".tr-say.on", timeout=8000)
    page.wait_for_timeout(900)
    page.evaluate(f"{tr}.next()")   # what a tap on the veil does, without opening a station under it
    page.wait_for_function(f"{tr}.mode === 'idle'", timeout=8000)


def from_room(page, sid):
    """Medea's first two scenes from the room (their own modules): a tap on the object, the ritual, Back to the room."""
    page.wait_for_function("window.__chamber.state.room && !window.__chamber.state.scene", timeout=10000)
    page.evaluate(f"window.__chamber.roomView.tap('{sid}')")
    if sid == "tarot":
        tarot_flow(page, three=False, opened=True)
    else:
        sphere_flow(page, opened=True)
    for _ in range(3):
        if page.evaluate("window.__chamber.state.room"):
            break
        back(page); page.wait_for_timeout(1500)
    page.wait_for_function("window.__chamber.state.room && !window.__chamber.state.tarot && !window.__chamber.state.sphere", timeout=8000)


# ───────────── the coin economy: the price at a ritual's start and Medea's "not enough coins" parchment ─────────────
def on_screen(page, sel):
    """'' if the element is shown inside the screen's width (and starts inside its height) and the page never scrolls
    sideways; else what is wrong."""
    return page.evaluate(f"""(() => {{ const n = document.querySelector({json.dumps(sel)}); if (!n) return 'missing';
      const r = n.getBoundingClientRect(), W = innerWidth, H = innerHeight;
      if (r.width < 1 || r.height < 1 || getComputedStyle(n).visibility === 'hidden') return 'not shown';
      if (r.left < -1 || r.right > W + 1) return `off the sides (${{Math.round(r.left)}}..${{Math.round(r.right)}} of ${{W}})`;
      if (r.top < -1 || r.top > H) return `off the screen (top ${{Math.round(r.top)}} of ${{H}})`;
      if (document.documentElement.scrollWidth > W + 1) return 'the page scrolls sideways';
      return ''; }})()""")


def economy_check(browser, base, vp, tier, shots=False):
    """At 0 coins: the crystal ball says "free today" (the day's first question); the dream book shows its price (a small
    gold coin and 20, dimmed: short); a tap on it opens her parchment (what is missing, the free ways, the packs and
    Medea's Circle "coming soon", nothing to buy); Back closes it; then a written dream and a held seal reach the
    server, whose 402 opens the parchment again and nothing is spent. Everything on the screen, no console error."""
    tag, fails = f"{vp['width']}x{vp['height']} {tier}", []
    ctx = context(browser, vp); page = ctx.new_page(); errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    shot = (lambda n: page.screenshot(path=str(SHOTS / f"economy-{vp['width']}-{tier}-{n}.png"))) if shots else (lambda n: None)
    bad = lambda what, why: fails.append(f"{tag}: economy: {what}: {why}")
    try:
        page.goto(f"{base}&tier={tier}&coins=0")
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
        page.wait_for_timeout(1500)
        # the crystal ball: the day's first question is free
        page.evaluate("window.__chamber.open('sphere')")
        page.wait_for_function("(() => { const t = document.querySelector('#chSphere .x2-price'); return t && !t.hidden && t.textContent; })()", timeout=30000)
        if not page.evaluate("document.querySelector('#chSphere .x2-price').classList.contains('free')"):
            bad("the ball", "not 'free today' at 0 coins")
        if why := on_screen(page, "#chSphere .x2-price"):
            bad("the ball's badge", why)
        shot("sphere-free")
        for _ in range(3):
            if page.evaluate("window.__chamber.state.room || !window.__chamber.state.sphere"):
                break
            back(page); page.wait_for_timeout(900)
        # the dream book: 20 coins, dimmed (short)
        page.evaluate("window.__chamber.open('dream')")
        wait_state(page, "dream", "tell", 30000)
        page.wait_for_function("(() => { const t = document.querySelector('#chDream2 .x2-price'); return t && !t.hidden; })()", timeout=8000)
        b = page.evaluate("(() => { const t = document.querySelector('#chDream2 .x2-price'); return { text: t.textContent.trim(), short: t.classList.contains('short'), coin: !!t.querySelector('svg') }; })()")
        if b != {"text": "20", "short": True, "coin": True}:
            bad("the dream's badge", b)
        if why := on_screen(page, "#chDream2 .x2-price"):
            bad("the dream's badge", why)
        overlap = page.evaluate("""(() => { const a = document.querySelector('#chDream2 .x2-price').getBoundingClientRect();
          return [...document.querySelectorAll('#chDream2 .t2-back, #chDream2 .t2-moons')].some((n) => { const b = n.getBoundingClientRect();
            return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom; }); })()""")
        if overlap:
            bad("the dream's badge", "over the back arrow or the moons")
        shot("dream-badge")
        # a tap on the dimmed price: her parchment
        x, y = center(page, "#chDream2 .x2-price"); tap(page, x, y)
        page.wait_for_selector("#chDream2 .x2-need.on", timeout=5000)
        page.wait_for_timeout(700)
        n = page.evaluate("""(() => { const s = document.querySelector('#chDream2 .x2-need');
          return { text: s.innerText, packs: s.querySelectorAll('.x2-pack').length, soon: s.querySelectorAll('.x2-soon').length,
                   ways: s.querySelectorAll('.x2-way').length, buy: s.querySelectorAll('.x2-packs button, .x2-circle button').length }; })()""")
        if not ("20" in n["text"] and n["packs"] == 4 and n["soon"] == 2 and n["ways"] >= 4 and n["buy"] == 0):
            bad("the parchment", {k: v for k, v in n.items() if k != "text"})
        if why := on_screen(page, "#chDream2 .x2-need-ink"):
            bad("the parchment", why)
        small = page.evaluate("[...document.querySelectorAll('#chDream2 .x2-way-btn')].filter((b) => b.getBoundingClientRect().height < 34).length")
        if small:
            bad("the parchment", f"{small} buttons under 34 px")
        shot("need-top")
        page.evaluate("document.querySelector('#chDream2 .x2-need .t2-link').scrollIntoView({ block: 'end' })")
        page.wait_for_timeout(300)
        if why := on_screen(page, "#chDream2 .x2-need .t2-link"):
            bad("the parchment's way back", why)
        shot("need-end")
        back(page)                                   # Back closes the parchment first, the ritual stays
        page.wait_for_function("!document.querySelector('#chDream2 .x2-need.on')", timeout=4000)
        if page.evaluate(f"{S('dream')}.state") != "tell":
            bad("Back", "left the ritual instead of closing the parchment")
        # the server's 402: a written dream, the seal held; the parchment again, nothing spent
        page.click(".d2-q"); page.keyboard.type("ღამით ძველ სახლში ვიყავი და კარი ღია იყო.", delay=8)
        wait_state(page, "dream", "give", 4000)
        page.evaluate("document.activeElement.blur()")
        sp = page.evaluate(f"{S('dream')}.seal")
        hold(page, sp["x"], sp["y"], "!!document.querySelector('#chDream2 .x2-need.on')", timeout=12000)
        if page.evaluate("(window.__chamber && document.getElementById('chCoinVal').textContent.trim())") not in ("0", ""):
            bad("402", "coins moved")
        shot("need-402")
        for _ in range(4):
            if page.evaluate("window.__chamber.state.room && !window.__chamber.state.scene"):
                break
            back(page); page.wait_for_timeout(900)
    except Exception as e:   # noqa: BLE001 - a stall fails the check, not the run
        bad("stalled", str(e).splitlines()[0])
    if errors:
        bad("console errors", errors[:4])
    ctx.close()
    print(f"{tag}: economy ok={not fails}", flush=True)
    return fails


# records whether the picker was ever shown (a returning person must never see it, not even for a frame)
LP_WATCH = ("window.__lpSeen = false; new MutationObserver((ms) => { for (const m of ms) if (m.target.id === 'langPick' && !m.target.hidden) "
            "window.__lpSeen = true; }).observe(document, { subtree: true, attributes: true, attributeFilter: ['hidden'] });")


def lang_pick(browser, base, vp, tier):
    """The first entry: a fresh phone sees the language picker (Telegram's guess, else English, highlighted; the question
    in English and the guess (every language while there are three or fewer); 48 px targets; Back does nothing) while the room's painting comes (the video on FULL only);
    a tap applies the language and opens the room, Medea's tour after it as before; the choice is stored and sent
    (nothing left pending). A second open never shows the picker, nor does a new phone whose account already chose."""
    tag, fails = f"{vp['width']}x{vp['height']} {tier} picker", []
    ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('astro.chIntro', '1'); } catch (e) {}" + LP_WATCH)
    page, errors, reqs = ctx.new_page(), [], []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("request", lambda r: reqs.append(r.url.split("?")[0]))

    def check(ok, what):
        if not ok:
            fails.append(f"{tag}: {what}")
    try:
        page.goto(f"{base}&tier={tier}")
        page.wait_for_selector("#langPick.on", timeout=30000)
        info = page.evaluate("""() => { const b = document.getElementById('langPick');
            return { pre: [...b.querySelectorAll('.lp-opt.pre')].map((x) => x.dataset.lang),
                     heads: [...b.querySelectorAll('.lp-head [lang]')].map((x) => x.lang + ':' + x.textContent),
                     opts: [...b.querySelectorAll('.lp-opt')].map((x) => x.dataset.lang),
                     h: Math.min(...[...b.querySelectorAll('.lp-opt')].map((x) => x.getBoundingClientRect().height)),
                     card: b.querySelector('.lp-card').getBoundingClientRect().toJSON(), stored: localStorage.getItem('astro.lang') }; }""")
        check(info["pre"] == ["en"], f"highlighted {info['pre']}, not English (no Telegram language)")
        # the question in every language while there are three or fewer; with more, English and the guess (here English alone)
        want = [x.split(":")[0] for x in info["heads"]] == (info["opts"] if len(info["opts"]) <= 3 else ["en"])
        check(want and all(len(x) > 4 for x in info["heads"]), f"the question's lines: {info['heads']} ({len(info['opts'])} languages)")
        check(info["h"] >= 48, f"a choice is {info['h']:.0f} px tall")
        check(info["card"]["left"] >= 16 and info["card"]["right"] <= vp["width"] - 16, "the panel touches the screen's edge")
        check(info["stored"] is None, "a language was stored before the tap")
        back(page); page.wait_for_timeout(300)
        check(page.evaluate("!document.getElementById('langPick').hidden && !!document.querySelector('#langPick.on')"), "Back closed the picker")
        page.wait_for_timeout(2500)   # the painting comes meanwhile
        SHOTS.mkdir(parents=True, exist_ok=True); page.screenshot(path=str(SHOTS / f"langpick-{vp['width']}-{tier}.png"))
        video = any("/room2/room3/room3." in u and u.endswith((".webm", ".mp4")) for u in reqs)
        check(any(u.endswith("/room2/room3/plate.webp") for u in reqs), "the poster was not loaded under the picker")
        check(video == (tier == "full"), f"the room's video {'was' if video else 'was not'} loaded under the picker ({tier})")
        check(page.evaluate("!window.__chamber"), "the room started before the tap")
        r = page.locator("#langPick .lp-opt[data-lang=ru]").bounding_box()
        tap(page, r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && document.getElementById('langPick').hidden", timeout=30000)
        st = page.evaluate("({ html: document.documentElement.lang, lang: localStorage.getItem('astro.lang'), pending: localStorage.getItem('astro.langPending'), "
                           "title: document.querySelector('[data-i18n=language]') && document.querySelector('[data-i18n=language]').textContent })")
        check(st["html"] == "ru" and st["lang"] == "ru" and st["title"] == "Язык", f"the choice was not applied: {st}")
        check(not st["pending"], "the choice was not saved (still pending)")
        gh = "window.__chamber.roomView.tour"
        try:
            page.wait_for_function(f"window.__chamber.roomView && {gh} && {gh}.mode === 'tour'", timeout=20000)
        except Exception:   # noqa: BLE001
            fails.append(f"{tag}: Medea's tour did not begin after the picker")
        page.reload()
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
        check(not page.evaluate("window.__lpSeen") and page.evaluate("document.documentElement.lang") == "ru", "a returning visit showed the picker")
    except Exception as e:   # noqa: BLE001
        fails.append(f"{tag}: {str(e).splitlines()[0]}")
    check(not errors, f"console errors: {errors[:4]}")
    ctx.close()
    ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)   # a new phone, the account already chose
    ctx.add_init_script("try { localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}" + LP_WATCH)
    page = ctx.new_page()
    try:
        page.goto(f"{base}&tier={tier}&chosen")
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
        check(not page.evaluate("window.__lpSeen"), "an account that chose already saw the picker on a new phone")
    except Exception as e:   # noqa: BLE001
        fails.append(f"{tag} (account chose): {str(e).splitlines()[0]}")
    ctx.close()
    print(f"{tag}: {'ok' if not fails else 'FAILED'}", flush=True)
    return fails


def regress(browser, base):
    fails, rows = [], []
    for vp in PHONES:
        for tier in ("full", "lite"):
            if "--economy" in sys.argv:   # the coin economy alone
                fails += economy_check(browser, base, vp, tier, shots=True)
                continue
            fails += lang_pick(browser, base, vp, tier)
            if "--lang" in sys.argv:   # the picker alone
                continue
            ctx = browser.new_context(viewport=vp, is_mobile=True, has_touch=True, device_scale_factor=2)
            ctx.add_init_script("try { localStorage.setItem('astro.lang', 'ka'); localStorage.setItem('astro.chIntro', '1'); } catch (e) {}")   # the tour: on
            page = ctx.new_page()
            errors, size = [], {}
            page.on("console", lambda m, errors=errors: errors.append(f"{m.text} {(m.location or {}).get('url', '')}") if m.type == "error"
                    and "favicon" not in m.text + str((m.location or {}).get("url", "")) else None)   # the preview server has no favicon
            page.on("pageerror", lambda e, errors=errors: errors.append(f"pageerror: {e}"))
            cdp = ctx.new_cdp_session(page); cdp.send("Network.enable")
            cdp.on("Network.loadingFinished", lambda e, size=size: size.__setitem__(e["requestId"], e.get("encodedDataLength", 0)))
            tag = f"{vp['width']}x{vp['height']} {tier}"
            page.goto(f"{base}&tier={tier}")
            page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
            try:
                tour_walk(page)
            except Exception as e:   # noqa: BLE001 - a stall fails the check, not the run
                fails.append(f"{tag}: Medea's tour stalled: {str(e).splitlines()[0]}")
            page.wait_for_timeout(12000)   # the room idles: every station's poster comes meanwhile
            idle = sum(size.values())
            first = None
            for sid in ["tarot", "sphere", *FLOWS]:
                try:
                    if sid in ("tarot", "sphere"):
                        from_room(page, sid)
                    else:
                        bad = station_scene(page, sid, hint_shots=False)
                        if bad:
                            fails.append(f"{tag}: {sid}: {len(bad)} uncovered frames on the way in")
                except Exception as e:   # noqa: BLE001
                    fails.append(f"{tag}: {sid} ritual failed: {str(e).splitlines()[0]}")
                    for _ in range(3):
                        if page.evaluate("window.__chamber.state.room && !window.__chamber.state.scene"):
                            break
                        back(page); page.wait_for_timeout(1200)
                if first is None:
                    first = sum(size.values())
            if errors:
                fails.append(f"{tag}: console errors: {errors[:4]}")
            ctx.close()
            fails += economy_check(browser, base, vp, tier)
            rows.append(f"{tag}: ok={not [f for f in fails if f.startswith(tag)]} · room idle {idle / 1048576:.1f} MB · room + first station {first / 1048576:.1f} MB · all {sum(size.values()) / 1048576:.1f} MB")
            print(rows[-1], flush=True)
    out = ROOM2 / "regression.json"; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"rows": rows, "fails": fails}, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(fails) or "all stations passed")
    return not fails


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    want = [a for a in sys.argv[1:] if not a.startswith("--") and not a[:1].isdigit()] or list(FLOWS)
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    ok = True
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        if "--check" in sys.argv:
            ok = regress(browser, base)
        else:
            record(browser, base, want)
        browser.close()
    httpd.shutdown()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

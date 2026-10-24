"""Records the oracle chamber (dev tool): Georgian UI, 390x844, demo build, FULL tier unless a scene says LITE.

    python -m scripts.build_frontend
    python -m scripts.chamber_videos                 # every scene -> dist/motion/chamber/*.webm
    python -m scripts.chamber_videos tour tarot      # only some scenes
    python -m scripts.chamber_videos room2           # Room v2: idle room, tap the table, the ritual -> dist/motion/room2/
                                                     # (+ room2-transition: the walk into Medea's scene, checked frame by frame;
                                                     #  room2-sphere: a tap on the crystal ball, the walk into the glass, its ritual;
                                                     #  room2-ghost: the guide spirit's first-visit tour, a peek and a boo)
    python -m scripts.chamber_videos --shots         # screenshots of every station -> dist/screens/chamber/

Swipes are real pointer drags, so inertia and the settle are what a finger produces.
"""
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.devserver import DIST, serve

OUT = DIST / "motion" / "chamber"
SHOTS = DIST / "screens" / "chamber"
SHOTS2 = DIST / "motion" / "room2" / "shots"
VP = {"width": 390, "height": 844}


def swipe(page, dx, dy=0, steps=14, y=520):
    x0 = 195 - dx / 2
    page.mouse.move(x0, y)
    page.mouse.down()
    for i in range(1, steps + 1):
        page.mouse.move(x0 + dx * i / steps, y + dy * i / steps)
        page.wait_for_timeout(16)
    page.mouse.up()


def tap(page, x, y):
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(60)
    page.mouse.up()


def back(page):
    page.evaluate("window.__astro.back()")


def scene_tour(page):
    """First visit: the guided intro, then a walk round the room, the dome, the compass, one panel."""
    page.wait_for_timeout(2600)
    for _ in range(3):
        page.click("#chIntroNext")
        page.wait_for_timeout(2400)
    page.wait_for_timeout(1200)
    for _ in range(4):
        swipe(page, -170)
        page.wait_for_timeout(1500)
    swipe(page, 330, steps=10)
    page.wait_for_timeout(1800)
    swipe(page, 0, -220)
    page.wait_for_timeout(2600)
    swipe(page, 0, 220)
    page.wait_for_timeout(1800)
    page.click("#chCompassBtn")
    page.wait_for_timeout(2000)
    page.click("#chList .ch-item[data-id='moon']")
    page.wait_for_timeout(3600)
    page.evaluate("document.getElementById('scroller').scrollTo({ top: 400, behavior: 'smooth' })")
    page.wait_for_timeout(1800)
    back(page)
    page.wait_for_timeout(2600)


def dbg(page):
    return page.evaluate("window.__chamber.state.stage && window.__chamber.state.stage.debug()")


def drag(page, a, b, steps=16):
    page.mouse.move(a[0], a[1])
    page.mouse.down()
    for i in range(1, steps + 1):
        page.mouse.move(a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps)
        page.wait_for_timeout(18)
    page.mouse.up()


def center(page, sel, fy=.5):
    b = page.locator(sel).first.bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] * fy


def tarot_flow(page, three, shot=None, opened=False, hint=None):
    """The tarot ritual (tarot2.js) by hand, three steps: a choice on the table (the quill's question first, for three cards), the
    deck held (once too briefly: nothing happens), the big reveal (a swipe between the three), a touch: the scroll. `shot(name)`
    (optional) takes a screenshot at each step; `hint(name)` (optional) waits for the ghost hand first (the first rituals)."""
    shot = shot or (lambda n: None)
    hint = hint or (lambda n: None)
    st = lambda: page.evaluate("window.__chamber.tarot2 ? window.__chamber.tarot2.state : null")
    if not opened:
        page.evaluate("window.__chamber.open('tarot')")
    page.wait_for_function("window.__chamber.tarot2 && window.__chamber.tarot2.state === 'choose'", timeout=20000)
    page.wait_for_timeout(2600); hint("choose"); shot("choose")
    if three:   # the quill on the table's corner: the question, never a step of its own
        page.click(".t2-qbtn"); page.wait_for_timeout(700)
        page.fill(".t2-q", "რა მელის ამ თვეში?"); page.wait_for_timeout(700); shot("ask")
    page.click(f".t2-choice[data-v={'three' if three else 'daily'}]")
    page.wait_for_function("window.__chamber.tarot2.state === 'hold'", timeout=5000)
    page.wait_for_timeout(900)
    x, y = center(page, ".t2-deck")
    if three:   # a press too short: nothing happens, the ring empties, the hand shows the hold
        page.mouse.move(x, y); page.mouse.down(); page.wait_for_timeout(500); page.mouse.up()
        page.wait_for_timeout(300); assert st() == "hold", st()
        hint("hold")
    page.mouse.move(x, y); page.mouse.down(); page.wait_for_timeout(900); shot("hold"); page.wait_for_timeout(800); page.mouse.up()
    page.wait_for_function("['wait', 'reveal', 'shown'].includes(window.__chamber.tarot2.state)", timeout=5000)
    page.wait_for_function("window.__chamber.tarot2.state === 'reveal'", timeout=15000)   # the server drew: the first card flies
    page.wait_for_timeout(520); shot("flight")
    page.wait_for_function("window.__chamber.tarot2.state === 'shown'", timeout=15000)
    page.wait_for_timeout(1300); shot("reveal")
    cy = page.evaluate("(() => { const r = document.querySelector('.t2-big.cur').getBoundingClientRect(); return r.y + r.height * .5; })()")
    if three:   # one at a time: a swipe back to the first, then forward again
        hint("swipe")
        for dx, name in ((230, "present"), (230, "past"), (-230, "present2"), (-230, "future")):
            drag(page, (195 - dx / 2, cy), (195 + dx / 2, cy), steps=12); page.wait_for_timeout(1100)
            if name in ("past", "present"): shot("card-" + name)
    hint("read")
    tap(page, 195, cy)                                                       # a touch on the card: her reading
    page.wait_for_function("document.querySelector('.t2-scroll.on')", timeout=8000)
    page.wait_for_timeout(2600); shot("scroll")
    page.evaluate("document.querySelector('.t2-scroll').scrollTo({ top: 420, behavior: 'smooth' })")
    page.wait_for_timeout(2000)


def scene_room2(page):
    """Room v2: the room idle for 6 s, a tap on the tarot table, the walk in, then the whole ritual (three cards)."""
    SHOTS2.mkdir(parents=True, exist_ok=True)
    n = [0]
    def shot(name):
        n[0] += 1; page.screenshot(path=str(SHOTS2 / f"{n[0]:02d}-{name}.png"))
    page.wait_for_function("window.__chamber.roomView && window.__chamber.state.room", timeout=20000)
    page.wait_for_timeout(1500); shot("room")
    page.wait_for_timeout(4500)
    x, y = page.evaluate("""(() => { const r = window.__chamber.roomView.living, h = r.json.hotspots.find((h) => h.id === 'tarot');
      const p = r.toScreen(h.x + h.w * .55, h.y + h.h * .35); return [p.x, p.y]; })()""")
    tap(page, x, y)                                                           # a real tap on the table: it glows, the camera walks in
    page.wait_for_timeout(700); shot("dolly")
    def hint(name):   # the ghost hand, mid-gesture
        page.wait_for_selector(".t2-hint.on", timeout=8000)
        page.wait_for_function("+getComputedStyle(document.querySelector('.t2-hand')).opacity > .95", timeout=8000, polling="raf")
        page.wait_for_timeout(250); shot("hint-" + name)
    tarot_flow(page, three=True, shot=shot, opened=True, hint=hint)
    back(page); page.wait_for_timeout(2200); shot("laid-down")                  # the scroll closes: the cards lie on the velvet, her last line
    back(page); page.wait_for_timeout(1800); shot("back-in-room")


def scene_room2_ghost(page):
    """Room v2, the first visit: the guide spirit peeks from behind the chest, waves, shows the table, the ball and the chest (a tap
    each), says its last word; later, a peek and a tap on it: a jump, a boo, a hint."""
    SHOTS2.mkdir(parents=True, exist_ok=True)
    def shot(name):
        page.screenshot(path=str(SHOTS2 / f"ghost-{name}.png"))
    page.wait_for_function("window.__chamber.roomView && window.__chamber.state.room && window.__chamber.roomView.ghost", timeout=20000)
    gh = "window.__chamber.roomView.ghost"
    page.wait_for_function(f"{gh}.mode === 'tour'", timeout=15000)
    page.wait_for_selector(".gh-say.on", timeout=8000); page.wait_for_timeout(1400); shot("1-hi")
    for k, name in enumerate(("2-table", "3-ball", "4-chest", "5-last")):
        page.wait_for_timeout(1200); tap(page, 195, 470)                       # a tap anywhere: the next
        page.wait_for_function(f"{gh}.step === {k + 1} && document.querySelector('.gh-say.on')", timeout=8000)
        page.wait_for_timeout(1500); shot(name)
    page.wait_for_timeout(1400); tap(page, 195, 470)                           # the end: it floats off, the objects glow in turn
    page.wait_for_function(f"{gh}.mode === 'idle'", timeout=8000)
    page.wait_for_timeout(2500)
    page.evaluate(f"{gh}.peek()")                                              # later: a peek (by hand here, not after 15 s)
    page.wait_for_timeout(1400); shot("6-peek")
    x, y = page.evaluate("(() => { const r = document.querySelector('.gh-body').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height * .3]; })()")
    tap(page, x, y); page.wait_for_timeout(900); shot("7-boo")
    page.wait_for_timeout(5600)


TX_WATCH = r"""(() => { window.__tx = []; const t0 = performance.now(); const f = (now) => {
  const r = document.getElementById('chRoom'), t = document.getElementById('chTarot'), op = (n) => (n && !n.hidden ? +getComputedStyle(n).opacity : 0);
  const veil = r && r.querySelector('.lv-veil'), base = t && t.querySelector('.lv-base'), plate = t && t.querySelector('.lv-plate');
  window.__tx.push({ ms: Math.round(now - t0), room: op(r), tarot: op(t), veil: veil ? +getComputedStyle(veil).opacity : 0,
    video: !!(base && base.classList.contains('on')), poster: plate ? plate.currentSrc.replace(/^.*chamber\//, '').replace(/\?.*$/, '') : '' });
  if (now - t0 < 2600) requestAnimationFrame(f); }; requestAnimationFrame(f); })()"""


def scene_room2_sphere(page):
    """Room v2: the room idle, a real tap on the crystal ball, the walk into the glass (every frame covered by the room or
    her scene: saved beside the video), then one whole ritual at Medea's ball, the ghost hand caught mid-gesture."""
    import json
    n = [0]
    def shot(name):
        n[0] += 1; page.screenshot(path=str(SHOTS2 / f"sphere-{n[0]:02d}-{name}.png"))
    SHOTS2.mkdir(parents=True, exist_ok=True)
    page.wait_for_function("window.__chamber.roomView && window.__chamber.state.room", timeout=20000)
    page.wait_for_function("window.__chamber.sphere2 && window.__chamber.sphere2.living.json", timeout=20000)   # made while the room idles
    page.wait_for_timeout(2500)
    x, y = page.evaluate("""(() => { const r = window.__chamber.roomView.living, b = r.json.ball, p = r.toScreen(b.x, b.y); return [p.x, p.y]; })()""")
    page.evaluate(TX_WATCH.replace("'chTarot'", "'chSphere'"))
    tap(page, x, y)                                                       # the ball glows, the camera walks into the glass
    page.wait_for_timeout(700); shot("dolly")
    page.wait_for_timeout(2200)
    tx = page.evaluate("window.__tx")
    bad = [f for f in tx if f["room"] < .999 and f["tarot"] < .999]       # "tarot": the scene's opacity (here: the ball's)
    posters = sorted({f["poster"] for f in tx if f["tarot"] > 0}); dark = max(f["veil"] for f in tx)
    out = DIST / "motion" / "room2" / "room2-sphere-transition.json"; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"frames": len(tx), "uncovered": bad, "veil_max": dark, "posters": posters, "log": tx}, indent=1), encoding="utf-8")
    print(f"sphere transition: {len(tx)} frames, uncovered {len(bad)}, veil max {dark:.2f}, posters {posters}")
    def hint(name):   # the ghost hand, mid-gesture
        page.wait_for_selector("#chSphere .t2-hint.on", timeout=8000)
        page.wait_for_function("+getComputedStyle(document.querySelector('#chSphere .t2-hand')).opacity > .95", timeout=8000, polling="raf")
        page.wait_for_timeout(250); shot("hint-" + name)
    sphere_flow(page, opened=True, shot=shot, hint=hint)
    page.wait_for_timeout(8000); shot("again-hint")                       # untouched: the hand shows the touch that asks again
    back(page); page.wait_for_timeout(1800); shot("back-in-room")


def scene_room2_transition(page):
    """Room v2: the room idle (Medea's scene made under it meanwhile), a tap on the tarot table, the walk in. Every frame of the way the
    Room or her scene covers the screen whole (nothing behind them, no old plate, no black), her poster is her own; saved beside the video."""
    import json
    page.wait_for_function("window.__chamber.roomView && window.__chamber.state.room", timeout=20000)
    page.wait_for_function("window.__chamber.tarot2 && window.__chamber.tarot2.living.json", timeout=20000)   # preloaded while the room idles
    page.wait_for_timeout(2500)
    x, y = page.evaluate("""(() => { const r = window.__chamber.roomView.living, h = r.json.hotspots.find((h) => h.id === 'tarot');
      const p = r.toScreen(h.x + h.w * .55, h.y + h.h * .35); return [p.x, p.y]; })()""")
    page.evaluate(TX_WATCH)
    tap(page, x, y)
    page.wait_for_timeout(2900)
    tx = page.evaluate("window.__tx")
    bad = [f for f in tx if f["room"] < .999 and f["tarot"] < .999]
    dark = max(f["veil"] for f in tx)
    posters = sorted({f["poster"] for f in tx if f["tarot"] > 0})
    out = DIST / "motion" / "room2" / "room2-transition.json"; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"frames": len(tx), "uncovered": bad, "veil_max": dark, "posters": posters, "log": tx}, indent=1), encoding="utf-8")
    print(f"transition: {len(tx)} frames, uncovered {len(bad)}, veil max {dark:.2f}, posters {posters}, video at {next((f['ms'] for f in tx if f['video'] and f['tarot'] > 0), None)} ms")
    page.wait_for_timeout(1500)


def sphere_flow(page, opened=False, shot=None, hint=None, question="ხვალ გამიმართლებს?"):
    """Medea's crystal ball (sphere2.js) by hand: the question on the parchment, the hands held on the glass until the ring
    is full (the mist swirls, the hum swells), let go: the flash, the answer rising, her line, the advice unrolling."""
    shot = shot or (lambda name: None)
    if not opened:
        page.evaluate("window.__chamber.open('sphere')")
    page.wait_for_function("window.__chamber.sphere2 && window.__chamber.sphere2.state === 'ask'", timeout=20000)
    page.wait_for_timeout(900)
    if hint:
        hint("ask")
    shot("ask")
    page.click(".s2-ask .t2-q")
    page.keyboard.type(question, delay=45)
    page.wait_for_timeout(500); shot("question")
    page.click(".s2-keep")
    page.wait_for_function("window.__chamber.sphere2.state === 'hold'", timeout=5000)
    if hint:
        hint("hold")
    b = page.evaluate("window.__chamber.sphere2.ball")
    page.mouse.move(b["x"] + 6, b["y"] + 10); page.mouse.down()           # the hands on the glass
    page.wait_for_timeout(1300); shot("hands")
    page.wait_for_function("document.querySelector('.s2-orb').classList.contains('full')", timeout=6000)
    page.wait_for_timeout(400); shot("ring-full")
    page.mouse.up()                                                       # let go: the flash
    page.wait_for_timeout(260); shot("flash")
    page.wait_for_function("window.__chamber.sphere2.state === 'answer'", timeout=10000)
    page.wait_for_timeout(1800); shot("answer")
    page.wait_for_timeout(1500)


def scene_tarot(page):
    tarot_flow(page, three=True)


def scene_tarot_reversed(page):
    tarot_flow(page, three=False)


def scene_sphere(page):
    sphere_flow(page)


def scene_gift(page):
    page.evaluate("window.__chamber.open('gift')")
    page.wait_for_function("window.__chamber.state.stage && window.__chamber.state.stage.debug")
    page.wait_for_timeout(1600)
    c = dbg(page)["chest"]
    page.mouse.click(c["x"], c["y"])
    page.wait_for_timeout(5200)


def scene_horoscope(page):
    page.wait_for_timeout(1200)
    swipe(page, 0, -220)                                           # look up at the dome: today's real sky
    page.wait_for_timeout(2600)
    page.evaluate("window.__chamber.open('horo')")
    page.wait_for_function("window.__chamber.state.stage && window.__chamber.state.stage.debug && window.__chamber.state.stage.debug().n > 0", timeout=15000)
    page.wait_for_timeout(4200)                                    # the wheel opens, the transits glide in, the beams light
    for i in (1, 0):
        b = dbg(page)["beams"][i]
        page.mouse.click(b["x"], b["y"])
        page.wait_for_timeout(3600)
        page.evaluate("document.getElementById('scroller').scrollTo({ top: 360, behavior: 'smooth' })")
        page.wait_for_timeout(2200)
        page.click("#chPClose")                                     # back to the wheel
        page.wait_for_timeout(1800)
    page.click(".ch-hud .seg button[data-v='week']")
    page.wait_for_timeout(4200)
    page.click(".ch-hud-foot .btn")
    page.wait_for_timeout(4500)
    page.evaluate("document.getElementById('scroller').scrollTo({ top: 700, behavior: 'smooth' })")
    page.wait_for_timeout(2500)


PHOTO = str(Path(__file__).resolve().parent.parent / "static" / "img" / "tarot" / "sun.webp")   # any picture: the demo reads it


def open_and_wait(page, sid, ms=2600):
    page.evaluate(f"window.__chamber.open('{sid}')")
    page.wait_for_timeout(ms)


def scroll_panel(page, top, ms=2200):
    page.evaluate(f"document.getElementById('scroller').scrollTo({{ top: {top}, behavior: 'smooth' }})")
    page.wait_for_timeout(ms)


def scene_moon(page):
    open_and_wait(page, "moon", 3000)
    page.click(".ch-hud-foot .btn")
    page.wait_for_timeout(2600)
    for _ in range(6):
        if not page.evaluate("!!document.querySelector('.ch-step') && !document.querySelector('.ch-step').hidden && !document.getElementById('scroller').classList.contains('ch-open')"):
            break
        page.click(".ch-step .btn")
        page.wait_for_timeout(2300)
    page.wait_for_timeout(2400)
    scroll_panel(page, 400)
    page.click("#chPClose")
    page.wait_for_timeout(2500)


def scene_coffee(page):
    import math
    open_and_wait(page, "coffee", 2800)
    c = dbg(page)["cup"]
    page.mouse.move(c["x"] + 90, c["y"])
    page.mouse.down()
    for i in range(110):                                            # three calm circles round the cup
        a = i / 110 * math.pi * 2 * 3
        page.mouse.move(c["x"] + math.cos(a) * 90, c["y"] + math.sin(a) * 70)
        page.wait_for_timeout(20)
    page.mouse.up()
    page.wait_for_timeout(1200)
    drag(page, (c["x"], c["y"] - 60), (c["x"], c["y"] + 120), steps=10)   # turn the cup over
    page.wait_for_timeout(2600)
    page.click(".ch-hud-foot .btn")
    page.wait_for_timeout(1800)
    page.set_input_files("#coffeeFile", PHOTO)
    page.wait_for_timeout(900)
    page.click(".photo-pick[data-kind='coffee'] .btn.wide")
    page.wait_for_timeout(4200)
    scroll_panel(page, 380)
    page.click("#chPClose")                                         # back to the cup: the symbols float round it
    page.wait_for_timeout(4200)


def scene_aura(page):
    open_and_wait(page, "aura", 2800)
    page.set_input_files("#auraFile", PHOTO)
    page.wait_for_timeout(900)
    page.click(".photo-pick[data-kind='aura'] .btn.wide")
    page.wait_for_timeout(4400)
    scroll_panel(page, 420)
    back(page)                                                      # back in the room: the colours bloom in the mirror
    page.wait_for_timeout(5200)


def scene_dream(page):
    open_and_wait(page, "dream", 2800)
    page.click("#dreamText")
    page.type("#dreamText", "მესიზმრა, რომ ზღვის თავზე დავფრინავდი და ძველი სახლის ფანჯრებში სინათლე ენთო.", delay=45)
    page.wait_for_timeout(800)
    page.click("#dreamBtn")
    page.wait_for_timeout(4200)
    scroll_panel(page, 520, 2600)


def scene_num(page):
    open_and_wait(page, "num", 4200)                                 # the astrolabe's rings turn to the numbers
    scroll_panel(page, 420)
    back(page)
    page.wait_for_timeout(2600)


def scene_chart(page):
    open_and_wait(page, "chart", 3200)
    scroll_panel(page, 360, 2000)
    page.click("#chTabs button:nth-child(2)")
    page.wait_for_timeout(2000)
    page.fill("#partnerDate", "1991-03-08")
    page.fill("#partnerName", "ნინო")
    page.click("#compatForm button[type='submit'], #compatForm .btn")
    page.wait_for_timeout(5600)                                     # the two constellations drift together on the scroll
    scroll_panel(page, 500)


def scene_advisor(page):
    open_and_wait(page, "advisor", 3000)
    page.fill("#advInput", "რა ენერგიაა დღეს ჩემთვის?")
    page.wait_for_timeout(700)
    page.click("#advSend")
    page.wait_for_timeout(5200)                                     # the flame rises while the oracle thinks


def scene_full(page):
    """About a minute through everything: the room, the tarot table, the ball, the dome, the gift, the compass."""
    import math
    page.wait_for_timeout(1500)
    swipe(page, -170); page.wait_for_timeout(1300)
    swipe(page, 170); page.wait_for_timeout(1300)
    tarot_flow(page, three=False)                                      # the card of the day, by hand
    back(page); page.wait_for_timeout(700); back(page); page.wait_for_timeout(1500)
    sphere_flow(page)                                                  # Medea's ball: the hands on the glass
    back(page); page.wait_for_timeout(1500)
    swipe(page, 0, -220); page.wait_for_timeout(1800)                  # the dome: the real sky, then the chart
    page.evaluate("window.__chamber.open('horo')")
    page.wait_for_function("window.__chamber.state.stage && window.__chamber.state.stage.debug && window.__chamber.state.stage.debug().n > 0", timeout=15000)
    page.wait_for_timeout(3600)
    bm = dbg(page)["beams"][0]; page.mouse.click(bm["x"], bm["y"]); page.wait_for_timeout(3200)
    back(page); page.wait_for_timeout(700); back(page); page.wait_for_timeout(1600)
    open_and_wait(page, "gift", 2400)                                  # the chest
    ch = dbg(page)["chest"]; page.mouse.click(ch["x"], ch["y"]); page.wait_for_timeout(3600)
    back(page); page.wait_for_timeout(1500)
    page.click("#chCompassBtn"); page.wait_for_timeout(1800)          # the compass: every practice
    page.click("#chList .ch-item[data-id='moon']"); page.wait_for_timeout(3000)
    back(page); page.wait_for_timeout(2200)


SCENES = {"chamber-tour": (scene_tour, {"intro": True}), "chamber-horoscope": (scene_horoscope, {}), "chamber-full": (scene_full, {}),
          "chamber-moon": (scene_moon, {}), "chamber-coffee": (scene_coffee, {}), "chamber-mirror": (scene_aura, {}),
          "chamber-book": (scene_dream, {}), "chamber-astrolabe": (scene_num, {}), "chamber-scroll": (scene_chart, {}),
          "chamber-flame": (scene_advisor, {}), "chamber-tarot": (scene_tarot, {}),
          "chamber-tarot-reversed": (scene_tarot_reversed, {"query": "&rev=tower"}), "chamber-sphere": (scene_sphere, {}),
          "chamber-gift": (scene_gift, {}), "room2": (scene_room2, {"out": "room2"}),
          "room2-transition": (scene_room2_transition, {"out": "room2"}), "room2-sphere": (scene_room2_sphere, {"out": "room2"}),
          "room2-ghost": (scene_room2_ghost, {"out": "room2", "ghost": True})}


def make_context(browser, opts, tmp=None):
    kw = {"viewport": VP, "is_mobile": True, "has_touch": True}
    if tmp:
        kw.update(record_video_dir=str(tmp), record_video_size=VP)
    ctx = browser.new_context(**kw)
    init = ("try { localStorage.setItem('astro.lang', 'ka');" + ("" if opts.get("intro") else " localStorage.setItem('astro.chIntro', '1');")
            + ("" if opts.get("ghost") else " localStorage.setItem('astro.ghTour', '1');") + " } catch (e) {}")   # the guide spirit's tour: only in its own scene
    ctx.add_init_script(init)
    return ctx


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    want = [a for a in sys.argv[1:] if not a.startswith("--")]
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        if "--shots" in sys.argv:
            shots(browser, base)
        else:
            OUT.mkdir(parents=True, exist_ok=True)
            tmp = OUT / "_raw"
            for name, (scene, opts) in SCENES.items():
                if want and not any(w in name for w in want):
                    continue
                ctx = make_context(browser, opts, tmp)
                page = ctx.new_page()
                page.goto(f"{base}&tier={opts.get('tier', 'full')}{opts.get('query', '')}")
                page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
                scene(page)
                video = page.video.path()
                ctx.close()
                dest = (DIST / "motion" / opts["out"] / f"{name}.webm") if opts.get("out") else OUT / f"{name}.webm"
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(video, dest)
                print(f"{dest.relative_to(DIST.parent)}: {dest.stat().st_size // 1024} KB")
            shutil.rmtree(tmp, ignore_errors=True)
        browser.close()
    httpd.shutdown()


def shots(browser, base):
    """A screenshot of the room facing each object, of each open panel, of the dome and the compass, both tiers."""
    SHOTS.mkdir(parents=True, exist_ok=True)
    for tier in ("full", "lite"):
        ctx = make_context(browser, {})
        page = ctx.new_page()
        page.goto(f"{base}&tier={tier}")
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden", timeout=30000)
        page.wait_for_timeout(1500)
        ids = page.evaluate("window.__chamber.STATIONS.map((s) => s.id)")
        for i, sid in enumerate(ids):
            page.evaluate(f"window.__chamber.turn({i})")
            page.wait_for_timeout(1400)
            page.screenshot(path=str(SHOTS / f"{tier}-{i:02d}-{sid}-room.png"))
            page.evaluate(f"window.__chamber.open('{sid}')")
            page.wait_for_timeout(2600)
            page.screenshot(path=str(SHOTS / f"{tier}-{i:02d}-{sid}-open.png"))
            back(page)
            page.wait_for_timeout(1500)
        page.evaluate("window.__chamber.up(true)")
        page.wait_for_timeout(1800)
        page.screenshot(path=str(SHOTS / f"{tier}-10-dome.png"))
        page.evaluate("window.__chamber.open('horo')")
        page.wait_for_timeout(2600)
        page.screenshot(path=str(SHOTS / f"{tier}-10-dome-open.png"))
        back(page)
        page.wait_for_timeout(1500)
        page.evaluate("window.__chamber.compass()")
        page.wait_for_timeout(800)
        page.screenshot(path=str(SHOTS / f"{tier}-11-compass.png"))
        ctx.close()
        print(f"{tier}: screenshots in {SHOTS.relative_to(DIST.parent)}")


if __name__ == "__main__":
    main()

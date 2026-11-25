"""Room v2: the shared steps of the dev tools (room2_stations, measure_room): a real tap, the app's own Back, a drag, an
element's centre, the tarot ritual and the crystal ball walked through by hand, and the walk-in frame watcher."""


def tap(page, x, y):
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(60)
    page.mouse.up()


def back(page):
    page.evaluate("window.__astro.back()")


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


TX_WATCH = r"""(() => { window.__tx = []; const t0 = performance.now(); const f = (now) => {
  const r = document.getElementById('chRoom'), t = document.getElementById('chTarot'), op = (n) => (n && !n.hidden ? +getComputedStyle(n).opacity : 0);
  const veil = r && r.querySelector('.lv-veil'), base = t && t.querySelector('.lv-base'), plate = t && t.querySelector('.lv-plate');
  window.__tx.push({ ms: Math.round(now - t0), room: op(r), tarot: op(t), veil: veil ? +getComputedStyle(veil).opacity : 0,
    video: !!(base && base.classList.contains('on')), poster: plate ? plate.currentSrc.replace(/^.*chamber\//, '').replace(/\?.*$/, '') : '' });
  if (now - t0 < 2600) requestAnimationFrame(f); }; requestAnimationFrame(f); })()"""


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

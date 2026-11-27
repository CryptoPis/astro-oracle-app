"""Overflow safety (dev tool, the demo build): every text on the main screens stretched by 40% (a longer language), at
360x780, English; reports text that is clipped or leaves the screen.

    python -m scripts.build_frontend
    python -m scripts.overflow_check            # exit code 1 if anything is clipped
    python -m scripts.overflow_check --langs all --vp 360x716,412x915   # every registered language in its own texts

With --langs, English is still stretched by 40%; every other language shows its real texts, stretched by 10% (a margin
for a translation that grows in review). --vp takes one or more WIDTHxHEIGHT.

Per screen the script lengthens each visible text node by 40% (the first words repeated), waits for the layout, and
lists elements that are cut by their own or an ancestor's overflow:hidden, or that stick out of the viewport. A text
with `text-overflow: ellipsis` is allowed to be cut. Fix with CSS only (wrap, min-height, smaller line-height).
"""
import json
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.pwrun import guard
from scripts.devserver import serve
from scripts.room_flows import back
from scripts.room2_stations import S, wait_state

VP = {"width": 360, "height": 780}
STRETCH = """(factor) => {
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  let n = 0;
  for (const t of nodes) {
    const el = t.parentElement; if (!el || /^(SCRIPT|STYLE|TEXTAREA)$/.test(el.tagName) || el.closest("svg") || el.closest(".r2-sr") || el.dataset.stretched) continue;   // .r2-sr: screen-reader-only labels
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    if (!r.width || !r.height || cs.visibility === "hidden" || cs.display === "none" || +cs.opacity === 0) continue;
    if (r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) continue;
    const s = t.nodeValue; if (s.trim().length < 3) continue;
    const extra = s.trim().slice(0, Math.max(2, Math.ceil(s.trim().length * factor)));
    t.nodeValue = s.replace(/\\s+$/, "") + " " + extra; el.dataset.stretched = "1"; n++;
  }
  for (const i of document.querySelectorAll("input[placeholder], textarea[placeholder]")) {
    const r = i.getBoundingClientRect(); if (r.width && r.height) { const p = i.placeholder; i.placeholder = p + " " + p.slice(0, Math.ceil(p.length * factor)); }
  }
  return n;
}"""
FIND = """() => {
  const bad = [], seen = new Set();
  const label = (el) => (el.id ? "#" + el.id : "") + [...el.classList].slice(0, 2).map((c) => "." + c).join("") || el.tagName.toLowerCase();
  for (const el of document.querySelectorAll("[data-stretched]")) {
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el), txt = el.textContent.trim().slice(0, 40);
    if (!r.width || !r.height) continue;
    const ell = cs.textOverflow === "ellipsis";
    const why = [];
    if (r.right > innerWidth + 1 || r.left < -1) why.push("leaves the screen sideways");
    if (!ell && ["hidden", "clip"].includes(cs.overflowX) && el.scrollWidth > el.clientWidth + 2) why.push("cut at the side");
    if (["hidden", "clip"].includes(cs.overflowY) && el.scrollHeight > el.clientHeight + 2 && el.clientHeight > 0) why.push("cut at the bottom");
    for (let p = el.parentElement, d = 0; p && d < 8; p = p.parentElement, d++) {
      const ps = getComputedStyle(p);
      if (["auto", "scroll"].includes(ps.overflowY) && p.scrollHeight > p.clientHeight + 2) break;   // a scroller: below its fold is reachable, not cut
      if (!["hidden", "clip"].includes(ps.overflowX) && !["hidden", "clip"].includes(ps.overflowY)) continue;
      const pr = p.getBoundingClientRect(); if (!pr.width || !pr.height) continue;
      if (["hidden", "clip"].includes(ps.overflowX) && (r.right > pr.right + 1 || r.left < pr.left - 1) && !ell) { why.push("clipped by " + label(p) + " at the side"); break; }
      if (["hidden", "clip"].includes(ps.overflowY) && (r.bottom > pr.bottom + 1 || r.top < pr.top - 1)) { why.push("clipped by " + label(p) + " above/below"); break; }
    }
    if (why.length) { const key = label(el) + why[0]; if (!seen.has(key)) { seen.add(key); bad.push({ el: label(el), why: why.join("; "), text: txt }); } }
  }
  return bad;
}"""


def scan(page, name, factor=0.4):
    page.wait_for_timeout(500)
    n = page.evaluate(STRETCH, factor)
    page.wait_for_timeout(250)
    bad = page.evaluate(FIND)
    print(f"{name}: {n} texts stretched, {len(bad)} problem(s)", flush=True)
    for b in bad:
        print(f"    {b['el']}: {b['why']}  “{b['text']}”", flush=True)
    return [f"{name}: {b['el']} {b['why']}" for b in bad]


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    opt = {a: argv[i + 1] for i, a in enumerate(argv[:-1]) if a.startswith("--")}
    from app.i18n import LANGUAGES
    langs = ["en"] if "--langs" not in opt else list(LANGUAGES) if opt["--langs"] == "all" else opt["--langs"].split(",")
    vps = [dict(zip(("width", "height"), map(int, v.split("x")))) for v in opt.get("--vp", "360x780").split(",")]
    fails = []
    for vp in vps:
        for lang in langs:
            print(f"=== {lang} {vp['width']}x{vp['height']} ===", flush=True)
            fails += [f"[{lang} {vp['width']}x{vp['height']}] {f}" for f in run(lang, vp, 0.4 if lang == "en" else 0.1)]
    print("overflow check:", "FAIL" if fails else "ok", len(fails))
    for f in fails:
        print("  ", f)
    return 1 if fails else 0


def run(lang: str, VP: dict, factor: float) -> list[str]:
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1&tier=lite"
    fails: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)

        def fresh(coins=None, extra="", picker=False):
            ctx = browser.new_context(viewport=VP, device_scale_factor=2, is_mobile=True, has_touch=True)
            init = "try { localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1');" \
                   + ("" if picker else f" localStorage.setItem('astro.lang', '{lang}');") + " } catch (e) {}"
            ctx.add_init_script(init)
            page = ctx.new_page()
            page.goto(f"{base}{extra}" + (f"&coins={coins}" if coins is not None else ""))
            if picker:
                page.wait_for_selector("#langPick.on", timeout=40000)
            else:
                page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && document.getElementById('langPick').hidden", timeout=40000)
            page.wait_for_timeout(1200)
            return ctx, page

        ctx, page = fresh(picker=True, extra="")   # first entry: the picker (no stored language)
        fails += scan(page, factor=factor, name="language picker")
        # a long list of languages: the card stays on the screen and the list scrolls inside it
        r = page.evaluate("""() => { const o = document.querySelector('#langPick .lp-opts');
          for (let i = 0; i < 12; i++) { const b = document.createElement('button'); b.className = 'lp-opt'; b.textContent = 'Language ' + i; o.append(b); }
          const c = document.querySelector('#langPick .lp-card').getBoundingClientRect();
          return { top: c.top, bottom: c.bottom, scrolls: o.scrollHeight > o.clientHeight + 4, vh: innerHeight }; }""")
        if not (r["scrolls"] and r["top"] >= 0 and r["bottom"] <= r["vh"]):
            fails.append(f"language picker with 15 languages: {r}")
        print(f"language picker with 15 languages: {'ok' if len(fails) == 0 else r}", flush=True)
        ctx.close()

        ctx, page = fresh()
        fails += scan(page, factor=factor, name="the room")
        ctx.close()

        for sid, view, state in (("dream", "chDream2", "tell"), ("sphere", "chSphere", None), ("advisor", "chAdvisor2", "ask"),
                                 ("gift", "chGift2", None), ("num", "chNum2", None), ("chart", "chChart2", None)):
            ctx, page = fresh(coins=0)
            try:
                page.evaluate(f"window.__chamber.open('{sid}')")
                if state:
                    wait_state(page, sid, state, 30000)
                else:
                    page.wait_for_timeout(2500)
                fails += scan(page, factor=factor, name=f"station {sid}")
                if sid == "dream":   # the parchment of what is missing
                    page.evaluate("document.querySelector('#chDream2 .x2-price').click()")
                    page.wait_for_selector("#chDream2 .x2-need.on", timeout=5000)
                    fails += scan(page, factor=factor, name="the 'not enough coins' parchment")
                    page.evaluate("document.querySelector('#chDream2 .x2-need .t2-link').scrollIntoView({ block: 'end' })")
                    fails += scan(page, factor=factor, name="the parchment, scrolled to its end")
            except Exception as e:   # noqa: BLE001 - a station that stalls is reported, not hidden
                fails.append(f"station {sid}: stalled: {str(e).splitlines()[0]}")
                print(fails[-1])
            ctx.close()

        ctx, page = fresh()
        try:
            page.evaluate("window.__chamber.open('profile')")
            page.wait_for_timeout(1500)
            fails += scan(page, factor=factor, name="profile")
            for _ in range(4):   # the panel scrolls: stretch and check what comes into view
                page.evaluate("(() => { const p = document.querySelector('#v-profile'); if (p) p.scrollBy(0, 500); document.scrollingElement.scrollBy(0, 500); })()")
                fails += scan(page, factor=factor, name="profile, further down")
        except Exception as e:  # noqa: BLE001
            fails.append(f"profile: stalled: {str(e).splitlines()[0]}")
        ctx.close()
        browser.close()
    httpd.shutdown()
    return fails


if __name__ == "__main__":
    guard(main)

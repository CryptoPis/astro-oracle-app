"""Language switch with the sheet open (dev tool, the demo build): Profile and settings is opened over the Room and the
language is switched through every registered language with the sheet still open. After each switch every visible
text (text nodes and aria-labels, the whole sheet, the Room behind it, any bubble) must be one the page shows when it
is opened fresh in that language; anything else is a string left over from the previous language.

    python -m scripts.build_frontend
    python -m scripts.lang_switch_check      # exit code 1 if a stale string is found
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.pwrun import guard
from scripts.devserver import serve
from scripts.sound_check import room_ready

VP = {"width": 360, "height": 780}
INIT = ("try { if (!localStorage.getItem('astro.lang')) localStorage.setItem('astro.lang', 'ka');"
        " localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); } catch (e) {}")
TEXTS = """() => {
  const shown = (el) => { if (!el.getClientRects().length) return false;
    for (let p = el; p && p !== document.documentElement; p = p.parentElement) { const cs = getComputedStyle(p);
      if (cs.visibility === "hidden" || +cs.opacity === 0) return false; } return true; };
  const out = new Set(), walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) { const t = walker.currentNode, el = t.parentElement, s = t.nodeValue.trim();
    if (!el || s.length < 2 || /^(SCRIPT|STYLE)$/.test(el.tagName) || el.closest("svg")) continue;
    if (/^[\\d\\s.,:+–\\-%✓✦·]+$/.test(s)) continue;   // numbers and marks belong to no language
    if (shown(el)) out.add(s); }
  for (const el of document.querySelectorAll("[aria-label], [placeholder]")) {
    if (!shown(el)) continue; for (const a of ["aria-label", "placeholder"]) { const v = (el.getAttribute(a) || "").trim(); if (v.length >= 2) out.add(v); } }
  return [...out];
}"""


def open_profile(page):
    page.evaluate("window.__chamber.open('profile')")
    page.wait_for_function("window.__chamber.state.panel && !document.getElementById('v-profile').hidden", timeout=8000)
    page.wait_for_timeout(700)


def langs(page):
    return page.evaluate("[...document.querySelectorAll('#langSeg button')].map((b) => b.dataset.lang)")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1&chosen=1&tier=lite"
    fails = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        live = browser.new_context(viewport=VP, is_mobile=True, has_touch=True)
        live.add_init_script(INIT)
        ref = browser.new_context(viewport=VP, is_mobile=True, has_touch=True)
        page, errors = live.new_page(), []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url); room_ready(page); open_profile(page)
        order = langs(page)
        start = page.evaluate("document.documentElement.lang")
        seq = [lang for lang in order if lang != start] + [start]
        print("switching", start, "->", " -> ".join(seq), flush=True)
        prev = set(page.evaluate(TEXTS))
        for lang in seq:
            page.click(f"#langSeg button[data-lang='{lang}']")
            page.wait_for_function(f"document.documentElement.lang === '{lang}'", timeout=10000)
            page.wait_for_timeout(600)
            now = set(page.evaluate(TEXTS))
            if not page.evaluate("window.__chamber.state.panel"):
                fails.append(f"{lang}: the sheet closed on the switch")
            # the same sheet opened fresh in this language
            r = ref.new_page()
            r.add_init_script(f"try {{ localStorage.setItem('astro.lang', '{lang}'); localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.ghTour', '1'); }} catch (e) {{}}")
            r.goto(url); room_ready(r)
            if r.evaluate("document.documentElement.lang") != lang:
                fails.append(f"{lang}: the fresh page did not start in {lang}")
            open_profile(r)
            fresh = set(r.evaluate(TEXTS)); r.close()
            stale = sorted(now - fresh)
            left = sorted(s for s in stale if s in prev)
            if left:
                fails.append(f"{lang}: {len(left)} string(s) from the previous language: " + " | ".join(x[:50] for x in left[:8]))
            elif stale:
                fails.append(f"{lang}: {len(stale)} string(s) a fresh page does not show: " + " | ".join(x[:50] for x in stale[:8]))
            print(f"{lang}: {len(now)} texts, {len(left)} left over", flush=True)
            prev = now
        if errors:
            fails.append("page errors: " + " | ".join(errors[:3]))
        browser.close()
    httpd.shutdown()
    print("\n".join(fails) or f"every visible text follows the language at once ({len(seq)} switches, sheet open)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    guard(main)

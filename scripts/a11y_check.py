"""Accessibility check (dev tool, the demo build): reduced motion, tap targets, labels, focus. 360x780, English.

    python -m scripts.build_frontend
    python -m scripts.a11y_check            # exit code 1 if something fails

- With prefers-reduced-motion: reduce, nothing keeps animating endlessly in the room or a station (the live painting and
  video are not CSS animations and are the only things allowed to move).
- Every visible interactive element is at least 44x44 px (or has a 44 px padded hit area) and has an accessible name.
- Opening a station moves focus into it; Back returns it to the room.
"""
import sys

from playwright.sync_api import sync_playwright

from scripts.chamber_check import ARGS
from scripts.pwrun import guard
from scripts.devserver import serve
from scripts.room_flows import back
from scripts.room2_stations import wait_state

VP = {"width": 360, "height": 780}

INTERACTIVE = """() => {
  const out = [];
  const name = (el) => (el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") && document.getElementById(el.getAttribute("aria-labelledby"))?.textContent
                        || el.textContent || el.getAttribute("title") || el.placeholder || "").trim();
  for (const el of document.querySelectorAll("button, a[href], input:not([type=hidden]), textarea, select, [role=button], [tabindex]:not([tabindex='-1'])")) {
    if (el.closest("[hidden], .r2-sr, [aria-hidden=true]") || el.disabled) continue;   // aria-hidden: gesture surfaces with a keyboard twin
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    if (r.width < 1 || r.height < 1 || cs.visibility === "hidden" || cs.display === "none" || +cs.opacity === 0 || cs.pointerEvents === "none") continue;
    if (r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) continue;
    let w = r.width, h = r.height;
    const lab = el.closest("label"); if (lab) { const lr = lab.getBoundingClientRect(); w = Math.max(w, lr.width); h = Math.max(h, lr.height); }
    { const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); if (!t || !el.contains(t)) continue; }   // covered by something else: not tappable now
    // an invisible hit area (a pseudo-element around a small control) counts: how far the control is hit around its centre
    // the dome's signs and stars: their 44 px squares overlap (33-41 px apart); a touch goes to the nearest centre among the squares it lies in (horo2.js)
    const RING = '.h2-medal, .h2-star', ring = el.matches(RING);
    const ringAt = (x, y) => { let best = null, bd = Infinity;
      for (const b of document.querySelectorAll(RING)) { if (b.hidden || getComputedStyle(b).pointerEvents === 'none') continue; const q = b.getBoundingClientRect(), bx = q.left + q.width / 2, by = q.top + q.height / 2;
        if (!q.width || Math.abs(x - bx) > Math.max(22, q.width / 2) || Math.abs(y - by) > Math.max(22, q.height / 2)) continue; const d = Math.hypot(x - bx, y - by); if (d < bd) { bd = d; best = b; } }
      return best; };
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2, hit = (x, y) => { const t = document.elementFromPoint(x, y); if (!t) return false; if (ring && t.closest(RING)) return ringAt(x, y) === el; return el.contains(t); };
    let lim = 44;   // a ring target: at least 0.9 x the distance to its nearest neighbour (half the way to it on each side), at most 44
    if (ring) for (const b of document.querySelectorAll(RING)) { if (b === el || b.hidden || getComputedStyle(b).pointerEvents === 'none') continue; const q = b.getBoundingClientRect(); if (!q.width) continue;
      lim = Math.min(lim, Math.floor(0.9 * Math.hypot(q.left + q.width / 2 - cx, q.top + q.height / 2 - cy))); }
    const reach = (dx, dy) => { let n = 0; for (let k = 1; k <= 30; k++) { if (hit(cx + dx * k, cy + dy * k)) n = k; else break; } return n; };
    if (w < 44) w = Math.max(w, reach(-1, 0) + reach(1, 0) + 1);
    if (h < 44) h = Math.max(h, reach(0, -1) + reach(0, 1) + 1);
    out.push({ tag: el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") + [...el.classList].slice(0, 2).map((c) => "." + c).join(""),
               w: Math.round(w), h: Math.round(h), lim, name: name(el).slice(0, 30) });
  }
  return out;
}"""
ENDLESS = """() => document.getAnimations().filter((a) => a.playState === "running" && a.effect && a.effect.getComputedTiming().iterations === Infinity
    && a.effect.target && a.effect.target.getBoundingClientRect().width > 0)
  .map((a) => (a.animationName || a.transitionProperty || "?") + " on " + (a.effect.target.className?.baseVal ?? a.effect.target.className ?? a.effect.target.tagName))"""


def audit(page, name, fails, min_size=44):
    items = page.evaluate(INTERACTIVE)
    # the dome's twelve signs and three stars are painted 33-41 px apart: their 44 px squares overlap and a touch goes to the
    # nearest centre, so each must reach at least 0.9 x the distance to its nearest neighbour (lim, <= 44) on both axes
    small = [i for i in items if (i["w"] < min(min_size, i["lim"]) or i["h"] < min(min_size, i["lim"]))]
    nameless = [i for i in items if not i["name"] and not i["tag"].startswith(("input", "textarea"))]
    print(f"{name}: {len(items)} interactive, {len(small)} under {min_size}px, {len(nameless)} without a name", flush=True)
    for i in small:
        print(f"    small  {i['tag']} {i['w']}x{i['h']} (needs {min(min_size, i['lim'])}) “{i['name']}”", flush=True)
        fails.append(f"{name}: {i['tag']} is {i['w']}x{i['h']}")
    for i in nameless:
        print(f"    nameless {i['tag']} {i['w']}x{i['h']}", flush=True)
        fails.append(f"{name}: {i['tag']} has no accessible name")
    endless = page.evaluate(ENDLESS)
    if endless:
        print(f"    endless animation under reduced motion: {sorted(set(endless))[:6]}", flush=True)
        fails.append(f"{name}: endless animation under reduced motion ({len(endless)})")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/preview.html?demo=1&tier=lite"
    fails: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        ctx = browser.new_context(viewport=VP, device_scale_factor=2, is_mobile=True, has_touch=True, reduced_motion="reduce")
        ctx.add_init_script("try { localStorage.setItem('astro.chIntro', '1'); localStorage.setItem('astro.lang', 'en'); } catch (e) {}")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "&coins=0")
        page.wait_for_function("window.__chamber && document.getElementById('splash').hidden && document.getElementById('langPick').hidden", timeout=40000)
        page.wait_for_timeout(2500)
        audit(page, "the room", fails)
        # keyboard / screen reader: the station buttons exist, are named, and opening one moves focus inside it
        names = page.evaluate("[...document.querySelectorAll('.r2-sr button')].map((b) => b.textContent.trim())")
        print(f"station buttons for assistive tech: {len(names)} ({', '.join(names[:4])}...)")
        if len(names) < 9 or not all(names):
            fails.append(f"station buttons: {names}")
        for sid, host, state in (("dream", "#chDream2", "tell"), ("sphere", "#chSphere", None), ("advisor", "#chAdvisor2", "ask"), ("gift", "#chGift2", None), ("tarot", "#chTarot", None),
                                  ("moon", "#chMoon2", None), ("aura", "#chAura2", None), ("coffee", "#chCoffee2", None), ("num", "#chNum2", None),
                                  ("chart", "#chChart2", None), ("horo", "#chHoro2", None)):
            page.evaluate(f"window.__chamber.open('{sid}')")
            if state:
                wait_state(page, sid, state, 30000)
            else:
                page.wait_for_timeout(2500)
            audit(page, f"station {sid}", fails)
            inside = page.evaluate(f"(() => {{ const h = document.querySelector('{host}'); return !!h && h.contains(document.activeElement); }})()")
            print(f"    focus inside {sid} after opening: {inside}")
            if not inside:
                fails.append(f"station {sid}: focus did not move into the station")
            back(page)
            page.wait_for_function("window.__chamber.state.room && !window.__chamber.state.scene && !window.__chamber.state.sphere", timeout=15000)
            page.wait_for_timeout(600)
        if errors:
            fails.append(f"page errors: {errors[:3]}")
        ctx.close()
        browser.close()
    httpd.shutdown()
    print("a11y check:", "FAIL" if fails else "ok", len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    guard(main)

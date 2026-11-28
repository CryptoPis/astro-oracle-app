/* Room v2: what Medea's other stations share (the chest, the cup, the black candle, the dream book, the moon window, the
   mirror, the star dome; the tarot and the crystal ball keep their own modules, this is their frame made common).
   One station = its living scene (living.js: an AI-animated loop fitted to the screen's width over its first frame, the
   poster; still: camera false, what is laid over the painting stays on it; lazy: while the room idles only the poster
   comes, the video on the first show) and this frame:
   - her whispers (the tarot's): short phrases ("|"), one line at a time, two at most, in the json's `say` zone (never
     over her face or hood);
   - the moons at the top, new to full, one per step (a long press names the step);
   - the gold ghost hand: the first 3 rituals at each step, then only after 5 s untouched; three rounds, then it rests;
   - the back arrow (the station's own back first: a scroll, a page), a tap on her (a whisper) or on a creature;
   - the parchment scroll (the tarot's) for a reading, a small glint for a reward, an error said kindly by her with an
     inked "try again" on a scrap of parchment.
   The station module gives its name, its text prefix, its steps, its hints and its places, and builds its ritual on
   the helpers returned here; `face()` makes the interface main.js expects (the sphere's). */

const ICON = {
  back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.5 5.5L8 12l6.5 6.5"/></svg>',
  quill: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" aria-hidden="true"><path d="M19.5 4.5c-6 1-10 5.5-11.5 12l-1.5 3M8 16.5c3.5-.5 6.5-3 8-6.5"/></svg>',
  camera: '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 11.5c0-1.4 1-2.5 2.4-2.5h3.3l1.8-2.6h7l1.8 2.6h3.3c1.4 0 2.4 1.1 2.4 2.5v11c0 1.4-1 2.5-2.4 2.5H7.4C6 25 5 23.9 5 22.5z"/><circle cx="16" cy="16.6" r="4.6"/><path d="M23.6 12.4h.01"/></svg>',
  selfie: '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="3.5" width="14" height="25" rx="2.6"/><circle cx="16" cy="7" r=".9"/><circle cx="16" cy="15" r="3.2"/><path d="M11.6 23.4c.9-2.6 2.5-3.8 4.4-3.8s3.5 1.2 4.4 3.8"/></svg>',
  gallery: '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="7" width="22" height="18" rx="1.6"/><path d="M5 21.5l6.2-6 4.6 4.4 3.4-3.2L27 23"/><circle cx="20.5" cy="12.6" r="1.8"/><path d="M9 4.5h17.5c.9 0 1.5.6 1.5 1.5v14"/></svg>',
  seal: '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2.6c1.2 0 1.6 1.1 2.6 1.4s2.1-.4 3 .4.2 2 .7 3 1.7 1.3 1.7 2.6-1.1 1.6-1.4 2.6.4 2.1-.4 3-2 .2-3 .7-1.3 1.7-2.6 1.7-1.6-1.1-2.6-1.4-2.1.4-3-.4-.2-2-.7-3S2.6 13.3 2.6 12s1.1-1.6 1.4-2.6-.4-2.1.4-3 2-.2 3-.7S10.7 2.6 12 2.6z" opacity=".92"/><path d="M9 9l6 6M15 9l-6 6" stroke="rgba(40,6,10,.7)" stroke-width="1.4" stroke-linecap="round"/></svg>',
};
ICON.coin = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#e2bd6a"/><circle cx="12" cy="12" r="8.2" fill="none" stroke="#7d5c24" stroke-width=".8"/><path d="M12 6.5l1.4 4.1 4.1 1.4-4.1 1.4L12 17.5l-1.4-4.1L6.5 12l4.1-1.4z" fill="#5b3f12"/></svg>';
export { ICON };

/* ── /next: two scenes are never seen blended. A station comes in and goes out through one solid colour (the scene's
   bar colour): the scene on screen fades to it, the next scene is put under it at once, the colour fades away. The
   scene hosts themselves have no opacity transition (chamber.css): they cut ── */
const CUT_IN = 200, CUT_OUT = 220;
let cutEl = null, cutGen = 0;
const frame2 = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
function cutNode(parent) {
  if (!cutEl || !cutEl.isConnected) {
    cutEl = document.createElement("div"); cutEl.className = "ch-cut"; cutEl.setAttribute("aria-hidden", "true");
    cutEl.style.cssText = "position:fixed;inset:0;z-index:29;pointer-events:none;opacity:0;";
  }
  if (parent && cutEl.parentElement !== parent) parent.append(cutEl);
  else if (!cutEl.isConnected) document.body.append(cutEl);
  return cutEl;
}
export const cut = {
  /* the scene on screen fades to `colour`; resolves once the colour is fully opaque (the next scene may then go under it) */
  async cover(colour, parent, reduced) {
    const c = cutNode(parent), g = ++cutGen; c.style.background = colour || "#07050c";
    if (+c.style.opacity >= 1 || reduced) { c.style.transition = "none"; c.style.opacity = "1"; return; }
    c.style.transition = `opacity ${CUT_IN}ms linear`; void c.offsetWidth; c.style.opacity = "1";
    await new Promise((r) => setTimeout(r, CUT_IN));
    if (g === cutGen) { c.style.transition = "none"; c.style.opacity = "1"; }
    await frame2();   // one painted frame at full colour before anything is swapped under it
  },
  /* the colour fades away over what is now under it */
  async reveal(reduced) {
    const c = cutNode(null), g = ++cutGen;
    if (reduced) { c.style.transition = "none"; c.style.opacity = "0"; return; }
    c.style.transition = `opacity ${CUT_OUT}ms linear`; void c.offsetWidth; c.style.opacity = "0";
    await new Promise((r) => setTimeout(r, CUT_OUT));
    if (g === cutGen) c.style.transition = "none";
  },
};

/* ── the price at a ritual's start (one small gold coin and the number under the moons), or "free today"; nothing for
   a reading already paid for, an always-free one, or when the server's charging is off. All from B.Wallet (the
   server's prices). A short balance dims it; a tap then opens the "not enough coins" parchment. ── */
/* the tap in the room: a scene's host laid out now, unseen (visibility hidden: no paint, no touch), while the room only
   glows and before the walk moves; its show() then has nothing heavy left (perf: the stutter mid-walk was that work) */
export function primer(host, lv, place) {
  let on = false;
  return {
    get on() { return on; },
    async prime() {
      if (!host.hidden || on) return; on = true; const ok = await lv.ready; if (!on || !host.hidden) return;
      host.style.visibility = "hidden"; host.hidden = false; lv.prime(); if (ok) place();
    },
    take() { const was = on; on = false; host.style.visibility = ""; return was; },   // show() (or hide()): the host is the scene's again
  };
}

export function priceTag({ B, T, host, onShort }) {
  const tag = B.el("button", "x2-price"); tag.type = "button"; tag.hidden = true; host.append(tag);
  let item = null;
  function sync() {
    const g = item && B.Wallet ? B.Wallet.tag(item) : null; tag.hidden = !g; if (!g) return;
    tag.classList.toggle("free", !!g.free); tag.classList.toggle("short", !!g.short);
    if (g.free) { tag.textContent = T("x2_free"); tag.setAttribute("aria-label", T("x2_free")); }
    else { tag.innerHTML = `${ICON.coin}<b>${g.price}</b>`; tag.setAttribute("aria-label", T("x2_coinsAria", { n: g.price })); }
  }
  tag.addEventListener("click", () => { const g = item && B.Wallet.tag(item); if (g && g.short && onShort) { B.haptic.tap(); onShort({ item, price: g.price, balance: (B.S.user && B.S.user.coins) || 0, missing: g.missing }); } });
  document.addEventListener("astro:wallet", sync);
  return { el: tag, sync, set(i) { item = i; sync(); }, get item() { return item; } };
}

/* ── "not enough coins": Medea's parchment over the station. What is missing, the free ways to earn (the chest, an
   invite, the quests, a story share), and the coin packs and Medea's Circle, both "coming soon" (nothing to buy yet).
   The server's wallet gives every number. ── */
export function needCoins({ B, T, host, play }) {
  const el = B.el, sec = el("section", "x2-need"); sec.setAttribute("role", "dialog"); sec.setAttribute("aria-modal", "true"); host.append(sec);
  let need = null, joined = false;
  const openLink = (url) => { try { if (B.tg && B.tg.openTelegramLink && /^https:\/\/t\.me\//.test(url)) return B.tg.openTelegramLink(url); } catch {} window.open(url, "_blank", "noopener"); };
  const goTo = (id) => { close(); document.dispatchEvent(new CustomEvent("astro:open", { detail: id })); };
  function btn(label, f) { const b = el("button", "x2-way-btn", label); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(b); }); return b; }
  function row(label, gain, action) {
    const li = el("li", "x2-way"); li.append(el("span", "x2-way-txt", label), el("b", "x2-way-gain", gain)); if (action) li.append(action); return li;
  }
  const doneMark = () => { const d = el("span", "x2-way-done", "✓"); d.setAttribute("aria-label", T("x2_nc_done")); return d; };
  async function claim(id, b) {
    b.disabled = true;
    try { await B.api("POST", `/api/quests/${id}/claim`); await B.Wallet.refresh(); render(); }
    catch (e) { b.disabled = false; B.toast(e.code === "not_ready" ? T(id === "channel" ? "x2_nc_notyet" : "x2_nc_fillFirst") : B.errText(e)); }
  }
  /* a pack: the server makes the invoice (it alone knows the price), Telegram's payment sheet opens, and when it says paid
     the wallet is read until the coins show (the bot credits them a moment after the payment) */
  async function buy(k, b) {
    if (b.disabled) return; b.disabled = true; B.haptic.tap();
    try {
      const open = B.tg && B.tg.openInvoice ? (l, cb) => B.tg.openInvoice(l, cb) : B.S.demo ? (l, cb) => cb("paid") : null;   // the demo "pays" at once
      if (!open) throw new Error("no invoice support");
      const inv = await B.api("POST", "/api/stars/invoice", { pack: k.id }), before = (B.Wallet.w && B.Wallet.w.balance) || 0;
      open(inv.link, async (status) => {
        b.disabled = false;
        if (status === "paid") { B.haptic.ok(); B.toast(T("x2_nc_paid"));
          for (let i = 0; i < 8; i++) { await new Promise((r) => setTimeout(r, 1500)); await B.Wallet.refresh(); if ((B.Wallet.w.balance || 0) > before) break; }
          if (sec.classList.contains("on")) render(); }
        else if (status === "failed") B.toast(T("x2_nc_payFail"));
      });
    } catch (e) { b.disabled = false; B.toast(T("x2_nc_payFail")); }
  }
  function render() {
    const w = B.Wallet.w, earn = w.earn || {}, bal = (B.S.user && B.S.user.coins) || 0, price = need.price || 0, missing = Math.max(0, price - bal);
    const ink = el("div", "ch-parch ch-ink x2-need-ink");
    if (need.price != null) {   // /next: opened from the room panel's packs slot there is no reading to pay for
      ink.append(el("p", "x2-need-say", T("x2_nc_need", { price, balance: bal })));
      const miss = el("p", "x2-need-miss"); miss.innerHTML = ICON.coin; miss.append(missing ? T("x2_nc_more", { n: missing }) : T("x2_nc_enough")); ink.append(miss);
    }
    ink.append(el("h4", "x2-need-h", T("x2_nc_free")));
    const ul = el("ul", "x2-ways"), ch = earn.chest || {};
    ul.append(row(T("x2_nc_chest"), `+${ch.min || 10}–${ch.max || 25}`, ch.available === false ? el("span", "x2-way-done", T("x2_nc_chestDone")) : btn(T("x2_nc_open"), () => goTo("gift"))));
    if (earn.invite) ul.append(row(T("x2_nc_invite"), `+${earn.invite.reward}`, btn(T("x2_nc_inviteBtn"), () =>
      openLink(`https://t.me/share/url?url=${encodeURIComponent(earn.invite.link)}&text=${encodeURIComponent(T("x2_nc_inviteText"))}`))));
    for (const q of earn.quests || []) {
      const act = q.done ? doneMark() : q.id === "profile" ? (q.ready ? btn(T("x2_nc_collect"), (b) => claim("profile", b)) : btn(T("x2_nc_fill"), () => goTo("profile")))
        : joined ? btn(T("x2_nc_collect"), (b) => claim(q.id, b)) : btn(T("x2_nc_join"), () => { joined = true; openLink(q.url); render(); });
      ul.append(row(T("x2_nc_q_" + q.id), `+${q.reward}`, act));
    }
    if (earn.share) ul.append(row(T("x2_nc_share"), `+${earn.share.reward}`, earn.share.available ? null : doneMark()));
    ink.append(ul);
    const soon = w.soon || {}, packs = el("div", "x2-packs"), st = w.stars || {};
    ink.append(el("h4", "x2-need-h", T("x2_nc_packs")), packs);
    if (st.enabled && (st.packs || []).length) {   // STARS_ENABLED on the server: the packs are real buttons
      for (const k of st.packs) { const pk = el("button", "x2-pack x2-buy"); pk.type = "button"; pk.innerHTML = ICON.coin;
        pk.append(el("b", null, String(k.coins)), el("small", null, `${k.stars} ★`)); pk.setAttribute("aria-label", T("x2_nc_buy", { coins: k.coins, stars: k.stars }));
        pk.addEventListener("click", () => buy(k, pk)); packs.append(pk); }
    } else {   // off: "coming soon" and nothing to press
      for (const k of soon.packs || []) { const pk = el("span", "x2-pack"); pk.innerHTML = ICON.coin; pk.append(el("b", null, String(k.coins)), el("small", null, `${k.stars} ★`)); packs.append(pk); }
      packs.append(el("i", "x2-soon", T("x2_soon")));
    }
    if (soon.circle) { const c = soon.circle, cp = el("div", "x2-circle");
      cp.append(el("b", null, T("x2_nc_circle")), el("span", null, T("x2_nc_circleLine", { coins: c.daily_coins, days: c.days })), el("small", null, `${c.stars} ★`), el("i", "x2-soon", T("x2_soon")));
      ink.append(cp); }
    const back = el("div", "t2-row"), bb = el("button", "t2-link", T("x2_nc_back")); bb.type = "button";
    bb.addEventListener("click", () => { B.haptic.tap(); close(); }); back.append(bb); ink.append(back);
    sec.replaceChildren(ink); requestAnimationFrame(() => ink.classList.add("on"));
  }
  function open(detail) { need = detail || {}; joined = false; render(); sec.scrollTop = 0; sec.classList.add("on"); if (play) play("page");
    B.Wallet.refresh().then(() => { if (sec.classList.contains("on")) render(); }); }
  function close() { if (!sec.classList.contains("on")) return false; sec.classList.remove("on"); if (play) play("page"); return true; }
  return { el: sec, open, close, get on() { return sec.classList.contains("on"); } };
}
const HAND = '<b class="t2-hdot"></b><svg class="t2-hring" viewBox="0 0 100 100"><circle cx="50" cy="50" r="44"/></svg>'
  + '<svg class="t2-hsvg" viewBox="0 0 64 80"><path d="M16 44V11a6 6 0 0 1 12 0v21c0-3 2.4-5 5-5s5 2 5 5v2c0-3 2.4-5 5-5s5 2 5 5v3c0-2.6 2.1-4.5 4.5-4.5S57 34.4 57 37v15c0 10.5-7.5 19-18.5 19h-5c-6.5 0-10.5-2.5-14.5-8L5.5 49c-1.9-2.7-1.3-6.2 1.3-7.7s6-.8 7.8 1.7z"/><path class="t2-hk" d="M28 32v6M38 34v5M48 37v4"/></svg>';
/* an error, said by her: the app's error codes to her lines (x2_e_*) */
const ERR = { ai_unavailable: "ai", ai_busy: "busy", ai_timeout: "busy", daily_quota: "quota", bad_photo: "photo", live_only: "live", too_large: "large", network: "net", slow_down: "slow", in_progress: "slow" };

export function createStation({ root, B, T, V, L, life, conn, sound, onClose, name, px, steps, done, hints = () => null, creatures = {}, errs = {}, price = () => null }) {
  const el = B.el, play = (n, o) => sound && sound.play(n, o);
  const host = el("div", `x2 x2-${name}`); host.id = "ch" + name[0].toUpperCase() + name.slice(1) + "2"; host.hidden = true;
  host.setAttribute("role", "dialog"); host.setAttribute("aria-modal", "true"); root.append(host);
  const lv = L.createLiving({ B, V, name, life, host, conn, camera: false, lazy: true });
  const touch = el("div", "t2-touch"), layer = el("div", "x2-layer"), say = el("p", "t2-say"), back = el("button", "t2-back");
  back.type = "button"; back.innerHTML = ICON.back; say.setAttribute("aria-live", "polite");
  host.append(touch, layer, say, back);
  const tip = el("p", "t2-tip"); tip.setAttribute("aria-hidden", "true"); host.append(tip);
  let tipT = 0;
  /* /next: the tip (a sign's name...) is measured and kept fully on screen, 10 px from each edge; too wide for one line
     it wraps; no room below its target it goes above */
  function showTip(node, text) { clearTimeout(tipT); tip.textContent = text; const r = node.getBoundingClientRect(), R = host.getBoundingClientRect(), M = 10;
    Object.assign(tip.style, { left: "0px", whiteSpace: "", maxWidth: R.width - 2 * M + "px" });   // measured at the left edge: its full width
    let w = tip.offsetWidth; if (tip.scrollWidth > w + 1 || w > R.width - 2 * M) { tip.style.whiteSpace = "normal"; w = tip.offsetWidth; }
    const h = tip.offsetHeight, cx = Math.max(M + w / 2, Math.min(R.width - M - w / 2, r.left + r.width / 2 - R.left));
    let top = r.bottom - R.top + 8; if (top + h > R.height - M) top = Math.max(M, r.top - R.top - 8 - h);
    Object.assign(tip.style, { left: cx + "px", top: top + "px" }); tip.classList.add("on"); L.clampTip(tip); }
  function hideTip(ms = 0) { clearTimeout(tipT); tipT = setTimeout(() => tip.classList.remove("on"), ms); }

  /* ── places: the painting's units to the screen (the station lays its things on the painting) ── */
  const placers = [];
  const box = () => lv.box;
  const at = (x, y) => { const b = lv.box; return { x: b.ax + x * b.aw, y: b.ay + y * b.ah }; };   // in the station's own box
  const wpx = (w) => w * lv.box.aw;
  function place() {
    const b = lv.box; if (!b.aw) return; const J = lv.json || {}, W = host.clientWidth, H = host.clientHeight;
    const z = J.say || { x: .03, y: .06, w: .3 };   // her lines: never over her face
    Object.assign(say.style, { left: Math.max(16, b.ax + b.aw * z.x) + "px", top: Math.max(b.ay + b.ah * z.y, L.safeTop() + 64) + "px", width: Math.min(W - 32, b.aw * z.w) + "px" });
    for (const f of placers) f(b, J, W, H);
  }
  addEventListener("resize", () => { if (!host.hidden) requestAnimationFrame(place); });

  /* ── her voice: a whisper ── */
  let sayT = [], sayGen = 0;
  function speak(key, vars) {
    const lines = T(key, vars).split("|").map((x) => x.trim()).filter(Boolean), g = ++sayGen, old = [...say.children];
    sayT.forEach(clearTimeout); sayT = []; old.forEach((n) => n.classList.add("off"));
    const later = (ms, f) => sayT.push(setTimeout(() => { if (g === sayGen) f(); }, ms));
    let t = old.length ? 520 : 0;
    later(t, () => old.forEach((n) => n.remove()));
    lines.forEach((text, i) => {
      if (i >= 2) { later(t, () => { const n = say.querySelector(".t2-line:not(.off)"); if (n) n.classList.add("off"); }); t += 560; }
      later(t, () => say.append(el("span", "t2-line", text))); t += 1500;
    });
    later(t + 4200, () => [...say.children].forEach((n) => n.classList.add("off")));
  }
  function hush() { sayGen++; sayT.forEach(clearTimeout); sayT = []; say.replaceChildren(); }

  let state = "off";
  function setState(s) { state = s; host.dataset.state = s; moonsTo(s); hideHint(); hintLater(); tag.set(price(s)); }

  /* ── the price at the ritual's start (the station's price(state) names the item); "not enough coins" ── */
  const need = needCoins({ B, T, host, play });
  const tag = priceTag({ B, T, host, onShort: (d) => need.open(d) });

  /* ── the moons, new to full, one per step ── */
  const moons = el("div", "t2-moons"); moons.setAttribute("aria-hidden", "true"); host.append(moons);
  steps.forEach((k, i) => {
    const f = steps.length > 1 ? i / (steps.length - 1) : 1, m = el("i", "t2-moon"); m.dataset.k = k;
    const lit = f === 1 ? '<circle class="l" cx="12" cy="12" r="9"/>' : f ? '<path class="l" d="M12 3A9 9 0 0 1 12 21A0 9 0 0 1 12 3Z"/>' : "";
    m.innerHTML = `<svg viewBox="0 0 24 24"><circle class="o" cx="12" cy="12" r="9"/>${lit}</svg>`; moons.append(m);
  });
  function moonsTo(s) { const n = done[s] || 0; [...moons.children].forEach((m, i) => m.classList.toggle("done", i < n)); }
  let moonT = 0;
  moons.addEventListener("pointerdown", (e) => { const m = e.target.closest(".t2-moon"); if (!m) return; clearTimeout(moonT);
    moonT = setTimeout(() => { B.haptic.tap(); showTip(m, T(`${px}_s_${m.dataset.k}`)); }, 480); });
  for (const ev of ["pointerup", "pointercancel", "pointerleave"]) moons.addEventListener(ev, () => { clearTimeout(moonT); hideTip(1400); });
  moons.addEventListener("contextmenu", (e) => e.preventDefault());

  /* ── the ghost hand ── */
  const RITUALS = `astro.${px}Rituals`, teaching = () => (+B.store.get(RITUALS) || 0) < 3;
  const hint = el("div", "t2-hint"), hand = el("i", "t2-hand"), hcap = el("p", "t2-hcap"); hint.setAttribute("aria-hidden", "true");
  hand.innerHTML = HAND; hint.append(hand, hcap); host.append(hint);
  let hintT = 0, hintOn = null, finger = false;
  const typing = () => { const a = document.activeElement; return !!a && host.contains(a) && /^(TEXTAREA|INPUT)$/.test(a.tagName); };
  function hintLater(ms) {
    clearTimeout(hintT); const h = !host.hidden && hints(state); if (!h) return;
    hintT = setTimeout(showHint, ms != null ? ms : h.wait || (teaching() ? 1500 : 5000));
  }
  function showHint() {
    const h = !host.hidden && hints(state);
    if (!h || finger || typing() || scroll.classList.contains("on")) return;
    const at2 = h.at.filter((n) => n && n.isConnected && n.getClientRects().length); if (!at2.length) return;
    hintOn = { ...h, at: at2, n: 0 }; hcap.textContent = T(h.k); hint.classList.add("on"); demo();
  }
  function demo() {
    const h = hintOn; if (!h) return;
    if (h.n >= h.at.length * 3) { hideHint(); return hintLater(h.wait || 5000); }
    const node = h.at[h.n++ % h.at.length], r = node.getBoundingClientRect(), Rr = host.getBoundingClientRect();
    const x = r.left + r.width / 2 - Rr.left, y = r.top + r.height * (h.fy || .5) - Rr.top, cy = h.up || y + 66 > Rr.height - 26 ? r.top - Rr.top - 30 : y + 66;
    Object.assign(hand.style, { left: x + "px", top: y + "px" }); const hw = hcap.offsetWidth / 2 + 10; Object.assign(hcap.style, { left: Math.max(hw, Math.min(Rr.width - hw, x)) + "px", top: cy + "px" });   // the words stay on the screen
    hand.className = "t2-hand"; void hand.offsetWidth; hand.className = "t2-hand g-" + h.g;
  }
  hand.addEventListener("animationend", (e) => { if (e.target === hand) demo(); });
  function hideHint() { clearTimeout(hintT); hintOn = null; hint.classList.remove("on"); hand.className = "t2-hand"; }
  host.addEventListener("pointerdown", () => { finger = true; hideHint(); }, true);
  for (const ev of ["pointerup", "pointercancel"]) host.addEventListener(ev, () => { finger = false; hintLater(teaching() ? 3000 : 5000); }, true);
  host.addEventListener("keydown", () => { hideHint(); hintLater(5000); }, true);
  const ritual = () => B.store.set(RITUALS, String((+B.store.get(RITUALS) || 0) + 1));   // a ritual completed

  /* ── the reading on a scroll (the tarot's) ── */
  const scroll = el("section", "t2-scroll x2-scroll"); host.append(scroll);
  let onRolled = null;
  function openScroll(nodes, { again, againKey, reward } = {}) {
    const ink = el("div", "ch-parch ch-ink t2-ink"); ink.append(...[].concat(nodes));
    if (again) { const row = el("div", "t2-row"), b = el("button", "t2-link", T(againKey || "x2_again")); b.type = "button";
      b.addEventListener("click", () => { B.haptic.tap(); closeScroll(); again(); }); row.append(b); ink.append(row); }
    const n = reward && reward.coins_earned, spent = reward && reward.charged;
    if (n > 0) ink.prepend(glint(n));
    else if (spent > 0) ink.prepend(spentMark(spent));   // a paid reading: a quiet ink mark, no fanfare
    scroll.replaceChildren(ink); scroll.scrollTop = 0; hideHint();
    scroll.classList.add("on"); play("page"); setTimeout(() => ink.classList.add("on"), 450);
  }
  function closeScroll() {
    if (!scroll.classList.contains("on")) return false;
    scroll.classList.remove("on"); play("page"); if (onRolled) onRolled(); hintLater(); return true;
  }
  function glint(n) { const g = el("span", "t2-glint", `+${n}`); g.setAttribute("aria-label", `+${n} $AST`); return g; }
  function spentMark(n) { const g = el("span", "t2-spent", `−${n}`); g.setAttribute("aria-label", T("x2_coinsAria", { n: -n })); return g; }

  /* ── an error: she says it kindly; an inked "try again" on a scrap of parchment ── */
  const scrap = el("button", "x2-retry"); scrap.type = "button"; host.append(scrap);
  let retryFn = null;
  scrap.addEventListener("click", () => { B.haptic.tap(); const f = retryFn; calmError(); if (f) f(); });
  function oops(e, retry) {
    if (e && e.code === "not_enough_coins") { calmError(); speak("x2_e_coins"); need.open(e.detail); return "coins"; }   // her parchment, not an error
    const k = ERR[e && e.code] || (e && e.status === 401 ? "auth" : "gen");
    speak(errs[k] || "x2_e_" + k); try { B.haptic.err(); } catch {}
    retryFn = retry || null; scrap.textContent = T("x2_retry"); scrap.classList.toggle("on", !!retry);
    return k;
  }
  function calmError() { retryFn = null; scrap.classList.remove("on"); }

  /* ── a photo (the cup, the face): a parchment with a camera and a gallery, their names under them, the privacy line.
     The app's own way (B.Cam: the live camera with its guide where it can, else the phone's camera; B.prepPhoto: upright,
     at most 1280 px, JPEG); onBlob gets the photo, used once and dropped ── */
  function photoParch({ facing, shape, hint, cam = "camera", onBlob, live = null }) {
    const p = el("div", "x2-parch x2-photo"), row = el("div", "x2-picks"), note = el("p", "x2-note");
    const take = el("button", "x2-pick"), gal = el("button", "x2-pick"), camIn = el("input"), galIn = el("input");
    take.type = gal.type = "button"; take.innerHTML = ICON[cam] + "<span></span>"; gal.innerHTML = ICON.gallery + "<span></span>";
    for (const i of [camIn, galIn]) { i.type = "file"; i.accept = "image/*"; i.hidden = true; }
    camIn.setAttribute("capture", facing);
    /* live: the app's live camera only, its frames checked on the phone by `live(c)` (the aura selfie: a head turn, liveness.js);
       no gallery, no phone-camera file picker, nothing else can put a photo in; without a live camera a kind refusal */
    if (live) row.append(take); else row.append(take, gal);
    p.append(row, note); if (!live) p.append(camIn, galIn); host.append(p);
    let busy = false;
    async function accept(file, meta) {
      if (busy) return; busy = true;
      try { const b = live ? file : await B.prepPhoto(file); onBlob(b, meta); } catch { oops({ code: "bad_photo" }); }
      busy = false;
    }
    const native = () => camIn.click(), gallery = () => galIn.click();
    take.addEventListener("click", async () => { B.haptic.tap(); calmError();
      if (live) {
        if (!B.Cam || !B.Cam.supported()) return void oops({ code: "live_only" });
        const shot = await B.Cam.open({ facing, shape, hint, run: live }); if (shot) accept(shot, B.Cam.meta); return;
      }
      if (!B.Cam || !B.Cam.supported()) return native();
      const shot = await B.Cam.open({ facing, shape, hint, native, gallery }); if (shot) accept(shot); });
    if (!live) {
      gal.addEventListener("click", () => { B.haptic.tap(); calmError(); gallery(); });
      for (const i of [camIn, galIn]) i.addEventListener("change", () => { const f = i.files && i.files[0]; i.value = ""; if (f) accept(f); });
    }
    return { el: p, take, gal,
      setTexts() { take.lastChild.textContent = T(px + "_cam"); gal.lastChild.textContent = T(px + "_gal"); take.setAttribute("aria-label", T(px + "_cam"));
        gal.setAttribute("aria-label", T(px + "_gal")); note.textContent = T(live ? "photoPrivacyLive" : "photoPrivacy") + " ";
        const a = el("a", "x2-note-link"); a.href = `${location.origin}/privacy?lang=${(B.S && B.S.lang) || "en"}`; a.textContent = T("privacyLink");
        a.addEventListener("click", (e) => { e.preventDefault(); try { if (B.tg && B.tg.openLink) return B.tg.openLink(a.href); } catch {} window.open(a.href, "_blank", "noopener"); });
        note.append(a); } };
  }

  /* ── her, and the creatures: a tap on her, a whisper; the raven caws; the station's own creatures ── */
  let whisper = 0, lastWhisper = 0;
  touch.addEventListener("click", (e) => {
    const p = lv.toArt(e.clientX, e.clientY), h = lv.hitAt(p.x, p.y); if (!h) return;
    if (h.id === "woman") { if (performance.now() - lastWhisper < 1200) return; lastWhisper = performance.now(); speak(`${px}_whisper${whisper++ % 3 + 1}`); play("breath"); }
    else if (creatures[h.id]) creatures[h.id](h);
    else if (h.id === "raven") play("raven", { gain: .5, pan: .5 });
  });

  /* ── the interface main.js expects ── */
  /* focus: a station takes it when it opens (keyboard and screen readers land inside) and gives it back to what had it */
  let giveBack = null;
  const takeFocus = (h) => { const prev = document.activeElement; h.tabIndex = -1; try { h.focus({ preventScroll: true }); } catch {}
    giveBack = () => { if (prev && prev !== document.body && prev.isConnected) { try { prev.focus({ preventScroll: true }); } catch {} } giveBack = null; }; };
  function face({ onShow, onHide, back: own = () => false, setTexts: texts = () => {}, extra = {} }) {
    const setTexts = () => { host.setAttribute("aria-label", T("st_" + name)); back.setAttribute("aria-label", T("toRoom")); texts(); };
    const goBack = () => (need.close() || closeScroll() || own());
    back.addEventListener("click", () => { B.haptic.tap(); if (!goBack()) onClose(); });
    lv.ready.then((ok) => { if (ok) place(); });
    setTexts();
    const pre = primer(host, lv, place);
    let turn = 0;   // show/hide in flight: a later one wins
    const api = {
      el: host, ready: lv.ready, setTexts, living: lv,
      get state() { return state; }, get open() { return !host.hidden && !pre.on; }, get hint() { return hintOn && hintOn.k; },
      get scrollOpen() { return scroll.classList.contains("on"); },
      prime: pre.prime,
      async show() {
        if (!host.hidden && !pre.take()) return; host.hidden = false; lv.show(); await lv.ready; place();
        if (sound && sound.setScene) sound.setScene(name);
        if (B.Wallet) B.Wallet.refresh();   // today's free uses and prices, fresh for the badge
        await onShow();
        const my = ++turn;
        await cut.cover(lv.bar, host.parentElement, B.reduced);   // the zoomed room fades to the bar colour
        if (my !== turn) return;   // Back already
        host.classList.add("on");   // at once, under the colour
        await cut.reveal(B.reduced);   // the station comes out of the colour
        if (my !== turn) return;
        lv.go();   // her video only now, once it can play on: nothing decodes during the walk or the fade
        takeFocus(host);
        hintLater();
      },
      back: goBack,
      /* under: shows the room (main.js), called once the colour covers the station */
      async hide(under) {
        if (host.hidden) { if (under) under(); return; }
        const my = ++turn, seen = !pre.take();   // only primed (laid out unseen): nothing to fade
        if (sound && sound.setScene) sound.setScene("room");
        hideTip(); hideHint(); hush(); calmError(); scroll.classList.remove("on"); need.close();
        if (onHide) onHide();
        if (seen) await cut.cover(lv.bar, host.parentElement, B.reduced);   // the station fades to its bar colour
        host.classList.remove("on"); host.hidden = true; lv.hide();
        if (under) under();   // the room, at once, under the colour
        if (giveBack) giveBack();
        if (seen && my === turn) await cut.reveal(B.reduced);   // then the room's own walk out, out of the colour
      },
      setLife(level) { lv.setLife(level); },
      dispose() { lv.dispose(); host.remove(); },
    };
    for (const [k, d] of Object.entries(Object.getOwnPropertyDescriptors(extra))) Object.defineProperty(api, k, d);
    return api;
  }

  return {
    el: host, lv, layer, say, play, speak, hush, setState, get state() { return state; }, place, onPlace: (f) => placers.push(f), at, wpx, box,
    showTip, hideTip, hintLater, hideHint, ritual, teaching, openScroll, closeScroll, onRolled: (f) => { onRolled = f; }, glint, oops, calmError, face, ICON, photoParch, need, priceTag: tag,
    get still() { return B.reduced || lv.life === "static"; },
  };
}

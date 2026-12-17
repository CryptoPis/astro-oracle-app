/* Medea's New Year chest (the season: 20 December .. 14 January; app/api/newyear.py). Its scene is the chest's own filmed
   loop (gift-a: Medea in her gold mask, golden sparks rising from the open chest like fireworks) with snow drawn over it
   and "2027" in gold above the chest. The parchment is the chest's contents:
     menu     her line; the year's seven gifts as buttons: my year's horoscope, twelve cards, a wish to Medea, my year
              number, the Chinese year, the New Year gift (+100, once), a New Year card to share; the doubled invite
     horo     the year month by month (GET /api/newyear/horoscope): each month's sky (computed) and her words; another sign
     cards    twelve cards, one per month (POST /api/newyear/tarot): free in the season, the same cards all year
     wish     a wish sealed until 1 January (PUT /api/newyear/wish); from 1 January: opened, with her answer
     num      the personal year number (GET /api/newyear/number)
     chinese  the coming Chinese year (2027: the Fire Goat from 6 February) and my outlook; the Chinese station for more
   No birth date: she asks for it where it is needed (the app's birth-date sheet). For entertainment only.
   Moons: year, cards, wish. */

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { menu: 0, think: 0, ask: 0, horo: 1, num: 1, chinese: 1, gift: 1, cards: 2, wish: 3 };
  let gen = 0, T0 = [], st = null, horo = {}, spread = null, num = null;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "newyear", px: "ny", steps: ["year", "cards", "wish"], done: DONE,
    price: (s) => (s === "cards" && st && st.tarot && !st.tarot.done && !st.tarot.free ? "tarot_year" : null) });
  const host = S.el, play = S.play;

  /* ── the light: snow falling over the whole scene, the chest's glow breathing, a burst when something opens ── */
  let P = { chest: { x: .6, y: .7 }, r: .22 };
  let flash = -1e9;
  const flakes = Array.from({ length: life === "full" ? 90 : 50 }, () => ({ x: Math.random(), y: Math.random(), r: .6 + Math.random() * 1.9,
    v: .018 + Math.random() * .04, w: Math.random() * 6.28, s: .4 + Math.random() * .8 }));
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    const br = still ? 1 : .9 + .1 * Math.sin(t * 1.6), fl = Math.max(0, 1 - (performance.now() - flash) / 2200);
    const R = P.r * aw * (1 + .7 * fl) * br; c.globalAlpha = Math.min(1, .25 + .55 * fl);
    c.drawImage(SP.light, P.chest.x * aw - R, P.chest.y * ah - R * .7, R * 2, R * 1.4);
    for (const f of flakes) {
      const y = still ? f.y : (f.y + t * f.v) % 1.05, x = f.x + (still ? 0 : Math.sin(t * f.s + f.w) * .012), r = f.r * (aw / 390);
      c.globalAlpha = .35 + .4 * (f.r / 2.5); c.drawImage(SP.star, x * aw - r * 2, (y - .03) * ah - r * 2, r * 4, r * 4);
    }
    c.globalAlpha = 1;
  });

  const big = el("p", "ny-big"), parch = el("div", "x2-parch ny-parch"), ask = el("button", "x2-retry ny-ask");
  ask.type = "button"; big.setAttribute("aria-hidden", "true");
  host.append(big, parch, ask);
  S.onPlace((b, J, W) => {
    if (J.light) P = J.light;
    const a = S.at(.5, .1); Object.assign(big.style, { left: a.x + "px", top: a.y + "px" });
    const pw = Math.min(W - 24, 370); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  const later = (ms, f) => { const my = gen; T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 250) : ms)); };
  const btn = (cls, key, f, vars) => { const b = el("button", cls, T(key, vars)); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(b); }); return b; };
  const back = () => btn("t2-link ny-back", "ny_back", menu);
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); parch.scrollTop = 0; }
  const months = () => T("ny_months").split("|");
  const year = () => (st && st.year) || 2027;
  const planet = (p) => (B.pname ? B.pname(p) : p), sign = (s) => (B.sname ? B.sname(s) : s), glyph = (s) => (B.g ? B.g(s) : "");
  const openLink = (url) => { try { if (B.tg && B.tg.openTelegramLink && /^https:\/\/t\.me\//.test(url) && !B.S.demo) return B.tg.openTelegramLink(url); } catch {} window.open(url, "_blank", "noopener"); };
  const burst = () => { flash = performance.now(); play("chime"); B.haptic.ok && B.haptic.ok(); };

  async function load() {
    const my = ++gen; let r;
    try { r = await B.api("GET", "/api/newyear"); } catch (e) { if (my !== gen) return; S.oops(e, load); return; }
    if (my !== gen) return;
    st = r; big.textContent = String(r.year); big.classList.add("on"); menu();
  }

  /* ── the chest's contents ── */
  function menu() {
    gen++; S.setState("menu"); S.calmError(); ask.classList.remove("on");
    const s = st.season || {}, nodes = [el("p", "ny-line", T(s.before ? "ny_intro" : "ny_introNew", { y: st.year }))];
    nodes.push(btn("c2-go", "ny_btnHoro", () => openHoro()), btn("c2-go", st.tarot.done ? "ny_btnCardsSeen" : "ny_btnCards", openCards));
    nodes.push(btn("c2-go", st.wish.opened ? "ny_btnWishOpen" : "ny_btnWish", openWish));
    const row = el("div", "c2-btns ny-row");
    row.append(btn("c2-mini", "ny_btnNum", openNum), btn("c2-mini", "ny_btnChinese", openChinese, { a: (st.chinese_year || {}).animal_name || "" }));
    nodes.push(row);
    if (st.gift.available) nodes.push(btn("c2-go ny-gift", "ny_btnGift", claimGift, { n: st.gift.amount }));
    nodes.push(btn("c2-mini ny-share", "ny_btnShare", shareCard));
    const inv = st.invite || {};
    if (inv.boosted) { nodes.push(el("p", "c2-h", T("ny_inviteH")), el("p", "ny-note", T("ny_invite", { a: inv.inviter, b: inv.new })), btn("c2-mini", "ny_inviteBtn", invite)); }
    nodes.push(el("p", "ny-note", T("ny_note")));
    show(nodes); S.speak(s.before ? "ny_hello" : "ny_helloNew");
  }

  /* ── no birth date: she asks; the app's sheet; then the same way on ── */
  function needDate(then) {
    S.setState("ask"); S.speak("ny_needDate"); parch.classList.remove("on"); ask.textContent = T("ny_addDate"); ask.classList.add("on");
    ask.onclick = () => {
      B.haptic.tap(); ask.classList.remove("on"); if (!B.showOnboarding) return;
      B.showOnboarding({ canClose: true }); const my = gen;
      const wait = setInterval(() => { if (B.S.onboarding) return; clearInterval(wait); if (my !== gen || host.hidden) return;
        if (B.S.user && B.S.user.birth_date) { st = null; load().then(() => st && then()); } else menu(); }, 400);
    };
    const tail = btn("t2-link ny-back", "ny_back", menu); show([el("p", "ny-line", T("ny_needDateLine")), tail]);
  }

  /* ── the year's horoscope, month by month ── */
  async function openHoro(sg) {
    sg = sg || (st.me && st.me.sign);
    if (!sg) return pickSign();
    const my = ++gen; S.calmError(); parch.classList.remove("on"); S.setState("think"); S.speak("ny_think"); play("page");
    let r; try { r = horo[sg] || await B.api("GET", `/api/newyear/horoscope?sign=${encodeURIComponent(sg)}`); }
    catch (e) { if (my !== gen) return; if (e.code === "needs_birth_date") return needDate(openHoro); menu(); S.oops(e, () => openHoro(sg)); return; }
    if (my !== gen) return;
    horo[sg] = r; burst(); S.setState("horo"); S.ritual(); S.speak("ny_horoSay");
    const M = months(), nodes = [el("p", "ny-title", `${glyph(r.sign)} ${sign(r.sign)} · ${r.year}`), el("p", "ny-sub", r.title || ""),
      el("p", "ny-text", r.overview || ""), el("p", "c2-h", T("ny_love")), el("p", "ny-text", r.love || ""),
      el("p", "c2-h", T("ny_career")), el("p", "ny-text", r.career || ""), el("p", "c2-h", T("ny_monthByMonth"))];
    for (const m of r.months) {
      const box = el("div", "ny-month"), head = el("p", "ny-mhead");
      head.append(el("b", null, M[m.month - 1] || String(m.month)), el("span", "ny-stars", "★".repeat(m.score) + "☆".repeat(5 - m.score)));
      head.lastChild.setAttribute("aria-label", T("ny_score", { n: m.score }));
      box.append(head);
      if (m.events && m.events.length) box.append(el("p", "ny-sky", m.events.map(skyLine).join(" · ")));
      if (m.text) box.append(el("p", "ny-text", m.text));
      nodes.push(box);
    }
    nodes.push(el("p", "ny-adv", r.advice || ""), btn("c2-mini", "ny_otherSign", pickSign), back(), el("p", "ny-note", T("ny_note")));
    later(500, () => show(nodes));
  }
  function skyLine(e) {
    const d = +e.date.slice(8, 10);
    if (e.kind === "ingress") return T("ny_ev_ingress", { d, p: planet(e.planet), s: sign(e.sign) });
    if (e.kind === "retro" || e.kind === "direct") return T("ny_ev_" + e.kind, { d, p: planet(e.planet) });
    return T(e.planet === "sun" ? "ny_ev_solar" : "ny_ev_lunar", { d, s: sign(e.sign) });
  }
  function pickSign() {
    gen++; S.setState("horo"); S.speak("ny_pickSign");
    const grid = el("div", "ny-signs");
    for (const s of B.SIGNS || []) { const b = el("button", "c2-mini ny-sign", `${glyph(s)} ${sign(s)}`); b.type = "button";
      b.addEventListener("click", () => { B.haptic.tap(); openHoro(s); }); grid.append(b); }
    show([el("p", "ny-line", T("ny_pickLine")), grid, back()]);
  }

  /* ── twelve cards, one per month ── */
  async function openCards() {
    const my = ++gen; S.calmError(); parch.classList.remove("on"); S.setState("cards");
    let r; try { r = spread || (await B.api("GET", "/api/newyear/tarot")).reading; } catch (e) { if (my !== gen) return; menu(); S.oops(e, openCards); return; }
    if (my !== gen) return;
    if (r) { spread = r; return cardsView(r); }
    S.speak("ny_cardsAsk");
    const t = st.tarot, note = t.free ? T("ny_cardsFree") : T("ny_cardsPrice", { n: t.price });
    show([el("p", "ny-line", T("ny_cardsIntro", { y: year() })), btn("c2-go", "ny_draw", drawCards), el("p", "ny-note", note), back()]);
  }
  async function drawCards(b) {
    if (b) b.disabled = true;
    const my = ++gen; S.calmError(); parch.classList.remove("on"); S.speak("ny_shuffle"); play("shuffle"); S.setState("think");
    let r; try { r = await B.api("POST", "/api/newyear/tarot"); }
    catch (e) { if (b) b.disabled = false; if (my !== gen) return; S.setState("cards"); S.oops(e, () => drawCards()); return; }
    if (my !== gen) return;
    spread = r; st.tarot.done = true;
    if (r.charge && r.charge.balance != null && B.setCoins) B.setCoins(r.charge.balance, true);
    later(900, () => { burst(); S.ritual(); cardsView(r); });
  }
  function cardsView(r) {
    S.setState("cards"); S.speak("ny_cardsSay");
    const M = months(), nodes = [el("p", "ny-title", T("ny_cardsTitle", { y: r.year })), el("p", "ny-text", r.synthesis || "")];
    for (const c of r.cards) {
      const row = el("div", "ny-card"), img = el("img"); img.alt = ""; img.loading = "lazy"; img.decoding = "async";
      img.src = (B.TAROT_IMG && B.TAROT_IMG[c.id]) || c.image_url; if (c.reversed) img.classList.add("rev");
      const txt = el("div", "ny-ctxt");
      txt.append(el("b", null, `${M[c.month - 1]} · ${c.title}${c.reversed ? " ↺" : ""}`), el("p", null, c.interpretation || ""));
      row.append(img, txt); nodes.push(row);
    }
    nodes.push(el("p", "ny-adv", r.advice || ""));
    if (B.shareButton) nodes.push(B.shareButton("newyear-cards", { label: T("ny_cardLabel", { y: r.year }), title: T("ny_cardsTitle", { y: r.year }),
      subtitle: r.cards.slice(0, 3).map((c) => c.title).join(" · ") + " …", text: r.advice || r.synthesis || "",
      images: r.cards.slice(0, 3).map((c) => (B.TAROT_IMG && B.TAROT_IMG[c.id]) || c.image_url) }));
    nodes.push(back());
    show(nodes);
  }

  /* ── the wish: sealed until 1 January ── */
  const w = el("textarea", "wc-in ny-in"); w.maxLength = 200; w.rows = 3;
  function openWish() {
    gen++; S.setState("wish"); S.calmError();
    const ws = st.wish || {};
    if (ws.opened) {
      S.speak("ny_wishOpened"); burst();
      return show([el("p", "ny-line", T("ny_wishOpenLine")), el("p", "wc-wish", `“${ws.text}”`), el("p", "ny-adv", ws.blessing || ""), back()]);
    }
    if (!ws.can_write) { S.speak("ny_wishLate"); return show([el("p", "ny-line", T("ny_wishClosed")), back()]); }
    if (ws.sealed) {
      S.speak("ny_wishSealedSay");
      return show([el("p", "ny-line", T("ny_wishSealed")), el("p", "wc-wish", `“${ws.text}”`),
        btn("c2-mini", "ny_wishRewrite", () => writeWish(ws.text)), back()]);
    }
    writeWish("");
  }
  function writeWish(text) {
    S.setState("wish"); S.speak("ny_wishAsk");
    w.value = text || ""; w.placeholder = T("ny_wishPh"); w.setAttribute("aria-label", T("ny_wishPh"));
    show([el("p", "ny-line", T("ny_wishIntro")), w, btn("c2-go", "ny_wishSeal", sealWish), el("p", "ny-note", T("ny_wishPrivate")), back()]);
  }
  async function sealWish(b) {
    const text = w.value.trim(); if (!text) { w.focus(); return; }
    const my = ++gen; b.disabled = true; w.blur();
    let r; try { r = await B.api("PUT", "/api/newyear/wish", { wish: text }); }
    catch (e) { b.disabled = false; if (my !== gen) return; if (/^ny_wish/.test(e.code || "")) return load(); S.oops(e, () => sealWish(b)); return; }
    if (my !== gen) return;
    st.wish = r; burst(); S.ritual(); play("candle"); openWish();
  }

  /* ── the personal year number ── */
  async function openNum() {
    if (!(st.me && st.me.personal_year)) return needDate(openNum);
    const my = ++gen; S.calmError(); parch.classList.remove("on"); S.setState("think"); S.speak("ny_think");
    let r; try { r = num || await B.api("GET", "/api/newyear/number"); }
    catch (e) { if (my !== gen) return; if (e.code === "needs_birth_date") return needDate(openNum); menu(); S.oops(e, openNum); return; }
    if (my !== gen) return;
    num = r; burst(); S.setState("num"); S.speak("ny_numSay", { n: r.personal_year });
    big.textContent = String(r.personal_year);
    const y = r.reading || {};
    later(600, () => show([el("p", "ny-title", T("ny_numTitle", { n: r.personal_year, y: r.year })), el("p", "ny-sub", y.theme || ""),
      el("p", "ny-text", y.text || ""), el("p", "ny-adv", y.advice || ""), el("p", "ny-note", T("ny_numHow")), back()]));
  }

  /* ── the coming Chinese year ── */
  function openChinese() {
    gen++; S.setState("chinese"); S.calmError();
    const cy = st.chinese_year, me = st.me, nodes = [el("p", "ny-title", `${cy.emoji} ${T("ny_cnYear", { e: cy.element_name, a: cy.animal_name })}`),
      el("p", "ny-text", T("ny_cnStarts", { d: cy.starts }))];
    if (me && me.animal) {
      nodes.push(el("p", "ny-text", T("ny_cnMine", { e: me.animal.element_name, a: me.animal.animal_name, m: me.animal.emoji })),
        el("p", "ny-adv", T("cn_" + me.outlook).replace("|", " ")));
      S.speak("cn_" + me.outlook);
    } else S.speak("ny_cnSay");
    nodes.push(btn("c2-go", "ny_cnMore", () => document.dispatchEvent(new CustomEvent("astro:open", { detail: "chinese" }))), back());
    show(nodes);
  }

  /* ── the New Year gift ── */
  async function claimGift(b) {
    const my = ++gen; b.disabled = true;
    let r; try { r = await B.api("POST", "/api/newyear/gift"); }
    catch (e) { b.disabled = false; if (my !== gen) return; if (e.code === "already_claimed" || e.code === "ny_season_over") { st.gift.available = false; return menu(); } S.oops(e, () => claimGift(b)); return; }
    if (my !== gen) return;
    st.gift.available = false; st.gift.claimed = true; burst(); S.ritual(); S.setState("gift");
    big.textContent = `+${r.coins_earned}`;
    if (B.setCoins) B.setCoins(r.balance, true); if (B.rewardToast) B.rewardToast(r.coins_earned);
    S.speak("ny_giftSay");
    later(1400, () => { big.textContent = String(st.year); menu(); });
  }

  /* ── a New Year card for a story ── */
  function shareCard() {
    gen++; S.setState("menu"); S.speak("ny_shareSay");
    const me = st.me, cy = st.chinese_year, parts = [];
    if (me) parts.push(`${glyph(me.sign)} ${sign(me.sign)}`, T("ny_cardNum", { n: me.personal_year }));
    parts.push(`${cy.emoji} ${cy.element_name} ${cy.animal_name}`);
    const text = (me && horo[me.sign] && horo[me.sign].advice) || T("ny_cardWish", { y: st.year });
    const nodes = [el("p", "ny-line", T("ny_shareLine"))];
    if (B.shareButton) nodes.push(B.shareButton("newyear", { label: T("ny_cardLabel", { y: st.year }), title: T("ny_cardTitle", { y: st.year }), subtitle: parts.join(" · "), text }));
    nodes.push(back());
    show(nodes);
  }
  function invite() {
    const inv = st.invite || {}; if (!inv.link) return;
    openLink(`https://t.me/share/url?url=${encodeURIComponent(inv.link)}&text=${encodeURIComponent(T("ny_inviteText", { y: st.year }))}`);
  }

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; parch.classList.remove("on"); ask.classList.remove("on"); }
  return S.face({
    async onShow() { calm(); if (st) { big.textContent = String(st.year); big.classList.add("on"); menu(); } await load(); },
    onHide() { calm(); big.classList.remove("on"); },
    back: () => { if (S.state !== "menu" && st) { if (S.state === "num" || S.state === "gift") big.textContent = String(st.year); menu(); return true; } return false; },
    setTexts() { w.placeholder = T("ny_wishPh"); w.setAttribute("aria-label", T("ny_wishPh")); if (st && S.state === "menu") menu(); },
  });
}

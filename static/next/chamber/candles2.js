/* Two candles (docs/TWO_CANDLES_PLAN.md): compatibility with a friend through a link. The scene is the room's own shelf by
   the hourglass, two candles before Medea (room2/candles: the filmed loop, scripts/next_media.json; each flame's glow is drawn here).
     intro    the inviter: her line, "Light mine"; below, the candles already sent (time left, send again, results)
     share    my candle burns (POST /api/candles): send the link in Telegram (t.me/share) or copy it; waiting for the friend
     invite   the friend came by startapp=c_<token> (main.js gives the token): "<name> lit a candle for you", "Light the second"
     result   both burn: the percent rises in gold between them; the parchment: both first names and signs, the pair's title
              and its short text, the deep reading (one of the two pays, both see it: POST .../deep)
     gone     the link burned out, was used, or is my own: she says so kindly; "light your own"
   Only first names and signs ever come from the server about the other person. Moons: light, send, both. */

const LEFT_H = (iso) => Math.max(0, Math.round((Date.parse(iso) - Date.now()) / 36e5));

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { hello: 0, intro: 0, share: 1, invite: 1, result: 3, deep: 3, gone: 0, ask: 0 };
  let main, gen = 0, cur = null, token = null, T0 = [];
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "candles", px: "c2", steps: ["light", "send", "both"], done: DONE,
    price: (s) => (s === "result" && cur && !cur.deep_owned ? "compat_pair" : null),
    hints: (s) => (s === "intro" ? { g: "tap", at: [main], k: "c2_h_light", up: true } : s === "invite" ? { g: "tap", at: [main], k: "c2_h_second", up: true } : null) });
  const host = S.el, play = S.play;

  /* the candles' own light (drawn on the scene's light canvas): a dim wick or a breathing flame each */
  let C = { a: { x: .317, y: .462 }, b: { x: .358, y: .462 }, r: .05 }, lit = [0, 0], aim = [0, 0], flash = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    for (let i = 0; i < 2; i++) {
      lit[i] += (aim[i] - lit[i]) * (still ? 1 : .06);
      const p = i ? C.b : C.a, k = lit[i], br = still ? 1 : .9 + .1 * Math.sin(t * (2.3 + i * .7)) + .04 * Math.sin(t * 7.1 + i);
      const fl = Math.max(0, 1 - (performance.now() - flash) / 1600), R = C.r * aw * (1.1 + 2.4 * k + 1.5 * fl) * br;
      c.globalAlpha = Math.min(1, .18 + .75 * k + .4 * fl); c.drawImage(SP.light, p.x * aw - R, p.y * ah - R * 1.15, R * 2, R * 2);
    }
    c.globalAlpha = 1;
  });

  /* the interface: the button between the candles (light / light the second); the percent; the parchment */
  main = el("button", "c2-main"); main.type = "button";
  const pct = el("p", "c2-pct"), parch = el("div", "x2-parch c2-parch"), ask = el("button", "x2-retry c2-ask");
  ask.type = "button"; pct.setAttribute("aria-live", "polite");
  host.append(main, pct, parch, ask);
  S.onPlace((b, J, W) => {
    if (J.candles) C = J.candles;
    const a = S.at(C.a.x, C.a.y), z = S.at(C.b.x, C.b.y), cx = (a.x + z.x) / 2, R = Math.max(30, S.wpx(C.r) * 2.2);
    Object.assign(main.style, { left: cx - R + "px", top: a.y - R * 1.1 + "px", width: R * 2 + "px", height: R * 2.2 + "px" });
    Object.assign(pct.style, { left: Math.max(70, cx) + "px", top: a.y - R * 1.8 + "px" });
    const w = Math.min(W - 24, 360); Object.assign(parch.style, { width: w + "px", left: (W - w) / 2 + "px" });
  });

  const later = (ms, f) => { const my = gen; T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 250) : ms)); };
  const openLink = (url) => { try { if (B.tg && B.tg.openTelegramLink && /^https:\/\/t\.me\//.test(url) && !B.S.demo) return B.tg.openTelegramLink(url); } catch {} window.open(url, "_blank", "noopener"); };
  const sign = (s) => (s ? `${s.emoji || ""} ${s.name}` : "");
  const btn = (cls, key, f) => { const b = el("button", cls, T(key)); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(); }); return b; };
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); }
  function hideParch() { parch.classList.remove("on"); }

  /* ── the inviter: intro and the candles already sent ── */
  async function intro() {
    gen++; token = null; cur = null; aim = [0, 0]; pct.classList.remove("on"); main.hidden = false; main.dataset.k = "light";
    main.setAttribute("aria-label", T("c2_light")); S.setState("intro"); S.speak("c2_hello");
    const top = [el("p", "c2-line", T("c2_intro")), btn("c2-go", "c2_light", light)];
    show(top);
    let r = null; try { r = await B.api("GET", "/api/candles"); } catch { return; }
    if (S.state !== "intro") return;
    const list = (r.pairs || []).slice(0, 5);
    if (list.length) show([...top, el("p", "c2-h", T("c2_mine")), ...list.map(row)]);
  }
  function row(p) {
    const r = el("div", "c2-row"), who = p.other && p.other.first_name;
    if (p.status === "joined") {
      const b = el("button", "c2-item", `✦ ${who || T("c2_friend")} · ${p.percent}%`); b.type = "button";
      b.addEventListener("click", () => { B.haptic.tap(); openPair(p.token); }); r.append(b);
    } else if (p.status === "open" && p.role === "inviter") {
      r.append(el("span", "c2-wait", T("c2_left", { h: LEFT_H(p.expires_at) })), btn("c2-mini", "c2_send", () => send(p.link)), btn("c2-mini dim", "c2_cancel", async () => {
        try { await B.api("DELETE", `/api/candles/${p.token}`); } catch {} intro(); }));
    } else r.append(el("span", "c2-wait", T(p.status === "expired" ? "c2_burned" : "c2_waitFriend")));
    return r;
  }

  /* ── a) my candle: POST /api/candles, then send ── */
  async function light() {
    if (S.state !== "intro") return;
    if (!(B.S.user && B.S.user.birth_date)) return needDate(light);
    const my = ++gen; S.calmError(); aim = [.6, 0]; play("candle"); main.disabled = true;
    let r; try { r = await B.api("POST", "/api/candles"); } catch (e) { main.disabled = false; if (my !== gen) return; aim = [0, 0];
      if (e.code === "candles_open_limit") { S.speak("c2_limit"); return; } if (e.code === "needs_birth_date") return needDate(light); S.oops(e, light); return; }
    finally { main.disabled = false; }
    if (my !== gen) return;
    flash = performance.now(); aim = [1, 0]; B.haptic.ok && B.haptic.ok(); token = r.token; share(r);
  }
  function share(r) {
    main.hidden = true; S.setState("share"); S.speak("c2_lit"); S.ritual();
    const line = el("p", "c2-link", r.link.replace(/^https:\/\//, ""));
    const btns = el("div", "c2-btns"); btns.append(btn("c2-go", "c2_send", () => send(r.link)), btn("c2-mini", "c2_copy", () => copy(r.link)));
    show([el("p", "c2-line", T("c2_shareLine")), line, btns, el("p", "c2-note", T("c2_left", { h: LEFT_H(r.expires_at) })), btn("t2-link c2-back", "c2_toList", intro)]);
  }
  function send(link) { openLink(`https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(T("c2_shareText"))}`); }
  async function copy(link) {
    try { await navigator.clipboard.writeText(link); } catch { const i = el("textarea"); i.value = link; host.append(i); i.select(); try { document.execCommand("copy"); } catch {} i.remove(); }
    B.toast ? B.toast(T("c2_copied")) : S.speak("c2_copied");
  }

  /* ── b) the friend's side: a token from the link ── */
  async function openPair(tok) {
    const my = ++gen; token = tok; hideParch(); pct.classList.remove("on"); main.hidden = true; S.setState("hello");
    let r; try { r = await B.api("GET", `/api/candles/${tok}`); }
    catch (e) { if (my !== gen) return; return e.status === 404 || e.status === 410 ? gone("c2_gone") : S.oops(e, () => openPair(tok)); }
    if (my !== gen) return;
    if (r.mine && r.status === "joined") return result(r, false);
    if (r.mine && r.role === "inviter" && r.status === "open") { aim = [1, 0]; return share(r); }
    if (r.mine) return gone("c2_gone");
    cur = r; aim = [1, 0]; main.hidden = false; main.dataset.k = "second"; main.setAttribute("aria-label", T("c2_lightSecond"));
    S.setState("invite"); const name = (r.inviter && r.inviter.first_name) || T("c2_friend");
    S.speak("c2_forYou", { name });
    show([el("p", "c2-line", T("c2_forYouLine", { name })), btn("c2-go", "c2_lightSecond", second)]);
  }
  async function second() {
    if (S.state !== "invite" || !token) return;
    if (!(B.S.user && B.S.user.birth_date)) return needDate(second);
    const my = ++gen; S.calmError(); aim = [1, .5]; play("candle"); main.disabled = true; hideParch();
    let r; try { r = await B.api("POST", `/api/candles/${token}/join`); }
    catch (e) { if (my !== gen) return; aim = [1, 0];
      if (e.code === "candle_own") return gone("c2_own"); if (e.status === 410 || e.status === 404) return gone("c2_gone");
      if (e.code === "needs_birth_date") return needDate(second); S.oops(e, second); show([btn("c2-go", "c2_lightSecond", second)]); return; }
    finally { main.disabled = false; }
    if (my !== gen) return;
    result(r, true);
  }

  /* ── c) both burn: the percent, the pair, the deep reading ── */
  function result(r, fresh) {
    cur = r; token = r.token; main.hidden = true; aim = [1, 1]; if (fresh) { flash = performance.now(); play("chime"); B.haptic.ok && B.haptic.ok(); }
    S.setState("result"); rise(r.percent, fresh);
    const who = (r.other && r.other.first_name) || T("c2_friend"), me = (B.S.user && B.S.user.first_name) || T("c2_you");
    const duo = el("p", "c2-duo"); duo.append(el("b", null, me), el("span", null, ` ${sign(r.you)} `), el("i", null, "✦"), el("span", null, ` ${sign(r.partner)} `), el("b", null, who));
    const a = r.reading || {}, nodes = [duo, el("h3", "c2-title", a.title || ""), el("p", "c2-sum", a.summary || "")];
    nodes.push(r.deep_owned ? btn("c2-go", "c2_deepOpen", deep) : btn("c2-go", "c2_deep", deep));
    if (!r.deep_owned) nodes.push(el("p", "c2-note", T("c2_deepNote", { n: r.deep_price || 40 })));
    nodes.push(btn("t2-link c2-back", "c2_again", intro));
    later(fresh ? 1400 : 0, () => { show(nodes); S.speak(fresh ? "c2_both" : "c2_again2"); });
  }
  function rise(n, anim) {
    pct.classList.add("on"); if (!anim || B.reduced) { pct.textContent = n + "%"; return; }
    const t0 = performance.now(), f = (now) => { const k = Math.min(1, (now - t0) / 1300); pct.textContent = Math.round(n * (1 - (1 - k) ** 3)) + "%"; if (k < 1 && S.state === "result") requestAnimationFrame(f); };
    requestAnimationFrame(f);
  }
  async function deep() {
    if (!token || S.state !== "result") return;
    const my = gen; S.calmError(); play("page");
    let r; try { r = await B.api("POST", `/api/candles/${token}/deep`); }
    catch (e) { if (my !== gen) return; S.oops(e, deep); return; }
    if (my !== gen) return;
    if (cur) cur.deep_owned = true; S.priceTag.set(null);
    const a = r.reading || {}, who = (cur && cur.other && cur.other.first_name) || T("c2_friend"), out = el("div", "reading c2-read");
    out.append(el("span", "label center", `${r.percent}%`), el("h2", "center", a.title || ""), el("p", null, a.essence || ""));
    for (const x of a.areas || []) out.append(B.block(T("c2_area_" + x.area), x.text));
    out.append(B.block(T("c2_forYouH"), a.for_you || ""), B.block(T("c2_forThemH", { name: who }), a.for_partner || ""));
    if (a.ritual) out.append(el("p", "advice", a.ritual));
    out.append(el("p", "note", T(r.paid_by_me ? "c2_paidMe" : "c2_paidOther", { name: who })));
    S.setState("deep"); S.openScroll(out, { reward: r.charge });
  }
  S.onRolled(() => { if (S.state === "deep" && cur) S.setState("result"); });

  /* ── d) kind endings ── */
  function gone(key) {
    gen++; aim = [.15, 0]; main.hidden = true; pct.classList.remove("on"); S.setState("gone"); S.speak(key);
    show([el("p", "c2-line", T(key + "Line")), btn("c2-go", "c2_lightOwn", intro)]);
  }
  function needDate(then) {
    S.setState("ask"); S.speak("c2_needDate"); ask.textContent = T("c2_addDate"); ask.classList.add("on");
    ask.onclick = () => {
      B.haptic.tap(); ask.classList.remove("on"); if (!B.showOnboarding) return;
      B.showOnboarding({ canClose: true }); const my = gen;
      const wait = setInterval(() => { if (B.S.onboarding) return; clearInterval(wait); if (my !== gen || host.hidden) return;
        if (B.S.user && B.S.user.birth_date) { S.setState(token && cur && cur.status === "open" ? "invite" : "intro"); then(); } else needDate(then); }, 400);
    };
  }
  main.addEventListener("click", () => { B.haptic.tap(); if (main.dataset.k === "second") second(); else light(); });

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; hideParch(); ask.classList.remove("on"); pct.classList.remove("on"); aim = [0, 0]; }
  let pending = null;   // a token from the link (main.js: startapp=c_<token>), taken on the next show
  return S.face({
    async onShow() { calm(); const tok = pending || (B.S && B.S.candleToken); pending = null; if (B.S) B.S.candleToken = null;
      if (tok) openPair(tok); else intro(); },
    onHide: calm,
    back: () => false,
    setTexts() { main.setAttribute("aria-label", T(main.dataset.k === "second" ? "c2_lightSecond" : "c2_light")); if (ask.classList.contains("on")) ask.textContent = T("c2_addDate"); },
    extra: { open(tok) { pending = tok; }, get pair() { return cur; }, openPair, intro },
  });
}

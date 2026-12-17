/* Medea's letters (room object: the white owl; knowledge/claude/ROOM_OBJECTS.md). The owl brings one letter a week.
   Its scene is its own filmed loop (static/next/media/letters-loop-*.mp4: Medea sealing a letter with red wax by the
   moonlit window).
     intro    her line; "Break the seal"
     letter   this week's letter and the week's sky events (GET /api/letters: the code finds the events, the AI only
              writes about them)
     sent     "Send to a friend": the reader's invite link in Telegram (t.me/share), the usual referral
   Free. For entertainment and reflection only. Moons: seal, letter, friend. */

export function create({ root, B, T, V, L, St, life, conn, sound, onClose }) {
  const el = B.el;
  const DONE = { intro: 0, think: 0, letter: 2, sent: 3 };
  let gen = 0, T0 = [], data = null, lang = null;
  const S = St.createStation({ root, B, T, V, L, life, conn, sound, onClose, name: "letters", px: "lt", steps: ["seal", "letter", "friend"], done: DONE });
  const host = S.el, play = S.play;

  /* the light: the candles by the window always breathing; the wax seal glows while she opens it */
  let P = { seal: { x: .42, y: .68 }, candle: { x: .23, y: .5 }, r: .2 };
  let aim = 0, lit = 0, flash = -1e9;
  S.lv.onDraw((c, t, { aw, ah, S: SP, still }) => {
    lit += (aim - lit) * (still ? 1 : .05);
    const fl = Math.max(0, 1 - (performance.now() - flash) / 1800), br = still ? 1 : .93 + .07 * Math.sin(t * 1.5);
    const L2 = P.r * .45 * aw * br; c.globalAlpha = .22; c.drawImage(SP.light, P.candle.x * aw - L2, P.candle.y * ah - L2, L2 * 2, L2 * 2);
    if (lit > .01 || fl > 0) { const R = P.r * aw * (1 + .4 * lit + .5 * fl) * br; c.globalAlpha = Math.min(1, .18 + .4 * lit + .35 * fl);
      c.drawImage(SP.light, P.seal.x * aw - R, P.seal.y * ah - R * .7, R * 2, R * 1.4); }
    c.globalAlpha = 1;
  });

  const big = el("p", "lt-big"), parch = el("div", "x2-parch lt-parch");
  big.setAttribute("aria-live", "polite");
  host.append(big, parch);
  S.onPlace((b, J, W) => {
    if (J.light) P = J.light;
    const a = S.at(.5, .2); Object.assign(big.style, { left: a.x + "px", top: a.y + "px" });
    const pw = Math.min(W - 24, 360); Object.assign(parch.style, { width: pw + "px", left: (W - pw) / 2 + "px" });
  });

  const later = (ms, f) => { const my = gen; T0.push(setTimeout(() => { if (my === gen && !host.hidden) f(); }, B.reduced ? Math.min(ms, 250) : ms)); };
  const btn = (cls, key, f) => { const b = el("button", cls, T(key)); b.type = "button"; b.addEventListener("click", () => { B.haptic.tap(); f(); }); return b; };
  function show(nodes) { parch.replaceChildren(...nodes); parch.classList.add("on"); parch.scrollTop = 0; }
  const openLink = (url) => { try { if (B.tg && B.tg.openTelegramLink && /^https:\/\/t\.me\//.test(url) && !B.S.demo) return B.tg.openTelegramLink(url); } catch {} window.open(url, "_blank", "noopener"); };
  const day = (iso) => { try { return new Date(iso + "T12:00:00Z").toLocaleDateString(B.S.lang || "en", { day: "numeric", month: "short" }); } catch { return iso; } };

  function intro() {
    gen++; aim = .2; big.classList.remove("on"); S.setState("intro"); S.calmError();
    show([el("p", "lt-line", T("lt_intro")), btn("c2-go", "lt_open", open), el("p", "lt-note", T("lt_note"))]);
  }

  async function open() {
    const my = ++gen; S.calmError(); parch.classList.remove("on"); S.setState("think"); S.speak("lt_think"); aim = 1; play("page");
    const t0 = performance.now(); let r;
    try { r = (data && lang === B.S.lang) ? data : await B.api("GET", "/api/letters"); }
    catch (e) { if (my !== gen) return; aim = .2; S.setState("intro"); S.oops(e, open); intro(); return; }
    data = r; lang = B.S.lang;
    later(Math.max(0, 1300 - (performance.now() - t0)), () => { flash = performance.now(); play("chime"); B.haptic.ok && B.haptic.ok(); S.ritual(); letter(); });
  }

  function letter() {
    const r = data, l = r.letter || {};
    gen++; aim = .55; S.setState("letter"); S.speak("lt_read");
    big.textContent = "✉"; big.classList.add("on");
    const ul = el("ul", "lt-events");
    (r.events || []).forEach((e) => { const li = el("li"); li.append(el("b", null, `${e.icon} ${day(e.date)}`), el("span", null, e.text)); ul.append(li); });
    later(500, () => show([
      el("p", "lt-title", l.title || ""), el("p", "lt-greet", l.greeting || ""), el("p", "lt-text", l.body || ""),
      el("p", "lt-h", T("lt_sky")), ul, el("p", "lt-text", l.sky || ""),
      el("p", "lt-adv", l.advice || ""), el("p", "lt-sign", l.sign_off || ""),
      btn("c2-go", "lt_send", send), el("p", "lt-note", T("lt_note")),
    ]));
  }

  function send() {
    if (!data || !data.invite) return;
    play("page"); S.setState("sent"); S.speak("lt_sent");
    openLink(`https://t.me/share/url?url=${encodeURIComponent(data.invite)}&text=${encodeURIComponent(T("lt_shareText"))}`);
  }

  function calm() { gen++; T0.forEach(clearTimeout); T0 = []; parch.classList.remove("on"); big.classList.remove("on"); aim = 0; }
  return S.face({
    onShow() { calm(); S.speak("lt_hello"); if (data && lang === B.S.lang) letter(); else intro(); },
    onHide: calm,
    back: () => false,
    setTexts() {},
  });
}

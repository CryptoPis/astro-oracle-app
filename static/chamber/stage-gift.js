/* Oracle chamber (FULL): the gift chest. The painted chest is the chest: touch it and it opens (its opening clip and
   then its open loop when the station has them, else a painted "open" frame crossfaded in, else a bloom of gold light
   swelling from its seam in the living painting's shader), coins rise and fly to the counter (POST
   /api/user/daily-reward through the app's own claimGift, so the economy is unchanged). The streak, its seven pips and
   the weekly streak freeze are shown above the chest. */

const TX = {
  ka: { open: "ზარდახშის გახსნა", touch: "შეეხე ზარდახშას და გახსენი", empty: "ზარდახშა დღეს უკვე გაიხსნა. ხვალ ახალი საჩუქარი დაგხვდება." },
  en: { open: "Open the chest", touch: "Touch the chest to open it", empty: "The chest has been opened today. A new gift waits tomorrow." },
  ru: { open: "Открыть сундук", touch: "Коснись сундука, чтобы открыть его", empty: "Сундук сегодня уже открыт. Завтра тебя ждёт новый подарок." },
};
const ID = "gift";

export function createStage({ engine, B, ui }) {
  const tx = (k) => (TX[B.S.lang] || TX.en)[k], el = B.el, sc = engine.scenes, P = sc.plates[ID];
  const seam = [P.anchor[0], P.anchor[1] - P.size * .08];   // the light comes from the lid's seam, a little above the chest's middle
  let opening = false, opened = false;

  const card = el("div", "ch-gift"), streak = el("b"), pips = el("div", "pips"), frz = el("p", "frz"), hint = el("p", "ch-stage-hint");
  const openBtn = el("button", "btn ch-act", tx("open")); openBtn.type = "button"; openBtn.addEventListener("click", () => open());
  hint.setAttribute("aria-live", "polite"); card.append(streak, pips, frz); ui.hud.append(card, hint, openBtn);
  function render() {
    const u = B.S.user || {}, n = u.streak || 0, avail = u.daily_reward_available !== false;
    streak.textContent = B.t("streak", { n });
    pips.replaceChildren(...Array.from({ length: 7 }, (_, i) => el("i", i < n % 7 || (n && n % 7 === 0) ? "on" : "")));
    const f = u.streak_freeze; frz.hidden = !f; if (f) frz.textContent = B.t(f.saving && avail ? "frzSaving" : f.ready ? "frzReady" : "frzUsed");
    hint.textContent = avail ? tx("touch") : tx("empty"); openBtn.hidden = !avail;
    if (!avail && !opening && !opened) sc.act(ID, { x: seam[0], y: seam[1], r: P.size * .5, bloomT: .22 });   // opened today: a soft glow stays
  }
  sc.act(ID, { x: seam[0], y: seam[1], r: P.size * .5, bloomT: 0, swirl: 0 });
  render();
  sc.clip(ID, "idle");   // the chest's idle loop, when the station has one (else the painting lives on its own)

  const where = () => sc.toScreen(ID, seam[0], seam[1]) || { x: innerWidth / 2, y: innerHeight / 2, scale: innerHeight };
  function flyCoins(n) {
    const from = where(), target = ui.coinsTarget(), tr = target.getBoundingClientRect();
    const svg = '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="11" fill="#e2bd6a"/><circle cx="12" cy="12" r="8.2" fill="none" stroke="#7d5c24" stroke-width=".8"/></svg>';
    for (let i = 0; i < n; i++) {
      const c = el("i", "ch-coin"); c.innerHTML = svg; ui.layer.append(c);
      const sx = from.x + (Math.random() - .5) * 60, sy = from.y, ux = sx + (Math.random() - .5) * 80, uy = sy - 90 - Math.random() * 90;
      const anim = c.animate([{ transform: `translate(${sx}px, ${sy}px) scale(.4)`, opacity: 0 }, { transform: `translate(${ux}px, ${uy}px) scale(1)`, opacity: 1, offset: .35 },
        { transform: `translate(${tr.left + tr.width * .25}px, ${tr.top + tr.height / 2}px) scale(.55)`, opacity: .9 }],
        { duration: B.reduced ? 1 : 1150 + i * 60, delay: B.reduced ? 0 : i * 70, easing: "cubic-bezier(.2,.7,.1,1)", fill: "forwards" });
      anim.onfinish = () => { c.remove(); if (i === n - 1) { target.classList.remove("bump"); void target.offsetWidth; target.classList.add("bump"); } };
    }
  }
  async function open() {
    if (opening) return; const u = B.S.user || {};
    if (u.daily_reward_available === false) { B.haptic.soft(); sc.act(ID, { bloomT: .4 }); setTimeout(() => sc.act(ID, { bloomT: .22 }), 600); B.toast(tx("empty")); return; }
    opening = true; B.haptic.tap();
    let reward = null; try { reward = await B.claimGift(); } catch { opening = false; return; }
    B.haptic.ok(); ui.sound("chest");
    /* the opening: the clip, else the painted open frame, else the shader's bloom; the bloom always swells a little */
    sc.act(ID, { bloomT: 1 });
    const played = sc.clip(ID, "action").then(async (ok) => { if (ok) { await sc.clip(ID, "after"); return; } await sc.showStill(ID); });
    setTimeout(() => sc.act(ID, { bloomT: .45 }), B.reduced ? 0 : 1100);   // the glow settles, the chest stays lit
    if (reward) setTimeout(() => flyCoins(Math.min(12, 6 + Math.round((reward.coins_earned || 50) / 25))), 350);
    opened = true; render(); await played; opening = false;
  }
  /* the chest on the screen: an ellipse round the painted chest */
  function onChest(e) { const c = sc.toScreen(ID, P.anchor[0], P.anchor[1]); if (!c) return false;
    const rx = c.scale * P.size * .62 * .6, ry = c.scale * P.size * .42; return ((e.clientX - c.x) / rx) ** 2 + ((e.clientY - c.y) / ry) ** 2 < 1; }

  return {
    debug: () => ({ chest: where(), opened }),
    async start() {},
    down(e) { if (onChest(e)) open(); return true; },
    move() { return true; }, up() { return true; },
    update() {},
    end() { sc.act(ID, { bloomT: 0, bloom: 0 }); sc.rest(ID); ui.hud.replaceChildren(); },
  };
}

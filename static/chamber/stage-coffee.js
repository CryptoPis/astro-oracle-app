/* Oracle chamber (FULL): the coffee cup. The painted cup is the cup: circle round it with a finger (or tilt the phone)
   and the grounds swirl in the living painting (the shader turns the pixels round the cup; the station's swirl clip
   plays instead when it has one), then a swipe down settles the cup on its saucer, and the app's own photo flow reads
   it (POST /api/vision/coffee). When the reading comes, its symbols (named from the knowledge base) float round the cup. */

const TX = {
  ka: { swirl: "მოატრიალე ნალექი: თითით წრეები შემოხაზე ფინჯანს (ან ტელეფონი დახარე)", flip: "ახლა ფინჯანი თეფშზე დაამხე: ქვემოთ გადაუსვი",
    photo: "ნალექი ჩამოიწრიტა. ახლა ფინჯნის ფოტო გადაიღე", take: "ფოტოს გადაღება", skip: "პირდაპირ ფოტოზე" },
  en: { swirl: "Swirl the grounds: circle round the cup with a finger (or tilt the phone)", flip: "Now turn the cup over onto the saucer: swipe down",
    photo: "The grounds have settled. Now take a photo of the cup", take: "Take the photo", skip: "Straight to the photo" },
  ru: { swirl: "Покрути гущу: обведи чашку пальцем по кругу (или наклони телефон)", flip: "Теперь переверни чашку на блюдце: проведи вниз",
    photo: "Гуща осела. Теперь сфотографируй чашку", take: "Сделать фото", skip: "Сразу к фото" },
};
const ID = "coffee";

export function createStage({ engine, B, ui }) {
  const tx = (k) => (TX[B.S.lang] || TX.en)[k], el = B.el, sc = engine.scenes, P = sc.plates[ID];
  sc.act(ID, { x: P.anchor[0], y: P.anchor[1], r: P.size * .62, bloomT: 0, swirl: 0 });

  const hint = el("p", "ch-stage-hint", tx("swirl")), take = el("button", "btn", tx("take")), skip = el("button", "btn ghost", tx("skip"));
  take.type = skip.type = "button"; take.hidden = true;
  hint.setAttribute("aria-live", "polite"); ui.hud.append(hint); const foot = el("div", "ch-hud-foot"), row = el("div", "ch-row"); row.append(take, skip); foot.append(row); ui.layer.append(foot);
  const labels = el("div", "ch-symbols"); ui.layer.append(labels);

  let phase = "swirl", turned = 0, spin = 0, twist = 0, last = null, drag = null, symbols = [], clipped = false;
  const photo = () => { B.haptic.tap(); B.go("coffee"); };
  take.addEventListener("click", photo); skip.addEventListener("click", photo);

  const center = () => sc.toScreen(ID, P.anchor[0], P.anchor[1]) || { x: innerWidth / 2, y: innerHeight / 2, scale: innerHeight };
  function down(e) { drag = { x: e.clientX, y: e.clientY }; const p = center(); last = Math.atan2(e.clientY - p.y, e.clientX - p.x); return true; }
  function move(e) {
    if (!drag) return true;
    if (phase === "swirl") { const p = center(), a = Math.atan2(e.clientY - p.y, e.clientX - p.x); let d = a - last; if (d > Math.PI) d -= Math.PI * 2; if (d < -Math.PI) d += Math.PI * 2;
      last = a; spin += d * 6; turned += Math.abs(d); engine.kick && engine.kick();
      if (!clipped && turned > Math.PI) { clipped = true; sc.clip(ID, "action"); }   // the swirl clip, once, when the station has one
      if (turned > Math.PI * 4.5) ready(); }
    return true;
  }
  function up(e) { const d = drag; drag = null; if (!d) return true;
    if (phase === "flip" && e.clientY - d.y > 70) { phase = "flipping"; B.haptic.flip(); ui.sound("flip");
      sc.act(ID, { bloomT: .5 }); setTimeout(() => sc.act(ID, { bloomT: 0 }), B.reduced ? 0 : 700); setTimeout(settled, B.reduced ? 0 : 1300); }
    return true; }
  function ready() { if (phase !== "swirl") return; phase = "flip"; hint.textContent = tx("flip"); B.haptic.soft(); }
  function settled() { phase = "photo"; hint.textContent = tx("photo"); take.hidden = false; skip.hidden = true; sc.rest(ID); }
  /* tilting the phone swirls too */
  let tiltLast = null; const onTilt = (e) => { if (phase !== "swirl" || e.gamma == null) return; if (tiltLast != null) { const d = (e.gamma - tiltLast) * Math.PI / 180; spin += d * 4; turned += Math.abs(d) * .6; if (turned > Math.PI * 4.5) ready(); } tiltLast = e.gamma; };
  addEventListener("deviceorientation", onTilt);

  /* the reading's symbols, floating round the cup */
  const onVision = (e) => { if (e.detail.kind !== "coffee") return; symbols = (e.detail.reading.symbols || []).slice(0, 5).map((s) => s.symbol);
    labels.replaceChildren(...symbols.map((s, i) => { const l = el("span", null, s); l.style.setProperty("--i", i); return l; })); };
  document.addEventListener("astro:vision", onVision);

  return {
    debug: () => ({ phase, cup: center(), twist }),
    async start() {},
    down, move, up,
    update(t, dt) {
      /* the grounds turn with the finger's speed and settle back when it stops (a twist, never a smear) */
      spin *= Math.exp(-dt * 1.6); const want = B.reduced ? 0 : Math.max(-1.2, Math.min(1.2, spin * .2));
      twist += (want - twist) * Math.min(1, dt * 6); sc.act(ID, { swirl: Math.abs(twist) < 1e-3 ? 0 : twist });
      if (symbols.length) { const p = center(), R = Math.min(innerWidth * .36, 150);
        [...labels.children].forEach((l, i) => { const a = -Math.PI / 2 + (i - (symbols.length - 1) / 2) * .62 + Math.sin(t * .4 + i) * .04;
          l.style.transform = `translate(${p.x + Math.cos(a) * R}px, ${p.y + Math.sin(a) * R * .75 - 20}px) translate(-50%, -50%)`; }); }
    },
    end() { removeEventListener("deviceorientation", onTilt); document.removeEventListener("astro:vision", onVision);
      sc.act(ID, { swirl: 0, bloomT: 0, bloom: 0 }); sc.rest(ID); foot.remove(); labels.remove(); ui.hud.replaceChildren(); },
  };
}

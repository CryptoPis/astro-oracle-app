/* Astro Room: sound. One AudioContext, made and resumed inside the first touch by main.js and never closed. A small mixer:
   master -> music (the recorded dark-ambient loop), ambience (the fire's crackle always low, rain on the window, a gust
   of wind now and then) and effects. Everything recorded is decoded once into buffers (static/chamber/audio/audio.json,
   scripts/room2_assets.py): the loops play from AudioBufferSourceNodes with loop on, so they never gap or cut out the
   way a streamed media element did. No generated music. Effects without a recorded file are synthesised (a tap, a
   chime, the coin's bells...).
   - The profile's switches: music (the music and the ambience) and effects.
   - Data Saver / 2G: nothing is downloaded; only the synthesised effects play.
   - The page hidden (visibilitychange, Telegram's deactivated): everything fades out and the context sleeps; back
     (visible, Telegram's activated, or the next touch if the WebView still holds it): resumed, faded in.
   - Ducking: the music and the ambience step down under a reading's reveal and the chest's chime.
   - debug(): what every file and bus is doing (main.js shows it with ?debug=sound). The files carry the chamber's
     content hash (?v=), so a phone never keeps an old recording. */

const BUS = { music: .34, amb: .55, sfx: .62 }, DUCK = .4;
const SCENES = { room: { fire: .55, rain: .38 }, tarot: { fire: .4, rain: .62 }, sphere: { fire: .32, rain: .5 },
  gift: { fire: .48, rain: .4 }, coffee: { fire: .5, rain: .42 }, advisor: { fire: .36, rain: .58 }, dream: { fire: .3, rain: .5 },
  moon: { fire: .18, rain: .3 }, aura: { fire: .34, rain: .46 }, horo: { fire: .22, rain: .3 } };   // her other stations (station2.js)

export function createSound({ ctx, B, conn = "ok", files = {}, pre = null }) {
  const now = () => ctx.currentTime, url = (f) => new URL(`./audio/${f}${new URL(import.meta.url).search}`, import.meta.url).href;
  const master = ctx.createGain(), music = ctx.createGain(), amb = ctx.createGain(), sfx = ctx.createGain();
  for (const g of [master, music, amb, sfx]) g.gain.value = 0;
  music.connect(master); amb.connect(master); sfx.connect(master); master.connect(ctx.destination);
  let on = false, musicOn = true, sfxOn = true, ducked = false, unduck = 0, hidden = document.hidden, scene = "room", gustT = 0;
  const lastAt = {}, buffers = new Map(), status = {}, played = [], loops = new Map(), lanes = { fire: ctx.createGain(), rain: ctx.createGain() };
  for (const g of Object.values(lanes)) { g.gain.value = 0; g.connect(amb); }

  function ramp(param, to, s) { const t = now(); param.cancelScheduledValues(t); param.setValueAtTime(param.value, t); param.linearRampToValueAtTime(to, t + Math.max(.01, s)); }
  const bg = () => (on && musicOn ? (ducked ? DUCK : 1) : 0);
  function levels(s = .8) {
    ramp(master.gain, on && !hidden ? 1 : 0, s); ramp(music.gain, BUS.music * bg(), s * 1.5); ramp(amb.gain, BUS.amb * bg(), s * 1.5);
    ramp(sfx.gain, on && sfxOn ? BUS.sfx : 0, .2);
  }

  /* ── recorded sound: fetched and decoded once (never on Data Saver / 2G) ── */
  const meta = (name) => (name === "music" ? files.music : (files.amb || {})[name] || (files.sfx || {})[name]);
  function decode(name, noPre) {
    if (buffers.has(name)) return buffers.get(name);
    const m = meta(name);
    if (pre && !noPre && pre.has(name) && conn !== "save") {   // decoded while the room idled (main.js warmSound): ready at once; if that failed, the normal way
      const p = pre.get(name).then((b) => { if (b) { status[name] = `ok ${b.duration.toFixed(1)}s (idle)`; return b; } buffers.delete(name); return decode(name, true); });
      buffers.set(name, p); return p;
    }
    status[name] = !m ? "no file" : conn === "save" ? "skipped (Data Saver)" : "loading";
    const p = !m || conn === "save" ? Promise.resolve(null)
      : fetch(url(m.file)).then((r) => { if (!r.ok) throw new Error("http " + r.status); return r.arrayBuffer(); })
        .then((a) => new Promise((res, rej) => ctx.decodeAudioData(a, res, (e) => rej(e || new Error("decode")))))
        .then((b) => { status[name] = `ok ${b.duration.toFixed(1)}s`; return b; })
        .catch((e) => { status[name] = "error: " + ((e && e.message) || e); return null; });
    buffers.set(name, p); return p;
  }
  /* a gapless loop: an AAC decoder may keep its priming silence at the head, so the loop starts at the first sound */
  function loopSpan(buf, m) {
    const d = buf.getChannelData(0); let i = 0; const lim = Math.min(d.length, 8192);
    while (i < lim && Math.abs(d[i]) < 1e-4) i++;
    const start = i < lim ? i / buf.sampleRate : 0, len = m && m.dur ? Math.min(m.dur, buf.duration - start) : buf.duration - start;
    return [start, start + len];
  }
  async function startLoop(name, out, fade = 3) {
    if (loops.has(name)) return;
    loops.set(name, null);   // claimed: one voice per loop
    const buf = await decode(name);
    if (!buf || !on || loops.get(name) !== null) { if (loops.get(name) === null) loops.delete(name); return; }
    const src = ctx.createBufferSource(), g = ctx.createGain(); src.buffer = buf; src.loop = true;
    [src.loopStart, src.loopEnd] = loopSpan(buf, meta(name));
    g.gain.value = 0; src.connect(g); g.connect(out); src.start(0, src.loopStart + (name === "music" ? 0 : Math.random() * (src.loopEnd - src.loopStart)));
    ramp(g.gain, 1, fade); loops.set(name, { src, g });
  }
  function stopLoop(name, fade = 1.2) {
    const v = loops.get(name); loops.delete(name); if (!v) return;
    ramp(v.g.gain, 0, fade); setTimeout(() => { try { v.src.stop(); } catch {} v.g.disconnect(); }, fade * 1000 + 80);
  }
  function setScene(s, fade = 2.5) { scene = SCENES[s] ? s : "room"; for (const [k, g] of Object.entries(lanes)) ramp(g.gain, SCENES[scene][k] || 0, fade); }
  /* a gust of wind now and then, from one side or the other */
  function gusts() {
    clearTimeout(gustT);
    gustT = setTimeout(async () => {
      if (on && musicOn && !hidden) {
        const buf = await decode("wind");
        if (buf) { const s = ctx.createBufferSource(), g = ctx.createGain(); s.buffer = buf; g.gain.value = .35 + Math.random() * .45;
          let last = g; if (ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.value = (Math.random() - .5) * 1.4; g.connect(p); last = p; }
          s.playbackRate.value = .85 + Math.random() * .3; s.connect(g); last.connect(amb); s.start(); }
      }
      gusts();
    }, (22 + Math.random() * 30) * 1000);
  }
  /* the tower's omens, in the room only, rarely and softly, at the edge of hearing (60-120 s apart, never under a reading): a whisper from a corner, the
     old floor creaking, a far bell. Synthesised, through the ambience bus (the music switch silences them too) */
  let omenT = 0;
  const OMENS = {
    whisper() { const pan = (Math.random() < .5 ? -1 : 1) * (.4 + Math.random() * .45), n = 4 + Math.floor(Math.random() * 4); let at = 0;
      for (let i = 0; i < n; i++) { const d = .09 + Math.random() * .14;
        hiss({ dur: d + .14, freq: 1700 + Math.random() * 1300, q: 2.2, gain: .012 + Math.random() * .012, at, attack: .05, wet: .8, out: amb, pan }); at += d + Math.random() * .08; } },
    creak() { const t = now() + .02, o = ctx.createOscillator(), f = ctx.createBiquadFilter(), g = ctx.createGain(), len = .6 + Math.random() * .7;
      o.type = "triangle"; o.frequency.setValueAtTime(60 + Math.random() * 25, t); for (let i = 1; i <= 8; i++) o.frequency.linearRampToValueAtTime(50 + Math.random() * 50, t + len * i / 8);
      f.type = "bandpass"; f.frequency.value = 450 + Math.random() * 300; f.Q.value = 3.5;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.018, t + .15); g.gain.setValueAtTime(.018, t + len - .15); g.gain.exponentialRampToValueAtTime(.0001, t + len);
      o.connect(f); f.connect(g); g.connect(panned((Math.random() - .5) * 1.4, amb)); o.start(t); o.stop(t + len + .05); },
    bell() { bowl(NOTE([57, 62][Math.floor(Math.random() * 2)]), { gain: .02, dur: 7, wet: .95, out: amb }); },
  };
  function omens() {
    clearTimeout(omenT);
    omenT = setTimeout(() => {
      if (on && musicOn && !hidden && !ducked && scene === "room") { const r = Math.random(); OMENS[r < .25 ? "whisper" : r < .5 ? "creak" : "bell"](); played.unshift("omen"); played.length = Math.min(played.length, 5); }
      omens();
    }, (60 + Math.random() * 60) * 1000);
  }
  function background(go) {
    if (go) { startLoop("fire", lanes.fire, 4); startLoop("rain", lanes.rain, 5); startLoop("music", music, 6); setScene(scene); gusts(); omens(); }
    else { ["fire", "rain", "music"].forEach((n) => stopLoop(n)); clearTimeout(gustT); clearTimeout(omenT); }
  }

  /* ── synthesised effects (no file, or Data Saver): a tone with an envelope, a filtered noise, a bell ── */
  const verb = ctx.createConvolver(), verbIn = ctx.createGain(); verbIn.gain.value = .8;
  { const len = Math.round(ctx.sampleRate * 2.2), ir = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); let lp = 0;
      for (let i = 0; i < len; i++) { const t = i / len; lp += ((Math.random() * 2 - 1) - lp) * (.55 - .45 * t); d[i] = lp * Math.pow(1 - t, 2.2); } }
    verb.buffer = ir; }
  verbIn.connect(verb); verb.connect(sfx);
  const noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate); { const d = noise.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; }
  function tone(freq, { dur = 2, gain = .1, type = "sine", at = 0, attack = .01, wet = .4, glide = 0, det = 0, out = sfx, pan = 0 } = {}) {
    const o = ctx.createOscillator(), g = ctx.createGain(), t = now() + at; o.type = type; o.frequency.setValueAtTime(freq, t);
    if (glide) o.frequency.exponentialRampToValueAtTime(freq * glide, t + dur); o.detune.value = det;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(.0001, t + dur);
    o.connect(g); g.connect(panned(pan, out)); if (wet) { const w = ctx.createGain(); w.gain.value = wet; g.connect(w); w.connect(verbIn); }
    o.start(t); o.stop(t + dur + .05);
  }
  function hiss({ dur = .12, freq = 2000, q = 1, gain = .2, type = "bandpass", sweep = null, at = 0, attack = .004, wet = 0, out = sfx, pan = 0 } = {}) {
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(), t = now() + at;
    s.buffer = noise; f.type = type; f.frequency.setValueAtTime(freq, t); if (sweep) for (const [k, v] of sweep) f.frequency.exponentialRampToValueAtTime(v, t + dur * k); f.Q.value = q;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(.0001, t + dur);
    s.connect(f); f.connect(g); g.connect(panned(pan, out)); if (wet) { const w = ctx.createGain(); w.gain.value = wet; g.connect(w); w.connect(verbIn); }
    s.start(t, Math.random() * .5); s.stop(t + dur + .02);
  }
  /* a voice placed left or right (the room's omens come from its corners) */
  function panned(pan, out) { if (!pan || !ctx.createStereoPanner) return out; const p = ctx.createStereoPanner(); p.pan.value = pan; p.connect(out); return p; }
  const NOTE = (n) => 440 * Math.pow(2, (n - 69) / 12);
  const bell = (f, { gain = .08, at = 0, dur = 3.5, wet = .7 } = {}) =>
    [[1, 1, 1], [2.76, .45, .55], [5.4, .25, .3], [8.93, .12, .18]].forEach(([k, a, d]) => tone(f * k, { gain: gain * a, at, dur: dur * d, wet, attack: .004 }));
  /* a Tibetan singing bowl: each partial twice, a few cents apart, so it beats and sings for seconds (its body above 250 Hz:
     a phone's speaker plays it); a soft mallet's knock at the start */
  const bowl = (f, { gain = .05, at = 0, dur = 6, wet = .75, out = sfx } = {}) => {
    [[1, 1, 1], [2.71, .5, .7], [5.13, .22, .45], [8.4, .08, .3]].forEach(([k, a, d]) => [-3.5, 3.5].forEach((c) =>
      tone(f * k, { gain: gain * a * .5, at, dur: dur * d, wet, attack: .006, det: c, out })));
    hiss({ dur: .05, freq: f * 2, q: 1.5, gain: gain * .25, at, out });
  };
  /* crystal glass: nearly harmonic partials, long and bright */
  const glass = (f, { gain = .04, at = 0, dur = 4, wet = .85 } = {}) =>
    [[1, 1, 1], [2.01, .3, .6], [3.02, .12, .4]].forEach(([k, a, d]) => tone(f * k, { gain: gain * a, at, dur: dur * d, wet, attack: .003, det: k > 1 ? 4 : 0 }));
  const SYN = {
    tap() { tone(1320, { dur: .07, gain: .04, wet: 0, attack: .002 }); },
    whoosh() { hiss({ dur: .55, freq: 380, type: "lowpass", q: .6, gain: .14, sweep: [[.45, 2600], [1, 500]], attack: .18, wet: .25 }); },
    shuffle() { for (let i = 0; i < 11; i++) hiss({ dur: .045, freq: 3200 + Math.random() * 900, q: .9, gain: .12, at: i * .032 + Math.random() * .01 }); },
    pick() { hiss({ dur: .07, freq: 2600, q: 2, gain: .1 }); },
    flip() { hiss({ dur: .24, freq: 900, sweep: [[1, 3800]], q: 1.2, gain: .14 }); },
    page() { hiss({ dur: .22, freq: 2400, q: .7, gain: .12, sweep: [[1, 4200]], attack: .03 }); hiss({ dur: .16, freq: 3600, q: .8, gain: .07, at: .16, sweep: [[1, 1800]] }); },
    candle() { hiss({ dur: .7, freq: 300, type: "lowpass", q: .7, gain: .2, sweep: [[.35, 1700], [1, 520]], attack: .12, wet: .3 }); },
    shimmer() { for (let i = 0; i < 9; i++) tone(1800 + Math.random() * 3600, { dur: 1.4 + Math.random(), gain: .018, at: i * .045, wet: .9, attack: .02 }); },
    chest() { tone(82.4, { dur: .45, gain: .25, type: "triangle", wet: .1 }); bowl(NOTE(62), { gain: .04, at: .3 }); [84, 88, 91, 96].forEach((n, i) => glass(NOTE(n), { gain: .02, at: .45 + i * .1, dur: 3 })); },
    coin() { [[96, 0], [100, .07], [103, .16]].forEach(([n, at]) => bell(NOTE(n), { gain: .035, at, dur: 1.4, wet: .4 })); },
    wipe() { hiss({ dur: .14, freq: 1400, q: .6, gain: .05, type: "lowpass" }); },
    reveal() { bowl(NOTE(62), { gain: .05, dur: 7 }); [86, 90, 93].forEach((n, i) => glass(NOTE(n), { gain: .015, at: .5 + i * .16, dur: 3.4 })); },   // a reading: the bowl, then crystal
    chime() { glass(NOTE(86), { gain: .035, dur: 4.4 }); glass(NOTE(93), { gain: .02, at: .14, dur: 3.8 }); },   // the answer, in the glass
    bowl() { bowl(NOTE([62, 64, 67][Math.floor(Math.random() * 3)])); },
    breath() { hiss({ dur: 1.2, freq: 500, type: "lowpass", q: .5, gain: .08, sweep: [[.5, 1400], [1, 400]], attack: .5, wet: .5 }); },
  };
  const GAP = { wipe: 90, whoosh: 280, tap: 60, coin: 200, raven: 4000, purr: 3000 };
  function duck(ms = 2600) { ducked = true; levels(.25); clearTimeout(unduck); unduck = setTimeout(() => { ducked = false; levels(1.6); }, ms); }
  function playBuffer(buf, { gain = 1, rate = 1, pan = 0 } = {}) {
    const s = ctx.createBufferSource(), g = ctx.createGain(); s.buffer = buf; s.playbackRate.value = rate; g.gain.value = gain; s.connect(g);
    let last = g; if (pan && ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.value = pan; g.connect(p); last = p; }
    last.connect(sfx); s.start(); return s;
  }

  /* ── hidden and back ── */
  function wake() { if (on && !hidden && ctx.state !== "running") ctx.resume().catch(() => {}); }
  function setHidden(h) {
    if (hidden === h) return; hidden = h; if (!on) return;
    if (h) { levels(.4); setTimeout(() => { if (hidden && on) ctx.suspend().catch(() => {}); }, 450); }
    else { ctx.resume().catch(() => {}).then(() => levels(1.4)); }
  }
  document.addEventListener("visibilitychange", () => setHidden(document.hidden));
  try { if (B && B.tg && B.tg.onEvent) { B.tg.onEvent("deactivated", () => setHidden(true)); B.tg.onEvent("activated", () => setHidden(document.hidden)); } } catch {}
  addEventListener("pointerdown", wake, true);   // a WebView may hold the context after a call or a lock: the next touch frees it
  ctx.onstatechange = () => { if (on && !hidden && ctx.state !== "running") setTimeout(wake, 300); };

  /* the small effects come first, the music last (the biggest file) */
  function preload() { if (conn === "save") return; ["fire", "rain", ...Object.keys(files.sfx || {}), "wind"].forEach(decode); }

  return {
    get on() { return on; },
    get scene() { return scene; },
    async enable({ music: m = true, sfx: s = true } = {}) {   // after the first touch (the context is already unlocked)
      musicOn = m; sfxOn = s; if (on) { levels(); background(musicOn); return; } on = true;
      try { await ctx.resume(); } catch {}
      levels(1.5); preload(); background(musicOn);
    },
    disable() { if (!on) return; on = false; levels(.6); setTimeout(() => { if (!on) { background(false); ctx.suspend().catch(() => {}); } }, 700); },
    setMusic(v) { musicOn = !!v; levels(); if (on) background(musicOn); },
    setSfx(v) { sfxOn = !!v; levels(); },
    setScene,
    duck,
    async play(name, opts) {
      if (!on || !sfxOn) return; const t = performance.now(); if (GAP[name] && t - (lastAt[name] || 0) < GAP[name]) return; lastAt[name] = t;
      if (name === "reveal" || name === "chest") duck();
      played.unshift(name); played.length = Math.min(played.length, 5);
      try { const b = meta(name) ? await decode(name) : null; if (b) { playBuffer(b, opts); return; } if (SYN[name]) SYN[name](); } catch {}
    },
    /* a held sound (the deck shuffled while held): loops until stop() */
    hold(name) {
      let src = null, g = null, dead = false;
      if (on && sfxOn) decode(name).then((b) => { if (!b || dead) { if (!b && !dead && SYN[name]) SYN[name](); return; }
        src = ctx.createBufferSource(); g = ctx.createGain(); src.buffer = b; src.loop = true; g.gain.value = 0; src.connect(g); g.connect(sfx); src.start(); ramp(g.gain, 1, .08); });
      return { stop() { dead = true; if (src) { ramp(g.gain, 0, .15); const s = src; setTimeout(() => { try { s.stop(); } catch {} }, 200); } } };
    },
    /* the crystal ball's hum while the hands are on it: a low chord (its body above 250 Hz: a phone's speaker plays it) and
       a breath of noise, through the effects bus; set(p) swells it, brighter, as the ring fills; stop() fades it */
    hum() {
      if (!on || !sfxOn) return { set() {}, stop() {} };
      const out = ctx.createGain(), lp = ctx.createBiquadFilter(), t = now(); out.gain.setValueAtTime(0, t); out.gain.linearRampToValueAtTime(.05, t + .5);
      lp.type = "lowpass"; lp.frequency.value = 520; lp.Q.value = .8; lp.connect(out); out.connect(sfx);
      const w = ctx.createGain(); w.gain.value = .35; out.connect(w); w.connect(verbIn);
      const oscs = [[220, "sine", .5], [330.6, "triangle", .32], [441.2, "sine", .26], [659, "sine", .1]].map(([f, type, a]) => {
        const o = ctx.createOscillator(), g = ctx.createGain(); o.type = type; o.frequency.value = f; g.gain.value = a; o.connect(g); g.connect(lp); o.start(t); return o; });
      const n = ctx.createBufferSource(), bp = ctx.createBiquadFilter(), ng = ctx.createGain(); n.buffer = noise; n.loop = true; bp.type = "bandpass"; bp.frequency.value = 700; bp.Q.value = 1.4;
      ng.gain.value = .25; n.connect(bp); bp.connect(ng); ng.connect(lp); n.start(t);
      let dead = false;
      return {
        set(p) { if (dead) return; ramp(out.gain, .05 + .11 * p, .15); ramp(lp.frequency, 520 + 1500 * p, .15); oscs.forEach((o, i) => ramp(o.frequency, [220, 330.6, 441.2, 659][i] * (1 + .03 * p), .2)); },
        stop() { if (dead) return; dead = true; ramp(out.gain, 0, .5); setTimeout(() => { oscs.forEach((o) => { try { o.stop(); } catch {} }); try { n.stop(); } catch {} out.disconnect(); }, 650); },
      };
    },
    names: [...Object.keys(SYN), "raven", "purr"],
    omen(name) { if (on && OMENS[name]) OMENS[name](); },   // for checks and ?debug=sound
    debug() {
      const g = (n) => n.gain.value.toFixed(2);
      return { ctx: ctx.state, on, musicOn, sfxOn, hidden, scene, conn, buses: { master: g(master), music: g(music), amb: g(amb), sfx: g(sfx), fire: g(lanes.fire), rain: g(lanes.rain) },
        loops: Object.fromEntries([...loops].map(([k, v]) => [k, v ? "playing " + g(v.g) : "starting"])), files: { ...status }, played: [...played] };
    },
  };
}

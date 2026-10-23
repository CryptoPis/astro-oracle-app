/* Astro Room: sound. A small mixer: master -> music bus (25 %) and effects bus (50 %), each with its own switch.
   - Music: one calm mystical loop. When static/chamber/audio/audio.json lists a recorded loop (Opus in OGG, AAC
     fallback) it streams through a media element (never decoded whole, never fetched on Data Saver / 2G); until then a
     generative ambience plays, made here with the Web Audio API: a low drone, slow pads of a modal progression, distant
     bells, now and then a harp's arpeggio, all in a generated reverb.
   - Effects: shuffle, flip, pick, chest (+ chime), candle whoosh, crystal shimmer, page turn, coin, UI tap, station
     whoosh, wipe, reveal. A recorded file is used when audio.json lists one, else the effect is synthesised.
   - Ducking: the music steps down under a reading's reveal and the chest's chime.
   - The page hidden (visibilitychange, or Telegram's deactivated): the music fades out and the context sleeps; back:
     it fades in. The AudioContext is created and resumed inside the first touch (main.js unlocks it: iOS and Android
     WebViews keep a context made later suspended); iOS gets the "ambient" session, so the mute switch is respected. */

const MUSIC = .25, SFX = .5, DUCK = .35;

export function createSound({ ctx, B, conn = "ok", files = {} }) {
  const now = () => ctx.currentTime;
  const master = ctx.createGain(), music = ctx.createGain(), sfx = ctx.createGain();
  master.gain.value = 0; music.gain.value = 0; sfx.gain.value = 0;
  music.connect(master); sfx.connect(master); master.connect(ctx.destination);
  let on = false, musicOn = true, sfxOn = true, ducked = 0, timers = [], voices = new Set(), el = null, elSrc = null, unduck = 0;
  const lastAt = {};

  /* a generated hall: two seconds and a half of decaying, darkening noise */
  const verb = ctx.createConvolver(), verbIn = ctx.createGain(); verbIn.gain.value = .9;
  { const len = Math.round(ctx.sampleRate * 2.6), ir = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); let lp = 0;
      for (let i = 0; i < len; i++) { const t = i / len; lp += ((Math.random() * 2 - 1) - lp) * (.55 - .45 * t); d[i] = lp * Math.pow(1 - t, 2.2); } }
    verb.buffer = ir; }
  verbIn.connect(verb);
  verb.connect(sfx);   // the effects' hall; the music has its own (below), so each bus carries its own tail
  const musicVerb = ctx.createConvolver(); musicVerb.buffer = verb.buffer; const mvIn = ctx.createGain(); mvIn.gain.value = .8; mvIn.connect(musicVerb); musicVerb.connect(music);
  const noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate); { const d = noise.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; }

  function ramp(param, to, s) { const t = now(); param.cancelScheduledValues(t); param.setValueAtTime(param.value, t); param.linearRampToValueAtTime(to, t + s); }
  const musicLevel = () => (on && musicOn ? MUSIC * (ducked > 0 ? DUCK : 1) : 0);
  function levels(s = .8) { ramp(master.gain, on ? 1 : 0, s); ramp(music.gain, musicLevel(), s * 1.5); ramp(sfx.gain, on && sfxOn ? SFX : 0, .2); }

  /* ── building blocks: a tone with an envelope, a filtered noise, a bell ── */
  function tone(out, freq, { dur = 2, gain = .1, type = "sine", at = 0, attack = .01, wet = .4, detune = 0, glide = 0 } = {}) {
    const o = ctx.createOscillator(), g = ctx.createGain(), t = now() + at; o.type = type; o.frequency.setValueAtTime(freq, t); o.detune.value = detune;
    if (glide) o.frequency.exponentialRampToValueAtTime(freq * glide, t + dur);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(.0001, t + dur);
    o.connect(g); g.connect(out); if (wet) { const w = ctx.createGain(); w.gain.value = wet; g.connect(w); w.connect(out === sfx ? verbIn : mvIn); }
    o.start(t); o.stop(t + dur + .05);
  }
  function hiss(out, { dur = .12, freq = 2000, q = 1, gain = .2, type = "bandpass", sweep = null, at = 0, attack = .004, pan = 0, panTo = null, wet = 0 } = {}) {
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(), t = now() + at;
    s.buffer = noise; f.type = type; f.frequency.setValueAtTime(freq, t); if (sweep) for (const [k, v] of sweep) f.frequency.exponentialRampToValueAtTime(v, t + dur * k); f.Q.value = q;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(.0001, t + dur);
    let last = g; if (ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.setValueAtTime(pan, t); if (panTo != null) p.pan.linearRampToValueAtTime(panTo, t + dur); g.connect(p); last = p; }
    s.connect(f); f.connect(g); last.connect(out); if (wet) { const w = ctx.createGain(); w.gain.value = wet; last.connect(w); w.connect(out === sfx ? verbIn : mvIn); }
    s.start(t, Math.random() * .5); s.stop(t + dur + .02);
  }
  /* a bell: its inharmonic partials, the high ones dying first */
  function bell(out, f, { gain = .08, at = 0, dur = 3.5, wet = .7 } = {}) {
    [[1, 1, 1], [2.76, .45, .55], [5.4, .25, .3], [8.93, .12, .18]].forEach(([k, a, d]) => tone(out, f * k, { gain: gain * a, at, dur: dur * d, wet, attack: .004 }));
  }

  /* ── the generative ambience (until a recorded loop is added) ── */
  const NOTE = (n) => 440 * Math.pow(2, (n - 69) / 12);
  const CHORDS = [[45, 57, 60, 64, 71], [41, 53, 57, 60, 64], [48, 55, 59, 64, 67], [43, 55, 59, 62, 69]];   // Am9, Fmaj7, Cmaj7, G6/9: calm, unresolved
  const PENTA = [69, 72, 74, 76, 79, 81, 84];
  let chordI = 0;
  function pad(chord, dur) {
    const lp = ctx.createBiquadFilter(), g = ctx.createGain(), t = now(); lp.type = "lowpass"; lp.frequency.value = 520; lp.Q.value = .4;
    lp.frequency.setValueAtTime(420, t); lp.frequency.linearRampToValueAtTime(900, t + dur * .5); lp.frequency.linearRampToValueAtTime(420, t + dur);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.055, t + 4.5); g.gain.setValueAtTime(.055, t + dur - 5); g.gain.linearRampToValueAtTime(0, t + dur + 1);
    lp.connect(g); g.connect(music); const w = ctx.createGain(); w.gain.value = .6; g.connect(w); w.connect(mvIn);
    const oscs = [];
    chord.slice(1).forEach((n) => [-7, 7].forEach((det) => { const o = ctx.createOscillator(); o.type = "sawtooth"; o.frequency.value = NOTE(n); o.detune.value = det;
      const og = ctx.createGain(); og.gain.value = .12; o.connect(og); og.connect(lp); o.start(t); o.stop(t + dur + 1.2); oscs.push(o); }));
    const v = { stop() { oscs.forEach((o) => { try { o.stop(); } catch {} }); } }; voices.add(v); setTimeout(() => voices.delete(v), (dur + 1.5) * 1000);
  }
  function drone() {
    const lp = ctx.createBiquadFilter(), g = ctx.createGain(); lp.type = "lowpass"; lp.frequency.value = 260; g.gain.value = 0; ramp(g.gain, .16, 6);
    lp.connect(g); g.connect(music);
    const oscs = [[NOTE(33), "sine", 0], [NOTE(40), "sine", 3], [NOTE(45), "triangle", -4]].map(([f, type, det]) => { const o = ctx.createOscillator(); o.type = type; o.frequency.value = f; o.detune.value = det; o.connect(lp); o.start(); return o; });
    const lfo = ctx.createOscillator(), lg = ctx.createGain(); lfo.frequency.value = .04; lg.gain.value = 90; lfo.connect(lg); lg.connect(lp.frequency); lfo.start();
    const v = { stop() { oscs.forEach((o) => o.stop()); lfo.stop(); g.disconnect(); } }; voices.add(v);
  }
  function later(fn, min, max) { const go = () => { if (!on || !musicOn || el) return; fn(); timers.push(setTimeout(go, (min + Math.random() * (max - min)) * 1000)); }; timers.push(setTimeout(go, (min + Math.random() * (max - min)) * 1000)); }
  function generative() {
    drone();
    const next = () => { if (!on || !musicOn || el) return; pad(CHORDS[chordI++ % CHORDS.length], 14); timers.push(setTimeout(next, 12000)); }; next();
    later(() => bell(music, NOTE(PENTA[(Math.random() * PENTA.length) | 0]), { gain: .05, dur: 5 }), 5, 13);
    later(() => { const root = PENTA[(Math.random() * 3) | 0] - 12; [0, 3, 7, 10, 12].slice(0, 3 + ((Math.random() * 3) | 0)).forEach((s, i) =>
      tone(music, NOTE(root + s), { type: "triangle", gain: .05, dur: 2.2, at: i * .16, wet: .8, attack: .003 })); }, 16, 28);
  }
  function stopMusic() { timers.forEach(clearTimeout); timers = []; voices.forEach((v) => v.stop()); voices.clear();
    if (el) { try { el.pause(); } catch {} } }
  async function startMusic() {
    stopMusic();
    const m = files.music;
    if (m && conn !== "save") {   // the recorded loop, streamed (Opus where the browser plays it, AAC else)
      try {
        if (!el) { el = new Audio(); el.loop = true; el.preload = "auto"; el.crossOrigin = "anonymous";
          const ogg = m.ogg && el.canPlayType('audio/ogg; codecs="opus"'); el.src = new URL(`./audio/${ogg ? m.ogg : m.m4a}`, import.meta.url).href;
          elSrc = ctx.createMediaElementSource(el); elSrc.connect(music); }
        await el.play(); return;
      } catch (e) { console.warn("music file", e); el = null; }
    }
    generative();
  }

  /* ── effects: recorded when listed in audio.json, else synthesised ── */
  const buffers = new Map();
  async function loadFx() {
    if (conn === "save") return;
    for (const [name, f] of Object.entries(files.sfx || {})) {
      try { const r = await fetch(new URL(`./audio/${f}`, import.meta.url).href); if (r.ok) buffers.set(name, await ctx.decodeAudioData(await r.arrayBuffer())); } catch {}
    }
  }
  const SYN = {
    tap() { tone(sfx, 1320, { dur: .07, gain: .05, wet: 0, attack: .002 }); tone(sfx, 2640, { dur: .04, gain: .015, wet: 0, attack: .002 }); },
    whoosh() { hiss(sfx, { dur: .55, freq: 380, type: "lowpass", q: .6, gain: .16, sweep: [[.45, 2600], [1, 500]], attack: .18, pan: -.5, panTo: .5, wet: .25 }); },
    shuffle() { for (let i = 0; i < 11; i++) hiss(sfx, { dur: .045, freq: 3200 + Math.random() * 900, q: .9, gain: .12, at: i * .032 + Math.random() * .01 });
      hiss(sfx, { dur: .18, freq: 1800, q: .5, gain: .08, at: .38 }); },
    pick() { hiss(sfx, { dur: .07, freq: 2600, q: 2, gain: .1 }); },
    flip() { hiss(sfx, { dur: .24, freq: 900, sweep: [[1, 3800]], q: 1.2, gain: .14 }); bell(sfx, NOTE(88), { gain: .03, at: .14, dur: 2.2 }); },
    page() { hiss(sfx, { dur: .22, freq: 2400, q: .7, gain: .12, sweep: [[1, 4200]], attack: .03 }); hiss(sfx, { dur: .16, freq: 3600, q: .8, gain: .07, at: .16, sweep: [[1, 1800]] }); },
    candle() { hiss(sfx, { dur: .7, freq: 300, type: "lowpass", q: .7, gain: .2, sweep: [[.35, 1700], [1, 520]], attack: .12, wet: .3 });
      for (let i = 0; i < 4; i++) hiss(sfx, { dur: .012, freq: 3000 + Math.random() * 2000, q: 4, gain: .06, at: .25 + Math.random() * .5 }); },
    shimmer() { for (let i = 0; i < 9; i++) tone(sfx, 1800 + Math.random() * 3600, { dur: 1.4 + Math.random(), gain: .018, at: i * .045, wet: .9, attack: .02 });
      tone(sfx, NOTE(84), { dur: 2.4, gain: .02, glide: 1.5, wet: .9, attack: .3 }); },
    chest() { tone(sfx, 82.4, { dur: .45, gain: .25, type: "triangle", wet: .1 }); hiss(sfx, { dur: .3, freq: 260, type: "lowpass", gain: .15 });
      tone(sfx, 118, { dur: .6, gain: .05, type: "sawtooth", glide: 1.5, at: .05, wet: 0 });
      [84, 88, 91, 96].forEach((n, i) => bell(sfx, NOTE(n), { gain: .045, at: .35 + i * .1, dur: 3 })); },
    coin() { [[96, 0], [100, .07], [103, .16]].forEach(([n, at]) => bell(sfx, NOTE(n), { gain: .04, at, dur: 1.4, wet: .4 })); },
    wipe() { hiss(sfx, { dur: .14, freq: 1400, q: .6, gain: .05, type: "lowpass" }); },
    reveal() { [79, 83, 86, 91].forEach((n, i) => bell(sfx, NOTE(n), { gain: .045, at: i * .13, dur: 3.2 })); },
  };
  const GAP = { wipe: 90, whoosh: 280, tap: 60, coin: 200 };
  function duck(ms = 2600) { ducked++; ramp(music.gain, musicLevel(), .25); clearTimeout(unduck);
    unduck = setTimeout(() => { ducked = 0; ramp(music.gain, musicLevel(), 1.6); }, ms); }

  function onHidden(hidden) {
    if (!on) return;
    if (hidden) { ramp(master.gain, 0, .4); setTimeout(() => { if (document.hidden || hiddenTg) { if (el) el.pause(); ctx.suspend(); } }, 450); }
    else { ctx.resume(); if (el && musicOn) el.play().catch(() => {}); levels(1.2); }
  }
  let hiddenTg = false;
  document.addEventListener("visibilitychange", () => onHidden(document.hidden));
  try { if (B && B.tg && B.tg.onEvent) { B.tg.onEvent("deactivated", () => { hiddenTg = true; onHidden(true); }); B.tg.onEvent("activated", () => { hiddenTg = false; onHidden(false); }); } } catch {}

  const api = {
    get on() { return on; },
    async enable({ music: m = true, sfx: s = true } = {}) {   // after the first touch (the context is already unlocked)
      musicOn = m; sfxOn = s; if (on) { levels(); return; } on = true;
      try { await ctx.resume(); } catch {}
      levels(1.5); if (musicOn) startMusic(); loadFx();
    },
    disable() { if (!on) return; on = false; levels(.6); setTimeout(() => { if (!on) { stopMusic(); ctx.suspend(); } }, 700); },
    setMusic(v) { musicOn = !!v; levels(); if (!on) return; if (musicOn) { if (el) el.play().catch(() => {}); else if (!voices.size) startMusic(); } else setTimeout(() => { if (!musicOn) stopMusic(); }, 1300); },
    setSfx(v) { sfxOn = !!v; levels(); },
    duck,
    play(name) {
      if (!on || !sfxOn) return; const t = performance.now(); if (GAP[name] && t - (lastAt[name] || 0) < GAP[name]) return; lastAt[name] = t;
      if (name === "reveal" || name === "chest") duck();
      try { const b = buffers.get(name); if (b) { const s = ctx.createBufferSource(); s.buffer = b; s.connect(sfx); s.start(); return; } if (SYN[name]) SYN[name](); } catch {}
    },
    names: Object.keys(SYN),
  };
  return api;
}

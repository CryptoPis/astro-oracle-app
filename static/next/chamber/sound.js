/* Astro Room: sound. One AudioContext, made and resumed inside the first touch by main.js and never closed. A small mixer:
   master -> music (the recorded forest-ambient bed), ambience (a gust of wind now and then) and effects. /next has no
   fire and no rain: amb-fire.m4a and amb-rain.m4a stay in static/chamber/audio for "/", never fetched here (the fire
   recording's own crackle read as a rattle on phones).
   Everything recorded is decoded once into buffers (static/chamber/audio/audio.json, scripts/room2_assets.py): the
   music plays from an AudioBufferSourceNode with loop on, made seamless once per buffer (seamLoop: a quiet zero-crossing
   cut, the tail crossfaded into the head), so it never clicks, gaps or cuts out. A gust fades in and out (gustVoice).
   - /next's music is its own bed (audio.json "music_next": music-next.m4a, Pixabay "Mystic Forest Ambient", by
     canary-tools/next_music_audio.py); music.m4a (the dark drone: 50-75 Hz held most of its energy, a low "uuu" on a
     phone, and its 344-386 Hz notes) stays for "/". The music and the gusts pass a 90 Hz high-pass (LOWCUT, 4 poles)
     before the master, so a steady sub-100 Hz tone can never come back.
   - No click: every gain and every source starts and stops on a ramp of at least 20 ms (EDGE): ramp() holds the value
     where a cancelled ramp was (cancelAndHoldAtTime), a buffer fades in, a synthesised attack is never shorter.
   No generated music. Effects without a recorded file are synthesised (a tap, a chime, the coin's bells...).
   - The white owl's hoot is a real tawny owl (audio.json "owl": owl-1.m4a, owl-2.m4a, cut from Sean Townsend's recording,
     CC BY 3.0, docs/ASSETS.md; a key "/" never reads): a variant at random, never the same one twice in a row. It is
     never synthesised: with no file (Data Saver, a failed fetch) the owl is silent.
   - The profile's switches: music (the music and the gusts) and effects.
   - Data Saver / 2G: nothing is downloaded; only the synthesised effects play.
   - The page hidden (visibilitychange, Telegram's deactivated): everything fades out and the context sleeps; back
     (visible, Telegram's activated, or the next touch if the WebView still holds it): resumed, faded in.
   - Ducking: the music and the gusts step down under a reading's reveal and the chest's chime; the music alone steps
     down 4 dB while the owl hoots (hush).
   - debug(): what every file and bus is doing (main.js shows it with ?debug=sound). The files carry the chamber's
     content hash (?v=), so a phone never keeps an old recording.
   SOUND_MODE (below) picks what of all this /next actually plays; nothing above is deleted, "full" brings it back. */

/* SOUND_MODE, the one switch (2026-11-29: the owner's phone dropped the sound for 40-80 ms, then clicked, mostly as a
   station opened or the screen changed; /next is silent until a lighter sound set is made):
   - "owl-only": the white owl's recorded hoot (owl-1/owl-2.m4a) on a TAP, nothing else. No music bed, no gusts, no
     effects (tap, whoosh, pages, chimes, reveal, coin, chest...), no crystal-ball breath, no shuffle or flip, no raven,
     no purr, no rare unprompted hoot. Their files are never fetched or decoded, the synthesiser (its noise buffer and
     2.2 s reverb) is never built, and no AudioContext exists before the first owl tap: that tap, a user gesture, makes
     and unlocks it (main.js). The profile's music/effects switches are hidden; its sound switch and the room's sound
     button still mute the owl.
   - "calm" (2026-12-15, the owner: "mysterious, mystical, quiet and pleasant, never intrusive"): the lighter set. The
     music bed (a little lower), the gusts, the owl (taps and its rare call), the tower's omens (omens(): a far singing
     bowl, a faint whisper, the old floor creaking, 60-120 s apart, at the edge of hearing) and the magic moments only:
     a reading's reveal, the glass's answer and the chest as a Tibetan singing bowl and crystal glass. Nothing plays
     as a station opens or on a tap (no tap, whoosh, pick, page, candle, shimmer...), the moment the old dropouts came;
     the synthesiser is built while the room idles, never at a reveal.
     2026-12-16 (the owner: "every station with its own sound"): each station has its own voice, at the edge of hearing.
     As a station's scene settles (SIG_DELAY after it opens, never at the open itself, the old dropout moment) one soft
     signature plays once (SIG: the cat purrs, the candles catch, the cards riffle, the bowl rings on the rug...), and
     inside a station its own small effects play again, softer than "full" (SOFT, gain MODE.soft): pages, the purr, a
     candle, the shimmer, the coin. Still never on a tap, a whoosh, or as a station opens (opts.open).
   - "full": everything above (the music bed, the gusts, every effect), the context made at the first touch anywhere. */
export const SOUND_MODE = "calm";
const MODES = {
  "owl-only": { only: new Set(["owl"]), bed: false, calls: false, eager: false, omens: false, music: 1 },
  calm: { only: new Set(["owl", "reveal", "chime", "chest", "bowl", "purr", "candle", "page", "shimmer", "shuffle", "flip", "coin", "breath", "wipe"]),
    bed: true, calls: true, eager: true, omens: true, music: .75, sig: true, openFx: false, soft: .5 },
  full: { only: null, bed: true, calls: true, eager: true, omens: true, music: 1, sig: false, openFx: true, soft: 1 },
};
/* only: the sounds play() lets through (null = all); bed: the music and the gusts; calls: the owl's rare unprompted hoot;
   eager: the first touch anywhere makes the context (main.js and the gate in app-next.html read it); omens: the tower's
   rare quiet voices; music: the bed's level against BUS.music; sig: a station's signature as its scene settles; openFx: the
   sound played as a station opens (main.js OPEN_FX, opts.open); soft: the gain of the station effects (SOFT) */
export const MODE = MODES[SOUND_MODE] || MODES.full;
const allowed = (name) => !MODE.only || MODE.only.has(name);
const SOFT = new Set(["purr", "candle", "page", "shimmer", "shuffle", "flip", "coin", "breath", "wipe"]);   // a station's own small effects
export const SIG_DELAY = 1800;   // ms after a station opens: its scene has faded in, its video runs, nothing else is loading

const BUS = { music: .34, amb: .55, sfx: .62 }, DUCK = .4, HUSH = .63;   // HUSH: the music under the owl's hoot (-4 dB)
const LOOPS = { music: { xf: 2 } };   // seamLoop per loop: crossfade (s), the bed's own 2 s fades
const LOWCUT = 90, EDGE = .02;   // the music and gusts' high-pass (Hz); the shortest gain ramp (s)

/* a seamless loop, made once per decoded buffer, in place (no copy): the region [its first sound, + dur] (one AAC decoder
   keeps its priming silence at the head, another trims it; the padding at the tail is cut too), then its last xf seconds
   crossfaded with equal power into its head. The loop runs [start, end): the cut (end) is a quiet zero crossing, and the
   sample after the cut is the head's first, so the seam is as smooth as the recording itself. Returns [loopStart, loopEnd]
   in seconds. */
const SEAMED = new WeakMap();
export function seamLoop(buf, m, { xf = 1 } = {}) {
  if (SEAMED.has(buf)) return SEAMED.get(buf);
  const sr = buf.sampleRate, ch = Array.from({ length: buf.numberOfChannels }, (_, c) => buf.getChannelData(c)), L = ch[0].length, B = 256;
  const blockRms = (i) => { let e = 0, n = 0; for (const d of ch) for (let j = i; j < Math.min(L, i + B); j++, n++) e += d[j] * d[j]; return Math.sqrt(e / Math.max(1, n)); };
  let ref = 0; for (let i = 0; i + B <= Math.min(L, 2 * sr); i += B) ref = Math.max(ref, blockRms(i));
  const quiet = Math.max(1e-4, ref * .02), edge = Math.round(sr * .2);
  let a = 0; while (a < edge && a + B < L && blockRms(a) < quiet) a += B;
  let e = Math.min(L, a + Math.round((m && m.dur ? m.dur : buf.duration) * sr)); while (e - B > a && L - e < edge && blockRms(e - B) < quiet) e -= B;
  const C = Math.min(Math.round(xf * sr), Math.floor((e - a) / 4));
  let k = e - C, best = Infinity;   // the cut: the quietest zero crossing in the last 30 ms before e - C
  for (let j = e - C, lo = Math.max(a + 2 * C, e - C - Math.round(sr * .03)); j > lo; j--) {
    let cost = 0; for (const d of ch) cost += Math.abs(d[j]) + Math.abs(d[j] - d[j - 1]) + (d[j] * d[j - 1] > 0 ? .01 : 0);
    if (cost < best) { best = cost; k = j; }
  }
  for (let i = 0; i < C; i++) {   // equal power (the music's tail and head are not one waveform: their powers add)
    const t = (i + .5) / C, fi = Math.sin(t * Math.PI / 2), fo = Math.cos(t * Math.PI / 2);
    for (const d of ch) d[a + i] = d[a + i] * fi + d[k + i] * fo;
  }
  const span = [a / sr, k / sr]; SEAMED.set(buf, span); return span;
}
export const prepLoop = (name, buf, m) => seamLoop(buf, m, LOOPS[name]);
/* a gust of wind: it fades in and out (at least 300 ms each way), never starts or stops at full level */
export function gustVoice(ctx, buf, out, { gain = .5, rate = 1, pan = 0, fade = .6, at = 0 } = {}) {
  const s = ctx.createBufferSource(), g = ctx.createGain(), t = ctx.currentTime + .02 + at, len = buf.duration / rate, f = Math.max(.3, Math.min(fade, len / 3));
  s.buffer = buf; s.playbackRate.value = rate;
  g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + f); g.gain.setValueAtTime(gain, t + len - f); g.gain.linearRampToValueAtTime(0, t + len);
  let last = g; if (pan && ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.value = pan; g.connect(p); last = p; }
  s.connect(g); last.connect(out); s.start(t); s.stop(t + len + .02); return { src: s, g, t, len, fade: f };
}

export function createSound({ ctx, B, conn = "ok", files = {} }) {
  const now = () => ctx.currentTime, url = (f) => new URL(`../../chamber/audio/${f}${new URL(import.meta.url).search}`, import.meta.url).href;
  const master = ctx.createGain(), music = ctx.createGain(), amb = ctx.createGain(), sfx = ctx.createGain();
  for (const g of [master, music, amb, sfx]) g.gain.value = 0;
  const lowcut = [0, 1].map(() => { const f = ctx.createBiquadFilter(); f.type = "highpass"; f.frequency.value = LOWCUT; f.Q.value = .707; return f; });
  music.connect(lowcut[0]); amb.connect(lowcut[0]); lowcut[0].connect(lowcut[1]); lowcut[1].connect(master); sfx.connect(master); master.connect(ctx.destination);
  let on = false, musicOn = true, sfxOn = true, ducked = false, unduck = 0, hushed = false, unhush = 0, hidden = document.hidden, scene = "room", gustT = 0;
  const lastAt = {}, buffers = new Map(), status = {}, played = [], loops = new Map();

  /* a gain moves on a ramp: a ramp cut short is held where it was (cancelScheduledValues alone drops it back to its start) */
  function ramp(param, to, s) {
    const t = now();
    if (param.cancelAndHoldAtTime) param.cancelAndHoldAtTime(t); else { param.cancelScheduledValues(t); param.setValueAtTime(param.value, t); }
    param.linearRampToValueAtTime(to, t + Math.max(EDGE, s));
  }
  const bg = () => (on && musicOn ? (ducked ? DUCK : 1) : 0);
  const mus = () => BUS.music * MODE.music * bg() * (hushed && !ducked ? HUSH : 1);   // a reveal's duck is already deeper than the owl's hush
  function levels(s = .8) {
    ramp(master.gain, on && !hidden ? 1 : 0, s); ramp(music.gain, mus(), s * 1.5); ramp(amb.gain, BUS.amb * bg(), s * 1.5);
    ramp(sfx.gain, on && sfxOn ? BUS.sfx : 0, .2);
  }
  /* the music alone steps 4 dB down for ms (the owl's hoot), quickly, and comes back slowly */
  function hush(ms) {
    hushed = true; ramp(music.gain, mus(), .08); clearTimeout(unhush);
    unhush = setTimeout(() => { hushed = false; ramp(music.gain, mus(), .7); }, ms);
  }

  /* ── recorded sound: fetched and decoded once (never on Data Saver / 2G) ── */
  const OWLS = (files.owl || []).map((e, i) => ["owl-" + (i + 1), e]);   // the recorded hoots, decoded as "owl-1", "owl-2"...
  const meta = (name) => (name === "music" ? files.music_next || files.music : (files.amb || {})[name] || (files.sfx || {})[name] || (OWLS.find(([k]) => k === name) || [])[1]);
  function decode(name) {
    if (buffers.has(name)) return buffers.get(name);
    const m = meta(name);
    status[name] = !m ? "no file" : conn === "save" ? "skipped (Data Saver)" : "loading";
    const p = !m || conn === "save" ? Promise.resolve(null)
      : fetch(url(m.file)).then((r) => { if (!r.ok) throw new Error("http " + r.status); return r.arrayBuffer(); })
        .then((a) => new Promise((res, rej) => ctx.decodeAudioData(a, res, (e) => rej(e || new Error("decode")))))
        .then((b) => { status[name] = `ok ${b.duration.toFixed(1)}s`; return b; })
        .catch((e) => { status[name] = "error: " + ((e && e.message) || e); return null; });
    buffers.set(name, p); return p;
  }
  async function startLoop(name, out, fade = 3) {
    if (loops.has(name)) return;
    loops.set(name, null);   // claimed: one voice per loop
    const buf = await decode(name);
    if (!buf || !on || loops.get(name) !== null) { if (loops.get(name) === null) loops.delete(name); return; }
    const src = ctx.createBufferSource(), g = ctx.createGain(); src.buffer = buf; src.loop = true;
    [src.loopStart, src.loopEnd] = prepLoop(name, buf, meta(name));
    g.gain.value = 0; src.connect(g); g.connect(out); src.start(0, src.loopStart);
    ramp(g.gain, 1, fade); loops.set(name, { src, g });
  }
  function stopLoop(name, fade = 1.2) {
    const v = loops.get(name); loops.delete(name); if (!v) return;
    ramp(v.g.gain, 0, fade); setTimeout(() => { try { v.src.stop(); } catch {} v.g.disconnect(); }, fade * 1000 + 80);
  }
  /* which scene is on screen (the stations tell it, often twice: as the walk begins and as the scene shows; debug shows it):
     the mix is the same everywhere; a new station gets its signature (MODE.sig) */
  function setScene(s) { const was = scene; scene = s || "room"; if (scene !== was) { if (scene === "room") clearTimeout(sigT); else signature(scene); } }
  /* a gust of wind now and then, from one side or the other */
  function gusts() {
    clearTimeout(gustT);
    gustT = setTimeout(async () => {
      if (on && musicOn && !hidden) {
        const buf = await decode("wind");
        if (buf) gustVoice(ctx, buf, amb, { gain: .35 + Math.random() * .45, rate: .85 + Math.random() * .3, pan: (Math.random() - .5) * 1.4, fade: .6 + Math.random() * .6 });
      }
      gusts();
    }, (22 + Math.random() * 30) * 1000);
  }
  /* the tower's omens, in the room only, rarely and softly, at the edge of hearing (60-120 s apart, never under a reading):
     a far singing bowl (most often), a faint whisper from a corner, the old floor creaking. Synthesised, through the
     gusts' bus (the music switch silences them too) */
  let omenT = 0;
  const OMENS = {
    whisper() { const pan = (Math.random() < .5 ? -1 : 1) * (.4 + Math.random() * .45), n = 4 + Math.floor(Math.random() * 4); let at = 0;
      for (let i = 0; i < n; i++) { const d = .09 + Math.random() * .14;
        hiss({ dur: d + .14, freq: 1700 + Math.random() * 1300, q: 2.2, gain: .012 + Math.random() * .012, at, attack: .05, wet: .8, out: amb, pan }); at += d + Math.random() * .08; } },
    creak() { synth(); const t = now() + .02, o = ctx.createOscillator(), f = ctx.createBiquadFilter(), g = ctx.createGain(), len = .6 + Math.random() * .7;
      o.type = "triangle"; o.frequency.setValueAtTime(60 + Math.random() * 25, t); for (let i = 1; i <= 8; i++) o.frequency.linearRampToValueAtTime(50 + Math.random() * 50, t + len * i / 8);
      f.type = "bandpass"; f.frequency.value = 450 + Math.random() * 300; f.Q.value = 3.5;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.018, t + .15); g.gain.setValueAtTime(.018, t + len - .15); g.gain.linearRampToValueAtTime(0, t + len);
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
    if (go && MODE.bed) { startLoop("music", music, 6); gusts(); if (MODE.omens) omens(); }
    else { stopLoop("music"); clearTimeout(gustT); clearTimeout(omenT); }
  }

  /* ── synthesised effects (no file, or Data Saver): a tone with an envelope, a filtered noise, a bell. The reverb (a
     2.2 s stereo impulse) and the noise buffer are built on the first synthesised sound only (never in "owl-only") ── */
  let verb = null, verbIn = null, noise = null;
  function synth() {
    if (noise) return;
    verb = ctx.createConvolver(); verbIn = ctx.createGain(); verbIn.gain.value = .8;
    const len = Math.round(ctx.sampleRate * 2.2), ir = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); let lp = 0;
      for (let i = 0; i < len; i++) { const t = i / len; lp += ((Math.random() * 2 - 1) - lp) * (.55 - .45 * t); d[i] = lp * Math.pow(1 - t, 2.2); } }
    verb.buffer = ir; verbIn.connect(verb); verb.connect(sfx);
    noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate); const d = noise.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }
  /* a voice placed left or right (the room's omens come from its corners) */
  function panned(pan, out) { if (!pan || !ctx.createStereoPanner) return out; const p = ctx.createStereoPanner(); p.pan.value = pan; p.connect(out); return p; }
  let K = 1;   // the synthesiser's level: MODE.soft while a station's small effect (SOFT) plays, else 1
  function tone(freq, { dur = 2, gain = .1, type = "sine", at = 0, attack = .01, wet = .4, glide = 0, det = 0, out = sfx, pan = 0 } = {}) {
    synth(); gain *= K; const o = ctx.createOscillator(), g = ctx.createGain(), t = now() + at; o.type = type; o.frequency.setValueAtTime(freq, t); attack = Math.max(attack, Math.min(EDGE, dur / 3));
    if (glide) o.frequency.exponentialRampToValueAtTime(freq * glide, t + dur); o.detune.value = det;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(.0001, t + dur);
    o.connect(g); g.connect(panned(pan, out)); if (wet) { const w = ctx.createGain(); w.gain.value = wet; g.connect(w); w.connect(verbIn); }
    o.start(t); o.stop(t + dur + .05);
  }
  function hiss({ dur = .12, freq = 2000, q = 1, gain = .2, type = "bandpass", sweep = null, at = 0, attack = .004, wet = 0, out = sfx, pan = 0 } = {}) {
    synth(); gain *= K; const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(), t = now() + at; attack = Math.max(attack, Math.min(EDGE, dur / 3));
    s.buffer = noise; f.type = type; f.frequency.setValueAtTime(freq, t); if (sweep) for (const [k, v] of sweep) f.frequency.exponentialRampToValueAtTime(v, t + dur * k); f.Q.value = q;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(.0001, t + dur);
    s.connect(f); f.connect(g); g.connect(panned(pan, out)); if (wet) { const w = ctx.createGain(); w.gain.value = wet; g.connect(w); w.connect(verbIn); }
    s.start(t, Math.random() * .5); s.stop(t + dur + .02);
  }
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
  /* each station's own voice (MODE.sig): played once as its scene settles, very soft (the room's omens' level, a little
     above): recorded where a file exists (the purr, the cards), otherwise the synthesiser */
  const fileSig = (name, gain) => decode(name).then((b) => { if (b && on && sfxOn) playBuffer(b, { gain }); else if (!b && SYN[name]) SYN[name](); });
  const SIG = {
    tarot: () => fileSig("flip", .35),
    sphere: () => { hiss({ dur: 1.6, freq: 500, type: "lowpass", q: .5, gain: .045, sweep: [[.5, 1500], [1, 420]], attack: .6, wet: .6 }); glass(NOTE(93), { gain: .012, at: .7, dur: 3.5 }); },
    coffee: () => { hiss({ dur: 1.4, freq: 700, type: "lowpass", q: .5, gain: .04, sweep: [[.6, 1600], [1, 500]], attack: .5, wet: .4 }); bowl(NOTE(69), { gain: .012, at: .6, dur: 4 }); },
    moon: () => { glass(NOTE(88), { gain: .016, dur: 4.5 }); glass(NOTE(95), { gain: .01, at: .35, dur: 4 }); },
    aura: () => { for (let i = 0; i < 7; i++) tone(1900 + Math.random() * 3000, { dur: 1.6 + Math.random(), gain: .008, at: i * .07, wet: .9, attack: .03 }); },
    num: () => [79, 83, 86].forEach((n, i) => bell(NOTE(n), { gain: .016, at: i * .22, dur: 2.6, wet: .6 })),
    dream: () => { hiss({ dur: 2, freq: 420, type: "lowpass", q: .5, gain: .035, sweep: [[.5, 1100], [1, 380]], attack: .8, wet: .7 }); glass(NOTE(81), { gain: .01, at: 1, dur: 4 }); },
    horo: () => { glass(NOTE(86), { gain: .016, dur: 4 }); glass(NOTE(91), { gain: .011, at: .2, dur: 3.6 }); glass(NOTE(98), { gain: .007, at: .4, dur: 3 }); },
    chart: () => { hiss({ dur: .3, freq: 2200, q: .7, gain: .04, sweep: [[1, 3800]], attack: .05 }); bell(NOTE(74), { gain: .014, at: .25, dur: 3, wet: .7 }); },
    advisor: () => { hiss({ dur: .8, freq: 300, type: "lowpass", q: .7, gain: .07, sweep: [[.35, 1500], [1, 500]], attack: .15, wet: .3 }); bowl(NOTE(60), { gain: .014, at: .5, dur: 5 }); },
    gift: () => [[96, 0], [100, .09], [103, .2]].forEach(([n, at]) => bell(NOTE(n), { gain: .012, at, dur: 1.6, wet: .5 })),
    candles: () => { hiss({ dur: .8, freq: 300, type: "lowpass", q: .7, gain: .06, sweep: [[.35, 1500], [1, 500]], attack: .15, wet: .3 }); hiss({ dur: .8, freq: 320, type: "lowpass", q: .7, gain: .05, at: .55, sweep: [[.35, 1600], [1, 520]], attack: .15, wet: .3 }); },
    cat: () => fileSig("purr", .35),
    wish: () => { hiss({ dur: .8, freq: 300, type: "lowpass", q: .7, gain: .06, sweep: [[.35, 1500], [1, 500]], attack: .15, wet: .3 }); glass(NOTE(90), { gain: .012, at: .6, dur: 4 }); },
    fate: () => { hiss({ dur: .35, freq: 1800, q: .7, gain: .045, sweep: [[1, 3600]], attack: .05 }); bowl(NOTE(57), { gain: .014, at: .3, dur: 5 }); },
    academy: () => [74, 78, 81].forEach((n, i) => glass(NOTE(n), { gain: .011, at: i * .18, dur: 3.2 })),
    meditation: () => bowl(NOTE(62), { gain: .022, dur: 8, wet: .85 }),
    letters: () => { fileSig("page", .25); glass(NOTE(83), { gain: .01, at: .45, dur: 3.5 }); glass(NOTE(88), { gain: .008, at: .75, dur: 3.5 }); },   // paper, then two soft bells
    rituals: () => { fileSig("page", .3); glass(NOTE(86), { gain: .01, at: .5, dur: 4 }); bowl(NOTE(60), { gain: .012, at: .8, dur: 5 }); },   // a page turns, a far crystal bell, a low bowl
    newyear: () => { [88, 91, 95, 100, 95, 100].forEach((n, i) => bell(NOTE(n), { gain: .011, at: i * .13, dur: 1.8, wet: .55 }));
      for (let i = 0; i < 6; i++) tone(2600 + Math.random() * 2600, { dur: 1.2, gain: .006, at: .9 + i * .06, wet: .9, attack: .02 }); },   // little bells, then a shimmer of snow
    chinese: () => { [69, 72, 74, 76, 79].forEach((n, i) => tone(NOTE(n + 12), { dur: 2.2, gain: .009, at: i * .16, wet: .8, attack: .004 })); bowl(NOTE(57), { gain: .012, at: .9, dur: 5 }); },   // a pentatonic pluck, then a far gong
  };
  let sigT = 0;
  function signature(id) {
    clearTimeout(sigT); if (!MODE.sig || !SIG[id]) return;
    sigT = setTimeout(() => { if (on && sfxOn && !hidden && scene === id) { try { SIG[id](); played.unshift("sig:" + id); played.length = Math.min(played.length, 5); } catch {} } }, SIG_DELAY);
  }
  /* the white owl: a recorded hoot (-16 LUFS, peak <= -3 dBFS in the file), a variant at random but never the last one
     again; the music steps 4 dB down for the hoot's length. o.gain: the room's rare call is quieter than a tap */
  let lastOwl = -1;
  async function owl(o = {}) {
    if (!OWLS.length) return;
    const n = OWLS.length, i = lastOwl < 0 || n < 2 ? Math.floor(Math.random() * n) : (lastOwl + 1 + Math.floor(Math.random() * (n - 1))) % n;
    lastOwl = i;
    const b = await decode(OWLS[i][0]); if (!b || !on || !sfxOn) return;
    hush(Math.round(b.duration * 1000)); playBuffer(b, { gain: o.gain || 1 });
  }
  const GAP = { wipe: 90, whoosh: 280, tap: 60, coin: 200, raven: 4000, owl: 2500, purr: 3000 };   // owl: one hoot per 2.5 s
  function duck(ms = 2600) { ducked = true; levels(.25); clearTimeout(unduck); unduck = setTimeout(() => { ducked = false; levels(1.6); }, ms); }
  function playBuffer(buf, { gain = 1, rate = 1, pan = 0 } = {}) {
    const s = ctx.createBufferSource(), g = ctx.createGain(), t = now(); s.buffer = buf; s.playbackRate.value = rate; s.connect(g);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + EDGE);   // a file's first sample is never a step
    let last = g; if (pan && ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.value = pan; g.connect(p); last = p; }
    last.connect(sfx); s.start(t); return s;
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

  /* the small effects come first, the music last (the biggest file); only what the mode can play */
  function preload() { if (conn === "save") return; [...Object.keys(files.sfx || {}).filter(allowed), ...OWLS.map(([k]) => k), ...(MODE.bed ? ["wind"] : [])].forEach(decode); }
  /* the profile's music/effects switches: "owl-only" hides them, the owl follows the sound switch alone */
  const mixOf = (m, s) => (MODE.bed ? [!!m, !!s] : [false, true]);

  return {
    get on() { return on; },
    get scene() { return scene; },
    mode: SOUND_MODE,
    async enable({ music: m = true, sfx: s = true } = {}) {   // after the first touch (the context is already unlocked)
      [musicOn, sfxOn] = mixOf(m, s); if (on) { levels(); background(musicOn); return; } on = true;
      try { await ctx.resume(); } catch {}
      levels(1.5); preload(); background(musicOn);
      if (MODE.omens) (window.requestIdleCallback || ((f) => setTimeout(f, 1500)))(() => synth(), { timeout: 5000 });   // the reverb is ready before any reveal
    },
    disable() { if (!on) return; on = false; levels(.6); setTimeout(() => { if (!on) { background(false); ctx.suspend().catch(() => {}); } }, 700); },
    setMusic(v) { [musicOn] = mixOf(v, sfxOn); levels(); if (on) background(musicOn); },
    setSfx(v) { [, sfxOn] = mixOf(musicOn, v); levels(); },
    setScene,
    duck,
    /* o.call: the room's rare unprompted hoot (not a tap) */
    async play(name, opts) {
      if (!allowed(name) || (opts && opts.call && !MODE.calls) || (opts && opts.open && !MODE.openFx)) return;
      if (SOFT.has(name) && MODE.soft !== 1) opts = { ...(opts || {}), gain: ((opts && opts.gain) || 1) * MODE.soft };
      if (!on || !sfxOn) return; const t = performance.now(); if (GAP[name] && t - (lastAt[name] ?? -1e9) < GAP[name]) return; lastAt[name] = t;   // a fresh page's first tap is never swallowed
      if (name === "reveal" || name === "chest") duck();
      played.unshift(name); played.length = Math.min(played.length, 5);
      if (name === "owl") return owl(opts || {});
      try { const b = meta(name) ? await decode(name) : null; if (b) { playBuffer(b, opts); return; } if (SYN[name]) { K = SOFT.has(name) ? MODE.soft : 1; try { SYN[name](opts || {}); } finally { K = 1; } } } catch {}
    },
    /* a held sound (the deck shuffled while held): loops until stop() */
    hold(name) {
      let src = null, g = null, dead = false;
      if (on && sfxOn && allowed(name)) decode(name).then((b) => { if (!b || dead) { if (!b && !dead && SYN[name]) SYN[name](); return; }
        src = ctx.createBufferSource(); g = ctx.createGain(); src.buffer = b; src.loop = true; g.gain.value = 0; src.connect(g); g.connect(sfx); src.start(); ramp(g.gain, 1, .08); });
      return { stop() { dead = true; if (src) { ramp(g.gain, 0, .15); const s = src; setTimeout(() => { try { s.stop(); } catch {} }, 200); } } };
    },
    /* the crystal ball while the hands are on it: a breath of filtered noise, no tone (its old chord held a 330-340 Hz
       triangle and 220/441/659 Hz sines, steady for seconds); set(p) swells it, brighter, as the ring fills; stop()
       fades it */
    hum() {
      if (!on || !sfxOn || !allowed("hum")) return { set() {}, stop() {} };
      synth(); const out = ctx.createGain(), bp = ctx.createBiquadFilter(), n = ctx.createBufferSource(), t = now();
      out.gain.setValueAtTime(0, t); out.gain.linearRampToValueAtTime(.05, t + .5);
      bp.type = "bandpass"; bp.frequency.value = 900; bp.Q.value = .7;
      n.buffer = noise; n.loop = true; n.connect(bp); bp.connect(out); out.connect(sfx);
      const w = ctx.createGain(); w.gain.value = .45; out.connect(w); w.connect(verbIn);
      n.start(t, Math.random() * .5);
      let dead = false;
      return {
        set(p) { if (dead) return; ramp(out.gain, .05 + .09 * p, .15); ramp(bp.frequency, 900 + 1600 * p, .2); },
        stop() { if (dead) return; dead = true; ramp(out.gain, 0, .5); setTimeout(() => { try { n.stop(); } catch {} out.disconnect(); }, 650); },
      };
    },
    names: [...Object.keys(SYN), "raven", "purr", "owl"],
    sigs: Object.keys(SIG),
    sig(id) { if (on && SIG[id]) SIG[id](); },   // for checks and ?debug=sound
    omen(name) { if (on && OMENS[name]) OMENS[name](); },   // for checks and ?debug=sound
    debug() {
      const g = (n) => n.gain.value.toFixed(2);
      return { mode: SOUND_MODE, ctx: ctx.state, on, musicOn, sfxOn, hidden, scene, conn, buses: { master: g(master), music: g(music), gusts: g(amb), sfx: g(sfx) },
        loops: Object.fromEntries([...loops].map(([k, v]) => [k, v ? "playing " + g(v.g) : "starting"])), files: { ...status }, played: [...played],
        owl: lastOwl < 0 ? null : OWLS[lastOwl][0] };
    },
  };
}

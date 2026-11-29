/* Astro Room: sound. One AudioContext, made and resumed inside the first touch by main.js and never closed. A small mixer:
   master -> music (the recorded dark-ambient loop), ambience (the fire's crackle always low, a gust of wind now and
   then) and effects. /next has no rain (amb-rain.m4a stays in static/chamber/audio for "/", never fetched here).
   Everything recorded is decoded once into buffers (static/chamber/audio/audio.json, scripts/room2_assets.py): the
   loops play from AudioBufferSourceNodes with loop on, made seamless once per buffer (seamLoop: a quiet zero-crossing
   cut, the tail crossfaded into the head, the fire's sharpest pops softened), so they never click, gap or cut out.
   A gust fades in and out (gustVoice). No generated music. Effects without a recorded file are synthesised (a tap, a
   chime, the coin's bells, the owl's hoot...).
   - The profile's switches: music (the music and the ambience) and effects.
   - Data Saver / 2G: nothing is downloaded; only the synthesised effects play.
   - The page hidden (visibilitychange, Telegram's deactivated): everything fades out and the context sleeps; back
     (visible, Telegram's activated, or the next touch if the WebView still holds it): resumed, faded in.
   - Ducking: the music and the ambience step down under a reading's reveal and the chest's chime.
   - debug(): what every file and bus is doing (main.js shows it with ?debug=sound). The files carry the chamber's
     content hash (?v=), so a phone never keeps an old recording. */

const BUS = { music: .34, amb: .55, sfx: .62 }, DUCK = .4, HOO = .065;   // HOO: one hoot's peak (the owl stays under the music)
const SCENES = { room: { fire: .55 }, tarot: { fire: .4 }, sphere: { fire: .32 }, gift: { fire: .48 }, coffee: { fire: .5 },
  advisor: { fire: .36 }, dream: { fire: .3 }, moon: { fire: .18 }, aura: { fire: .34 }, horo: { fire: .22 } };   // her other stations (station2.js)
const LOOPS = { fire: { xf: 1, soften: 4 }, music: { xf: 1 } };   // seamLoop per loop: crossfade (s), pop softening (x RMS)

/* a seamless loop, made once per decoded buffer, in place (no copy): the region [its first sound, + dur] (one AAC decoder
   keeps its priming silence at the head, another trims it; the padding at the tail is cut too), its sharpest pops drawn
   down when soften > 0 (a peak above soften x its 300 ms RMS, 2 ms look-ahead, 40 ms release: the fire's loudest
   crackles, the same ones every 22 s, read as clicks), then its last xf seconds crossfaded with equal power into its
   head. The loop runs [start, end): the cut (end) is a quiet zero crossing, and the sample after the cut is the head's
   first, so the seam is as smooth as the recording itself. Returns [loopStart, loopEnd] in seconds. */
const SEAMED = new WeakMap();
export function seamLoop(buf, m, { xf = 1, soften = 0 } = {}) {
  if (SEAMED.has(buf)) return SEAMED.get(buf);
  const sr = buf.sampleRate, ch = Array.from({ length: buf.numberOfChannels }, (_, c) => buf.getChannelData(c)), L = ch[0].length, B = 256;
  const blockRms = (i) => { let e = 0, n = 0; for (const d of ch) for (let j = i; j < Math.min(L, i + B); j++, n++) e += d[j] * d[j]; return Math.sqrt(e / Math.max(1, n)); };
  let ref = 0; for (let i = 0; i + B <= Math.min(L, 2 * sr); i += B) ref = Math.max(ref, blockRms(i));
  const quiet = Math.max(1e-4, ref * .02), edge = Math.round(sr * .2);
  let a = 0; while (a < edge && a + B < L && blockRms(a) < quiet) a += B;
  let e = Math.min(L, a + Math.round((m && m.dur ? m.dur : buf.duration) * sr)); while (e - B > a && L - e < edge && blockRms(e - B) < quiet) e -= B;
  const C = Math.min(Math.round(xf * sr), Math.floor((e - a) / 4));
  if (soften > 0) {   // a soft peak limiter against the local RMS, on 64-sample blocks (cheap: ~1 % of the blocks are touched)
    const N = e - a, K = 64, nb = Math.ceil(N / K), bp = new Float64Array(nb), bk = new Float32Array(nb), gb = new Float32Array(nb).fill(1);
    for (const d of ch) for (let b = 0; b < nb; b++) { let p = 0, m = bk[b]; for (let j = a + b * K, z = Math.min(e, j + K); j < z; j++) { const v = d[j]; p += v * v; if (v > m) m = v; else if (-v > m) m = -v; } bp[b] += p; bk[b] = m; }
    const w = Math.max(1, Math.round(sr * .15 / K)); let sum = 0; for (let b = 0; b < Math.min(nb, w); b++) sum += bp[b];
    for (let b = 0; b < nb; b++) {   // the RMS over +- 150 ms (a running sum): a block's gain holds its peak to soften x it
      if (b + w < nb) sum += bp[b + w]; if (b - w - 1 >= 0) sum -= bp[b - w - 1];
      const lim = soften * Math.sqrt(Math.max(0, sum) / ((Math.min(nb - 1, b + w) - Math.max(0, b - w) + 1) * K * ch.length));
      if (bk[b] > lim) gb[b] = lim / bk[b];
    }
    // one block of look-ahead (a block's gain holds its neighbours'), then a 40 ms release; eased linearly inside each block,
    // both ends of a block's ramp at or under its own gain, so no peak escapes and the gain has no edge of its own
    const g = new Float32Array(nb), rel = 1 - Math.exp(-K / (.04 * sr));
    for (let b = 0; b < nb; b++) g[b] = Math.min(gb[b], b ? gb[b - 1] : 1, b + 1 < nb ? gb[b + 1] : 1);
    for (let b = 1; b < nb; b++) g[b] = Math.min(g[b], g[b - 1] + (1 - g[b - 1]) * rel);
    for (let b = 0; b < nb; b++) {
      const g0 = g[b], g1 = b + 1 < nb ? g[b + 1] : 1; if (g0 === 1 && g1 === 1) continue;
      for (const d of ch) for (let i = 0, j = a + b * K; i < K && j < e; i++, j++) d[j] *= g0 + (g1 - g0) * i / K;
    }
  }
  let k = e - C, best = Infinity;   // the cut: the quietest zero crossing in the last 30 ms before e - C
  for (let j = e - C, lo = Math.max(a + 2 * C, e - C - Math.round(sr * .03)); j > lo; j--) {
    let cost = 0; for (const d of ch) cost += Math.abs(d[j]) + Math.abs(d[j] - d[j - 1]) + (d[j] * d[j - 1] > 0 ? .01 : 0);
    if (cost < best) { best = cost; k = j; }
  }
  for (let i = 0; i < C; i++) {   // equal power (the fire and the music are not one waveform: their powers add)
    const t = (i + .5) / C, fi = Math.sin(t * Math.PI / 2), fo = Math.cos(t * Math.PI / 2);
    for (const d of ch) d[a + i] = d[a + i] * fi + d[k + i] * fo;
  }
  const span = [a / sr, k / sr]; SEAMED.set(buf, span); return span;
}
export const prepLoop = (name, buf, m) => seamLoop(buf, m, LOOPS[name]);   // main.js warmSound: the seam made while the room idles
/* a gust of wind: it fades in and out (at least 300 ms each way), never starts or stops at full level */
export function gustVoice(ctx, buf, out, { gain = .5, rate = 1, pan = 0, fade = .6, at = 0 } = {}) {
  const s = ctx.createBufferSource(), g = ctx.createGain(), t = ctx.currentTime + .02 + at, len = buf.duration / rate, f = Math.max(.3, Math.min(fade, len / 3));
  s.buffer = buf; s.playbackRate.value = rate;
  g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + f); g.gain.setValueAtTime(gain, t + len - f); g.gain.linearRampToValueAtTime(0, t + len);
  let last = g; if (pan && ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.value = pan; g.connect(p); last = p; }
  s.connect(g); last.connect(out); s.start(t); s.stop(t + len + .02); return { src: s, g, t, len, fade: f };
}

export function createSound({ ctx, B, conn = "ok", files = {}, pre = null }) {
  const now = () => ctx.currentTime, url = (f) => new URL(`../../chamber/audio/${f}${new URL(import.meta.url).search}`, import.meta.url).href;
  const master = ctx.createGain(), music = ctx.createGain(), amb = ctx.createGain(), sfx = ctx.createGain();
  for (const g of [master, music, amb, sfx]) g.gain.value = 0;
  music.connect(master); amb.connect(master); sfx.connect(master); master.connect(ctx.destination);
  let on = false, musicOn = true, sfxOn = true, ducked = false, unduck = 0, hidden = document.hidden, scene = "room", gustT = 0;
  const lastAt = {}, buffers = new Map(), status = {}, played = [], loops = new Map(), lanes = { fire: ctx.createGain() };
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
  async function startLoop(name, out, fade = 3) {
    if (loops.has(name)) return;
    loops.set(name, null);   // claimed: one voice per loop
    const buf = await decode(name);
    if (!buf || !on || loops.get(name) !== null) { if (loops.get(name) === null) loops.delete(name); return; }
    const src = ctx.createBufferSource(), g = ctx.createGain(); src.buffer = buf; src.loop = true;
    [src.loopStart, src.loopEnd] = prepLoop(name, buf, meta(name));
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
        if (buf) gustVoice(ctx, buf, amb, { gain: .35 + Math.random() * .45, rate: .85 + Math.random() * .3, pan: (Math.random() - .5) * 1.4, fade: .6 + Math.random() * .6 });
      }
      gusts();
    }, (22 + Math.random() * 30) * 1000);
  }
  function background(go) {
    if (go) { startLoop("fire", lanes.fire, 4); startLoop("music", music, 6); setScene(scene); gusts(); }
    else { ["fire", "music"].forEach((n) => stopLoop(n)); clearTimeout(gustT); }
  }

  /* ── synthesised effects (no file, or Data Saver): a tone with an envelope, a filtered noise, a bell ── */
  const verb = ctx.createConvolver(), verbIn = ctx.createGain(); verbIn.gain.value = .8;
  { const len = Math.round(ctx.sampleRate * 2.2), ir = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); let lp = 0;
      for (let i = 0; i < len; i++) { const t = i / len; lp += ((Math.random() * 2 - 1) - lp) * (.55 - .45 * t); d[i] = lp * Math.pow(1 - t, 2.2); } }
    verb.buffer = ir; }
  verbIn.connect(verb); verb.connect(sfx);
  const noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate); { const d = noise.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; }
  function tone(freq, { dur = 2, gain = .1, type = "sine", at = 0, attack = .01, wet = .4, glide = 0 } = {}) {
    const o = ctx.createOscillator(), g = ctx.createGain(), t = now() + at; o.type = type; o.frequency.setValueAtTime(freq, t);
    if (glide) o.frequency.exponentialRampToValueAtTime(freq * glide, t + dur);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(.0001, t + dur);
    o.connect(g); g.connect(sfx); if (wet) { const w = ctx.createGain(); w.gain.value = wet; g.connect(w); w.connect(verbIn); }
    o.start(t); o.stop(t + dur + .05);
  }
  function hiss({ dur = .12, freq = 2000, q = 1, gain = .2, type = "bandpass", sweep = null, at = 0, attack = .004, wet = 0 } = {}) {
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(), t = now() + at;
    s.buffer = noise; f.type = type; f.frequency.setValueAtTime(freq, t); if (sweep) for (const [k, v] of sweep) f.frequency.exponentialRampToValueAtTime(v, t + dur * k); f.Q.value = q;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(.0001, t + dur);
    s.connect(f); f.connect(g); g.connect(sfx); if (wet) { const w = ctx.createGain(); w.gain.value = wet; g.connect(w); w.connect(verbIn); }
    s.start(t, Math.random() * .5); s.stop(t + dur + .02);
  }
  const NOTE = (n) => 440 * Math.pow(2, (n - 69) / 12);
  const bell = (f, { gain = .08, at = 0, dur = 3.5, wet = .7 } = {}) =>
    [[1, 1, 1], [2.76, .45, .55], [5.4, .25, .3], [8.93, .12, .18]].forEach(([k, a, d]) => tone(f * k, { gain: gain * a, at, dur: dur * d, wet, attack: .004 }));
  const SYN = {
    tap() { tone(1320, { dur: .07, gain: .04, wet: 0, attack: .002 }); },
    whoosh() { hiss({ dur: .55, freq: 380, type: "lowpass", q: .6, gain: .14, sweep: [[.45, 2600], [1, 500]], attack: .18, wet: .25 }); },
    shuffle() { for (let i = 0; i < 11; i++) hiss({ dur: .045, freq: 3200 + Math.random() * 900, q: .9, gain: .12, at: i * .032 + Math.random() * .01 }); },
    pick() { hiss({ dur: .07, freq: 2600, q: 2, gain: .1 }); },
    flip() { hiss({ dur: .24, freq: 900, sweep: [[1, 3800]], q: 1.2, gain: .14 }); },
    page() { hiss({ dur: .22, freq: 2400, q: .7, gain: .12, sweep: [[1, 4200]], attack: .03 }); hiss({ dur: .16, freq: 3600, q: .8, gain: .07, at: .16, sweep: [[1, 1800]] }); },
    candle() { hiss({ dur: .7, freq: 300, type: "lowpass", q: .7, gain: .2, sweep: [[.35, 1700], [1, 520]], attack: .12, wet: .3 }); },
    shimmer() { for (let i = 0; i < 9; i++) tone(1800 + Math.random() * 3600, { dur: 1.4 + Math.random(), gain: .018, at: i * .045, wet: .9, attack: .02 }); },
    chest() { tone(82.4, { dur: .45, gain: .25, type: "triangle", wet: .1 }); [84, 88, 91, 96].forEach((n, i) => bell(NOTE(n), { gain: .045, at: .35 + i * .1, dur: 3 })); },
    coin() { [[96, 0], [100, .07], [103, .16]].forEach(([n, at]) => bell(NOTE(n), { gain: .035, at, dur: 1.4, wet: .4 })); },
    wipe() { hiss({ dur: .14, freq: 1400, q: .6, gain: .05, type: "lowpass" }); },
    reveal() { [79, 83, 86, 91].forEach((n, i) => bell(NOTE(n), { gain: .04, at: i * .13, dur: 3.2 })); },
    chime() { bell(NOTE(86), { gain: .05, dur: 4.2, wet: .85 }); bell(NOTE(93), { gain: .028, at: .14, dur: 3.6, wet: .9 }); },   // the answer, in the glass
    breath() { hiss({ dur: 1.2, freq: 500, type: "lowpass", q: .5, gain: .08, sweep: [[.5, 1400], [1, 400]], attack: .5, wet: .5 }); },
    owl() { hoo(392, 0, .48); hoo(349, .62, .58); },   // the white owl in the room: two low, soft hoots, 1.2 s, under the music
  };
  /* one "hoo": a sine and a quiet triangle (its body above 300 Hz: a phone's speaker plays it), a slow swell, a small
     rise and fall of the pitch, lowpassed, a little of the room's reverb */
  function hoo(f, at, len, gain = HOO) {
    const t = now() + at, g = ctx.createGain(), lp = ctx.createBiquadFilter(), w = ctx.createGain();
    lp.type = "lowpass"; lp.frequency.value = 1000; lp.Q.value = .5; w.gain.value = .3;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + .18); g.gain.linearRampToValueAtTime(gain * .8, t + len - .2); g.gain.linearRampToValueAtTime(0, t + len);
    for (const [type, a] of [["sine", 1], ["triangle", .22]]) {
      const o = ctx.createOscillator(), og = ctx.createGain(); o.type = type; og.gain.value = a;
      o.frequency.setValueAtTime(f * .97, t); o.frequency.linearRampToValueAtTime(f, t + .16); o.frequency.linearRampToValueAtTime(f * .95, t + len);
      o.connect(og); og.connect(lp); o.start(t); o.stop(t + len + .05);
    }
    lp.connect(g); g.connect(sfx); g.connect(w); w.connect(verbIn);
  }
  const GAP = { wipe: 90, whoosh: 280, tap: 60, coin: 200, raven: 4000, owl: 4000, purr: 3000 };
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
  function preload() { if (conn === "save") return; ["fire", ...Object.keys(files.sfx || {}), "wind"].forEach(decode); }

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
    debug() {
      const g = (n) => n.gain.value.toFixed(2);
      return { ctx: ctx.state, on, musicOn, sfxOn, hidden, scene, conn, buses: { master: g(master), music: g(music), amb: g(amb), sfx: g(sfx), fire: g(lanes.fire) },
        loops: Object.fromEntries([...loops].map(([k, v]) => [k, v ? "playing " + g(v.g) : "starting"])), files: { ...status }, played: [...played] };
    },
  };
}

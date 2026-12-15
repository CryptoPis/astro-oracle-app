// room-player.js
// Room scene: one always-playing full-screen video.
// No patches, no held frames, no blends, no blur filters, no reverse playback.
// Two stacked <video> elements: the hidden one takes over with an INSTANT
// opacity switch, and only after it is really playing (no black frame, no fade).
// Every loop clip starts and ends on the same painting, so the switch is invisible.

const CACHE_NAME = 'room-clips-v1';
const clipCache = new Map(); // url -> Promise<objectURL>

// Download a clip ourselves. Never rely on preload: phones on mobile data
// ignore it, which is why the station videos never started (audit, 2b018f1).
async function fetchClip(url, signal) {
  let cache = null;
  try { cache = await caches.open(CACHE_NAME); } catch (_) { /* no Cache API */ }
  let res = cache ? await cache.match(url).catch(() => null) : null;
  if (!res) {
    res = await fetch(url, signal ? { signal } : undefined);
    if (!res.ok) throw new Error(`clip ${url}: HTTP ${res.status}`);
    if (cache) cache.put(url, res.clone()).catch(() => {});
  }
  return URL.createObjectURL(await res.blob());
}

// Clips a scene asked for directly (not background prefetch). The room never
// aborts a background download that a station is now waiting for.
const foreground = new Set();

function loadClip(url, signal) {
  if (!signal) foreground.add(url);
  if (!clipCache.has(url)) {
    const p = fetchClip(url, signal);
    p.catch(() => clipCache.delete(url)); // a failed download can be retried later
    clipCache.set(url, p);
  }
  return clipCache.get(url);
}

function makeVideo() {
  const v = document.createElement('video');
  v.muted = true;
  v.defaultMuted = true;
  v.playsInline = true;
  v.setAttribute('muted', '');
  v.setAttribute('playsinline', '');
  v.setAttribute('webkit-playsinline', 'true');
  v.preload = 'auto';               // harmless, but nothing waits for it
  v.disablePictureInPicture = true;
  Object.assign(v.style, {
    position: 'absolute',
    inset: '0',
    width: '100%',
    height: '100%',
    objectFit: 'cover',             // fills the screen: no blurred mirror band
    opacity: '0',
    transform: 'translateZ(0)',     // GPU layer
    pointerEvents: 'none',
  });
  return v;
}

export class RoomPlayer {
  /**
   * @param {HTMLElement} container  full-screen box for the room (stays mounted)
   * @param {object} clips
   * @param {string[]} clips.loops   closed clips: first frame = last frame = same painting
   * @param {string|null} clips.intro optional clip that ENDS on that same painting
   * @param {string|null} clips.poster first frame of the first clip (shown only at startup)
   * @param {string[]} clips.prefetch other clips (e.g. station clips) to download in the
   *   background after the room loops, one at a time, only while the room is visible
   * @param {string[]} clips.rare   loops that may play at most once in any `rareGap` clips in a row, and never right
   *   after another rare loop (/next: the smoke and the ball swirl)
   * @param {number} clips.rareGap
   * @param {number} clips.early    how many loops (counting the first) download before the prefetch
   */
  constructor(container, { loops, intro = null, poster = null, prefetch = [], rare = [], rareGap = 5, early = 3 }) {
    if (!loops || !loops.length) throw new Error('RoomPlayer: no loop clips');
    this.loops = loops;       // /next: played in THIS order, repeating (not at random)
    this.rare = new Set(rare);
    this.rareGap = rareGap;
    this.early = Math.max(1, early);
    this.pos = -1;            // index in `loops` of the clip chosen last
    this.played = [];         // the last clips chosen (and replays), newest last
    this.intro = intro;
    this.prefetch = prefetch;
    this.ready = new Set();   // loop clips fully downloaded
    this.queue = [];          // background downloads, one at a time
    this.bgRunning = false;
    this.bgAbort = null;
    this.bgUrl = null;
    this.abortTimer = null;
    this.lastLoop = null;
    this.wanted = false;      // should the room be playing right now?
    this.destroyed = false;
    this.backUrl = null;      // clip ready in the hidden element
    this.preparing = false;
    this.swapping = false;
    this.swapStart = 0;
    this.pendingSwap = null;
    this.lastTime = -1;
    this.lastMove = Date.now();
    this.touchArmed = false;

    if (getComputedStyle(container).position === 'static') container.style.position = 'relative';
    container.style.overflow = 'hidden';
    container.style.background = poster
      ? `#000 url("${poster}") center / cover no-repeat`
      : '#000';

    this.front = makeVideo();
    this.back = makeVideo();
    container.append(this.front, this.back);

    this.onEnded = (e) => { if (e.target === this.front) this.advance(); };
    this.front.addEventListener('ended', this.onEnded);
    this.back.addEventListener('ended', this.onEnded);

    this.onVisibility = () => {
      if (document.hidden) this.pauseVideos();
      else if (this.wanted) this.resume();
    };
    document.addEventListener('visibilitychange', this.onVisibility);

    this.watchdog = setInterval(() => this.check(), 1000);
  }

  /** Call once when the app opens. */
  start() {
    this.wanted = true;
    return this.load();
  }

  async load() {
    const firstLoop = this.pickLoop();
    const first = this.intro || firstLoop;
    let firstSrc;
    try {
      [firstSrc] = await Promise.all([loadClip(first), loadClip(firstLoop)]);
    } catch (e) {
      console.warn('[room] first clip failed, retrying:', e);
      setTimeout(() => { if (!this.destroyed) this.load(); }, 3000);
      return;
    }
    if (this.destroyed) return;
    this.ready.add(firstLoop);
    // The rest download in the background ONE AT A TIME, room loops first,
    // and stop while a station is open, so the station's clip gets the bandwidth.
    // Order (/next): the first `early` loops in play order (the first one is
    // already here), then the station clips (so stations open fast), then the
    // remaining room loops, still in play order.
    const otherLoops = [...new Set(this.loops)].filter((u) => u !== firstLoop);   // a clip twice in the order: one download
    this.queue = [
      ...otherLoops.slice(0, this.early - 1),
      ...this.prefetch.filter((u) => !this.loops.includes(u)),
      ...otherLoops.slice(this.early - 1),
    ];
    this.runQueue();

    const v = this.front;
    v.addEventListener('playing', () => { v.style.opacity = '1'; }, { once: true });
    v.src = firstSrc;
    v.dataset.clip = first;           // /next: which clip this element holds (living.js: the owl's feathers)
    if (this.wanted) this.playFront();
    this.prepareBack(this.intro ? firstLoop : null);
  }

  /** Call when a station opens. Everything stays in memory. */
  pause() {
    this.wanted = false;
    this.cancelSwap();
    this.pauseVideos();
    // Free the network for the station, but a moment later, so the station
    // can first claim the clip if the room is already downloading it.
    // That download is then kept and finishes for the station.
    clearTimeout(this.abortTimer);
    this.abortTimer = setTimeout(() => {
      if (!this.wanted && this.bgAbort && !foreground.has(this.bgUrl)) this.bgAbort.abort();
    }, 150);
  }

  /** Call on Back to the room. Continues exactly where it stopped. */
  resume() {
    if (this.destroyed) return;
    this.wanted = true;
    this.lastMove = Date.now();
    clearTimeout(this.abortTimer);
    this.runQueue();
    if (!this.front.src) return;          // first download still running
    if (this.front.ended) this.advance();
    else this.playFront();
  }

  destroy() {
    this.destroyed = true;
    clearTimeout(this.abortTimer);
    if (this.bgAbort) this.bgAbort.abort();
    clearInterval(this.watchdog);
    document.removeEventListener('visibilitychange', this.onVisibility);
    this.front.remove();
    this.back.remove();
  }

  // ---- internals ----

  // /next: the loops in their fixed order, repeating. The next one in that order
  // that is downloaded (with `fromReady`), never the clip just chosen, and a
  // `rare` clip never twice within `rareGap` clips nor right after another rare
  // clip. Returns null when nothing else may play yet: the current clip then
  // replays (seamless).
  pickLoop(fromReady = false) {
    const n = this.loops.length;
    const recent = this.played.slice(-(this.rareGap - 1));
    for (let k = 1; k <= n; k++) {
      const i = (this.pos + k) % n, url = this.loops[i];
      if (n > 1 && url === this.lastLoop) continue;
      if (fromReady && !this.ready.has(url)) continue;
      if (this.rare.has(url) && (recent.includes(url) || this.rare.has(this.lastLoop))) continue;
      this.pos = i;
      this.note(url);
      return url;
    }
    return null;
  }

  note(url) {
    this.lastLoop = url;
    this.played.push(url);
    if (this.played.length > 16) this.played.shift();
  }

  // Background downloads, one at a time, only while the room is visible.
  async runQueue() {
    if (this.bgRunning || this.destroyed) return;
    this.bgRunning = true;
    while (this.queue.length && this.wanted && !this.destroyed) {
      const url = this.queue[0];
      const ctrl = new AbortController();
      this.bgAbort = ctrl;
      this.bgUrl = url;
      try {
        await loadClip(url, ctrl.signal);
        this.queue.shift();
        if (this.loops.includes(url)) {
          this.ready.add(url);
          if (!this.backUrl && !this.preparing && !this.swapping) this.prepareBack();
        }
      } catch (e) {
        if (ctrl.signal.aborted) break;           // station opened: resume() restarts
        console.warn('[room] background download failed, retry later:', e);
        this.queue.push(this.queue.shift());      // move to the end
        await new Promise((r) => setTimeout(r, 3000));
      }
    }
    this.bgAbort = null;
    this.bgUrl = null;
    this.bgRunning = false;
  }

  async prepareBack(url = null) {
    if (this.preparing) return;
    // Only use clips that are already downloaded; never start a competing
    // download here. If none is ready yet, the current clip simply replays.
    const want = url || this.pickLoop(true);
    this.backUrl = null;
    if (!want) return;
    this.preparing = true;
    try {
      const src = await loadClip(want);
      if (this.destroyed) return;
      this.back.src = src;
      this.back.dataset.clip = want;
      this.back.load();
      this.backUrl = want;
    } catch (e) {
      console.warn('[room] next clip not ready:', e);
    } finally {
      this.preparing = false;
    }
  }

  advance() {
    if (this.destroyed || this.swapping) return;
    if (!this.backUrl) {
      // Next clip not downloaded yet: replay the current one.
      // It ends on the same painting it starts on, so this is seamless.
      if (!this.preparing) this.prepareBack();
      if (this.lastLoop) this.note(this.lastLoop);   // a replay counts as a clip played (the rare-clip gap)
      this.front.currentTime = 0;
      if (this.wanted) this.playFront();
      return;
    }
    if (!this.wanted) return; // resume() will call advance() again

    const next = this.back;
    const onPlaying = () => {
      next.removeEventListener('playing', onPlaying);
      this.pendingSwap = null;
      next.style.opacity = '1';           // instant switch, no fade, no blend
      this.front.style.opacity = '0';
      this.front.pause();
      this.back = this.front;
      this.front = next;
      this.swapping = false;
      this.lastTime = -1;
      this.lastMove = Date.now();
      if (!this.wanted) this.front.pause();
      this.prepareBack();
    };
    this.swapping = true;
    this.swapStart = Date.now();
    this.pendingSwap = onPlaying;
    next.addEventListener('playing', onPlaying);
    next.currentTime = 0;
    const p = next.play();
    if (p) p.catch(() => { this.cancelSwap(); this.armTouchRetry(); });
  }

  cancelSwap() {
    if (!this.swapping) return;
    if (this.pendingSwap) this.back.removeEventListener('playing', this.pendingSwap);
    this.pendingSwap = null;
    this.back.pause();
    this.swapping = false;
  }

  playFront() {
    const p = this.front.play();
    if (p) p.catch(() => this.armTouchRetry());
  }

  pauseVideos() {
    this.front.pause();
    this.back.pause();
  }

  // Some WebViews refuse play() until the user touches the screen once.
  armTouchRetry() {
    if (this.touchArmed) return;
    this.touchArmed = true;
    const retry = () => {
      window.removeEventListener('pointerdown', retry, true);
      this.touchArmed = false;
      if (this.wanted) this.resume();
    };
    window.addEventListener('pointerdown', retry, true);
  }

  // Safety net: if the video has not moved for 2.5 s while the room is
  // visible (network stall, WebView paused it), get it moving again.
  check() {
    if (!this.wanted || document.hidden || !this.front.src || this.destroyed) return;
    const now = Date.now();
    if (this.swapping) {
      if (now - this.swapStart > 4000) { this.cancelSwap(); this.lastMove = 0; }
      return;
    }
    const t = this.front.currentTime;
    if (t !== this.lastTime) { this.lastTime = t; this.lastMove = now; return; }
    if (now - this.lastMove < 2500) return;
    this.lastMove = now;
    if (this.front.ended) this.advance();
    else if (this.front.paused) this.playFront();
    else if (this.backUrl) this.advance();
    else { this.front.currentTime = 0; this.playFront(); }
  }
}

/* ---------------- Usage ----------------

Plain JS:
  import { RoomPlayer } from './room-player.js';
  const room = new RoomPlayer(document.getElementById('room'), {
    intro: null, // add the door clip only after it is checked to END on room3-full.png
    loops: [
      '/canary/media/cat-idle.<hash>.mp4',
      '/canary/media/cat-lick.<hash>.mp4',
      '/canary/media/cat-yawn.<hash>.mp4',
      '/canary/media/cat-look.<hash>.mp4',
      '/canary/media/raven-preen.<hash>.mp4',
      '/canary/media/raven-tilt.<hash>.mp4',
    ],
    poster: '/canary/media/room-first-frame.<hash>.webp',
  });
  room.start();
  // station opens  -> room.pause();
  // Back to room   -> room.resume();

React (keep the room MOUNTED; hide it with CSS when a station is open):
  const boxRef = useRef(null);
  const player = useRef(null);
  useEffect(() => {
    player.current = new RoomPlayer(boxRef.current, ROOM_CLIPS);
    player.current.start();
    return () => player.current.destroy();
  }, []);
  useEffect(() => {
    if (!player.current) return;
    roomVisible ? player.current.resume() : player.current.pause();
  }, [roomVisible]);
  // <div ref={boxRef} className="room-video" />
*/

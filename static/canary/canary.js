// Canary shell (owner-only, /canary): the room and every station as one always-playing RoomPlayer each.
// The room's element is created once and stays mounted; a station's player is created on its first open and kept.
// Station opens -> room.pause(); Back -> station pause + room.resume(). No held frames, no blends, no intro.
import { RoomPlayer } from './room-player.js';

const MEDIA = JSON.parse(document.getElementById('media').textContent);
const M = (f) => `/static/canary/media/${f}`;

// Room hotspots: room3.json frame fractions (720x1280), as bounding boxes. null = no station (cat, raven).
const HOTSPOTS = [
  ['horo', 0.3, 0, 0.46, 0.23], ['moon', 0.06, 0.215, 0.175, 0.135], ['aura', 0.265, 0.285, 0.17, 0.235],
  ['num', 0.74, 0.28, 0.16, 0.135], ['dream', 0.695, 0.42, 0.24, 0.11], ['sphere', 0.445, 0.45, 0.165, 0.205],
  ['tarot', 0.04, 0.565, 0.4, 0.2], ['coffee', 0.79, 0.595, 0.17, 0.075], ['advisor', 0.445, 0.67, 0.13, 0.15],
  ['gift', 0.73, 0.68, 0.235, 0.205], ['chart', 0.04, 0.765, 0.38, 0.105],
];

let tg = null;   // Telegram.WebApp, once its script (async) has loaded
const roomBox = document.getElementById('room');
const stationLayer = document.getElementById('station');
const backBtn = document.getElementById('back');

const room = new RoomPlayer(roomBox, {
  loops: MEDIA.room.loops.map(M),
  intro: null,
  poster: M(MEDIA.room.poster),
});
roomBox.style.backgroundColor = 'transparent';   // #roomwrap's tiny inline first frame shows until the poster arrives
document.getElementById('roomwrap').style.background = `#000 url("${MEDIA.room.lq}") center / cover no-repeat`;
room.start();

const hot = document.getElementById('hot');
for (const [id, x, y, w, h] of HOTSPOTS) {
  const b = document.createElement('button');
  b.className = 'hs';
  b.dataset.station = id;
  b.setAttribute('aria-label', id);
  Object.assign(b.style, { left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${h * 100}%` });
  b.addEventListener('click', () => openStation(id));
  hot.append(b);
}

const players = new Map();   // station id -> { box, player }
let open = null;

function stationPlayer(id) {
  if (players.has(id)) return players.get(id);
  const m = MEDIA.stations[id];
  // wrapper: the scene's 9:16 box with the tiny inline first frame; inside it the player's own box (poster, videos)
  const box = document.createElement('div');
  box.className = 'stage';
  if (m && m.lq) box.style.background = `#000 url("${m.lq}") center / cover no-repeat`;
  const inner = document.createElement('div');
  inner.className = 'fill';
  inner.dataset.station = id;
  box.append(inner);
  stationLayer.append(box);
  let player = null;
  if (m && m.clip) {
    player = new RoomPlayer(inner, { loops: [M(m.clip)], intro: null, poster: M(m.poster) });
    inner.style.backgroundColor = 'transparent';   // the placeholder shows until the poster has arrived
  } else if (m && m.still) {
    inner.style.background = `url("${M(m.still)}") center top / cover no-repeat`;
  }
  const s = { box, player, started: false };
  players.set(id, s);
  return s;
}

function openStation(id) {
  if (open) return;
  open = id;
  room.pause();
  const s = stationPlayer(id);
  for (const p of players.values()) p.box.hidden = p !== s;
  stationLayer.hidden = false;
  backBtn.hidden = false;
  if (tg && tg.BackButton) tg.BackButton.show();
  if (s.player) {
    if (!s.started) {
      s.started = true;
      // a background prefetch of this very clip: let it finish (it lands in the Cache API) instead of a 2nd download
      const url = M(MEDIA.stations[id].clip);
      const wait = inflight && inflight.url === url ? inflight.done : Promise.resolve();
      wait.then(() => { s.player.start(); if (open !== id) s.player.pause(); });
    } else s.player.resume();
  }
}

function back() {
  if (!open) return;
  const s = players.get(open);
  if (s && s.player) s.player.pause();
  stationLayer.hidden = true;
  backBtn.hidden = true;
  if (tg && tg.BackButton) tg.BackButton.hide();
  open = null;
  room.resume();
  prefetchSoon();
}

backBtn.addEventListener('click', back);
function initTg() {
  tg = window.Telegram && window.Telegram.WebApp;
  if (!tg) return;
  try { tg.ready(); tg.expand(); if (tg.BackButton) { tg.BackButton.onClick(back); if (open) tg.BackButton.show(); } } catch (_) { /* old client */ }
}
if (window.Telegram) initTg(); else window.addEventListener('tgready', initTg, { once: true });

// Station posters, then clips: fetched on first open; while the room is idle, fetched one by one so later opens start
// at once. The room's own loops go first (RoomPlayer starts them), so this waits a little and never runs while a station
// is open. Posters go to the HTTP cache (immutable), clips to the Cache API that RoomPlayer reads.
const ST = Object.values(MEDIA.stations).filter((m) => m && m.clip);
const queue = [...ST.map((m) => M(m.poster)), ...ST.map((m) => M(m.clip))];
let inflight = null;   // { url, done }
function prefetchSoon() { setTimeout(prefetchNext, 8000); }
async function fetchToCache(url) {
  if (url.endsWith('.webp')) { const r = await fetch(url, { priority: 'low' }); await r.blob(); return; }
  const cache = await caches.open('room-clips-v1').catch(() => null);
  if (!cache || await cache.match(url).catch(() => null)) return;
  const r = await fetch(url, { priority: 'low' });
  if (r.ok) await cache.put(url, r);
}
function prefetchNext() {
  if (inflight || open || !queue.length) return;
  const url = queue.shift();
  const done = fetchToCache(url).catch(() => {});
  inflight = { url, done };
  done.then(() => { inflight = null; if (!open) setTimeout(prefetchNext, 500); });
}
prefetchSoon();

// For the checks (no effect on the page): the active scene and its visible player.
window.__canary = { room, players, open: openStation, back, state: () => open };

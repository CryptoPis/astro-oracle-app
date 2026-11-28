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

const clipsOf = (m) => (m && (m.clips || (m.clip ? [m.clip] : []))) || [];
const room = new RoomPlayer(roomBox, {
  loops: MEDIA.room.loops.map(M),
  intro: null,
  poster: M(MEDIA.room.poster),
  // station clips, in the order the stations sit on screen (HOTSPOTS, top to bottom); the room player downloads them
  // one at a time after its own loops, only while the room is shown
  prefetch: HOTSPOTS.flatMap(([id]) => clipsOf(MEDIA.stations[id]).map(M)),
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
  if (clipsOf(m).length) {
    // forward loops are played as loops (moon: two, chained by the player); ping-pong files are one closed loop
    player = new RoomPlayer(inner, { loops: clipsOf(m).map(M), intro: null, poster: M(m.poster) });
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
      // room.pause() just aborted the room's background download; start on the next task, after that abort has
      // settled, so the station never picks up the aborted download of its own clip
      setTimeout(() => { s.player.start(); if (open !== id) s.player.pause(); }, 0);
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
}

backBtn.addEventListener('click', back);
function initTg() {
  tg = window.Telegram && window.Telegram.WebApp;
  if (!tg) return;
  try { tg.ready(); tg.expand(); if (tg.BackButton) { tg.BackButton.onClick(back); if (open) tg.BackButton.show(); } } catch (_) { /* old client */ }
}
if (window.Telegram) initTg(); else window.addEventListener('tgready', initTg, { once: true });

// For the checks (no effect on the page): the active scene and its visible player.
window.__canary = { room, players, open: openStation, back, state: () => open };

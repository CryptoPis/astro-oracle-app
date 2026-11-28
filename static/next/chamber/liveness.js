/* The aura selfie's head-turn check (Room v2), on the phone. Loaded lazily, only inside the aura station: nothing of it
   downloads anywhere else. A deterrent and a cost guard against a photo of a photo, NOT security: a determined person can
   bypass client code. No camera frame leaves the phone for this step; only the one frontal frame the reading needs is sent.
   The detector is MediaPipe's BlazeFace short-range face detector (Apache-2.0) run by TensorFlow.js (Apache-2.0), self-hosted
   in vendor/liveness/ (about 1.5 MB raw, about 0.65 MB over the wire with gzip; the server caches it for a year by its ?v=):
   a face box and six landmarks (eyes, nose, mouth, ears). The head's yaw is read from the nose's offset between the eyes
   (yawOf); success = both sides crossed (|yaw| over YAW_T, two frames running) within TURN_MS of the first face, a face
   present throughout (GONE_MS). The tracker (createTracker) is pure and tested in Node (tests/test_liveness.py).
   guide(c, ...) drives the app's live camera (app.html Cam in its auto mode, `c`): Medea's line, the two side marks, the
   verdict, the most frontal frame kept while it runs. If the library cannot load (offline, slow): the fallback is one
   frame of the live camera, counted by the server as liveness_unavailable (never a gallery). */

export const YAW_T = .22, FRONT = .12, TURN_MS = 6000, GONE_MS = 800, MIN_FACE = .15, LIB_MS = 12000, WAIT_MS = 8000;
const FILES = ["tf-core.min.js", "tf-converter.min.js", "tf-backend-cpu.min.js", "tf-backend-webgl.min.js", "blazeface.min.js"];

/* the nose's offset from the middle of the eyes, in eye distances (BlazeFace's landmarks: right eye, left eye, nose, ...) */
export function yawOf(face) {
  const [a, b, n] = face.landmarks, d = Math.abs(b[0] - a[0]) || 1;
  return (n[0] - (a[0] + b[0]) / 2) / d;
}

/* feed(face | null, now): { status: "wait" | "track" | "ok" | "no_face" | "timeout", r, left, right, frontal }.
   `left` is the person's left (the nose toward the image's right, which a mirrored preview shows on its left) */
export function createTracker({ T = YAW_T, front = FRONT, limit = TURN_MS, gone = GONE_MS } = {}) {
  let t0 = null, seen = null, nl = 0, nr = 0, left = false, right = false, r = 0;
  return {
    feed(face, now) {
      if (t0 == null) { if (!face) return { status: "wait", r: 0, left, right, frontal: false }; t0 = seen = now; }
      if (face) {
        seen = now; r = yawOf(face);
        nl = r >= T ? nl + 1 : 0; nr = r <= -T ? nr + 1 : 0;
        if (nl >= 2) left = true; if (nr >= 2) right = true;
      } else if (now - seen > gone) return { status: "no_face", r, left, right, frontal: false };
      const st = { r, left, right, frontal: !!face && Math.abs(r) < front };
      if (now - t0 > limit) return { status: "timeout", ...st };   // the second side after the time is up does not count
      if (left && right) return { status: "ok", ...st };
      return { status: "track", ...st };
    },
  };
}

/* ── the library: scripts and model from our own server, once ── */
let lib = null;
export function loadDetector(base, v = "") {
  if (lib) return lib;
  const url = (f) => `${base}vendor/liveness/${f}${v ? "?v=" + v : ""}`;
  const script = (f) => new Promise((ok, no) => { const s = document.createElement("script"); s.src = url(f); s.onload = ok; s.onerror = () => no(new Error("load " + f)); document.head.append(s); });
  const work = (async () => {
    for (const f of FILES) await script(f);
    const tf = window.tf, bf = window.blazeface;
    if (!tf || !bf) throw new Error("library");
    try { await tf.setBackend("webgl"); await tf.ready(); } catch { await tf.setBackend("cpu"); await tf.ready(); }
    const model = await bf.load({ modelUrl: url("model.json"), maxFaces: 1, scoreThreshold: .8 });
    const warm = document.createElement("canvas"); warm.width = warm.height = 128;
    await model.estimateFaces(warm, false);   // the first call compiles the shaders: not inside the person's six seconds
    return async (video) => {
      const W = video.videoWidth || 1;
      return (await model.estimateFaces(video, false, false, true)).map((f) => ({ landmarks: f.landmarks, width: (f.bottomRight[0] - f.topLeft[0]) / W, prob: +f.probability }));
    };
  })();
  const slow = new Promise((_, no) => setTimeout(() => no(new Error("slow")), LIB_MS));
  lib = Promise.race([work, slow]).catch((e) => { lib = null; throw e; });
  return lib;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const biggest = (faces) => (faces || []).filter((f) => f.width >= MIN_FACE).sort((a, b) => b.width - a.width)[0] || null;

/* the turn itself: ~12 looks a second; c = the camera helper (app.html Cam), see guide() */
export async function watch(c, detect, { clock = () => performance.now() } = {}) {
  const tr = createTracker(); let best = null, bestR = 9, snapAt = -1e9, st = { status: "wait" }; const began = clock();
  while (!c.stopped) {
    const now = clock(), face = biggest(await detect(c.video).catch(() => []));
    st = tr.feed(face, now);
    if (st.status === "wait" && now - began > WAIT_MS) st = { ...st, status: "no_face" };   // no face ever came
    c.mark(st.left, st.right);
    if (face && st.frontal && Math.abs(st.r) < bestR - .01 && now - snapAt > 250) { snapAt = now; const b = await c.snap(); if (b) { best = b; bestR = Math.abs(st.r); } }
    if (st.status === "ok" || st.status === "no_face" || st.status === "timeout") break;
    await sleep(80);
  }
  if (c.stopped) return { ok: false, why: "closed" };
  if (st.status !== "ok") return { ok: false, why: st.status };
  return { ok: true, frame: best || (await c.snap()) };
}

/* the whole flow for the live camera: Medea's line, the check, the verdict; calls c.done(blob, meta) or c.fail(key) */
export async function guide(c, { base, v = "", fake = null } = {}) {
  c.say("camLiveHint"); c.mark(false, false);
  let detect;
  try {
    if (fake && fake.loadFails) throw new Error("fake");
    detect = fake && fake.detect ? fake.detect : await loadDetector(base, v);
  } catch {   // the library did not come: one frame of the live camera, never a gallery; the server counts it
    c.say("camLiveHold"); await sleep(1400); if (c.stopped) return;
    const b = await c.snap(); if (b) return c.done(b, { liveness: "unavailable" });
    return c.fail("camLiveFail");
  }
  if (c.stopped) return;
  const r = await watch(c, detect);
  if (c.stopped || r.why === "closed") return;
  if (r.ok && r.frame) { c.say("camLiveOk"); await sleep(700); if (c.stopped) return; return c.done(r.frame, { liveness: "ok" }); }
  c.fail("camLiveFail");   // nothing is sent, nothing is charged
}

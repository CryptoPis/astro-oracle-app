# Aura selfie: head-turn check (self-hosted, no CDN)

Loaded lazily by `static/chamber/liveness.js`, only inside the aura station. Nothing here is loaded on any other screen.

| File | What | Source | Licence |
|------|------|--------|---------|
| `tf-core.min.js`, `tf-converter.min.js`, `tf-backend-cpu.min.js`, `tf-backend-webgl.min.js` | TensorFlow.js 3.21.0 runtime (core, graph-model converter, CPU and WebGL backends) | `@tensorflow/tfjs-*@3.21.0` (npm), `dist/*.min.js`, source-map comment removed | Apache-2.0 (header in each file) |
| `blazeface.min.js` | `@tensorflow-models/blazeface@0.0.7`, a thin wrapper around MediaPipe's BlazeFace face detector | npm, `dist/blazeface.min.js` | Apache-2.0 |
| `model.json`, `group1-shard1of1.bin` | the BlazeFace short-range model (a face box and six landmarks) in TF.js graph format | TensorFlow Hub `tensorflow/tfjs-model/blazeface/1/default/1` | Apache-2.0 |
| `LICENSE-Apache-2.0.txt` | the licence text | apache.org | |

Size: about 1.6 MB raw; the JavaScript compresses to about a quarter with gzip (the server gzips it), the model barely: about 0.65 MB over the
wire, once, then cached for a year (`Cache-Control: public, max-age=31536000, immutable` on `?v=` URLs, `app/main.py`).

Why this one: MediaPipe's own Face Landmarker needs a 9 MB WASM bundle and a 3.7 MB model; face-api.js' weights have unclear dataset licences;
BlazeFace is the lightest detector with landmarks (eyes, nose, mouth, ears: enough to read the head's yaw) whose code and model are both Apache-2.0.

A client-side check is a deterrent and a cost guard, not security: anyone determined can bypass code that runs on their own phone.
No camera frame leaves the phone for this step; only the one frontal frame the reading needs is sent (never stored).

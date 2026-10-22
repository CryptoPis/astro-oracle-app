/* Astro Room (FULL tier): the room's own reflections.

   The metals, the glaze and the mirror used to reflect a small painted gradient (shell.js roomEnv): dark brown with
   a row of dots. Blurred by roughness it became one muddy ochre, so gold read as matte paint, porcelain as flat white
   and the mirror as an empty dark hole. Here the room itself is rendered into cube maps, once when its photographic set
   is in and once more when the hero models have arrived (nothing moves in the room except flames and dust):
   - "env": from the middle of the room, decoded back to linear light and prefiltered (PMREM) for the PBR materials;
   - a sharp capture from a mirror's own position (the mirror hidden) for its glass, in display values.
   Every material renders display-ready values (full.js colourFinish: exposure ×1.3, a highlight roll-off, sRGB, a raised
   black point); decode() undoes exactly that, so the reflections carry the room's real brightness, flames included. */

export const FINISH = { black: [0.0431, 0.0275, 0.0627], exposure: 1.3, K: 0.62 };

const DECODE = `
  vec3 chDecode(vec3 c) {
    const vec3 B = vec3(${FINISH.black.join(", ")});
    vec3 v = clamp((c - B) / (1.0 - B), 0.0, 1.0);
    vec3 lin = mix(v / 12.92, pow((v + 0.055) / 1.055, vec3(2.4)), step(0.04045, v));   // sRGB -> linear
    float m = max(lin.r, max(lin.g, lin.b)); const float K = ${FINISH.K.toFixed(2)};
    if (m > K) { float r = min(m, 0.9995); float x = K - (1.0 - K) * log(1.0 - (r - K) / (1.0 - K)); lin *= x / m; }   // undo the roll-off
    return min(lin / ${FINISH.exposure.toFixed(2)}, vec3(12.0));
  }`;

/* the same two functions in JavaScript, per channel triple (tests/test_chamber_reflect.py checks decode(finish(x)) = x) */
export function finishJS(c) {   // full.js colourFinish: the display value a material writes for linear light c
  let v = c.map((x) => x * FINISH.exposure); const m = Math.max(...v), K = FINISH.K;
  if (m > K) { const r = K + (1 - K) * (1 - Math.exp(-(m - K) / (1 - K))); v = v.map((x) => x * r / m); }
  v = v.map((x) => (x <= .0031308 ? x * 12.92 : 1.055 * Math.pow(x, 1 / 2.4) - .055));
  return v.map((x, i) => FINISH.black[i] + x * (1 - FINISH.black[i]));
}
export function decodeJS(c) {
  let v = c.map((x, i) => Math.min(1, Math.max(0, (x - FINISH.black[i]) / (1 - FINISH.black[i]))));
  v = v.map((x) => (x < .04045 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4)));
  const m = Math.max(...v), K = FINISH.K;
  if (m > K) { const r = Math.min(m, .9995), x = K - (1 - K) * Math.log(1 - (r - K) / (1 - K)); v = v.map((y) => y * x / m); }
  return v.map((x) => Math.min(x / FINISH.exposure, 12));
}

export function createReflections(THREE, renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const box = new THREE.BoxGeometry(2, 2, 2);
  const decodeMat = new THREE.ShaderMaterial({ side: THREE.BackSide, depthTest: false, depthWrite: false, uniforms: { uCube: { value: null } },
    vertexShader: "varying vec3 vDir; void main() { vDir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: `uniform samplerCube uCube; varying vec3 vDir; ${DECODE}
      void main() { gl_FragColor = vec4(chDecode(textureCube(uCube, vDir).rgb), 1.0); }` });
  const decodeScene = new THREE.Scene(); decodeScene.add(new THREE.Mesh(box, decodeMat));
  const targets = new Set();
  const cube = (size, type) => { const t = new THREE.WebGLCubeRenderTarget(size, { type, generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter }); targets.add(t); return t; };

  /* render `scene` from `at` into a cube target (display values), with `hide` invisible meanwhile */
  function shoot(scene, at, target, hide = []) {
    const cam = new THREE.CubeCamera(.03, 40, target); cam.position.copy(at); scene.add(cam);
    const was = hide.map((o) => o.visible); hide.forEach((o) => { o.visible = false; });
    const auto = renderer.shadowMap.autoUpdate; renderer.shadowMap.autoUpdate = false;
    cam.update(renderer, scene);
    renderer.shadowMap.autoUpdate = auto; hide.forEach((o, i) => { o.visible = was[i]; }); scene.remove(cam);
  }

  let raw = null, lin = null, env = null;
  return {
    /* the room seen from its middle, prefiltered for PBR: returns the env texture (the same object on a re-capture) */
    room(scene, at, size = 128) {
      if (!raw) { raw = cube(size, THREE.HalfFloatType); lin = cube(size, THREE.HalfFloatType); }
      shoot(scene, at, raw);
      decodeMat.uniforms.uCube.value = raw.texture;
      new THREE.CubeCamera(.1, 10, lin).update(renderer, decodeScene);
      env = pmrem.fromCubemap(lin.texture, env || null);
      return env.texture;
    },
    /* a sharp capture for a mirror (display values, sampled as they are): returns a cube texture */
    mirror(scene, at, hide, size = 256, prev = null) {
      const t = prev || cube(size, THREE.UnsignedByteType); shoot(scene, at, t, hide); return t;
    },
    get env() { return env && env.texture; },
    dispose() { for (const t of targets) t.dispose(); if (env) env.dispose(); pmrem.dispose(); box.dispose(); decodeMat.dispose(); },
  };
}

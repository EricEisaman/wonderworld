// World Turtle: one pure function from frame number to picture. beats.json holds the only clock.
import * as THREE from 'three';
import { rt, Pass, clamp, smooth, lerp, loadRaw } from './lib.js';
import { makeClock } from './clock.js';
import { G } from './common.js';
import { loadTerrain } from './terrain.js';
import { paintNebula } from './sky.js';
import { makeAir } from './air.js';
import { makePost } from './post.js';

const qs = new URLSearchParams(location.search);
const W = +(qs.get('w') || 1920), H = Math.round(W * 9 / 16);
const SPP = +(qs.get('spp') || 4);
const SHUTTER = 1 / 125;

const canvas = document.getElementById('c');
canvas.width = W; canvas.height = H;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance', alpha: false, reversedDepthBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.autoClear = false;
renderer.outputColorSpace = THREE.LinearSRGBColorSpace;

const look = { expo: 1.0, bloom: .075, sun: 1.0 };

async function noiseTextures() {
  const [a, b] = await Promise.all([loadRaw('./assets/n3.bin'), loadRaw('./assets/n2.bin')]);
  const n3 = new THREE.Data3DTexture(new Uint8Array(a), 128, 128, 128);
  n3.format = THREE.RGBAFormat; n3.type = THREE.UnsignedByteType;
  n3.wrapS = n3.wrapT = n3.wrapR = THREE.RepeatWrapping;
  n3.minFilter = THREE.LinearMipmapLinearFilter; n3.magFilter = THREE.LinearFilter; n3.generateMipmaps = true; n3.unpackAlignment = 1; n3.needsUpdate = true;
  const n2 = new THREE.DataTexture(new Uint8Array(b), 1024, 1024, THREE.RGBAFormat, THREE.UnsignedByteType);
  n2.wrapS = n2.wrapT = THREE.RepeatWrapping; n2.minFilter = THREE.LinearMipmapLinearFilter; n2.magFilter = THREE.LinearFilter;
  n2.generateMipmaps = true; n2.anisotropy = 8; n2.needsUpdate = true;
  G.uN3.value = n3; G.uN2.value = n2;
}

function shadowMap(size) {
  const t = new THREE.WebGLRenderTarget(size, size, { depthBuffer: true });
  t.depthTexture = new THREE.DepthTexture(size, size, THREE.FloatType);
  t.depthTexture.minFilter = t.depthTexture.magFilter = THREE.NearestFilter;
  return t;
}

async function boot() {
  const clock = await makeClock();
  const B = clock.B, T = B.T;
  await noiseTextures();
  G.uSun.value.fromArray(B.sun);
  G.uPBH.value.fromArray(B.pbh);
  G.uCenter.value.fromArray(B.center);
  const terrain = await loadTerrain();
  paintNebula(renderer);

  const camera = new THREE.PerspectiveCamera(60, W / H, 2, 220000);
  camera._reversedDepth = true;
  const rtSolid = rt(W, H, { depthTex: true, depth: true });
  const rtComp = rt(W, H);
  const rtAcc = rt(W, H, { type: THREE.FloatType });
  const depthU = { value: rtSolid.depthTexture };

  const SA = shadowMap(4096), SB = shadowMap(3072);
  G.uShadowA.value = SA.depthTexture; G.uShadowB.value = SB.depthTexture;
  const camA = new THREE.OrthographicCamera(-380, 380, 380, -380, 1, 4000), camB = new THREE.OrthographicCamera(-1500, 1500, 1500, -1500, 1, 7000);
  camA._reversedDepth = camB._reversedDepth = true;
  camA.updateProjectionMatrix(); camB.updateProjectionMatrix();

  const ctx = { renderer, camera, clock, B, G, W, H, look, terrain, depthU };
  const scene = new THREE.Scene(), fx = new THREE.Scene();
  const mods = [];
  for (const name of (qs.has('mods') ? qs.get('mods') : 'terrain,veg,turtle,water,fx').split(',')) {
    if (!name) continue;
    const m = await import(`./${name}.js`);
    const o = await m.make(ctx);
    if (o.solid) scene.add(o.solid);
    if (o.fx) fx.add(o.fx);
    mods.push(o);
  }

  const air = makeAir(W, H);
  const post = makePost(W, H);
  const copyAdd = new Pass(`uniform sampler2D t; uniform float k; in vec2 vUv; layout(location=0) out vec4 O;
    void main(){ vec3 v=textureLod(t,vUv,0.).rgb; if(!(v.r+v.g+v.b>=0.&&v.r+v.g+v.b<1e5)) v=vec3(0.); O=vec4(v*k,1.); }`,
    { t: { value: null }, k: { value: 1 } }, { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, transparent: true });

  const FPS = B.fps, N = B.n;
  const invVP = new THREE.Matrix4();
  const tmpE = new THREE.Euler(), tmpQ = new THREE.Quaternion();
  const sunDir = G.uSun.value;

  // film time -> the world's own time (the last shot happens before the first)
  const worldTime = T0 => T0 >= T.dawn ? T0 - B.dur : T0;

  function place(t, jx, jy) {
    const s = clock.at(t);
    camera.position.copy(s.camP); camera.quaternion.copy(s.camQ); camera.fov = s.fov;
    // the shaking of the ride
    if (s.shake > .001) {
      const a = s.shake * .0075;
      const nx = Math.sin(t * 31.7) * .55 + Math.sin(t * 53.3 + 1.7) * .3 + Math.sin(t * 13.1 + 4.2) * .35;
      const ny = Math.sin(t * 37.9 + 2.1) * .5 + Math.sin(t * 61.1) * .28 + Math.sin(t * 11.3 + 1.2) * .4;
      const nz = Math.sin(t * 23.2 + .7) * .6 + Math.sin(t * 43.7) * .3;
      camera.quaternion.multiply(tmpQ.setFromEuler(tmpE.set(ny * a, nx * a, nz * a * 1.4)));
    }
    camera.updateProjectionMatrix();
    camera.projectionMatrix.elements[8] += jx * 2 / W; camera.projectionMatrix.elements[9] += jy * 2 / H;
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    camera.updateMatrixWorld(true);

    G.uT.value = t; G.uSpag.value = s.spag; G.uGrip.value = s.grip; G.uBlink.value = s.blink;
    G.uCam.value.copy(camera.position);
    G.uBHDir.value.copy(s.bh); G.uBHR.value = s.bhr;
    // the disk lies almost edge on to the one who watches it
    const up = new THREE.Vector3(0, 1, 0).addScaledVector(s.bh, -s.bh.y).normalize();
    const right = new THREE.Vector3().crossVectors(s.bh, up).normalize();
    const roll = .16, tilt = .13;
    const nrm = up.clone().multiplyScalar(Math.cos(roll)).addScaledVector(right, Math.sin(roll));
    nrm.multiplyScalar(Math.cos(tilt)).addScaledVector(s.bh, -Math.sin(tilt)).normalize();
    G.uBHN.value.copy(nrm);
    G.uBHX.value.crossVectors(nrm, s.bh).normalize();
    const near = smooth(80, 16, s.bhr);
    G.uBHCol.value.set(1.0, .46, .17).multiplyScalar(.05 + near * 2.6);
    // sunlight gives way to the light of the disk
    const dim = 1 - .55 * smooth(40, 45, t);
    const ash = 1 - .30 * (s.wv || 0);
    G.uSunCol.value.set(3.7, 2.62, 1.68).multiplyScalar(look.sun * dim * ash);
    G.uSkyCol.value.set(.20 + .04 * s.ws + .07 * (s.wj || 0), .31 + .02 * s.ws + .07 * (s.wj || 0), .58).multiplyScalar(dim * (1 + .38 * (s.wj || 0)));
    G.uGndCol.value.set(.17 + .20 * (s.wd || 0) + .10 * (s.wv || 0), .12 + .08 * (s.wd || 0), .085);
    return s;
  }

  const fwd = new THREE.Vector3(), focus = new THREE.Vector3(), lightPos = new THREE.Vector3();
  function fit(cam, center, size, dist) {
    // keep the map still on the ground: move it only in whole texels
    const texel = (cam.right - cam.left) / size;
    cam.position.copy(center).addScaledVector(sunDir, dist);
    cam.lookAt(center); cam.updateMatrixWorld(true);
    const e = cam.matrixWorld.elements;
    const rx = new THREE.Vector3(e[0], e[1], e[2]), ry = new THREE.Vector3(e[4], e[5], e[6]);
    const dx = center.dot(rx), dy = center.dot(ry);
    cam.position.addScaledVector(rx, Math.round(dx / texel) * texel - dx).addScaledVector(ry, Math.round(dy / texel) * texel - dy);
    cam.updateMatrixWorld(true);
  }

  function shadows(t) {
    const s = place(t, 0, 0);
    fwd.set(0, 0, -1).applyQuaternion(s.camQ); fwd.y = 0; fwd.normalize();
    const on = s.agl < 900 && t < 27.5;
    focus.copy(s.camP).addScaledVector(fwd, 300); focus.y -= Math.max(0, s.agl);
    fit(camA, focus, 4096, 1800);
    focus.copy(s.camP).addScaledVector(fwd, 1250); focus.y -= Math.max(0, s.agl);
    fit(camB, focus, 3072, 3200);
    G.uShadowMA.value.multiplyMatrices(camA.projectionMatrix, camA.matrixWorldInverse);
    G.uShadowMB.value.multiplyMatrices(camB.projectionMatrix, camB.matrixWorldInverse);
    for (const [cam, map] of [[camA, SA], [camB, SB]]) {
      renderer.setRenderTarget(map); renderer.setClearColor(0, 1); renderer.clear(true, true, false);
      if (!on) continue;
      for (const m of mods) if (m.update) m.update(t, s, camera, cam);
      const swapped = [];
      scene.traverse(o => {
        if (!o.isMesh) return;
        if (o.userData.shadow) { swapped.push([o, o.material]); o.material = o.userData.shadow; }
        else if (o.visible) { swapped.push([o, null]); o.visible = false; }
      });
      renderer.render(scene, cam);
      for (const [o, mm] of swapped) { if (mm) o.material = mm; else o.visible = true; }
    }
  }

  function sample(t, jx, jy, seed) {
    const s = place(t, jx, jy);
    for (const m of mods) if (m.update) m.update(t, s, camera, null);
    renderer.setRenderTarget(rtSolid); renderer.setClearColor(0, 1); renderer.clear(true, true, false);
    renderer.render(scene, camera);
    invVP.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).invert();
    air.render(renderer, rtSolid, rtComp, invVP, 2 * Math.tan(camera.fov * Math.PI / 360) / H, seed);
    renderer.setRenderTarget(rtComp);
    renderer.render(fx, camera);
  }

  const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };

  function motionPx(tc) {
    const a = clock.at(tc - SHUTTER / 2), b = clock.at(tc + SHUTTER / 2);
    const rot = a.camQ.angleTo(b.camQ) * H / 2 / Math.tan(a.fov * Math.PI / 360);
    const move = a.camP.distanceTo(b.camP) / Math.max(40, a.agl * 2.2) * H / 2 / Math.tan(a.fov * Math.PI / 360);
    return Math.max(rot, a.agl < 600 ? move : 0);
  }

  function showFrame(f, opts = {}) {
    f = clamp(Math.round(f), 0, N - 1);
    const film = f / FPS;
    const tc = worldTime(film);
    let spp = opts.spp ?? SPP;
    if (spp >= 4) spp = Math.round(clamp(motionPx(tc) / 3.0, spp, spp + 4));
    const flash = film < T.dawn ? smooth(T.dawn - .62, T.dawn, film) : 1 - smooth(T.dawn + .05, T.dawn + 1.55, film);
    const black = film >= T.black && film < T.dawn;
    renderer.setRenderTarget(rtAcc); renderer.setClearColor(0, 1); renderer.clear(true, false, false);
    if (!black) {
      shadows(tc);
      for (let k = 0; k < spp; k++) {
        const t = tc + (spp > 1 ? ((k + .5) / spp - .5) * SHUTTER : 0);
        const j = spp > 1 ? [halton(k + 1, 2) - .5, halton(k + 1, 3) - .5] : [0, 0];
        sample(t, j[0], j[1], (f * 7 + k * 3) % 64);
        copyAdd.uniforms.t.value = rtComp.texture; copyAdd.uniforms.k.value = 1 / spp; copyAdd.render(renderer, rtAcc);
      }
    }
    const s = place(tc, 0, 0);
    const u = post.uniforms;
    const space = smooth(27, 33, tc);
    const expo = tc < 27 ? 1.0 + .34 * s.wj - .10 * s.ws - .05 * s.wd + .12 * s.wv : lerp(1.0, 1.12, space) * (1 - .22 * smooth(41, 45.5, tc));
    u.uExpo.value = look.expo * expo;
    u.uBloom.value = look.bloom + .05 * (s.wv || 0) + .05 * smooth(38, 45, tc);
    u.uSeed.value = (f % 997) + 1; u.uTime.value = tc;
    u.uStreak.value = .07 + .16 * smooth(36, 44, tc);
    u.uCA.value = .005 + .012 * Math.min(s.shake, 1.5);
    u.uSat.value = 1.08 - .12 * s.ws + .06 * s.wv;
    u.uRed.value = .35 * smooth(43.6, 46.1, tc);
    u.uFade.value = black ? 1 : s.black;
    u.uFlash.value = flash;
    u.uWet.value = smooth(5.75, 6.15, tc) * (1 - smooth(6.7, 7.9, tc));
    // where the sun stands on the glass
    const sp = camera.position.clone().addScaledVector(sunDir, 1e5).project(camera);
    const facing = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion).dot(sunDir);
    u.uSunUV.value.set(sp.x * .5 + .5, sp.y * .5 + .5);
    u.uSunVis.value = black ? 0 : smooth(.15, .75, facing);
    const bhp = camera.position.clone().addScaledVector(s.bh, 1e5).project(camera);
    const smearK = smooth(42.6, 46.2, tc) * .42;
    post.render(renderer, rtAcc, { smear: black ? 0 : smearK, smearC: new THREE.Vector2(bhp.x * .5 + .5, bhp.y * .5 + .5) });
    return f;
  }

  const gl = renderer.getContext();
  const pixels = new Uint8Array(W * H * 4);
  async function send(f, url, opts) {
    showFrame(f, opts);
    renderer.setRenderTarget(null);
    gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    const res = await fetch(url, { method: 'POST', body: pixels });
    if (!res.ok) throw new Error('frame rejected ' + res.status);
  }
  const dbg = gl.getExtension('WEBGL_debug_renderer_info');
  showFrame(0, { spp: 1 });
  return {
    N, W, H, FPS, clock, look, showFrame, send, renderer, G, scene, camera,
    png: () => canvas.toDataURL('image/png'),
    gpu: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : '?',
    finish: () => { gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); },
  };
}

window.filmReady = boot().then(async film => {
  window.film = film;
  if (qs.has('t')) film.showFrame(+qs.get('t') * 60);
  if (qs.has('play')) { const t0 = performance.now(), from = +(qs.get('from') || 0); const tick = () => { const t = from + (performance.now() - t0) / 1000; film.showFrame(Math.min(t * 60, film.N - 1), { spp: 1 }); if (t < 50) requestAnimationFrame(tick); }; tick(); }
  return true;
}).catch(e => { console.error(e && e.stack || e); window.filmError = String(e && e.stack || e); throw e; });

// falling water (the jungle fall, the rivers that pour off the shell into space) and the desert's stone arch
import * as THREE from 'three';
import { mat, NOISE } from './lib.js';
import { U, COMMON, SHADOW } from './common.js';

const dome = (x, z) => { const r2 = (x / 3000) ** 2 + (z / 4200) ** 2; const r = Math.sqrt(r2); return r < 1 ? 950 * (1 - r2) * (1 + .35 * r2) : -2.7 * 950 * (r - 1); };

// ---------------------------------------------------------------- water in the air
const VS = `
in vec3 position; in vec4 aW;     // x across (metres), metres fallen, edge coordinate 0..1, strength
${COMMON}
uniform float uRim;
out vec4 vW4; out vec3 vW; out float vSpag;
void main(){
  vec3 p=position;
  // the sheet heaves and frays as it drops
  float ft=sqrt(max(aW.y,0.)/4.9);
  float amp=min(aW.y*.045, mix(6.,60.,uRim));
  float n=textureLod(uN2, vec2(aW.x/mix(41.,260.,uRim), (ft-uT)*.11), 0.).r-.5;
  float n2=textureLod(uN2, vec2(aW.x/mix(17.,90.,uRim)+.37, (ft-uT)*.31), 0.).g-.5;
  vec2 out2=normalize(p.xz-vec2(mix(110.,0.,uRim), mix(1500.,0.,uRim)));
  p.xz+=out2*(n*1.6+n2*.7)*amp;
  p.y+=n2*amp*.5;
  vW4=aW;
  p=spagify(p,vSpag);
  vW=p;
  gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
}`;

const FS = `
${COMMON}
uniform sampler2D uDepth;
uniform float uRim, uLayer;
in vec4 vW4; in vec3 vW; in float vSpag;
layout(location=0) out vec4 O;
void main(){
  float d=texelFetch(uDepth, ivec2(gl_FragCoord.xy), 0).r;
  if(d>gl_FragCoord.z) discard;
  float zs=d>0. ? 2.*220000./(2.+d*(220000.-2.)) : 1e9;
  float zf=1./gl_FragCoord.w;
  float soft=clamp((zs-zf)/mix(7.,40.,uRim),0.,1.)*clamp((zf-3.)/14.,0.,1.);
  float x=vW4.x+uLayer*13.7, s=max(vW4.y,0.);
  // everything on the sheet is carried at the speed water falls
  float ft=sqrt(s/4.9);
  float run=ft-uT;
  float sc=mix(1.,4.6,uRim);
  float a=textureLod(uN2, vec2(x/(34.*sc), run*.16), 0.).r;
  float b=textureLod(uN2, vec2(x/(9.5*sc)+a*.35, run*.47), 0.).g;
  float c=textureLod(uN2, vec2(x/(2.6*sc)+.5, run*1.5), 0.).a;
  float rope=a*.55+b*.55+(c-.5)*.35;
  float edge=smoothstep(0.,.28,vW4.z)*smoothstep(1.,.72,vW4.z);
  float body=smoothstep(.34,.78,rope+edge*.22-.12+uRim*.16);
  float far_=smoothstep(mix(60.,900.,uRim), mix(210.,2400.,uRim), s);
  body=smoothstep(.0,1.,body-far_*(.35+.5*(1.-c)));
  float alpha=clamp(body*(.52+.48*edge)*vW4.w*edge*1.5,0.,1.)*soft;
  // at the lip it is still clear and dark; it whitens as it breaks
  float white=smoothstep(2.,mix(26.,160.,uRim),s);
  alpha*=mix(.45,1.,white);
  // running over the lip it is already torn into white threads
  float threads=smoothstep(.52,.80,b*.6+c*.55)*uRim*(1.-white);
  alpha=max(alpha, threads*.55*soft*vW4.w*edge);
  alpha*=1.-smoothstep(mix(150.,900.,uRim), mix(205.,2300.,uRim), s);
  if(alpha<.004) discard;
  vec3 Vv=normalize(uCam-vW);
  float back=pow(max(dot(-Vv,uSun),0.),4.);
  vec3 foam=(uSunCol*(.19+.35*back)+uSkyCol*1.25+vec3(.03,.05,.09))*(.62+.62*b+.2*c);
  vec3 clear=mix(vec3(.02,.10,.11), vec3(.03,.145,.185), uRim)*(uSunCol*.5+uSkyCol*2.);
  vec3 col=mix(clear, foam, clamp(white*(.35+body)+threads*.85,0.,1.));
  col+=holeLight(Vv)*.4;
  // seen from the dark of space the falling sea keeps the light it was given
  col+=vec3(.05,.17,.24)*uRim*(.4+body)*smoothstep(1500.,6000.,length(uCam-vW));
  col=fallTint(col,vSpag);
  O=vec4(col*alpha, alpha);
}`;

function waterMaterial(ctx, rim, layer) {
  return mat(VS, FS, U({ uDepth: ctx.depthU, uRim: { value: rim }, uLayer: { value: layer } }), {
    side: THREE.DoubleSide, transparent: true, depthTest: false, depthWrite: false,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
  });
}

function jungleFall(layer) {
  const nu = 40, nv = 70, pos = [], aw = [], idx = [];
  const lipY = dome(110, 1803) + 181.5;
  for (let j = 0; j <= nv; j++) {
    const v = j / nv;
    // a short run up the stream, then over
    const over = Math.max(0, (v - .1) / .9);
    const z = v < .1 ? 1780 + v * 260 : 1806 + 34 * Math.sqrt(over) + layer * 5 * over;
    const drop = 196 * over * over;
    const y = v < .1 ? lipY + .3 : lipY - drop;
    const half = 19 + 17 * over + layer * 2;
    for (let i = 0; i <= nu; i++) {
      const u = i / nu, off = (u - .5) * 2;
      const lead = Math.sqrt(Math.max(0, 1 - off * off));
      pos.push(110 + off * half, y - (1 - lead) * 3 * (1 - over), z + lead * 5 * over);
      aw.push(off * half, drop, u, layer === 0 ? 1 : .6);
    }
  }
  for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) {
    const a = j * (nu + 1) + i, b = a + 1, c = a + nu + 1, d = c + 1;
    idx.push(a, c, b, b, c, d);
  }
  return geo(pos, aw, idx);
}

function geo(pos, aw, idx) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('aW', new THREE.Float32BufferAttribute(aw, 4));
  g.setIndex(idx);
  return g;
}

// the sea runs off the edge of the shell wherever water reaches it
function rimFalls(T, layer) {
  const N = 4200, NV = 56;
  const at = (arr, ch, x, z) => {
    const i = Math.round((x + 3200) / 4), j = Math.round((z + 4400) / 4);
    return arr[(j * T.nx + i) * 4 + ch] / 255;
  };
  const strength = new Float32Array(N + 1), along = new Float32Array(N + 1);
  let len = 0, px = 3000, pz = 0;
  for (let i = 0; i <= N; i++) {
    const th = i / N * Math.PI * 2, x = Math.cos(th) * 3000, z = Math.sin(th) * 4200;
    len += Math.hypot(x - px, z - pz); px = x; pz = z; along[i] = len;
    let s = 0;
    for (const r of [.962, .972, .98]) s = Math.max(s, at(T.mb, 3, x * r, z * r), at(T.lm, 3, x * r, z * r) * .9);
    // a few more cuts in the rim, so that she trails water on every side
    for (const [at_, w, k] of [[4.02, .030, 1], [4.36, .016, .9], [4.56, .022, 1], [4.86, .012, .8], [5.16, .035, 1], [5.55, .018, 1], [3.55, .012, .8], [6.0, .010, .7], [1.16, .016, .9], [1.88, .022, 1], [2.45, .012, .7], [.62, .012, .7]]) {
      s = Math.max(s, k * Math.max(0, 1 - Math.pow((th - at_) / (w * 1.9), 4)));
    }
    strength[i] = s;
  }
  // soften the ends of each stream
  const soft = strength.slice();
  for (let i = 0; i <= N; i++) { let a = 0; for (let k = -4; k <= 4; k++) a += strength[(i + k + N) % N]; soft[i] = a / 9; }
  const pos = [], aw = [], idx = [];
  const PATH = [[.982, 6], [.9985, 4], [1.0165, -17], [1.034, -66], [1.043, -150]];
  let col = new Int32Array(N + 1).fill(-1);
  for (let i = 0; i <= N; i++) {
    if (soft[i] < .02) continue;
    const th = i / N * Math.PI * 2, c = Math.cos(th), s = Math.sin(th);
    col[i] = pos.length / 3;
    for (let j = 0; j <= NV; j++) {
      const v = j / NV;
      let r, y, fallen;
      if (v < .22) {
        const u = v / .22 * (PATH.length - 1), k = Math.min(PATH.length - 2, Math.floor(u)), f = u - k;
        r = PATH[k][0] + (PATH[k + 1][0] - PATH[k][0]) * f; y = PATH[k][1] + (PATH[k + 1][1] - PATH[k][1]) * f;
        if (k === 0) y = dome(c * 3000 * r, s * 4200 * r) + 1.0;
        fallen = Math.max(0, 6 - y);
      } else {
        const u = (v - .22) / .78;
        const drop = 2200 * Math.pow(u, 1.7);
        r = 1.043 + .030 * Math.sqrt(u) + layer * .006 * u; y = -150 - drop;
        fallen = 156 + drop;
      }
      pos.push(c * 3000 * r, y, s * 4200 * r);
      const side = Math.min(1, soft[i] * 1.5);
      const edge = Math.min(1, Math.max(0, soft[i] * 1.2));
      aw.push(along[i], fallen, .5 - .5 * (1 - edge), side * (layer ? .6 : 1));
    }
  }
  for (let i = 0; i < N; i++) {
    if (col[i] < 0 || col[i + 1] < 0) continue;
    for (let j = 0; j < NV; j++) {
      const a = col[i] + j, b = col[i + 1] + j;
      idx.push(a, a + 1, b, b, a + 1, b + 1);
    }
  }
  return geo(pos, aw, idx);
}

// ---------------------------------------------------------------- the arch
const AVS = `
in vec3 position, normal;
${COMMON}
out vec3 vW, vW0, vN; out float vSpag;
void main(){
  vec3 w=position; vW0=w; vN=normal;
  w=spagify(w,vSpag); vW=w;
  gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);
}`;
const AFS = `
${COMMON}
${SHADOW}
in vec3 vW, vW0, vN; in float vSpag;
layout(location=0) out vec4 O;
void main(){
  vec3 Vv=uCam-vW; float dist=length(Vv); Vv/=dist;
  vec3 N=normalize(vN); if(!gl_FrontFacing) N=-N;
  vec3 q=vW0;
  float n2=texture(uN2,(q.xz+q.y*.6)/70.).g, n3=texture(uN2,(q.xy+q.z*.7)/21.).r, n4=texture(uN2,(q.zy+q.x*.5)/6.).a;
  float yy=q.y*.11+n2*2.6+n3*.7;
  float ledge=smoothstep(.0,.3,fract(yy))-smoothstep(.62,1.,fract(yy));
  vec3 jit=vec3(vn3(q/3.1), vn3(q/3.1+5.), vn3(q/3.1+9.))-.5;
  vec3 jit2=vec3(vn3(q/11.), vn3(q/11.+15.), vn3(q/11.+29.))-.5;
  N=normalize(N+jit*.7+jit2*.8+vec3(0.,(ledge-.55)*.55,0.));
  float band=texture(uN2,vec2(q.y*.0125+n3*.02,.37)).g, band2=texture(uN2,vec2(q.y*.047,.81)).r;
  vec3 stone=mix(vec3(.26,.075,.034), vec3(.60,.29,.13), smoothstep(.3,.7,band));
  stone=mix(stone, vec3(.74,.54,.33), smoothstep(.62,.78,band2)*.7);
  stone*=(.66+.5*ledge)*(.78+.44*n4);
  stone=mix(stone, vec3(.70,.42,.19), smoothstep(.6,.9,N.y));
  float sh=sunShadow(q+N*1.6,1.2);
  float ao=.55+.45*ledge;
  float ndl=clamp(dot(N,uSun),0.,1.);
  vec3 col=stone*(uSunCol*ndl*sh+hemi(N)*ao*1.15+holeLight(N));
  col+=stone*uSunCol*.10*clamp(-N.y*.6+.4,0.,1.);
  col=fallTint(col,vSpag);
  O=vec4(col,1.);
}`;
const ADEPTH = `
in vec3 vW, vW0, vN; in float vSpag;
layout(location=0) out vec4 O;
void main(){ O=vec4(1.); }`;

function noise3(x, y, z) {
  const h = (i, j, k) => { let n = Math.imul(i, 374761393) ^ Math.imul(j, 668265263) ^ Math.imul(k, 2147483647); n = Math.imul(n ^ (n >>> 13), 1274126177); return ((n ^ (n >>> 16)) >>> 0) / 4294967296; };
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z);
  const f = v => v * v * (3 - 2 * v);
  const u = f(x - i), v = f(y - j), w = f(z - k), l = (a, b, t) => a + (b - a) * t;
  return l(l(l(h(i, j, k), h(i + 1, j, k), u), l(h(i, j + 1, k), h(i + 1, j + 1, k), u), v),
    l(l(h(i, j, k + 1), h(i + 1, j, k + 1), u), l(h(i, j + 1, k + 1), h(i + 1, j + 1, k + 1), u), v), w);
}

function archGeometry() {
  const cx = -60, cz = 800, base = dome(cx, cz) + 192;
  const nu = 260, nv = 160, pos = [], idx = [];
  for (let i = 0; i <= nu; i++) {
    const u = i / nu;
    const a = -.22 + u * (Math.PI + .44);
    // an uneven span, one leg stouter than the other
    const ox = -Math.cos(a) * (104 + 10 * Math.sin(a * 2.3)), oy = Math.sin(a) * (122 + 9 * Math.sin(a * 3.1 + 1));
    const tx = Math.sin(a) * 104, ty = Math.cos(a) * 122, tl = Math.hypot(tx, ty);
    const nx = -ty / tl, ny = tx / tl;          // in the plane of the arch, outward
    const foot = Math.pow(1 - Math.max(0, Math.sin(a)), 2.2);
    const rIn = 25 + 24 * foot + (u < .5 ? 7 : 0), rZ = 34 + 28 * foot;
    for (let j = 0; j <= nv; j++) {
      const v = (j % nv) / nv * Math.PI * 2;
      const c = Math.cos(v), s = Math.sin(v);
      const sq = k => Math.sign(k) * Math.pow(Math.abs(k), .72);
      let x = cx + ox + nx * sq(c) * rIn, y = base + oy + ny * sq(c) * rIn, z = cz + sq(s) * rZ;
      const big = noise3(x / 46, y / 46, z / 46) - .5, mid = noise3(x / 17 + 9, y / 17, z / 17) - .5, small = noise3(x / 6, y / 6 + 4, z / 6) - .5;
      // strata: soft beds eaten back, hard beds standing proud
      const bed = noise3(.5, y / 8.5 + noise3(x / 60, 0, z / 60) * 1.4, .5) - .5;
      const d = big * 19 + mid * 9 + small * 3.2 + bed * 11;
      const out = [nx * c, ny * c, s], ol = Math.hypot(...out);
      x += out[0] / ol * d; y += out[1] / ol * d; z += out[2] / ol * d;
      pos.push(x, y, z);
    }
  }
  for (let i = 0; i < nu; i++) for (let j = 0; j < nv; j++) {
    const a = i * (nv + 1) + j, b = a + 1, c = a + nv + 1, d = c + 1;
    idx.push(a, b, c, b, d, c);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

export async function make(ctx) {
  const solid = new THREE.Group(), fx = new THREE.Group();

  const arch = new THREE.Mesh(archGeometry(), mat(AVS, AFS, U(), { side: THREE.DoubleSide }));
  arch.userData.shadow = mat(AVS, ADEPTH, U(), { side: THREE.DoubleSide });
  arch.frustumCulled = false;
  solid.add(arch);

  const add = (g, m) => { const o = new THREE.Mesh(g, m); o.frustumCulled = false; fx.add(o); return o; };
  for (let l = 0; l < 3; l++) add(jungleFall(l), waterMaterial(ctx, 0, l));
  for (let l = 0; l < 2; l++) add(rimFalls(ctx.terrain, l), waterMaterial(ctx, 1, l));
  return { solid, fx };
}

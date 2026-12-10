// the lens: bloom and streaks, the smear of the fall, grade, grain, the flash of the new dawn
import * as THREE from 'three';
import { rt, Pass, NOISE } from './lib.js';

export function makePost(W, H) {
  const down = new Pass(`uniform sampler2D t; uniform vec2 px; uniform float first; in vec2 vUv; layout(location=0) out vec4 O;
    vec3 f(vec2 o){ vec3 c=textureLod(t,vUv+o*px,0.).rgb; if(!(c.r+c.g+c.b<1e6)) c=vec3(0.); return min(c,vec3(60.)); }
    float w(vec3 c){ return first>0.? 1./(1.+max(c.r,max(c.g,c.b))*.2) : 1.; }
    void main(){
      vec3 a=f(vec2(-2,-2)),b=f(vec2(0,-2)),c=f(vec2(2,-2)),d=f(vec2(-2,0)),e=f(vec2(0)),g=f(vec2(2,0)),h=f(vec2(-2,2)),i=f(vec2(0,2)),j=f(vec2(2,2));
      vec3 k=f(vec2(-1,-1)),l=f(vec2(1,-1)),m=f(vec2(-1,1)),n=f(vec2(1,1));
      vec3 q0=(k+l+m+n)*.25,q1=(a+b+d+e)*.25,q2=(b+c+e+g)*.25,q3=(d+e+h+i)*.25,q4=(e+g+i+j)*.25;
      float w0=.5*w(q0),w1=.125*w(q1),w2=.125*w(q2),w3=.125*w(q3),w4=.125*w(q4);
      O=vec4((q0*w0+q1*w1+q2*w2+q3*w3+q4*w4)/(w0+w1+w2+w3+w4),1.); }`,
    { t: { value: null }, px: { value: new THREE.Vector2() }, first: { value: 0 } });
  const up = new Pass(`uniform sampler2D t; uniform vec2 px; uniform float k; in vec2 vUv; layout(location=0) out vec4 O;
    void main(){ vec3 s=vec3(0.); for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ float w=(2.-abs(float(x)))*(2.-abs(float(y)))/16.; s+=w*textureLod(t,vUv+vec2(x,y)*px,0.).rgb; }
      O=vec4(s*k,1.); }`,
    { t: { value: null }, px: { value: new THREE.Vector2() }, k: { value: 1 } },
    { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, transparent: true });
  const mips = [];
  for (let i = 0, w = W >> 1, h = H >> 1; i < 7; i++, w = Math.max(2, w >> 1), h = Math.max(2, h >> 1)) mips.push(rt(w, h));

  // the long blue streak an anamorphic lens draws from a hot point
  const streakA = rt(W >> 2, H >> 3), streakB = rt(W >> 2, H >> 3);
  const streak = new Pass(`uniform sampler2D t; uniform float stp, cut; in vec2 vUv; layout(location=0) out vec4 O;
    void main(){ vec3 s=vec3(0.); float ws=0.;
      for(int i=-7;i<=7;i++){ float w=exp(-float(i*i)/22.); vec3 c=textureLod(t,vUv+vec2(float(i)*stp,0.),0.).rgb; c=max(c-cut,0.); s+=c*w; ws+=w; }
      O=vec4(s/ws,1.); }`, { t: { value: null }, stp: { value: .01 }, cut: { value: 0 } });

  const smearRT = rt(W, H);
  const smear = new Pass(`uniform sampler2D t; uniform vec2 uC; uniform float uK, uSeed; in vec2 vUv; layout(location=0) out vec4 O;
    ${NOISE}
    void main(){
      vec2 d=vUv-uC; float j=hash13(vec3(gl_FragCoord.xy,uSeed));
      vec3 s=vec3(0.); float ws=0.;
      float r=length(d*vec2(1.778,1.));
      float k=uK*smoothstep(.02,.55,r);
      for(int i=0;i<24;i++){ float u=(float(i)+j)/24.; float w=1.-u*.55;
        vec2 uv=uC+d*(1.-u*k);
        float a=u*uK*.5*smoothstep(.0,.6,r); vec2 q=(uv-uC)*vec2(1.778,1.);
        q=mat2(cos(a),sin(a),-sin(a),cos(a))*q; uv=uC+q/vec2(1.778,1.);
        vec3 c=textureLod(t,uv,0.).rgb; w*=1.+dot(c,vec3(.33))*uK*1.5; s+=c*w; ws+=w; }
      O=vec4(s/ws,1.); }`, { t: { value: null }, uC: { value: new THREE.Vector2(.5, .5) }, uK: { value: 0 }, uSeed: { value: 0 } });

  const fin = new Pass(`uniform sampler2D tC, tB, tS; uniform float uExpo, uBloom, uSeed, uFade, uCA, uFlash, uStreak, uSat, uRed, uWet, uTime;
    uniform vec2 uRes, uSunUV; uniform float uSunVis;
    uniform vec3 uTintLo, uTintHi;
    in vec2 vUv; layout(location=0) out vec4 O;
    ${NOISE}
    vec3 aces(vec3 x){
      const mat3 i=mat3(.59719,.07600,.02840, .35458,.90834,.13383, .04823,.01566,.83777);
      const mat3 o=mat3(1.60475,-.10208,-.00327, -.53108,1.10813,-.07276, -.07367,-.00605,1.07602);
      vec3 v=i*x; vec3 a=v*(v+.0245786)-.000090537; vec3 b=v*(.983729*v+.4329510)+.238081; return clamp(o*(a/b),0.,1.);
    }
    void main(){
      vec2 uv=vUv;
      // beads on the glass after the falls
      float wet=0.; vec2 bend=vec2(0.);
      if(uWet>.003){
        for(int k=0;k<2;k++){
          float sc=k==0?7.:15.;
          vec2 p=uv*vec2(1.778,1.)*sc; p.y+=uTime*sc*.02*float(k+1);
          vec2 i=floor(p), f=fract(p)-.5;
          vec3 h=hash33(vec3(i,float(k)*13.+1.));
          if(h.y<uWet*.33){
            vec2 c=(h.xz-.5)*.45; vec2 d=f-c; d.y*=.8;
            float R=.07+.13*h.x*h.x; float r=length(d)+(vn(p*6.)-.5)*.05;
            float m=smoothstep(R,R*.6,r)*uWet;
            bend+=-d/R*m*(.8/sc); wet=max(wet,m);
          }
        }
        uv+=bend*.5;
      }
      vec2 q=uv-.5; float r2=dot(q,q);
      vec2 ca=q*r2*uCA;
      vec3 col=vec3(textureLod(tC,uv-ca,0.).r, textureLod(tC,uv,0.).g, textureLod(tC,uv+ca,0.).b);
      vec3 bl=vec3(textureLod(tB,uv-ca*1.8,0.).r, textureLod(tB,uv,0.).g, textureLod(tB,uv+ca*1.8,0.).b)*.28;
      if(wet>0.) col=mix(col, bl*1.2, wet*.5);
      col=mix(col,bl,uBloom);
      col+=bl*uBloom*.55;
      col+=textureLod(tS,uv,0.).rgb*vec3(.28,.5,1.)*uStreak;
      // veiling light when the sun is near the frame
      if(uSunVis>.001){
        vec2 d=(uv-uSunUV)*vec2(1.778,1.); float r=length(d);
        col+=vec3(1.,.62,.30)*uSunVis*(.075*exp(-r*r*2.2)+.02*exp(-r*.9));
      }
      col*=uExpo;
      col*=1.-.36*smoothstep(.10,.58,r2*(1.+.25*r2));
      col=aces(col*1.02);
      float l=dot(col,vec3(.2126,.7152,.0722));
      col=max(mix(vec3(l),col,uSat),0.);
      col+=uTintLo*(1.-smoothstep(.0,.38,l));
      col*=mix(vec3(1.),uTintHi,smoothstep(.22,.9,l));
      col=mix(col,col*col*(3.-2.*col),.20);
      col=mix(col, col*vec3(1.,.45,.28), uRed*(1.-smoothstep(.55,1.,l)));
      col=clamp(col,0.,1.);
      vec3 g=mix(col*12.92, 1.055*pow(col,vec3(1./2.4))-.055, step(.0031308,col));
      float n=hash13(vec3(gl_FragCoord.xy,uSeed))-.5, n2=hash13(vec3(gl_FragCoord.xy*.5+9.,uSeed+3.))-.5;
      g+=(n*.022+n2*.012)*(1.-.55*abs(l*2.-1.));
      g*=1.-uFade;
      // the flash: from a point of light to a whole sky, then it thins
      if(uFlash>.001){
        vec2 d=(vUv-vec2(.5,.52))*vec2(1.778,1.);
        // white at the heart, gold toward the edges, never a flat card
        float ang=atan(d.y,d.x);
        float ray=.5+.5*sin(ang*13.+sin(ang*5.)*2.+uFlash*3.);
        vec3 fc=mix(vec3(.93,.66,.38), vec3(1.,.97,.90), exp(-dot(d,d)*1.5));
        fc+=vec3(.10,.07,.03)*ray*smoothstep(.05,.7,length(d));
        fc+=vec3(.10,.08,.05)*exp(-d.y*d.y*900.);
        float rad=mix(.015,1.9,pow(uFlash,2.2));
        float f=clamp(exp(-dot(d,d)/(rad*rad))*smoothstep(0.,.25,uFlash)*1.25+smoothstep(.72,1.,uFlash),0.,1.);
        f=max(f, exp(-dot(d,d)*900.)*smoothstep(0.,.03,uFlash));
        g=mix(g,fc,f);
      }
      g+=(hash13(vec3(gl_FragCoord.yx,uSeed+11.))-.5)/255.;
      O=vec4(clamp(g,0.,1.),1.);
    }`,
    { tC: { value: null }, tB: { value: null }, tS: { value: null }, uExpo: { value: 1 }, uBloom: { value: .07 }, uSeed: { value: 1 }, uFade: { value: 0 }, uCA: { value: .006 },
      uFlash: { value: 0 }, uStreak: { value: .1 }, uSat: { value: 1.08 }, uRed: { value: 0 }, uWet: { value: 0 }, uTime: { value: 0 }, uSunVis: { value: 0 },
      uSunUV: { value: new THREE.Vector2() }, uRes: { value: new THREE.Vector2(W, H) },
      uTintLo: { value: new THREE.Vector3(-.004, .002, .012) }, uTintHi: { value: new THREE.Vector3(1.035, 1.0, .945) } });

  function render(r, src, opts) {
    let source = src;
    if (opts.smear > .001) {
      smear.uniforms.t.value = src.texture; smear.uniforms.uK.value = opts.smear; smear.uniforms.uC.value.copy(opts.smearC); smear.uniforms.uSeed.value = fin.uniforms.uSeed.value;
      smear.render(r, smearRT); source = smearRT;
    }
    let s = source;
    for (let i = 0; i < mips.length; i++) {
      down.uniforms.t.value = s.texture; down.uniforms.px.value.set(1 / s.width, 1 / s.height); down.uniforms.first.value = i === 0 ? 1 : 0;
      down.render(r, mips[i]); s = mips[i];
    }
    streak.uniforms.t.value = mips[1].texture; streak.uniforms.stp.value = 4 / (W >> 2); streak.uniforms.cut.value = 2.2; streak.render(r, streakA);
    streak.uniforms.t.value = streakA.texture; streak.uniforms.stp.value = 17 / (W >> 2); streak.uniforms.cut.value = 0; streak.render(r, streakB);
    r.autoClear = false;
    for (let i = mips.length - 1; i > 0; i--) {
      up.uniforms.t.value = mips[i].texture; up.uniforms.px.value.set(1 / mips[i].width, 1 / mips[i].height); up.uniforms.k.value = .8;
      up.render(r, mips[i - 1]);
    }
    fin.uniforms.tC.value = source.texture; fin.uniforms.tB.value = mips[0].texture; fin.uniforms.tS.value = streakB.texture;
    fin.render(r, null);
  }
  return { render, uniforms: fin.uniforms };
}

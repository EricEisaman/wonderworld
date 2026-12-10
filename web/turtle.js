// The world turtle: sculpted head and neck, the horn rim of the shell, the belly, four flippers, and an eye that looks back
import * as THREE from 'three';
import { mat, loadRaw, smooth, clamp } from './lib.js';
import { U, COMMON } from './common.js';

/** the stroke of the front flippers: down-strokes fall at 27, 36 and 45 s */
export const STROKE_T0 = 31.5, STROKE_PERIOD = 9.0;

// ---------------------------------------------------------------- one hide for everything
const VS = `
in vec3 position, normal, aRest; in vec4 aSkin;
uniform float uBend, uHeadYaw, uHeadLift;
${COMMON}
out vec3 vW, vW0, vN, vR; out vec4 vS; out float vSpag;
void main(){
  vec3 p=position;
  if(aSkin.w>.5 && aSkin.w<1.5) p.y+=uBend*aSkin.z*aSkin.z;
  vec3 nr=normal;
  if(aSkin.w<.5){
    // she can turn her head: the neck twists more the higher it goes
    float k=smoothstep(380.,1900.,aRest.y);
    p.y+=uHeadLift*k;
    float a=uHeadYaw*k;
    float c=cos(a), s=sin(a);
    mat2 R=mat2(c,-s,s,c);
    p.xz=R*(p.xz-vec2(0.,-5100.))+vec2(0.,-5100.);
    nr.xz=R*nr.xz;
  }
  vec3 w=(modelMatrix*vec4(p,1.)).xyz;
  vN=normalize(mat3(modelMatrix)*nr);
  vR=aRest; vS=aSkin; vW0=w;
  w=spagify(w,vSpag);
  vW=w;
  gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);
}`;

const LIGHT = `
// the shell and the head are large enough to be worked out as shapes
float bigShadow(vec3 p){
  vec3 R=vec3(2880.,880.,4040.);
  vec3 o=p/R, d=uSun/R;
  float t=max(-dot(o,d)/dot(d,d),0.);
  float s=smoothstep(.90,1.05,length(o+d*t));
  vec3 hc=vec3(0.,2290.,-5480.)-p;
  float th=dot(hc,uSun);
  if(th>150.) s*=smoothstep(380.,640.,length(hc-uSun*th));
  return s;
}
vec3 spaceAmbient(vec3 N, vec3 p){
  // dim blue from the stars above, warm light thrown back by the world on her back
  vec3 a=mix(vec3(.030,.026,.040), vec3(.085,.13,.25), N.y*.5+.5);
  a+=vec3(.05,.07,.12)*max(-dot(N,uSun),0.)*.5;
  return a;
}
vec3 litSkin(vec3 alb, vec3 N, vec3 V, vec3 p, float ao, float rough, float spec){
  float sh=bigShadow(p+N*60.);
  float ndl=dot(N,uSun);
  float wrap=clamp((ndl+.22)/1.22,0.,1.);
  vec3 col=alb*(uSunCol*wrap*wrap*sh*1.05 + spaceAmbient(N,p)*ao*1.35 + holeLight(N)*ao);
  vec3 H=normalize(V+uSun);
  float e=2./(rough*rough);
  col+=uSunCol*pow(max(dot(N,H),0.),e)*(e+2.)*.020*spec*sh*clamp(ndl*3.,0.,1.);
  // the glow of the hole's disk, taken as a second, warmer sun on the side we see
  vec3 K=normalize(uBHDir*.5+vec3(.86,.34,-.12));
  float kk=clamp((dot(N,K)+.12)/1.12,0.,1.);
  float kamt=(.62+.38*smoothstep(25.,28.,uT))*(.35+.65*ao);
  vec3 kc=vec3(1.08,.58,.29)*kamt;
  col+=alb*kc*pow(kk,1.5)*1.5;
  col+=kc*pow(max(dot(N,normalize(V+K)),0.),e*.7)*(e+2.)*.0038*spec;
  // and the world on her back throws its own light forward onto the neck
  vec3 FB=normalize(vec3(.28,.30,.91));
  col+=alb*vec3(.66,.52,.36)*pow(clamp((dot(N,FB)+.15)/1.15,0.,1.),1.4)*ao*.95;
  float rim=pow(1.-clamp(dot(N,V),0.,1.),3.);
  col+=vec3(.10,.24,.62)*rim*ao*(.35+.65*smoothstep(-.4,.6,-dot(N,uSun)))*.75;
  col+=uBHCol*rim*ao*clamp(dot(N,uBHDir)+.5,0.,1.)*1.4;
  return col;
}
`;

const CELLS = `
// cells in space: xyz = way to the nearest border, w = distance to it
vec4 cells(vec3 p, out float id, out vec3 toC){
  vec3 n=floor(p), f=fract(p), mg=vec3(0.), mr=vec3(0.); float md=8.;
  for(int k=-1;k<=1;k++) for(int j=-1;j<=1;j++) for(int i=-1;i<=1;i++){
    vec3 g=vec3(i,j,k), r=g+hash33(n+g)*.78+.11-f; float d=dot(r,r);
    if(d<md){ md=d; mr=r; mg=g; }
  }
  float me=8.; vec3 ml=vec3(0.,1.,0.);
  for(int k=-1;k<=1;k++) for(int j=-1;j<=1;j++) for(int i=-1;i<=1;i++){
    vec3 g=mg+vec3(i,j,k), r=g+hash33(n+g)*.78+.11-f, dr=r-mr;
    if(dot(dr,dr)>.0004){ vec3 u=normalize(dr); float d=dot(.5*(mr+r),u); if(d<me){ me=d; ml=u; } }
  }
  id=hash13(n+mg+3.7); toC=mr;
  return vec4(ml, me);
}
// turn the normal over the rounded edge of a plate
vec3 plateNormal(vec3 N, vec4 c, vec3 toC, float w, float depth, float dome){
  float x=clamp(c.w/w,0.,1.);
  float dh=6.*x*(1.-x)/w;
  vec3 g=c.xyz-N*dot(c.xyz,N);
  vec3 q=toC-N*dot(toC,N);
  return normalize(N+g*dh*depth-q*dome);
}
`;

const FS = `
${COMMON}
${LIGHT}
${CELLS}
in vec3 vW, vW0, vN, vR; in vec4 vS; in float vSpag;
layout(location=0) out vec4 O;

void main(){
  int kind=int(vS.w+.5);
  vec3 Vv=uCam-vW; float dist=length(Vv); Vv/=dist;
  vec3 N=normalize(vN);
  if(!gl_FrontFacing) N=-N;
  vec3 N0=N;
  vec3 R=vR;
  float ao=vS.y;
  float fw=length(fwidth(R))+1e-4;
  vec3 alb=vec3(.1); float rough=.42, spec=.55;

  float big=vn3(R/760.), mid=vn3(R/230.+7.), fine=vn3(R/31.), grit=vn3(R/7.5);

  if(kind==0||kind==1){
    float headW = kind==0 ? vS.z : .62;
    float dim_ = kind==1 ? .72 : 1.;
    float cs=vS.x;
    // warp so the plates are not ruled
    vec3 wp=R+(vec3(vn3(R/190.), vn3(R/190.+11.), vn3(R/190.+23.))-.5)*cs*.34;
    float id; vec3 toC;
    vec4 c=cells(wp/cs, id, toC);
    float aa=clamp(fw/cs*1.5,0.,.12);
    // plates: dark hearts, rays of amber, pale seams
    vec3 dark=mix(vec3(.052,.031,.014), vec3(.135,.098,.036), id);
    float rays=vn3(normalize(toC+1e-4)*5.5+id*17.);
    vec3 plate=mix(dark, vec3(.37,.19,.044), smoothstep(.46,.78,rays)*smoothstep(.05,.40,length(toC))*.9);
    plate*=.72+.56*mid;
    vec3 seam=mix(vec3(.44,.34,.165), vec3(.68,.55,.30), fine);
    float sw=(.060+.045*vn3(R/90.))*(.55+.45*headW);
    float isSeam=1.-smoothstep(sw-aa,sw+aa+.012,c.w);
    alb=mix(plate, seam, isSeam);
    N=plateNormal(N, c, toC, .17, .115*(.5+.5*headW), .34*headW);
    // neck skin is softer, greyer, finer
    float soft=(1.-headW)*(kind==0?1.:0.);
    if(soft>0.){
      vec3 neckC=mix(vec3(.115,.082,.036), vec3(.31,.215,.088), smoothstep(.3,.7,mid))*(.75+.5*big);
      alb=mix(alb, mix(neckC, alb*.9, .30), soft);
    }
    // old skin gathers into deep folds round the neck, which is how one knows it is flesh and bends
    if(soft>0.){
      float s=R.y-(R.z+5000.)*.30+vn3(R/340.)*240.+vn3(R/95.+4.)*70.;
      float u=fract(s/205.)-.5;
      float crease=smoothstep(.0,.13,abs(u));
      float u2=fract(s/61.+vn3(R/120.)*1.3)-.5;
      float fine2=smoothstep(.0,.16,abs(u2));
      float k=soft*(1.-smoothstep(30.,70.,fw));
      alb*=mix(1., (.34+.66*crease)*(.78+.22*fine2), k);
      N=normalize(N+vec3(0.,1.,0.)*(sign(u)*(1.-smoothstep(.0,.42,abs(u)))*.80+sign(u2)*(1.-fine2)*.30)*k);
      ao*=1.-.45*(1.-crease)*k;
    }
    // a second, smaller scaling within the first
    float s2=cs*.19;
    float near2=1.-smoothstep(s2*.10, s2*.40, fw);
    if(near2>0.){
      float id2; vec3 t2;
      vec4 c2=cells((wp+vec3(7.))/s2, id2, t2);
      N=normalize(mix(N, plateNormal(N, c2, t2, .24, .085, .22), near2));
      alb*=mix(1., (.80+.40*id2)*(.62+.38*smoothstep(0.,.11,c2.w)), near2*(.75-.25*isSeam));
    }
    // pale underneath
    float belly=smoothstep(.05,-.62,N0.y+(mid-.5)*.4);
    if(kind==0) belly=max(belly, smoothstep(2110.,1975.,R.y+(mid-.5)*80.)*vS.z);
    vec3 cream=mix(vec3(.34,.255,.125), vec3(.52,.43,.245), mid)*(.68+.32*smoothstep(0.,.1,c.w));
    alb=mix(alb, cream, belly*.9);
    alb*=(.8+.4*grit)*dim_;
    // old growth: moss in the hollows of the upper side, crusts of barnacle
    float moss=smoothstep(.35,.86,N0.y)*smoothstep(.46,.66,vn3(R/330.+3.)*.7+fine*.3+(1.-smoothstep(0.,.14,c.w))*.18);
    if(moss>0.){
      vec3 mc=mix(vec3(.016,.040,.006), vec3(.085,.125,.018), fine)*(.55+.9*grit);
      alb=mix(alb, mc, moss*.92);
      N=normalize(N+(vec3(vn3(R/11.), vn3(R/11.+5.), vn3(R/11.+9.))-.5)*moss*1.3);
      spec*=1.-moss*.85;
    }
    float patch_=smoothstep(.60,.74,vn3(R/410.+19.));
    if(patch_>0. && fw<14.){
      vec3 q=R/16.+(vec3(fine,grit,mid)-.5)*.7; vec3 ci=floor(q); vec3 h=hash33(ci);
      float d=length(fract(q)-(.3+.4*h))/(.55+.7*h.z);
      float shell=step(.66,h.x)*smoothstep(.36,.22,d);
      float hole=smoothstep(.11,.04,d);
      alb=mix(alb, vec3(.24,.22,.16)*(.6+.7*grit)*(1.-.45*hole), shell*patch_*.72*(1.-smoothstep(4.,9.,fw)));
    }
    ao*=.55+.45*smoothstep(0.,.09,c.w);
  } else if(kind==2){
    // the horn rim: one great scale after another, each with its rings of growth
    float u=R.x, v=R.y;
    float cell=floor(u), f=fract(u);
    float h=hash11(cell+3.1);
    float seamD=min(f,1.-f);
    float rings=abs(fract(length(vec2((f-.5)*1.25, v-.28))*9.+mid*.8)-.5)*2.;
    vec3 horn=mix(vec3(.030,.017,.009), vec3(.125,.068,.026), h*.6+big*.4);
    float streak=vn(vec2((f-.5)*19./(1.1+v*1.6)+cell*7., v*2.2));
    horn=mix(horn, vec3(.34,.20,.055), smoothstep(.55,.82,streak)*.75);
    horn*=.74+.30*rings+.2*fine;
    alb=mix(horn, vec3(.25,.20,.11), smoothstep(.022,.006,seamD+(fine-.5)*.012));
    vec3 tang=normalize(vec3(-vW0.z/4200./4200., 0., vW0.x/3000./3000.));
    float bev=smoothstep(.07,.0,seamD)*(f<.5?-1.:1.);
    N=normalize(N+tang*bev*.65+vec3(0.,(rings-.5)*.22,0.)+(vec3(fine,grit,mid)-.5)*.35);
    float top=smoothstep(.20,.03,v+(mid-.5)*.12);
    alb=mix(alb, mix(vec3(.018,.045,.007),vec3(.09,.12,.02),fine), max(top, smoothstep(.5,.72,vn3(R*vec3(.8,5.,1.)+4.))*.5*(1.-v)));
    // water has run over this edge for an age
    float run=smoothstep(.56,.8,vn(vec2(u*17., v*1.3)))*smoothstep(.05,.3,v);
    alb=mix(alb, alb*.5+vec3(.05,.06,.065), run*.6);
    rough=.34; spec=.7; ao*=1.-.5*smoothstep(.6,1.,v);
  } else {
    // the belly: broad pale plates joined by dark sutures
    float id; vec3 toC;
    vec4 c=cells(R/720.+vec3(big*.25), id, toC);
    alb=mix(vec3(.31,.215,.085), vec3(.54,.42,.20), id*.6+mid*.4);
    alb*=.72+.28*abs(fract(length(toC)*11.+fine*.5)-.5)*2.;
    alb=mix(vec3(.065,.045,.022), alb, smoothstep(.008,.045,c.w));
    N=plateNormal(N, c, toC, .09, .05, .08);
    alb*=.8+.4*grit;
    alb=mix(alb, vec3(.055,.065,.03), smoothstep(.55,.75,vn3(R/540.))*.6);
    rough=.5; spec=.35;
  }
  vec3 col=litSkin(alb, N, Vv, vW0, ao, rough, spec);
  col=fallTint(col,vSpag);
  O=vec4(col,1.);
}`;

// ---------------------------------------------------------------- the eye
const EYE_VS = `
in vec3 position, normal;
${COMMON}
out vec3 vW, vW0, vL; out float vSpag;
void main(){
  // the ball is flattened front to back; this is its true normal in the world
  vL=mat3(modelMatrix)*(position*vec3(1./.64,1.,1.));
  vec3 w=(modelMatrix*vec4(position,1.)).xyz; vW0=w;
  w=spagify(w,vSpag); vW=w;
  gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);
}`;

const EYE_FS = `
${COMMON}
${LIGHT}
uniform sampler2D uSkyTex;
uniform vec3 uGaze, uC;
uniform float uRad;
in vec3 vW, vW0, vL; in float vSpag;
layout(location=0) out vec4 O;

vec3 env(vec3 d){
  vec2 uv=vec2(atan(d.x,-d.z)/TAU+.5, asin(clamp(d.y,-1.,1.))/PI+.5);
  vec3 c=textureLod(uSkyTex,uv,0.).rgb*3.+vec3(.004,.007,.016);
  // the hole, as a wet eye sees it
  float a=acos(clamp(dot(d,uBHDir),-1.,1.));
  vec3 off=d-uBHDir*dot(d,uBHDir);
  float h=dot(off,uBHN);
  vec3 ring=vec3(3.6,1.55,.45)*exp(-pow((a-.088)/.016,2.));
  ring+=vec3(2.6,1.0,.28)*exp(-pow(h/.012,2.))*exp(-pow(a/.24,2.))*smoothstep(.05,.08,a);
  c=mix(c, vec3(0.), smoothstep(.082,.066,a));
  c+=ring+vec3(.7,.28,.08)*exp(-pow(a/.30,2.))*.35;
  // the world on her own back, low behind
  c+=vec3(.05,.09,.07)*smoothstep(.1,-.5,d.y);
  float s=max(dot(d,uSun),0.);
  c+=uSunCol*(pow(s,2600.)*60.+pow(s,160.)*.9+pow(s,12.)*.03);
  return c;
}
void main(){
  vec3 n=normalize(vL);
  vec3 Vv=normalize(uCam-vW);
  vec3 g=normalize(uGaze);
  vec3 ex=normalize(cross(vec3(0.,1.,0.), g)), ey=cross(g,ex);
  float cg=dot(n,g);
  float cornea=smoothstep(.78,.86,cg);
  // the cornea stands proud and turns the light more sharply
  vec3 nc=normalize(n+(n-g*cg)*.45*cornea);
  // look through it onto the iris
  vec3 t=refract(-Vv, nc, 1./1.376);
  vec3 P=n;
  float s=(.80-dot(P,g))/min(dot(t,g),-.05);
  vec3 hit=P+t*max(s,0.);
  vec2 q=vec2(dot(hit,ex), dot(hit,ey));
  float r=length(q)/.56;
  float a=atan(q.y,q.x);
  float breathe=1.+.07*sin(uT*1.9);
  float pup=.36*breathe*(1.-.06*uBlink)+(vn(vec2(a*5.,3.))-.5)*.018;
  float fib=vn(vec2(a*34.+vn(vec2(r*7.,a*3.))*2.4, r*3.2))*.55+vn(vec2(a*91., r*11.))*.45;
  float fib2=vn(vec2(a*13.-r*2., r*9.+4.));
  vec3 iris=mix(vec3(.060,.024,.005), vec3(.52,.26,.030), smoothstep(.30,.72,fib));
  iris=mix(iris, vec3(.95,.62,.12), exp(-pow((r-pup-.10)/.10,2.))*(.5+.8*fib));
  iris=mix(iris, vec3(.10,.085,.030), smoothstep(.62,.95,r)*(.5+.5*fib2));
  iris*=.45+1.1*smoothstep(.25,.65,fib2*.5+fib*.5);
  iris*=1.-.85*smoothstep(.86,1.02,r);
  float crypt=smoothstep(.68,.84,vn(vec2(a*19., r*8.+11.)))*smoothstep(pup+.05,pup+.25,r)*smoothstep(.85,.6,r);
  iris*=1.-.7*crypt;
  vec3 white=mix(vec3(.050,.028,.016), vec3(.14,.075,.040), vn3(n*7.))*(.7+.6*vn3(n*23.));
  float veins=1.-smoothstep(.0,.06,abs(vn3(n*9.+vn3(n*4.)*2.)-.5));
  white=mix(white, vec3(.12,.016,.008), veins*.45);
  float inIris=smoothstep(1.06,.98,r)*step(0.,cg);
  vec3 alb=mix(white, iris, inIris);
  alb*=1.-inIris*smoothstep(pup+.035,pup-.035,r);
  // light gathers on the far side of the iris from where it enters
  float sh=bigShadow(vW0+n*40.);
  float ndl=clamp(dot(g,uSun)*.55+.45,0.,1.);
  vec3 away=-(uSun-g*dot(uSun,g));
  float caustic=pow(clamp(dot(normalize(vec3(q,0.)+1e-4), vec3(dot(away,ex),dot(away,ey),0.))*.5+.5,0.,1.),2.)*r;
  vec3 col=alb*(uSunCol*ndl*sh*(.50+1.5*caustic*inIris)+spaceAmbient(n,vW0)*2.2+holeLight(n)+vec3(.05));
  // lid shadow over the top of the ball
  float lidTop=mix(.52,-.24,uBlink);
  col*=1.-.7*smoothstep(lidTop-.36, lidTop+.04, dot(n,vec3(0.,1.,0.)));
  // wet surface
  float nv=clamp(dot(nc,Vv),0.,1.);
  float F=.045+.955*pow(1.-nv,5.);
  vec3 rf=reflect(-Vv,nc);
  col+=env(rf)*F*1.25;
  vec2 sq=vec2(dot(n,ex), dot(n,ey));
  vec2 h=sq-vec2(-.235,.215);
  float hr=length(h*vec2(1.,1.06));
  float ring=exp(-pow((hr-.074)/.012,2.))*(1.+.7*clamp(-h.x/.08,-1.,1.));
  float disk=exp(-pow((h.y+h.x*.12)/.009,2.))*exp(-pow(h.x/.15,4.))*smoothstep(.05,.075,hr);
  col*=mix(1.,.12,smoothstep(.074,.060,hr)*step(0.,cg));
  col+=vec3(3.2,1.45,.42)*(ring+disk*.8+exp(-pow(hr/.17,2.))*.07)*step(0.,cg);
  vec2 h2=sq-vec2(.20,-.17);
  col+=vec3(.55,.75,1.2)*exp(-dot(h2,h2)/.00045)*step(0.,cg);
  col=fallTint(col,vSpag);
  O=vec4(col,1.);
}`;

const LID_FS = `
${COMMON}
${LIGHT}
${CELLS}
uniform vec3 uBase, uC;
uniform float uRad;
in vec3 vW, vW0, vL; in float vSpag;
layout(location=0) out vec4 O;
void main(){
  vec3 n=normalize(vL);
  vec3 f=normalize(uBase);
  vec3 ex=normalize(cross(vec3(0.,1.,0.), f)), ey=cross(f,ex);
  float u=dot(n,ex), v=dot(n,ey), w=dot(n,f);
  if(w<-.25) discard;
  float b=uBlink;
  float wr=(vn(vec2(u*9.,1.))-.5)*.035;
  float top=mix(.50,-.235,b)-.52*u*u*(1.-b*.75)+wr+.06*u;
  float bot=mix(-.50,-.245,b)+.42*u*u*(1.-b*.75)-wr*.6;
  bool isTop=v>top, isBot=v<bot;
  if(!isTop && !isBot) discard;
  float edge=isTop ? v-top : bot-v;
  vec3 Vv=normalize(uCam-vW);
  float id; vec3 toC;
  // leathery skin gathered in folds that follow the opening
  float wob=vn(vec2(u*6.,v*6.))*.05+vn(vec2(u*17.,v*17.))*.018;
  float fold=sin((edge+u*u*.22+wob)*46.);
  vec4 c=cells(vec3(n.x*3.2,n.y*5.5,n.z*3.2)+3.+(vn3(n*7.)-.5)*.5, id, toC);
  vec3 alb=mix(vec3(.15,.082,.026), vec3(.34,.20,.058), id*.45+vn3(n*5.)*.65)*(.80+.40*vn3(n*31.));
  alb=mix(vec3(.40,.29,.13), alb, mix(1., smoothstep(.012,.06,c.w), smoothstep(.9,.4,w)*.8));
  alb*=.80+.20*smoothstep(-.6,.5,fold);
  alb=mix(vec3(.020,.012,.008), alb, smoothstep(.0,.075,edge));
  alb=mix(alb, vec3(.36,.27,.135), exp(-pow((edge-.085)/.022,2.))*.55);
  // a shut lid lies much flatter than the ball under it
  vec3 N=normalize(mix(n, f, .52*b));
  N=normalize(mix(N, plateNormal(N, c, toC, .22, .05, .08), .5));
  float sgn=isTop?1.:-1.;
  float dfold=cos((edge+u*u*.22+wob)*46.);
  N=normalize(N+ey*sgn*dfold*.55*smoothstep(.62,.08,edge)-ey*sgn*smoothstep(.07,0.,edge)*1.1);
  float rimd=smoothstep(.0,.78,w);
  float ao=(.55+.45*smoothstep(0.,.14,edge))*mix(.25+.75*rimd, .80+.20*rimd, b);
  alb*=mix(.45+.55*smoothstep(.05,.75,w), .90+.10*rimd, b);
  vec3 col=litSkin(alb, N, Vv, vW0, ao, .4, .6);
  col=fallTint(col,vSpag);
  O=vec4(col,1.);
}`;

// ---------------------------------------------------------------- shapes
function skinned(pos, idx, rest, skin, normals) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  if (normals) g.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  else g.computeVertexNormals();
  g.setAttribute('aRest', new THREE.BufferAttribute(rest, 3));
  g.setAttribute('aSkin', new THREE.BufferAttribute(skin, 4));
  return g;
}

// a sheet of nu x nv points from fn(u, v) -> [x,y,z, rx,ry,rz, cell, ao, s]
function sheet(nu, nv, fn, kind, flip, closeU = false, closeV = false) {
  const n = (nu + 1) * (nv + 1);
  const pos = new Float32Array(n * 3), rest = new Float32Array(n * 3), skin = new Float32Array(n * 4);
  const idx = new Uint32Array(nu * nv * 6);
  let k = 0;
  for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++, k++) {
    const q = fn(i / nu, j / nv);
    pos.set(q.slice(0, 3), k * 3); rest.set(q.slice(3, 6), k * 3);
    skin.set([q[6], q[7], q[8], kind], k * 4);
  }
  let w = 0;
  for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) {
    const a = j * (nu + 1) + i, b = a + 1, c = a + nu + 1, d = c + 1;
    idx.set(flip ? [a, b, c, b, d, c] : [a, c, b, b, c, d], w); w += 6;
  }
  const g = skinned(pos, idx, rest, skin);
  // weld the normals where the sheet meets itself
  const nm = g.attributes.normal.array;
  const weld = (a, b) => { for (let c = 0; c < 3; c++) { const s = nm[a * 3 + c] + nm[b * 3 + c]; nm[a * 3 + c] = s; nm[b * 3 + c] = s; } for (const q of [a, b]) { const l = Math.hypot(nm[q * 3], nm[q * 3 + 1], nm[q * 3 + 2]) || 1; nm[q * 3] /= l; nm[q * 3 + 1] /= l; nm[q * 3 + 2] /= l; } };
  if (closeU) for (let j = 0; j <= nv; j++) weld(j * (nu + 1), j * (nu + 1) + nu);
  if (closeV) for (let i = 0; i <= nu; i++) weld(i, nv * (nu + 1) + i);
  return g;
}

const domeAt = r => r < 1 ? 950 * (1 - r * r) * (1 + .35 * r * r) : -2.7 * 950 * (r - 1);
// the profile of the rim, outwards and under: (fraction of the shell's radius, height)
const RIM = [[.9855, domeAt(.9855) - 12], [.9945, domeAt(.9945) - 8], [1.004, -14], [1.017, -34], [1.0285, -100], [1.022, -198], [.995, -312], [.947, -418], [.902, -478]];
const catmull = (P, u) => {
  const n = P.length - 1, s = Math.min(n - 1e-6, u * n), i = Math.floor(s), f = s - i;
  const p0 = P[Math.max(0, i - 1)], p1 = P[i], p2 = P[i + 1], p3 = P[Math.min(n, i + 2)];
  return p1.map((_, c) => .5 * (2 * p1[c] + (-p0[c] + p2[c]) * f + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * f * f + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * f * f * f));
};
const SCUTES = 58;

function rimGeometry() {
  return sheet(1800, 40, (u, v) => {
    const th = u * Math.PI * 2;
    let [r, y] = catmull(RIM, v);
    const f = (u * SCUTES) % 1;
    const belly = Math.sin(Math.min(1, Math.max(0, (v - .08) / .8)) * Math.PI);
    const scallop = Math.pow(Math.abs(Math.sin(f * Math.PI)), .3);
    // the hind edge is toothed
    const hind = smooth(.1, .9, Math.sin(th));
    r += .010 * (scallop - .75) * belly + hind * .020 * Math.pow(f, 3) * belly;
    y += (scallop - .8) * 26 * belly;
    return [Math.cos(th) * 3000 * r, y, Math.sin(th) * 4200 * r, u * SCUTES, v, y * .004, 300, 1, 0];
  }, 2, false, true, false);
}

function plastronGeometry() {
  return sheet(360, 80, (u, v) => {
    const th = u * Math.PI * 2, r = .905 * v;
    const k = Math.sqrt(Math.max(0, 1 - (r / .905) ** 2));
    const y = -474 - 640 * Math.pow(k, .8);
    const x = Math.cos(th) * 3000 * r, z = Math.sin(th) * 4200 * r;
    return [x, y, z, x, y, z, 700, .75, 0];
  }, 3, true, true, false);
}

// a flipper reaching along +x from its shoulder; the leading edge looks to -z
function flipperGeometry(L, C, sweep, thick, mirror) {
  const chord = s => C * (s < .26 ? .66 + .34 * Math.sin(s / .26 * Math.PI / 2) : Math.pow(Math.max(0, 1 - Math.pow((s - .26) / .74, 1.9)), .72) * .97 + .03);
  return sheet(96, 150, (u, v) => {
    const s = v, a = u * Math.PI * 2;
    const x = L * s, zc = L * sweep * Math.pow(s, 1.75), yc = -L * .055 * s * s;
    const c = chord(s) * (s > .992 ? (1 - s) / .008 : 1);
    const cu = .5 * (1 - Math.cos(a));           // 0 leading edge, 1 trailing
    const side = Math.sin(a) >= 0 ? 1 : -.62;
    const th = (thick * Math.pow(1 - s, .8) + 34) * (s > .98 ? Math.max(0, (1 - s) / .02) : 1);
    const prof = 2.55 * Math.sqrt(cu) * (1 - cu) * (1 - .25 * cu) + (cu > .995 ? 0 : .012);
    const knuckle = 1 + .10 * Math.sin(s * 17 + 1) * (1 - cu) * (1 - cu);
    const scallop = cu > .6 ? 1 + .018 * Math.abs(Math.sin(s * 40)) * (cu - .6) / .4 : 1;
    let z = zc + (cu - .40) * c * scallop;
    const y = yc + side * prof * th * knuckle;
    const m = mirror ? -1 : 1;
    // plates are largest along the leading edge
    const cell = 285 - 150 * cu - 70 * s;
    return [x * m, y, z, x + (mirror ? 9100 : 5200), y, z, cell, .9, s];
  }, 1, !mirror, true, false);
}

function tailGeometry() {
  return sheet(64, 48, (u, v) => {
    const a = u * Math.PI * 2;
    const r = 430 * Math.pow(1 - v, .9) + 12;
    const z = 3720 + 1350 * v, y = -640 - 190 * Math.sin(v * 1.6) + 60 * v;
    const x = Math.cos(a) * r, yy = y + Math.sin(a) * r * .62;
    return [x, yy, z, x + 13000, yy, z, 120, .8, 0];
  }, 1, true, true, false);
}

export async function make(ctx) {
  const info = await (await fetch('./assets/turtle.json')).json();
  const buf = await loadRaw('./assets/turtle.bin');
  const nv = info.nv, nf = info.nf;
  const data = new Float32Array(buf, 0, nv * 8);
  const index = new Uint32Array(buf, nv * 32, nf * 3);
  const pos = new Float32Array(nv * 3), nrm = new Float32Array(nv * 3), skin = new Float32Array(nv * 4);
  for (let i = 0; i < nv; i++) {
    pos.set(data.subarray(i * 8, i * 8 + 3), i * 3);
    nrm.set(data.subarray(i * 8 + 3, i * 8 + 6), i * 3);
    const ao = data[i * 8 + 6], hw = data[i * 8 + 7];
    skin.set([92 + 66 * Math.round(hw), ao, hw, 0], i * 4);
  }
  // cells on the head and on the neck are two sizes; the shader blends them by choosing one per vertex region
  for (let i = 0; i < nv; i++) skin[i * 4] = 128;

  const group = new THREE.Group();
  const headYaw = { value: 0 }, headLift = { value: 0 };
  const material = bend => mat(VS, FS, U({ uBend: bend, uHeadYaw: headYaw, uHeadLift: headLift }), { side: THREE.DoubleSide });
  const still = material({ value: 0 });
  const add = (geo, m) => { const o = new THREE.Mesh(geo, m); o.frustumCulled = false; group.add(o); return o; };

  add(skinned(pos, index, pos, skin, nrm), still);
  add(rimGeometry(), still);
  add(plastronGeometry(), still);
  add(tailGeometry(), still);

  const flippers = [];
  for (const side of [1, -1]) {
    for (const front of [true, false]) {
      const geo = front ? flipperGeometry(4700, 1900, .46, 340, side < 0) : flipperGeometry(2300, 1450, .16, 230, side < 0);
      const bend = { value: 0 };
      const mesh = add(geo, material(bend));
      mesh.position.set(side * (front ? 2150 : 1550), front ? -640 : -660, front ? -2380 : 2950);
      mesh.rotation.order = 'YZX';
      flippers.push({ mesh, bend, side, front });
    }
  }

  // eyes
  const E = new THREE.Vector3().fromArray(info.eye), R = info.eyeR;
  const eyes = [];
  const ball = new THREE.SphereGeometry(R, 160, 120), lid = new THREE.SphereGeometry(R * 1.075, 128, 96);
  for (const side of [1, -1]) {
    const c = new THREE.Vector3(E.x * side, E.y, E.z);
    const base = new THREE.Vector3(side, 0, -.16).normalize();
    const gaze = { value: base.clone() };
    const a = add(ball, mat(EYE_VS, EYE_FS, U({ uGaze: gaze, uC: { value: c }, uRad: { value: R } })));
    const b = add(lid, mat(EYE_VS, LID_FS, U({ uBase: { value: base }, uC: { value: c }, uRad: { value: R } }), { side: THREE.DoubleSide }));
    a.position.copy(c); b.position.copy(c);
    a.scale.x = .8; b.scale.x = .8;
    const baseU = b.material.uniforms.uBase.value;
    eyes.push({ c: c.clone(), c0: c.clone(), base: base.clone(), base0: base.clone(), baseU, gaze, side, a, b });
  }

  const tmp = new THREE.Vector3(), tmpQ = new THREE.Quaternion(), UPV = new THREE.Vector3(0, 1, 0), PIVOT = new THREE.Vector3(0, 0, -5100);
  return {
    solid: group,
    update(t, s, camera) {
      const phi = 2 * Math.PI * (t - STROKE_T0) / STROKE_PERIOD;
      for (const f of flippers) {
        const m = f.mesh;
        if (f.front) {
          const flap = -.07 + .30 * Math.sin(phi), yaw = -.06 - .17 * Math.cos(phi), feather = .22 * Math.cos(phi);
          m.rotation.set(feather, yaw * f.side, flap * f.side);
          f.bend.value = -380 * Math.sin(phi + 1.15) + 120;
        } else {
          const p2 = phi - 1.7;
          m.rotation.set(.10 * Math.cos(p2), (-.95 + .12 * Math.sin(p2)) * f.side, (-.05 + .10 * Math.sin(p2)) * f.side);
          f.bend.value = -120 * Math.sin(p2 + 1.0);
        }
        m.updateMatrixWorld(true);
      }
      // at the start she is looking back over her shoulder; then she turns to face what is coming
      // (held in three-quarter profile through the middle lands, so that it reads as a head)
      const yaw = (-1.95 + .78 * smooth(2.6, 10, t)) * (1 - smooth(18.5, 25.5, t)), lift = 820 * (1 - smooth(5.0, 19.0, t));
      headYaw.value = yaw; headLift.value = lift;
      for (const e of eyes) {
        tmpQ.setFromAxisAngle(UPV, yaw);
        e.c.copy(e.c0).sub(PIVOT).applyQuaternion(tmpQ).add(PIVOT); e.c.y += lift;
        e.base.copy(e.base0).applyQuaternion(tmpQ);
        e.baseU.copy(e.base);
        // the ball draws back into its socket as the lids come over it
        const shut = clamp(s.blink);
        for (const m of [e.a, e.b]) { m.position.copy(e.c).addScaledVector(e.base, -R * .10 * shut); m.scale.x = .8 - .24 * shut; m.quaternion.copy(tmpQ); m.updateMatrixWorld(true); }
        // she finds the visitor, and follows
        const find = smooth(28.7, 29.7, t) * (1 - smooth(33.5, 36, t));
        tmp.copy(camera.position).sub(e.c).normalize();
        const ang = tmp.angleTo(e.base), lim = .46;
        if (ang > lim) tmp.copy(e.base).lerp(tmp, clamp(lim / ang)).normalize();
        e.gaze.value.copy(e.base).lerp(tmp, find).normalize();
        // small darts of a living eye
        e.gaze.value.y += .012 * Math.sin(t * 2.3) * Math.sin(t * 7.1);
        e.gaze.value.normalize();
      }
    },
  };
}

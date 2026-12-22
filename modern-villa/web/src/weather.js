// 天气系统：晴 / 多云 / 阴 / 雨 / 雷雨 / 雪 / 雾，可以手动选，也可以自动变天。
//
// 组成
//   天空    在 Sky 着色器上叠云层和雾，环境贴图用同一套天空，室内外光线一起变
//   降水    相机周围一个循环的盒子里放雨丝或雪花，落点溅水花
//   遮挡    开场从正上方拍一张高度图，雨雪落到屋顶就停，屋里和檐下是干的
//   表面    给所有标准材质补一段着色器：淋湿变深变亮、积水、雨点涟漪、积雪、玻璃水珠
//   声音    WebAudio 现场合成的雨声、风声、雷声，进屋会变闷
//
// 用法
//   const W = createWeather({ renderer, scene, camera, sky, envSky });
//   W.attach(root)              新加进场景的模型都要过一遍
//   W.bakeHeight(hideList)      模型都进场景以后调用一次；以后加了会挡雨的东西再调用
//   W.set('rain')               切换天气，{ instant: true } 立即到位
//   W.update(dt, ctx)           每帧一次，返回光照系数
import * as THREE from 'three';
import { fbm } from './materials.js';

export const WEATHERS = [
  { id: 'clear', name: '晴' }, { id: 'cloudy', name: '多云' }, { id: 'overcast', name: '阴' },
  { id: 'rain', name: '雨' }, { id: 'storm', name: '雷雨' }, { id: 'snow', name: '雪' }, { id: 'fog', name: '雾' },
];

// cover 云量，gray 云底灰度（1 亮 0 暗），sun 直射光，env 环境光，fog 雾浓度（1/米），
// expo 曝光，rain/snow 降水量，wet/white 淋湿和积雪的目标值，wind 风速（米/秒），bolt 每分钟闪电次数
const PRESET = {
  clear:    { cover: 0.16, gray: 1.00, sun: 1.00, env: 1.00, fog: 0.00028, expo: 0.62, rain: 0,    snow: 0,   wet: 0,    white: 0, wind: 1.0, bolt: 0 },
  cloudy:   { cover: 0.68, gray: 0.90, sun: 0.80, env: 1.00, fog: 0.00045, expo: 0.64, rain: 0,    snow: 0,   wet: 0,    white: 0, wind: 2.0, bolt: 0 },
  overcast: { cover: 1.00, gray: 0.72, sun: 0.05, env: 1.30, fog: 0.0011,  expo: 0.74, rain: 0,    snow: 0,   wet: 0,    white: 0, wind: 2.5, bolt: 0 },
  rain:     { cover: 1.00, gray: 0.52, sun: 0.00, env: 1.60, fog: 0.0036,  expo: 0.90, rain: 0.62, snow: 0,   wet: 0.85, white: 0, wind: 1.6, bolt: 0 },
  storm:    { cover: 1.00, gray: 0.26, sun: 0.00, env: 1.75, fog: 0.0062,  expo: 0.94, rain: 1.0,  snow: 0,   wet: 1,    white: 0, wind: 4.2, bolt: 7 },
  snow:     { cover: 1.00, gray: 0.80, sun: 0.03, env: 1.65, fog: 0.0060,  expo: 0.78, rain: 0,    snow: 1.0, wet: 0.25, white: 1, wind: 0.8, bolt: 0 },
  fog:      { cover: 1.00, gray: 0.86, sun: 0.06, env: 1.20, fog: 0.0430,  expo: 0.70, rain: 0,    snow: 0,   wet: 0.30, white: 0, wind: 0.4, bolt: 0 },
};
// 自动变天：当前天气后面可能接什么
const NEXT = {
  clear: ['cloudy', 'cloudy', 'fog'], cloudy: ['overcast', 'overcast', 'clear'], overcast: ['rain', 'rain', 'snow', 'cloudy'],
  rain: ['storm', 'overcast', 'cloudy'], storm: ['rain'], snow: ['overcast', 'cloudy'], fog: ['clear', 'cloudy'],
};
const AUTO_HOLD = 45;                 // 自动变天时每种天气停留的秒数
const BLEND = 5;                      // 切换天气的过渡时间（秒）
const FADE = { wetIn: 9, wetOut: 28, whiteIn: 22, whiteOut: 14 };   // 淋湿、变干、积雪、化雪的时间（秒）
const HM = { size: 2048, half: 40, top: 60, depth: 90 };            // 高度图：边长像素、半宽（米）、相机高度、拍摄深度
const RAIN_MAX = 15000, SNOW_MAX = 14000, SPLASH_MAX = 2600;

const lerp = THREE.MathUtils.lerp;
const store = {
  get(k) { try { return localStorage.getItem('villa-weather-' + k); } catch (_) { return null; } },
  set(k, v) { try { localStorage.setItem('villa-weather-' + k, v); } catch (_) { /* 沙盒页面里没有存储 */ } },
};

// ---------------------------------------------------------------------------
// 着色器片段
// ---------------------------------------------------------------------------
const SKY_HEAD = /* glsl */`
uniform sampler2D wxNoise; uniform vec3 wxSunCol, wxCloudLit, wxCloudDark, wxFogCol; uniform vec4 wxSky; uniform vec2 wxDrift;
float wxCloud(vec2 p) {
  float a = texture2D(wxNoise, p).r, b = texture2D(wxNoise, p * 2.7 + vec2(.31, .77) + wxDrift * .6).r;
  float c = texture2D(wxNoise, p * 7.9 + vec2(.67, .13) - wxDrift * .8).r;
  return a * .62 + b * .27 + c * .11;
}
void main() {`;
// wxSky = (云量, 雾浓度, 闪电亮度, 阴天程度)
const SKY_TAIL = /* glsl */`
  float wy = max(direction.y, 0.0);
  float cov = wxSky.x;
  if (cov > 0.001) {
    vec2 cp = direction.xz / (wy + 0.14) * 0.20 + wxDrift;
    float dn = wxCloud(cp);
    float lo = mix(0.72, 0.34, cov);
    float a = smoothstep(lo, lo + 0.13, dn);
    a = max(a, wxSky.w);
    // 朝太阳方向再采一次，云靠近太阳的一侧亮、背光侧暗
    vec2 toSun = normalize(vSunDirection.xz - direction.xz * .4 + 1e-4) * 0.03;
    float self = clamp((wxCloud(cp + toSun) - lo) * 2.6 + (dn - lo) * 1.6, 0.0, 1.0);
    vec3 fair = mix(wxCloudLit, wxCloudDark, self * .75) + wxSunCol * pow(max(cosTheta, 0.0), 12.0) * (1.0 - self) * .5;
    // 阴天：天顶比地平线亮，云底有缓慢的明暗起伏
    vec3 dull = wxCloudDark * (0.62 + 0.55 * wy) * (0.72 + 0.62 * dn);
    vec3 cc = mix(fair, dull, wxSky.w);
    a *= mix(smoothstep(0.015, 0.16, direction.y), 1.0, wxSky.w);
    retColor = mix(retColor, cc, a);
  }
  retColor = mix(retColor, wxFogCol, 1.0 - exp(-wxSky.y * 90.0 / (wy + 0.06)));
  retColor += vec3(.62, .72, 1.0) * wxSky.z * (0.35 + 0.65 * wxCloud(direction.xz / (wy + .15) * .1 + wxDrift));
  gl_FragColor = vec4( retColor, 1.0 );`;

const HM_FN = /* glsl */`
uniform sampler2D wxH; uniform vec3 wxHB;          // 高度图；中心 x、z、半宽
vec2 wxHuv(vec2 xz) { return vec2(xz.x - wxHB.x, wxHB.y - xz.y) / (2.0 * wxHB.z) + 0.5; }
float wxHeight(vec2 xz) {                          // 这一点正上方最高的东西有多高；图外当作露天
  vec2 u = wxHuv(xz);
  if (u.x < 0.0 || u.y < 0.0 || u.x > 1.0 || u.y > 1.0) return -900.0;
  return textureLod(wxH, u, 0.0).r;
}`;

const SURF_HEAD = /* glsl */`
varying vec3 vWx;
uniform sampler2D wxNoise; uniform vec4 wxS;       // 湿、雪、雨量、时间
uniform vec4 wxK;                                  // 本材质：能积水、能积雪、是植物、蓬松表面（不会湿得发亮）
uniform vec3 wxDropLit, wxDropDark;
${HM_FN}
float wxHash(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec3 wxHash3(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yxz + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
// 露天程度 0..1：在表面外侧取几个点，看头顶有没有遮挡
float wxOpen(vec3 p, vec3 n) {
  vec2 c = p.xz + n.xz * .45;
  float r = .05 + .22 * wxHash(floor(p.xz * 90.0)), y = p.y + .12, s = 0.0;
  s += step(wxHeight(c), y) * 2.0;
  s += step(wxHeight(c + vec2(r, r * .4)), y) + step(wxHeight(c + vec2(-r, r * .6)), y);
  s += step(wxHeight(c + vec2(r * .3, -r)), y) + step(wxHeight(c + vec2(-r * .5, -r * .8)), y);
  return s / 6.0;
}
// 雨点涟漪：每个格子里循环扩散一圈，返回法线的水平偏移
vec2 wxRipple(vec2 p, float t, float amt) {
  vec2 sum = vec2(0.0);
  for (int k = 0; k < 3; k++) {
    float s = 5.0 + float(k) * 2.3;
    vec2 q = p * s + float(k) * 17.3, id = floor(q), f = fract(q) - .5;
    vec3 h = wxHash3(id + float(k) * 31.0);
    float tt = t * (1.1 + h.z * .5) + h.x * 7.0, ph = fract(tt);
    vec3 h2 = wxHash3(id + floor(tt) * 3.7);
    if (h2.z > amt) continue;
    vec2 d = f - (h2.xy - .5) * .5;
    float l = length(d), w = (l - ph * .42) * 26.0;
    sum += d / max(l, 1e-3) * sin(clamp(w, -3.14, 3.14)) * (1.0 - ph) * (1.0 - ph) * smoothstep(.5, .35, l);
  }
  return sum;
}`;

// 普通表面：淋湿、积水、涟漪、积雪
const SURF_BODY = /* glsl */`
#include <normal_fragment_maps>
if (wxS.x + wxS.y > 0.004) {
  vec3 wN = inverseTransformDirection(normal, viewMatrix), gN = inverseTransformDirection(nonPerturbedNormal, viewMatrix);
  float op = wxOpen(vWx, gN);
  if (op > 0.01) {
    float up = clamp(gN.y, 0.0, 1.0), dist = length(vWx - cameraPosition);
    vec4 nz = texture2D(wxNoise, vWx.xz * .21), nf = texture2D(wxNoise, vWx.xz * 1.3 + vWx.y * .37);
    // 立面靠水痕：竖向拉长的噪声
    float side = abs(gN.x) > abs(gN.z) ? vWx.z : vWx.x;
    float streak = smoothstep(.30, .62, texture2D(wxNoise, vec2(side * .55, vWx.y * .05)).r + wxS.x * .22);
    float wet = wxS.x * op * mix(streak * .7, 1.0, smoothstep(.2, .7, up)) * step(-.3, gN.y);
    float porous = clamp((roughnessFactor - .2) / .5, 0.0, 1.0) * (1.0 - metalnessFactor);
    diffuseColor.rgb *= mix(vec3(1.0), vec3(.46, .47, .49), wet * porous);
    roughnessFactor = mix(roughnessFactor, mix(.30, .16, up), wet * .85 * (1.0 - .6 * wxK.z) * (1.0 - .7 * wxK.w));
    float pud = wxK.x * smoothstep(.93, .99, up) * op * smoothstep(.45, .95, wxS.x) * smoothstep(.50, .57, nz.r + (wxS.x - 1.0) * .1);
    if (wxK.x > 0.0 && up > .9) {
      diffuseColor.rgb *= 1.0 - .38 * pud;
      roughnessFactor = mix(roughnessFactor, .035, pud);
      wN = normalize(mix(wN, gN, pud));
      if (wxS.z > .01 && dist < 16.0) {
        vec2 rp = wxRipple(vWx.xz, wxS.w, wxS.z) * mix(.10, .24, pud) * (1.0 - smoothstep(8.0, 16.0, dist)) * op * wet;
        wN = normalize(wN + vec3(rp.x, 0.0, rp.y));
      }
    }
    if (wxS.y > .004 && wxK.y > 0.0) {
      float grow = wxS.y * 1.25 * wxK.y;
      float face = mix(up, clamp(abs(wN.y) * .8 + .2, 0.0, 1.0), wxK.z);
      // 墙根和路缘的矮边也被雪埋住
      float foot = (1.0 - smoothstep(.02, .10 + .10 * nf.r, vWx.y - wxHeight(vWx.xz + gN.xz * .12))) * step(.0, gN.y + .1);
      face = max(face, foot * smoothstep(.3, .9, wxS.y));
      float sn = smoothstep(.0, .22, grow * smoothstep(.25, .8, face) - (nf.r * .45 + nz.r * .35) * (1.35 - grow * .55)) * op;
      vec3 bump = vec3(nf.g - .5, 0.0, texture2D(wxNoise, vWx.zx * 1.1).g - .5);
      wN = normalize(mix(wN, normalize(gN + vec3(0.0, .6, 0.0) * wxK.z + bump * .35), sn));
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.86, .89, .94) * (.94 + .08 * nf.r), sn);
      roughnessFactor = mix(roughnessFactor, .82, sn);
      metalnessFactor *= 1.0 - sn;
    }
    normal = normalize((viewMatrix * vec4(wN, 0.0)).xyz);
  }
}`;

const WATER_BODY = /* glsl */`
#include <normal_fragment_maps>
if (wxS.z > .01) {
  float dist = length(vWx - cameraPosition);
  vec3 wN = inverseTransformDirection(normal, viewMatrix);
  if (wN.y > .5) {
    vec2 rp = wxRipple(vWx.xz, wxS.w, min(1.0, wxS.z * 1.4)) + .5 * wxRipple(vWx.zx * .63 + 9.1, wxS.w * .8, wxS.z);
    vec4 a = texture2D(wxNoise, vWx.xz * .35 + wxS.w * .021), b = texture2D(wxNoise, vWx.zx * .51 - wxS.w * .017);
    wN = normalize(wN + vec3(rp.x, 0.0, rp.y) * .26 * (1.0 - smoothstep(12.0, 30.0, dist)) + vec3(a.g - .5, 0.0, b.g - .5) * .22 * wxS.z);
    normal = normalize((viewMatrix * vec4(wN, 0.0)).xyz);
    roughnessFactor = mix(roughnessFactor, .16, wxS.z * smoothstep(8.0, 40.0, dist));
  }
}`;

// 玻璃水珠：静止的小水珠 + 往下滑的大水珠和它拖出的水痕。返回 (法线偏移 xy, 遮罩)
const GLASS_FN = /* glsl */`
vec3 wxBead(vec2 d, float r) { float l = length(d); return vec3(d / max(r, 1e-4), 1.0) * smoothstep(r, r * .82, l); }
vec3 wxDrops(vec2 uv, float t, float amt, float fw) {
  vec3 o = vec3(0.0);
  float fineA = 1.0 - smoothstep(.0016, .0055, fw), bigA = 1.0 - smoothstep(.005, .016, fw);
  if (fineA > 0.0) {
    vec2 q = uv / .017, id = floor(q); vec3 h = wxHash3(id);
    float life = fract(t * .045 + h.z);
    if (h.x < amt * .85) {
      vec3 b = wxBead(fract(q) - .5 - (h.yz - .5) * .5, (.10 + .24 * h.y) * smoothstep(0.0, .08, life) * smoothstep(1.0, .8, life));
      if (b.z > o.z) o = b * vec3(1.0, 1.0, fineA);
    }
  }
  for (int k = 0; k < 2; k++) {
    vec2 cell = k == 0 ? vec2(.075, .52) : vec2(.052, .36);
    vec2 q = (uv + float(k) * 3.7) / cell; float col = floor(q.x), hc = wxHash(vec2(col, 7.0 + float(k)));
    float sp = t * (.10 + .10 * hc);
    q.y += sp + hc * 9.0;
    vec2 id = vec2(col, floor(q.y)); vec3 h = wxHash3(id + float(k) * 13.0);
    if (h.x > amt * .8) continue;
    vec2 f = fract(q);
    // 走走停停
    float tt = fract(t * (.13 + .1 * h.y) + h.z), y = .82 - .62 * (smoothstep(.0, .55, tt) - smoothstep(.75, 1.0, tt));
    float wob = sin(uv.y * 21.0 + h.z * 6.3) * .06 + sin(uv.y * 47.0) * .025;
    float x0 = .5 + (h.y - .5) * .45 + wob;
    vec2 d = vec2(f.x - x0, f.y - y) * cell;
    float r = .0060 + .0045 * h.z;
    vec3 b = wxBead(d * vec2(1.0, d.y > 0.0 ? .72 : 1.0), r);
    if (b.z > .01) o = vec3(b.xy, bigA * b.z);
    else if (d.y > 0.0) {                                   // 身后的水痕，里面留着小水珠
      float tr = smoothstep(r * .75, r * .35, abs(d.x)) * smoothstep(.95, .3, f.y) ;
      vec2 g = vec2(d.x, (fract(uv.y / .016) - .5) * .016);
      vec3 s = wxBead(g, r * .42 * (1.0 - .6 * f.y));
      if (s.z * bigA > o.z) o = vec3(s.xy, bigA * s.z);
      else if (tr * .16 * bigA > o.z) o = vec3(d.x / r * .6, 0.0, tr * .16 * bigA);
    }
  }
  return o;
}`;
const GLASS_BODY = /* glsl */`
#include <opaque_fragment>
if (wxS.x > .02) {
  vec3 gN = inverseTransformDirection(nonPerturbedNormal, viewMatrix);
  if (abs(gN.y) < .5) {
    vec2 side = normalize(gN.xz + 1e-5);
    // 任意一侧露天就算淋得到；檐口下的玻璃靠风把雨吹进来，所以往外多看一段，离檐口越远越少
    float e = 0.0;
    for (int k = 0; k < 5; k++) {
      float r = .5 + float(k) * .85, w = 1.0 - float(k) * .13;
      e = max(e, w * step(wxHeight(vWx.xz + side * r), vWx.y));
      e = max(e, w * step(wxHeight(vWx.xz - side * r), vWx.y));
    }
    if (e > 0.0) {
      vec2 uv = vec2(abs(gN.x) > abs(gN.z) ? vWx.z : vWx.x, vWx.y);
      float fw = length(fwidth(uv));
      vec3 d = wxDrops(uv, wxS.w, wxS.x * e, fw);
      // 水珠像小凸透镜，里面的景是倒着的：上半暗、下半亮，左上角一点高光
      float lens = smoothstep(-.75, .75, -d.y + d.x * .15);
      vec3 dc = mix(wxDropDark, wxDropLit, lens) + wxDropLit * 1.3 * smoothstep(.35, .0, length(d.xy - vec2(-.35, .45)));
      float film = .05 * wxS.x * e;
      gl_FragColor.rgb = mix(gl_FragColor.rgb, mix(wxDropLit, dc, step(.01, d.z)), max(d.z, film));
      gl_FragColor.a = max(gl_FragColor.a, d.z * .62);
      gl_FragColor.a = mix(gl_FragColor.a, 1.0, film);
    }
  }
}`;

const VERT_BODY = /* glsl */`
#include <project_vertex>
{ vec4 wp = vec4(transformed, 1.0);
#ifdef USE_INSTANCING
  wp = instanceMatrix * wp;
#endif
  vWx = (modelMatrix * wp).xyz; }`;

// 降水粒子公用：盒子里循环，屋顶以下剔除
const FALL_HEAD = /* glsl */`
attribute vec4 seed;
uniform vec3 uC, uB, uOff, uVel; uniform float uAmt, uPix, uT, uFogD; uniform vec2 uSize;
varying float vA; varying vec2 vP;
${HM_FN}
vec3 wrapBox(vec3 p) { vec3 lo = uC - uB * .5; return mod(p - lo, uB) + lo; }`;
const FALL_FRAG_TAIL = /* glsl */`
#include <tonemapping_fragment>
#include <colorspace_fragment>`;

// ---------------------------------------------------------------------------
export function createWeather({ renderer, scene, camera, sky, envSky, ao = null, onChange = null }) {
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // 噪声贴图：R 大块起伏，G 细颗粒
  const N = 512, nr = fbm(N, 77, 4, 6), ng = fbm(N, 91, 24, 4), nd = new Uint8Array(N * N * 4);
  let lo = 1, hi = 0;
  for (const v of nr) { if (v < lo) lo = v; if (v > hi) hi = v; }
  for (let i = 0; i < N * N; i++) {
    nd[i * 4] = ((nr[i] - lo) / (hi - lo)) * 255; nd[i * 4 + 1] = ng[i] * 255; nd[i * 4 + 3] = 255;
  }
  const noise = new THREE.DataTexture(nd, N, N);
  noise.wrapS = noise.wrapT = THREE.RepeatWrapping;
  noise.magFilter = THREE.LinearFilter; noise.minFilter = THREE.LinearMipmapLinearFilter;
  noise.generateMipmaps = true; noise.anisotropy = 4; noise.needsUpdate = true;

  const hmRT = new THREE.WebGLRenderTarget(HM.size, HM.size, {
    type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter,
  });

  // 所有着色器共用的参数
  const U = {
    wxNoise: { value: noise }, wxH: { value: hmRT.texture }, wxHB: { value: new THREE.Vector3(0, 0, HM.half) },
    wxS: { value: new THREE.Vector4() }, wxSky: { value: new THREE.Vector4() }, wxDrift: { value: new THREE.Vector2(0.13, 0.42) },
    wxSunCol: { value: new THREE.Color() }, wxCloudLit: { value: new THREE.Color() }, wxCloudDark: { value: new THREE.Color() },
    wxFogCol: { value: new THREE.Color() }, wxDropLit: { value: new THREE.Color() }, wxDropDark: { value: new THREE.Color() },
  };
  scene.fog = new THREE.FogExp2(0xffffff, 0.0003);

  // ---- 天空 ----
  for (const s of [sky, envSky]) {
    const m = s.material;
    Object.assign(m.uniforms, U);
    m.fragmentShader = m.fragmentShader.replace('void main() {', SKY_HEAD).replace('gl_FragColor = vec4( retColor, 1.0 );', SKY_TAIL);
    m.needsUpdate = true;
  }

  // ---- 表面 ----
  const PUDDLE = /^(asphalt|tile|stone|stonefloor|concrete|concrete_board|deck|coping|epoxy)$/;
  const PLANT = /^(leaf|hedge|lawn)$|叶/;
  const done = new WeakSet();
  function patch(m) {
    if (!m || done.has(m) || !m.isMeshStandardMaterial) return;
    done.add(m);
    const kind = m.name === 'glass' ? 'glass' : m.name === 'water' ? 'water' : 'solid';
    const plant = PLANT.test(m.name) ? (m.name === 'lawn' ? 0.25 : 1) : 0;
    const K = { value: new THREE.Vector4(PUDDLE.test(m.name) ? 1 : 0, plant === 1 ? 0.8 : 1, plant, /^(lawn|hedge|gravel)$/.test(m.name) ? 1 : 0) };
    const prev = m.onBeforeCompile, prevKey = m.customProgramCacheKey.bind(m);
    const key = prevKey();
    m.onBeforeCompile = function (sh, r) {
      prev.call(m, sh, r);
      Object.assign(sh.uniforms, U, { wxK: K });
      sh.vertexShader = 'varying vec3 vWx;\n' + sh.vertexShader.replace('#include <project_vertex>', VERT_BODY);
      let f = SURF_HEAD + (kind === 'glass' ? GLASS_FN : '') + '\n' + sh.fragmentShader;
      f = kind === 'glass' ? f.replace('#include <opaque_fragment>', GLASS_BODY)
        : f.replace('#include <normal_fragment_maps>', kind === 'water' ? WATER_BODY : SURF_BODY);
      sh.fragmentShader = f;
    };
    m.customProgramCacheKey = () => key + '|wx-' + kind;
    m.needsUpdate = true;
  }
  function attach(root) {
    root.traverse((o) => { if (o.isMesh) (Array.isArray(o.material) ? o.material : [o.material]).forEach(patch); });
  }

  // ---- 高度图 ----
  function bakeHeight(center, hide = []) {
    U.wxHB.value.set(center.x, center.z, HM.half);
    const cam = new THREE.OrthographicCamera(-HM.half, HM.half, HM.half, -HM.half, 0, HM.depth);
    cam.position.set(center.x, HM.top, center.z);
    cam.rotation.x = -Math.PI / 2;
    cam.updateMatrixWorld(true);
    const mat = new THREE.ShaderMaterial({
      side: THREE.DoubleSide, vertexShader: `varying float y; void main() { vec4 p = vec4(position, 1.0);
        #ifdef USE_INSTANCING
          p = instanceMatrix * p;
        #endif
        p = modelMatrix * p; y = p.y; gl_Position = projectionMatrix * viewMatrix * p; }`,
      fragmentShader: 'varying float y; void main() { gl_FragColor = vec4(y, 0.0, 0.0, 1.0); }',
    });
    const off = [sky, group, ...hide].filter((o) => o && o.visible);
    for (const o of off) o.visible = false;
    const old = { t: renderer.getRenderTarget(), c: renderer.getClearColor(new THREE.Color()), a: renderer.getClearAlpha(), s: renderer.shadowMap.autoUpdate, clip: renderer.clippingPlanes };
    renderer.shadowMap.autoUpdate = false; renderer.clippingPlanes = [];
    scene.overrideMaterial = mat;
    renderer.setRenderTarget(hmRT);
    renderer.setClearColor(0x000000, 1); renderer.clear();
    renderer.render(scene, cam);
    scene.overrideMaterial = null;
    renderer.setRenderTarget(old.t); renderer.setClearColor(old.c, old.a);
    renderer.shadowMap.autoUpdate = old.s; renderer.clippingPlanes = old.clip;
    for (const o of off) o.visible = true;
    mat.dispose();
  }

  // ---- 降水 ----
  const group = new THREE.Group();
  group.name = 'weather';
  scene.add(group);
  function fall(max, seedN, vertexShader, fragmentShader, extra = {}) {
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-0.5, 0, 0, 0.5, 0, 0, 0.5, 1, 0, -0.5, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    const s = new Float32Array(max * 4);
    let a = seedN;
    for (let i = 0; i < s.length; i++) { a = (Math.imul(a, 1664525) + 1013904223) >>> 0; s[i] = a / 4294967296; }
    g.setAttribute('seed', new THREE.InstancedBufferAttribute(s, 4));
    g.instanceCount = 0;
    const m = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide, vertexShader, fragmentShader,
      uniforms: {
        wxH: U.wxH, wxHB: U.wxHB, uC: { value: new THREE.Vector3() }, uB: { value: new THREE.Vector3(30, 18, 30) },
        uOff: { value: new THREE.Vector3() }, uVel: { value: new THREE.Vector3(0, -9, 0) }, uAmt: { value: 0 }, uPix: { value: 0.001 },
        uT: { value: 0 }, uFogD: { value: 0 }, uSize: { value: new THREE.Vector2() }, uCol: { value: new THREE.Color() }, ...extra,
      },
    });
    const mesh = new THREE.Mesh(g, m);
    mesh.frustumCulled = false; mesh.renderOrder = 3; mesh.visible = false;
    group.add(mesh);
    return mesh;
  }

  const rain = fall(RAIN_MAX, 1234, /* glsl */`${FALL_HEAD}
  void main() {
    vec3 p = wrapBox(seed.xyz * uB + uOff * (.85 + .3 * seed.w));
    float dist = length(p - cameraPosition), hd = length(p.xz - uC.xz) / (uB.x * .5);
    vP = vec2(position.x * 2.0, position.y);
    if (p.y < wxHeight(p.xz) || dist < .35) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vA = 0.0; return; }
    vec3 dir = normalize(uVel), side = normalize(cross(dir, p - cameraPosition));
    float px = uPix * dist, w = max(uSize.x, px * 1.1);
    vA = pow(min(1.0, uSize.x / (px * 1.1)), .55) * smoothstep(.35, 1.6, dist) * (1.0 - smoothstep(.7, 1.0, hd)) * exp(-uFogD * dist * 2.0);
    vec3 q = p - dir * position.y * uSize.y * (.7 + .6 * seed.w) + side * position.x * w;
    gl_Position = projectionMatrix * viewMatrix * vec4(q, 1.0);
  }`, /* glsl */`
  uniform vec3 uCol; varying float vA; varying vec2 vP;
  void main() {
    float a = vA * (1.0 - vP.x * vP.x * .7) * smoothstep(0.0, .12, vP.y) * smoothstep(1.0, .35, vP.y);
    gl_FragColor = vec4(uCol, a * .42);${FALL_FRAG_TAIL}
  }`);

  const snow = fall(SNOW_MAX, 987, /* glsl */`${FALL_HEAD}
  void main() {
    vec3 o = uOff * vec3(1.0, .7 + .6 * seed.w, 1.0);
    vec3 sway = vec3(sin(uT * (.7 + seed.w) + seed.x * 40.0), 0.0, cos(uT * (.6 + seed.y * .7) + seed.z * 40.0)) * .28;
    vec3 p = wrapBox(seed.xyz * uB + o + sway);
    float dist = length(p - cameraPosition), hd = length(p.xz - uC.xz) / (uB.x * .5);
    vP = vec2(position.x * 2.0, position.y * 2.0 - 1.0);
    if (p.y < wxHeight(p.xz) || dist < .3) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vA = 0.0; return; }
    float px = uPix * dist, s = uSize.x * (.5 + seed.y), w = max(s, px * 1.6);
    vA = min(1.0, pow(s / w, 1.2)) * smoothstep(.3, 1.4, dist) * (1.0 - smoothstep(.75, 1.0, hd));
    vec4 v = viewMatrix * vec4(p, 1.0); v.xy += vP * w * .5;
    gl_Position = projectionMatrix * v;
  }`, /* glsl */`
  uniform vec3 uCol; varying float vA; varying vec2 vP;
  void main() {
    gl_FragColor = vec4(uCol, vA * smoothstep(1.0, .25, length(vP)) * .92);${FALL_FRAG_TAIL}
  }`);

  // 溅起的水花：落点取高度图，屋顶、地面、台面都会溅
  const splash = fall(SPLASH_MAX, 555, /* glsl */`${FALL_HEAD}
  float hs(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
  void main() {
    float tt = uT * (2.2 + seed.w) + seed.z * 10.0, ph = fract(tt), n = floor(tt);
    vec2 r = vec2(hs(vec2(n, seed.x * 931.0)), hs(vec2(n + 3.0, seed.y * 877.0)));
    vec2 xz = uC.xz + (r - .5) * uB.xz;
    float y = wxHeight(xz), dist = length(vec3(xz.x, y, xz.y) - cameraPosition);
    vP = vec2(position.x * 2.0, position.y);
    if (y < -100.0 || dist > uB.x * .6) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vA = 0.0; return; }
    float s = uSize.x * (.5 + ph) * (.6 + .8 * seed.w);
    vA = (1.0 - ph) * (1.0 - smoothstep(uB.x * .3, uB.x * .55, dist)) * min(1.0, uSize.x * .5 / (uPix * dist));
    vec4 v = viewMatrix * vec4(xz.x, y + .004 + s * position.y * .9 * sin(ph * 3.14), xz.y, 1.0);
    v.x += position.x * s;
    gl_Position = projectionMatrix * v;
  }`, /* glsl */`
  uniform vec3 uCol; varying float vA; varying vec2 vP;
  void main() {
    // 往外抛的几颗小水点，加上落点的一团水雾
    float a = 0.0;
    for (int k = 0; k < 5; k++) {
      float x = (float(k) - 2.0) * .4, y = .35 + .5 * fract(float(k) * .618 + .2);
      a += smoothstep(.13, .03, length(vec2(vP.x - x, (vP.y - y) * 1.6)));
    }
    a += smoothstep(.55, .0, length(vec2(vP.x, vP.y * 3.0))) * .45;
    gl_FragColor = vec4(uCol, a * vA * .5);${FALL_FRAG_TAIL}
  }`);

  // ---- 闪电 ----
  const boltMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(9, 10.5, 14), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false, side: THREE.DoubleSide, vertexColors: true });
  const bolt = new THREE.Mesh(new THREE.BufferGeometry(), boltMat);
  bolt.visible = false; bolt.frustumCulled = false; bolt.renderOrder = -1;
  group.add(bolt);
  function makeBolt() {
    // 多数落在正看着的方向，免得总在背后打
    camera.getWorldDirection(fwd);
    const az = Math.random() < 0.65 ? Math.atan2(fwd.z, fwd.x) + (Math.random() - 0.5) * 1.1 : Math.random() * Math.PI * 2, R = 420, top = 260;
    const c = camera.position, bx = c.x + Math.cos(az) * R, bz = c.z + Math.sin(az) * R;
    const sx = -Math.sin(az), sz = Math.cos(az), pos = [], col = [];
    const ribbon = (pts, w) => {
      for (let i = 1; i < pts.length; i++) {
        const [a0, y0] = pts[i - 1], [a1, y1] = pts[i];
        for (const [ww, k] of [[w, 1], [w * 9, 0.045]]) {            // 亮芯 + 光晕，中线亮两边暗
          for (const s of [-1, 1]) {
            const P = (a, y, o) => pos.push(bx + sx * (a + o), y, bz + sz * (a + o));
            P(a0, y0, 0); P(a1, y1, 0); P(a1, y1, s * ww); P(a0, y0, 0); P(a1, y1, s * ww); P(a0, y0, s * ww);
            for (const v of [k, k, 0, k, 0, 0]) col.push(v, v, v);
          }
        }
      }
    };
    const path = (a, y, y1, spread) => {
      const pts = [[a, y]];
      while (y > y1) { y -= 5 + Math.random() * 9; a += (Math.random() - 0.5) * spread; pts.push([a, y]); }
      return pts;
    };
    const main = path(0, top, -5, 15);
    ribbon(main, 1.3);
    for (let k = 0; k < 5; k++) {
      const [a, y] = main[2 + Math.floor(Math.random() * (main.length - 8))], lean = (Math.random() - 0.5) * 9;
      ribbon(path(a, y, y - 30 - Math.random() * 60, 13).map(([q, v]) => [q + (y - v) * lean * 0.09, v]), 0.6);
    }
    bolt.geometry.dispose();
    bolt.geometry = new THREE.BufferGeometry();
    bolt.geometry.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    bolt.geometry.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  }
  let flashT = 9, flashNext = 4;
  const flashAt = (t) => (t > 0.9 ? 0 : Math.max(Math.exp(-t * 16), t > 0.13 ? 0.75 * Math.exp(-(t - 0.13) * 13) : 0, t > 0.34 ? 0.5 * Math.exp(-(t - 0.34) * 7) : 0));
  function strike() {
    flashT = 0; makeBolt();
    thunder(0.5 + Math.random() * 2.6);
  }

  // ---- 声音 ----
  let ac = null, snd = null, soundOn = store.get('sound') !== '0';
  function startAudio() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (ac || !AC) return;
    try { ac = new AC(); } catch (_) { return; }
    const len = ac.sampleRate * 4, buf = ac.createBuffer(2, len, ac.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const d = buf.getChannelData(ch);
      for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    }
    const loop = (rate) => { const s = ac.createBufferSource(); s.buffer = buf; s.loop = true; s.playbackRate.value = rate; s.start(); return s; };
    const filt = (type, f, q = 0.5) => { const b = ac.createBiquadFilter(); b.type = type; b.frequency.value = f; b.Q.value = q; return b; };
    const gain = (v = 0) => { const g = ac.createGain(); g.gain.value = v; return g; };
    const master = gain(0.8), room = filt('lowpass', 16000);
    room.connect(master); master.connect(ac.destination);
    const hiss = gain(), body = gain(), wind = gain(), boom = gain(1), wf = filt('bandpass', 320, 1.4);
    loop(1).connect(filt('highpass', 2200)).connect(hiss).connect(room);
    loop(0.7).connect(filt('bandpass', 700, 0.4)).connect(body).connect(room);
    loop(0.5).connect(wf).connect(wind).connect(room);
    boom.connect(room);
    snd = { buf, master, room, hiss, body, wind, wf, boom };
  }
  function thunder(delay) {
    if (!snd || !soundOn || ac.state !== 'running') return;
    const t = ac.currentTime + delay, near = 1 - delay / 4;
    const s = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain();
    s.buffer = snd.buf; s.loop = true; s.playbackRate.value = 0.35;
    f.type = 'lowpass'; f.frequency.setValueAtTime(300 + 1500 * near, t); f.frequency.exponentialRampToValueAtTime(70, t + 4);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.5 + 0.7 * near, t + 0.05);
    for (let k = 1; k < 7; k++) g.gain.linearRampToValueAtTime((0.25 + Math.random() * 0.7) * Math.exp(-k * 0.42), t + k * 0.55);
    g.gain.linearRampToValueAtTime(0, t + 5.2);
    s.connect(f).connect(g).connect(snd.boom);
    s.start(t); s.stop(t + 5.3);
  }
  function setSound(on) {
    soundOn = on; store.set('sound', on ? '1' : '0');
    if (on) startAudio();
    if (ac && on) ac.resume();
  }
  // 浏览器要求先有一次操作才能出声
  const wake = () => { if (soundOn && (cur.rain > 0 || P.rain > 0 || P.snow > 0 || P.bolt > 0 || id === 'fog')) { startAudio(); if (ac && ac.state === 'suspended') ac.resume(); } };
  addEventListener('pointerdown', wake); addEventListener('keydown', wake);
  document.addEventListener('visibilitychange', () => { if (ac) document.hidden ? ac.suspend() : soundOn && ac.resume(); });

  // ---- 状态 ----
  let id = 'clear', P = PRESET.clear, from = { ...P }, blend = 1, auto = false, autoT = 0;
  const cur = { ...P }, ground = { wet: 0, white: 0 };
  let time = 0, envDirty = true, envT = 0, gust = 1;
  const rainOff = new THREE.Vector3(), snowOff = new THREE.Vector3(), windDir = new THREE.Vector2(0.82, -0.57);

  function set(next, { instant = false, byAuto = false } = {}) {
    if (!PRESET[next]) return;
    id = next; P = PRESET[next]; from = { ...cur }; blend = instant ? 1 : 0; autoT = 0;
    if (instant) { Object.assign(cur, P); ground.wet = P.wet; ground.white = P.white; }
    envDirty = true; flashNext = 2.5;
    if (!byAuto) wake();
    onChange && onChange(id, auto);
  }
  function setAuto(on) { auto = on; autoT = 0; onChange && onChange(id, auto); }

  const approach = (v, target, up, down, dt) => (v < target ? Math.min(target, v + dt / up) : Math.max(target, v - dt / down));
  const c1 = new THREE.Color(), box = new THREE.Vector3(), fwd = new THREE.Vector3();

  // ctx = { sunY 太阳高度（方向向量的 y）, inside 是否在室内, overview 是否俯视, viewH 画面高（像素） }
  function update(dt, ctx) {
    time += dt;
    if (auto && (autoT += dt) > AUTO_HOLD) { const n = NEXT[id]; set(n[Math.floor(Math.random() * n.length)], { byAuto: true }); }
    if (blend < 1) {
      blend = Math.min(1, blend + dt / BLEND);
      const k = blend * blend * (3 - 2 * blend);
      for (const q in P) cur[q] = lerp(from[q], P[q], k);
      envDirty = true;
    }
    ground.wet = approach(ground.wet, cur.rain > 0 || cur.snow > 0 || P.wet > 0 ? P.wet : 0, FADE.wetIn, FADE.wetOut, dt);
    if (ground.white > P.white && P.white === 0) ground.wet = Math.max(ground.wet, Math.min(0.7, ground.white));   // 雪化成水
    ground.white = approach(ground.white, P.white, FADE.whiteIn, FADE.whiteOut, dt);

    // 光线颜色跟着太阳高度走：低太阳时整体变暗变暖
    const low = THREE.MathUtils.smoothstep(ctx.sunY, 0.03, 0.45), day = lerp(0.34, 1, low);
    const dull = THREE.MathUtils.smoothstep(cur.cover, 0.6, 1);
    U.wxSunCol.value.setRGB(1, 0.78 + 0.17 * low, 0.55 + 0.32 * low).multiplyScalar(1.1 * day);
    U.wxCloudLit.value.setRGB(1.75, 1.45 + 0.28 * low, 1.15 + 0.56 * low).multiplyScalar(day);
    U.wxCloudDark.value.setRGB(0.60, 0.645, 0.71).multiplyScalar(day * lerp(1, 1.25 * cur.gray, dull));
    // 雾色对齐地平线附近的天空
    const fogC = U.wxFogCol.value.setRGB(0.62, 0.72, 0.84).lerp(c1.setRGB(0.95, 0.72, 0.52), (1 - low) * 0.75).multiplyScalar(lerp(0.55, 0.9, low));
    fogC.lerp(c1.setRGB(0.56, 0.60, 0.65).multiplyScalar(day * (0.25 + 0.75 * cur.gray)), dull);

    // 闪电
    if (cur.bolt > 1 && !calm) { flashNext -= dt; if (flashNext <= 0) { strike(); flashNext = 60 / cur.bolt * (0.4 + Math.random() * 1.2); } }
    flashT += dt;
    const flash = flashAt(flashT);
    bolt.visible = flash > 0.08 && !ctx.overview;
    boltMat.opacity = Math.min(1, flash * 1.6);

    U.wxSky.value.set(cur.cover, cur.fog, flash * 0.9, dull);
    U.wxDrift.value.x += dt * cur.wind * 0.00055 * windDir.x; U.wxDrift.value.y += dt * cur.wind * 0.00055 * windDir.y;
    scene.fog.density = cur.fog;
    scene.fog.color.copy(fogC).multiplyScalar(1 + flash * 1.2);
    U.wxS.value.set(ground.wet, ground.white, cur.rain, time % 3600);
    const skyL = fogC.r;
    U.wxDropLit.value.setRGB(1.25, 1.3, 1.36).multiplyScalar(skyL * (1 + flash));
    U.wxDropDark.value.setRGB(0.16, 0.18, 0.19).multiplyScalar(skyL);

    // 多云时云影飘过，太阳忽明忽暗
    const part = Math.max(0, 1 - Math.abs(cur.cover - 0.68) / 0.3);
    const pass = 0.5 + 0.5 * Math.sin(time * 0.21) * Math.sin(time * 0.083 + 1.3);
    gust = 1 - part * 0.62 * THREE.MathUtils.smoothstep(pass, 0.42, 0.72);

    // 降水盒子：走动时跟着人往前放一点，俯视时罩住整栋房子
    camera.getWorldDirection(fwd);
    if (ctx.overview) { box.set(U.wxHB.value.x, 9, U.wxHB.value.y); } else box.copy(camera.position).addScaledVector(fwd.setY(0).normalize(), 7).setY(camera.position.y + 3);
    const pix = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / ctx.viewH;
    const wv = cur.wind * (1 + 0.25 * Math.sin(time * 0.9) + 0.15 * Math.sin(time * 2.3));
    const step = (mesh, off, amt, max, vy, windK, size, len) => {
      const u = mesh.material.uniforms;
      mesh.visible = amt > 0.004;
      if (!mesh.visible) return;
      u.uVel.value.set(windDir.x * wv * windK, -vy, windDir.y * wv * windK);
      off.addScaledVector(u.uVel.value, dt);
      u.uOff.value.copy(off); u.uC.value.copy(box);
      ctx.overview ? u.uB.value.set(60, 26, 60) : u.uB.value.set(30, 16, 30);
      u.uPix.value = pix; u.uT.value = time % 3600; u.uFogD.value = cur.fog; u.uSize.value.set(size * (ctx.overview ? 1.8 : 1), len);
      mesh.geometry.instanceCount = Math.floor(max * Math.min(1, amt));
    };
    step(rain, rainOff, cur.rain, RAIN_MAX, 9.5, 1, 0.0032, lerp(0.34, 0.62, cur.rain));
    step(splash, rainOff, cur.rain, SPLASH_MAX, 0, 0, 0.055, 0);
    if (splash.visible) { const b = ctx.overview ? 44 : 22; splash.material.uniforms.uB.value.set(b, 1, b); }
    step(snow, snowOff, cur.snow, SNOW_MAX, 1.15, 0.8, 0.017, 0);
    const lit = skyL * (1 + flash * 1.5);
    rain.material.uniforms.uCol.value.setRGB(1.25, 1.32, 1.42).multiplyScalar(lit);
    splash.material.uniforms.uCol.value.setRGB(1.35, 1.4, 1.48).multiplyScalar(lit);
    snow.material.uniforms.uCol.value.setRGB(1.7, 1.75, 1.82).multiplyScalar(lit);

    if (ao) ao.blendIntensity = 0.95 * Math.exp(-cur.fog * 22);      // 雾里远处不要画出黑边

    if (snd) {
      const t = ac.currentTime, on = soundOn ? 1 : 0, deep = ctx.inside === 'deep' ? 0.12 : 1, r = cur.rain;
      const to = (p, v) => p.setTargetAtTime(v, t, 0.35);
      to(snd.master.gain, 0.8 * on);
      to(snd.room.frequency, ctx.inside ? (ctx.inside === 'deep' ? 260 : 1100) : 16000);
      to(snd.hiss.gain, 0.13 * Math.pow(r, 0.8) * deep); to(snd.body.gain, 0.24 * r * deep);
      to(snd.wind.gain, Math.max(0, cur.wind - 0.9) * (P.rain || P.snow ? 0.07 : 0.025) * deep);
      to(snd.wf.frequency, 260 + 60 * wv);
    }

    // 环境贴图只在过渡时重算，一秒最多四次
    envT += dt;
    const regen = envDirty && (envT > 0.25 || blend >= 1);
    if (regen) { envT = 0; envDirty = blend < 1; }
    return {
      regen, flash, exposure: cur.expo, env: cur.env * (1 + flash * 2.5),
      sun: cur.sun * gust, bolt: flash * 2.4, lamp: 1 + 0.12 * dull,
    };
  }

  return {
    attach, bakeHeight, set, setAuto, setSound, update, strike, group,
    get id() { return id; }, get auto() { return auto; }, get sound() { return soundOn; }, get ground() { return ground; }, get cur() { return cur; },
    next() { const k = WEATHERS.findIndex((w) => w.id === id); set(WEATHERS[(k + 1) % WEATHERS.length].id); },
  };
}

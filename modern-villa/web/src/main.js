// 暖现代别墅看房：自由行走 / 引导看房 / 俯视剖切，三种模式共用一个场景。
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { Sky } from 'three/examples/jsm/objects/Sky.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { computeBoundsTree, disposeBoundsTree, acceleratedRaycast } from 'three-mesh-bvh';
import { buildMaterials, NO_SHADOW } from './materials.js';
import { Player } from './player.js';
import { createWeather, WEATHERS } from './weather.js';
import { createEstate } from './estate.js';

THREE.BufferGeometry.prototype.computeBoundsTree = computeBoundsTree;
THREE.BufferGeometry.prototype.disposeBoundsTree = disposeBoundsTree;
THREE.Mesh.prototype.raycast = acceleratedRaycast;

const $ = (id) => document.getElementById(id);
// Blender 坐标 (x 东, y 北, z 上) → three 坐标 (x, y 上, z 南)
const B2T = (x, y, z) => new THREE.Vector3(x, z, -y);
const LEVEL_NAMES = { B1: '地下一层', '1F': '一层', '2F': '二层' };
const FLOOR_CN = { floor: '浅白橡木地板', tile: '石材地砖', stonefloor: '米灰石材', epoxy: '环氧地坪', rubber: '橡胶地垫', carpet: '地毯' };

// ---------------------------------------------------------------------------
// 载入资源：单文件版本把模型和数据内嵌在 window.__VILLA_INLINE__ 里
// ---------------------------------------------------------------------------
function b64ToBuffer(b64) {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out.buffer;
}

// 单文件版里的模型和数据都压缩过
async function unzip(b64) {
  const st = new Blob([b64ToBuffer(b64)]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(st).arrayBuffer();
}

async function loadAssets() {
  const inl = window.__VILLA_INLINE__;
  if (inl) {
    const [d, glb, soft, estate] = await Promise.all([inl.data, inl.glb, inl.soft, inl.estate].map((b) => (b ? unzip(b) : null)));
    return { data: JSON.parse(new TextDecoder().decode(d)), glb, soft, estate };
  }
  const [data, glb] = await Promise.all([
    fetch('villa_data.json').then((r) => r.json()),
    fetch('villa.glb').then((r) => r.arrayBuffer()),
  ]);
  const soft = data.has_soft ? await fetch('soft.glb').then((r) => r.arrayBuffer()) : null;
  const estate = data.has_estate ? await fetch('estate.glb').then((r) => r.arrayBuffer()) : null;
  return { data, glb, soft, estate };
}

const parseGLB = (buf) => new Promise((res, rej) => new GLTFLoader().parse(buf, '', res, rej));

// ---------------------------------------------------------------------------
// 渲染器、场景、光照
// ---------------------------------------------------------------------------
const canvas = $('view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.62;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(68, 1, 0.08, 6000);
scene.add(camera);

const sky = new Sky();
sky.scale.setScalar(5000);
sky.material.uniforms.turbidity.value = 3.2;
sky.material.uniforms.rayleigh.value = 1.1;
sky.material.uniforms.mieCoefficient.value = 0.004;
sky.material.uniforms.mieDirectionalG.value = 0.8;
scene.add(sky);

const sun = new THREE.DirectionalLight(0xfff1dc, 4.2);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
sun.shadow.bias = -0.0003;
sun.shadow.normalBias = 0.035;
Object.assign(sun.shadow.camera, { left: -36, right: 36, top: 36, bottom: -36, near: 1, far: 220 });
scene.add(sun, sun.target);
const hemi = new THREE.HemisphereLight(0xdfe9f5, 0x6b6456, 0.35);
scene.add(hemi);

const pmrem = new THREE.PMREMGenerator(renderer);
const envScene = new THREE.Scene();
const envSky = new Sky();
envSky.scale.setScalar(5000);
envScene.add(envSky);
let envRT = null;
const sunPos = new THREE.Vector3();
let sunBase = 4.2;                                         // 晴天的直射光强度，天气再往上乘

function setSunByHour(h) {
  const t = (h - 6) / 12;                                  // 0 = 日出（东），1 = 日落（西）
  const el = Math.max(0.04, Math.sin(Math.PI * t) * 1.08); // 最高约 62°
  const az = Math.PI * t;
  // Blender 坐标：东 +x，南 −y
  sunPos.copy(B2T(Math.cos(az) * Math.cos(el), -Math.sin(az) * Math.cos(el) - 0.15, Math.sin(el))).normalize();
  applySun();
}

const VILLA_CENTER = B2T(11, 9, 0), sunCenter = VILLA_CENTER.clone();     // 阴影范围的中心：出了院子就跟着人走
function applySun() {
  sky.material.uniforms.sunPosition.value.copy(sunPos);
  envSky.material.uniforms.sunPosition.value.copy(sunPos);
  for (const k of ['turbidity', 'rayleigh', 'mieCoefficient', 'mieDirectionalG']) {
    envSky.material.uniforms[k].value = sky.material.uniforms[k].value;
  }
  const center = sunCenter;
  sun.target.position.copy(center);
  sun.position.copy(center).addScaledVector(sunPos, 110);
  const low = THREE.MathUtils.smoothstep(sunPos.y, 0.03, 0.45);
  sun.color.setRGB(1, 0.78 + 0.17 * low, 0.55 + 0.32 * low);
  sunBase = 1.2 + 3.0 * low;
  renderer.shadowMap.needsUpdate = true;
  updateEnv();
}

function updateEnv() {
  if (envRT) envRT.dispose();
  envRT = pmrem.fromScene(envScene, 0, 1, 6000);
  scene.environment = envRT.texture;
}

// 后期：环境光遮蔽，让墙角和家具落地处有阴影
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const gtao = new GTAOPass(scene, camera, 2, 2);
gtao.updateGtaoMaterial({ radius: 0.6, distanceExponent: 1.4, thickness: 1.2, scale: 1.25, samples: 12 });
gtao.blendIntensity = 0.95;
// 算遮蔽时把透明物体（玻璃、水、软装位占位框和标签）藏起来，否则会被当成实心面压黑
const _ov = gtao.overrideVisibility.bind(gtao);
gtao.overrideVisibility = function () {
  _ov();
  scene.traverse((o) => {
    if (o.isSprite || o.userData.noAO || (o.isMesh && o.material && o.material.transparent)) o.visible = false;
  });
};
composer.addPass(gtao);
composer.addPass(new OutputPass());

const weather = createWeather({ renderer, scene, camera, sky, envSky, ao: gtao, onChange: showWeather });

function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  composer.setSize(w, h);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
addEventListener('resize', resize);

// ---------------------------------------------------------------------------
// 状态
// ---------------------------------------------------------------------------
const S = {
  data: null, mode: 'walk', level: '1F', room: null,
  colliders: [], doors: [], slots: new Map(), slotGroup: new THREE.Group(),
  showSlots: true, useAO: true, cut: 'all', tourIdx: 0, tourAuto: false, tourTimer: 0,
  basementLights: [], mapLevel: '1F', followLevel: true,
  nav: null, navAt: null, walk: null, settle: null, spots: [], spotGroup: new THREE.Group(), hover: null,
};
let player, orbit, estate = null;
const clipPlane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 1000);

// ---------------------------------------------------------------------------
// 模型
// ---------------------------------------------------------------------------
function prepareModel(root, M, { collide = true } = {}) {
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    if (!o.isMesh) return;
    const key = o.material && o.material.name;
    if (M[key]) o.material = M[key];
    const light = NO_SHADOW.has(key);
    o.castShadow = !light;
    o.receiveShadow = !light || key === 'water';
    if (key === 'glass' || key === 'water') o.renderOrder = 2;
    let isDoor = false, isLamp = false;
    for (let p = o; p; p = p.parent) {
      if (/^Door_/.test(p.name)) isDoor = true;
      if (/^(Lights|Plants)/.test(p.name)) isLamp = true;
    }
    if (collide && !isDoor && !isLamp && key !== 'water') {
      o.geometry.computeBoundsTree({ indirect: true });   // indirect：不改动索引缓冲（导出的网格之间可能共用）
      S.colliders.push(o);
    }
  });
}

function setupDoors(root) {
  for (const d of S.data.doors) {
    const node = root.getObjectByName(d.name);
    if (!node) continue;
    S.doors.push({ ...d, node, open: 0, target: 0, sign: 1, baseY: node.position.y, c: B2T(...d.center) });
  }
}

function updateDoors(dt, p) {
  for (const d of S.doors) {
    const dx = p.x - d.c.x, dz = p.z - d.c.z, dy = (p.y + 1) - d.c.y;
    const near = Math.abs(dy) < 1.8 && Math.hypot(dx, dz) < (d.kind === 'lift' ? 7.5 : 1.9);
    if (near && d.target === 0 && d.open < 0.02 && d.kind === 'swing') {
      // 朝远离人的一侧开：看人在门的哪一边
      const alongX = d.size[0] > d.size[1];               // 门扇沿东西向
      const side = alongX ? Math.sign(p.z - d.c.z) : Math.sign(p.x - d.c.x);
      const hx = B2T(d.hinge[0], d.hinge[1], 0);
      const free = alongX ? Math.sign(d.c.x - hx.x) : Math.sign(d.c.z - hx.z);
      d.sign = (alongX ? side * free : -side * free) || 1;
    }
    d.target = near ? 1 : 0;
    d.open += (d.target - d.open) * Math.min(1, dt * 4.5);
    if (d.kind === 'lift') d.node.position.y = d.baseY + d.open * 2.35;
    else d.node.rotation.y = d.sign * d.open * 1.48;
  }
}

// ---------------------------------------------------------------------------
// 软装位：半透明占位框 + 编号标签；有 soft.glb 时用真模型替换
// ---------------------------------------------------------------------------
function labelSprite(text, sub) {
  const c = document.createElement('canvas');
  c.width = 384; c.height = 128;
  const g = c.getContext('2d');
  g.fillStyle = 'rgba(24,22,20,0.82)';
  g.beginPath(); g.roundRect(4, 4, 376, 120, 18); g.fill();
  g.strokeStyle = '#d39a5c'; g.lineWidth = 3; g.stroke();
  g.fillStyle = '#e9b277'; g.font = '600 46px "Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif';
  g.textBaseline = 'middle'; g.fillText(text, 22, 44);
  g.fillStyle = '#efe9df'; g.font = '34px "Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif';
  g.fillText(sub, 22, 94);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, depthTest: true, transparent: true }));
  sp.scale.set(0.6, 0.2, 1);
  return sp;
}

function buildSlots() {
  const fill = new THREE.MeshBasicMaterial({ color: 0xd39a5c, transparent: true, opacity: 0.13, depthWrite: false });
  const line = new THREE.LineBasicMaterial({ color: 0xe9b277, transparent: true, opacity: 0.85 });
  for (const a of S.data.soft) {
    const [x0, y0, x1, y1] = a.rect;
    const w = x1 - x0, d = y1 - y0, h = Math.max(a.h, 0.04);
    const g = new THREE.Group();
    const geo = new THREE.BoxGeometry(w, h, d);
    const box = new THREE.Mesh(geo, fill);
    box.renderOrder = 3;
    g.add(box, new THREE.LineSegments(new THREE.EdgesGeometry(geo), line));
    if (a.facing !== '-') {                                 // 地面上的朝向箭头
      const v = { N: [0, -1], S: [0, 1], E: [1, 0], W: [-1, 0] }[a.facing];
      const tri = new THREE.Shape();
      const r = Math.min(w, d, 0.9) * 0.28;
      tri.moveTo(0, r); tri.lineTo(-r * 0.8, -r * 0.6); tri.lineTo(r * 0.8, -r * 0.6); tri.closePath();
      const arrow = new THREE.Mesh(new THREE.ShapeGeometry(tri), new THREE.MeshBasicMaterial({ color: 0xe9b277, transparent: true, opacity: 0.8, side: THREE.DoubleSide }));
      arrow.rotation.x = -Math.PI / 2;
      arrow.rotation.z = Math.atan2(-v[0], -v[1]);
      arrow.position.y = -h / 2 + 0.012;
      g.add(arrow);
    }
    const sp = labelSprite(a.id, a.label);
    sp.position.y = h / 2 + 0.18;
    g.add(sp);
    g.position.copy(B2T((x0 + x1) / 2, (y0 + y1) / 2, a.z + h / 2));
    S.slotGroup.add(g);
    S.slots.set(a.id, g);
  }
  scene.add(S.slotGroup);
}

function attachSoft(gltf, M) {
  const root = gltf.scene;
  prepareModel(root, M, { collide: true });
  // 软装自带材质：去掉白色绒光和清漆层，压低天空反射，不然布料和石材在网页里会发蓝
  const seen = new Set();
  root.traverse((o) => {
    const mt = o.isMesh && o.material;
    if (!mt || seen.has(mt) || Object.values(M).includes(mt)) return;
    seen.add(mt);
    if ('sheen' in mt) mt.sheen = 0;
    if ('clearcoat' in mt) mt.clearcoat = 0;
    if (mt.metalness < 0.5) { mt.roughness = Math.max(mt.roughness, 0.6); mt.envMapIntensity = 0.45; }
    mt.needsUpdate = true;
  });
  scene.add(root);
  let n = 0;
  root.traverse((o) => {
    const m = /^([A-Z]-\d\d)/.exec(o.name || '');
    if (m && S.slots.has(m[1])) { S.slots.get(m[1]).visible = false; S.slots.get(m[1]).userData.filled = true; n++; }
  });
  return n;
}

// ---------------------------------------------------------------------------
// 房间与楼层
// ---------------------------------------------------------------------------
function levelOfY(y) {
  if (estate && estate.outside(camera.position.x, -camera.position.z)) return '1F';     // 院子外面地势有高有低，都算地面层
  return y < -1.6 ? 'B1' : y < 1.7 ? '1F' : '2F';
}

function roomAt(level, bx, by) {
  let found = null;
  for (const r of S.data.rooms) {
    if (r.level !== level) continue;
    const [x0, y0, x1, y1] = r.rect;
    if (bx >= x0 && bx <= x1 && by >= y0 && by <= y1 && (!found || r.nested)) found = r;
  }
  return found;
}

function teleport(bx, by, level, look) {
  const z = S.data.levels[level].z + 0.05;
  setMode('walk');
  player.place(bx, z, -by, look ? B2T(...look) : null);
  const f = $('fade');                                     // 跳转时闪一下黑，不让人觉得是穿墙
  f.dataset.on = 'true';
  setTimeout(() => { f.dataset.on = 'false'; }, 120);
}

function teleportRoom(r) {
  const [x0, y0, x1, y1] = r.rect;
  let bx = (x0 + x1) / 2, by = (y0 + y1) / 2;
  const h = S.data.stair_hole;                      // 别落在楼梯洞里
  if (r.level !== 'B1' && bx > h[0] - 0.4 && bx < h[2] + 0.4 && by > h[1] - 0.4 && by < h[3] + 0.4) bx = h[0] - 1.2;
  if (r.name === '客卧') { bx = 4.8; by = 2.6; }
  if (r.name === '影音室') { bx = 5; by = 7.5; }
  teleport(bx, by, r.level);
}

// ---------------------------------------------------------------------------
// 小地图
// ---------------------------------------------------------------------------
const MAP_COL = { floor: '#c9ae88', tile: '#a9a59c', stonefloor: '#bdb6a6', epoxy: '#7d8288', rubber: '#3d3d40', carpet: '#444a5e' };
const mapCv = $('minimap');
const mapCtx = mapCv.getContext('2d');
let mapXf = null;

function drawMap() {
  const d = S.data, lv = S.mapLevel;
  const dpr = Math.min(devicePixelRatio, 2);
  const W = mapCv.clientWidth, H = mapCv.clientHeight;
  if (mapCv.width !== W * dpr) { mapCv.width = W * dpr; mapCv.height = H * dpr; }
  const g = mapCtx;
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, W, H);
  if (estate && S.mode !== 'overview' && estate.outside(camera.position.x, -camera.position.z)) {     // 出了院子换成山庄地图
    mapXf = { ...estate.drawMap(g, W, H, camera, S.place), estate: true };
    return;
  }
  const bx0 = -1.5, bx1 = 23.5, by0 = lv === '1F' ? -0.5 : 0, by1 = 19.5;
  const sc = Math.min(W / (bx1 - bx0), H / (by1 - by0));
  const ox = (W - (bx1 - bx0) * sc) / 2, oy = (H - (by1 - by0) * sc) / 2;
  const X = (x) => ox + (x - bx0) * sc, Y = (y) => H - oy - (y - by0) * sc;
  mapXf = { inv: (px, py) => [bx0 + (px - ox) / sc, by0 + (H - oy - py) / sc] };

  if (lv === '1F') {
    g.fillStyle = '#8c6a4a'; const t = d.terrace; g.fillRect(X(t[0]), Y(t[3]), (t[2] - t[0]) * sc, (t[3] - t[1]) * sc);
    g.fillStyle = '#5fb6cc'; const p = d.pool; g.fillRect(X(p[0]), Y(p[3]), (p[2] - p[0]) * sc, (p[3] - p[1]) * sc);
  }
  for (const r of d.rooms) {
    if (r.level !== lv) continue;
    const [x0, y0, x1, y1] = r.rect;
    g.fillStyle = MAP_COL[r.floor] || '#999';
    g.globalAlpha = S.room === r ? 1 : 0.72;
    g.fillRect(X(x0), Y(y1), (x1 - x0) * sc, (y1 - y0) * sc);
    g.globalAlpha = 1;
    if (S.room === r) { g.strokeStyle = '#f0c48f'; g.lineWidth = 2; g.strokeRect(X(x0) + 1, Y(y1) + 1, (x1 - x0) * sc - 2, (y1 - y0) * sc - 2); }
  }
  g.strokeStyle = '#1c1a18'; g.lineWidth = 1.2;
  for (const [x0, y0, x1, y1, kind] of d.partitions[lv]) {
    g.setLineDash(kind === 'door' ? [3, 2] : []);
    g.beginPath(); g.moveTo(X(x0), Y(y0)); g.lineTo(X(x1), Y(y1)); g.stroke();
  }
  g.setLineDash([]);
  g.lineWidth = 2.4; g.strokeStyle = '#1c1a18';
  g.beginPath();
  d.outlines[lv].forEach(([x, y], i) => (i ? g.lineTo(X(x), Y(y)) : g.moveTo(X(x), Y(y))));
  g.closePath(); g.stroke();
  g.strokeStyle = '#8fd0e6'; g.lineWidth = 2.4;
  for (const [l, x0, y0, x1, y1] of d.glazing) {
    if (l !== lv) continue;
    g.beginPath(); g.moveTo(X(x0), Y(y0)); g.lineTo(X(x1), Y(y1)); g.stroke();
  }
  if (S.showSlots) {
    g.strokeStyle = '#f0c48f'; g.lineWidth = 1; g.setLineDash([2, 2]);
    for (const a of d.soft) {
      if (a.level !== lv || (S.slots.get(a.id) && S.slots.get(a.id).userData.filled)) continue;
      const [x0, y0, x1, y1] = a.rect;
      g.strokeRect(X(x0), Y(y1), (x1 - x0) * sc, (y1 - y0) * sc);
    }
    g.setLineDash([]);
  }
  g.fillStyle = 'rgba(20,18,16,0.92)'; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.font = '10px "Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif';
  for (const r of d.rooms) {
    if (r.level !== lv || r.nested) continue;
    const [x0, y0, x1, y1] = r.rect;
    const name = r.name.replace(/（.*）/, '');
    if ((x1 - x0) * sc > name.length * 9.5 && (y1 - y0) * sc > 13) g.fillText(name, X((x0 + x1) / 2), Y((y0 + y1) / 2));
  }
  if (S.mode === 'tour' && S.nav) {                       // 看房路线：正在走的那一段和可以去的点
    if (S.walk) {
      g.strokeStyle = '#ffd9a8'; g.lineWidth = 2; g.setLineDash([4, 3]); g.beginPath();
      g.moveTo(X(camera.position.x), Y(-camera.position.z));
      for (let k = S.walk.i + 1; k < S.walk.ids.length; k++) {
        const n = S.nav.nodes.get(S.walk.ids[k]);
        if (n.level === lv) g.lineTo(X(n.p.x), Y(-n.p.z));
      }
      g.stroke(); g.setLineDash([]);
    }
    for (const n of S.nav.nodes.values()) {
      if (!n.name || n.level !== lv) continue;
      g.beginPath(); g.arc(X(n.p.x), Y(-n.p.z), n.id === S.navAt ? 4.5 : 3, 0, Math.PI * 2);
      g.fillStyle = n.id === S.navAt ? '#ffd9a8' : 'rgba(28,26,24,0.75)'; g.fill();
      g.strokeStyle = '#ffd9a8'; g.lineWidth = 1.2; g.stroke();
    }
  }
  // 人的位置和朝向
  const p = S.mode === 'overview' ? null : camera.position;
  if (p && levelOfY(p.y - 1.5) === lv) {
    const px = X(p.x), py = Y(-p.z);
    const dir = new THREE.Vector3(); camera.getWorldDirection(dir);
    const a = Math.atan2(dir.x, -dir.z);                  // 0 = 朝北
    g.save(); g.translate(px, py); g.rotate(a);
    g.fillStyle = 'rgba(255,214,160,0.28)';
    g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, 26, -Math.PI / 2 - 0.55, -Math.PI / 2 + 0.55); g.closePath(); g.fill();
    g.fillStyle = '#ffd9a8'; g.strokeStyle = '#1c1a18'; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(0, -7); g.lineTo(5, 5); g.lineTo(0, 2.5); g.lineTo(-5, 5); g.closePath(); g.fill(); g.stroke();
    g.restore();
  }
}

mapCv.addEventListener('click', (e) => {
  if (!mapXf) return;
  const rc = mapCv.getBoundingClientRect();
  const [bx, by] = mapXf.inv(e.clientX - rc.left, e.clientY - rc.top);
  if (mapXf.estate) {                                      // 山庄地图：去离点击处最近的一站
    let best = null, bd = Infinity;
    for (const f of estate.facilities) { const d = Math.hypot(f.at[0] - bx, f.at[1] - by); if (d < bd) { bd = d; best = f; } }
    const [sx0, sy0, sx1, sy1] = S.data.site;
    if (bx > sx0 - 8 && bx < sx1 + 8 && by > sy0 - 8 && by < sy1 + 8) { S.mode === 'tour' ? walkTo('st') : teleport(5.5, 31, '1F', [6.5, 18, 3.2]); }
    else goFacility(best.id);
    return;
  }
  if (S.mode === 'tour') {
    const n = nearestNode(B2T(bx, by, S.data.levels[S.mapLevel].z), { named: true, level: S.mapLevel });
    if (n) walkTo(n.id);
    return;
  }
  const r = roomAt(S.mapLevel, bx, by);
  if (r) teleport(bx, by, S.mapLevel);
  else if (S.mapLevel === '1F') teleport(bx, by, '1F');
});

function goFacility(id) {
  const n = S.nav.nodes.get(id);
  if (S.mode === 'tour') { walkTo(id); return; }
  setMode('walk');
  fadeJump(() => player.place(n.p.x, n.p.y + 0.4, n.p.z, B2T(...n.look)));
}

// ---------------------------------------------------------------------------
// 界面
// ---------------------------------------------------------------------------
function buildRoomList() {
  const box = $('rooms');
  box.textContent = '';
  for (const lv of ['1F', '2F', 'B1']) {
    const h = document.createElement('div');
    h.className = 'room-level'; h.textContent = LEVEL_NAMES[lv];
    box.append(h);
    const wrap = document.createElement('div');
    wrap.className = 'room-chips';
    for (const r of S.data.rooms) {
      if (r.level !== lv) continue;
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'chip'; b.dataset.room = lv + '|' + r.name;
      b.textContent = r.name.replace(/（.*）/, '');
      b.addEventListener('click', () => {
        if (S.mode !== 'tour') { teleportRoom(r); return; }
        const [x0, y0, x1, y1] = r.rect;
        const n = nearestNode(B2T((x0 + x1) / 2, (y0 + y1) / 2, S.data.levels[r.level].z), { named: true, level: r.level });
        if (n) walkTo(n.id);
      });
      wrap.append(b);
    }
    box.append(wrap);
  }
}

function showRoomCard(r, level) {
  $('card-level').textContent = LEVEL_NAMES[level] || '';
  if (S.out) {
    $('card-level').textContent = '山庄';
    $('card-title').textContent = S.place ? S.place.name : '山庄';
    $('card-meta').textContent = '';
    $('card-note').textContent = S.place ? S.place.note + '。' : '沿步道或道路走，面板里的山庄地图可以直接点着去。';
    $('card-soft').textContent = '';
    return;
  }
  if (!r) {
    $('card-title').textContent = level === '1F' ? '庭院' : LEVEL_NAMES[level];
    $('card-meta').textContent = '';
    $('card-note').textContent = level === '1F' ? '泳池、木平台、草坪和围墙。北侧是入户步道和车库坡道。' : '';
    $('card-soft').textContent = '';
    return;
  }
  $('card-title').textContent = r.name;
  $('card-meta').textContent = `${r.area} m² · ${FLOOR_CN[r.floor] || ''}`;
  $('card-note').textContent = r.note;
  const key = r.name.replace(/（.*）/, '');
  const soft = S.data.soft.filter((a) => a.level === level && a.room === key);
  const box = $('card-soft');
  box.textContent = '';
  if (soft.length) {
    const t = document.createElement('span');
    t.className = 'soft-head'; t.textContent = `预留软装位 ${soft.length} 个`;
    box.append(t);
    for (const a of soft) {
      const s = document.createElement('span');
      const filled = S.slots.get(a.id) && S.slots.get(a.id).userData.filled;
      s.className = 'soft-tag' + (filled ? ' filled' : '');
      s.textContent = `${a.id} ${a.label}`;
      box.append(s);
    }
  }
}

function setMode(mode) {
  if (S.mode === mode) return;
  const prev = S.mode;
  S.mode = mode;
  document.body.dataset.mode = mode;
  for (const b of document.querySelectorAll('[data-mode-btn]')) b.setAttribute('aria-pressed', String(b.dataset.modeBtn === mode));
  player.enabled = mode === 'walk';
  player.lookOnly = mode === 'tour';
  orbit.enabled = mode === 'overview';
  S.walk = null; S.settle = null;
  S.spotGroup.visible = mode === 'tour';
  if (mode !== 'walk') player.unlock();
  if (mode === 'overview') {
    camera.position.copy(B2T(28, -10, 19));
    orbit.target.copy(B2T(11, 10, 1));
    orbit.update();
    applyCut();
  } else {
    clipPlane.constant = 1000;
    renderer.clippingPlanes = [];
    if (prev === 'overview') player.place(5.5, 0.05, -24, B2T(5.5, 18, 2));
  }
  if (mode === 'tour') enterTour(prev);
  $('hint').hidden = mode !== 'walk';
  canvas.style.cursor = '';
}

function applyCut() {
  const h = { all: 1000, roof: 6.38, f2: 5.2, f1: 2.55, b1: -0.42 }[S.cut];
  clipPlane.constant = h;
  renderer.clippingPlanes = h > 100 ? [] : [clipPlane];
  const lv = { f2: '2F', roof: '2F', f1: '1F', b1: 'B1' }[S.cut];
  if (lv) { S.mapLevel = lv; S._cardMode = null; }      // 小地图跟着剖切层走
  for (const b of document.querySelectorAll('[data-cut]')) b.setAttribute('aria-pressed', String(b.dataset.cut === S.cut));
}

// ---------------------------------------------------------------------------
// 引导看房：沿路网步行。每到一个有名字的点，显示从这里能去的地方，点了就走过去。
// ---------------------------------------------------------------------------
const WALK_SPEED = 3.0;

function buildNav() {
  const nodes = new Map(), adj = new Map();
  for (const n of S.data.nav.nodes) {
    nodes.set(n.id, { ...n, p: B2T(n.pos[0], n.pos[1], n.z ?? S.data.levels[n.level].z + 0.02) });
    adj.set(n.id, []);
  }
  for (const [a, b] of S.data.nav.edges) {
    const pa = nodes.get(a).p, pb = nodes.get(b).p;
    const w = Math.hypot(pa.x - pb.x, pa.z - pb.z) + Math.abs(pa.y - pb.y) * 1.5;
    adj.get(a).push({ to: b, w }); adj.get(b).push({ to: a, w });
  }
  S.nav = { nodes, adj };
  scene.add(S.spotGroup);
  S.spotGroup.visible = false;
}

// 最短路线，返回节点编号数组（含起点和终点）
function navRoute(from, to) {
  const { nodes, adj } = S.nav;
  const dist = new Map([[from, 0]]), prev = new Map(), open = new Set([from]);
  while (open.size) {
    let u = null;
    for (const k of open) if (u === null || dist.get(k) < dist.get(u)) u = k;
    open.delete(u);
    if (u === to) break;
    for (const e of adj.get(u)) {
      const d = dist.get(u) + e.w;
      if (!dist.has(e.to) || d < dist.get(e.to)) { dist.set(e.to, d); prev.set(e.to, u); open.add(e.to); }
    }
  }
  if (!dist.has(to)) return null;
  const out = [to];
  while (out[0] !== from) out.unshift(prev.get(out[0]));
  return nodes.has(from) ? out : null;
}

// 从一个点出发，只经过无名路点能到的所有有名字的点
function navTargets(from) {
  const { nodes, adj } = S.nav;
  const seen = new Set([from]), out = [], queue = [[from]];
  while (queue.length) {
    const path = queue.shift();
    for (const e of adj.get(path[path.length - 1])) {
      if (seen.has(e.to)) continue;
      seen.add(e.to);
      const next = [...path, e.to];
      if (nodes.get(e.to).name) out.push({ id: e.to, path: next });
      else queue.push(next);
    }
  }
  return out;
}

function nearestNode(pos, { named = false, level = null } = {}) {
  let best = null, bd = Infinity;
  for (const n of S.nav.nodes.values()) {
    if (named && !n.name) continue;
    if (level && n.level !== level) continue;
    const d = Math.hypot(n.p.x - pos.x, n.p.z - pos.z) + Math.abs(n.p.y - pos.y) * 4;
    if (d < bd) { bd = d; best = n; }
  }
  return best;
}

function fadeJump(fn) {
  const f = $('fade');
  f.dataset.on = 'true';
  setTimeout(() => { fn(); f.dataset.on = 'false'; }, 220);
}

function lookAngles(from, to) {
  const d = new THREE.Vector3().subVectors(to, from);
  return { yaw: Math.atan2(-d.x, -d.z), pitch: Math.atan2(d.y, Math.hypot(d.x, d.z)) };
}

function standAt(id) {
  const n = S.nav.nodes.get(id);
  S.walk = null;
  player.pos.copy(n.p); player.pos.y += 0.3;
  player.snapToGround(4);
  if (n.look) {
    const a = lookAngles(new THREE.Vector3(player.pos.x, player.pos.y + 1.6, player.pos.z), B2T(...n.look));
    player.yaw = a.yaw; player.pitch = a.pitch;
  }
  player.eyeY = player.pos.y + 1.6;
  player.apply();
  arrive(id, true);
}

function enterTour(prev) {
  const here = prev === 'walk' ? nearestNode(player.pos, { named: true }) : null;
  const near = here && Math.hypot(here.p.x - player.pos.x, here.p.z - player.pos.z) < 5 && Math.abs(here.p.y - player.pos.y) < 1;
  const id = near ? here.id : S.data.tour[S.tourIdx].node;
  fadeJump(() => standAt(id));
}

function walkTo(id) {
  if (!S.navAt) return;
  const from = S.walk ? S.walk.ids[S.walk.i + 1] : S.navAt;      // 走到半路改主意：从正要去的那个点接着算
  const tail = navRoute(from, id);
  if (!tail) return;
  const ids = S.walk ? [S.walk.ids[S.walk.i], ...tail] : tail;
  if (ids.length < 2) { arrive(id); return; }
  let total = 0;
  for (let k = 1; k < ids.length; k++) total += S.nav.nodes.get(ids[k]).p.distanceTo(S.nav.nodes.get(ids[k - 1]).p);
  S.walk = { ids, i: 0, target: id, speed: total > 120 ? 9 : total > 30 ? 4.4 : WALK_SPEED };
  S.settle = null;
  clearSpots();
  const n = S.nav.nodes.get(id);
  $('tour-step').textContent = '';
  $('tour-title').textContent = `前往 ${n.name}`;
  $('tour-text').textContent = '';
  $('tour-go').textContent = '';
  drawTourDots();
}

function arrive(id, instant) {
  const n = S.nav.nodes.get(id);
  S.navAt = id; S.walk = null; S.tourTimer = 0;
  const k = S.data.tour.findIndex((t) => t.node === id);
  if (k >= 0) S.tourIdx = k;
  if (n.look && !instant) {
    S.settle = lookAngles(new THREE.Vector3(player.pos.x, player.pos.y + 1.6, player.pos.z), B2T(...n.look));
  }
  const room = S.data.rooms.find((r) => r.level === n.level && r.name.replace(/（.*）/, '') === n.name);
  $('tour-step').textContent = k >= 0 ? `${k + 1} / ${S.data.tour.length}` : LEVEL_NAMES[n.level];
  $('tour-title').textContent = n.name;
  $('tour-text').textContent = k >= 0 ? S.data.tour[k].text : (room ? room.note : '');
  drawTourDots();
  buildSpots(id);
}

function drawTourDots() {
  const dots = $('tour-dots');
  dots.textContent = '';
  S.data.tour.forEach((t, k) => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'dot'; b.title = t.title;
    b.setAttribute('aria-label', `第 ${k + 1} 站 ${t.title}`);
    b.setAttribute('aria-current', String(!S.walk && t.node === S.navAt));
    b.addEventListener('click', () => gotoStop(k));
    dots.append(b);
  });
}

function gotoStop(i, instant) {
  const tour = S.data.tour;
  S.tourIdx = (i + tour.length) % tour.length;
  const id = tour[S.tourIdx].node;
  if (S.mode !== 'tour') { setMode('tour'); return; }
  if (instant || !S.navAt) standAt(id); else walkTo(id);
}

// 路线上离起点 dist 米的那个点（脚底位置）
function pointAlong(ids, dist) {
  const N = S.nav.nodes;
  let left = dist;
  for (let k = 1; k < ids.length; k++) {
    const a = N.get(ids[k - 1]).p, b = N.get(ids[k]).p, len = a.distanceTo(b);
    if (left <= len || k === ids.length - 1) {
      const p = new THREE.Vector3().lerpVectors(a, b, Math.min(1, left / len));
      const ray = new THREE.Raycaster(new THREE.Vector3(p.x, p.y + 0.9, p.z), new THREE.Vector3(0, -1, 0), 0, 2.4);
      ray.firstHitOnly = true;
      const hit = ray.intersectObjects(S.colliders, false)[0];
      if (hit) p.y = hit.point.y;
      return p;
    }
    left -= len;
  }
  return N.get(ids[ids.length - 1]).p.clone();
}

function clearSpots() {
  for (const sp of S.spots) { S.spotGroup.remove(sp.group); sp.label.material.map.dispose(); }
  S.spots = []; S.hover = null;
  canvas.style.cursor = '';
}

const ringGeo = new THREE.RingGeometry(0.2, 0.29, 40).rotateX(-Math.PI / 2);
const discGeo = new THREE.CircleGeometry(0.2, 32).rotateX(-Math.PI / 2);

function spotLabel(text) {
  const c = document.createElement('canvas');
  const g = c.getContext('2d');
  const font = '600 40px "Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif';
  g.font = font;
  const w = Math.ceil(g.measureText(text).width) + 56;
  c.width = w; c.height = 76;
  g.font = font;
  g.fillStyle = 'rgba(24,22,20,0.86)';
  g.beginPath(); g.roundRect(2, 2, w - 4, 72, 36); g.fill();
  g.strokeStyle = '#e9b277'; g.lineWidth = 3; g.stroke();
  g.fillStyle = '#f3ede3'; g.textBaseline = 'middle'; g.textAlign = 'center';
  g.fillText(text, w / 2, 40);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, depthTest: false, transparent: true }));
  sp.renderOrder = 10;
  sp.userData.aspect = w / 76;
  return sp;
}

function buildSpots(id) {
  clearSpots();
  const targets = navTargets(id);
  const placed = [];
  for (const t of targets) {
    let total = 0;
    for (let k = 1; k < t.path.length; k++) total += S.nav.nodes.get(t.path[k]).p.distanceTo(S.nav.nodes.get(t.path[k - 1]).p);
    let d = Math.min(3.6, total), p = pointAlong(t.path, d);
    for (let tries = 0; tries < 4 && placed.some((q) => q.distanceTo(p) < 0.9) && d < total; tries++) {
      d = Math.min(total, d + 1.4); p = pointAlong(t.path, d);          // 两个去向挤在一起时，往前挪开
    }
    placed.push(p);
    const group = new THREE.Group();
    const mat = new THREE.MeshBasicMaterial({ color: 0xe9b277, transparent: true, opacity: 0.95, depthWrite: false });
    const fill = new THREE.MeshBasicMaterial({ color: 0xe9b277, transparent: true, opacity: 0.28, depthWrite: false });
    const ring = new THREE.Mesh(ringGeo, mat), disc = new THREE.Mesh(discGeo, fill);
    ring.renderOrder = disc.renderOrder = 4;
    const label = spotLabel(S.nav.nodes.get(t.id).name);
    label.position.y = 0.95;
    group.add(ring, disc, label);
    group.position.copy(p); group.position.y += 0.025;
    S.spotGroup.add(group);
    S.spots.push({ id: t.id, group, label, ring });
  }
  const box = $('tour-go');
  box.textContent = '';
  if (targets.length) {
    const h = document.createElement('span');
    h.className = 'go-head'; h.textContent = '从这里可以去';
    box.append(h);
  }
  for (const t of targets) {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'chip'; b.textContent = S.nav.nodes.get(t.id).name;
    b.addEventListener('click', () => walkTo(t.id));
    box.append(b);
  }
}

const _v = new THREE.Vector3();
function spotAt(clientX, clientY) {
  const rc = canvas.getBoundingClientRect();
  let best = null, bd = 64;
  for (const sp of S.spots) {
    for (const y of [0.95, 0]) {
      _v.copy(sp.group.position); _v.y += y; _v.project(camera);
      if (_v.z > 1) continue;
      const d = Math.hypot((_v.x * 0.5 + 0.5) * rc.width + rc.left - clientX, (-_v.y * 0.5 + 0.5) * rc.height + rc.top - clientY);
      if (d < bd) { bd = d; best = sp; }
    }
  }
  return best;
}

function turnToward(cur, target, k) {
  let d = target - cur;
  d = Math.atan2(Math.sin(d), Math.cos(d));
  return cur + d * k;
}

function updateTour(dt) {
  const w = S.walk;
  if (w) {
    let step = w.speed * dt;
    while (step > 0 && S.walk) {
      const to = S.nav.nodes.get(w.ids[w.i + 1]).p;
      const dx = to.x - player.pos.x, dz = to.z - player.pos.z, len = Math.hypot(dx, dz);
      if (len <= step) {
        player.pos.x = to.x; player.pos.z = to.z; step -= len; w.i++;
        if (w.i >= w.ids.length - 1) { player.followGround(); arrive(w.target); break; }
      } else {
        player.pos.x += dx / len * step; player.pos.z += dz / len * step;
        player.yaw = turnToward(player.yaw, Math.atan2(-dx, -dz), Math.min(1, dt * 5));
        player.pitch += (0 - player.pitch) * Math.min(1, dt * 3);
        step = 0;
      }
    }
    player.followGround();
  } else if (S.settle) {
    const k = Math.min(1, dt * 3.5);
    player.yaw = turnToward(player.yaw, S.settle.yaw, k);
    player.pitch += (S.settle.pitch - player.pitch) * k;
    if (Math.abs(Math.sin(player.yaw - S.settle.yaw)) < 0.004 && Math.abs(player.pitch - S.settle.pitch) < 0.004) S.settle = null;
  } else if (S.tourAuto) {
    S.tourTimer += dt;
    if (S.tourTimer > 6) gotoStop(S.tourIdx + 1);
  }
  player.apply(dt);
  for (const sp of S.spots) {                                 // 标签保持差不多的屏幕大小；悬停时放大一点
    const d = sp.group.position.distanceTo(camera.position);
    const h = THREE.MathUtils.clamp(d * 0.062, 0.14, 0.5) * (S.hover === sp ? 1.15 : 1);
    sp.label.scale.set(h * sp.label.userData.aspect, h, 1);
    sp.ring.scale.setScalar(S.hover === sp ? 1.25 : 1);
  }
}

function showWeather(id, auto) {
  for (const b of document.querySelectorAll('[data-weather]')) b.setAttribute('aria-current', String(b.dataset.weather === id));
  $('toggle-auto-weather').checked = auto;
  $('weather-name').textContent = WEATHERS.find((w) => w.id === id).name;
}

// ---------------------------------------------------------------------------
// 启动
// ---------------------------------------------------------------------------
// 出了院子以后，阴影和雨雪遮挡图跟着人走
let hmAt = null;
function followEstate(dt) {
  const p = camera.position, away = S.mode !== 'overview' && estate.outside(p.x, -p.z, 10);
  estate.update(camera, { cut: S.mode === 'overview' ? S.cut : 'all', dt });
  const want = away ? new THREE.Vector3(Math.round(p.x / 8) * 8, Math.round((p.y - 1.6) / 4) * 4, Math.round(p.z / 8) * 8) : VILLA_CENTER;
  if (!want.equals(sunCenter)) {
    sunCenter.copy(want);
    sun.target.position.copy(sunCenter);
    sun.position.copy(sunCenter).addScaledVector(sunPos, 110);
    renderer.shadowMap.needsUpdate = true;
  }
  const [x0, y0, x1, y1] = S.data.site, home = B2T((x0 + x1) / 2, (y0 + y1) / 2, 0);
  const at = away ? p : home;
  if (!hmAt || Math.hypot(hmAt.x - at.x, hmAt.z - at.z) > (away ? 18 : 0.01)) {
    hmAt = new THREE.Vector3(at.x, 0, at.z);
    weather.bakeHeight(hmAt, [S.slotGroup, S.spotGroup, ...estate.far]);
  }
}

async function init() {
  const { data, glb, soft, estate: estateGlb } = await loadAssets();
  if (data.estate && estateGlb) {                          // 山庄的站点并进看房路网
    data.nav.nodes.push(...data.estate.nav.nodes);
    data.nav.edges.push(...data.estate.nav.edges);
    data.tour.push(...data.estate.tour);
  }
  S.data = data;
  const M = buildMaterials(renderer);
  const gltf = await parseGLB(glb);
  prepareModel(gltf.scene, M);
  scene.add(gltf.scene);
  setupDoors(gltf.scene);
  buildSlots();
  let filled = 0;
  const softGltf = soft ? await parseGLB(soft) : null;
  if (softGltf) filled = attachSoft(softGltf, M);
  if (data.estate && estateGlb) {
    estate = createEstate({ renderer, scene, B2T, data, gltf: await parseGLB(estateGlb), M, prepareModel, colliders: S.colliders });
    if (softGltf) estate.addCars(softGltf.scene);
    estate.update({ position: B2T(5.5, 27, 1.6) });
  }
  $('slot-count').textContent = filled ? `已接入 ${filled} / ${data.soft.length}` : `共 ${data.soft.length} 个`;

  // 天气：给所有材质接上淋湿和积雪，再从正上方拍一张高度图判断哪里淋得到
  weather.attach(scene);
  {
    const [x0, y0, x1, y1] = data.site;
    weather.bakeHeight(B2T((x0 + x1) / 2, (y0 + y1) / 2, 0), [S.slotGroup, S.spotGroup, ...(estate ? estate.far : [])]);
  }

  // 地下没有天光，补几盏灯
  for (const [x, y, z, power, dist] of [[13, 14, -0.7, 26, 11], [17.6, 14, -0.7, 26, 11], [20.6, 14, -0.7, 22, 11],
    [8.5, 13, -0.7, 9, 7], [3.7, 16.2, -0.7, 14, 8], [2.8, 11.2, -0.7, 6, 6], [3.5, 6.5, -0.8, 7, 8]]) {
    const l = new THREE.PointLight(0xffe2bd, power, dist, 1.6);
    l.position.copy(B2T(x, y, z));
    scene.add(l);
    S.basementLights.push(l);
  }

  for (const r of data.rooms) {                            // 没有窗的小房间：补一盏暖色灯
    if (!/卫|前室|储藏|洗衣/.test(r.name)) continue;
    const [x0, y0, x1, y1] = r.rect;
    const l = new THREE.PointLight(0xffdcb0, 5.5, 6, 1.4);
    l.position.copy(B2T((x0 + x1) / 2, (y0 + y1) / 2, data.levels[r.level].z + 2.3));
    scene.add(l);
  }

  {
    // 泳池做成走不进去的体块；人不能走出院子和门前这段路
    const [px0, py0, px1, py1] = S.data.pool;
    const block = new THREE.Mesh(new THREE.BoxGeometry(px1 - px0, 3.4, py1 - py0));
    block.position.copy(B2T((px0 + px1) / 2, (py0 + py1) / 2, -0.4));
    block.updateMatrixWorld(true);
    block.geometry.computeBoundsTree();
    S.colliders.push(block);
  }
  player = new Player(camera, canvas, S.colliders);
  {
    const [sx0, sy0, sx1, sy1] = S.data.site;
    player.bounds = estate ? estate.bounds : [sx0 + 0.5, sx1 - 0.5, -(sy1 + 6.5), -(sy0 + 0.5)];
  }
  const hideHint = () => { $('hint').dataset.locked = 'true'; };
  player.onLockChange = (locked) => { if (locked) hideHint(); };
  player.onPad = hideHint;
  canvas.addEventListener('pointerdown', hideHint);          // 拿不到指针锁定时，点过一次也收起提示
  addEventListener('keydown', (e) => { if (/^(Key[WASD]|Arrow)/.test(e.code)) hideHint(); });
  if (matchMedia('(pointer: coarse)').matches) {
    $('hint').innerHTML = '<p><b>左半屏拖动</b>走路，<b>右半屏拖动</b>转视角</p><p>走近门会自动打开。右下角打开面板。</p>';
  }
  canvas.addEventListener('pointermove', (e) => { if (e.buttons) hideHint(); });
  orbit = new OrbitControls(camera, canvas);
  orbit.enabled = false;
  orbit.maxPolarAngle = Math.PI * 0.495;
  orbit.minDistance = 6; orbit.maxDistance = estate ? 420 : 120;
  orbit.enableDamping = true;

  buildRoomList();
  buildNav();
  $('estate-panel').hidden = !estate;
  if (estate) {
    estate.facilities.forEach((f, i) => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'chip'; b.dataset.place = f.id; b.textContent = `${i + 1} ${f.name}`;
      b.addEventListener('click', () => goFacility(f.id));
      $('places').append(b);
    });
  }
  $('total-area').textContent = `${data.total_area} m²`;
  for (const b of document.querySelectorAll('[data-mode-btn]')) b.addEventListener('click', () => setMode(b.dataset.modeBtn));
  for (const b of document.querySelectorAll('[data-level]')) {
    b.addEventListener('click', () => {
      const spot = { B1: [8.5, 12.5], '1F': [5.2, 15.6], '2F': [5.0, 12.6] }[b.dataset.level];
      S.followLevel = true;
      if (S.mode === 'tour') { walkTo({ B1: 'sb', '1F': 'en', '2F': 's2' }[b.dataset.level]); return; }
      teleport(spot[0], spot[1], b.dataset.level);
    });
  }
  for (const b of document.querySelectorAll('[data-cut]')) b.addEventListener('click', () => { S.cut = b.dataset.cut; applyCut(); });
  $('sun-hour').addEventListener('input', (e) => {
    const h = Number(e.target.value);
    $('sun-label').textContent = `${Math.floor(h)}:${String(Math.round((h % 1) * 60)).padStart(2, '0')}`;
    setSunByHour(h);
  });
  for (const w of WEATHERS) {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'chip'; b.dataset.weather = w.id; b.textContent = w.name;
    b.addEventListener('click', () => { weather.setAuto(false); weather.set(w.id); });
    $('weathers').append(b);
  }
  $('toggle-auto-weather').addEventListener('change', (e) => weather.setAuto(e.target.checked));
  $('toggle-sound').checked = weather.sound;
  $('toggle-sound').addEventListener('change', (e) => weather.setSound(e.target.checked));
  addEventListener('keydown', (e) => {
    if (e.code !== 'KeyT' || e.repeat || (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName) && e.target.type !== 'checkbox')) return;
    weather.setAuto(false); weather.next();
  });
  $('toggle-slots').addEventListener('change', (e) => { S.showSlots = e.target.checked; S.slotGroup.visible = S.showSlots; });
  $('toggle-ao').addEventListener('change', (e) => { S.useAO = e.target.checked; });
  $('tour-prev').addEventListener('click', () => gotoStop(S.tourIdx - 1));
  $('tour-next').addEventListener('click', () => gotoStop(S.tourIdx + 1));
  $('tour-auto').addEventListener('click', (e) => {
    S.tourAuto = !S.tourAuto;
    e.currentTarget.setAttribute('aria-pressed', String(S.tourAuto));
    e.currentTarget.textContent = S.tourAuto ? '暂停' : '自动播放';
  });
  $('tour-walk').addEventListener('click', () => setMode('walk'));
  // 看房模式：拖动转头；点一下去向（地上的圆环或它的名字）就走过去
  let downAt = null;
  canvas.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; if (S.mode === 'tour') S.settle = null; });
  canvas.addEventListener('pointerup', (e) => {
    if (S.mode !== 'tour' || !downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 6) return;
    const sp = spotAt(e.clientX, e.clientY);
    if (sp) walkTo(sp.id);
  });
  canvas.addEventListener('pointermove', (e) => {
    if (S.mode !== 'tour') return;
    S.hover = e.buttons ? null : spotAt(e.clientX, e.clientY);
    canvas.style.cursor = S.hover ? 'pointer' : '';
  });
  if (innerWidth <= 760) {                                 // 窄屏：面板默认收起，不挡画面
    document.body.dataset.panel = 'closed';
    $('panel-toggle').setAttribute('aria-expanded', 'false');
  }
  $('panel-toggle').addEventListener('click', () => {
    const open = document.body.dataset.panel !== 'closed';
    document.body.dataset.panel = open ? 'closed' : 'open';
    $('panel-toggle').setAttribute('aria-expanded', String(!open));
    setTimeout(resize, 0);
  });
  addEventListener('keydown', (e) => {
    if (S.mode !== 'tour') return;
    if (e.code === 'ArrowRight') gotoStop(S.tourIdx + 1);
    if (e.code === 'ArrowLeft') gotoStop(S.tourIdx - 1);
  });
  canvas.addEventListener('dblclick', (e) => {                // 俯视模式下双击地面：走到那里
    if (S.mode !== 'overview') return;
    const rc = canvas.getBoundingClientRect();
    const ray = new THREE.Raycaster();
    ray.firstHitOnly = true;
    ray.setFromCamera(new THREE.Vector2(((e.clientX - rc.left) / rc.width) * 2 - 1, -((e.clientY - rc.top) / rc.height) * 2 + 1), camera);
    const hit = ray.intersectObjects(S.colliders, false).find((h) => h.point.y < clipPlane.constant && h.face.normal.y > 0.5);
    if (!hit) return;
    setMode('walk');
    player.place(hit.point.x, hit.point.y + 0.05, hit.point.z);
  });

  resize();
  setSunByHour(13.5);
  document.body.dataset.mode = 'walk';
  player.enabled = true;
  player.place(5.5, 0.05, -27, B2T(6.5, 18, 2.6));
  $('hint').hidden = false;
  $('loading').hidden = true;
  if (/tour/.test(location.hash)) setMode('tour');
  if (/overview/.test(location.hash)) setMode('overview');
  weather.set((/weather-(\w+)/.exec(location.hash) || [])[1] || 'clear', { instant: true });   // 例：villa.html#weather-rain
  if (!document.querySelector('[data-weather][aria-current="true"]')) weather.set('clear', { instant: true });
  window.__villa = { S, player, camera, setMode, teleport, gotoStop, walkTo, standAt, navRoute, renderer, B2T, step: updateTour, weather, tick, setSunByHour };

  const clock = new THREE.Clock();
  let mapT = 0, envI = 0.55, warm = 0;
  const HEMI_SKY = [new THREE.Color(0xdfe9f5), new THREE.Color(0xffdcb0)];
  const HEMI_GND = [new THREE.Color(0x6b6456), new THREE.Color(0xb39672)];
  function tick(dt) {
    for (const b of player.pollPad(dt)) {                     // Xbox 手柄按钮
      if (b === 3) setMode(S.mode === 'walk' ? 'tour' : 'walk');            // Y：自由行走 / 引导看房
      else if (b === 2) setMode(S.mode === 'overview' ? 'walk' : 'overview');   // X：俯视剖切
      else if (b === 12) { weather.setAuto(false); weather.next(); }            // 十字键上：换天气
      else if (S.mode === 'tour') {
        if (b === 0 || b === 5 || b === 15) gotoStop(S.tourIdx + 1);        // A / RB / 右：下一站
        else if (b === 4 || b === 14) gotoStop(S.tourIdx - 1);              // LB / 左：上一站
        else if (b === 1) setMode('walk');                                  // B：从这里自己走
      }
    }
    if (S.mode === 'walk') player.update(dt);
    else if (S.mode === 'tour') updateTour(dt);
    else orbit.update();

    if (estate) followEstate(dt);
    const feet = camera.position.clone(); feet.y -= 1.6;
    updateDoors(dt, feet);
    const lv = S.mode === 'overview' ? S.mapLevel : levelOfY(feet.y + 0.3);
    const inside = lv === 'B1' && feet.y < -1.6 && S.mode !== 'overview';
    const roomNow = S.mode === 'overview' ? null : roomAt(lv, camera.position.x, -camera.position.z);
    const dim = roomNow && /卫|前室|储藏|洗衣/.test(roomNow.name);
    envI += ((inside ? 0.1 : dim ? 0.2 : roomNow ? 0.3 : 0.55) - envI) * Math.min(1, dt * 3);
    const wx = weather.update(dt, {
      sunY: sunPos.y, overview: S.mode === 'overview', viewH: renderer.domElement.height,
      inside: inside ? 'deep' : roomNow ? 'room' : null,
    });
    if (wx.regen) updateEnv();
    renderer.toneMappingExposure = wx.exposure;
    scene.environmentIntensity = envI * wx.env;
    sun.intensity = sunBase * wx.sun + wx.bolt;
    // 没有直射光时不用每帧重画阴影
    renderer.shadowMap.autoUpdate = sunBase * wx.sun > 0.02;
    // 室内用暖色补光模拟木地板和木饰面的反光，不然背阴处的白墙和布料会偏蓝
    warm += ((roomNow && !inside && !dim ? 1 : 0) - warm) * Math.min(1, dt * 3);
    hemi.color.copy(HEMI_SKY[0]).lerp(HEMI_SKY[1], warm);
    hemi.groundColor.copy(HEMI_GND[0]).lerp(HEMI_GND[1], warm);
    hemi.intensity = envI * 0.6 * wx.env + warm * 0.5 * wx.lamp;
    const room = S.mode === 'overview' ? null : roomAt(lv, camera.position.x, -camera.position.z);
    const out = !!estate && S.mode !== 'overview' && estate.outside(camera.position.x, -camera.position.z);
    const place = out ? estate.placeAt(camera.position.x, -camera.position.z) : null;
    if (lv !== S.level || room !== S.room || S._cardMode !== S.mode || out !== S.out || place !== S.place) {
      S.out = out; S.place = place;
      for (const b of document.querySelectorAll('[data-place]')) b.setAttribute('aria-current', String(!!place && b.dataset.place === place.id));
      S.level = lv; S.room = room; S._cardMode = S.mode;
      if (S.followLevel) S.mapLevel = lv;
      showRoomCard(room, lv);
      for (const b of document.querySelectorAll('[data-level]')) b.setAttribute('aria-pressed', String(b.dataset.level === S.mapLevel));
      for (const b of document.querySelectorAll('.chip[data-room]')) b.setAttribute('aria-current', String(!!room && b.dataset.room === lv + '|' + room.name));
    }
    for (const g of S.slots.values()) {                     // 标签只在近处显示，远处只留框
      const sp = g.children[g.children.length - 1];
      sp.visible = S.mode === 'overview' ? false : g.position.distanceTo(camera.position) < 9;
    }
    mapT += dt;
    if (mapT > 0.08) { mapT = 0; drawMap(); }

    if (S.useAO && renderer.clippingPlanes.length === 0) composer.render();
    else renderer.render(scene, camera);
  }
  renderer.setAnimationLoop(() => tick(Math.min(clock.getDelta(), 0.05)));
}

init().catch((err) => {
  console.error(err);
  $('loading').textContent = '载入失败：' + (err && err.message ? err.message : err) + '。如果是直接双击打开的多文件版本，请改用 villa.html 单文件版，或用本地服务器打开。';
});

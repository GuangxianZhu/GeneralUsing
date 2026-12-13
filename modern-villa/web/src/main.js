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

THREE.BufferGeometry.prototype.computeBoundsTree = computeBoundsTree;
THREE.BufferGeometry.prototype.disposeBoundsTree = disposeBoundsTree;
THREE.Mesh.prototype.raycast = acceleratedRaycast;

const $ = (id) => document.getElementById(id);
// Blender 坐标 (x 东, y 北, z 上) → three 坐标 (x, y 上, z 南)
const B2T = (x, y, z) => new THREE.Vector3(x, z, -y);
const LEVEL_NAMES = { B1: '地下一层', '1F': '一层', '2F': '二层' };
const FLOOR_CN = { floor: '木地板', tile: '石材地砖', epoxy: '环氧地坪', rubber: '橡胶地垫', carpet: '地毯' };

// ---------------------------------------------------------------------------
// 载入资源：单文件版本把模型和数据内嵌在 window.__VILLA_INLINE__ 里
// ---------------------------------------------------------------------------
function b64ToBuffer(b64) {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out.buffer;
}

async function loadAssets() {
  const inl = window.__VILLA_INLINE__;
  if (inl) {
    return { data: inl.data, glb: b64ToBuffer(inl.glb), soft: inl.soft ? b64ToBuffer(inl.soft) : null };
  }
  const [data, glb] = await Promise.all([
    fetch('villa_data.json').then((r) => r.json()),
    fetch('villa.glb').then((r) => r.arrayBuffer()),
  ]);
  const soft = data.has_soft ? await fetch('soft.glb').then((r) => r.arrayBuffer()) : null;
  return { data, glb, soft };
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

function setSunByHour(h) {
  const t = (h - 6) / 12;                                  // 0 = 日出（东），1 = 日落（西）
  const el = Math.max(0.04, Math.sin(Math.PI * t) * 1.08); // 最高约 62°
  const az = Math.PI * t;
  // Blender 坐标：东 +x，南 −y
  sunPos.copy(B2T(Math.cos(az) * Math.cos(el), -Math.sin(az) * Math.cos(el) - 0.15, Math.sin(el))).normalize();
  applySun();
}

function applySun() {
  sky.material.uniforms.sunPosition.value.copy(sunPos);
  envSky.material.uniforms.sunPosition.value.copy(sunPos);
  for (const k of ['turbidity', 'rayleigh', 'mieCoefficient', 'mieDirectionalG']) {
    envSky.material.uniforms[k].value = sky.material.uniforms[k].value;
  }
  const center = B2T(11, 9, 0);
  sun.target.position.copy(center);
  sun.position.copy(center).addScaledVector(sunPos, 110);
  const low = THREE.MathUtils.smoothstep(sunPos.y, 0.03, 0.45);
  sun.color.setRGB(1, 0.78 + 0.17 * low, 0.55 + 0.32 * low);
  sun.intensity = 1.2 + 3.0 * low;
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
    if (o.isSprite || (o.isMesh && o.material && o.material.transparent)) o.visible = false;
  });
};
composer.addPass(gtao);
composer.addPass(new OutputPass());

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
  fly: null, basementLights: [], mapLevel: '1F', followLevel: true,
};
let player, orbit;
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
function levelOfY(y) { return y < -1.6 ? 'B1' : y < 1.7 ? '1F' : '2F'; }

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
}

function teleportRoom(r) {
  const [x0, y0, x1, y1] = r.rect;
  let bx = (x0 + x1) / 2, by = (y0 + y1) / 2;
  const h = S.data.stair_hole;                      // 别落在楼梯洞里
  if (r.level !== 'B1' && bx > h[0] - 0.4 && bx < h[2] + 0.4 && by > h[1] - 0.4 && by < h[3] + 0.4) bx = h[0] - 1.2;
  if (r.name === '客卧') { bx = 4.8; by = 2.6; }
  teleport(bx, by, r.level);
}

// ---------------------------------------------------------------------------
// 小地图
// ---------------------------------------------------------------------------
const MAP_COL = { floor: '#b9916a', tile: '#a9a59c', epoxy: '#7d8288', rubber: '#3d3d40', carpet: '#444a5e' };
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
  const r = roomAt(S.mapLevel, bx, by);
  if (r) teleport(bx, by, S.mapLevel);
  else if (S.mapLevel === '1F') teleport(bx, by, '1F');
});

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
      b.addEventListener('click', () => teleportRoom(r));
      wrap.append(b);
    }
    box.append(wrap);
  }
}

function showRoomCard(r, level) {
  $('card-level').textContent = LEVEL_NAMES[level] || '';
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
  if (S.mode === mode && mode !== 'tour') return;
  const prev = S.mode;
  S.mode = mode;
  document.body.dataset.mode = mode;
  for (const b of document.querySelectorAll('[data-mode-btn]')) b.setAttribute('aria-pressed', String(b.dataset.modeBtn === mode));
  player.enabled = mode === 'walk';
  orbit.enabled = mode === 'overview';
  S.fly = null;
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
  if (mode === 'tour') gotoStop(S.tourIdx, true);
  if (mode === 'walk' && prev === 'tour') {
    // 从看房模式接着走：站到当前机位正下方
    player.pos.set(camera.position.x, camera.position.y - 1.6, camera.position.z);
    const e = new THREE.Euler().setFromQuaternion(camera.quaternion, 'YXZ');
    player.yaw = e.y; player.pitch = e.x;
    player.snapToGround(60);
    player.apply();
  }
  $('hint').hidden = mode !== 'walk';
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
// 引导看房
// ---------------------------------------------------------------------------
function gotoStop(i, instant) {
  const tour = S.data.tour;
  S.tourIdx = (i + tour.length) % tour.length;
  const st = tour[S.tourIdx];
  const pos = B2T(...st.pos), look = B2T(...st.look);
  const m = new THREE.Matrix4().lookAt(pos, look, new THREE.Vector3(0, 1, 0));
  const q = new THREE.Quaternion().setFromRotationMatrix(m);
  S.fly = instant
    ? null
    : { p0: camera.position.clone(), q0: camera.quaternion.clone(), p1: pos, q1: q, t: 0, dur: THREE.MathUtils.clamp(camera.position.distanceTo(pos) / 7, 1.4, 3.2) };
  if (instant) { camera.position.copy(pos); camera.quaternion.copy(q); }
  S.tourTimer = 0;
  $('tour-step').textContent = `${S.tourIdx + 1} / ${tour.length}`;
  $('tour-title').textContent = st.title;
  $('tour-text').textContent = st.text;
  const dots = $('tour-dots');
  dots.textContent = '';
  tour.forEach((s, k) => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'dot'; b.title = s.title;
    b.setAttribute('aria-label', `第 ${k + 1} 站 ${s.title}`);
    b.setAttribute('aria-current', String(k === S.tourIdx));
    b.addEventListener('click', () => gotoStop(k));
    dots.append(b);
  });
}

function updateTour(dt) {
  if (S.fly) {
    const f = S.fly;
    f.t = Math.min(1, f.t + dt / f.dur);
    const e = f.t * f.t * (3 - 2 * f.t);
    camera.position.lerpVectors(f.p0, f.p1, e);
    camera.quaternion.slerpQuaternions(f.q0, f.q1, e);
    if (f.t >= 1) S.fly = null;
  } else if (S.tourAuto) {
    S.tourTimer += dt;
    if (S.tourTimer > 6.5) gotoStop(S.tourIdx + 1);
  }
}

// ---------------------------------------------------------------------------
// 启动
// ---------------------------------------------------------------------------
async function init() {
  const { data, glb, soft } = await loadAssets();
  S.data = data;
  const M = buildMaterials(renderer);
  const gltf = await parseGLB(glb);
  prepareModel(gltf.scene, M);
  scene.add(gltf.scene);
  setupDoors(gltf.scene);
  buildSlots();
  let filled = 0;
  if (soft) filled = attachSoft(await parseGLB(soft), M);
  $('slot-count').textContent = filled ? `已接入 ${filled} / ${data.soft.length}` : `共 ${data.soft.length} 个`;

  // 地下没有天光，补几盏灯
  for (const [x, y, z, power, dist] of [[13, 14, -0.7, 26, 11], [17.6, 14, -0.7, 26, 11], [20.6, 14, -0.7, 22, 11],
    [8.5, 13, -0.7, 9, 7], [3.7, 16.2, -0.7, 14, 8], [1.8, 12.2, -0.7, 6, 6], [3.5, 6.5, -0.8, 7, 8]]) {
    const l = new THREE.PointLight(0xffe2bd, power, dist, 1.6);
    l.position.copy(B2T(x, y, z));
    scene.add(l);
    S.basementLights.push(l);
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
    player.bounds = [sx0 + 0.5, sx1 - 0.5, -(sy1 + 6.5), -(sy0 + 0.5)];
  }
  const hideHint = () => { $('hint').dataset.locked = 'true'; };
  player.onLockChange = (locked) => { if (locked) hideHint(); };
  canvas.addEventListener('pointerdown', hideHint);          // 拿不到指针锁定时，点过一次也收起提示
  addEventListener('keydown', (e) => { if (/^(Key[WASD]|Arrow)/.test(e.code)) hideHint(); });
  if (matchMedia('(pointer: coarse)').matches) {
    $('hint').innerHTML = '<p><b>左半屏拖动</b>走路，<b>右半屏拖动</b>转视角</p><p>走近门会自动打开。右下角打开面板。</p>';
  }
  canvas.addEventListener('pointermove', (e) => { if (e.buttons) hideHint(); });
  orbit = new OrbitControls(camera, canvas);
  orbit.enabled = false;
  orbit.maxPolarAngle = Math.PI * 0.495;
  orbit.minDistance = 6; orbit.maxDistance = 120;
  orbit.enableDamping = true;

  buildRoomList();
  $('total-area').textContent = `${data.total_area} m²`;
  for (const b of document.querySelectorAll('[data-mode-btn]')) b.addEventListener('click', () => setMode(b.dataset.modeBtn));
  for (const b of document.querySelectorAll('[data-level]')) {
    b.addEventListener('click', () => {
      const spot = { B1: [8.5, 12.5], '1F': [5.2, 15.6], '2F': [5.0, 12.6] }[b.dataset.level];
      S.followLevel = true;
      teleport(spot[0], spot[1], b.dataset.level);
    });
  }
  for (const b of document.querySelectorAll('[data-cut]')) b.addEventListener('click', () => { S.cut = b.dataset.cut; applyCut(); });
  $('sun-hour').addEventListener('input', (e) => {
    const h = Number(e.target.value);
    $('sun-label').textContent = `${Math.floor(h)}:${String(Math.round((h % 1) * 60)).padStart(2, '0')}`;
    setSunByHour(h);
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
  if (location.hash === '#tour') setMode('tour');
  if (location.hash === '#overview') setMode('overview');
  window.__villa = { S, player, camera, setMode, teleport, gotoStop, renderer };

  const clock = new THREE.Clock();
  let mapT = 0, envI = 0.55;
  renderer.setAnimationLoop(() => {
    const dt = Math.min(clock.getDelta(), 0.05);
    if (S.mode === 'walk') player.update(dt);
    else if (S.mode === 'tour') updateTour(dt);
    else orbit.update();

    const feet = camera.position.clone(); feet.y -= 1.6;
    updateDoors(dt, feet);
    const lv = S.mode === 'overview' ? S.mapLevel : levelOfY(feet.y + 0.3);
    const inside = lv === 'B1' && feet.y < -1.6 && S.mode !== 'overview';
    envI += ((inside ? 0.1 : 0.55) - envI) * Math.min(1, dt * 3);
    scene.environmentIntensity = envI;
    hemi.intensity = envI * 0.6;
    const room = S.mode === 'overview' ? null : roomAt(lv, camera.position.x, -camera.position.z);
    if (lv !== S.level || room !== S.room || S._cardMode !== S.mode) {
      S.level = lv; S.room = room; S._cardMode = S.mode;
      if (S.followLevel) S.mapLevel = lv;
      showRoomCard(room, lv);
      for (const b of document.querySelectorAll('[data-level]')) b.setAttribute('aria-pressed', String(b.dataset.level === S.mapLevel));
      for (const b of document.querySelectorAll('.chip')) b.setAttribute('aria-current', String(!!room && b.dataset.room === lv + '|' + room.name));
    }
    for (const g of S.slots.values()) {                     // 标签只在近处显示，远处只留框
      const sp = g.children[g.children.length - 1];
      sp.visible = S.mode === 'overview' ? false : g.position.distanceTo(camera.position) < 9;
    }
    mapT += dt;
    if (mapT > 0.08) { mapT = 0; drawMap(); }

    if (S.useAO && renderer.clippingPlanes.length === 0) composer.render();
    else renderer.render(scene, camera);
  });
}

init().catch((err) => {
  console.error(err);
  $('loading').textContent = '载入失败：' + (err && err.message ? err.message : err) + '。如果是直接双击打开的多文件版本，请改用 villa.html 单文件版，或用本地服务器打开。';
});

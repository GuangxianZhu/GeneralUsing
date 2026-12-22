// 山庄外部环境：地形、湖、山林、草丛、道路和配套设施，外加山庄小地图。
//
// 数据来自 villa_data.json 的 estate 一节和 estate.glb：
//   地形是高度图，在这里现搭网格；树和草只有位置，近处用低面数模型，远处用现场拍的贴图片
//
// 用法
//   const E = createEstate({ renderer, scene, B2T, data, gltf, M, prepareModel, colliders });
//   E.addCars(softRoot)          停车场的车借用软装里的车
//   E.update(camera, { cut })    每帧一次；返回 true 表示换了一批近处的树，阴影要重画
import * as THREE from 'three';
import { plainTex, tiled } from './materials.js';

const COARSE = matchMedia('(pointer: coarse)').matches;
const NEAR = COARSE ? 45 : 95;                    // 这个半径里的树用模型，外面用贴图片
const GRASS = COARSE ? 18 : 40;
const MOVE = 7;                                   // 走出这么远才重新挑一次近处的树
const CELL = 50;

const bytes = (b64) => {
  const s = atob(b64), u = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
  return u;
};

export function createEstate({ renderer, scene, B2T, data, gltf, M, prepareModel, colliders }) {
  const D = data.estate, site = data.site;
  const group = new THREE.Group();
  group.name = 'estate';
  scene.add(group);

  // ---- 材质 ----
  const std = (name, o) => { const m = new THREE.MeshStandardMaterial(o); m.name = name; return m; };
  const tex = (seed, a, b, cells, k, size) => tiled(plainTex(seed, a, b, cells, k), size, renderer);
  const EM = {
    e_path: std('gravel', { map: tex(201, [150, 140, 122], [186, 176, 156], 48, 2, [1.6, 1.6]), roughness: 0.95 }),
    e_shingle: std('e_shingle', { map: tex(202, [62, 62, 64], [92, 92, 95], 24, 2, [1.2, 0.5]), roughness: 0.8 }),
    e_rock: std('e_rock', { color: 0x6f6c63, roughness: 0.92 }),
    e_tea: std('山林叶茶', { map: tex(203, [24, 50, 16], [82, 110, 42], 64, 3.2, [0.9, 0.9]), roughness: 0.9 }),
    e_spring: std('water', { color: 0x2f5350, metalness: 0.2, roughness: 0.08, transparent: true, opacity: 0.8, depthWrite: false }),
    e_soil: std('e_soil', { color: 0x3a2a1c, roughness: 1 }),
    e_line: std('e_line', { color: 0xe6e6e2, roughness: 0.7, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 }),
    e_court: std('e_court', { color: 0x2f6188, roughness: 0.85, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 }),
    e_courtout: std('e_courtout', { color: 0x416e54, roughness: 0.9 }),
    e_green: std('e_green', { color: 0x3f9465, roughness: 0.6 }),
    e_red: std('e_red', { color: 0xa93a2a, roughness: 0.6 }),
    e_lamp: std('e_lamp', { color: 0xfff0d8, emissive: 0xffc98a, emissiveIntensity: 2.0 }),
    e_ceiling: std('e_ceiling', { color: 0xfff0d8, emissive: 0xffd2a0, emissiveIntensity: 1.6 }),
    e_ember: std('e_ember', { color: 0xff7a30, emissive: 0xff4a10, emissiveIntensity: 3 }),
    e_bark: std('e_bark', { color: 0x54443a, roughness: 1 }),
    e_leaf: std('山林叶', { color: 0x46652b, roughness: 0.85, side: THREE.DoubleSide, envMapIntensity: 0.7 }),
    e_leaf2: std('山林叶2', { color: 0x566f30, roughness: 0.85, side: THREE.DoubleSide, envMapIntensity: 0.7 }),
    e_needle: std('山林叶3', { color: 0x2c4728, roughness: 0.9, side: THREE.DoubleSide, envMapIntensity: 0.7 }),
    e_maple: std('山林叶4', { color: 0xa8431f, roughness: 0.85, side: THREE.DoubleSide, envMapIntensity: 0.7 }),
  };

  // ---- 地形 ----
  const xs = D.xs, ys = D.ys, nx = xs.length, ny = ys.length;
  const zq = new Uint16Array(bytes(D.z).buffer), cq = bytes(D.c);
  const pos = new Float32Array(nx * ny * 3), col = new Float32Array(nx * ny * 3), uv = new Float32Array(nx * ny * 2);
  const lin = Array.from({ length: 256 }, (_, i) => new THREE.Color().setRGB(i / 255, 0, 0, THREE.SRGBColorSpace).r);
  for (let j = 0, k = 0; j < ny; j++) {
    for (let i = 0; i < nx; i++, k++) {
      pos[k * 3] = xs[i]; pos[k * 3 + 1] = D.z0 + zq[k] * D.dz; pos[k * 3 + 2] = -ys[j];
      for (let c = 0; c < 3; c++) col[k * 3 + c] = lin[cq[k * 3 + c]] * 1.25;
      uv[k * 2] = xs[i]; uv[k * 2 + 1] = ys[j];
    }
  }
  const all = [], near = [];
  for (let j = 0; j < ny - 1; j++) {
    for (let i = 0; i < nx - 1; i++) {
      const x = (xs[i] + xs[i + 1]) / 2, y = (ys[j] + ys[j + 1]) / 2;
      if (x > site[0] && x < site[2] && y > site[1] && y < site[3]) continue;
      const a = j * nx + i, q = [a, a + 1, a + nx + 1, a, a + nx + 1, a + nx];
      for (const v of q) all.push(v);
      if (x > -280 && x < 315 && y > -410 && y < 225) for (const v of q) near.push(v);
    }
  }
  const tg = new THREE.BufferGeometry();
  tg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  tg.setAttribute('color', new THREE.BufferAttribute(col, 3));
  tg.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  tg.setIndex(all);
  tg.computeVertexNormals();
  const detail = tiled(plainTex(210, [176, 176, 176], [255, 255, 255], 40, 2), [4.5, 4.5], renderer);
  const ground = new THREE.Mesh(tg, std('e_ground', { vertexColors: true, map: detail, roughness: 1, envMapIntensity: 0.8 }));
  ground.receiveShadow = true;
  group.add(ground);
  const cg = new THREE.BufferGeometry();
  cg.setAttribute('position', tg.attributes.position);
  cg.setIndex(near);
  const hidden = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
  const addCollider = (geo) => { geo.computeBoundsTree({ indirect: true }); const m = new THREE.Mesh(geo, hidden); m.updateMatrixWorld(true); colliders.push(m); };
  addCollider(cg);

  const find = (a, v) => { let l = 0, r = a.length - 2; while (l < r) { const m = (l + r + 1) >> 1; if (a[m] <= v) l = m; else r = m - 1; } return l; };
  const Z = (i, j) => pos[(j * nx + i) * 3 + 1];
  function groundAt(x, y) {
    const i = find(xs, x), j = find(ys, y);
    const u = (x - xs[i]) / (xs[i + 1] - xs[i]), v = (y - ys[j]) / (ys[j + 1] - ys[j]);
    return (Z(i, j) * (1 - u) + Z(i + 1, j) * u) * (1 - v) + (Z(i, j + 1) * (1 - u) + Z(i + 1, j + 1) * u) * v;
  }

  // ---- 湖 ----
  const shape = new THREE.Shape(D.shore.map(([x, y]) => {
    const cx = 40, cy = -215, r = Math.hypot(x - cx, y - cy);
    return new THREE.Vector2(cx + (x - cx) * (1 + 5 / r), cy + (y - cy) * (1 + 5 / r));
  }));
  const ripple = document.createElement('canvas');
  ripple.width = ripple.height = 256;
  {
    const g = ripple.getContext('2d'), im = g.createImageData(256, 256), h = new Float32Array(65536), T = Math.PI * 2 / 256;
    const waves = Array.from({ length: 22 }, (_, k) => [((k * 7) % 11) - 5, ((k * 5) % 13) - 6, k * 1.7, 1 / (1.5 + k * 0.35)]);
    for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) for (const [a, b, p, s] of waves) h[y * 256 + x] += Math.sin((a * x + b * y) * T + p) * s;
    for (let y = 0; y < 256; y++) {
      for (let x = 0; x < 256; x++) {
        const k = (y * 256 + x) * 4, dx = h[y * 256 + ((x + 1) & 255)] - h[y * 256 + ((x + 255) & 255)], dy = h[((y + 1) & 255) * 256 + x] - h[((y + 255) & 255) * 256 + x];
        im.data[k] = 128 - dx * 200; im.data[k + 1] = 128 - dy * 200; im.data[k + 2] = 255; im.data[k + 3] = 255;
      }
    }
    g.putImageData(im, 0, 0);
  }
  const nrm = new THREE.CanvasTexture(ripple);
  nrm.wrapS = nrm.wrapT = THREE.RepeatWrapping; nrm.repeat.set(1 / 5, 1 / 5); nrm.anisotropy = 8;
  const lake = new THREE.Mesh(new THREE.ShapeGeometry(shape).rotateX(-Math.PI / 2),
    std('water', { color: 0x1b352c, metalness: 0.15, roughness: 0.12, normalMap: nrm, normalScale: new THREE.Vector2(0.045, 0.045), envMapIntensity: 0.8 }));
  lake.position.y = D.lake_z; lake.receiveShadow = true;
  group.add(lake);

  // 看不见的挡板：湖岸一圈（栈道口留空）和栈道两侧
  {
    const p = [], quad = (a, b, z0, z1) => { p.push(a[0], z0, -a[1], b[0], z0, -b[1], b[0], z1, -b[1], a[0], z0, -a[1], b[0], z1, -b[1], a[0], z1, -a[1]); };
    const S = D.shore, gate = D.facilities.find((f) => f.id === 'F04').at[0];
    for (let i = 0; i < S.length; i++) {
      const a = S[i], b = S[(i + 1) % S.length];
      for (let k = 0; k < 6; k++) {
        const u = [a[0] + (b[0] - a[0]) * k / 6, a[1] + (b[1] - a[1]) * k / 6], v = [a[0] + (b[0] - a[0]) * (k + 1) / 6, a[1] + (b[1] - a[1]) * (k + 1) / 6];
        if (u[1] > -200 && Math.abs((u[0] + v[0]) / 2 - gate) < 1.6) continue;
        quad(u, v, D.lake_z - 1.5, D.lake_z + 1.6);
      }
    }
    for (const [x0, y0, x1, y1, z0, z1] of D.walls) {
      quad([x0, y0], [x1, y0], z0, z1); quad([x1, y0], [x1, y1], z0, z1); quad([x1, y1], [x0, y1], z0, z1); quad([x0, y1], [x0, y0], z0, z1);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
    g.setIndex([...Array(p.length / 3).keys()]);
    addCollider(g);
  }

  // ---- 道路和设施 ----
  const root = gltf.scene, protos = [];
  root.updateMatrixWorld(true);
  for (const o of [...root.children]) {
    const m = /^TL_(.+)$/.exec(o.name);
    if (m) { protos[D.tree_names.indexOf(m[1])] = o; root.remove(o); }
  }
  prepareModel(root, { ...M, ...EM });
  group.add(root);

  // 俯视剖切时地形会被剖面切开，换成一块平地
  const plate = new THREE.Mesh((() => {
    const s = new THREE.Shape([[-160, -140], [190, -140], [190, 170], [-160, 170]].map((p) => new THREE.Vector2(...p)));
    s.holes.push(new THREE.Path([[site[0], site[1]], [site[0], site[3]], [site[2], site[3]], [site[2], site[1]]].map((p) => new THREE.Vector2(...p))));
    return new THREE.ShapeGeometry(s).rotateX(-Math.PI / 2);
  })(), std('e_plate', { color: 0x5d7442, roughness: 1 }));
  plate.position.y = -0.1; plate.visible = false; plate.receiveShadow = true;
  scene.add(plate);

  // ---- 树 ----
  const T = D.trees, tk = bytes(T.k), txy = new Int16Array(bytes(T.xy).buffer), ts = bytes(T.s), tr = bytes(T.r);
  const camP = { value: new THREE.Vector3(1e6, 0, 1e6) }, nearR = { value: NEAR };
  const X = new Float32Array(T.n), Y = new Float32Array(T.n), H = new Float32Array(T.n);
  const cells = new Map();
  for (let i = 0; i < T.n; i++) {
    X[i] = txy[i * 2] / T.q; Y[i] = txy[i * 2 + 1] / T.q; H[i] = groundAt(X[i], Y[i]) - 0.12;
    const c = Math.floor(X[i] / CELL) + ',' + Math.floor(Y[i] / CELL);
    if (!cells.has(c)) cells.set(c, []);
    cells.get(c).push(i);
  }
  const mat4 = new THREE.Matrix4(), q4 = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), v3 = new THREE.Vector3(), s3 = new THREE.Vector3();
  const matrixOf = (i) => mat4.compose(v3.set(X[i], H[i], -Y[i]), q4.setFromAxisAngle(up, tr[i] / 255 * Math.PI * 2), s3.setScalar(ts[i] / 100));
  const tint = new THREE.Color();
  const tintOf = (i) => { const a = ((i * 7919) % 997) / 997, b = ((i * 104729) % 991) / 991; return tint.setRGB(0.80 + 0.44 * a, 0.86 + 0.26 * b, 0.78 + 0.2 * a); };

  // 每种树取出叶和枝两部分几何，叶子法线改成从树冠中心向外，明暗更像一团树冠
  const parts = protos.map((o) => {
    const out = [];
    o.updateMatrixWorld(true);
    o.traverse((m) => {
      if (!m.isMesh) return;
      const g = m.geometry.clone().applyMatrix4(m.matrixWorld);
      const leafy = m.material.name !== 'e_bark';
      if (leafy) {
        g.computeBoundingBox();
        const cy = g.boundingBox.min.y * 0.6 + g.boundingBox.max.y * 0.4, p = g.attributes.position, n = g.attributes.normal;
        for (let i = 0; i < p.count; i++) { v3.set(p.getX(i), (p.getY(i) - cy) * 0.8, p.getZ(i)).normalize(); v3.y += 0.35; v3.normalize(); n.setXYZ(i, v3.x, v3.y, v3.z); }
      }
      out.push({ g, m: EM[m.material.name], leafy });
    });
    return out;
  });

  // 双面材质会把背面的法线翻过去，树叶不需要
  for (const k of ['e_leaf', 'e_leaf2', 'e_needle', 'e_maple']) {
    EM[k].onBeforeCompile = (sh) => { sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_begin>', THREE.ShaderChunk.normal_fragment_begin.replace('float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;', 'float faceDirection = 1.0;')); };
    EM[k].customProgramCacheKey = () => 'estate-leaf';
  }

  // 远处的树：正面拍一张，贴在两片十字交叉的面上
  function shoot(k) {
    const sc = new THREE.Scene(), box = new THREE.Box3();
    for (const { g, m, leafy } of parts[k]) {
      const mm = new THREE.MeshLambertMaterial({ color: m.color, side: THREE.DoubleSide });
      if (leafy) mm.color.multiplyScalar(1.45);
      sc.add(new THREE.Mesh(g, mm));
      box.union(new THREE.Box3().setFromBufferAttribute(g.attributes.position));
    }
    const w = Math.max(-box.min.x, box.max.x, -box.min.z, box.max.z), h = box.max.y;
    sc.add(new THREE.HemisphereLight(0xffffff, 0x4a5038, 2.1));
    const l = new THREE.DirectionalLight(0xffffff, 1.7); l.position.set(-0.5, 1.4, 0.9); sc.add(l);
    const cam = new THREE.OrthographicCamera(-w, w, h, 0, 0.1, 80);
    cam.position.set(0, 0, 40);
    const rt = new THREE.WebGLRenderTarget(256, 512, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, samples: 4 });
    const cc = renderer.getClearColor(new THREE.Color()), ca = renderer.getClearAlpha();
    const leafCol = parts[k].find((p) => p.leafy).m.color;
    renderer.setClearColor(leafCol, 0);
    renderer.setRenderTarget(rt); renderer.clear(); renderer.render(sc, cam); renderer.setRenderTarget(null);
    renderer.setClearColor(cc, ca);
    return { rt, w, h };
  }
  const far = [];
  for (let k = 0; k < parts.length; k++) {
    if (k === 7) continue;                                 // 灌木只在近处出现
    const { rt, w, h } = shoot(k);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute([-w, 0, 0, w, 0, 0, w, h, 0, -w, h, 0, 0, 0, -w, 0, 0, w, 0, h, w, 0, h, -w], 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1, 0, 1], 2));
    g.setAttribute('normal', new THREE.Float32BufferAttribute([-.5, .7, 0, .5, .7, 0, .4, 1, 0, -.4, 1, 0, 0, .7, -.5, 0, .7, .5, 0, 1, .4, 0, 1, -.4], 3));
    g.setIndex([0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7]);
    const m = std('山林叶远', { map: rt.texture, alphaTest: 0.32, side: THREE.DoubleSide, roughness: 1, envMapIntensity: 0.7 });
    m.onBeforeCompile = (sh) => {
      sh.uniforms.eCam = camP; sh.uniforms.eR = nearR;
      sh.vertexShader = 'uniform vec3 eCam; uniform float eR;\n' + sh.vertexShader.replace('#include <begin_vertex>',
        '#include <begin_vertex>\n if (distance(vec3(modelMatrix * instanceMatrix * vec4(0., 0., 0., 1.)).xz, eCam.xz) < eR) transformed = vec3(0.);');
      sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_begin>', THREE.ShaderChunk.normal_fragment_begin.replace('float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;', 'float faceDirection = 1.0;'));
    };
    m.customProgramCacheKey = () => 'estate-far';
    const ids = [];
    for (let i = 0; i < T.n; i++) if (tk[i] === k) ids.push(i);
    const im = new THREE.InstancedMesh(g, m, ids.length);
    ids.forEach((i, n) => { im.setMatrixAt(n, matrixOf(i)); im.setColorAt(n, tintOf(i)); });
    im.frustumCulled = false; im.userData.noAO = true;
    group.add(im); far.push(im);
  }

  // 近处的树
  const CAP = [240, 240, 240, 240, 240, 240, 40, 320];
  const nearSets = parts.map((ps, k) => ps.map(({ g, m, leafy }) => {
    const im = new THREE.InstancedMesh(g, m, CAP[k]);
    im.count = 0; im.frustumCulled = false; im.castShadow = true; im.receiveShadow = true;
    im.userData.leafy = leafy;
    im.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(CAP[k] * 3).fill(1), 3);
    group.add(im);
    return im;
  }));

  // ---- 草丛 ----
  const G = D.grass, gxy = new Int16Array(bytes(G.xy).buffer), gs = bytes(G.s), gcells = new Map();
  for (let i = 0; i < G.n; i++) {
    const c = Math.floor(gxy[i * 2] / 2000) + ',' + Math.floor(gxy[i * 2 + 1] / 2000);
    if (!gcells.has(c)) gcells.set(c, []);
    gcells.get(c).push(i);
  }
  const blades = new THREE.BufferGeometry();
  {
    const p = [], n = [];
    for (let b = 0; b < 26; b++) {
      const a = b * 2.399, r = 0.33 * Math.sqrt((b + 0.5) / 26), h = 0.12 + 0.19 * ((b * 37 % 26) / 26), d = b * 1.7, w = 0.011;
      const x = r * Math.cos(a), z = r * Math.sin(a), sx = -Math.sin(d) * w, sz = Math.cos(d) * w, tx = x + Math.cos(d) * h * 0.45, tz = z + Math.sin(d) * h * 0.45;
      p.push(x - sx, 0, z - sz, x + sx, 0, z + sz, tx, h, tz);
      for (let k = 0; k < 3; k++) n.push(0, 1, 0);
    }
    blades.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
    blades.setAttribute('normal', new THREE.Float32BufferAttribute(n, 3));
  }
  const grassMat = std('山林叶草', { color: 0x5c6e33, roughness: 1, side: THREE.DoubleSide, envMapIntensity: 0.7 });
  grassMat.onBeforeCompile = EM.e_leaf.onBeforeCompile; grassMat.customProgramCacheKey = () => 'estate-leaf';
  const grass = new THREE.InstancedMesh(blades, grassMat, 7000);
  grass.count = 0; grass.frustumCulled = false; grass.receiveShadow = true; grass.userData.noAO = true;
  group.add(grass);

  function around(map, size, x, y, r, fn) {
    for (let i = Math.floor((x - r) / size); i <= Math.floor((x + r) / size); i++) {
      for (let j = Math.floor((y - r) / size); j <= Math.floor((y + r) / size); j++) for (const k of map.get(i + ',' + j) || []) fn(k);
    }
  }
  function refresh(x, y) {
    camP.value.set(x, 0, -y);
    const n = CAP.map(() => 0);
    let over = Infinity;                                    // 装不下时把半径缩到装得下为止
    const list = CAP.map(() => []);
    around(cells, CELL, x, y, NEAR, (i) => { const d = Math.hypot(X[i] - x, Y[i] - y); if (d < NEAR) list[tk[i]].push([d, i]); });
    list.forEach((l, k) => { l.sort((a, b) => a[0] - b[0]); if (l.length > CAP[k] && k !== 7) over = Math.min(over, l[CAP[k]][0]); });
    nearR.value = Math.min(NEAR, over);
    list.forEach((l, k) => {
      for (const [d, i] of l) {
        if (n[k] >= CAP[k] || d >= nearR.value) break;
        for (const im of nearSets[k]) { im.setMatrixAt(n[k], matrixOf(i)); if (im.userData.leafy) im.setColorAt(n[k], tintOf(i)); }
        n[k]++;
      }
      for (const im of nearSets[k]) { im.count = n[k]; im.instanceMatrix.needsUpdate = true; im.instanceColor.needsUpdate = true; }
    });
    let c = 0;
    around(gcells, 20, x, y, GRASS, (i) => {
      const gx = gxy[i * 2] / 100, gy = gxy[i * 2 + 1] / 100, d = Math.hypot(gx - x, gy - y);
      if (d > GRASS || c >= 7000) return;
      const s = gs[i] / 100 * Math.min(1, (GRASS - d) / 10 + 0.1);
      grass.setMatrixAt(c, mat4.compose(v3.set(gx, groundAt(gx, gy) - 0.02, -gy), q4.setFromAxisAngle(up, i * 2.4), s3.setScalar(s)));
      grass.setColorAt(c, tintOf(i)); c++;
    });
    grass.count = c; grass.instanceMatrix.needsUpdate = true;
    if (grass.instanceColor) grass.instanceColor.needsUpdate = true;
  }

  let last = null;
  const outside = (x, y, m = 0) => x < site[0] - m || x > site[2] + m || y < site[1] - m || y > site[3] + m;
  function update(camera, { cut = 'all', dt = 0 } = {}) {
    const cutting = cut !== 'all';
    group.visible = !cutting; plate.visible = cutting;
    nrm.offset.x += dt * 0.012; nrm.offset.y += dt * 0.008;
    const x = camera.position.x, y = -camera.position.z;
    if (last && Math.hypot(last[0] - x, last[1] - y) < MOVE) return false;
    last = [x, y];
    refresh(x, y);
    return true;
  }

  function addCars(soft) {
    for (const c of D.cars) {
      const id = (/V-0\d/.exec(c.src) || [])[0];
      let src = null;
      soft.traverse((o) => { if (!src && o.name && o.name.startsWith(id)) src = o; });
      if (!src) continue;
      const g = new THREE.Group(), copy = src.clone();
      g.add(copy); g.rotation.y = c.r; g.position.copy(B2T(...c.p));
      g.updateMatrixWorld(true);
      g.traverse((o) => { if (o.isMesh) colliders.push(o); });
      group.add(g);
    }
  }

  // ---- 位置名称和小地图 ----
  function placeAt(x, y) {
    let best = null, bd = 1e9;
    for (const f of D.facilities) {
      const w = f.size[0] ? f.size[0] / 2 + 8 : f.id === 'F06' ? 32 : 12, d = f.size[1] ? f.size[1] / 2 + 8 : f.id === 'F06' ? 34 : 24;
      if (Math.abs(x - f.at[0]) > w || Math.abs(y - f.at[1]) > d) continue;
      const e = Math.hypot(x - f.at[0], y - f.at[1]);
      if (e < bd) { bd = e; best = f; }
    }
    return best;
  }
  const VIEW = [-215, -350, 285, 190];
  function drawMap(g, W, H2, camera, here) {
    const sc = Math.min(W / (VIEW[2] - VIEW[0]), H2 / (VIEW[3] - VIEW[1]));
    const ox = (W - (VIEW[2] - VIEW[0]) * sc) / 2, oy = (H2 - (VIEW[3] - VIEW[1]) * sc) / 2;
    const PX = (x) => ox + (x - VIEW[0]) * sc, PY = (y) => H2 - oy - (y - VIEW[1]) * sc;
    g.fillStyle = '#6f8a57'; g.fillRect(0, 0, W, H2);
    g.fillStyle = '#86a068'; g.fillRect(PX(D.tea[0]), PY(D.tea[3]), (D.tea[2] - D.tea[0]) * sc, (D.tea[3] - D.tea[1]) * sc);
    g.fillStyle = '#5f9fb8'; g.beginPath();
    D.shore.forEach(([x, y], i) => (i ? g.lineTo(PX(x), PY(y)) : g.moveTo(PX(x), PY(y))));
    g.closePath(); g.fill();
    g.lineCap = 'round'; g.lineJoin = 'round';
    for (const p of D.paths) {
      g.strokeStyle = p.m === 'asphalt' ? '#44464a' : '#e6dcc4'; g.lineWidth = p.w > 3 ? 2.6 : 1.3;
      g.beginPath(); p.p.forEach(([x, y], i) => (i ? g.lineTo(PX(x), PY(y)) : g.moveTo(PX(x), PY(y)))); g.stroke();
    }
    g.strokeStyle = '#8a5a34'; g.lineWidth = 2; g.beginPath(); g.moveTo(PX(15), PY(-89)); g.lineTo(PX(15), PY(-140)); g.stroke();
    g.fillStyle = '#cfc6b2'; for (const [x, y] of D.neighbors) g.fillRect(PX(x - 11), PY(y + 8), 22 * sc, 16 * sc);
    g.fillStyle = '#d9743f'; g.fillRect(PX(site[0]), PY(site[3]), (site[2] - site[0]) * sc, (site[3] - site[1]) * sc);
    g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '700 10px "Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif';
    D.facilities.forEach((f, i) => {
      g.beginPath(); g.arc(PX(f.at[0]), PY(f.at[1]), 7.5, 0, 7); g.fillStyle = here === f ? '#ffd9a8' : '#f6efe0'; g.fill();
      g.strokeStyle = '#1c1a18'; g.lineWidth = 1; g.stroke(); g.fillStyle = '#1c1a18'; g.fillText(String(i + 1), PX(f.at[0]), PY(f.at[1]) + 0.5);
    });
    const d = camera.getWorldDirection(new THREE.Vector3());
    g.save(); g.translate(PX(camera.position.x), PY(-camera.position.z)); g.rotate(Math.atan2(d.x, -d.z));
    g.fillStyle = '#ffb45e'; g.strokeStyle = '#1c1a18'; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(0, -8); g.lineTo(6, 6); g.lineTo(0, 3); g.lineTo(-6, 6); g.closePath(); g.fill(); g.stroke(); g.restore();
    return { inv: (px, py) => [VIEW[0] + (px - ox) / sc, VIEW[1] + (H2 - oy - py) / sc] };
  }

  return { group, far, update, outside, addCars, placeAt, drawMap, groundAt, facilities: D.facilities,
    bounds: [-250, 290, -200, 385] };
}

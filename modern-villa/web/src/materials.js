// 材质库：按 Blender 导出的材质键名，换成网页端的写实材质。
// 模型的贴图坐标单位是米，所以每张贴图用 repeat = 1 / 贴图代表的实际尺寸 来平铺。
import * as THREE from 'three';

function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// 可无缝平铺的分形噪声，返回 0..1
export function fbm(size, seed, baseCells = 4, octaves = 5) {
  const out = new Float32Array(size * size);
  let amp = 1, total = 0;
  for (let o = 0; o < octaves; o++) {
    const cells = baseCells << o;
    if (cells > size) break;
    const rnd = mulberry32(seed + o * 101);
    const lat = new Float32Array(cells * cells);
    for (let i = 0; i < lat.length; i++) lat[i] = rnd();
    for (let y = 0; y < size; y++) {
      const fy = (y / size) * cells, y0 = Math.floor(fy), ty = fy - y0;
      const sy = ty * ty * (3 - 2 * ty), y1 = (y0 + 1) % cells;
      for (let x = 0; x < size; x++) {
        const fx = (x / size) * cells, x0 = Math.floor(fx), tx = fx - x0;
        const sx = tx * tx * (3 - 2 * tx), x1 = (x0 + 1) % cells;
        const a = lat[y0 * cells + x0], b = lat[y0 * cells + x1];
        const c = lat[y1 * cells + x0], d = lat[y1 * cells + x1];
        out[y * size + x] += amp * (a + (b - a) * sx + (c - a + (a - b - c + d) * sx) * sy);
      }
    }
    total += amp; amp *= 0.5;
  }
  for (let i = 0; i < out.length; i++) out[i] /= total;
  return out;
}

function canvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c;
}

// 两色噪声底
function speckle(c, c1, c2, seed, cells = 4, contrast = 1) {
  const ctx = c.getContext('2d');
  const size = c.width;
  const n = fbm(size, seed, cells);
  const img = ctx.createImageData(c.width, c.height);
  for (let y = 0; y < c.height; y++) {
    for (let x = 0; x < c.width; x++) {
      let t = n[(y % size) * size + x];
      t = Math.min(1, Math.max(0, (t - 0.5) * contrast + 0.5));
      const i = (y * c.width + x) * 4;
      img.data[i] = c1[0] + (c2[0] - c1[0]) * t;
      img.data[i + 1] = c1[1] + (c2[1] - c1[1]) * t;
      img.data[i + 2] = c1[2] + (c2[2] - c1[2]) * t;
      img.data[i + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  return ctx;
}

export function tiled(c, sizeM, renderer) { return texture(c, sizeM, renderer); }

function texture(c, sizeM, renderer) {
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  t.repeat.set(1 / sizeM[0], 1 / sizeM[1]);
  t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  return t;
}

// 清水混凝土：1.8 × 0.825 m 一块模板，分缝 + 6 个拉杆孔
function concreteTex(seed) {
  const c = canvas(1024, 512);
  const ctx = speckle(c, [132, 131, 127], [158, 156, 151], seed, 3, 1.3);
  ctx.strokeStyle = 'rgba(40,40,40,0.55)'; ctx.lineWidth = 3;
  ctx.strokeRect(0, 0, 1024, 512);
  ctx.fillStyle = 'rgba(35,35,35,0.7)';
  for (const u of [1 / 6, 3 / 6, 5 / 6]) for (const v of [0.25, 0.75]) {
    ctx.beginPath(); ctx.arc(u * 1024, v * 512, 9, 0, Math.PI * 2); ctx.fill();
  }
  return c;
}

// 木纹。along = 纹理方向（'u' 或 'v'），strips = 垂直于纹理方向分成几条板
function woodTex(seed, c1, c2, strips, along, gap = 0.35) {
  const c = canvas(512, 512);
  const ctx = c.getContext('2d');
  const rnd = mulberry32(seed);
  const sw = 512 / strips;
  for (let s = 0; s < strips; s++) {
    const t = rnd();
    const col = [0, 1, 2].map(i => Math.round(c1[i] + (c2[i] - c1[i]) * t));
    ctx.fillStyle = `rgb(${col})`;
    if (along === 'v') ctx.fillRect(s * sw, 0, sw + 1, 512); else ctx.fillRect(0, s * sw, 512, sw + 1);
    for (let k = 0; k < 26; k++) {           // 木纹线
      const p = s * sw + rnd() * sw, dark = rnd() < 0.6;
      ctx.strokeStyle = dark ? `rgba(30,15,5,${0.05 + rnd() * 0.12})` : `rgba(255,235,200,${0.04 + rnd() * 0.08})`;
      ctx.lineWidth = 0.6 + rnd() * 1.6;
      ctx.beginPath();
      const ph = rnd() * 6.28, am = rnd() * 2.2;
      for (let q = 0; q <= 512; q += 16) {
        const o = p + Math.sin(q / 512 * 6.28 + ph) * am;
        if (along === 'v') q === 0 ? ctx.moveTo(o, q) : ctx.lineTo(o, q);
        else q === 0 ? ctx.moveTo(q, o) : ctx.lineTo(q, o);
      }
      ctx.stroke();
    }
    ctx.fillStyle = `rgba(20,10,4,${gap})`;
    if (along === 'v') ctx.fillRect(s * sw, 0, 1.5, 512); else ctx.fillRect(0, s * sw, 512, 1.5);
    if (along === 'u') {                      // 地板的端头缝，每条错开
      const j = rnd() * 512;
      ctx.fillRect(j, s * sw, 1.5, sw);
    }
  }
  return c;
}

function gridTex(seed, c1, c2, nx, ny, line = 'rgba(60,58,54,0.6)', lw = 3, cells = 3) {
  const c = canvas(512, 512);
  const ctx = speckle(c, c1, c2, seed, cells);
  ctx.strokeStyle = line; ctx.lineWidth = lw;
  for (let i = 0; i <= nx; i++) { ctx.beginPath(); ctx.moveTo(i * 512 / nx, 0); ctx.lineTo(i * 512 / nx, 512); ctx.stroke(); }
  for (let j = 0; j <= ny; j++) { ctx.beginPath(); ctx.moveTo(0, j * 512 / ny); ctx.lineTo(512, j * 512 / ny); ctx.stroke(); }
  return c;
}

export function plainTex(seed, c1, c2, cells = 32, contrast = 1.6) {
  const c = canvas(256, 256);
  speckle(c, c1, c2, seed, cells, contrast);
  return c;
}

export function buildMaterials(renderer) {
  const T = (c, size) => texture(c, size, renderer);
  const std = (o) => new THREE.MeshStandardMaterial(o);
  const M = {};

  const conc = T(concreteTex(11), [1.8, 0.825]);
  M.concrete = std({ map: conc, bumpMap: conc, bumpScale: 0.6, roughness: 0.78 });
  const board = T(gridTex(12, [120, 119, 115], [148, 146, 141], 0, 8, 'rgba(50,50,48,0.5)', 2), [2.4, 1.6]);
  M.concrete_board = std({ map: board, bumpMap: board, bumpScale: 0.8, roughness: 0.8 });
  M.timber = std({ map: T(woodTex(21, [150, 96, 52], [186, 128, 76], 8, 'v'), [0.96, 2.4]), roughness: 0.55 });
  M.walnut = std({ map: T(woodTex(22, [78, 46, 26], [112, 70, 42], 4, 'v', 0.15), [1.2, 1.8]), roughness: 0.42 });
  M.floor = std({ map: T(woodTex(23, [196, 176, 148], [218, 200, 172], 8, 'u', 0.22), [2.4, 1.2]), roughness: 0.5 });
  M.oak = std({ map: T(woodTex(42, [176, 140, 98], [198, 162, 118], 2, 'v', 0.5), [1.2, 2.4]), roughness: 0.5 });
  const deck = T(woodTex(24, [140, 98, 62], [172, 126, 84], 8, 'u', 0.6), [2.4, 1.12]);
  M.deck = std({ map: deck, bumpMap: deck, bumpScale: 0.5, roughness: 0.7 });
  const tile = T(gridTex(25, [176, 172, 164], [196, 192, 184], 1, 1, 'rgba(90,88,84,0.7)', 4), [1.2, 1.2]);
  M.tile = std({ map: tile, roughness: 0.28 });
  M.stone = std({ map: T(plainTex(26, [170, 166, 158], [192, 188, 180], 6, 1.2), [1.5, 1.5]), roughness: 0.5 });
  M.coping = std({ map: T(plainTex(27, [196, 192, 184], [214, 210, 202], 6, 1.2), [1.5, 1.5]), roughness: 0.55 });
  M.plinth = std({ map: T(plainTex(28, [58, 58, 60], [78, 78, 80], 8, 1.4), [1.5, 1.5]), roughness: 0.5 });
  const lawn = T(plainTex(29, [58, 96, 40], [92, 132, 58], 48, 1.8), [3, 3]);
  M.lawn = std({ map: lawn, bumpMap: lawn, bumpScale: 0.8, roughness: 0.95 });
  M.hedge = std({ map: T(plainTex(30, [34, 70, 28], [66, 108, 44], 40, 2), [1, 1]), roughness: 0.9 });
  const gravel = T(plainTex(31, [110, 106, 100], [168, 164, 156], 64, 2.4), [1.2, 1.2]);
  M.gravel = std({ map: gravel, bumpMap: gravel, bumpScale: 1, roughness: 0.95 });
  M.asphalt = std({ map: T(plainTex(32, [52, 52, 54], [74, 74, 76], 64, 2), [2, 2]), roughness: 0.9 });
  M.epoxy = std({ map: T(plainTex(33, [118, 122, 126], [136, 140, 144], 4, 1), [4, 4]), roughness: 0.18 });
  M.rubber = std({ map: T(plainTex(34, [34, 34, 36], [50, 50, 52], 64, 2), [1, 1]), roughness: 0.85 });
  M.carpet = std({ map: T(plainTex(35, [44, 48, 62], [60, 66, 84], 64, 2), [0.8, 0.8]), roughness: 1 });
  M.rug = std({ map: T(plainTex(36, [196, 190, 176], [220, 214, 200], 64, 2), [0.8, 0.8]), roughness: 1 });
  M.fabric = std({ map: T(plainTex(37, [186, 180, 168], [206, 200, 188], 64, 2), [0.5, 0.5]), roughness: 0.95 });
  M.linen = std({ map: T(plainTex(38, [226, 222, 214], [240, 236, 228], 64, 1.5), [0.5, 0.5]), roughness: 0.95 });
  M.leather = std({ map: T(plainTex(39, [150, 92, 52], [172, 110, 64], 16, 1.2), [0.6, 0.6]), roughness: 0.5 });
  M.tatami = std({ map: T(gridTex(40, [178, 176, 120], [198, 194, 138], 0, 64, 'rgba(90,90,50,0.25)', 1, 16), [0.9, 0.9]), roughness: 0.85 });
  M.pool_tile = std({ map: T(gridTex(41, [118, 196, 214], [150, 220, 232], 8, 8, 'rgba(230,245,250,0.7)', 2, 8), [0.8, 0.8]), roughness: 0.25 });

  M.plaster = std({ color: 0xebe7dd, roughness: 0.9 });
  const sw = T(gridTex(43, [186, 176, 158], [202, 192, 174], 1, 1, 'rgba(120,114,104,0.45)', 2, 3), [1.2, 2.4]);
  M.stonewall = std({ map: sw, roughness: 0.4 });
  const sf = T(gridTex(44, [176, 166, 150], [192, 182, 164], 1, 1, 'rgba(120,114,104,0.45)', 2, 3), [1.2, 0.6]);
  M.stonefloor = std({ map: sf, roughness: 0.65 });
  M.darkstone = std({ map: T(plainTex(45, [44, 43, 42], [70, 68, 65], 6, 1.4), [1.5, 1.5]), roughness: 0.3 });
  M.heri = std({ color: 0x1c2420, roughness: 0.9 });
  M.lacquer = std({ color: 0xe6e5e1, roughness: 0.35 });
  M.ceramic = std({ color: 0xf4f3f0, roughness: 0.08 });
  M.screen = std({ color: 0xdedede, roughness: 0.95 });
  M.carcass = std({ color: 0x2b1c13, roughness: 0.7 });
  M.metal = std({ color: 0x1a1b1e, metalness: 0.9, roughness: 0.42 });
  M.blackglass = std({ color: 0x070709, metalness: 0.2, roughness: 0.06 });
  // 网页端没有真实镜面反射，做成偏灰的柔和反光，免得照出一片天空
  M.mirror = std({ color: 0xa9aeac, metalness: 0.65, roughness: 0.22, envMapIntensity: 0.55 });
  M.pot = std({ color: 0x2c2c2b, roughness: 0.6 });
  M.soil = std({ color: 0x1c140f, roughness: 1 });
  M.bark = std({ color: 0x4a3524, roughness: 0.9 });
  M.leaf = std({ color: 0x3f7a2c, roughness: 0.5, side: THREE.DoubleSide });

  M.glass = new THREE.MeshStandardMaterial({
    color: 0x9fb4b8, metalness: 0.9, roughness: 0.03, transparent: true, opacity: 0.2,
    depthWrite: false, envMapIntensity: 2.2,
  });
  M.water = new THREE.MeshStandardMaterial({
    color: 0x58bcd2, metalness: 0.3, roughness: 0.06, transparent: true, opacity: 0.62,
    depthWrite: false, envMapIntensity: 1.6,
  });
  M.glow = std({ color: 0xfff0d8, emissive: 0xffc98a, emissiveIntensity: 2.2 });
  M.downlight = std({ color: 0xfff0d8, emissive: 0xffd9a8, emissiveIntensity: 3.5 });
  M.striplight = std({ color: 0xfff6ea, emissive: 0xfff0dc, emissiveIntensity: 2.6 });
  M.cove = std({ color: 0xffe9c8, emissive: 0xffc27a, emissiveIntensity: 2.4 });

  for (const [k, m] of Object.entries(M)) m.name = k;
  return M;
}

// 这些材质不投影、不参与碰撞
export const NO_SHADOW = new Set(['glass', 'water', 'glow', 'downlight', 'striplight', 'cove']);

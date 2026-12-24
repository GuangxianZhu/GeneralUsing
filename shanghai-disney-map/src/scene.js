// 3D 场景：真实地形轮廓 + 程序化建筑。单位米，X 向东，Z 向南，Y 向上。
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { ll } from './data.js';

let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const C = c => new THREE.Color(c);
const unq = p => { const r = []; for (let i = 0; i < p.length; i += 2) r.push([p[i] / 10, p[i + 1] / 10]); if (r.length > 1 && r[0][0] === r.at(-1)[0] && r[0][1] === r.at(-1)[1]) r.pop(); return r; };
const area = p => { let s = 0; for (let i = 0, j = p.length - 1; i < p.length; j = i++) s += p[j][0] * p[i][1] - p[i][0] * p[j][1]; return s / 2; };
const cen = p => { let x = 0, y = 0; for (const q of p) { x += q[0]; y += q[1]; } return [x / p.length, y / p.length]; };
export const inPoly = (x, y, p) => { let r = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) if ((p[i][1] > y) !== (p[j][1] > y) && x < (p[j][0] - p[i][0]) * (y - p[i][1]) / (p[j][1] - p[i][1]) + p[i][0]) r = !r; return r; };
const shape = (p, holes = []) => { const s = new THREE.Shape(p.map(q => new THREE.Vector2(...q))); for (const h of holes) s.holes.push(new THREE.Path(h.map(q => new THREE.Vector2(...q)))); return s; };

function paint(g, col, vary = 0) {
  g = g.index ? g.toNonIndexed() : g; const n = g.attributes.position.count, a = new Float32Array(n * 3), c = C(col), k = 1 + (rnd() - .5) * vary;
  for (let i = 0; i < n; i++) { a[i * 3] = c.r * k; a[i * 3 + 1] = c.g * k; a[i * 3 + 2] = c.b * k; }
  g.setAttribute('color', new THREE.BufferAttribute(a, 3)); if (!g.attributes.normal) g.computeVertexNormals(); return g;
}
const at = (g, x, y, z, ry = 0) => { if (ry) g.rotateY(ry); return g.translate(x, y, z); };
const cyl = (r1, r2, h, s = 14) => new THREE.CylinderGeometry(r1, r2, h, s).translate(0, h / 2, 0);
const cone = (r, h, s = 14) => new THREE.ConeGeometry(r, h, s).translate(0, h / 2, 0);
const box = (w, h, d) => new THREE.BoxGeometry(w, h, d).translate(0, h / 2, 0);
const flat = (p, y, holes) => new THREE.ShapeGeometry(shape(p, holes)).rotateX(-Math.PI / 2).translate(0, y, 0);
const slab = (p, h, y = 0, holes) => new THREE.ExtrudeGeometry(shape(p, holes), { depth: h, bevelEnabled: false }).rotateX(-Math.PI / 2).translate(0, y, 0);

function canvasTex(w, h, draw, repeat = true) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d', { willReadFrequently: true }), w, h);
  const t = new THREE.CanvasTexture(c); if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4; return t;
}
const noise2 = (x, y) => { const h = (i, j) => { const s = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return s - Math.floor(s); }, i = Math.floor(x), j = Math.floor(y), f = x - i, g = y - j, u = f * f * (3 - 2 * f), v = g * g * (3 - 2 * g); return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v; };
const fbm = (x, y) => noise2(x, y) * .5 + noise2(x * 2.1, y * 2.1) * .3 + noise2(x * 4.3, y * 4.3) * .2;

// 各园区的墙面和屋顶配色
const STYLE = {
  mickey: [['#e8d3b0', '#d9a78b', '#c9d3c0', '#e6dccb', '#c98f7a'], ['#7d4a3a', '#4f6a6d', '#6b4b3f'], 9],
  garden: [['#e7dcc6', '#d9c7a4'], ['#5d7480', '#7a5648'], 7],
  fantasy: [['#e6d9bf', '#d6c19a', '#cdb79a', '#dfd3c4'], ['#46627a', '#7b4a3c', '#58667a', '#6d5a46'], 8],
  zoo: [['#d9bd8f', '#c9a878', '#b9c4c6'], ['#8d6f4f', '#5f7f86'], 14],
  cove: [['#e9dcc0', '#d8b98c', '#cfa77c', '#e2cfae'], ['#a4552f', '#8f4a2c', '#b0683d'], 10],
  isle: [['#b59672', '#a3845f', '#94775a'], ['#7d6a45', '#6b5a3b'], 9],
  tomorrow: [['#d5dde2', '#c3cdd4', '#e4e9ec'], ['#8fa3b0', '#6f8797', '#a9b8c2'], 11],
  toy: [['#e3b74f', '#cf5a4a', '#5a8fc4', '#e8dcc0'], ['#c2473c', '#3f74b0', '#d99a35'], 7],
  town: [['#a86f58', '#8c6656', '#cbbba4', '#b7a58e'], ['#4c5257', '#5c4a42'], 10],
};
const ZONES = [['mickey', 215, -190], ['garden', 120, -110], ['garden', 190, 0], ['fantasy', -60, 200], ['fantasy', -120, 30], ['fantasy', -200, 120], ['fantasy', 90, 50], ['zoo', 20, 315],
  ['cove', 280, 225], ['cove', 400, 190], ['isle', 420, 0], ['isle', 320, -80], ['isle', 500, 60], ['tomorrow', -250, -200], ['tomorrow', -90, -100], ['toy', -280, 0], ['town', 120, -350], ['town', 180, -420], ['town', 30, -290], ['town', 340, -380]];
const zoneOf = (x, y) => { let b, d = 1e9; for (const z of ZONES) { const q = Math.hypot(x - z[1], y - z[2]); if (q < d) { d = q; b = z[0]; } } return b; };
const PATHC = { mickey: '#b98f7b', garden: '#c3ab8c', fantasy: '#b7a084', zoo: '#a9a49b', cove: '#b59a72', isle: '#a58b68', tomorrow: '#9aa5ad', toy: '#c39a72', town: '#a69a8c' };

export function buildScene(P, nav, { mobile }) {
  const scene = new THREE.Scene(), anim = [], U = { t: { value: 0 }, night: { value: 0 } };
  scene.fog = new THREE.Fog('#cfdbe4', 950, 2300);

  // ---------- 天空 ----------
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { top: { value: C('#3f7fc4') }, hor: { value: C('#cfdfe8') }, sunC: { value: C('#fff3d6') }, sunD: { value: new THREE.Vector3(0, 1, 0) }, night: U.night, t: U.t },
    vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: `uniform vec3 top,hor,sunC,sunD;uniform float night,t;varying vec3 d;
      float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
      float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
      void main(){vec3 v=normalize(d);float y=max(v.y,0.);vec3 c=mix(hor,top,pow(y,.55));
      float s=max(dot(v,normalize(sunD)),0.);c+=sunC*(pow(s,900.)*3.+pow(s,12.)*.22)*(1.-night);
      if(v.y>.02){vec2 q=v.xz/(v.y+.12)*1.6+t*.004;float f=n(q)*.5+n(q*2.1)*.3+n(q*4.3)*.2;c=mix(c,mix(hor*1.12,vec3(1.),.35*(1.-night)),smoothstep(.52,.8,f)*.65*smoothstep(.02,.2,v.y)*(1.-night*.8));
      vec2 g=floor(v.xz/(v.y+.4)*180.);c+=night*step(.9975,h(g))*.7;}
      gl_FragColor=vec4(c,1.);}`,
  });
  const sky = new THREE.Mesh(new THREE.SphereGeometry(3000, 32, 20), skyMat); sky.frustumCulled = false; scene.add(sky);

  // ---------- 地面贴图：铺装、草地、道路一次画好 ----------
  const X0 = -480, Y0 = -560, W = 1440, H = 1030, S = (mobile ? 2560 : 4096) / W;
  const groundTex = canvasTex(Math.round(W * S), Math.round(H * S), (g, w, h) => {
    const X = x => (x - X0) * S, Y = y => h - (y - Y0) * S;
    const poly = (p, c) => { g.beginPath(); p.forEach((q, i) => g[i ? 'lineTo' : 'moveTo'](X(q[0]), Y(q[1]))); g.closePath(); g.fillStyle = c; g.fill(); };
    const line = (p, c, wd) => { g.beginPath(); p.forEach((q, i) => g[i ? 'lineTo' : 'moveTo'](X(q[0]), Y(q[1]))); g.strokeStyle = c; g.lineWidth = wd * S; g.lineCap = g.lineJoin = 'round'; g.stroke(); };
    g.fillStyle = '#72805a'; g.fillRect(0, 0, w, h);
    poly([[-330, -300], [-100, -330], [20, -400], [260, -480], [420, -420], [480, -200], [640, -80], [640, 220], [430, 330], [130, 440], [-100, 420], [-300, 250], [-400, 60], [-430, -180]], '#96917f');
    for (const o of P.path) if (['service', 'tertiary', 'trunk'].includes(o.k)) line(unq(o.p), '#5c5e60', o.k === 'service' ? 6 : 12);
    for (const o of P.parking) poly(unq(o.p), '#6a6c6e');
    const ped = P.path.filter(o => o.k === 'pedestrian');
    for (const [wd, al] of [[27, .3], [23, .4], [19, .5]]) { g.globalAlpha = al; for (const o of ped) { const p = unq(o.p); line(p, PATHC[zoneOf(...cen(p))], wd); } } g.globalAlpha = 1;
    for (const o of ped) { const p = unq(o.p), c = cen(p); line(p, PATHC[zoneOf(...c)], 13); }
    for (const o of P.plaza) poly(unq(o.p), '#c9a77c');
    for (const o of P.path) if (['footway', 'path', 'steps'].includes(o.k)) line(unq(o.p), '#b3a186', 3);
    for (const [k, c] of [['grass', '#6d8a45'], ['forest', '#48622f'], ['garden', '#5d7a3c'], ['sand', '#d8c493'], ['rock', '#857a6c']]) for (const o of P[k]) { poly(unq(o.p), c); }
    for (const o of P.water) { line([...unq(o.p), unq(o.p)[0]], '#8b8574', 2.4); poly(unq(o.p), '#2c4a48'); for (const q of o.h || []) poly(unq(q), '#5d7a3c'); }
    for (const o of P.sand) poly(unq(o.p), '#d8c493');
    const im = g.getImageData(0, 0, w, h), d = im.data;      // 颗粒和大块明暗，避免一片死色
    for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4) { const k = .86 + (((x * 7919 + y * 104729) ^ (x * y)) % 97) / 97 * .13 + Math.sin(x * .011 + Math.sin(y * .017) * 2) * .035 + Math.sin(y * .013) * .03; d[i] *= k; d[i + 1] *= k; d[i + 2] *= k; }
    g.putImageData(im, 0, 0);
  }, false);
  groundTex.colorSpace = THREE.SRGBColorSpace; groundTex.anisotropy = 8;
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(W, H).rotateX(-Math.PI / 2).translate(X0 + W / 2, 0, -(Y0 + H / 2)), new THREE.MeshStandardMaterial({ map: groundTex, roughness: .93 })); ground.receiveShadow = true; scene.add(ground);
  scene.add(new THREE.Mesh(new THREE.CircleGeometry(2900, 48).rotateX(-Math.PI / 2).translate(0, -1.2, 0), new THREE.MeshStandardMaterial({ color: '#66734f', roughness: 1 })));

  // ---------- 水面 ----------
  const waterN = canvasTex(256, 256, (g, w, h) => {
    const im = g.createImageData(w, h), T = Math.PI * 2 / w, f = (x, y) => Math.sin((x * 3 + y * 2) * T) + Math.sin((x * -5 + y * 4) * T + 1) * .7 + Math.sin((x * 9 + y * 7) * T + 2) * .4 + Math.sin((x * -13 + y * 11) * T) * .3 + Math.sin((x * 17 - y * 19) * T) * .2;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (y * w + x) * 4, a = f(x + 1, y) - f(x, y), b = f(x, y + 1) - f(x, y); im.data[i] = 128 - a * 120; im.data[i + 1] = 128 - b * 120; im.data[i + 2] = 255; im.data[i + 3] = 255; } g.putImageData(im, 0, 0);
  });
  const wg = P.water.map(o => { const g = flat(unq(o.p), .25, (o.h || []).map(unq)); const p = g.attributes.position, uv = g.attributes.uv; for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / 26, p.getZ(i) / 26); return g; });
  const waterM = new THREE.MeshStandardMaterial({ color: '#2b6169', roughness: .12, metalness: .1, normalMap: waterN, normalScale: new THREE.Vector2(.35, .35), envMapIntensity: 1.3 });
  const water = new THREE.Mesh(mergeGeometries(wg), waterM); water.receiveShadow = true; scene.add(water);
  anim.push(t => waterN.offset.set(t * .012, t * .008));

  // ---------- 普通建筑 ----------
  const winTex = lit => canvasTex(128, 128, (g, w, h) => {
    g.fillStyle = lit ? '#000' : '#fff'; g.fillRect(0, 0, w, h);
    if (!lit) { for (let i = 0; i < 500; i++) { g.fillStyle = `rgba(90,80,70,${Math.random() * .06})`; g.fillRect(Math.random() * w, Math.random() * h, 6, 2); } g.fillStyle = '#cfc8bd'; g.fillRect(0, h - 7, w, 7); g.fillStyle = '#efe9de'; g.fillRect(33, 26, 62, 76); }
    g.fillStyle = lit ? '#ffc877' : '#33424d'; g.fillRect(39, 32, 50, 64); g.fillStyle = lit ? '#000' : '#efe9de'; g.fillRect(62, 32, 4, 64); g.fillRect(39, 60, 50, 4);
    if (!lit) { g.fillStyle = 'rgba(255,255,255,.18)'; g.beginPath(); g.moveTo(39, 96); g.lineTo(39, 70); g.lineTo(62, 32); g.lineTo(80, 32); g.fill(); }
  });
  const wallT = winTex(false), litT = winTex(true); wallT.colorSpace = litT.colorSpace = THREE.SRGBColorSpace;
  const metalT = canvasTex(64, 64, (g) => { g.fillStyle = '#fff'; g.fillRect(0, 0, 64, 64); for (let i = 0; i < 8; i++) { g.fillStyle = i % 2 ? '#e9ebeb' : '#d6dada'; g.fillRect(i * 8, 0, 8, 64); } g.fillStyle = '#c2c7c7'; g.fillRect(0, 60, 64, 4); }); metalT.colorSpace = THREE.SRGBColorSpace;
  const walls = [], shows = [], roofs = [], solids = [], glows = [];
  const solid = (g, c, v) => { solids.push(paint(g, c, v)); };
  const glow = (g, c) => glows.push(paint(g, c));
  function wall(p, y0, y1, col, out, tile = 4.4) {
    const pos = [], uv = [], nor = []; let u = 0; const ccw = area(p) > 0, n = p.length, rows = Math.max(1, Math.round((y1 - y0) / tile));
    for (let i = 0; i < n; i++) {
      const a = p[ccw ? i : (n - i) % n], b = p[ccw ? (i + 1) % n : (2 * n - i - 1) % n], L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L < .01) continue;
      const k = L < 2.4 ? 0 : Math.max(1, Math.round(L / tile)), u0 = k ? 0 : .02, u1 = k ? k : .1, N = [(b[1] - a[1]) / L, 0, (b[0] - a[0]) / L];
      const v = [[a, y0, u0, 0], [b, y0, u1, 0], [b, y1, u1, rows], [a, y0, u0, 0], [b, y1, u1, rows], [a, y1, u0, rows]];
      for (const [q, y, s, t] of v) { pos.push(q[0], y, -q[1]); uv.push(s, t); nor.push(...N); } u += L;
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); out.push(paint(g, col, .12));
  }
  function hip(p, y, h, col) {                                // 向中心收缩的坡屋顶
    const c = cen(p), k = .42, top = p.map(q => [c[0] + (q[0] - c[0]) * k, c[1] + (q[1] - c[1]) * k]), eave = p.map(q => { const d = Math.hypot(q[0] - c[0], q[1] - c[1]) || 1, f = 1 + .6 / d; return [c[0] + (q[0] - c[0]) * f, c[1] + (q[1] - c[1]) * f]; });
    const pos = [], n = p.length, ccw = area(p) > 0;
    for (let i = 0; i < n; i++) { const j = (i + 1) % n, [a, b, d, e] = ccw ? [eave[i], eave[j], top[j], top[i]] : [eave[j], eave[i], top[i], top[j]]; for (const [q, yy] of [[a, y], [b, y], [d, y + h], [a, y], [d, y + h], [e, y + h]]) pos.push(q[0], yy, -q[1]); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals(); roofs.push(paint(g, col, .15)); roofs.push(paint(flat(top, y + h), col, .1));
  }
  const nearPed = (x, y) => nav.snap([x, y])[1];
  const SKIP = new Set([494348161 /* 城堡 */, 1427831478]);
  const HGT = { 494343218: 17, 495387203: 17, 494352071: 20, 495378407: 16, 1234934044: 20, 494350988: 17, 405016993: 15, 494350986: 16 };
  const occupied = [];
  for (const o of P.building) {
    const p = unq(o.p), A = Math.abs(area(p)), c = cen(p); if (p.length < 3) continue; occupied.push(p);
    if (SKIP.has(o.i) || /蜘蛛侠/.test(o.n || '') && 0) continue;
    if (c[0] > 700) { wall(p, 0, 12, '#c9cbc8', shows); roofs.push(paint(flat(p, 12), '#9aa0a0')); continue; }
    const back = A > 2600 || (nearPed(...c) > 75 && c[1] > -290) || c[0] < -330 || c[1] > 360, z = zoneOf(...c), st = STYLE[z];
    if (o.r) { const y = 5.5; solid(slab(p, .5, y), z === 'tomorrow' ? '#c6d4dc' : '#c9b79a'); for (const q of p.filter((_, i) => i % Math.ceil(p.length / 5) === 0)) solid(at(cyl(.25, .25, y, 6), q[0], 0, -q[1]), '#8c8c88'); continue; }
    if (back) {
      const h = o.t || HGT[o.i] || (A > 2600 ? 16 : 9); wall(p, 0, h, ({ zoo: '#a9b8b4', tomorrow: '#aab8c2', fantasy: '#c2b8a0', cove: '#c4ab86', isle: '#a89a7c', mickey: '#c4a893', toy: '#c9b184', town: '#b3a595' })[z] || '#b4bcae', shows, 5); roofs.push(paint(flat(p, h - .6), '#a3a8a4', .1)); wall(p, h - .6, h + .5, '#8f9793', shows, 5);
      for (let i = 0, k = Math.min(9, A / 500); i < k; i++) { const x = c[0] + (rnd() - .5) * Math.sqrt(A) * .8, y = c[1] + (rnd() - .5) * Math.sqrt(A) * .8; if (inPoly(x, y, p)) solid(at(box(5, 2.2, 3.4), x, h - .5, -y, rnd()), '#c9ccca', .1); }
    } else {
      const h = o.t || HGT[o.i] || (A < 40 ? 3.6 : st[2] * (.75 + rnd() * .5)), wc = st[0][Math.floor(rnd() * st[0].length)], rc = st[1][Math.floor(rnd() * st[1].length)];
      wall(p, 0, h, wc, walls); let per = 0; for (let i = 0; i < p.length; i++) { const q = p[(i + 1) % p.length]; per += Math.hypot(p[i][0] - q[0], p[i][1] - q[1]); }
      const compact = A * 16 / (per * per);
      if (compact > .62 && A < 1500 && z !== 'tomorrow') hip(p, h, Math.min(7, Math.sqrt(A) * .3), rc);
      else { roofs.push(paint(flat(p, h - .3), z === 'tomorrow' ? '#b9c5cc' : rc, .1)); wall(p, h - .3, h + .8, rc, shows, 4); if (A > 200 && z !== 'tomorrow') { const q = p[Math.floor(rnd() * p.length)], tx = q[0] * .75 + c[0] * .25, ty = q[1] * .75 + c[1] * .25; if (inPoly(tx, ty, p)) { solid(at(cyl(2.4, 2.4, h + 4, 10), tx, 0, -ty), wc); solid(at(cone(3.1, 5.5, 10), tx, h + 4, -ty), rc); } } }
    }
  }

  // ---------- 奇幻童话城堡 ----------
  { const o = P.building.find(b => b.i === 494348161), p = unq(o.p), c = cen(p), F = Math.atan2(-(-210 - c[1]), 205 - c[0]);  // 朝向米奇大街
    const cx = c[0], cz = -c[1], ST = '#d9d0c4', S2 = '#c5baae', PK = '#dcc0b4', BL = '#3d6486', TE = '#4f8791', GO = '#d3a94c';
    const loc = (f, s) => [cx + Math.cos(F) * f - Math.sin(F) * s, cz + Math.sin(F) * f + Math.cos(F) * s];
    wall(p, 0, 15, ST, walls, 5); roofs.push(paint(flat(p, 15), S2)); wall(p, 15, 16.4, S2, shows);
    const tower = (f, s, r, h, rh, col = BL, wc = ST, y0 = 0) => { const [x, z] = loc(f, s); solid(at(cyl(r, r * 1.08, h, 18), x, y0, z), wc, .05); solid(at(cyl(r * 1.25, r, 1.6, 18), x, y0 + h, z), S2); solid(at(cyl(r * 1.25, r * 1.25, 1.1, 18), x, y0 + h + 1.6, z), ST); solid(at(cone(r * 1.34, rh, 18), x, y0 + h + 2.7, z), col); solid(at(cone(.3, 3.4, 6), x, y0 + h + 2.3 + rh, z), GO); solid(at(new THREE.SphereGeometry(.5, 8, 6), x, y0 + h + 2.9 + rh, z), GO);
      for (let k = 0; k < 5; k++) for (let j = 1; j < h / 7; j++) { const a = k / 5 * 6.283 + F; glow(at(box(.9, 2.1, .25), 0, 0, 0).translate(0, y0 + j * 7, r * 1.045).rotateY(a).translate(x, 0, z), '#ffd48a'); } };
    const keep = (f, s, w, d, h, y0, wc, rc, rh) => { const [x, z] = loc(f, s), q = [[-d / 2, -w / 2], [d / 2, -w / 2], [d / 2, w / 2], [-d / 2, w / 2]].map(([a, b]) => { const [X, Z] = loc(f + a, s + b); return [X, -Z]; }); wall(q, y0, y0 + h, wc, walls, 5); hip(q, y0 + h, rh, rc); };
    keep(0, 0, 30, 24, 16, 14, ST, BL, 12); keep(-1, 0, 17, 15, 30, 14, PK, BL, 13); keep(10, 0, 13, 9, 13, 14, PK, TE, 9);
    tower(-3, 0, 4.4, 58, 17); tower(3, -6.5, 2.6, 48, 13); tower(3, 7, 2.9, 43, 14, TE); tower(-9, -8, 3, 40, 13); tower(-9, 9, 2.6, 45, 12);
    for (const s of [-1, 1]) { tower(13, 14 * s, 3.6, 26, 12); tower(-12, 16 * s, 3.6, 28, 12, TE); tower(24, 9 * s, 3.4, 19, 10, TE); tower(21, 23 * s, 4, 15, 10); tower(-20, 23 * s, 4, 16, 10); tower(4, 26 * s, 3, 18, 9, TE); tower(12, 5.5 * s, 1.4, 34, 8); }
    { const [x, z] = loc(27, 0); solid(at(box(3, 13, 13), x, 0, z, -F), PK); glow(at(new THREE.CylinderGeometry(3.4, 3.4, .5, 20, 1).rotateZ(Math.PI / 2), x, 6, z, 0).translate(-x, 0, -z).rotateY(-F).translate(x + Math.cos(F) * 1.6, 0, z + Math.sin(F) * 1.6), '#ffbe70'); solid(at(box(.6, 6, 6.8), x + Math.cos(F) * 1.6, 0, z + Math.sin(F) * 1.6, -F), '#5a3b28'); }
  }

  // ---------- 山体 ----------
  const rocks = [];
  function mountain(x, y, r, h, col, col2, sharp = 1.5, sq = 1) {
    const g = new THREE.PlaneGeometry(2, 2, 46, 46).rotateX(-Math.PI / 2), p = g.attributes.position;
    for (let i = 0; i < p.count; i++) { let u = p.getX(i), v = p.getZ(i); const d = Math.hypot(u, v), k = Math.max(0, 1 - d), e = Math.pow(k, sharp) * h, n = fbm(u * 5 + x, v * 5 + y), m = Math.abs(noise2(u * 9 + x, v * 9) - .5) * 2; p.setXYZ(i, u * r, k > 0 ? e * (.62 + n * .75) - m * h * .1 * Math.min(1, k * 4) - .4 : -1, v * r * sq); }
    let q = g.toNonIndexed(); q.computeVertexNormals(); q = paint(q, col); const N = q.attributes.normal, K = q.attributes.color, a = C(col), b = C(col2), t = new THREE.Color();
    for (let i = 0; i < N.count; i++) { t.copy(a).lerp(b, THREE.MathUtils.smoothstep(N.getY(i), .55, .85)).multiplyScalar(.85 + rnd() * .22); K.setXYZ(i, t.r, t.g, t.b); } rocks.push(q.translate(x, 0, -y));
  }
  mountain(452, 32, 62, 58, '#8a7360', '#6c7a45', 1.25, .95); mountain(476, 62, 42, 40, '#7e6957', '#66743f', 1.3); mountain(440, -8, 34, 24, '#8a7360', '#64753f', 1.3);
  mountain(28, 200, 40, 27, '#8d7f70', '#617a40', 1.1); mountain(6, 186, 24, 15, '#867a6c', '#5d7a3c', 1.1); mountain(52, 214, 24, 17, '#867a6c', '#5d7a3c', 1.1);
  scene.userData.falls = true;
  { const g = new THREE.PlaneGeometry(7, 26, 1, 1), m = new THREE.ShaderMaterial({ transparent: true, uniforms: U, vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'uniform float t,night;varying vec2 u;void main(){float s=sin(u.x*40.+sin(u.y*9.+t*5.)*1.5)*.5+.5;float f=fract(u.y*3.+t*1.3+sin(u.x*23.)*.3);gl_FragColor=vec4(vec3(.82,.92,.96)*(1.-night*.6),(.45+.4*s*f)*smoothstep(0.,.12,u.x)*smoothstep(1.,.88,u.x));}' }); const f = new THREE.Mesh(g, m); f.position.set(424, 12, -14); f.rotation.y = -Math.PI / 2 + .3; f.rotation.x = 0; scene.add(f); }

  // ---------- 轨道 ----------
  const rail = (pts, col, r = .45, closed = true, sup = true) => { const c = new THREE.CatmullRomCurve3(pts, closed, 'centripetal'), n = Math.min(400, pts.length * 8); for (const s of [-1, 1]) { const q = c.getSpacedPoints(n).map((p, i, A) => { const b = A[(i + 1) % A.length], a = A[(i - 1 + A.length) % A.length], dx = b.x - a.x, dz = b.z - a.z, L = Math.hypot(dx, dz) || 1; return new THREE.Vector3(p.x - dz / L * .7 * s, p.y, p.z + dx / L * .7 * s); }); solid(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(q, closed), n, r * .45, 5, closed), col); }
    if (sup) c.getSpacedPoints(Math.floor(c.getLength() / 9)).forEach(p => p.y > 1.5 && solid(at(cyl(.22, .28, p.y, 6), p.x, 0, p.z), '#7a6a58')); return c; };
  const train = (curve, n, gap, speed, mk) => { const cars = [...Array(n)].map((_, i) => { const m = mk(i); scene.add(m); return m; }), L = curve.getLength(), a = new THREE.Vector3(), b = new THREE.Vector3(); anim.push(t => cars.forEach((m, i) => { const u = ((t * speed - i * gap) / L % 1 + 1) % 1; curve.getPointAt(u, a); curve.getPointAt((u + .004) % 1, b); m.position.copy(a); m.lookAt(b); })); };
  const std = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: .5, ...o });
  const carMesh = (c, w, h, l, o) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, l).translate(0, h / 2 + .4, 0), std(c, o)); return m; };
  { // 矿山车：地图上有两段外露轨道，各自接成一圈
    const mine = P.coaster.map(o => unq(o.p)).filter(p => { const c = cen(p); return c[1] > 120 && c[1] < 280 && p.length > 5; });
    mine.forEach((p, k) => { const c = rail(p.map((q, i) => new THREE.Vector3(q[0], 4 + 4.5 * (1 + Math.sin(i / p.length * 6.283 * 2 + k)), -q[1])), '#6d4a34'); train(c, 5, 3.6, 11, i => carMesh(i ? '#7a4e30' : '#4d3a2e', 1.9, 1.5, 2.9)); }); }
  { // 创极速光轮：蓝光轨道和流线天幕
    const src = P.coaster.map(o => unq(o.p)).filter(p => cen(p)[1] < -100).sort((a, b) => b.length - a.length);
    const pts = (src[0] || [[-300, -170], [-260, -210], [-240, -260], [-270, -250]]).map((q, i, A) => new THREE.Vector3(q[0], 7 + 7 * Math.sin(i / (A.length - 1) * Math.PI), -q[1])), c = rail(pts, '#d7e6ef', .5, false), out = new THREE.CatmullRomCurve3(pts);
    glow(new THREE.TubeGeometry(out, 160, .28, 6), '#4fd0ff'); train(out, 7, 3.4, 24, () => carMesh('#1b2a38', 1.1, 1, 2.6, { emissive: '#37c6ff', emissiveIntensity: .9 }));
    const rows = 26, cols = 12, pos = [], idx = [], N = out.getSpacedPoints(rows); for (let i = 0; i <= rows; i++) { const a = N[Math.max(0, i - 1)], b = N[Math.min(rows, i + 1)], dx = b.x - a.x, dz = b.z - a.z, L = Math.hypot(dx, dz) || 1; for (let j = 0; j <= cols; j++) { const v = j / cols * 2 - 1; pos.push(N[i].x - dz / L * v * 17, 25 - v * v * 11 + Math.sin(i / rows * 6.283 * 1.5) * 2.5, N[i].z + dx / L * v * 17); if (i < rows && j < cols) { const q = i * (cols + 1) + j; idx.push(q, q + 1, q + cols + 1, q + 1, q + cols + 2, q + cols + 1); } } }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
    const cm = new THREE.MeshStandardMaterial({ color: '#dfeaf0', transparent: true, opacity: .72, side: THREE.DoubleSide, roughness: .25, metalness: .3, emissive: '#1fa8ff', emissiveIntensity: 0, depthWrite: false }); const m = new THREE.Mesh(g, cm); m.castShadow = true; scene.add(m); anim.push(t => { cm.emissiveIntensity = U.night.value * (.75 + .35 * Math.sin(t * 1.2)); });
    for (const j of [0, cols]) glow(new THREE.TubeGeometry(new THREE.CatmullRomCurve3([...Array(rows + 1)].map((_, i) => new THREE.Vector3(...pos.slice((i * (cols + 1) + j) * 3, (i * (cols + 1) + j) * 3 + 3)))), 120, .4, 6), '#59d4ff');
    for (let i = 2; i < rows; i += 5) for (const j of [1, cols - 1]) { const k = (i * (cols + 1) + j) * 3; solid(at(cyl(.4, .6, pos[k + 1], 8), pos[k], 0, pos[k + 2]), '#c9d5dc'); } }

  // ---------- 转动的游乐设施 ----------
  const spinner = (x, y, speed, build) => { const g = new THREE.Group(); g.position.set(x, 0, -y); const parts = [], add = (geo, c) => parts.push(paint(geo, c)); build(add); const m = new THREE.Mesh(mergeGeometries(parts.map(q => { q.deleteAttribute('uv'); return q; })), matSolid); m.castShadow = true; g.add(m); scene.add(g); anim.push(t => { g.rotation.y = t * speed; }); return g; };
  const matSolid = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .75 });
  const arms = (n, f) => { for (let i = 0; i < n; i++) f(i / n * Math.PI * 2, i); };
  const dp = ll(31.14474, 121.65557), cp = ll(31.14469, 121.65702), hp = ll(31.14749, 121.65442), jp = ll(31.14376, 121.65440), sp = [-246, 0], rp = [-288, 2];
  spinner(dp[0], dp[1], .45, add => { add(cyl(3, 4, 6), '#d8b45a'); add(at(cone(3.6, 4), 0, 6, 0), '#c1504a'); arms(12, (a, i) => { const y = 5 + Math.sin(i * 2) * 1.2; add(at(new THREE.CylinderGeometry(.14, .14, 8, 5).rotateZ(Math.PI / 2), 6.5, y - .6, 0).rotateY(a), '#cfd4d6'); add(new THREE.SphereGeometry(1.25, 10, 8).scale(1, .9, 1.35).translate(10.5, y, 0).rotateY(a), '#9aa3b2'); add(new THREE.SphereGeometry(.8, 8, 6).translate(10.5, y + .5, 1.7).rotateY(a), '#a6afbd'); for (const s of [-1, 1]) add(new THREE.SphereGeometry(.85, 8, 6).scale(1, .15, .7).translate(10.5 + s * 1.3, y + .7, 1.4).rotateY(a), '#d6a7a7'); }); });
  spinner(cp[0], cp[1], .5, add => { add(cyl(9, 9, .7, 24), '#c9a25a'); add(at(cyl(2.2, 2.2, 6, 16), 0, .7, 0), '#e9ddc4'); add(at(cyl(10, 10, 1, 24), 0, 6.2, 0), '#e7dcc3'); add(at(cone(10.4, 5, 24), 0, 7.2, 0), '#4c7fa8'); add(at(cone(.4, 3, 8), 0, 12, 0), '#d8b04e'); arms(16, (a, i) => { const r = i % 2 ? 6 : 8, y = 1.8 + Math.sin(i * 2.4) * .5; add(at(cyl(.09, .09, 5.6, 5), r, .7, 0).rotateY(a), '#d8b04e'); add(new THREE.SphereGeometry(.6, 8, 6).scale(.7, .85, 1.6).translate(r, y, 0).rotateY(a), i % 3 ? '#efe9e0' : '#a8724f'); add(at(box(.4, 1.1, .5), r, y + .3, .8).rotateY(a), '#efe9e0'); }); });
  spinner(hp[0], hp[1], .4, add => { add(cyl(9, 9, .4, 24), '#c49a56'); arms(8, (a) => { add(at(cyl(1.7, 1.2, 1.9, 14), 6, .5, 0).rotateY(a), '#d2902e'); add(at(cyl(1.85, 1.85, .35, 14), 6, 2.3, 0).rotateY(a), '#e8c060'); }); });
  spinner(jp[0], jp[1], .7, add => { add(cyl(2, 3.4, 13), '#b9c9d3'); add(at(new THREE.SphereGeometry(3, 14, 10), 0, 14, 0), '#e2a23c'); arms(10, a => { add(at(new THREE.CylinderGeometry(.2, .2, 10, 5).rotateZ(Math.PI / 2 - .25), 6.5, 9, 0).rotateY(a), '#cfd9df'); add(at(box(1.6, 2, 1.2), 11.3, 6.8, 0).rotateY(a), '#d5623c'); }); });
  { const pts = [...Array(28)].map((_, i) => { const a = i / 28 * 6.283; return new THREE.Vector3(sp[0] + Math.cos(a) * 12, 1.6 + Math.sin(a * 3) * 1, -sp[1] + Math.sin(a) * 9); }), c = rail(pts, '#4f9a4d', .5); train(c, 14, 1.7, 7, i => carMesh(i % 13 ? '#c9ced1' : '#9b6a3c', 1.9, i % 13 ? 1.5 : 2.1, 1)); }
  { const pts = [...Array(33)].map((_, i) => { const u = i / 32 * 2 - 1; return new THREE.Vector3(rp[0] + Math.sin(u) * 6, 2 + Math.pow(Math.abs(u), 2.6) * 27, -rp[1] + u * 26); }), c = new THREE.CatmullRomCurve3(pts); rail(pts, '#e2632d', .7, false); const m = carMesh('#3d9c52', 2, 1.6, 9); scene.add(m); const b = new THREE.Vector3(); anim.push(t => { const u = .5 + .4 * Math.sin(t * 1.1); c.getPointAt(u, m.position); c.getPointAt(u + .01, b); m.lookAt(b); }); }

  // ---------- 海盗船、灯塔 ----------
  { const [x, y] = ll(31.14711, 121.65862), g = [], add = (q, c) => g.push(paint(q, c));
    add(new THREE.SphereGeometry(1, 20, 12, 0, 6.283, Math.PI / 2, Math.PI / 2).scale(14, 5, 4).translate(0, 5, 0), '#5a3d28'); add(at(box(26, .4, 7), 0, 4.9, 0), '#8b6a45'); add(at(box(6, 4, 6.6), -10, 5, 0), '#6a4830'); add(at(box(4, 2, 5), 10, 5, 0), '#6a4830'); add(new THREE.CylinderGeometry(.15, .3, 11, 6).rotateZ(-1.1).translate(17, 8, 0), '#5a3d28');
    for (const [mx, h] of [[-7, 20], [1, 25], [8, 19]]) { add(at(cyl(.25, .4, h, 7), mx, 5, 0), '#5a3d28'); for (const k of [.42, .7]) { add(new THREE.CylinderGeometry(.14, .14, 11 * (1.3 - k), 5).rotateX(Math.PI / 2).translate(mx, 5 + h * k + 2.6, 0), '#5a3d28'); add(new THREE.CylinderGeometry(6, 6, 5.4, 10, 1, true, -.5, 1).rotateY(0).scale(.5, 1, 1.25 - k * .4).translate(mx - 1.2, 5 + h * k, 0), '#d8ccb2'); } }
    const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .8, side: THREE.DoubleSide }), s = new THREE.Mesh(mergeGeometries(g.map(q => { q.deleteAttribute('uv'); return q; })), m); s.position.set(x, 0, -y); s.rotation.y = .9; s.castShadow = true; scene.add(s); }
  { const [x, y] = ll(31.14445, 121.65727); solid(at(cyl(.35, .4, 3), x, 0, -y), '#6a4b35'); for (let i = 0; i < 6; i++) solid(at(cone(4.6 - i * .7, 4.2, 14), x, 2 + i * 2.1, -y), '#2f5a38', .1); for (let i = 0; i < 70; i++) { const k = i / 70, a = i * 2.4, r = (4.5 - k * 3.9); glow(at(new THREE.SphereGeometry(.22, 5, 4), x + Math.cos(a) * r, 3 + k * 12, -y + Math.sin(a) * r), ['#ffd76a', '#ff7566', '#8fd6ff'][i % 3]); } glow(at(new THREE.OctahedronGeometry(1.1), x, 17.4, -y), '#ffe08a'); }  // 圣诞树

  // ---------- 树和绿篱 ----------
  const lump = (r, x, y, z) => { const g = new THREE.IcosahedronGeometry(r, 1), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const k = .84 + noise2(p.getX(i) * 3 + x * 7, p.getZ(i) * 3 + p.getY(i) * 5) * .34; p.setXYZ(i, p.getX(i) * k + x, p.getY(i) * k * .88 + y, p.getZ(i) * k + z); } const n = g.attributes.normal, d = new THREE.Vector3(); for (let i = 0; i < p.count; i++) { d.set(p.getX(i) - x, p.getY(i) - y, p.getZ(i) - z).normalize(); n.setXYZ(i, d.x, d.y, d.z); } return g; };
  const shade = (g, y0, y1) => { const q = paint(g, '#fff'), p = q.attributes.position, c = q.attributes.color; for (let i = 0; i < p.count; i++) { const k = .5 + .55 * THREE.MathUtils.clamp((p.getY(i) - y0) / (y1 - y0), 0, 1); c.setXYZ(i, k, k, k); } return q; };
  const crown = shade(mergeGeometries(mobile ? [lump(2.2, 0, 5.3, 0), lump(1.8, 1.1, 4.6, .6), lump(1.7, -1, 4.6, -.6)] : [lump(2.1, 0, 5.4, 0), lump(1.6, 1.3, 4.6, .5), lump(1.6, -1.1, 4.7, -.8), lump(1.3, -.3, 4.4, 1.4)]), 3.4, 7.2), bush = shade(lump(1.1, 0, .55, 0), 0, 1.5), trunk = paint(cyl(.16, .28, 4, 5), '#5f4a38');
  const trees = [], bushes = [], blocked = (x, y) => occupied.some(p => Math.abs(p[0][0] - x) < 150 && Math.abs(p[0][1] - y) < 150 && inPoly(x, y, p));
  const scatter = (o, per, list, cap) => { const p = unq(o.p), A = Math.abs(area(p)); let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; for (const q of p) { x0 = Math.min(x0, q[0]); x1 = Math.max(x1, q[0]); y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]); } const hs = (o.h || []).map(unq), want = Math.min(cap, A / per + rnd()); for (let i = 0, k = 0; i < want * 5 && k < want; i++) { const x = x0 + rnd() * (x1 - x0), y = y0 + rnd() * (y1 - y0); if (inPoly(x, y, p) && !hs.some(h => inPoly(x, y, h)) && !blocked(x, y)) { list.push([x, y]); k++; } } };
  const M = mobile ? 1.7 : 1;
  for (const o of P.forest) scatter(o, 26 * M, trees, 260 / M); for (const o of P.garden) { scatter(o, 95 * M, trees, 70 / M); scatter(o, 17 * M, bushes, 110 / M); } for (const o of P.grass) scatter(o, 420 * M, trees, 26 / M);
  const m4 = new THREE.Matrix4(), qt = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
  const inst = (g, mat, list, s0, s1, cols) => { const m = new THREE.InstancedMesh(g, mat, list.length); list.forEach(([x, y], i) => { const s = s0 + ((x * 13.7 + y * 7.3) % 1 + 1) % 1 * (s1 - s0); m4.compose(new THREE.Vector3(x, 0, -y), qt.setFromAxisAngle(up, x * 3.1 + y), new THREE.Vector3(s, s * (.9 + (i % 5) * .06), s)); m.setMatrixAt(i, m4); if (cols) m.setColorAt(i, C(cols[(i * 7 + (i >> 3)) % cols.length])); }); m.castShadow = true; m.receiveShadow = true; scene.add(m); return m; };
  const leafM = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .9 });
  inst(crown, leafM, trees, .75, 1.5, ['#6b8f45', '#5b7f3d', '#7a9a4c', '#4f7339', '#6b8f45', '#87984a', '#5b7f3d', '#b08a42', '#4f7339']); inst(trunk, leafM, trees, .75, 1.5); inst(bush, leafM, bushes, .6, 1.25, ['#5f8640', '#6f9448', '#4e7438', '#7c9a50', '#a9616e', '#5f8640']);

  // ---------- 合批 ----------
  const strip = (l, uv) => l.map(g => { if (!uv) g.deleteAttribute('uv'); return g; });
  const mk = (l, m, uv) => { const s = new THREE.Mesh(mergeGeometries(strip(l, uv)), m); s.castShadow = s.receiveShadow = true; scene.add(s); return s; };
  const wallM = new THREE.MeshStandardMaterial({ vertexColors: true, map: wallT, roughness: .85, emissiveMap: litT, emissive: '#ffffff', emissiveIntensity: 0 });
  mk(walls, wallM, true); mk(shows, new THREE.MeshStandardMaterial({ vertexColors: true, map: metalT, roughness: .7 }), true);
  mk(roofs, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .8, side: THREE.DoubleSide })); mk(solids, matSolid); mk(rocks, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .96 }));
  const glowM = new THREE.MeshBasicMaterial({ vertexColors: true }); const gm = mk(glows, glowM); gm.castShadow = false;

  // ---------- 路灯、游客、烟花 ----------
  const spots = []; for (let i = 0, k = 0; i < nav.X.length; i++) if (nav.main.has(i) && (k++ % 3 === 0)) { const [v] = nav.adj[i][0] || [i], dx = nav.X[v] - nav.X[i], dy = nav.Y[v] - nav.Y[i], L = Math.hypot(dx, dy) || 1; spots.push([nav.X[i] - dy / L * 6, nav.Y[i] + dx / L * 6]); }
  inst(mergeGeometries([paint(cyl(.09, .14, 4.4, 5), '#3b3f42'), paint(new THREE.SphereGeometry(.34, 7, 5).toNonIndexed().translate(0, 4.6, 0), '#fff2d0')]), matSolid, spots, 1, 1);
  const lp = new Float32Array(spots.length * 3); spots.forEach(([x, y], i) => lp.set([x, 4.6, -y], i * 3));
  const lampG = new THREE.BufferGeometry(); lampG.setAttribute('position', new THREE.BufferAttribute(lp, 3));
  const dot = canvasTex(64, 64, g => { const r = g.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, '#fff'); r.addColorStop(.2, 'rgba(255,255,255,.6)'); r.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 64, 64); }, false);
  const lampM = new THREE.PointsMaterial({ map: dot, color: '#ffc26e', size: 15, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0 }), lamps = new THREE.Points(lampG, lampM); scene.add(lamps);
  // 灯下的光斑，贴地
  const poolG = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), poolM = new THREE.MeshBasicMaterial({ map: dot, color: '#ffab55', transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0 }), pools = new THREE.InstancedMesh(poolG, poolM, spots.length); spots.forEach(([x, y], i) => { m4.makeScale(24, 1, 24).setPosition(x, .35, -y); pools.setMatrixAt(i, m4); }); scene.add(pools);

  const nP = mobile ? 260 : 600, edges = [...nav.main].filter(i => nav.adj[i].some(e => e[2] === 1)), folk = [...Array(nP)].map((_, i) => { const a = edges[Math.floor(rnd() * edges.length)]; return { a, b: a, u: 1, L: 1, s: .9 + rnd() * .5, o: (rnd() - .5) * 8 }; });
  const pg = mergeGeometries([paint(new THREE.CapsuleGeometry(.26, .8, 2, 6).toNonIndexed().translate(0, .85, 0), '#fff'), paint(new THREE.SphereGeometry(.2, 6, 5).toNonIndexed().translate(0, 1.65, 0), '#d9b79a')]), people = new THREE.InstancedMesh(pg, matSolid, nP); people.castShadow = false; people.frustumCulled = false; folk.forEach((_, i) => people.setColorAt(i, C(['#38506b', '#a23d3d', '#e3dcd0', '#3f3f46', '#d6a53d', '#6f8f6a', '#c77f94', '#7c6a58'][i % 8]))); scene.add(people);
  let lastT = 0; anim.push(t => { const dt = Math.min(.1, t - lastT); lastT = t; folk.forEach((f, i) => { f.u += dt * f.s / f.L; if (f.u >= 1) { const opt = nav.adj[f.b].filter(e => e[2] === 1 && e[0] !== f.a), e = opt.length ? opt[Math.floor(Math.random() * opt.length)] : nav.adj[f.b][0]; f.a = f.b; f.b = e[0]; f.L = Math.max(.5, e[1]); f.u = 0; } const x = nav.X[f.a] + (nav.X[f.b] - nav.X[f.a]) * f.u, y = nav.Y[f.a] + (nav.Y[f.b] - nav.Y[f.a]) * f.u; m4.makeTranslation(x + f.o * .7, Math.abs(Math.sin(t * 7 + i)) * .06, -y + f.o * .7); people.setMatrixAt(i, m4); }); people.instanceMatrix.needsUpdate = true; });

  const fwN = 7 * 130, fp = new Float32Array(fwN * 3), fa = new Float32Array(fwN * 2); for (let i = 0; i < fwN; i++) { const u = rnd() * 2 - 1, a = rnd() * 6.283, r = Math.sqrt(1 - u * u) * (.8 + rnd() * .3); fp.set([r * Math.cos(a), u, r * Math.sin(a)], i * 3); fa.set([Math.floor(i / 130), rnd()], i * 2); }
  const fg = new THREE.BufferGeometry(); fg.setAttribute('position', new THREE.BufferAttribute(fp, 3)); fg.setAttribute('a', new THREE.BufferAttribute(fa, 2));
  const fw = new THREE.Points(fg, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: U, vertexShader: `attribute vec2 a;uniform float t;varying vec4 c;float h(float n){return fract(sin(n*91.7)*4375.5);}void main(){float q=t*.42+a.x*.37,k=floor(q),f=fract(q),s=k*7.+a.x;vec3 o=vec3((h(s)-.5)*150.,105.+h(s+.3)*60.,(h(s+.6)-.5)*90.);float e=1.-pow(1.-f,3.);vec3 p=o+position*e*(26.+h(s+.8)*22.);p.y-=f*f*22.;vec3 l=.55+.45*cos(6.283*(h(s+.1)+vec3(0.,.33,.67)));c=vec4(mix(vec3(1.,.95,.8),l,min(1.,f*3.)),pow(1.-f,1.4)*(.6+.4*sin(t*30.+a.y*60.)));vec4 m=modelViewMatrix*vec4(p,1.);gl_Position=projectionMatrix*m;gl_PointSize=min(9.,2600./-m.z);}`, fragmentShader: 'varying vec4 c;void main(){float d=length(gl_PointCoord-.5);gl_FragColor=vec4(c.rgb*1.6,c.a*smoothstep(.5,.05,d));}' }));
  fw.position.set(-90, 0, -90); fw.frustumCulled = false; fw.visible = false; scene.add(fw);

  // 巡游路线（绿色虚线）
  const parade = new THREE.Group(); for (const o of P.path) if (/巡游路线/.test(o.n || '')) { const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(unq(o.p).map(q => new THREE.Vector3(q[0], 1, -q[1]))), new THREE.LineDashedMaterial({ color: '#2fbf71', dashSize: 5, gapSize: 4 })); l.computeLineDistances(); parade.add(l); } parade.visible = false; scene.add(parade);

  // ---------- 光照：白天 / 黄昏 / 夜晚 ----------
  const sun = new THREE.DirectionalLight('#fff', 3); sun.castShadow = true; sun.shadow.mapSize.setScalar(mobile ? 2048 : 4096); Object.assign(sun.shadow.camera, { left: -480, right: 480, top: 430, bottom: -430, near: 100, far: 1900 }); sun.shadow.bias = -.0006; sun.shadow.normalBias = 1.1; sun.target.position.set(80, 0, 10); scene.add(sun, sun.target);
  const hemi = new THREE.HemisphereLight('#fff', '#777', 1); scene.add(hemi);
  const castleL = new THREE.PointLight('#a07bff', 0, 170, 1.2); castleL.position.set(62, 26, 62); const castleL2 = new THREE.PointLight('#ff9ad0', 0, 150, 1.2); castleL2.position.set(-25, 40, 52); scene.add(castleL, castleL2);
  anim.push(t => { const n = U.night.value; castleL.color.setHSL((t * .03) % 1, .65, .65); castleL2.color.setHSL((t * .03 + .35) % 1, .65, .65); castleL.intensity = n * 380; castleL2.intensity = n * 320; });
  const MODES = {
    day: { top: '#3c7cc0', hor: '#cbdce6', sun: '#fff0d8', d: [-.45, .72, .62], i: 3.3, h: ['#cfe2f2', '#8a8a70', 1.0], n: 0, win: 0, exp: .92 },
    dusk: { top: '#40588e', hor: '#f0b48a', sun: '#ffb070', d: [-.86, .24, .42], i: 2.8, h: ['#a9b4d6', '#80685c', .95], n: .35, win: .7, exp: .98 },
    night: { top: '#060b1e', hor: '#26304f', sun: '#90a8e0', d: [.4, .75, .4], i: .55, h: ['#4b5f96', '#2c2a30', .75], n: 1, win: 1.5, exp: 1.12 },
  };
  function setMode(k, renderer) {
    const m = MODES[k], u = skyMat.uniforms; u.top.value.set(m.top); u.hor.value.set(m.hor); u.sunC.value.set(m.sun); u.sunD.value.set(...m.d); U.night.value = m.n;
    sun.color.set(m.sun); sun.intensity = m.i; sun.position.set(...m.d).normalize().multiplyScalar(950).add(sun.target.position); hemi.color.set(m.h[0]); hemi.groundColor.set(m.h[1]); hemi.intensity = m.h[2];
    scene.fog.color.set(m.hor); wallM.emissiveIntensity = m.win; lampM.opacity = m.n * .85; poolM.opacity = m.n * .26; lamps.visible = pools.visible = m.n > 0; fw.visible = k === 'night'; glowM.color.setScalar(m.n ? 1 : .8); renderer.toneMappingExposure = m.exp;
    const pm = new THREE.PMREMGenerator(renderer), s2 = new THREE.Scene(); s2.add(new THREE.Mesh(sky.geometry, skyMat)); const old = scene.environment; scene.environment = pm.fromScene(s2, 0, 1, 5000).texture; scene.environmentIntensity = k === 'night' ? .5 : .55; old?.dispose(); pm.dispose(); renderer.shadowMap.needsUpdate = true;
  }
  return { scene, setMode, parade, tick(t) { U.t.value = t; for (const f of anim) f(t); }, stats: { trees: trees.length, bushes: bushes.length } };
}

// 路线带：贴地箭头，流动方向就是行走方向；被挡住的部分画成淡色
export function makeRoute(scene) {
  const u = { t: { value: 0 }, col: { value: C('#ff4f6d') } }, mk = (op, test) => new THREE.ShaderMaterial({ transparent: true, depthTest: test, depthWrite: false, side: THREE.DoubleSide, uniforms: { ...u, op: { value: op } }, vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'uniform float t,op;uniform vec3 col;varying vec2 v;void main(){float e=abs(v.x-.5)*2.;float a=fract((v.y+e*2.2)/9.-t*.9);float k=smoothstep(.0,.06,a)*smoothstep(.42,.36,a);vec3 c=mix(col,vec3(1.),k*.9);if(e>.86)c=vec3(1.);gl_FragColor=vec4(c,op);}' });
  const g = new THREE.Group(); scene.add(g); let mesh = [];
  return {
    u, set(paths, color = '#ff4f6d', width = 4) {
      mesh.forEach(m => { m.geometry.dispose(); g.remove(m); }); mesh = []; u.col.value.set(color); const pos = [], uv = [], idx = []; let v = 0;
      for (const raw of paths) {
        const p = raw.filter((q, i) => !i || Math.hypot(q[0] - raw[i - 1][0], q[1] - raw[i - 1][1]) > .3); if (p.length < 2) continue; const base = pos.length / 3;
        p.forEach((q, i) => { const a = p[Math.max(0, i - 1)], b = p[Math.min(p.length - 1, i + 1)], dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1; if (i) v += Math.hypot(q[0] - a[0], q[1] - a[1]); for (const s of [-1, 1]) { pos.push(q[0] - dy / L * s * width / 2, 1.1, -(q[1] + dx / L * s * width / 2)); uv.push((s + 1) / 2, v); } if (i) { const k = base + i * 2; idx.push(k - 2, k - 1, k, k - 1, k + 1, k); } });
      }
      if (!idx.length) return; const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); geo.setIndex(idx);
      for (const [op, test, o] of [[.32, false, 8], [.95, true, 9]]) { const m = new THREE.Mesh(geo, mk(op, test)); m.renderOrder = o; m.frustumCulled = false; g.add(m); mesh.push(m); }
    },
  };
}

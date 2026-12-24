import * as THREE from 'three';
import { MapControls } from 'three/examples/jsm/controls/MapControls.js';
import P from './park.json';
import NAV from './nav.json';
import { LANDS, GATE, RIDES, SHOWS, FOODS, FACILITIES, KINDS, PRESETS, HOURS, byId, ll } from './data.js';
import { makeNav, simulate, optimize, waitAt, toMin, toStr, SPEED } from './plan.js';
import { buildScene, makeRoute } from './scene.js';

const $ = s => document.querySelector(s), nav = makeNav(NAV), mobile = Math.min(innerWidth, innerHeight) < 620;
const WIDE = matchMedia('(min-width:900px),(orientation:landscape) and (max-height:500px)'); // 面板在左边
const KEY = 'shdr-map-v1', CLOSE = toMin(HOURS.close);
const fromPreset = p => p.s.map(s => Array.isArray(s) ? { id: s[0], slot: s[1] } : { id: s });
let st = { stops: fromPreset(PRESETS[0]), start: HOURS.open, crowd: 1, live: false, preset: 0, gcj: false };
try { const o = JSON.parse(localStorage.getItem(KEY)); if (o && Array.isArray(o.stops)) { o.stops = o.stops.filter(s => byId[s.id]); Object.assign(st, o); } } catch { /* 存档坏了就用默认 */ }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch { /* 无痕模式存不了 */ } };
const nowMin = () => { const [h, m] = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', hour12: false }).format(new Date()).split(':'); return (+h % 24) * 60 + +m; };
const mins = m => m >= 60 ? `${Math.floor(m / 60)} 小时${m % 60 ? ` ${m % 60} 分` : ''}` : `${m} 分`;
const meters = m => m >= 1000 ? `${(m / 1000).toFixed(1)} 公里` : `${Math.round(m / 10) * 10} 米`;

let me = null, tab = 'route', nearKind = 'wc', open = -1, leg = null, plan, toastT;
function toast(s) { const t = $('#toast'); t.textContent = s; t.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('on'), 3200); }

// ---------- 排程 ----------
function options() {
  const done = st.stops.filter(s => s.done), n = nowMin();
  if (!st.live) return { start: toMin(st.start), from: GATE.p, crowd: st.crowd, close: CLOSE };
  return { start: n > CLOSE ? toMin(HOURS.open) : Math.max(n, toMin(HOURS.open)), from: me || (done.length ? byId[done.at(-1).id].p : GATE.p), crowd: st.crowd, close: CLOSE };
}
const todo = () => st.live ? st.stops.filter(s => !s.done) : st.stops;
function refresh() { plan = simulate(nav, todo(), options()); save(); draw(); drawRoute(); syncLabels(); }

// ---------- 3D ----------
let R3 = null;
function init3D() {
  const renderer = new THREE.WebGLRenderer({ canvas: $('#view'), antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, mobile ? 1.75 : 2)); renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.shadowMap.autoUpdate = false;
  const w = buildScene(P, nav, { mobile }), camera = new THREE.PerspectiveCamera(42, 1, 3, 6500), ctl = new MapControls(camera, renderer.domElement), route = makeRoute(w.scene);
  Object.assign(ctl, { enableDamping: true, dampingFactor: .09, minDistance: 45, maxDistance: 2000, maxPolarAngle: 1.45, zoomToCursor: false }); ctl.target.set(95, 0, 20); camera.position.set(470, 400, 620);
  const pin = new THREE.Group(); { const m = new THREE.MeshBasicMaterial({ color: '#1677ff' }), a = new THREE.Mesh(new THREE.SphereGeometry(4, 20, 14), m), b = new THREE.Mesh(new THREE.RingGeometry(7, 9, 40).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: '#1677ff', transparent: true, opacity: .6, side: THREE.DoubleSide })); a.position.y = 5; b.position.y = 1.4; pin.add(a, b); pin.visible = false; w.scene.add(pin); }
  R3 = { renderer, camera, ctl, route, pin, ...w }; let active = 0, last = 0, tween = null; const bump = () => { active = performance.now(); }; R3.bump = bump;
  ctl.addEventListener('change', bump); addEventListener('pointerdown', bump, true);
  R3.setMode = k => { w.setMode(k, renderer); R3.mode = k; $('#mode').innerHTML = { day: '☀️<i>白天</i>', dusk: '🌇<i>黄昏</i>', night: '🎆<i>夜晚</i>' }[k]; document.body.dataset.mode = k; bump(); };
  R3.resize = () => { const W = innerWidth, H = innerHeight; renderer.setSize(W, H, false); camera.aspect = W / H; const side = WIDE.matches, box = $('#sheet').getBoundingClientRect(), cover = side ? 0 : box.height; camera.setViewOffset(W, H, side ? -box.right / 2 : 0, side ? 0 : Math.min(cover, H * .5) / 2, W, H); camera.updateProjectionMatrix(); bump(); };
  R3.fly = (p, d = 230, dir) => { const t0 = ctl.target.clone(), c0 = camera.position.clone(), t1 = new THREE.Vector3(p[0], 0, -p[1]), v = dir || camera.position.clone().sub(ctl.target).setY(0).normalize(); const c1 = t1.clone().addScaledVector(v, d * .72).setY(d * .7); tween = { t: performance.now(), t0, c0, t1, c1 }; };
  R3.play = null;
  const v = new THREE.Vector3();
  const loop = ts => {
    if (!window.__still) requestAnimationFrame(loop); const idle = ts - active, gap = R3.play || tween || idle < 1500 ? 0 : idle < 40000 ? 45 : 125; if (ts - last < gap) return; const dt = Math.min(.1, (ts - last) / 1000); last = ts; const t = ts / 1000;
    if (tween) { const k = Math.min(1, (ts - tween.t) / 900), e = k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2; ctl.target.lerpVectors(tween.t0, tween.t1, e); camera.position.lerpVectors(tween.c0, tween.c1, e); if (k >= 1) tween = null; }
    if (R3.play) stepPlay(dt); ctl.update(); if (camera.position.y < 8) camera.position.y = 8; { const D = camera.position.distanceTo(ctl.target), f = w.scene.fog; f.near = Math.max(950, D + 500); f.far = f.near + 1400; } route.u.t.value = t; w.tick(t); renderer.render(w.scene, camera); placeLabels(v);
  };
  // 点地图：点到标签由标签自己处理，点到地面就能设位置
  let down; renderer.domElement.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; if (tween) tween = null; });
  renderer.domElement.addEventListener('pointerup', e => { if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 7 || !picking) return; const r = new THREE.Raycaster(); r.setFromCamera(new THREE.Vector2(e.clientX / innerWidth * 2 - 1, 1 - e.clientY / innerHeight * 2), camera); const q = r.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), new THREE.Vector3()); if (q) { setPicking(false); setMe([q.x, -q.z]); toast('位置已设好，路线和「找附近」都从这里算'); } });
  R3.setMode(location.hash === '#night' ? 'night' : location.hash === '#dusk' ? 'dusk' : 'day'); R3.resize(); addEventListener('resize', R3.resize); new ResizeObserver(R3.resize).observe($('#sheet')); R3.frame = () => { if (tween) tween.t = -1e9; last = -1e9; active = 1e12; loop(performance.now()); }; if (!window.__still) requestAnimationFrame(loop);
}

// ---------- 地图标签 ----------
const labels = new Map();
function syncLabels() {
  if (!R3) return; const order = new Map(todo().map((s, i) => [s.id, i + 1])), want = new Map();
  for (const [k, l] of Object.entries(LANDS)) want.set('L' + k, { p: l.at, y: 26, t: l.n, cls: 'land', c: l.c, pr: 4.5, far: 1 });
  for (const p of [...RIDES, ...SHOWS]) { const n = order.get(p.id); want.set(p.id, { p: p.p, y: 17, t: (n ? `<b>${n}</b>` : p.k === 'show' ? '🎭 ' : '') + p.n.split('：')[0], cls: (n ? 'stop ' : '') + (p.s ? 'off' : ''), c: LANDS[p.land].c, pr: n ? 20 - n * .1 : p.hot, id: p.id }); }
  for (const p of [...FOODS, ...FACILITIES]) { const n = order.get(p.id), on = tab === 'near' && p.k === nearKind; want.set(p.id, { p: p.p, y: 9, t: n ? `<b>${n}</b>${p.n}` : `${KINDS[p.k][0]}${on && p.k === 'food' ? p.n : ''}`, cls: n ? 'stop' : on ? 'fac on' : 'fac', c: '#48566a', pr: n ? 20 - n * .1 : on ? 12 : 1, id: p.id, near: !n && !on }); }
  want.set('gate', { p: GATE.p, y: 12, t: '🚪 入口', cls: 'fac on', c: '#48566a', pr: 11, id: 'gate' }); if (me) want.set('me', { p: me, y: 14, t: '我在这', cls: 'me', c: '#1677ff', pr: 99 });
  for (const [k, l] of labels) if (!want.has(k)) { l.el.remove(); labels.delete(k); }
  for (const [k, w] of want) { let l = labels.get(k); if (!l) { const el = document.createElement(w.id ? 'button' : 'div'); if (w.id) el.onclick = () => select(w.id); $('#labels').append(el); l = { el }; labels.set(k, l); } const cls = 'lb ' + w.cls; if (l.t !== w.t || l.cls !== cls) { l.el.innerHTML = w.t; l.el.className = cls; l.el.style.setProperty('--c', w.c); l.w = 0; } Object.assign(l, w, { cls, vis: undefined }); }
  R3.bump();
}
function placeLabels(v) {
  const W = innerWidth, H = innerHeight, cam = R3.camera, D = cam.position.distanceTo(R3.ctl.target), box = q => { const r = $(q).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  const panel = box('#sheet'), side = box('#side'), left = WIDE.matches ? panel[2] : 0, used = [panel, side, box('#osm'), box('#leg'), box('#play')],   // 名牌避开按钮和面板
    sorted = [...labels.values()].sort((a, b) => b.pr - a.pr);
  for (const l of sorted) {
    v.set(l.p[0], l.y, -l.p[1]).project(cam); let ok = v.z < 1 && Math.abs(v.x) < 1.05 && Math.abs(v.y) < 1.05 && !(l.near && D > 330) && !(l.far && D < 260);
    let x = (v.x + 1) / 2 * W; const y = (1 - v.y) / 2 * H; if (!l.w) { l.el.style.display = ''; l.w = l.el.offsetWidth; l.h = l.el.offsetHeight; l.vis = true; }
    if (ok) { ok = x >= left && x <= W && y - l.h > 2; const max = y > side[1] && y - l.h < side[3] ? side[0] : W; x = Math.max(left + l.w / 2 + 4, Math.min(max - l.w / 2 - 4, x)); const a = [x - l.w / 2 - 2, y - l.h - 2, x + l.w / 2 + 2, y + 2]; ok = ok && !used.some(b => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1]); if (ok) used.push(a); }
    if (ok !== l.vis) { l.el.style.display = ok ? '' : 'none'; l.vis = ok; } if (ok) l.el.style.transform = `translate(${(x - l.w / 2).toFixed(1)}px,${(y - l.h).toFixed(1)}px)`;
  }
}
function drawRoute() {
  if (!R3) return; if (leg) { R3.route.set([nav.path(leg[0], leg[1])], '#1677ff', 5); return; }
  let a = options().from; R3.route.set(plan.rows.map(r => { const q = nav.path(a, r.poi.p); a = r.poi.p; return q; })); R3.bump();
}
function showLeg(from, id, text) { leg = [from, byId[id].p]; drawRoute(); const m = nav.dist(...leg); $('#leg').hidden = false; $('#leg span').textContent = text || `到「${byId[id].n}」${meters(m)}，走 ${Math.ceil(m / SPEED)} 分钟`; const mid = [(leg[0][0] + leg[1][0]) / 2, (leg[0][1] + leg[1][1]) / 2]; R3?.fly(mid, Math.max(190, Math.hypot(leg[0][0] - leg[1][0], leg[0][1] - leg[1][1]) * 1.5)); if (!WIDE.matches) sheet('half'); }
function clearLeg() { leg = null; $('#leg').hidden = true; drawRoute(); }

// ---------- 播放路线 ----------
function startPlay() {
  if (!R3 || !plan.rows.length) return; clearLeg(); let a = options().from; const pts = [], marks = [];
  plan.rows.forEach((r, i) => { pts.push(...nav.path(a, r.poi.p)); a = r.poi.p; marks.push([pts.length - 1, i]); });
  const acc = [0]; for (let i = 1; i < pts.length; i++) acc.push(acc[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  R3.play = { pts, acc, marks, s: 0, i: 1, hold: 0, dir: null }; R3.pin.visible = true; sheet('min'); $('#play').hidden = false; $('#play span').textContent = `出发，第 1 站 ${plan.rows[0].poi.n}`;
}
function stopPlay() { if (!R3?.play) return; R3.play = null; $('#play').hidden = true; setPin(); }
function stepPlay(dt) {
  const g = R3.play; if (g.hold > 0) { g.hold -= dt; } else {
    g.s += dt * 62; while (g.i < g.pts.length - 1 && g.acc[g.i] < g.s) { const m = g.marks.find(q => q[0] === g.i); g.i++; if (m) { const r = plan.rows[m[1]]; g.hold = 1.3; g.s = g.acc[m[0]]; $('#play span').textContent = `${toStr(r.arrive)} 第 ${m[1] + 1} 站 ${r.poi.n}`; break; } }
    if (g.s >= g.acc.at(-1)) { toast(`走完了，全程 ${meters(plan.walk)}`); stopPlay(); return; }
  }
  const i = g.i, L = g.acc[i] - g.acc[i - 1] || 1, k = THREE.MathUtils.clamp((g.s - g.acc[i - 1]) / L, 0, 1), x = g.pts[i - 1][0] + (g.pts[i][0] - g.pts[i - 1][0]) * k, y = g.pts[i - 1][1] + (g.pts[i][1] - g.pts[i - 1][1]) * k; R3.pin.position.set(x, 0, -y);
  const c = R3.ctl, to = new THREE.Vector3(x, 0, -y), f = 1 - Math.exp(-dt * 3); const off = R3.camera.position.clone().sub(c.target); c.target.lerp(to, f); const d = off.length(); off.multiplyScalar(1 + (210 / d - 1) * f); off.y += (120 - off.y) * f; R3.camera.position.copy(c.target).add(off);
}

// ---------- 位置 ----------
let picking = false, watch = null; const setPicking = b => { picking = b; document.body.classList.toggle('picking', b); if (b) { sheet('min'); toast('在地图上点一下你现在的位置'); } };
function setPin() { if (!R3) return; R3.pin.visible = !!me; if (me) R3.pin.position.set(me[0], 0, -me[1]); }
function setMe(p, fly = true) { me = p; setPin(); if (fly) R3?.fly(p, 240); refresh(); }
function gcj2wgs(lat, lon) { const x = lon - 105, y = lat - 35, pi = Math.PI, s = Math.sin, q = Math.sqrt(Math.abs(x)); let a = -100 + 2 * x + 3 * y + .2 * y * y + .1 * x * y + .2 * q, b = 300 + x + 2 * y + .1 * x * x + .1 * x * y + .1 * q; const c = (20 * s(6 * x * pi) + 20 * s(2 * x * pi)) * 2 / 3; a += c + (20 * s(y * pi) + 40 * s(y / 3 * pi)) * 2 / 3 + (160 * s(y / 12 * pi) + 320 * s(y * pi / 30)) * 2 / 3; b += c + (20 * s(x * pi) + 40 * s(x / 3 * pi)) * 2 / 3 + (150 * s(x / 12 * pi) + 300 * s(x / 30 * pi)) * 2 / 3; const r = lat / 180 * pi, e = .00669342162296594323, m = 1 - e * s(r) ** 2; return [lat - a * 180 / (6378245 * (1 - e) / (m * Math.sqrt(m)) * pi), lon - b * 180 / (6378245 / Math.sqrt(m) * Math.cos(r) * pi)]; }
function locate() {
  if (watch !== null) { navigator.geolocation.clearWatch(watch); watch = null; $('#gps').classList.remove('on'); me = null; setPin(); refresh(); toast('已关闭定位'); return; }
  if (!navigator.geolocation || !isSecureContext) { setPicking(true); return; }
  let first = true; $('#gps').classList.add('on'); toast('正在定位…');
  watch = navigator.geolocation.watchPosition(g => {
    let { latitude: a, longitude: b } = g.coords; if (st.gcj) [a, b] = gcj2wgs(a, b); const p = ll(a, b), off = nav.snap(p)[1];
    if (off > 500) { navigator.geolocation.clearWatch(watch); watch = null; $('#gps').classList.remove('on'); toast('你现在不在乐园里，先按入口出发算'); return; }
    if (first || !me || Math.hypot(me[0] - p[0], me[1] - p[1]) > 12) setMe(p, first); if (first) toast('已定位。位置明显偏了，去「找附近」里点「校正」'); first = false;
  }, () => { navigator.geolocation.clearWatch(watch); watch = null; $('#gps').classList.remove('on'); setPicking(true); }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 10000 });
}

// ---------- 面板 ----------
function sheet(s) { $('#sheet').dataset.s = document.body.dataset.sheet = s; }
let cardY = 0; function showCard(on) {                        // 手机半屏时详情卡会盖住列表，关掉后回到原来滚到的位置
  const b = $('#body'), c = $('#card'); if (on && c.hidden) cardY = b.scrollTop; c.hidden = !on; $('#sheet').classList.toggle('card', on); if (on) c.scrollTop = 0; else { if (!b.scrollTop) b.scrollTop = cardY; if (R3) R3.parade.visible = false; }
}
function select(id) {
  const p = byId[id], i = st.stops.findIndex(s => s.id === id), o = me || GATE.p, m = nav.dist(o, p.p), c = $('#card'); if (id === 'gate') { R3?.fly(p.p, 200); return; }
  const facts = [LANDS[p.land]?.n, p.k === 'ride' && (p.h ? `身高 ≥ ${p.h} cm` : p.d.includes('身高') ? '' : '身高不限'), p.k === 'ride' && !p.s && `现在估计排 ${waitAt(p, Math.min(CLOSE, Math.max(510, nowMin())), st.crowd)} 分`, p.k === 'show' && (p.slots.length ? `参考场次 ${p.slots.join('、')}` : '场次看 App'), p.ride && `${p.k === 'show' ? '时长' : '体验'}约 ${p.ride} 分`].filter(Boolean);
  c.innerHTML = `<button class="x" aria-label="关闭">×</button><h2>${p.n}</h2>${p.s ? `<p class="warn">${p.s}</p>` : ''}<p class="facts">${facts.map(f => `<span>${f}</span>`).join('')}</p>${p.d ? `<p>${p.d}</p>` : ''}<div class="row"><button class="pri" data-a="go">${me ? '从我这里' : '从入口'}走 ${Math.ceil(m / SPEED)} 分钟</button>${p.k in KINDS && p.k !== 'food' ? '' : `<button data-a="add">${i < 0 ? '加进路线' : '移出路线'}</button>`}</div>`;
  showCard(true); c.querySelector('.x').onclick = () => showCard(false);
  c.querySelector('[data-a=go]').onclick = () => { showCard(false); showLeg(o, id); };
  const add = c.querySelector('[data-a=add]'); if (add) add.onclick = () => { if (i < 0) addStop(id); else { st.stops.splice(i, 1); open = -1; toast('已移出路线'); } st.preset = -1; showCard(false); clearLeg(); refresh(); };
  if (R3) { R3.parade.visible = id === 'parade'; R3.fly(p.p, id === 'parade' ? 420 : 210); } if (!WIDE.matches && $('#sheet').dataset.s === 'full') sheet('half');
}
function addStop(id, slot) {                                   // 插到总耗时增加最少的位置
  const p = byId[id], s = { id }; if (p.k === 'show') s.slot = slot || p.slots[0] || ''; const o = options(), n = st.stops.filter(x => x.done).length; let best = st.stops.length, bc = 1e9;
  for (let i = st.live ? n : 0; i <= st.stops.length; i++) { const l = st.stops.slice(); l.splice(i, 0, s); const r = simulate(nav, st.live ? l.filter(x => !x.done) : l, o), c = r.end + r.walk / SPEED + r.rows.filter(x => x.warn.startsWith('晚到')).length * 500; if (c < bc) { bc = c; best = i; } }
  st.stops.splice(best, 0, s); st.preset = -1; toast(`已加到第 ${best + 1} 站`);
}
const rowHtml = (s, i) => {
  const p = byId[s.id], r = plan.rows.find(x => x.s === s), on = open === i;
  if (!r) return `<li class="stop done"><button class="main" data-i="${i}" data-a="undo"><time>✓</time><span><b>${p.n}</b><small>玩过了，点一下恢复</small></span></button></li>`;
  const w = p.k === 'show' ? (r.wait ? `提前 ${mins(r.wait)}到` : '') : r.wait ? `${p.k === 'food' ? '取餐' : '排队'} ${mins(r.wait)}` : '不用排';
  return `<li class="stop ${on ? 'open' : ''}" style="--c:${LANDS[p.land]?.c || '#48566a'}"><button class="main" data-i="${i}" data-a="open"><time>${toStr(p.k === 'show' && s.slot ? r.begin : r.arrive)}</time><span><b>${p.n}</b><small>走 ${r.go} 分${w ? '，' + w : ''}${p.k === 'show' && s.slot ? `（${toStr(r.arrive)} 到）` : ''}</small>${r.warn ? `<em>${r.warn}</em>` : ''}</span><i>${plan.rows.indexOf(r) + 1}</i></button>${on ? `<div class="edit">${p.k === 'show' ? `<label>场次 <input type="time" value="${s.slot || ''}" data-i="${i}" data-a="slot"></label>${p.slots.map(x => `<button data-i="${i}" data-a="slotset" data-v="${x}" class="${x === s.slot ? 'on' : ''}">${x}</button>`).join('')}` : `<span class="step">${p.k === 'food' ? '取餐' : '排队'} <button data-i="${i}" data-a="w-" aria-label="减 5 分钟">−</button><b>${r.wait} 分</b><button data-i="${i}" data-a="w+" aria-label="加 5 分钟">+</button></span>${s.wait != null ? `<button data-i="${i}" data-a="wauto">恢复估算</button>` : ''}`}<div class="row"><button class="pri" data-i="${i}" data-a="go">看怎么走</button><button data-i="${i}" data-a="done">玩过了</button><button data-i="${i}" data-a="up" aria-label="上移">↑</button><button data-i="${i}" data-a="down" aria-label="下移">↓</button><button data-i="${i}" data-a="del">删除</button></div></div>` : ''}</li>`;
};
const views = {
  route: () => `<div class="chips">${PRESETS.map((p, i) => `<button data-a="preset" data-i="${i}" class="${st.preset === i ? 'on' : ''}">${p.n}</button>`).join('')}</div>
    <div class="sum"><div><b>${plan.rows.length}</b>站</div><div><b>${(plan.walk / 1000).toFixed(1)}</b>公里</div><div><b>${mins(plan.queue)}</b>排队</div><div><b>${plan.rows.length ? toStr(plan.end) : '--:--'}</b>结束</div></div>
    <div class="set"><label>${st.live ? '从现在算' : '入园'} ${st.live ? `<b>${toStr(options().start)}</b>` : `<input type="time" value="${st.start}" data-a="start">`}</label><label>人流 <select data-a="crowd">${[[.6, '少'], [1, '旺季'], [1.4, '爆满']].map(([v, n]) => `<option value="${v}" ${v === st.crowd ? 'selected' : ''}>${n}</option>`).join('')}</select></label><button data-a="live" class="${st.live ? 'on' : ''}">${st.live ? '改回整天' : '从现在重算'}</button></div>
    <ol>${st.stops.map(rowHtml).join('') || '<li class="empty">还没有安排。去「项目」里挑几个，或者点上面的现成路线。</li>'}</ol>
    <div class="row wide"><button class="pri" data-a="play">▶ 播放路线</button><button data-a="opt">自动排序</button><button data-a="copy">复制文字</button><button data-a="clear">清空</button></div>
    <p class="note">排队时间是按时段估的，当天看到 App 的真实数字后，点开那一站改一下，后面的时间会跟着变。</p>`,
  near: () => { const o = me || GATE.p, l = [...FOODS, ...FACILITIES].filter(p => p.k === nearKind).map(p => [p, nav.dist(o, p.p)]).sort((a, b) => a[1] - b[1]); return `<div class="chips">${Object.entries(KINDS).map(([k, v]) => `<button data-a="kind" data-v="${k}" class="${k === nearKind ? 'on' : ''}">${v[0]} ${v[1]}</button>`).join('')}</div><div class="set"><span>从<b>${me ? '我的位置' : '乐园入口'}</b>算起</span><button data-a="pick">在图上点位置</button><button data-a="gcj" class="${st.gcj ? 'on' : ''}">${st.gcj ? '校正已开' : '定位偏了？校正'}</button></div><ul>${l.map(([p, m]) => `<li><button class="main" data-a="near" data-v="${p.id}"><time>${Math.ceil(m / SPEED)} 分</time><span><b>${p.n}</b><small>${meters(m)}${p.land ? '，' + LANDS[p.land].n : ''}${p.d ? '，' + p.d : ''}</small></span></button></li>`).join('')}</ul><p class="note">点一个就画出路线。位置取自公开地图，现场以指示牌为准。</p>`; },
  time: () => { const l = [[HOURS.open, '开园', '安检和闸机要排队，提前 45 分钟到更稳'], ...SHOWS.flatMap(s => s.slots.map(t => [t, s.n, s.d, s.id])), [HOURS.close, '闭园', '']].sort((a, b) => toMin(a[0]) - toMin(b[0])); return `<p class="note top">${HOURS.note}。临时改动很常见，入园后先在官方 App 里核对。</p><ul>${l.map(([t, n, d, id]) => `<li><button class="main" ${id ? `data-a="show" data-v="${id}" data-t="${t}"` : 'disabled'}><time>${t}</time><span><b>${n}</b><small>${d}</small></span></button>${id ? `<button class="plus" data-a="addshow" data-v="${id}" data-t="${t}" aria-label="加进路线">+</button>` : ''}</li>`).join('')}</ul><h3>场次要当天查的</h3><ul>${SHOWS.filter(s => !s.slots.length).map(s => `<li><button class="main" data-a="show" data-v="${s.id}"><time>待查</time><span><b>${s.n}</b><small>${s.d}加进路线后可以填时间</small></span></button><button class="plus" data-a="addshow" data-v="${s.id}" aria-label="加进路线">+</button></li>`).join('')}</ul>`; },
  rides: () => Object.entries(LANDS).map(([k, l]) => { const r = RIDES.filter(p => p.land === k); return r.length ? `<h3 style="--c:${l.c}">${l.n}</h3><ul>${r.map(p => { const i = st.stops.some(s => s.id === p.id); return `<li class="${p.s ? 'off' : ''}"><button class="main" data-a="ride" data-v="${p.id}"><time>${p.s ? '停运' : p.w ? `~${p.w} 分` : '免排'}</time><span><b>${p.n}</b><small>${p.h ? `身高 ≥ ${p.h} cm，` : ''}${p.d}</small></span></button>${p.s ? '' : `<button class="plus ${i ? 'on' : ''}" data-a="toggle" data-v="${p.id}" aria-label="${i ? '移出路线' : '加进路线'}">${i ? '✓' : '+'}</button>`}</li>`; }).join('')}</ul>` : ''; }).join('') + '<p class="note">左边是旺季白天的排队估算。</p>',
};
function draw() { const b = $('#body'), y = b.scrollTop; b.innerHTML = views[tab](); b.scrollTop = y; document.querySelectorAll('#tabs button').forEach(x => x.setAttribute('aria-selected', x.dataset.t === tab)); const n = plan.rows[0]; $('#next').textContent = n ? `${st.live ? '下一站' : '第一站'}：${n.poi.n}，走 ${n.go} 分` : '还没有安排'; }
function reveal() { const e = $('#body .open'); if (!e) return; const b = $('#body'), r = e.getBoundingClientRect(), q = b.getBoundingClientRect(); b.scrollTop += r.bottom > q.bottom ? Math.min(r.bottom - q.bottom, r.top - q.top) : Math.min(0, r.top - q.top); }   // 展开的那一站整个露出来
function copyText() {
  const s = `上海迪士尼路线（走 ${(plan.walk / 1000).toFixed(1)} 公里）\n` + plan.rows.map((r, i) => `${toStr(r.poi.k === 'show' && r.s.slot ? r.begin : r.arrive)} ${i + 1}. ${r.poi.n}${r.poi.k === 'ride' && r.wait ? `（约排 ${r.wait} 分）` : ''}`).join('\n');
  const old = () => { const t = document.createElement('textarea'); t.value = s; document.body.append(t); t.select(); const ok = document.execCommand('copy'); t.remove(); toast(ok ? '已复制，可以直接粘贴到微信' : '复制失败，请截图'); };
  if (navigator.clipboard && isSecureContext) navigator.clipboard.writeText(s).then(() => toast('已复制，可以直接粘贴到微信'), old); else old();
}
$('#body').addEventListener('click', e => {
  const b = e.target.closest('[data-a]'); if (!b || b.matches('input,select')) return; const i = +b.dataset.i, v = b.dataset.v, s = st.stops[i], a = b.dataset.a, row = s && plan.rows.find(r => r.s === s);
  const edit = { preset() { st.stops = fromPreset(PRESETS[i]); st.preset = i; st.live = false; open = -1; toast(PRESETS[i].d); }, live() { st.live = !st.live; open = -1; if (st.live) { const n = nowMin(); toast(n < 510 || n > CLOSE ? '现在不在营业时间，先按开园时间算' : me ? '从你的位置和现在的时间重排了时间' : '按现在的时间算。点「定位」会更准'); } },
    'w-'() { s.wait = Math.max(0, row.wait - 5); }, 'w+'() { s.wait = row.wait + 5; }, wauto() { delete s.wait; }, slotset() { s.slot = v; }, done() { s.done = true; if (!st.live) { st.live = true; } st.stops.splice(i, 1); st.stops.splice(st.stops.filter(x => x.done).length, 0, s); open = -1; }, undo() { delete s.done; if (!st.stops.some(x => x.done)) st.live = false; },
    up() { if (i) { [st.stops[i - 1], st.stops[i]] = [s, st.stops[i - 1]]; open = i - 1; st.preset = -1; } }, down() { if (i < st.stops.length - 1) { [st.stops[i + 1], st.stops[i]] = [s, st.stops[i + 1]]; open = i + 1; st.preset = -1; } }, del() { st.stops.splice(i, 1); open = -1; st.preset = -1; },
    opt() { const o = options(), d = st.live ? st.stops.filter(x => x.done) : [], was = plan.end, wq = plan.queue + plan.walk / SPEED; st.stops = [...d, ...optimize(nav, todo(), o)]; open = -1; const r = simulate(nav, todo(), o), g = Math.round(wq - r.queue - r.walk / SPEED); toast(g > 0 ? `排好了，走路加排队少 ${g} 分钟` : r.end < was ? '排好了' : '已经是比较顺的顺序'); }, clear() { st.stops = []; st.preset = -1; open = -1; },
    gcj() { st.gcj = !st.gcj; toast(st.gcj ? '校正已开，重新点一次定位' : '校正已关'); }, addshow() { addStop(v, b.dataset.t); }, toggle() { const k = st.stops.findIndex(x => x.id === v); if (k < 0) addStop(v); else { st.stops.splice(k, 1); st.preset = -1; toast('已移出路线'); } } };
  const act = { open() { open = open === i ? -1 : i; draw(); reveal(); if (open >= 0) R3?.fly(byId[s.id].p, 230); }, go() { const k = plan.rows.indexOf(row); showLeg(k ? plan.rows[k - 1].poi.p : options().from, s.id); }, play: startPlay, copy: copyText, kind() { nearKind = v; draw(); syncLabels(); }, pick() { setPicking(true); }, near() { showLeg(me || GATE.p, v); }, show() { select(v); }, ride() { select(v); } };
  if (edit[a]) { leg = null; $('#leg').hidden = true; stopPlay(); edit[a](); refresh(); } else act[a]?.();
});
$('#body').addEventListener('change', e => { const a = e.target.dataset.a, v = e.target.value; if (a === 'start' && v) st.start = v; else if (a === 'crowd') st.crowd = +v; else if (a === 'slot') st.stops[+e.target.dataset.i].slot = v; else return; refresh(); });
$('#tabs').addEventListener('click', e => { const t = e.target.closest('[data-t]')?.dataset.t; if (!t) return; const s = $('#sheet').dataset.s; if (t === tab && s !== 'min') { if (!$('#card').hidden) { showCard(false); return; } if (!WIDE.matches) sheet('min'); return; } tab = t; if (s === 'min') sheet('half'); showCard(false); draw(); $('#body').scrollTop = 0; syncLabels(); });
{ const h = $('#grip'); let y0 = null, moved; const L = ['min', 'half', 'full']; h.addEventListener('pointerdown', e => { y0 = e.clientY; moved = 0; h.setPointerCapture(e.pointerId); }); h.addEventListener('pointermove', e => { if (y0 !== null) moved = e.clientY - y0; }); h.addEventListener('pointerup', () => { const i = L.indexOf($('#sheet').dataset.s); sheet(L[Math.abs(moved) < 8 ? (i === 1 ? 2 : 1) : Math.max(0, Math.min(2, i + (moved < 0 ? 1 : -1)))]); y0 = null; }); }
$('#mode').onclick = () => R3?.setMode({ day: 'dusk', dusk: 'night', night: 'day' }[R3.mode]); $('#gps').onclick = locate; $('#home').onclick = () => { stopPlay(); clearLeg(); showCard(false); R3?.fly([85, -20], !WIDE.matches ? 1500 : 760, new THREE.Vector3(.52, 0, .85).normalize()); };
$('#leg button').onclick = clearLeg; $('#play button').onclick = stopPlay;

plan = simulate(nav, todo(), options()); sheet('half');
setTimeout(() => { try { init3D(); } catch (err) { console.error(err); $('#fail').hidden = false; } $('#load').remove(); refresh(); if (R3 && !WIDE.matches) R3.fly([85, -20], 1500, new THREE.Vector3(.52, 0, .85).normalize()); }, 30);
setInterval(() => { if (st.live && open < 0 && !document.activeElement?.matches('input,select')) refresh(); }, 60000);
try { if ('serviceWorker' in navigator && isSecureContext && location.protocol.startsWith('http')) navigator.serviceWorker.register('sw.js').catch(() => {}); } catch { /* 受限的内嵌窗口不让用，跳过 */ }
window.__map = { get R3() { return R3; }, get plan() { return plan; }, st, setMe, select, nav };

// 静态版：手机文件预览等不运行脚本的地方看到的内容。打包时生成，写进同一个 index.html。
import { LANDS, GATE, RIDES, SHOWS, FOODS, FACILITIES, KINDS, PRESETS, HOURS } from './data.js';
import { makeNav, simulate, toMin, toStr } from './plan.js';

const URL_ = 'https://guangxianzhu.github.io/GeneralUsing/shanghai-disney-map/';
const BOX = [-345, -365, 900, 740];                            // 左、上、宽、高（米，y 向下）
const pairs = p => { const r = []; for (let i = 0; i < p.length; i += 2) r.push([p[i] / 10, p[i + 1] / 10]); return r; };
const inBox = p => p.some(([x, y]) => x > BOX[0] - 40 && x < BOX[0] + BOX[2] + 40 && -y > BOX[1] - 40 && -y < BOX[1] + BOX[3] + 40);
const d = (p, z = '') => 'M' + p.map(([x, y]) => `${Math.round(x)} ${Math.round(-y)}`).filter((s, i, a) => s !== a[i - 1]).join('L') + z;
const hhmm = (r) => toStr(r.poi.k === 'show' && r.s.slot ? r.begin : r.arrive);

function baseMap(P) {
  const area = (list, c) => `<path fill="${c}" d="${list.map(o => pairs(o.p)).filter(inBox).map(p => d(p, 'Z')).join('')}"/>`;
  const road = (ks, c, w) => `<path fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" d="${P.path.filter(o => ks.includes(o.k)).map(o => pairs(o.p)).filter(inBox).map(p => d(p)).join('')}"/>`;
  return `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><symbol id="base" viewBox="${BOX.join(' ')}"><rect x="${BOX[0]}" y="${BOX[1]}" width="${BOX[2]}" height="${BOX[3]}" fill="#e6ead9"/>${area([...P.forest, ...P.garden, ...P.grass], '#c3d6a8')}${area(P.water, '#9cc9dc')}${area(P.water.flatMap(o => (o.h || []).map(p => ({ p }))), '#c3d6a8')}${road(['footway', 'path', 'steps'], '#fff', 4)}${road(['pedestrian'], '#fff', 13)}${area(P.building, '#c9c3ba')}</symbol></svg>`;
}
function lands(dots, line) {                                   // 区域名躲开编号、路线和别的区域名，尽量少挪
  const put = [];
  return Object.values(LANDS).map(l => {
    const w = l.n.length * 13.5 + 3; let best, bc = 1e9;
    for (let y = -100; y <= 100; y += 5) for (let x = -100; x <= 100; x += 5) {
      const X = l.at[0] + x, Y = -l.at[1] + y; if (X - w < BOX[0] || X + w > BOX[0] + BOX[2] || Y < BOX[1] + 30) continue;
      const hit = (list, a, b) => list.filter(q => Math.abs(q[0] - X) < a && Math.abs(q[1] - Y + 9) < b).length;
      const c = Math.hypot(x, y) + 400 * hit(dots, w + 25, 38) + 400 * hit(put, w + 58, 32) + 6 * Math.min(12, hit(line, w + 5, 19)); if (c < bc) { bc = c; best = [X, Y]; }
    }
    put.push([best[0], best[1] - 9]); return `<text x="${Math.round(best[0])}" y="${Math.round(best[1])}" fill="${l.c}">${l.n}</text>`;
  }).join('');
}
const map = (label, dots, way, marks, line = []) => `<svg class="map" viewBox="${BOX.join(' ')}" role="img" aria-label="${label}"><use href="#base" x="${BOX[0]}" y="${BOX[1]}" width="${BOX[2]}" height="${BOX[3]}"/>${way}<g class="land">${lands(dots, line)}</g><g class="dots">${marks}</g></svg>`;
function spread(pts, gap) {                                    // 挨得太近的编号互相推开一点
  const q = pts.map(p => [p[0], -p[1]]);
  for (let k = 0; k < 60; k++) for (let i = 0; i < q.length; i++) for (let j = 0; j < i; j++) { const x = q[i][0] - q[j][0] || .1, y = q[i][1] - q[j][1], L = Math.hypot(x, y); if (L < gap) { const m = (gap - L) / 2 / L; q[i][0] += x * m; q[i][1] += y * m; q[j][0] -= x * m; q[j][1] -= y * m; } }
  return q;
}
const dense = legs => legs.flatMap(p => p.slice(1).flatMap((q, i) => { const n = Math.ceil(Math.hypot(q[0] - p[i][0], q[1] - p[i][1]) / 8) || 1; return Array.from({ length: n }, (_, k) => [p[i][0] + (q[0] - p[i][0]) * k / n, -(p[i][1] + (q[1] - p[i][1]) * k / n)]); }));   // 路线每 8 米取一个点
const dot = ([x, y], t, c) => `<circle cx="${Math.round(x)}" cy="${Math.round(y)}" r="22" fill="${c}"/><text x="${Math.round(x)}" y="${Math.round(y) + 9}">${t}</text>`;

export function staticHtml(P, NAV) {
  const nav = makeNav(NAV);
  const routes = PRESETS.map(pre => {
    const r = simulate(nav, pre.s.map(s => Array.isArray(s) ? { id: s[0], slot: s[1] } : { id: s }), { start: toMin(HOURS.open), from: GATE.p, crowd: 1, close: toMin(HOURS.close) });
    let a = GATE.p; const legs = r.rows.map(x => { const p = nav.path(a, x.poi.p); a = x.poi.p; return p; }), at = spread([GATE.p, ...r.rows.map(x => x.poi.p)], 47);
    return `<h2>${pre.n}</h2><p>${pre.d}。共 ${r.rows.length} 站，走 ${(r.walk / 1000).toFixed(1)} 公里，${toStr(r.end)} 结束。</p>`
      + map(`${pre.n}路线图`, at, `<path class="way" d="${legs.map(p => d(p)).join('')}"/>`, at.map((p, i) => i ? dot(p, i, '#e8405e') : dot(p, '入', '#1c2a38')).join(''), dense(legs))
      + `<ol>${r.rows.map((x, i) => `<li><time>${hhmm(x)}</time><span><b>${i + 1}. ${x.poi.n}</b><small>走 ${x.go} 分${x.poi.k === 'show' ? `，${toStr(x.arrive)} 到` : x.wait ? `，${x.poi.k === 'food' ? '取餐' : '排队'}约 ${x.wait} 分` : '，不用排'}</small></span></li>`).join('')}</ol>`;
  }).join('');
  const C = { wc: ['厕', '#1677ff'], food: ['餐', '#c2571a'], med: ['医', '#d0312d'], baby: ['婴', '#a23b8f'], lock: ['存', '#48566a'], help: ['服', '#2c8a57'] };
  const pts = [...FOODS, ...FACILITIES].filter(p => C[p.k]), at = spread(pts.map(p => p.p), 45);
  const near = map('洗手间、餐饮和服务设施位置图', at, '', at.map((p, i) => dot(p, ...C[pts[i].k])).join(''))
    + `<p>${Object.entries(C).map(([k, [t, c]]) => `<i style="background:${c}">${t}</i>${KINDS[k][1]}`).join(' ')}</p>`;
  const shows = SHOWS.flatMap(s => s.slots.length ? s.slots.map(t => [t, s]) : [['待查', s]]).sort((a, b) => a[0] < b[0] ? -1 : 1);
  return `${baseMap(P)}<h1>上海迪士尼游玩地图（静态版）</h1>
<div class="tip"><b>你现在看到的是静态版。</b>手机的文件预览不运行网页程序，所以 3D 画面、定位和改行程用不了。想用完整版，在浏览器里打开：<a href="${URL_}">${URL_}</a>打开过一次后，断网也能再打开。</div>
${routes}<h2>找附近</h2>${near}
<h2>演出参考场次</h2><ol>${shows.map(([t, s]) => `<li><time>${t}</time><span><b>${s.n}</b><small>${s.d.replace('，绿色虚线是巡游路线', '')}</small></span></li>`).join('')}</ol>
<h2>项目和身高要求</h2>${Object.entries(LANDS).map(([k, l]) => { const r = RIDES.filter(p => p.land === k); return r.length ? `<h3 style="--c:${l.c}">${l.n}</h3><ol>${r.map(p => `<li><time>${p.s ? '停运' : p.w ? `~${p.w} 分` : '免排'}</time><span><b>${p.n}</b><small>${p.h ? `身高 ≥ ${p.h} cm，` : ''}${p.d}</small></span></li>`).join('')}</ol>` : ''; }).join('')}
<p>${HOURS.note}：开园 ${HOURS.open}，闭园 ${HOURS.close}。排队时间是旺季估算，当天以乐园官方 App 为准。地图数据 © OpenStreetMap 贡献者。</p>`;
}

// 步行导航和排程，不依赖浏览器，可以直接用 Node 测。
import { byId } from './data.js';

export const SPEED = 60;                       // 园内步行，米/分钟（人多，按慢走算）
export const toMin = s => { const [h, m] = s.split(':'); return +h * 60 + +m; };
export const toStr = m => { m = Math.round(m); return `${String(Math.floor(m / 60) % 24).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`; };

export function makeNav(raw) {
  const X = [], Y = [], adj = [];
  for (let i = 0; i < raw.n.length; i += 2) { X.push(raw.n[i] / 10); Y.push(raw.n[i + 1] / 10); adj.push([]); }
  const main = new Set();
  const link = (a, b, w) => { const d = Math.hypot(X[a] - X[b], Y[a] - Y[b]); adj[a].push([b, d, w]); adj[b].push([a, d, w]); if (w === 1) main.add(a).add(b); };
  for (const [a, b, w10] of raw.e) {           // 长边切成小段，吸附位置才准
    const L = Math.hypot(X[a] - X[b], Y[a] - Y[b]), k = Math.max(1, Math.ceil(L / 8)); let prev = a;
    for (let i = 1; i < k; i++) { X.push(X[a] + (X[b] - X[a]) * i / k); Y.push(Y[a] + (Y[b] - Y[a]) * i / k); adj.push([]); link(prev, X.length - 1, w10 / 10); prev = X.length - 1; }
    link(prev, b, w10 / 10);
  }
  const snap = ([x, y]) => { let b = -1, d = 1e18; for (const i of main) { const q = (X[i] - x) ** 2 + (Y[i] - y) ** 2; if (q < d) { d = q; b = i; } } return [b, Math.sqrt(d)]; };
  const cache = new Map();
  function from(s) {
    if (cache.has(s)) return cache.get(s);
    const n = X.length, cost = new Float64Array(n).fill(Infinity), len = new Float64Array(n), prev = new Int32Array(n).fill(-1), heap = [[0, s]];
    cost[s] = 0;
    while (heap.length) {
      const [c, u] = heap[0], last = heap.pop();
      if (heap.length) { let i = 0; heap[0] = last; for (;;) { let m = i, l = 2 * i + 1; if (l < heap.length && heap[l][0] < heap[m][0]) m = l; if (l + 1 < heap.length && heap[l + 1][0] < heap[m][0]) m = l + 1; if (m === i) break; [heap[i], heap[m]] = [heap[m], heap[i]]; i = m; } }
      if (c > cost[u]) continue;
      for (const [v, d, w] of adj[u]) if (c + d * w < cost[v]) {
        cost[v] = c + d * w; len[v] = len[u] + d; prev[v] = u;
        let i = heap.push([cost[v], v]) - 1; while (i) { const p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; [heap[i], heap[p]] = [heap[p], heap[i]]; i = p; }
      }
    }
    const r = { cost, len, prev }; if (cache.size > 80) cache.clear(); cache.set(s, r); return r;
  }
  const dist = (a, b) => { const [s, d1] = snap(a), [t, d2] = snap(b); return s === t ? Math.hypot(a[0] - b[0], a[1] - b[1]) : from(s).len[t] + d1 + d2; };
  const path = (a, b) => {
    const [s] = snap(a), [t] = snap(b), { prev } = from(s), mid = [];
    for (let i = t; i !== -1; i = prev[i]) mid.push([X[i], Y[i]]);
    return [a, ...mid.reverse(), b];
  };
  return { X, Y, adj, main, snap, dist, path };
}

// 一天里排队长短的大致走势：开园短、午后最长、晚上回落
const CURVE = [[510, .3], [540, .5], [600, .8], [660, 1], [900, 1], [1020, .85], [1110, .7], [1200, .5], [1290, .35]];
export function crowdAt(t) {
  if (t <= CURVE[0][0]) return CURVE[0][1];
  for (let i = 1; i < CURVE.length; i++) if (t <= CURVE[i][0]) { const [a, x] = CURVE[i - 1], [b, y] = CURVE[i]; return x + (y - x) * (t - a) / (b - a); }
  return CURVE.at(-1)[1];
}
export const waitAt = (poi, t, crowd = 1) => Math.round((poi.w || 0) * crowdAt(t) * crowd / 5) * 5;

export function simulate(nav, stops, { start, from, crowd = 1, close = 1290 }) {
  let t = start, at = from, walk = 0, queue = 0; const rows = [];
  for (const s of stops) {
    const poi = byId[s.id], m = nav.dist(at, poi.p), go = Math.max(1, Math.ceil(m / SPEED)), arrive = t + go;
    let wait, begin, warn = '';
    if (poi.k === 'show') {
      if (s.slot) { begin = toMin(s.slot); wait = Math.max(0, begin - arrive); if (arrive > begin) { warn = `晚到 ${arrive - begin} 分钟，前面要省时间`; begin = arrive; } else if (wait < poi.early) warn = `只提前 ${wait} 分钟到，位置可能不好`; else if (wait > 75) warn = `有 ${wait} 分钟空档，可以在前面再加一站`; }
      else { wait = 0; begin = arrive; warn = '场次没填，去 App 查了再填'; }
    } else { wait = s.wait ?? (poi.k === 'food' ? 10 : waitAt(poi, arrive, crowd)); begin = arrive + wait; }
    const dur = s.dur ?? (poi.k === 'food' ? 40 : poi.ride ?? 5), leave = begin + dur;
    if (poi.s) warn = poi.s;
    if (!warn && begin > close) warn = '已经闭园了';
    rows.push({ s, poi, m, go, arrive, wait, begin, dur, leave, warn });
    walk += m; if (poi.k === 'ride') queue += wait; t = leave; at = poi.p;
  }
  return { rows, walk, queue, end: t };
}

// 自动排序：反复试「挪一站」和「换两站」，演出按场次卡点，吃饭尽量落在饭点
export function optimize(nav, stops, opt) {
  const score = list => {
    const r = simulate(nav, list, opt); let c = r.end - opt.start + r.walk / SPEED * .5, prevMeal = -999;
    for (const x of r.rows) {
      if (x.poi.k === 'show' && x.s.slot) { const late = x.arrive - toMin(x.s.slot); if (late > 0) c += 500 + late * 5; else if (-late < x.poi.early) c += (x.poi.early + late) * 1.5; }
      if (x.poi.k === 'food') { const off = Math.min(Math.abs(x.arrive - 705), Math.abs(x.arrive - 1050)); c += Math.max(0, off - 45) * 1.5; if (x.arrive - prevMeal < 240) c += 200; prevMeal = x.arrive; }
      if (x.begin > (opt.close ?? 1290)) c += 300;
    }
    return c;
  };
  let best = stops.slice(), bs = score(best), better = true;
  for (let round = 0; better && round < 12; round++) {
    better = false;
    for (let i = 0; i < best.length; i++) for (let j = 0; j < best.length; j++) {
      if (i === j) continue;
      const a = best.slice(); a.splice(j, 0, ...a.splice(i, 1));
      const b = best.slice(); [b[i], b[j]] = [b[j], b[i]];
      for (const c of [a, b]) { const v = score(c); if (v < bs - .01) { best = c; bs = v; better = true; } }
    }
  }
  return best;
}

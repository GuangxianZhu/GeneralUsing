// 路线和排程的自检：node test.mjs
import fs from 'node:fs';
import assert from 'node:assert/strict';
import { ALL, GATE, PRESETS, byId } from './src/data.js';
import { makeNav, simulate, optimize, toMin, toStr } from './src/plan.js';

const nav = makeNav(JSON.parse(fs.readFileSync(new URL('./src/nav.json', import.meta.url))));
for (const p of ALL) {
  const [, off] = nav.snap(p.p), d = nav.dist(GATE.p, p.p);
  assert(Number.isFinite(d) && d < 1500, `${p.n} 走不到`);
  if (off > 45) console.log(`注意：${p.n} 离步行道 ${off.toFixed(0)} 米`);
}
assert.equal(new Set(ALL.map(p => p.id)).size, ALL.length, 'id 重复');
const d1 = nav.dist(byId.zoo.p, byId.tron.p), d2 = nav.dist(byId.tron.p, byId.zoo.p);
assert(Math.abs(d1 - d2) < 30, '来回距离差太多');
for (const pre of PRESETS) {
  const stops = pre.s.map(s => Array.isArray(s) ? { id: s[0], slot: s[1] } : { id: s });
  const opt = { start: toMin('08:30'), from: GATE.p, crowd: 1 }, r = simulate(nav, stops, opt), o = simulate(nav, optimize(nav, stops, opt), opt);
  console.log(`\n${pre.n}：走 ${(r.walk / 1000).toFixed(1)} km，排队 ${r.queue} 分，${toStr(r.end)} 结束；自动排序后 走 ${(o.walk / 1000).toFixed(1)} km，排队 ${o.queue} 分，${toStr(o.end)}`);
  for (const x of r.rows) console.log(`  ${toStr(x.arrive)} ${x.poi.n} 走${x.go} 等${x.wait} → ${toStr(x.leave)} ${x.warn}`);
  console.log('  自动：' + o.rows.map(x => `${toStr(x.arrive)}${x.poi.n.slice(0, 5)}`).join(' > '));
  for (const x of [...r.rows, ...o.rows]) assert(!x.warn.startsWith('晚到') && !x.poi.s, `${pre.n} / ${x.poi.n}：${x.warn || x.poi.s}`);
}
console.log('\n全部通过');

// 养成节奏模拟：虚拟玩家从零开始，每天通勤两次、每次打 5 局，看多久打过每个区域的 BOSS
// 每次打开：收前哨产出、处理反扑、领任务、开补给箱、扫荡、升级、穿装备
// 用法：node tools/progress.js [种子] [最多局数]
const path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
const { Game } = require(path.join(__dirname, '../js/engine.js'));
const M = require(path.join(__dirname, '../js/meta.js'));

let seed = Number(process.argv[2] || 1);
const maxRuns = Number(process.argv[3] || 400);
const rand = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };

const P = M.newProfile();
const T0 = Date.parse('2026-12-01T07:30:00+09:00');
let now = T0;
const PRIORITY = [['research', 'r_dmg'], ['defense', 'd_wall'], ['research', 'r_luck'], ['defense', 'd_turret'], ['research', 'r_crit'],
  ['research', 'r_reroll'], ['defense', 'd_armor'], ['research', 'r_xp'], ['research', 'r_boom'], ['research', 'r_elec'], ['research', 'r_fire'],
  ['research', 'r_ice'], ['research', 'r_ball'], ['research', 'r_laser'],
  ['research', 'r_start'], ['research', 'r_slot'], ['defense', 'd_mine'], ['defense', 'd_regen']];

function spend() {
  for (;;) {
    let best = null, bc = 1e18;
    for (const [table, id] of PRIORITY) {
      const def = (table === 'research' ? M.RESEARCH : M.DEFENSE).find(d => d.id === id);
      const lv = P[table][id] || 0;
      if (lv >= def.max || !M.reqMet(P, def)) continue;
      const c = M.costOf(def, lv);
      const v = c.coin + c.chip * 150;
      if (P.coins >= c.coin && P.chips >= c.chip && v < bc) { bc = v; best = [def, table]; }
    }
    if (!best || !M.upgrade(P, best[0], best[1])) break;
  }
}

function gearUp() {
  M.autoEquip(P);
  for (let r = 0; r < 3; r++) while (M.mergeOnce(P, r, rand)) { /* 合到不能合 */ }
  M.autoEquip(P);
  if (P.bag.length > 40) M.salvage(P, P.bag.filter(it => !M.isEquipped(P, it) && it.rar < 2).map(it => it.id));
}

function play(node) {
  const B = M.bonus(P);
  const region = M.REGIONS.find(r => r.id === node.region);
  const sg = M.siegeOf(P, node.id);
  const g = new Game({ diff: { level: 0, hp: node.hp * (sg ? 1.15 : 1), count: 1, wall: 1, reward: node.reward }, B, waves: node.waves, terrain: node.terrain,
    special: region.special, seed: (rand() * 1e9) | 0, showNumbers: false, H: 1400, ctx: { mode: 'node', id: node.id, build: 'balanced' } });
  let n = 0;
  while (g.state !== 'win' && g.state !== 'lose' && n < 30 * 900) {
    if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1 / 30);
    n++;
  }
  now += g.time / 2 * 1000;   // 2 倍速
  return { g, R: M.finishRun(P, g, { mode: 'node', id: node.id, build: 'balanced' }, rand, now) };
}

function session() {
  M.collect(P, now);
  M.updateSieges(P, now, rand);
  M.dailyEnsure(P, now);
  for (let i = 0; i < 3; i++) M.claimTask(P, now, i);
  M.claimBonus(P, now);
  M.openBox(P, now, rand, true);
  while (P.tickets >= M.BOX_COST) M.openBox(P, now, rand, false);
  // 燃料拿去扫荡最高的三星据点
  const three = Object.keys(P.nodes).filter(id => M.canSweep(P, id)).sort((a, b) => M.NODES[b].rec - M.NODES[a].rec);
  while (three.length && M.canSweep(P, three[0])) M.sweep(P, three[0], now, rand);
  gearUp(); spend();
}

let runs = 0, sessions = 0;
const bossAt = {};
while (runs < maxRuns) {
  session(); sessions++;
  for (let k = 0; k < 5 && runs < maxRuns; k++) {
    const pw = M.power(M.bonus(P));
    const open = M.REGIONS.filter(r => M.regionOpen(P, r)).flatMap(r => r.nodes).filter(n => M.nodeOpen(P, n.id));
    // 先守被围攻、失守的；再打还没三星且推荐不超过自己 1.15 倍的最高据点；否则刷最高的已通关据点
    let target = open.find(n => M.siegeOf(P, n.id) || (P.nodes[n.id] && P.nodes[n.id].lost));
    if (!target) target = open.filter(n => (P.nodes[n.id] ? P.nodes[n.id].stars : 0) < 3 && n.rec <= pw * 1.15).sort((a, b) => a.rec - b.rec).pop();
    if (!target) target = open.filter(n => P.nodes[n.id] && P.nodes[n.id].stars > 0).sort((a, b) => a.rec - b.rec).pop() || open[0];
    const { R } = play(target);
    runs++;
    if (target.boss && R.win && !bossAt[target.region]) {
      bossAt[target.region] = { runs, days: ((now - T0) / 864e5).toFixed(1), pw };
      console.log(`打过 ${M.REGIONS.find(r => r.id === target.region).name} BOSS：第 ${runs} 局，第 ${bossAt[target.region].days} 天，战力 ${pw}`);
    }
    gearUp(); spend();
  }
  if (runs % 50 === 0) console.log(`  …第 ${runs} 局，第 ${((now - T0) / 864e5).toFixed(1)} 天，战力 ${M.power(M.bonus(P))}`);
  // 两次通勤：早 7:30 / 晚 18:30
  const next = new Date(now); next.setMinutes(30); next.setSeconds(0);
  if (new Date(now).getHours() < 18) next.setHours(18); else { next.setDate(next.getDate() + 1); next.setHours(7); }
  now = next.getTime();
  if (bossAt.port) break;
}
console.log(`\n共 ${runs} 局，${sessions} 次打开，最终战力 ${M.power(M.bonus(P))}`);
console.log('资源:', JSON.stringify({ coins: P.coins, chips: P.chips, parts: P.parts, fuel: P.fuel, tickets: P.tickets, box: P.box.opened }));
console.log('研究:', JSON.stringify(P.research));
console.log('城防:', JSON.stringify(P.defense));
console.log('装备:', M.SLOTS.map(s => { const it = M.itemById(P, P.equip[s.k]); return it ? s.name + DATA.RARITY[it.rar].name + '+' + it.enh : s.name + '空'; }).join(' '));
console.log('失守中:', Object.keys(P.nodes).filter(id => P.nodes[id].lost).join(',') || '无');

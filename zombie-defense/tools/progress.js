// 养成节奏模拟：一个虚拟玩家从零开始打第一区域，看多少局能打过 BOSS
// 用法：node tools/progress.js [种子]
const path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
const { Game } = require(path.join(__dirname, '../js/engine.js'));
const M = require(path.join(__dirname, '../js/meta.js'));

let seed = Number(process.argv[2] || 1);
const rand = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };

const P = M.newProfile();
const region = M.REGIONS[0];
const PRIORITY = [['research', 'r_dmg'], ['defense', 'd_wall'], ['research', 'r_luck'], ['defense', 'd_turret'], ['research', 'r_crit'],
  ['research', 'r_reroll'], ['defense', 'd_armor'], ['research', 'r_xp'], ['research', 'r_boom'], ['research', 'r_elec'], ['research', 'r_fire'],
  ['research', 'r_start'], ['research', 'r_slot'], ['defense', 'd_mine'], ['defense', 'd_regen']];

function spend() {
  let bought = true;
  while (bought) {
    bought = false;
    let best = null, bc = 1e18;
    for (const [table, id] of PRIORITY) {
      const def = (table === 'research' ? M.RESEARCH : M.DEFENSE).find(d => d.id === id);
      const lv = P[table][id] || 0;
      if (lv >= def.max || !M.reqMet(P, def)) continue;
      const c = M.costOf(def, lv);
      const v = c.coin + c.chip * 150;
      if (P.coins >= c.coin && P.chips >= c.chip && v < bc) { bc = v; best = [def, table]; }
    }
    if (best) bought = M.upgrade(P, best[0], best[1]);
  }
}

function play(node) {
  const B = M.bonus(P);
  const g = new Game({ diff: { level: 0, hp: node.hp, count: 1, wall: 1, reward: node.reward }, B, waves: node.waves, terrain: node.terrain,
    special: region.special, seed: (rand() * 1e9) | 0, showNumbers: false, H: 1400, ctx: { mode: 'node', id: node.id } });
  let n = 0;
  while (g.state !== 'win' && g.state !== 'lose' && n < 30 * 900) {
    if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1 / 30);
    n++;
  }
  return { g, R: M.finishRun(P, g, { mode: 'node', id: node.id }, rand) };
}

let runs = 0, minutes = 0;
const firstWin = {}, tries = {};
console.log('局  据点        结果  星  战力  推荐  金币  芯片  装备');
while (runs < 150) {
  const pw = M.power(M.bonus(P));
  const open = region.nodes.filter(n => M.nodeOpen(P, n.id));
  // 优先打还没三星、推荐战力不超过自己 1.15 倍的最高据点；否则刷已通关的最高据点
  let target = open.filter(n => (P.nodes[n.id] ? P.nodes[n.id].stars : 0) < 3 && n.rec <= pw * 1.15).pop();
  if (!target) target = open.filter(n => P.nodes[n.id] && P.nodes[n.id].stars > 0).pop() || open[0];
  const { g, R } = play(target);
  runs++; minutes += g.time / 60 / 2;  // 2 倍速
  tries[target.id] = (tries[target.id] || 0) + 1;
  if (R.win && !firstWin[target.id]) firstWin[target.id] = { pw, tries: tries[target.id], run: runs };
  M.autoEquip(P);
  for (let r = 0; r < 3; r++) while (M.mergeOnce(P, r, rand)) { /* 合成到不能合 */ }
  M.autoEquip(P);
  if (P.bag.length > 40) M.salvage(P, P.bag.filter(it => !M.isEquipped(P, it) && it.rar < 2).map(it => it.id));
  spend();
  if (runs <= 6 || runs % 5 === 0 || target.boss) {
    console.log(String(runs).padStart(3), target.name.padEnd(6, '　'), R.win ? '胜' : '败', '  ', R.stars, String(pw).padStart(5), String(target.rec).padStart(5),
      String(P.coins).padStart(5), String(P.chips).padStart(5), P.bag.length, ' 本局+', R.coins, '金', R.chips, '芯', R.items.map(it => DATA.RARITY[it.rar].name[0]).join(''));
  }
  if (target.boss && R.win) break;
}
console.log('首胜：' + region.nodes.map(n => firstWin[n.id] ? `${n.name}(推荐${n.rec}) 战力${firstWin[n.id].pw} 第${firstWin[n.id].tries}次` : '').filter(Boolean).join(' | '));
console.log(`\n共 ${runs} 局，约 ${minutes.toFixed(0)} 分钟（2 倍速），最终战力 ${M.power(M.bonus(P))}`);
console.log('研究:', JSON.stringify(P.research));
console.log('城防:', JSON.stringify(P.defense));
console.log('装备:', M.SLOTS.map(s => { const it = M.itemById(P, P.equip[s.k]); return it ? s.name + DATA.RARITY[it.rar].name : s.name + '空'; }).join(' '));

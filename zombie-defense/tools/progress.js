// 养成节奏模拟：虚拟玩家从零开始，每天通勤两次、每次打 5 局，看多久打过每个区域的 BOSS
// 每次打开：收前哨产出、处理反扑、领任务和成就、开补给箱、扫荡、升级（研究/城防/武器/载具）、穿装备；每天打一局深渊
// 用法：node tools/progress.js [种子] [最多局数]
const path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
const { Game } = require(path.join(__dirname, '../js/engine.js'));
const M = require(path.join(__dirname, '../js/meta.js'));

let seed = Number(process.argv[2] || 1);
const maxRuns = Number(process.argv[3] || 400);
const OFF = (process.env.OFF || '').split(',');   // 调试：OFF=abyss,weap,veh 关掉对应系统
const STOP = process.env.STOP || 'city';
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
  // 载具：零件够就造下一种，然后升级当前载具
  if (!OFF.includes('veh')) {
    for (const v of Object.keys(M.VEH_BUILD)) if (!P.garage[v]) { if (M.buildVehicle(P, v)) P.vehicle = v; break; }
    if (P.vehicle) while (P.parts > 200 && M.vehLvUp(P, P.vehicle)) { /* 升级 */ }
  }
  // 武器：星级能升就升，换成倍率最高的已解锁武器；等级只花研究剩下的钱的一半
  if (OFF.includes('weap')) return;
  const ws = Object.keys(DATA.WEAPONS).filter(w => M.weaponUnlocked(P, w));
  for (const w of ws) while (M.weaponStarUp(P, w)) { /* 升星 */ }
  P.weapon = ws.sort((a, b) => M.weaponMul(P, b) - M.weaponMul(P, a))[0];
  const keep = P.coins * 0.5;
  while (P.coins - M.weaponLvCost(M.weaponState(P, P.weapon).lv).coin > keep && M.weaponLvUp(P, P.weapon)) { /* 升级 */ }
}

function gearUp() {
  M.autoEquip(P);
  for (let r = 0; r < 3; r++) while (M.mergeOnce(P, r, rand)) { /* 合到不能合 */ }
  M.autoEquip(P);
  if (P.bag.length > 40) M.salvage(P, P.bag.filter(it => !M.isEquipped(P, it) && it.rar < 2).map(it => it.id));
  // 强化穿着的装备：每次最多花手上金币的 30%，先强化最便宜的
  let budget = P.coins * 0.3;
  for (;;) {
    const eq = M.SLOTS.map(s => M.itemById(P, P.equip[s.k])).filter(it => it && it.enh < M.ENH_MAX);
    if (!eq.length) break;
    const it = eq.sort((a, b) => M.enhCost(a) - M.enhCost(b))[0], c = M.enhCost(it);
    if (c > budget || !M.enhance(P, it.id)) break;
    budget -= c;
  }
}

function runGame(o, ctx) {
  const B = M.bonus(P);
  const base = { B, vehicle: M.useVehicle(P), seed: (rand() * 1e9) | 0, showNumbers: false, H: 1400, ctx };
  // 攻城有检查点就从检查点接着打
  const cp = ctx.mode === 'node' ? M.takeCheckpoint(P, ctx.id) : null;
  const g = cp ? Game.fromCheckpoint(cp.snap, base) : new Game(Object.assign(base, o));
  let n = 0;
  while (g.state !== 'win' && g.state !== 'lose' && n < 30 * 1800) {
    if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1 / 30);
    n++;
  }
  now += g.time / 2 * 1000;   // 2 倍速
  return { g, R: M.finishRun(P, g, ctx, rand, now) };
}
const play = node => runGame(M.nodeGame(P, node.id), { mode: 'node', id: node.id, build: 'balanced' });
const abyssLog = [];
let abyssDay = '';
function playAbyss() {
  const { g, R } = runGame(M.abyssGame(P), { mode: 'abyss', build: 'balanced' });
  abyssLog.push(`第${((now - T0) / 864e5).toFixed(0)}天 战力${M.power(M.bonus(P))} 第${R.abyss.reached}波 ${(g.time / 120).toFixed(1)}分(2倍速) 金币${R.coins} 芯片${R.chips} 掉落${R.items.length}`);
}

function session() {
  M.collect(P, now);
  M.updateSieges(P, now, rand);
  M.dailyEnsure(P, now);
  for (let i = 0; i < 3; i++) M.claimTask(P, now, i);
  M.claimBonus(P, now);
  for (const a of M.ACH) M.claimAch(P, a.id);
  M.openBox(P, now, rand, true);
  while (P.tickets >= M.BOX_COST) M.openBox(P, now, rand, false);
  // 燃料拿去扫荡最高的三星据点
  const three = Object.keys(P.nodes).filter(id => M.canSweep(P, id)).sort((a, b) => M.NODES[b].rec - M.NODES[a].rec);
  while (three.length && M.canSweep(P, three[0])) M.sweep(P, three[0], now, rand);
  gearUp(); spend();
}

let runs = 0, sessions = 0;
const stat = { a: [0, 0], d: [0, 0] };   // 攻城 / 守城的胜负局数
const bossAt = {};
while (runs < maxRuns) {
  session(); sessions++;
  let k0 = 0;
  if (!OFF.includes('abyss') && M.abyssOpen(P) && abyssDay !== M.localDate(now)) { abyssDay = M.localDate(now); playAbyss(); runs++; k0 = 1; gearUp(); spend(); }
  for (let k = k0; k < 5 && runs < maxRuns; k++) {
    const pw = M.power(M.bonus(P)), pwA = M.attackPower(M.bonus(P));
    const open = M.REGIONS.filter(r => M.regionOpen(P, r)).flatMap(r => r.nodes).filter(n => M.nodeOpen(P, n.id));
    const pwOf = n => M.nodeMode(P, n.id) === 'attack' ? pwA : pw;   // 没收复的据点打攻城，按攻城战力比
    // 先守被围攻、失守的；再打还没三星且推荐不超过自己 1.15 倍的最高据点；否则刷最高的已通关据点
    let target = open.find(n => M.siegeOf(P, n.id) || (P.nodes[n.id] && P.nodes[n.id].lost));
    if (!target) target = open.filter(n => (P.nodes[n.id] ? P.nodes[n.id].stars : 0) < 3 && M.nodeRec(P, n.id) <= pwOf(n) * 1.15).sort((a, b) => a.rec - b.rec).pop();
    if (!target) target = open.filter(n => P.nodes[n.id] && P.nodes[n.id].stars > 0).sort((a, b) => a.rec - b.rec).pop() || open[0];
    const { R } = play(target);
    if (process.env.LOGRUN) console.log('   ', target.id, R.attack ? '攻' : '守', R.win ? '胜' : '败' + (R.cp ? '（检查点 ' + R.cp + '）' : ''), '金币', R.coins, '芯片', R.chips, '掉落', R.items.length);
    stat[R.attack ? 'a' : 'd'][R.win ? 0 : 1]++;
    runs++;
    if (target.boss && R.win && !bossAt[target.region]) {
      bossAt[target.region] = { runs, days: ((now - T0) / 864e5).toFixed(1), pw };
      console.log(`打过 ${M.REGIONS.find(r => r.id === target.region).name} BOSS：第 ${runs} 局，第 ${bossAt[target.region].days} 天，战力 ${pw}`);
    }
    gearUp(); spend();
  }
  if (process.env.SNAP && runs % 100 === 0) require('fs').writeFileSync(`${process.env.SNAP}/p${runs}.json`, JSON.stringify(P));   // 调试：存档快照
  if (runs % 50 === 0) console.log(`  …第 ${runs} 局，第 ${((now - T0) / 864e5).toFixed(1)} 天，战力 ${M.power(M.bonus(P))}`);
  // 两次通勤：早 7:30 / 晚 18:30
  const next = new Date(now); next.setMinutes(30); next.setSeconds(0);
  if (new Date(now).getHours() < 18) next.setHours(18); else { next.setDate(next.getDate() + 1); next.setHours(7); }
  now = next.getTime();
  if (bossAt[STOP]) break;
}
console.log(`\n共 ${runs} 局，${sessions} 次打开，最终战力 ${M.power(M.bonus(P))}（攻城战力 ${M.attackPower(M.bonus(P))}）`);
console.log(`攻城 ${stat.a[0]} 胜 ${stat.a[1]} 负，守城 ${stat.d[0]} 胜 ${stat.d[1]} 负`);
console.log('资源:', JSON.stringify({ coins: P.coins, chips: P.chips, parts: P.parts, fuel: P.fuel, tickets: P.tickets, box: P.box.opened }));
console.log('研究:', JSON.stringify(P.research));
console.log('城防:', JSON.stringify(P.defense));
console.log('装备:', M.SLOTS.map(s => { const it = M.itemById(P, P.equip[s.k]); return it ? s.name + DATA.RARITY[it.rar].name + '+' + it.enh : s.name + '空'; }).join(' '));
console.log('武器:', JSON.stringify(P.arsenal), '当前', P.weapon, '| 机库:', JSON.stringify(P.garage), P.vehicle);
console.log('深渊:', abyssLog.filter((x, i) => i % 5 === 0 || i === abyssLog.length - 1).join('\n      '));
console.log('成就:', Object.keys(P.ach).join(','));
console.log('失守中:', Object.keys(P.nodes).filter(id => P.nodes[id].lost).join(',') || '无');

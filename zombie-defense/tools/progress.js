// 养成节奏模拟：虚拟玩家从零开始，每天通勤两次、每次打 5 局，看多久打过每个区域的 BOSS
// 每次打开：收前哨产出、处理反扑、答题工单（70% 答对、10% 不会、20% 答错）、领任务和成就、开补给箱、扫荡、盖和升级基地建筑、安排幸存者、升级（研究/城防/武器/载具）、穿装备；每天打一局深渊
// 用法：node tools/progress.js [种子] [最多局数]
const path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
// 调试：OFF=form 去掉技能形态和它的后续卡（要在载入 engine 之前删）
if ((process.env.OFF || '').split(',').includes('form')) for (let i = DATA.CARDS.length - 1; i >= 0; i--) if (DATA.CARDS[i].form || DATA.CARDS[i].follow) DATA.CARDS.splice(i, 1);
const { Game } = require(path.join(__dirname, '../js/engine.js'));
const M = require(path.join(__dirname, '../js/meta.js'));
const Q = require(path.join(__dirname, '../js/quiz.js'));

let seed = Number(process.argv[2] || 1);
const maxRuns = Number(process.argv[3] || 400);
const OFF = (process.env.OFF || '').split(',');   // 调试：OFF=abyss,weap,veh,form,people 关掉对应系统
const STOP = process.env.STOP || 'city';
const rand = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
// 答题用另一条随机数，关掉答题（OFF=quiz）时其它随机过程和原来完全一样
let qseed = seed * 7 + 13;
const qrand = () => { qseed = (qseed * 16807) % 2147483647; return qseed / 2147483647; };
const QACC = Number(process.env.QACC || 0.7);   // 答对率；不会 10%，其余答错
const quizEco = { n: 0, coin: 0, parts: 0, fuel: 0, chips: 0 };
function answerQuiz() {
  if (OFF.includes('quiz')) return;
  Q.tick(P, now, {}, qrand);
  while (P.quiz.cards.length) {
    const v = Q.view(P.quiz.cards[0]), x = qrand();
    const R = Q.answer(P, 0, x < QACC ? v.ans : x < QACC + 0.1 ? -1 : (v.ans + 1) % 4, now, {}, qrand);
    if (!R) continue;
    quizEco.n++; for (const k of ['coin', 'parts', 'fuel', 'chips']) quizEco[k] += R.res[k];
  }
}

const P = M.newProfile();
const T0 = Date.parse('2026-12-01T07:30:00+09:00');
let now = T0;
const PRIORITY = [['research', 'r_dmg'], ['defense', 'd_wall'], ['research', 'r_luck'], ['defense', 'd_turret'], ['research', 'r_crit'],
  ['research', 'r_reroll'], ['defense', 'd_armor'], ['research', 'r_xp'], ['research', 'r_boom'], ['research', 'r_elec'], ['research', 'r_fire'],
  ['research', 'r_ice'], ['research', 'r_ball'], ['research', 'r_laser'],
  ['research', 'r_start'], ['research', 'r_slot'], ['defense', 'd_mine'], ['defense', 'd_regen']];

// 基地：按固定布局盖，按固定顺序升；实验室夹在两台发电机中间（相邻加成），靠墙的地开了把城防工坊搬过去
const PLAN = [[6, 'lab'], [4, 'workshop'], [8, 'armory'], [10, 'hangar'], [3, 'gen'], [5, 'depot'], [9, 'gen'], [11, 'dorm'], [13, 'store'], [2, 'dorm'], [14, 'dorm'], [0, 'dorm']];
const UP_ORDER = ['lab', 'workshop', 'armory', 'hangar', 'depot'];
const SAVE_FOR = ['lab', 'workshop', 'armory'];   // 这几座没到上限：先攒钱升它们（缺电时攒发电机的）
const baseLog = [];
function buildBase() {
  if (OFF.includes('base')) return;
  const c0 = P.coins, p0 = P.parts;
  buildBase0();
  eco.baseC += c0 - P.coins; eco.baseP += p0 - P.parts;
}
function buildBase0() {
  const B = M.baseOf(P);
  while (M.hqUp(P)) baseLog.push(`第${((now - T0) / 864e5).toFixed(1)}天 指挥部 Lv${B.hq}`);
  // 靠墙中间那块开了：城防工坊搬过去
  const ws = M.findB(P, 'workshop');
  if (ws && M.traitOf(ws.i) !== 'wall' && M.tileOpen(P, 1) && !B.tiles[1]) M.moveB(P, ws.i, 1);
  for (const [i, b] of PLAN) if (M.tileOpen(P, i) && !B.tiles[i] && !(b !== 'gen' && b !== 'store' && b !== 'dorm' && M.findB(P, b))) M.build(P, i, b);
  // 待安置有人：宿舍便宜就升（不超过手上金币的 5%）
  if (!OFF.includes('people')) for (const t of B.tiles) {
    if (!t || t.b !== 'dorm' || !M.peopleOf(P).wait.length) continue;
    const i = B.tiles.indexOf(t);
    while (!M.upBlock(P, i) && M.bCost('dorm', t.lv + 1).coin < P.coins * 0.05 && M.bUpgrade(P, i)) M.admit(P);
  }
  // 指挥部能升但钱不够：先攒钱，建筑也先不升
  if (M.hqBlock(P) === '资源不够') return;
  // 升级：严格按顺序，前面的钱不够就停；缺电先升发电机。补给站留 1 级（虚拟玩家不带消耗品），仓库不升（每 11~13 小时上线，12 小时够用）
  for (const b of UP_ORDER) {
    const f = M.findB(P, b);
    if (!f || (b === 'depot' && f.t.lv >= 1)) continue;
    while (f.t.lv < M.bCap(P)) {
      const why = M.upBlock(P, f.i);
      if (why === '电力不够') {
        const g = B.tiles.map((t, i) => ({ t, i })).filter(x => x.t && x.t.b === 'gen').sort((x, y) => x.t.lv - y.t.lv)[0];
        if (!g || !M.bUpgrade(P, g.i)) return;
        continue;
      }
      if (why || !M.bUpgrade(P, f.i)) return;
    }
  }
}

// 要攒的钱：指挥部能升就攒指挥部；否则攒 SAVE_FOR 里第一座没到上限的建筑
function reserve() {
  const B = M.baseOf(P);
  if (M.hqBlock(P) === '资源不够') { const c = M.HQ_COST[B.hq + 1]; return { coin: c[0], parts: c[1] }; }
  for (const b of SAVE_FOR) {
    const f = M.findB(P, b);
    if (!f || f.t.lv >= M.bCap(P)) continue;
    if (M.upBlock(P, f.i) === '电力不够') {
      const g = B.tiles.filter(t => t && t.b === 'gen').sort((x, y) => x.lv - y.lv)[0];
      if (g && g.lv < M.bCap(P)) return M.bCost('gen', g.lv + 1);
    }
    return M.bCost(b, f.t.lv + 1);
  }
  return { coin: 0, parts: 0 };
}
// 一次整理：先盖和升基地，再把攒钱之外的花掉
// 幸存者：住得下就住进来；待安置里比名单最差的好就替换；多出来的遣散；一键安排
const pplLog = { got: 0, dismissed: 0 };
function people() {
  if (OFF.includes('people')) return;
  const D = M.peopleOf(P);
  M.admit(P);
  for (;;) {
    const w = D.wait.slice().sort((a, b) => b.rar - a.rar)[0], l = D.list.slice().sort((a, b) => a.rar - b.rar)[0];
    if (!w || !l || w.rar <= l.rar) break;
    M.replacePerson(P, w.id, l.id); pplLog.dismissed++;
  }
  while (D.wait.length > M.WAIT_MAX) { const w = D.wait.slice().sort((a, b) => a.rar - b.rar)[0]; M.dismiss(P, w.id); pplLog.dismissed++; }
  M.autoAssign(P);
}
function upkeep() {
  buildBase();
  people();
  const r = OFF.includes('base') ? { coin: 0, parts: 0 } : reserve();
  P.coins -= r.coin; P.parts -= r.parts;
  gearUp(); spend();
  P.coins += r.coin; P.parts += r.parts;
}

function spend() {
  for (;;) {
    let best = null, bc = 1e18;
    for (const [table, id] of PRIORITY) {
      const def = (table === 'research' ? M.RESEARCH : M.DEFENSE).find(d => d.id === id);
      const lv = P[table][id] || 0;
      if (lv >= def.max || !M.reqMet(P, def) || M.upGate(P, def, table)) continue;
      const c = M.upCost(P, def, table, lv);
      const v = c.coin + c.chip * 150;
      if (P.coins >= c.coin && P.chips >= c.chip && v < bc) { bc = v; best = [def, table]; }
    }
    if (!best || !M.upgrade(P, best[0], best[1])) break;
  }
  // 载具：零件够就造下一种，然后升级当前载具
  if (!OFF.includes('veh')) {
    for (const v of Object.keys(M.VEH_BUILD)) if (!P.garage[v]) { if (M.buildVehicle(P, v)) P.vehicle = v; break; }
    if (M.useVehicle(P)) while (P.parts > 200 && M.vehLvUp(P, P.vehicle)) { /* 升级 */ }
  }
  // 武器：星级能升就升，换成倍率最高的已解锁武器；等级只花研究剩下的钱的一半
  if (OFF.includes('weap')) return;
  const ws = Object.keys(DATA.WEAPONS).filter(w => M.weaponUnlocked(P, w));
  for (const w of ws) while (M.weaponStarUp(P, w)) { /* 升星 */ }
  M.setWeapon(P, ws.sort((a, b) => M.weaponMul(P, b) - M.weaponMul(P, a))[0]);
  const keep = P.coins * 0.5;
  const cw = M.curWeapon(P);
  while (P.coins - M.weaponLvCost(M.weaponState(P, cw).lv).coin > keep && M.weaponLvUp(P, cw)) { /* 升级 */ }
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

// 记账：每次升级前后的金币、零件差 = 花掉的；ECO=1 时每打过一个 BOSS 打印收入
const eco = { spentC: 0, spentP: 0, spentCh: 0, baseC: 0, baseP: 0 };
function track(fn) {
  const c0 = P.coins, p0 = P.parts, h0 = P.chips;
  fn();
  eco.spentC += c0 - P.coins; eco.spentP += p0 - P.parts; eco.spentCh += h0 - P.chips;
}
function session() {
  M.collect(P, now);
  M.updateSieges(P, now, rand);
  answerQuiz();
  M.dailyEnsure(P, now);
  for (let i = 0; i < 3; i++) M.claimTask(P, now, i);
  M.claimBonus(P, now);
  for (const a of M.ACH) M.claimAch(P, a.id);
  M.openBox(P, now, rand, true);
  while (P.tickets >= M.BOX_COST) M.openBox(P, now, rand, false);
  // 燃料拿去扫荡最高的三星据点
  const three = Object.keys(P.nodes).filter(id => M.canSweep(P, id)).sort((a, b) => M.NODES[b].rec - M.NODES[a].rec);
  while (three.length && M.canSweep(P, three[0])) M.sweep(P, three[0], now, rand);
  track(upkeep);
}

let runs = 0, sessions = 0;
const stat = { a: [0, 0], d: [0, 0] };   // 攻城 / 守城的胜负局数
const bossAt = {};
while (runs < maxRuns) {
  session(); sessions++;
  let k0 = 0;
  if (!OFF.includes('abyss') && M.abyssOpen(P) && abyssDay !== M.localDate(now)) { abyssDay = M.localDate(now); playAbyss(); runs++; k0 = 1; track(upkeep); }
  for (let k = k0; k < 5 && runs < maxRuns; k++) {
    const pw = M.power(M.bonus(P)), pwA = M.attackPower(M.bonus(P));
    const open = M.REGIONS.filter(r => M.regionOpen(P, r)).flatMap(r => r.nodes).filter(n => M.nodeOpen(P, n.id));
    const pwOf = n => M.nodeMode(P, n.id) === 'attack' ? pwA : pw;   // 没收复的据点打攻城，按攻城战力比
    // 先守被围攻、失守的；再打还没三星且推荐不超过自己 1.15 倍的最高据点；否则刷最高的已通关据点
    let target = open.find(n => M.siegeOf(P, n.id) || (P.nodes[n.id] && P.nodes[n.id].lost));
    if (!target) target = open.filter(n => (P.nodes[n.id] ? P.nodes[n.id].stars : 0) < 3 && M.nodeRec(P, n.id) <= pwOf(n) * 1.15).sort((a, b) => a.rec - b.rec).pop();
    if (!target) target = open.filter(n => P.nodes[n.id] && P.nodes[n.id].stars > 0).sort((a, b) => a.rec - b.rec).pop() || open[0];
    const { R } = play(target);
    if (R.people) pplLog.got += R.people.length;
    if (process.env.LOGRUN) console.log('   ', target.id, R.attack ? '攻' : '守', R.win ? '胜' : '败' + (R.cp ? '（检查点 ' + R.cp + '）' : ''), '金币', R.coins, '芯片', R.chips, '掉落', R.items.length);
    stat[R.attack ? 'a' : 'd'][R.win ? 0 : 1]++;
    runs++;
    if (target.boss && R.win && !bossAt[target.region]) {
      bossAt[target.region] = { runs, days: ((now - T0) / 864e5).toFixed(1), pw };
      console.log(`打过 ${M.REGIONS.find(r => r.id === target.region).name} BOSS：第 ${runs} 局，第 ${bossAt[target.region].days} 天，战力 ${pw}`);
      if (process.env.ECO) {
        console.log(`    累计收入 金币 ${Math.round(P.coins + eco.spentC)} 零件 ${Math.round(P.parts + eco.spentP)} 芯片 ${Math.round(P.chips + eco.spentCh)}；基地花了 金币 ${eco.baseC} 零件 ${eco.baseP}；手上 金币 ${P.coins} 零件 ${P.parts}`);
        if (!OFF.includes('quiz')) console.log(`    答题 ${quizEco.n} 张，拿到 金币 ${quizEco.coin} 零件 ${quizEco.parts} 燃料 ${quizEco.fuel} 芯片 ${quizEco.chips}，研发点 ${P.quiz.rp}`);
        const capT = (defs, t) => defs.filter(d => P[t][d.id]).map(d => `${d.id.slice(2)}${P[t][d.id]}/${M.upCap(P, d, t)}`).join(' ');
        console.log(`    研究 ${capT(M.RESEARCH, 'research')} | 城防 ${capT(M.DEFENSE, 'defense')} | 武器 ${M.curWeapon(P)} ${M.weaponState(P, M.curWeapon(P)).lv}★${M.weaponState(P, M.curWeapon(P)).star} 上限 ${JSON.stringify(M.weaponCaps(P))} | 载具 ${JSON.stringify(P.garage)}`);
        console.log(`    幸存者 ${M.peopleOf(P).list.length}/${M.popCap(P)} 待安置 ${M.peopleOf(P).wait.length} 品质 ${M.peopleOf(P).list.map(p => p.rar).join('')}`);
        console.log(`    基地 指挥部 Lv${M.baseOf(P).hq} ${M.baseOf(P).tiles.map((t, i) => t ? t.b + t.lv : '').filter(Boolean).join(' ')} 电 ${M.powerUse(P)}/${M.powerSupply(P)}`);
      }
    }
    track(upkeep);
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
console.log('武器:', JSON.stringify(P.arsenal), '当前', M.curWeapon(P), '| 机库:', JSON.stringify(P.garage), P.vehicle);
console.log('基地:', M.baseOf(P).tiles.map((t, i) => t ? i + ':' + t.b + t.lv : '').filter(Boolean).join(' '), `| 电力 ${M.powerUse(P)}/${M.powerSupply(P)}`);
console.log('指挥部:', baseLog.join('，'));
console.log('深渊:', abyssLog.filter((x, i) => i % 5 === 0 || i === abyssLog.length - 1).join('\n      '));
console.log('成就:', Object.keys(P.ach).join(','));
if (P.people) console.log('幸存者:', `救回 ${pplLog.got}，遣散 ${pplLog.dismissed}，名单 ${P.people.list.length}/${M.popCap(P)}，待安置 ${P.people.wait.length}；`, P.people.list.map(p => M.JOBS[p.job].name + DATA.RARITY[p.rar].name + (p.post ? '@' + M.BUILDINGS[M.postSlots(P).find(s => s.key === p.post).b].name : '')).join(' '));
if (P.quiz) console.log('答题:', JSON.stringify({ n: quizEco.n, coin: quizEco.coin, parts: quizEco.parts, fuel: quizEco.fuel, chips: quizEco.chips, rp: P.quiz.rp, box: Object.keys(P.quiz.box).length, mastered: P.quiz.mastered, stats: P.quiz.stats }));
console.log('失守中:', Object.keys(P.nodes).filter(id => P.nodes[id].lost).join(',') || '无');

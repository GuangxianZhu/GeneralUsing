// 技能形态的价值：同样拿 1 张蓝卡，比「形态卡」和「这个技能的增伤卡」打出的有效伤害（不算溢出，只算这个技能）
// 怪物血量 ×HPX（默认 6）模拟中后期伤害打不穿的情况，不升级，城墙不会破，跑 secs 秒
// 用法：node tools/forms.js [秒数=90]        HPX=6 改怪物血量倍率；BOSS=1 场上只有一只打不死的 BOSS，只算打在它身上的伤害
// 第一列 ≈ 1 表示形态和一张增伤卡差不多；第二列是形态 + 一张跟进卡对比两张增伤卡
const path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
const { Game } = require(path.join(__dirname, '../js/engine.js'));

const secs = Number(process.argv[2] || 90), HPX = Number(process.env.HPX || 6), BOSS = !!process.env.BOSS;
const DMG = { gun: 'gun_dmg', lance: 'lance_dmg', air: 'air_dmg', thermo: 'th_dmg', ice: 'ice_dmg', drone: 'drone_dmg' };
const card = id => DATA.CARDS.find(c => c.id === id);

function run(skill, ids, seed) {
  const df = Object.assign({}, DATA.presetDiff(5)); df.hp *= HPX;
  const g = new Game({ diff: df, seed, showNumbers: false, H: 1400, weapon: 'rifle' });
  g.xpMult = 0; g.wallMax = g.wallHp = 1e12;
  if (skill !== 'gun') { g.owned.push(skill); g.cardLv['learn_' + skill] = 1; }
  for (const id of ids) { g.applyDef(card(id), 1.6); g.cardLv[id] = (g.cardLv[id] || 0) + 1; }
  const src = skill === 'gun' ? ['gun', 'split'] : [skill];
  let eff = 0;
  const raw = g.damage.bind(g);
  g.damage = (e, d, type, crit, sc) => { const h0 = e.hp; raw(e, d, type, crit, sc); if (src.indexOf(sc) >= 0 && (!BOSS || e.boss)) eff += Math.max(0, h0 - Math.max(e.hp, 0)); };
  if (BOSS) { const b = g.spawn('shield', true, true); b.hp = b.maxHp = 1e15; }
  for (let n = 0; g.state === 'run' && n < secs * 30; n++) {
    if (g.state === 'choose') g.pick(g.cards[0]);
    if (BOSS) g.spawnIdx = g.spawnList.length;
    g.update(1 / 30);
  }
  return eff;
}

const seeds = [11, 22, 33, 44];
const sum = (skill, ids) => seeds.reduce((a, s) => a + run(skill, ids, s), 0);
console.log(`怪物血量 ×${HPX}，${secs} 秒，种子 ${seeds.join(' ')}`);
for (const f of DATA.CARDS.filter(c => c.form)) {
  const sk = f.skill, dmg = DMG[sk], fol = DATA.CARDS.filter(c => c.req === f.id);
  const r1 = sum(sk, [f.id]) / sum(sk, [dmg]);
  const r2 = fol.map(c => `${c.id} ${(sum(sk, [f.id, c.id]) / sum(sk, [dmg, dmg])).toFixed(2)}`).join('，');
  console.log(`${f.id.padEnd(16)} 形态/增伤 ${r1.toFixed(2)}   形态+跟进 / 增伤×2：${r2}`);
}

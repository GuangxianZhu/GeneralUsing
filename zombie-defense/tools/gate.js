// 卡关测试：读 progress.js 存的存档快照（SNAP=目录 时每 100 局存一份），同一个养成状态下把某个区域的 BOSS 据点从头打 N 次
// 看胜率和平均打到第几波。比较卡池、技能改动时用同一份快照、同一批种子，换代码各跑一次
// 用法：node tools/gate.js 快照.json 区域(farm/highway/port/chem/city) [次数=40]     OFF=form 去掉技能形态
const fs = require('fs'), path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
if ((process.env.OFF || '').split(',').includes('form')) for (let i = DATA.CARDS.length - 1; i >= 0; i--) if (DATA.CARDS[i].form || DATA.CARDS[i].follow) DATA.CARDS.splice(i, 1);
const { Game } = require(path.join(__dirname, '../js/engine.js'));
const M = require(path.join(__dirname, '../js/meta.js'));

const [file, region, nArg] = process.argv.slice(2);
const N = Number(nArg || 40);
const P = JSON.parse(fs.readFileSync(file, 'utf8'));   // 快照是当前版本存的，不用迁移
const node = M.REGIONS.find(r => r.id === region).nodes.find(n => n.boss);
let win = 0, waves = 0, forms = 0;
for (let s = 1; s <= N; s++) {
  const o = M.nodeGame(P, node.id);
  const g = new Game(Object.assign({ B: M.bonus(P), vehicle: M.useVehicle(P), seed: s * 7919, showNumbers: false, H: 1400, ctx: { mode: 'node', id: node.id, build: 'balanced' } }, o));
  for (let n = 0; g.state !== 'win' && g.state !== 'lose' && n < 30 * 1800; n++) {
    if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1 / 30);
  }
  if (g.state === 'win') win++;
  waves += g.state === 'win' ? g.waves : g.wave - 1;
  forms += Object.keys(g.S).filter(k => g.S[k] && g.S[k].form).length;
}
console.log(`${path.basename(file)} ${node.id}（${M.nodeMode(P, node.id) === 'attack' ? '攻城' : '守城'}，推荐 ${M.nodeRec(P, node.id)}，战力 ${M.power(M.bonus(P))}）：${N} 局赢 ${win}（${Math.round(win / N * 100)}%），平均打完 ${(waves / N).toFixed(1)} 波，平均拿到形态 ${(forms / N).toFixed(1)} 个`);

// 战力公式对不对：拿存档快照，在农场麦田（平原、疯狗、10 波）上二分出 70% 胜率的血量倍率，反推实测战力，和公式战力比
// 用法：node tools/power_check.js 快照1.json [快照2.json ...]   （快照用 SNAP=目录 node tools/progress.js 生成）
const path = require('path'), fs = require('fs');
const { Game } = require(path.join(__dirname, '../js/engine.js'));
const M = require(path.join(__dirname, '../js/meta.js'));
const NODE = 'f2', RUNS = 5;
for (const f of process.argv.slice(2)) {
  const P = M.importText('ZD2:' + Buffer.from(unescape(encodeURIComponent(fs.readFileSync(f, 'utf8'))), 'binary').toString('base64'));
  P.cycle = 1; P.nodes = {};
  const B = M.bonus(P), pw = M.power(B), o = M.nodeGame(P, NODE), hp70 = o.diff.hp / Math.pow(M.NODES[NODE].rec / 1000, 1.3);
  const wr = h => {
    let w = 0;
    for (let i = 0; i < RUNS; i++) {
      const g = new Game(Object.assign({}, o, { diff: { level: 0, hp: h, count: 1, wall: 1, reward: 1 }, B, vehicle: M.useVehicle(P), seed: 11 + i * 97, showNumbers: false, H: 1400, ctx: { mode: 'node', id: NODE } }));
      let k = 0;
      while (g.state !== 'win' && g.state !== 'lose' && k < 30 * 900) { if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1 / 30); k++; }
      if (g.state === 'win') w++;
    }
    return w / RUNS;
  };
  let lo = hp70 * Math.pow(pw / 1000, 1.3) / 20, hi = hp70 * Math.pow(pw / 1000, 1.3) * 3;
  for (let k = 0; k < 7; k++) { const m = Math.sqrt(lo * hi); if (wr(m) >= 0.7) lo = m; else hi = m; }
  const real = Math.round(1000 * Math.pow(Math.sqrt(lo * hi) / hp70, 1 / 1.3));
  console.log(path.basename(f).padEnd(10), '公式', String(pw).padStart(7), '实测', String(real).padStart(7), '比', (real / pw).toFixed(2));
}

// 主武器 / 载具平衡：无养成时，各自胜率 70% 对应的怪物血量倍率（城郊农场 10 波）
// 用法：node tools/weapons.js [每档局数]
const path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
const { Game } = require(path.join(__dirname, '../js/engine.js'));
const runs = Number(process.argv[2] || 10);

function winRate(hp, o) {
  let win = 0;
  for (let i = 0; i < runs; i++) {
    const g = new Game(Object.assign({ diff: DATA.customDiff(hp, 1, 1), seed: 7 + i * 131, showNumbers: false, H: 1400, waves: 10, terrain: 'plain', special: 'dog' }, o));
    let n = 0;
    while (g.state !== 'win' && g.state !== 'lose' && n < 30 * 900) { if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1 / 30); n++; }
    if (g.state === 'win') win++;
  }
  return win / runs;
}
function hp70(o) {
  let lo = 0.5, hi = 8;
  for (let k = 0; k < 6; k++) { const m = Math.sqrt(lo * hi); if (winRate(m, o) >= 0.7) lo = m; else hi = m; }
  return Math.sqrt(lo * hi);
}
const what = process.argv[3] || 'weapons';
const list = what === 'weapons' ? Object.keys(DATA.WEAPONS).map(w => ({ weapon: w })) : [{}].concat(Object.keys(DATA.VEHICLES).map(v => ({ vehicle: v })));
for (const o of list) {
  const h = hp70(o);
  console.log((o.weapon || o.vehicle || '无载具').padEnd(8), 'hp70', h.toFixed(2), '相当战力', Math.round(1000 * Math.pow(h / 1.75, 1 / 1.3)));
}

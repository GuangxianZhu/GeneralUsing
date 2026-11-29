// 校准：找出"无养成时胜率 70%"对应的怪物血量倍率（按地形、波数）
// 用法：node tools/calibrate.js [每档局数] [dmg2|-] [区域] [attack]
// 第 4 个参数写 attack 量攻城模式的 hp70（填进 meta.js 的 hp70a）
const path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
const { Game } = require(path.join(__dirname, '../js/engine.js'));

const runs = Number(process.argv[2] || 16);
const mode = process.argv[5] === 'attack' ? 'attack' : undefined;

function winRate(hp, waves, terrain, special, B) {
  let win = 0;
  for (let i = 0; i < runs; i++) {
    const g = new Game({ diff: DATA.customDiff(hp, 1, 1), seed: 7 + i * 131, showNumbers: false, H: 1400, waves, terrain, special, B, mode });
    let n = 0;
    while (g.state !== 'win' && g.state !== 'lose' && n < 30 * 900) {
      if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1 / 30);
      n++;
    }
    if (g.state === 'win') win++;
  }
  return win / runs;
}

// 二分找胜率 70% 的血量倍率
function hp70(waves, terrain, special, B) {
  let lo = 0.5, hi = 8;
  for (let k = 0; k < 7; k++) {
    const mid = Math.sqrt(lo * hi);
    if (winRate(mid, waves, terrain, special, B) >= 0.7) lo = mid; else hi = mid;
  }
  return Math.sqrt(lo * hi);
}

const all = {
  farm: [[10, 'plain', 'dog'], [10, 'fog', 'dog'], [10, 'bridge', 'dog'], [20, 'night', 'dog']],
  highway: [[10, 'highway', 'rammer'], [10, 'plain', 'rammer'], [10, 'fog', 'rammer'], [20, 'highway', 'rammer']],
  port: [[10, 'dock', 'drowner'], [10, 'rain', 'drowner'], [10, 'night', 'drowner'], [20, 'dock', 'drowner']],
  chem: [[10, 'chemical', 'toxic'], [10, 'plain', 'toxic'], [10, 'fog', 'toxic'], [20, 'chemical', 'toxic']],
  city: [[10, 'ruins', 'spitter'], [10, 'plain', 'spitter'], [10, 'night', 'spitter'], [20, 'ruins', 'spitter']],
};
const cases = all[process.argv[4] || 'farm'];
const arg = process.argv[3];
for (const [w, t, sp] of cases) {
  const B = arg === 'dmg2' ? { dmg: 2 } : undefined;
  console.log(`${mode ? '攻城 ' : ''}${w} ${mode ? '段' : '波'} ${t}${sp ? ' +' + sp : ''}: hp70 = ${hp70(w, t, sp, B).toFixed(2)}`);
}

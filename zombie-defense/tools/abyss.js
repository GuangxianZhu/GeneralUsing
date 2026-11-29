// 深渊无尽：不同战力下能打到第几波、用时多少（游戏内 1 倍速分钟）
// 用法：node tools/abyss.js [每档局数]
const path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
const { Game } = require(path.join(__dirname, '../js/engine.js'));
const M = require(path.join(__dirname, '../js/meta.js'));
const runs = Number(process.argv[2] || 4);
const specials = ['dog', 'rammer', 'drowner', 'toxic', 'spitter'];
for (const dm of (process.argv[3] || '1,3,10,30,100').split(',').map(Number)) {
  const B = Object.assign(DATA.defaultBonus(), { dmg: dm });
  const hp = +Math.pow(M.power(B) / 1000, 0.25).toFixed(2);   // 同 meta.abyssDiff
  const out = [];
  for (let i = 0; i < runs; i++) {
    const g = new Game({ diff: DATA.customDiff(hp, 1, 1), seed: 5 + i * 77, showNumbers: false, H: 1400, endless: true, specials, terrain: 'ruins', B });
    let n = 0;
    while (g.state !== 'win' && g.state !== 'lose' && n < 30 * 3600) { if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1 / 30); n++; }
    out.push(g.wave + '/' + (n / 30 / 60).toFixed(1) + '分');
  }
  console.log('伤害x' + dm, 'hp', hp, out.join('  '));
}

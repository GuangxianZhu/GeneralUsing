// 平衡模拟：node tools/sim.js [局数]
// 全自动选卡，按难度 1~10 各跑若干局，统计胜率、打到第几波、城墙剩余血量
const path = require('path');
const DATA = require(path.join(__dirname, '../js/data.js'));
const { Game } = require(path.join(__dirname, '../js/engine.js'));

const runs = Number(process.argv[2] || 20);
const dt = 1 / 30;

function play(level, seed) {
  const g = new Game({ diff: DATA.presetDiff(level), seed, showNumbers: false, H: 1400 });
  let steps = 0;
  while (g.state !== 'win' && g.state !== 'lose' && steps < 30 * 60 * 15) {
    if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]);
    else g.update(dt);
    steps++;
  }
  return g;
}

console.log('难度  胜率   平均波次  城墙剩余  等级  用时(s)  金币   伤害占比');
for (let lv = 1; lv <= 10; lv++) {
  let win = 0, wave = 0, wall = 0, level = 0, time = 0, coins = 0;
  const share = {};
  for (let i = 0; i < runs; i++) {
    const g = play(lv, 1000 + i * 7919 + lv);
    if (g.state === 'win') { win++; wall += g.wallHp / g.wallMax; }
    wave += g.wave; level += g.level; time += g.time; coins += g.coins;
    const tot = Object.values(g.dmgBySkill).reduce((a, b) => a + b, 0) || 1;
    for (const k in g.dmgBySkill) share[k] = (share[k] || 0) + g.dmgBySkill[k] / tot / runs;
  }
  const sh = Object.entries(share).sort((a, b) => b[1] - a[1]).map(([k, v]) => k + ' ' + (v * 100).toFixed(0) + '%').join(', ');
  console.log(
    String(lv).padStart(3), (win / runs * 100).toFixed(0).padStart(6) + '%',
    (wave / runs).toFixed(1).padStart(8),
    (win ? (wall / win * 100).toFixed(0) + '%' : '-').padStart(9),
    (level / runs).toFixed(1).padStart(5),
    (time / runs).toFixed(0).padStart(7),
    (coins / runs).toFixed(0).padStart(6), ' ', sh
  );
}

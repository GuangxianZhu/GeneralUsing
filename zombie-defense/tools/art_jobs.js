// 按贴图清单生成 GenImgs 队列任务（gen.py --watch 读 queue/*.json）
//   node tools/art_jobs.js <输出目录> [--ids a,b,c] [--pri P0] [--n 3] [--run 名字]
// 同一生成尺寸的条目合成一个任务文件，每个文件最多 25 张
'use strict';
const fs = require('fs');
const path = require('path');

const M = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'art', 'manifest.json'), 'utf8'));
const args = process.argv.slice(2);
const outDir = args[0];
if (!outDir || outDir.startsWith('--')) {
  console.error('用法：node tools/art_jobs.js <输出目录> [--ids a,b] [--pri P0] [--n 3] [--run 名字]');
  process.exit(1);
}
const opt = {};
for (let i = 1; i < args.length; i += 2) opt[args[i].replace(/^--/, '')] = args[i + 1];

function fullPrompt(it, sub) {
  let s = M.styles[it.style];
  if (s.includes('{view}')) s = s.replace('{view}', M.views[it.view || 'front']);
  sub = sub || it.prompt;
  return s.includes('{subject}') ? s.replace('{subject}', sub) : sub + ' ' + s;
}

let items = M.items;
if (opt.ids) {
  const want = opt.ids.split(',');
  const miss = want.filter(id => !items.some(i => i.id === id));
  if (miss.length) { console.error('清单里没有：' + miss.join(', ')); process.exit(1); }
  items = want.map(id => items.find(i => i.id === id));
}
if (opt.pri) items = items.filter(i => i.pri === opt.pri);

const groups = new Map();
for (const it of items) {
  const key = it.gen.join('x');
  if (!groups.has(key)) groups.set(key, []);
  const n = opt.n ? +opt.n : (it.n || M.candidates);
  for (let k = 0; k < n; k++) {
    const seed = Math.floor(Math.random() * 2 ** 31);
    groups.get(key).push({ prompt: fullPrompt(it), name: `${it.id}__${seed}`, label: `${it.id} ${k + 1}`, seed });
  }
  // prompt2：残血用的第 2 张（血量 ≤ 50% 时换上），候选名 <id>_dmg__<种子>，picks 里写在第 2 个
  if (it.prompt2) for (let k = 0; k < n; k++) {
    const seed = Math.floor(Math.random() * 2 ** 31);
    groups.get(key).push({ prompt: fullPrompt(it, it.prompt2), name: `${it.id}_dmg__${seed}`, label: `${it.id}_dmg ${k + 1}`, seed });
  }
}

fs.mkdirSync(outDir, { recursive: true });
const run = opt.run || 'zd';
let fileNo = 0, total = 0;
for (const [key, list] of groups) {
  const [w, h] = key.split('x').map(Number);
  for (let i = 0; i < list.length; i += 25) {
    fileNo++;
    const name = `${run}_${String(fileNo).padStart(2, '0')}`;
    const job = { model: 'z', run_name: name, w, h, items: list.slice(i, i + 25) };
    fs.writeFileSync(path.join(outDir, name + '.json'), JSON.stringify(job, null, 1));
    total += job.items.length;
    console.log(`${name}.json  ${w}x${h}  ${job.items.length} 张`);
  }
}
console.log(`共 ${fileNo} 个任务，${total} 张`);

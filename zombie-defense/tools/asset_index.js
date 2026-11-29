// 扫描 assets/*.webp，生成 assets/index.js（贴图 id → 张数），游戏和离线缓存按它加载
//   node tools/asset_index.js
'use strict';
const fs = require('fs');
const path = require('path');
const dir = path.join(__dirname, '..', 'assets');
const out = {};
for (const f of fs.readdirSync(dir).sort()) {
  const m = /^(.+?)(?:_(\d+))?\.webp$/.exec(f);
  if (!m) continue;
  const id = m[1], k = m[2] ? +m[2] : 0;
  out[id] = Math.max(out[id] || 0, k || 1);
}
// 多张的必须从 1 连续编号
for (const id in out) {
  if (out[id] > 1 || fs.existsSync(path.join(dir, id + '_1.webp'))) {
    for (let k = 1; k <= out[id]; k++) if (!fs.existsSync(path.join(dir, `${id}_${k}.webp`))) { console.error(`缺 ${id}_${k}.webp`); process.exit(1); }
    out[id] = -out[id];   // 负数 = 多张，文件名带编号
  }
}
const body = '// 自动生成：node tools/asset_index.js。贴图 id → 张数（负数表示文件名带 _1、_2 … 编号）\n' +
  '(typeof window !== \'undefined\' ? window : self).ZD_ASSETS = ' + JSON.stringify(out, null, 0).replace(/,"/g, ',\n "').replace('{"', '{\n "').replace(/}$/, '\n}') + ';\n';
fs.writeFileSync(path.join(dir, 'index.js'), body);
console.log(`assets/index.js：${Object.keys(out).length} 项，${Object.values(out).reduce((a, b) => a + Math.abs(b), 0)} 张`);

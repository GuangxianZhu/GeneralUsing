// 扫描贴图目录，生成清单（贴图 id → 张数），游戏和离线缓存按它加载
//   node tools/asset_index.js
//   assets/*.webp     → assets/index.js     （window.ZD_ASSETS，战斗贴图，开局全部预载）
//   assets/ui/*.webp  → assets/ui/index.js  （window.ZD_UI_ASSETS，界面图，用到才加载）
'use strict';
const fs = require('fs');
const path = require('path');

function scan(dir, varName, out) {
  const list = {};
  if (fs.existsSync(dir)) {
    for (const f of fs.readdirSync(dir).sort()) {
      const m = /^(.+?)(?:_(\d+))?\.webp$/.exec(f);
      if (!m) continue;
      const id = m[1], k = m[2] ? +m[2] : 0;
      list[id] = Math.max(list[id] || 0, k || 1);
    }
  }
  // 多张的必须从 1 连续编号；负数 = 多张，文件名带编号
  for (const id in list) {
    if (list[id] > 1 || fs.existsSync(path.join(dir, id + '_1.webp'))) {
      for (let k = 1; k <= list[id]; k++) if (!fs.existsSync(path.join(dir, `${id}_${k}.webp`))) { console.error(`缺 ${id}_${k}.webp`); process.exit(1); }
      list[id] = -list[id];
    }
  }
  const body = '// 自动生成：node tools/asset_index.js。贴图 id → 张数（负数表示文件名带 _1、_2 … 编号）\n' +
    `(typeof window !== 'undefined' ? window : self).${varName} = ` + JSON.stringify(list).replace(/,"/g, ',\n "').replace('{"', '{\n "').replace(/}$/, '\n}') + ';\n';
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, out), body);
  console.log(`${path.relative(path.join(__dirname, '..'), path.join(dir, out))}：${Object.keys(list).length} 项，${Object.values(list).reduce((a, b) => a + Math.abs(b), 0)} 张`);
}

const root = path.join(__dirname, '..', 'assets');
scan(root, 'ZD_ASSETS', 'index.js');
scan(path.join(root, 'ui'), 'ZD_UI_ASSETS', 'index.js');

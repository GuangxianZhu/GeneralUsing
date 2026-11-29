// 贴图清单校验 + 统计
//   node tools/art_list.js            校验并打印统计
//   node tools/art_list.js --md       打印 Markdown 清单表
//   node tools/art_list.js --prompt <id>   打印某一项拼好的完整提示词
'use strict';
const fs = require('fs');
const path = require('path');

const file = path.join(__dirname, '..', 'art', 'manifest.json');
const M = JSON.parse(fs.readFileSync(file, 'utf8'));

function fullPrompt(it) {
  let s = M.styles[it.style];
  if (s.includes('{view}')) s = s.replace('{view}', M.views[it.view || 'front']);
  return s.includes('{subject}') ? s.replace('{subject}', it.prompt) : it.prompt + ' ' + s;
}

function check() {
  const errs = [];
  const ids = new Set();
  for (const it of M.items) {
    const tag = it.id || '(无 id)';
    if (!/^[a-z][a-z0-9_]*$/.test(it.id || '')) errs.push(`${tag}: id 只能用小写字母、数字、下划线`);
    if (ids.has(it.id)) errs.push(`${tag}: id 重复`);
    ids.add(it.id);
    if (!it.name) errs.push(`${tag}: 缺 name`);
    if (!['P0', 'P1', 'P2'].includes(it.pri)) errs.push(`${tag}: pri 必须是 P0/P1/P2`);
    if (!M.styles[it.style]) errs.push(`${tag}: 未知 style ${it.style}`);
    else if (M.styles[it.style].includes('{view}') && it.view && !M.views[it.view]) errs.push(`${tag}: 未知 view ${it.view}`);
    if (!Array.isArray(it.post) || !it.post.length) errs.push(`${tag}: post 不能为空`);
    else for (const p of it.post) if (!M.posts[p]) errs.push(`${tag}: 未知 post ${p}`);
    if (!Array.isArray(it.gen) || it.gen.length !== 2 || it.gen.some(v => v % 16 || v < 256 || v > 2048)) errs.push(`${tag}: gen 必须是 [宽, 高]，16 的倍数，256~2048`);
    const px = Array.isArray(it.px) ? it.px : [it.px];
    if (!px.every(v => Number.isInteger(v) && v > 0 && v <= 2048)) errs.push(`${tag}: px 必须是正整数或 [宽, 高]`);
    const n = it.n || M.candidates, pick = it.pick || 1;
    if (pick > n) errs.push(`${tag}: pick 不能大于 n`);
    if (!it.prompt || it.prompt.length < 15) errs.push(`${tag}: prompt 太短`);
  }
  return errs;
}

const args = process.argv.slice(2);
const errs = check();
if (errs.length) {
  console.error('清单有错：\n  ' + errs.join('\n  '));
  process.exit(1);
}

if (args[0] === '--prompt') {
  const it = M.items.find(i => i.id === args[1]);
  if (!it) { console.error('没有这一项：' + args[1]); process.exit(1); }
  console.log(fullPrompt(it));
} else if (args[0] === '--md') {
  console.log('| id | 内容 | 优先级 | 处理 | 存储尺寸 px | 生成/选用 |');
  console.log('|---|---|---|---|---|---|');
  for (const it of M.items) {
    const px = Array.isArray(it.px) ? it.px.join('×') : '高 ' + it.px;
    console.log(`| ${it.id} | ${it.name} | ${it.pri} | ${it.post.join(' + ')} | ${px} | ${it.n || M.candidates} / ${it.pick || 1} |`);
  }
} else {
  const by = {};
  let gens = 0, picks = 0;
  for (const it of M.items) {
    const k = it.pri + ' ' + it.group;
    by[k] = (by[k] || 0) + 1;
    gens += it.n || M.candidates;
    picks += it.pick || 1;
  }
  console.log(`清单 OK：${M.items.length} 项，生成 ${gens} 张候选，最后选用 ${picks} 张`);
  for (const k of Object.keys(by).sort()) console.log(`  ${k.padEnd(12)} ${by[k]}`);
}

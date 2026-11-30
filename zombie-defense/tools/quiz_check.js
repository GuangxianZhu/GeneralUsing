// 题库检查：id 唯一、字段齐全、4 个选项不重复、难度 1~5、长度限制；参数化模板跑 200 个种子；再模拟一段答题流程
// 用法：node tools/quiz_check.js        加 --list 打印每个分组的题数和难度分布
const path = require('path');
const M = require(path.join(__dirname, '../js/meta.js'));
const Q = require(path.join(__dirname, '../js/quiz.js'));
const FIG = require(path.join(__dirname, '../quiz/fig.js'));
let nFig = 0;

const LIM = { stem: 90, opt: 16, why: 120 };
const TOPS = { E: ['dev', 'mcu', 'elec'], M: ['mech', 'eng', 'car'], P: ['calc', 'mot', 'pel'] };
const errs = [];
const len = s => [...String(s)].length;
function checkFace(id, d) {
  if (!d || typeof d.scene !== 'string' || typeof d.q !== 'string' || typeof d.why !== 'string') { errs.push(`${id}: 缺 scene / q / why`); return; }
  if (len(d.scene) + len(d.q) > LIM.stem) errs.push(`${id}: 场景 + 题干 ${len(d.scene) + len(d.q)} 字 > ${LIM.stem}`);
  if (len(d.why) > LIM.why) errs.push(`${id}: 解析 ${len(d.why)} 字 > ${LIM.why}`);
  if (!Array.isArray(d.opts) || d.opts.length !== 4) { errs.push(`${id}: 选项不是 4 个（${d.opts && d.opts.length}）`); return; }
  if (new Set(d.opts).size !== 4) errs.push(`${id}: 选项重复 ${JSON.stringify(d.opts)}`);
  for (const o of d.opts) {
    if (typeof o !== 'string' || !o.trim()) errs.push(`${id}: 空选项`);
    else if (len(o) > LIM.opt) errs.push(`${id}: 选项「${o}」${len(o)} 字 > ${LIM.opt}`);
  }
  if (/NaN|undefined|Infinity/.test(d.scene + d.q + d.why + d.opts.join())) errs.push(`${id}: 出现 NaN / undefined / Infinity`);
  if (d.fig) {
    if (FIG.KINDS.indexOf(d.fig.k) < 0) errs.push(`${id}: 配图种类 ${d.fig.k} 不存在`);
    else {
      const svg = FIG.draw(d.fig);
      if (!/^<svg [^>]*viewBox="0 0 \d+ \d+"/.test(svg) || /NaN|undefined|Infinity/.test(svg)) errs.push(`${id}: 配图画不出来`);
      nFig++;
    }
  }
}

const seen = {};
for (const q of Q.ITEMS) {
  if (seen[q.id]) errs.push(`${q.id}: id 重复`);
  seen[q.id] = 1;
  if (!TOPS[q.sub] || TOPS[q.sub].indexOf(q.top) < 0) errs.push(`${q.id}: sub / top 不对（${q.sub} / ${q.top}）`);
  if (!(q.lv >= 1 && q.lv <= 5 && q.lv === Math.round(q.lv))) errs.push(`${q.id}: lv 不在 1~5`);
  if (!q.who) errs.push(`${q.id}: 缺 who`);
  if (q.gen) {
    const r = Q.rng(12345);
    for (let s = 1; s <= 200; s++) { const d = q.gen(Q.rng(s * 7919 + 1)); checkFace(`${q.id}#${s}`, d); }
    if (r() < 0) errs.push('rng');
  } else checkFace(q.id, q);
}
// 每个报单方都要有题
for (const k in Q.SRC_NODE) for (const t of Q.SRC_NODE[k].tops) if (!Q.ITEMS.some(q => q.top === t)) errs.push(`据点 ${k}: 分组 ${t} 没有题`);
for (const k in Q.SRC_BASE) for (const t of Q.SRC_BASE[k].tops) if (!Q.ITEMS.some(q => q.top === t)) errs.push(`建筑 ${k}: 分组 ${t} 没有题`);

// 流程：收复两个据点、盖实验室，补单、答题、复习、掌握
const P = M.newProfile();
let now = Date.parse('2026-12-01T07:30:00+09:00');
let seed = 7; const rand = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
Q.tick(P, now, {}, rand);
if (P.quiz.on) errs.push('流程: 没收复据点就开放了');
P.nodes.f1 = { stars: 1, clears: 1 }; P.nodes.f6 = { stars: 1, clears: 1 };
Q.tick(P, now, {}, rand);
if (P.quiz.cards.length !== Q.GIFT) errs.push(`流程: 开放时送 ${P.quiz.cards.length} 张，应为 ${Q.GIFT}`);
now += 9 * 3600000; Q.tick(P, now, {}, rand);
if (P.quiz.cards.length !== Q.GIFT + 2) errs.push(`流程: 9 小时后 ${P.quiz.cards.length} 张，应为 ${Q.GIFT + 2}`);
now += 30 * 3600000; Q.tick(P, now, {}, rand);
if (P.quiz.cards.length !== Q.CAP || P.quiz.t !== 0) errs.push(`流程: 攒满应停表（${P.quiz.cards.length} 张，t=${P.quiz.t}）`);
const c0 = P.coins, v0 = Q.view(P.quiz.cards[0]);
const r0 = Q.answer(P, 0, v0.ans, now, {}, rand);
if (!r0.ok || (r0.v.src.kind === 'prod' && P.coins <= c0 && P.chips === 0)) errs.push('流程: 答对没拿到奖励');
if (P.quiz.t !== now + Q.interval(P)) errs.push('流程: 答完一张没从现在开始计时');
const v1 = Q.view(P.quiz.cards[0]), r1 = Q.answer(P, 0, (v1.ans + 1) % 4, now, {}, rand);
if (r1.ok || !P.quiz.box[v1.id] || P.quiz.streak !== 0) errs.push('流程: 答错没进错题本或没清连对');
// 1 天后复习题优先出现；连续答对 4 次掌握
let id = v1.id, rounds = 0;
while (P.quiz.box[id] && rounds++ < 10) {
  now = P.quiz.box[id].due + 1;
  P.quiz.cards.length = 0; P.quiz.t = now - 1; Q.tick(P, now, {}, rand);
  const k = P.quiz.cards.findIndex(c => c.qid === id);
  if (k < 0 || !P.quiz.cards[k].rev) { errs.push(`流程: 第 ${rounds} 次复习没出现`); break; }
  Q.answer(P, k, Q.view(P.quiz.cards[k]).ans, now, {}, rand);
}
if (P.quiz.box[id] || P.quiz.mastered !== 1) errs.push(`流程: 复习 4 次没掌握（box=${JSON.stringify(P.quiz.box[id])}，mastered=${P.quiz.mastered}）`);
// 连对 5 题 → 下一张翻倍
P.quiz.streak = 0; P.quiz.dbl = false;
for (let i = 0; i < 5; i++) { if (!P.quiz.cards.length) { P.quiz.t = now - 1; Q.tick(P, now, {}, rand); } Q.answer(P, 0, Q.view(P.quiz.cards[0]).ans, now, {}, rand); }
if (!P.quiz.dbl) errs.push('流程: 连对 5 题没拿到翻倍');
// 关掉工单：不补单
P.quiz.cards.length = 0; P.quiz.t = now - 1; Q.tick(P, now, { off: true }, rand);
if (P.quiz.cards.length || P.quiz.t) errs.push('流程: 关掉后还在补单');

if (process.argv.includes('--list')) {
  for (const sub of Object.keys(TOPS)) for (const t of TOPS[sub]) {
    const qs = Q.ITEMS.filter(q => q.top === t), lv = [1, 2, 3, 4, 5].map(l => qs.filter(q => q.lv === l).length);
    console.log(`${sub} ${t.padEnd(4)} ${String(qs.length).padStart(3)} 题（手写 ${qs.filter(q => !q.gen).length}） 难度 1~5: ${lv.join(' / ')}`);
  }
}
console.log(`题库 ${Q.ITEMS.length}（手写 ${Q.ITEMS.filter(q => !q.gen).length}，模板 ${Q.ITEMS.filter(q => q.gen).length}），带图 ${Q.ITEMS.filter(q => q.fig).length} 道手写题 + ${Q.ITEMS.filter(q => q.gen && q.gen(Q.rng(1)).fig).length} 个模板`);
if (errs.length) { console.log('errors:\n  ' + errs.join('\n  ')); process.exit(1); }
console.log('errors: none');

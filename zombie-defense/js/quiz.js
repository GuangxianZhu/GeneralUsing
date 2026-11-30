// 答题工单：基地建筑和据点定时冒工单，每张是一道情景选择题；答对给产出（生产工单）或芯片和研发点（研发工单）
// 规则见 设计-答题工单.md。题库在 quiz/（不放 js/，字体子集只扫 js/）。Node 也能跑（tools/progress.js、tools/quiz_check.js）
(function (root) {
  const M = root.ZD_META || (typeof require !== 'undefined' ? require('./meta.js') : null);
  if (!root.ZD_QBANK && typeof require !== 'undefined') for (const f of ['bank_e', 'bank_m', 'bank_p', 'gen', 'fig']) require('../quiz/' + f + '.js');
  const BANK = root.ZD_QBANK || { items: [], gens: [] };
  const ITEMS = BANK.items.concat(BANK.gens), BY_ID = {};
  for (const q of ITEMS) BY_ID[q.id] = q;

  const H = 3600000, D = 24 * H;
  const REFILL_H = 4, CAP = 6, GIFT = 3, PROD_SHARE = 0.6;
  const NODE_H = 3, BASE_H = 4, BOOST_H = 12, CHIP_BASE = 3, SKIP_PART = 1 / 3, STREAK_N = 5;
  const BOX_DAYS = [1, 3, 7, 21];
  const GEN_FRESH = 3 * D;   // 参数化题隔这么久算「没见过」
  const LV_RANGE = [[1, 2], [1, 3], [2, 4], [3, 5], [3, 5]];   // 按已开放的最高区域
  const SUBS = { E: '嵌入式与设备控制', M: '机械与汽车', P: '物理数学基础' };
  const RES = ['coin', 'parts', 'fuel', 'chips'];
  const P_KEY = { coin: 'coins', parts: 'parts', fuel: 'fuel', chips: 'chips' };
  // 报单方 → 工单类型（prod 生产 / res 研发）、题目分组
  const SRC_NODE = { coin: { kind: 'prod', tops: ['dev'] }, parts: { kind: 'prod', tops: ['mech'] }, fuel: { kind: 'prod', tops: ['eng'] }, chips: { kind: 'res', tops: ['mcu'] } };
  const SRC_BASE = {
    gen: { kind: 'prod', tops: ['elec', 'pel'] }, store: { kind: 'prod', tops: ['calc'] }, depot: { kind: 'prod', tops: ['calc'] },
    lab: { kind: 'res', tops: ['mcu', 'calc', 'pel'] }, armory: { kind: 'res', tops: ['mot'] }, hangar: { kind: 'res', tops: ['car'] }, workshop: { kind: 'res', tops: ['mot', 'dev'] },
  };

  // 小随机数：同一个种子出同一道题、同一个选项顺序
  function rng(seed) {
    let a = seed >>> 0;
    return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }

  function ensure(P) {
    if (!P.quiz) P.quiz = { on: false, cards: [], t: 0, streak: 0, dbl: false, seen: {}, box: {}, stats: { n: 0, right: 0, skip: 0, wrong: 0, bySub: { E: [0, 0], M: [0, 0], P: [0, 0] } }, mastered: 0, rp: 0, tree: {}, flag: [] };
    return P.quiz;
  }
  const cap = P => CAP + ((ensure(P).tree.cab) || 0);
  const interval = P => REFILL_H * H * (1 - 0.1 * ((ensure(P).tree.disp) || 0));
  // 收复 = 连线（补给线上线后改成「连着补给线」）
  const libIds = P => Object.keys(M.NODES).filter(id => M.liberated(P, id));

  function srcInfo(src) {
    const [k, id] = src.split(':');
    if (k === 'n') { const n = M.NODES[id]; return Object.assign({ node: id, name: n.name }, SRC_NODE[n.prod]); }
    return Object.assign({ b: id, name: M.BUILDINGS[id].name }, SRC_BASE[id]);
  }
  function srcValid(P, src) {
    const [k, id] = src.split(':');
    return k === 'n' ? !!M.NODES[id] && M.liberated(P, id) : !!SRC_BASE[id] && M.bOn(P, id);
  }
  function sources(P) {
    const out = { prod: [], res: [] };
    for (const id of libIds(P)) out[SRC_NODE[M.NODES[id].prod].kind].push('n:' + id);
    for (const b in SRC_BASE) if (M.bOn(P, b)) out[SRC_BASE[b].kind].push('b:' + b);
    return out;
  }
  function lvRange(P, shift) {
    const r = LV_RANGE[M.topRegionIdx(P)] || LV_RANGE[0], s = shift || 0;
    return [Math.max(1, Math.min(5, r[0] + s)), Math.max(1, Math.min(5, r[1] + s))];
  }

  // 选新题：先挑没见过的（难度放宽 1 档也找不到就算了），都见过了挑难度范围里上次见到最久的
  function pickQuestion(P, tops, lvr, rand, now, skip) {
    const Qz = ensure(P);
    const pool = ITEMS.filter(q => tops.indexOf(q.top) >= 0 && !Qz.box[q.id] && !skip[q.id]);
    if (!pool.length) return null;
    const fresh = q => q.gen ? !((Qz.seen[q.id] || 0) > now - GEN_FRESH) : !Qz.seen[q.id];
    for (let w = 0; w <= 1; w++) {
      const c = pool.filter(q => fresh(q) && q.lv >= lvr[0] - w && q.lv <= lvr[1] + w);
      if (c.length) return c[Math.floor(rand() * c.length)];
    }
    let c = pool.filter(q => q.lv >= lvr[0] && q.lv <= lvr[1]);
    if (!c.length) c = pool;
    return c.reduce((a, b) => ((Qz.seen[a.id] || 0) <= (Qz.seen[b.id] || 0) ? a : b));
  }

  function makeCard(P, rand, now, opt) {
    const Qz = ensure(P), hand = {};
    for (const c of Qz.cards) hand[c.qid] = 1;
    const seed = (rand() * 2147483647) | 0;
    const S = sources(P);
    // 到期的错题优先，最多占一半
    if (Qz.cards.filter(c => c.rev).length < Math.ceil(cap(P) / 2)) {
      const due = Object.keys(Qz.box).filter(id => BY_ID[id] && Qz.box[id].due <= now && !hand[id]).sort((a, b) => Qz.box[a].due - Qz.box[b].due)[0];
      if (due) {
        let src = Qz.box[due].src;
        if (!src || !srcValid(P, src)) {
          const all = S.prod.concat(S.res), fit = all.filter(s => srcInfo(s).tops.indexOf(BY_ID[due].top) >= 0);
          src = (fit.length ? fit : all)[Math.floor(rand() * (fit.length || all.length))];
        }
        if (src) return { src, qid: due, seed, rev: true };
      }
    }
    if (!S.prod.length && !S.res.length) return null;
    const kind = S.res.length && (!S.prod.length || rand() >= PROD_SHARE) ? 'res' : 'prod';
    const src = S[kind][Math.floor(rand() * S[kind].length)];
    const q = pickQuestion(P, srcInfo(src).tops, lvRange(P, opt && opt.lv), rand, now, hand);
    return q ? { src, qid: q.id, seed, rev: false } : null;
  }

  // 补单：开放时送 GIFT 张；之后每 interval 补 1 张，攒满停表，有空位了从那一刻重新计时。返回存档有没有变
  function tick(P, now, opt, rand) {
    const Qz = ensure(P), R = rand || Math.random;
    let ch = false;
    if (!libIds(P).length) { if (Qz.t) { Qz.t = 0; ch = true; } return ch; }
    if (!Qz.on) {
      Qz.on = true; ch = true;
      for (let i = 0; i < GIFT; i++) { const c = makeCard(P, R, now, opt); if (c) Qz.cards.push(c); }
    }
    if (opt && opt.off) { if (Qz.t) { Qz.t = 0; ch = true; } return ch; }
    const cp = cap(P), iv = interval(P);
    if (Qz.cards.length >= cp) { if (Qz.t) { Qz.t = 0; ch = true; } return ch; }
    if (!Qz.t) { Qz.t = now + iv; return true; }
    while (Qz.t <= now && Qz.cards.length < cp) {
      const c = makeCard(P, R, now, opt);
      if (!c) { Qz.t = now + iv; break; }
      Qz.cards.push(c); ch = true;
      Qz.t = Qz.cards.length < cp ? Qz.t + iv : 0;
    }
    if (Qz.t && Qz.t <= now) Qz.t = now + iv;
    return ch;
  }

  // 显示用：题面、打乱后的选项、正确答案的位置
  function view(card) {
    const q = card && BY_ID[card.qid];
    if (!q) return null;
    const r = rng(card.seed || 1), d = q.gen ? q.gen(r) : q;
    const order = [0, 1, 2, 3];
    for (let i = 3; i > 0; i--) { const j = Math.floor(r() * (i + 1)); const t = order[i]; order[i] = order[j]; order[j] = t; }
    return { id: q.id, sub: q.sub, top: q.top, lv: q.lv, who: q.who, scene: d.scene, q: d.q, opts: order.map(i => d.opts[i]), ans: order.indexOf(0), right: d.opts[0], why: d.why, fig: d.fig || null, gen: !!q.gen, src: srcInfo(card.src), rev: !!card.rev };
  }

  // 全对能拿多少（还没乘连对翻倍）
  // 生产工单只给金币：零件、燃料几乎全靠前哨产出，按小时给会成倍放大；它们只从报单据点的双倍产出里多拿
  function fullReward(P, card) {
    const s = srcInfo(card.src), out = { res: { coin: 0, parts: 0, fuel: 0, chips: 0 }, rp: 0, boost: null, kind: s.kind };
    if (s.kind === 'prod') {
      const h = s.node ? NODE_H : BASE_H;
      // 按不加倍的产出算（nodeRate 的双倍判定是 boostUntil > now，传 Infinity 就不算双倍）
      for (const id of libIds(P)) if (M.NODES[id].prod === 'coin') out.res.coin += M.nodeRate(P, id, Infinity) * h;
      out.res.coin = Math.floor(out.res.coin);
      if (s.node && M.liberated(P, s.node)) out.boost = { id: s.node, h: BOOST_H };
    } else {
      out.res.chips = Math.round(CHIP_BASE * M.REGION_MUL[M.topRegionIdx(P)]);
      out.rp = 1;
    }
    return out;
  }
  // 预览：这张答对能拿多少（含连对翻倍）
  function preview(P, card) {
    const f = fullReward(P, card), m = ensure(P).dbl ? 2 : 1;
    for (const k of RES) f.res[k] *= m;
    f.rp *= m; if (f.boost) f.boost.h *= m;
    f.dbl = m > 1;
    return f;
  }

  // 答题：choice 是打乱后的选项位置，-1 = 不会
  function answer(P, i, choice, now, opt, rand) {
    const Qz = ensure(P), card = Qz.cards[i];
    if (!card) return null;
    const v = view(card);
    Qz.cards.splice(i, 1);
    if (!v) { tick(P, now, opt, rand); return null; }
    const ok = choice === v.ans, skip = choice < 0, dbl = Qz.dbl;
    Qz.dbl = false;
    const f = fullReward(P, card), mul = (ok ? 1 : skip ? SKIP_PART : 0) * (dbl ? 2 : 1);
    const R = { ok, skip, dbl, v, choice, res: {}, rp: 0, boost: null, newDbl: false, box: 0, mastered: false };
    for (const k of RES) { R.res[k] = Math.floor(f.res[k] * mul); P[P_KEY[k]] += R.res[k]; }
    if (ok) {
      R.rp = f.rp * (dbl ? 2 : 1); Qz.rp += R.rp;
      if (f.boost) {
        const rec = P.nodes[f.boost.id], until = now + f.boost.h * (dbl ? 2 : 1) * H;
        rec.boostUntil = Math.max(rec.boostUntil || 0, until);
        R.boost = { id: f.boost.id, name: M.NODES[f.boost.id].name, until: rec.boostUntil, h: f.boost.h * (dbl ? 2 : 1) };
      }
      if (++Qz.streak >= STREAK_N) { Qz.streak = 0; Qz.dbl = true; R.newDbl = true; }
      if (M.track) M.track(P, now, 'quiz', 1);   // 每日任务「答对 n 张工单」
    } else Qz.streak = 0;
    R.streak = Qz.streak;
    const st = Qz.stats;
    st.n++; if (ok) st.right++; else if (skip) st.skip++; else st.wrong++;
    const bs = st.bySub[v.sub] || (st.bySub[v.sub] = [0, 0]);
    bs[0]++; if (ok) bs[1]++;
    // 错题本：答错、不会进第 1 档；复习答对升一档，第 4 档再对 = 掌握
    const b = Qz.box[card.qid];
    if (!ok) { Qz.box[card.qid] = { lv: 1, due: now + BOX_DAYS[0] * D, src: card.src }; R.box = 1; }
    else if (b) {
      if (b.lv >= BOX_DAYS.length) { delete Qz.box[card.qid]; Qz.mastered++; R.mastered = true; }
      else { b.lv++; b.due = now + BOX_DAYS[b.lv - 1] * D; R.box = b.lv; }
    }
    Qz.seen[card.qid] = now;
    tick(P, now, opt, rand);
    return R;
  }

  function toggleFlag(P, id) {
    const f = ensure(P).flag, k = f.indexOf(id);
    if (k >= 0) f.splice(k, 1); else f.push(id);
    return k < 0;
  }
  // 错题本 / 标记列表里显示的题面：参数化题出一道示例
  function sample(id) { return BY_ID[id] ? view({ qid: id, seed: 7, src: 'b:lab' }) : null; }
  function book(P) {
    const Qz = ensure(P);
    return Object.keys(Qz.box).filter(id => BY_ID[id]).sort((a, b) => Qz.box[a].due - Qz.box[b].due).map(id => Object.assign({ box: Qz.box[id] }, sample(id)));
  }

  const QUIZ = {
    ITEMS, BY_ID, SUBS, REFILL_H, CAP, GIFT, NODE_H, BASE_H, BOOST_H, CHIP_BASE, SKIP_PART, STREAK_N, BOX_DAYS, LV_RANGE, SRC_NODE, SRC_BASE,
    rng, ensure, cap, interval, srcInfo, srcValid, sources, lvRange, pickQuestion, makeCard, tick, view, fullReward, preview, answer, toggleFlag, sample, book,
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = QUIZ;
  root.ZD_QUIZ = QUIZ;
})(typeof window !== 'undefined' ? window : globalThis);

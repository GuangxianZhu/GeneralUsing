// 局外：资源、实验室、城防、装备、据点地图、奖励、存档
(function (root) {
  'use strict';
  const DATA = root.ZD_DATA || (typeof require !== 'undefined' ? require('./data.js') : null);
  const { RARITY, GOLD } = DATA;

  const PROFILE_KEY = 'zd_profile_v2';
  const BAG_MAX = 80;

  // ---------- 实验室（芯片 + 金币） ----------
  // cost(lv) = base × grow^lv；b(B, lv) 把等级折算进加成
  const RESEARCH = [
    { id: 'r_dmg',   br: '火力', name: '火力强化', unit: '全部伤害 +5%',        max: 20, chip: 9,  coin: 1500, b: (B, l) => { B.dmg *= 1 + 0.05 * l; } },
    { id: 'r_crit',  br: '火力', name: '精准射击', unit: '枪械暴击率 +2%',      max: 10, chip: 9,  coin: 1120, b: (B, l) => { B.crit += 0.02 * l; } },
    { id: 'r_ball',  br: '火力', name: '弹道专精', unit: '子弹伤害 +6%',        max: 10, chip: 6,  coin: 1120, b: (B, l) => { mulEl(B, 'ballistic', 0.06 * l); } },
    { id: 'r_elec',  br: '火力', name: '电磁专精', unit: '电伤害 +6%',          max: 10, chip: 6,  coin: 1120, b: (B, l) => { mulEl(B, 'electric', 0.06 * l); } },
    { id: 'r_fire',  br: '火力', name: '燃烧专精', unit: '火焰、燃烧伤害 +6%',  max: 10, chip: 6,  coin: 1120, b: (B, l) => { mulEl(B, 'fire', 0.06 * l); mulEl(B, 'burn', 0.06 * l); } },
    { id: 'r_boom',  br: '火力', name: '爆破专精', unit: '爆炸伤害 +6%',        max: 10, chip: 6,  coin: 1120, b: (B, l) => { mulEl(B, 'explosive', 0.06 * l); } },
    { id: 'r_ice',   br: '火力', name: '冰冻专精', unit: '冰伤害 +6%',          max: 10, chip: 6,  coin: 1120, b: (B, l) => { mulEl(B, 'ice', 0.06 * l); } },
    { id: 'r_laser', br: '火力', name: '激光专精', unit: '激光伤害 +6%',        max: 10, chip: 6,  coin: 1120, b: (B, l) => { mulEl(B, 'energy', 0.06 * l); } },
    { id: 'r_luck',  br: '战术', name: '幸运',     unit: '蓝卡以上出现概率 +10%', max: 10, chip: 15, coin: 2250, b: (B, l) => { B.luck += 0.1 * l; } },
    { id: 'r_xp',    br: '战术', name: '战场经验', unit: '经验 +5%',            max: 6,  chip: 12,  coin: 1880, b: (B, l) => { B.xp *= 1 + 0.05 * l; } },
    { id: 'r_reroll', br: '战术', name: '战术刷新', unit: '每局刷新卡牌 +1 次', max: 3,  chip: 30, coin: 4500, grow: 2, b: (B, l) => { B.rerolls += l; } },
    { id: 'r_start', br: '战术', name: '预先部署', unit: '开局自选 1 个技能',   max: 1,  chip: 90, coin: 22500, req: { r_luck: 2 }, b: (B, l) => { if (l) B.startSkill = true; } },
    { id: 'r_slot',  br: '战术', name: '扩展平台', unit: '第 6 个技能位',       max: 1,  chip: 180, coin: 60000, req: { r_reroll: 1, r_dmg: 5 }, b: (B, l) => { if (l) B.slots = 6; } },
  ];

  // ---------- 城防（金币） ----------
  const DEFENSE = [
    { id: 'd_wall',   name: '城墙加固', unit: '城墙血量 +8%',             max: 20, coin: 750, b: (B, l) => { B.wall *= 1 + 0.08 * l; } },
    { id: 'd_armor',  name: '装甲板',   unit: '城墙受到伤害 -3%',         max: 10, coin: 1500, b: (B, l) => { B.armor *= 1 - 0.03 * l; } },
    { id: 'd_regen',  name: '自动修复', unit: '城墙每秒回复 0.05%',       max: 10, coin: 2000, b: (B, l) => { B.regen += 0.0005 * l; } },
    { id: 'd_turret', name: '墙上炮塔', unit: '多 1 座自动机枪（跟着枪械强化）', max: 4, coin: 4000, grow: 1.8, b: (B, l) => { B.turrets += l; } },
    { id: 'd_mine',   name: '地雷带',   unit: '每波开局在墙前多埋 4 颗地雷', max: 3, coin: 3000, grow: 1.8, b: (B, l) => { B.mines += 4 * l; } },
  ];

  function mulEl(B, k, v) { B.el[k] = (B.el[k] || 1) * (1 + v); }
  function costOf(def, lv) {
    const g = def.grow || 1.35;
    return { chip: Math.ceil((def.chip || 0) * Math.pow(g, lv)), coin: Math.ceil((def.coin || 0) * Math.pow(g, lv) / 10) * 10 };
  }

  // ---------- 装备 ----------
  const SLOTS = [
    { k: 'helmet', name: '头盔', main: 'crit' },
    { k: 'armor',  name: '护甲', main: 'wall' },
    { k: 'gloves', name: '手套', main: 'dmg' },
    { k: 'legs',   name: '护腿', main: 'wall' },
    { k: 'boots',  name: '靴子', main: 'coin' },
    { k: 'pack',   name: '背包', main: 'luck' },
  ];
  // t 里 {v} 是数值；pct 显示成百分比；path/op 是改技能数值的词条；minR 最低品质；ex 金色专属
  const AFFIX = [
    { k: 'dmg',  t: '全部伤害 +{v}',   base: 0.018,  pct: true, w: 10 },
    { k: 'crit', t: '枪械暴击 +{v}',   base: 0.009, pct: true, w: 6 },
    { k: 'wall', t: '城墙血量 +{v}',   base: 0.024,  pct: true, w: 8 },
    { k: 'coin', t: '金币 +{v}',       base: 0.036,  pct: true, w: 5 },
    { k: 'xp',   t: '经验 +{v}',       base: 0.018,  pct: true, w: 5 },
    { k: 'luck', t: '幸运 +{v}',       base: 0.03,  pct: true, w: 4 },
    { k: 'el_ballistic', t: '子弹伤害 +{v}',       base: 0.036, pct: true, w: 4 },
    { k: 'el_electric',  t: '电伤害 +{v}',         base: 0.036, pct: true, w: 4 },
    { k: 'el_fire',      t: '火焰、燃烧伤害 +{v}', base: 0.036, pct: true, w: 4 },
    { k: 'el_explosive', t: '爆炸伤害 +{v}',       base: 0.036, pct: true, w: 4 },
    { k: 'el_ice',       t: '冰伤害 +{v}',         base: 0.036, pct: true, w: 4 },
    { k: 'el_energy',    t: '激光伤害 +{v}',       base: 0.036, pct: true, w: 4 },
    { k: 'vs_runner',  t: '对疾跑者 +{v}', base: 0.06, pct: true, w: 2 },
    { k: 'vs_shield',  t: '对持盾僵尸 +{v}', base: 0.06, pct: true, w: 2 },
    { k: 'vs_flyer',   t: '对飞行尸 +{v}', base: 0.06, pct: true, w: 2 },
    { k: 'vs_bloater', t: '对肥尸 +{v}',   base: 0.06, pct: true, w: 2 },
    { k: 'vs_dog',     t: '对疯狗 +{v}',   base: 0.06, pct: true, w: 2 },
    { k: 'sk_gun',    t: '枪械伤害 +{v}',     path: 'gun.dmg',    op: 'mul', base: 0.036, pct: true, w: 3, minR: 1 },
    { k: 'sk_lance',  t: '电磁穿刺伤害 +{v}', path: 'lance.dmg',  op: 'mul', base: 0.048, pct: true, w: 2, minR: 1 },
    { k: 'sk_air',    t: '空投轰炸伤害 +{v}', path: 'air.dmg',    op: 'mul', base: 0.048, pct: true, w: 2, minR: 1 },
    { k: 'sk_thermo', t: '温压弹伤害 +{v}',   path: 'thermo.dmg', op: 'mul', base: 0.048, pct: true, w: 2, minR: 1 },
    { k: 'sk_ice',    t: '冰爆伤害 +{v}',     path: 'ice.dmg',    op: 'mul', base: 0.048, pct: true, w: 2, minR: 1 },
    { k: 'sk_drone',  t: '无人机伤害 +{v}',   path: 'drone.dmg',  op: 'mul', base: 0.048, pct: true, w: 2, minR: 1 },
    { k: 'sk_th_r',   t: '温压弹范围 +{v}',   path: 'thermo.radius', op: 'mul', base: 0.036, pct: true, w: 2, minR: 2 },
    { k: 'sk_ice_f',  t: '冻结时间 +{v} 秒',  path: 'ice.freeze', op: 'add', base: 0.09, w: 2, minR: 2 },
    { k: 'sk_air_b',  t: '空投炸弹 +{v}',     path: 'air.bombs',  op: 'add', fixed: 1, w: 2, minR: 2 },
    { k: 'sk_pierce', t: '子弹穿透 +{v}',     path: 'gun.pierce', op: 'add', fixed: 1, w: 1, minR: 3 },
    { k: 'ex_lance_n', t: '电矛数量 +1',       path: 'lance.count',   op: 'add', fixed: 1, ex: true },
    { k: 'ex_split',   t: '子弹自带分裂 +1',   path: 'gun.split',     op: 'add', fixed: 1, ex: true },
    { k: 'ex_drone_n', t: '无人机 +1',         path: 'drone.count',   op: 'add', fixed: 1, ex: true },
    { k: 'ex_th_n',    t: '温压弹每次多 1 枚', path: 'thermo.shells', op: 'add', fixed: 1, ex: true },
    { k: 'ex_burst',   t: '枪械连发 +1',       path: 'gun.burst',     op: 'add', fixed: 1, ex: true },
    { k: 'ex_ice_n',   t: '冰爆数量 +1',       path: 'ice.count',     op: 'add', fixed: 1, ex: true },
  ];
  const AFFIX_BY = {};
  for (const a of AFFIX) AFFIX_BY[a.k] = a;
  const MAIN_BASE = { crit: 0.012, wall: 0.03, dmg: 0.025, coin: 0.04, luck: 0.04 };
  const MAIN_NAME = { crit: '枪械暴击', wall: '城墙血量', dmg: '全部伤害', coin: '金币', luck: '幸运' };
  const ENH_MAX = 10;

  function rollRarity(rand, min, luck) {
    let total = 0;
    const w = RARITY.map((r, i) => { const v = i < min ? 0 : r.w * (i >= 2 ? 1 + luck : 1); total += v; return v; });
    let x = rand() * total, i = 0;
    while (i < w.length - 1 && x >= w[i]) { x -= w[i]; i++; }
    return i;
  }

  function makeItem(P, rar, rand, slotK) {
    rand = rand || Math.random;
    const slot = slotK ? SLOTS.find(s => s.k === slotK) : SLOTS[(rand() * SLOTS.length) | 0];
    const m = RARITY[rar].m;
    const aff = [];
    const n = rar + 1;
    if (rar === GOLD) {
      const ex = AFFIX.filter(a => a.ex);
      aff.push({ k: ex[(rand() * ex.length) | 0].k, v: 1 });
    }
    const pool = AFFIX.filter(a => !a.ex && (a.minR || 0) <= rar);
    while (aff.length < n && pool.length) {
      let total = 0;
      for (const a of pool) total += a.w;
      let x = rand() * total, i = 0;
      while (i < pool.length - 1 && x >= pool[i].w) { x -= pool[i].w; i++; }
      const a = pool[i]; pool.splice(i, 1);
      const v = a.fixed ? a.fixed : +(a.base * m * (0.75 + 0.5 * rand())).toFixed(3);
      aff.push({ k: a.k, v });
    }
    return { id: P.nextId++, slot: slot.k, rar, enh: 0, main: { k: slot.main, v: +(MAIN_BASE[slot.main] * m).toFixed(3) }, aff, isNew: true };
  }

  function mainValue(it) { return it.main.v * (1 + 0.15 * it.enh); }
  function fmtPct(v) { return (Math.round(v * 1000) / 10) + '%'; }
  function affText(a) {
    const d = AFFIX_BY[a.k];
    if (!d) return '';
    const val = d.pct ? fmtPct(a.v) : String(+(+a.v).toFixed(2));
    return d.t.replace('{v}', val);
  }
  function mainText(it) { return MAIN_NAME[it.main.k] + ' +' + fmtPct(mainValue(it)); }
  function enhCost(it) { return Math.ceil(100 * (it.rar + 1) * Math.pow(1.5, it.enh) / 10) * 10; }
  function salvageValue(it) { return Math.round(30 * Math.pow(2.2, it.rar) + 0.5 * spentOnEnh(it)); }
  function spentOnEnh(it) { let s = 0; for (let i = 0; i < it.enh; i++) s += Math.ceil(100 * (it.rar + 1) * Math.pow(1.5, i) / 10) * 10; return s; }

  // ---------- 地图：第一区域 城郊农场 ----------
  // rec = 推荐战力。hp 由推荐战力换算：战力 1000（无养成）对应胜率 70% 的血量倍率 × (rec/1000)^1.3
  const HP70 = { 10: 1.75, 20: 2.07 };
  const REGIONS = [
    {
      id: 'farm', name: '城郊农场', special: 'dog', specialName: '疯狗群',
      specialDesc: '极快，成群冲过来，怕冰',
      nodes: [
        { id: 'f1', name: '农场入口', terrain: 'plain',  rec: 600,  x: 180, y: 410, links: ['f2', 'f3'] },
        { id: 'f2', name: '麦田',     terrain: 'plain',  rec: 800,  x: 80,  y: 330, links: ['f1', 'f4', 'f5'] },
        { id: 'f3', name: '雾谷',     terrain: 'fog',    rec: 900,  x: 280, y: 330, links: ['f1', 'f4', 'f6'] },
        { id: 'f4', name: '老石桥',   terrain: 'bridge', rec: 1100, x: 180, y: 250, links: ['f2', 'f3', 'f7'] },
        { id: 'f5', name: '雨中果园', terrain: 'rain',   rec: 1300, x: 60,  y: 180, links: ['f2', 'f7'] },
        { id: 'f6', name: '夜路',     terrain: 'night',  rec: 1600, x: 300, y: 180, links: ['f3', 'f8'] },
        { id: 'f7', name: '粮仓',     terrain: 'snow',   rec: 2000, x: 150, y: 110, links: ['f4', 'f5', 'f8'] },
        { id: 'f8', name: '农场主宅', terrain: 'night',  rec: 2500, x: 250, y: 45,  links: ['f6', 'f7'], boss: true },
      ],
    },
  ];
  const NODES = {};
  for (const r of REGIONS) r.nodes.forEach((n, i) => {
    n.region = r.id; n.tier = i + 1; n.waves = n.boss ? 20 : 10;
    n.hp = +(HP70[n.waves] * Math.pow(n.rec / 1000, 1.3)).toFixed(2);
    n.reward = 1 + 0.2 * i;
    NODES[n.id] = n;
  });

  // ---------- 存档 ----------
  function newProfile() {
    return { v: 2, coins: 0, chips: 0, research: {}, defense: {}, bag: [], equip: {}, nodes: {}, stats: { runs: 0, wins: 0, kills: 0 }, nextId: 1 };
  }
  function migrate(P) {
    const d = newProfile();
    for (const k in d) if (P[k] === undefined) P[k] = d[k];
    return P;
  }
  function load(storage) {
    let P = null;
    try { P = JSON.parse(storage.getItem(PROFILE_KEY)); } catch (e) { P = null; }
    if (!P) {
      P = newProfile();
      // 阶段 1~2 攒下的金币带过来
      try { const old = JSON.parse(storage.getItem('zd_meta_v1')); if (old && old.coins) P.coins = Math.floor(old.coins); } catch (e) { /* 没有旧存档 */ }
    }
    return migrate(P);
  }
  function save(storage, P) { try { storage.setItem(PROFILE_KEY, JSON.stringify(P)); } catch (e) { /* 存储满或被禁用 */ } }
  function exportText(P) { return 'ZD2:' + btoa(unescape(encodeURIComponent(JSON.stringify(P)))); }
  function importText(txt) {
    txt = (txt || '').trim();
    if (txt.indexOf('ZD2:') !== 0) throw new Error('不是尸潮防线的存档');
    const P = JSON.parse(decodeURIComponent(escape(atob(txt.slice(4)))));
    if (!P || P.v !== 2) throw new Error('存档版本不对');
    return migrate(P);
  }

  // ---------- 加成汇总 ----------
  function itemById(P, id) { return P.bag.find(it => it.id === id); }
  function equipped(P) { return SLOTS.map(s => itemById(P, P.equip[s.k])).filter(Boolean); }

  function bonus(P) {
    const B = DATA.defaultBonus();
    for (const r of RESEARCH) { const l = P.research[r.id] || 0; if (l) r.b(B, l); }
    for (const d of DEFENSE) { const l = P.defense[d.id] || 0; if (l) d.b(B, l); }
    // 装备：同类词条先相加再生效
    const sum = {};
    const add = (k, v) => { sum[k] = (sum[k] || 0) + v; };
    for (const it of equipped(P)) {
      add(it.main.k, mainValue(it));
      for (const a of it.aff) {
        const d = AFFIX_BY[a.k];
        if (!d) continue;
        if (d.path) B.skillEff.push({ path: d.path, op: d.op, v: a.v, fixed: true });
        else add(a.k, a.v);
      }
    }
    for (const k in sum) {
      const v = sum[k];
      if (k === 'dmg') B.dmg *= 1 + v;
      else if (k === 'crit') B.crit += v;
      else if (k === 'wall') B.wall *= 1 + v;
      else if (k === 'coin') B.coin *= 1 + v;
      else if (k === 'xp') B.xp *= 1 + v;
      else if (k === 'luck') B.luck += v;
      else if (k.indexOf('el_') === 0) { const e = k.slice(3); mulEl(B, e, v); if (e === 'fire') mulEl(B, 'burn', v); }
      else if (k.indexOf('vs_') === 0) B.vs[k.slice(3)] = (B.vs[k.slice(3)] || 1) * (1 + v);
    }
    return B;
  }

  // 战力：以无养成 = 1000 为基准的估算
  const EL_TYPES = ['ballistic', 'electric', 'explosive', 'fire', 'ice', 'energy'];
  function power(B) {
    let el = 0;
    for (const t of EL_TYPES) el += B.el[t] || 1;
    el /= EL_TYPES.length;
    let vs = 0, vn = 0;
    for (const k in B.vs) { vs += B.vs[k] - 1; vn++; }
    const d = B.dmg * el * (1 + B.crit * 0.6) * (1 + 0.11 * B.turrets) * (1 + 0.034 * B.mines) * (1 + 0.04 * B.rerolls)
      * (B.slots > 5 ? 1.1 : 1) * (B.startSkill ? 1.04 : 1) * Math.pow(B.xp, 0.3) * (1 + B.luck * 0.15)
      * (1 + 0.03 * B.skillEff.length) * (1 + vs * 0.06);
    const w = Math.pow(B.wall / B.armor, 0.5) * Math.pow(1 + B.regen * 200, 0.2);
    return Math.round(1000 * d * w);
  }

  // 物品价值（自动装备用）：按对战力的贡献估
  function itemScore(it) {
    const W = { dmg: 1, crit: 0.6, wall: 0.3, coin: 0.15, xp: 0.3, luck: 0.15 };
    let s = (W[it.main.k] || 0) * mainValue(it);
    for (const a of it.aff) {
      const d = AFFIX_BY[a.k];
      if (!d) continue;
      if (d.ex) s += 0.12;
      else if (d.path) s += d.pct ? a.v * 0.35 : 0.05 * a.v;
      else if (a.k.indexOf('el_') === 0) s += a.v * 0.17;
      else if (a.k.indexOf('vs_') === 0) s += a.v * 0.06;
      else s += (W[a.k] || 0) * a.v;
    }
    return s;
  }

  // ---------- 地图规则 ----------
  function nodeOpen(P, id) {
    const n = NODES[id];
    if (n.tier === 1) return true;
    return n.links.some(l => (P.nodes[l] && P.nodes[l].stars > 0));
  }

  // ---------- 结算 ----------
  // g = 结束的 Game；ctx = { mode: 'node', id } 或 { mode: 'free' }
  function finishRun(P, g, ctx, rand) {
    rand = rand || Math.random;
    const win = g.state === 'win';
    const B = g.B;
    const R = { win, coins: Math.floor(g.coins * (win ? 1 : 0.6)), chips: 0, stars: 0, newStars: 0, items: [], salvaged: 0 };
    R.chips += g.elitesKilled + g.bossKilled * 10;
    let tier = 1;
    if (ctx && ctx.mode === 'node') {
      const n = NODES[ctx.id];
      tier = n.tier;
      if (win) {
        const p = g.wallHp / g.wallMax;
        R.stars = p >= 0.8 ? 3 : p >= 0.5 ? 2 : 1;
        const rec = P.nodes[n.id] || { stars: 0, clears: 0 };
        R.newStars = Math.max(0, R.stars - rec.stars);
        R.chips += R.newStars * 3 + (rec.clears === 0 && n.boss ? 20 : 0);
        rec.stars = Math.max(rec.stars, R.stars); rec.clears++;
        P.nodes[n.id] = rec;
      }
    } else if (g.diff && g.diff.level) {
      tier = Math.max(1, Math.round(g.diff.level * 0.8));
    }
    // 掉落
    const luck = B.luck + 0.05 * tier;
    const drops = [];
    for (let i = 0; i < g.elitesKilled; i++) if (rand() < 0.35) drops.push(0);
    for (let i = 0; i < g.bossKilled; i++) drops.push(3);
    if (win) { if (rand() < 0.5 + 0.05 * tier) drops.push(0); }
    else if (rand() < 0.4 * g.wave / g.waves) drops.push(0);
    for (const min of drops) {
      const it = makeItem(P, rollRarity(rand, min, luck), rand);
      if (P.bag.length >= BAG_MAX) { R.salvaged += salvageValue(it); continue; }
      P.bag.push(it); R.items.push(it);
    }
    R.coins += R.salvaged;
    P.coins += R.coins; P.chips += R.chips;
    P.stats.runs++; if (win) P.stats.wins++; P.stats.kills += g.kills;
    return R;
  }

  // ---------- 养成操作 ----------
  function reqMet(P, def) {
    if (!def.req) return true;
    for (const k in def.req) if ((P.research[k] || 0) < def.req[k]) return false;
    return true;
  }
  function upgrade(P, def, table) {
    const lv = P[table][def.id] || 0;
    if (lv >= def.max || !reqMet(P, def)) return false;
    const c = costOf(def, lv);
    if (P.coins < c.coin || P.chips < c.chip) return false;
    P.coins -= c.coin; P.chips -= c.chip;
    P[table][def.id] = lv + 1;
    return true;
  }
  function equip(P, id) {
    const it = itemById(P, id);
    if (!it) return;
    P.equip[it.slot] = it.id; it.isNew = false;
  }
  function unequip(P, slot) { delete P.equip[slot]; }
  function isEquipped(P, it) { return P.equip[it.slot] === it.id; }
  function enhance(P, id) {
    const it = itemById(P, id);
    if (!it || it.enh >= ENH_MAX) return false;
    const c = enhCost(it);
    if (P.coins < c) return false;
    P.coins -= c; it.enh++;
    return true;
  }
  function salvage(P, ids) {
    let got = 0;
    P.bag = P.bag.filter(it => {
      if (ids.indexOf(it.id) < 0 || isEquipped(P, it)) return true;
      got += salvageValue(it); return false;
    });
    P.coins += got;
    return got;
  }
  // 每个部位换上分数最高的
  function autoEquip(P) {
    for (const s of SLOTS) {
      let best = null;
      for (const it of P.bag) if (it.slot === s.k && (!best || itemScore(it) > itemScore(best))) best = it;
      if (best) P.equip[s.k] = best.id;
    }
    for (const it of P.bag) it.isNew = false;
  }
  // 3 件同品质（未装备，分数最低的）合成 1 件高一档，部位随机
  function mergeOnce(P, rar, rand) {
    if (rar >= GOLD) return null;
    const pool = P.bag.filter(it => it.rar === rar && !isEquipped(P, it)).sort((a, b) => itemScore(a) - itemScore(b));
    if (pool.length < 3) return null;
    const ids = pool.slice(0, 3).map(it => it.id);
    P.bag = P.bag.filter(it => ids.indexOf(it.id) < 0);
    const it = makeItem(P, rar + 1, rand);
    P.bag.push(it);
    return it;
  }

  const META = {
    RESEARCH, DEFENSE, SLOTS, AFFIX, REGIONS, NODES, BAG_MAX, ENH_MAX,
    costOf, reqMet, makeItem, rollRarity, affText, mainText, mainValue, enhCost, salvageValue, itemScore,
    newProfile, load, save, exportText, importText, bonus, power, nodeOpen, finishRun,
    upgrade, equip, unequip, isEquipped, enhance, salvage, autoEquip, mergeOnce, itemById,
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = META;
  root.ZD_META = META;
})(typeof window !== 'undefined' ? window : globalThis);

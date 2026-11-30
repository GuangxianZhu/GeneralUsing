// 局外：资源、基地地块和建筑、实验室、城防、装备、据点地图、奖励、存档
(function (root) {
  'use strict';
  const DATA = root.ZD_DATA || (typeof require !== 'undefined' ? require('./data.js') : null);
  const { RARITY, GOLD } = DATA;

  const PROFILE_KEY = 'zd_profile_v4', OLD_KEYS = ['zd_profile_v3', 'zd_profile_v2'], RUN_KEY = 'zd_run_v1';
  const BAG_MAX = 80;

  // ---------- 实验室（芯片 + 金币） ----------
  // cost(lv) = base × grow^lv；b(B, lv) 把等级折算进加成
  const RESEARCH = [
    { id: 'r_dmg',   br: '火力', name: '火力强化', unit: '全部伤害 +5%',        max: 20, chip: 14,  coin: 3000, b: (B, l) => { B.dmg *= 1 + 0.05 * l; } },
    { id: 'r_crit',  br: '火力', name: '精准射击', unit: '枪械暴击率 +2%',      max: 10, chip: 14,  coin: 2240, b: (B, l) => { B.crit += 0.02 * l; } },
    { id: 'r_ball',  br: '火力', name: '弹道专精', unit: '子弹伤害 +6%',        max: 10, chip: 9,  coin: 2240, b: (B, l) => { mulEl(B, 'ballistic', 0.06 * l); } },
    { id: 'r_elec',  br: '火力', name: '电磁专精', unit: '电伤害 +6%',          max: 10, chip: 9,  coin: 2240, b: (B, l) => { mulEl(B, 'electric', 0.06 * l); } },
    { id: 'r_fire',  br: '火力', name: '燃烧专精', unit: '火焰、燃烧伤害 +6%',  max: 10, chip: 9,  coin: 2240, b: (B, l) => { mulEl(B, 'fire', 0.06 * l); mulEl(B, 'burn', 0.06 * l); } },
    { id: 'r_boom',  br: '火力', name: '爆破专精', unit: '爆炸伤害 +6%',        max: 10, chip: 9,  coin: 2240, b: (B, l) => { mulEl(B, 'explosive', 0.06 * l); } },
    { id: 'r_ice',   br: '火力', name: '冰冻专精', unit: '冰伤害 +6%',          max: 10, chip: 9,  coin: 2240, b: (B, l) => { mulEl(B, 'ice', 0.06 * l); } },
    { id: 'r_laser', br: '火力', name: '激光专精', unit: '激光伤害 +6%',        max: 10, chip: 9,  coin: 2240, b: (B, l) => { mulEl(B, 'energy', 0.06 * l); } },
    { id: 'r_luck',  br: '战术', name: '幸运',     unit: '蓝卡以上出现概率 +10%', max: 10, chip: 22, coin: 4500, b: (B, l) => { B.luck += 0.1 * l; } },
    { id: 'r_xp',    br: '战术', name: '战场经验', unit: '经验 +5%',            max: 6,  chip: 18,  coin: 3760, b: (B, l) => { B.xp *= 1 + 0.05 * l; } },
    { id: 'r_reroll', br: '战术', name: '战术刷新', unit: '每局刷新卡牌 +1 次', max: 3,  chip: 45, coin: 9000, grow: 2, b: (B, l) => { B.rerolls += l; } },
    { id: 'r_start', br: '战术', name: '预先部署', unit: '开局自选 1 个技能',   max: 1,  chip: 135, coin: 45000, req: { r_luck: 2 }, labLv: 3, b: (B, l) => { if (l) B.startSkill = true; } },
    { id: 'r_slot',  br: '战术', name: '扩展平台', unit: '第 6 个技能位',       max: 1,  chip: 270, coin: 120000, req: { r_reroll: 1, r_dmg: 5 }, labLv: 5, b: (B, l) => { if (l) B.slots = 6; } },
  ];

  // ---------- 城防（金币） ----------
  const DEFENSE = [
    { id: 'd_wall',   name: '城墙加固', unit: '城墙血量 +8%',             max: 20, coin: 1500, b: (B, l) => { B.wall *= 1 + 0.08 * l; } },
    { id: 'd_armor',  name: '装甲板',   unit: '城墙受到伤害 -3%',         max: 10, coin: 3000, b: (B, l) => { B.armor *= 1 - 0.03 * l; } },
    { id: 'd_regen',  name: '自动修复', unit: '城墙每秒回复 0.05%',       max: 10, coin: 4000, b: (B, l) => { B.regen += 0.0005 * l; } },
    { id: 'd_turret', name: '墙上炮塔', unit: '多 1 座自动机枪（跟着枪械强化）', max: 4, coin: 8000, grow: 1.8, b: (B, l) => { B.turrets += l; } },
    { id: 'd_mine',   name: '地雷带',   unit: '每波开局在墙前多埋 4 颗地雷', max: 3, coin: 6000, grow: 1.8, b: (B, l) => { B.mines += 4 * l; } },
  ];

  function mulEl(B, k, v) { B.el[k] = (B.el[k] || 1) * (1 + v); }
  function costOf(def, lv) {
    const g = def.grow || 1.5;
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

  // ---------- 地图 ----------
  // rec = 推荐战力。hp 由推荐战力换算：战力 1000（无养成）对应胜率 70% 的血量倍率 × (rec/1000)^1.3
  // hp70 是守城的倍率，hp70a 是攻城的（tools/calibrate.js 最后一个参数写 attack 量出来）
  // 攻城的指数比守城大一点：守城在高战力下实际比公式难，攻城跟着公式走，指数相同的话后期推得太快
  // 三个区域共用一张网格布局，第二区域左右镜像
  const ATTACK_EXP = 1.6;
  const LAYOUT = [
    { x: 180, y: 410, links: [1, 2] }, { x: 80, y: 330, links: [0, 3, 4] }, { x: 280, y: 330, links: [0, 3, 5] },
    { x: 180, y: 250, links: [1, 2, 6] }, { x: 60, y: 180, links: [1, 6] }, { x: 300, y: 180, links: [2, 7] },
    { x: 150, y: 110, links: [3, 4, 7] }, { x: 250, y: 45, links: [5, 6] },
  ];
  // 产出：每小时基础量
  const PROD = {
    coin:  { name: '金币', short: '金', base: 120 },
    parts: { name: '零件', short: '件', base: 4 },
    fuel:  { name: '燃料', short: '油', base: 2.5 },
    chips: { name: '芯片', short: '芯', base: 0.5 },
  };
  const COLLECT_CAP_H = 12;
  // [名字, 地形, 推荐战力, 产出, 全局加成]
  const REGION_DEF = [
    { id: 'farm', pre: 'f', name: '城郊农场', special: 'dog', specialName: '疯狗群', specialDesc: '极快，成群冲过来，怕冰',
      hp70: { 10: 1.75, 20: 2.07 }, hp70a: { 10: 1.36, 20: 1.12 }, prodMul: 1, mirror: false, nodes: [
        ['农场入口', 'plain', 600, 'coin'], ['麦田', 'plain', 800, 'coin'], ['雾谷', 'fog', 900, 'fuel'],
        ['老石桥', 'bridge', 1100, 'parts'], ['雨中果园', 'rain', 1300, 'coin'], ['夜路', 'night', 1600, 'chips'],
        ['粮仓', 'snow', 2000, 'coin', { k: 'wall', v: 0.1, text: '城墙血量 +10%' }], ['农场主宅', 'night', 2500, 'coin'],
      ] },
    { id: 'highway', pre: 'h', name: '高速公路', special: 'rammer', specialName: '撞车尸', specialDesc: '进射程后冲刺撞墙，伤害很高；麻痹、冻结、减速能拦住',
      hp70: { 10: 1.32, 20: 1.34 }, hp70a: { 10: 0.78, 20: 0.82 }, prodMul: 1.8, mirror: true, nodes: [
        ['收费站', 'highway', 3000, 'coin'], ['服务区', 'plain', 3400, 'coin'], ['加油站', 'rain', 3800, 'fuel'],
        ['高架桥', 'bridge', 4300, 'parts'], ['物流园', 'fog', 4900, 'parts'], ['雷达站', 'night', 5600, 'chips', { k: 'firstGreen', text: '每局第一次升级选卡至少绿色' }],
        ['隧道口', 'fog', 6500, 'coin'], ['立交枢纽', 'highway', 8000, 'coin'],
      ] },
    { id: 'port', pre: 'p', name: '港口', special: 'drowner', specialName: '水鬼', specialDesc: '从场地中段的水里冒出来，跳过逼近区；怕电',
      hp70: { 10: 1.75, 20: 1.98 }, hp70a: { 10: 1.07, 20: 0.82 }, prodMul: 3, mirror: false, nodes: [
        ['渔码头', 'dock', 10000, 'coin'], ['集装箱堆场', 'dock', 11500, 'parts'], ['油库', 'rain', 13000, 'fuel'],
        ['跨海大桥', 'bridge', 15000, 'coin'], ['发电厂', 'night', 17000, 'chips', { k: 'el_electric', v: 0.1, text: '电伤害 +10%' }],
        ['灯塔', 'fog', 19000, 'coin'], ['机场', 'rain', 22000, 'fuel', { k: 'planes', v: 1, text: '空投轰炸每次多 1 架' }], ['港务大楼', 'dock', 25000, 'coin'],
      ] },
    { id: 'chem', pre: 'k', name: '化工园区', special: 'toxic', specialName: '毒尸', specialDesc: '死在城墙附近会放毒雾腐蚀城墙，要在远处杀；怕火',
      hp70: { 10: 2.05, 20: 2.16 }, hp70a: { 10: 1.05, 20: 1.02 }, prodMul: 4.5, mirror: true, nodes: [
        ['化工厂大门', 'chemical', 28000, 'coin'], ['储罐区', 'chemical', 32000, 'fuel'], ['污水处理站', 'fog', 37000, 'parts'],
        ['管廊桥', 'bridge', 42000, 'coin'], ['实验楼', 'night', 48000, 'chips', { k: 'el_fire', v: 0.1, text: '火焰、燃烧伤害 +10%' }],
        ['仓储中心', 'rain', 55000, 'parts'], ['控制室', 'chemical', 63000, 'coin', { k: 'vehicle', v: 0.2, text: '载具伤害 +20%' }], ['反应塔', 'chemical', 72000, 'coin'],
      ] },
    { id: 'city', pre: 'm', name: '市中心', special: 'spitter', specialName: '狙击尸 + 飞行尸群', specialDesc: '狙击尸停在射程边缘远程打城墙，还带着成群的飞行尸',
      hp70: { 10: 1.5, 20: 1.94 }, hp70a: { 10: 1.06, 20: 0.78 }, prodMul: 7, mirror: false, nodes: [
        ['环线入口', 'ruins', 70000, 'coin'], ['商业街', 'ruins', 77000, 'coin'], ['地铁站', 'night', 85000, 'parts'],
        ['医院', 'fog', 93000, 'chips', { k: 'wall', v: 0.1, text: '城墙血量 +10%' }], ['电视塔', 'rain', 102000, 'fuel'],
        ['军械库', 'night', 112000, 'parts', { k: 'gun', v: 0.15, text: '主武器伤害 +15%' }], ['市政厅', 'ruins', 123000, 'coin'], ['指挥中心', 'night', 135000, 'coin'],
      ] },
  ];
  const REGIONS = [], NODES = {};
  REGION_DEF.forEach((rd, ri) => {
    const pre = rd.pre;
    const r = { id: rd.id, idx: ri, name: rd.name, special: rd.special, specialName: rd.specialName, specialDesc: rd.specialDesc, prodMul: rd.prodMul, nodes: [] };
    rd.nodes.forEach((d, i) => {
      const L = LAYOUT[i];
      const n = {
        id: pre + (i + 1), name: d[0], terrain: d[1], rec: d[2], prod: d[3], buff: d[4] || null,
        x: rd.mirror ? 360 - L.x : L.x, y: L.y, links: L.links.map(k => pre + (k + 1)),
        region: rd.id, tier: i + 1, boss: i === 7,
      };
      n.waves = n.boss ? 20 : 10;
      n.hp = +(rd.hp70[n.waves] * Math.pow(n.rec / 1000, 1.3)).toFixed(2);
      n.hpA = +(rd.hp70a[n.waves] * Math.pow(n.rec / 1000, ATTACK_EXP)).toFixed(2);
      n.reward = (1 + 0.15 * i) * rd.prodMul;
      r.nodes.push(n); NODES[n.id] = n;
    });
    r.bossId = r.nodes[7].id;
    REGIONS.push(r);
  });

  // ---------- 补给站 ----------
  // depot：补给站要几级才能做
  const SUPPLIES = [
    { id: 'medkit',   name: '急救包',   text: '城墙低于 40% 时回复 30%（一次）', parts: 15, coin: 800,  depot: 1, b: B => { B.medkit = 1; } },
    { id: 'terminal', name: '战术终端', text: '本局多 1 次刷新卡牌',            parts: 10, coin: 600,  depot: 1, b: B => { B.rerolls += 1; } },
    { id: 'airdrop',  name: '空投箱',   text: '开局送 1 次蓝卡以上的选卡',      parts: 20, coin: 1000, depot: 2, b: B => { B.startPicks += 1; } },
    { id: 'lucky',    name: '幸运硬币', text: '本局幸运 +50%',                  parts: 12, coin: 700,  depot: 2, b: B => { B.luck += 0.5; } },
    { id: 'ammo',     name: '弹药箱',   text: '本局全部伤害 +15%',              parts: 25, coin: 1200, depot: 4, b: B => { B.dmg *= 1.15; } },
  ];
  const SWEEP_COST = { normal: 15, boss: 40 };
  const BOX_COST = 5;

  // ---------- 基地（地块布局） ----------
  // 3 列 × 5 行，地块下标 = 行 × 3 + 列；第 3 行中间（7）是指挥部，不能拆、不能搬
  const BASE_COLS = 3, BASE_ROWS = 5, HQ_TILE = 7, HQ_MAX = 6, B_MAX = 5;
  // 解锁顺序：指挥部 Lv1 开上下左右 4 块，之后每级 +2，从里往外
  const TILE_ORDER = [4, 6, 8, 10, 3, 5, 9, 11, 1, 13, 0, 2, 12, 14];
  const TILE_TRAIT = { 0: 'wall', 1: 'wall', 2: 'wall', 5: 'high', 9: 'water', 13: 'cellar' };
  // fx：对哪种建筑有效（后续版本的建筑这里先不列）
  const TRAITS = {
    wall:   { name: '靠墙',   fx: { workshop: '城防里城墙加固、装甲板、自动修复的效果 +10%' } },
    high:   { name: '高地',   fx: {} },
    water:  { name: '水源',   fx: { dorm: '这座宿舍容量 +1' } },
    cellar: { name: '地下室', fx: { lab: '研究金币花费 -5%', store: '这座仓库上限再 +2 小时' } },
  };
  const WALL_DEF = 0.1, CELLAR_LAB = 0.05, CELLAR_STORE = 2;
  // kind：func 功能建筑（每种 1 座，耗电 2 / 级）、aux 辅助建筑（耗电 1 / 级，发电机不耗电）
  // cost[lv - 1] = 升到 lv 的花费 [金币, 零件]
  const BUILDINGS = {
    lab:      { name: '实验室',   kind: 'func', color: '#3f6f8c', desc: '研究火力和战术。每项研究上限 = 满级 × 等级 / 5；预先部署要 Lv3，扩展平台要 Lv5',
      cost: [[2500, 0], [8000, 20], [25000, 60], [280000, 500], [1300000, 1800]] },
    workshop: { name: '城防工坊', kind: 'func', color: '#80703c', desc: '升级城防。每项城防上限 = 满级 × 等级 / 5',
      cost: [[1500, 0], [4000, 10], [12000, 30], [125000, 250], [600000, 900]] },
    armory:   { name: '武器库',   kind: 'func', color: '#8c4c34', desc: '换主武器、升级升星。主武器等级上限 = 6 × 等级，星级上限 = 等级；没盖只能用突击步枪',
      cost: [[2500, 0], [5000, 15], [15000, 40], [180000, 400], [900000, 1400]] },
    hangar:   { name: '机库',     kind: 'func', color: '#4e6070', desc: '造载具、升级。Lv1 装甲车、Lv2 直升机、Lv3 坦克；载具等级上限 = 4 × 等级；没盖不能带载具',
      cost: [[3000, 20], [4000, 30], [10000, 80], [100000, 500], [450000, 1600]] },
    depot:    { name: '补给站',   kind: 'func', color: '#5c7c3c', desc: '制作消耗品。Lv1 出战带 1 个、Lv3 带 2 个；Lv2、Lv4 各解锁一批配方',
      cost: [[1500, 0], [3000, 10], [5000, 20], [35000, 100], [140000, 400]] },
    gen:      { name: '发电机',   kind: 'aux', multi: true, color: '#a68a24', desc: '电力 +4 / 级，自己不耗电。挨着实验室：研究金币花费 -2% / 级',
      cost: [[2000, 0], [3000, 10], [8000, 30], [85000, 250], [400000, 900]] },
    store:    { name: '仓库',     kind: 'aux', multi: true, color: '#6c5c48', desc: '前哨离线产出上限 +2 小时 / 级。挨着补给站：制作花费 -4% / 级',
      cost: [[1500, 0], [3000, 10], [5000, 20], [35000, 100], [140000, 400]] },
    dorm:     { name: '宿舍',     kind: 'aux', multi: true, color: '#5a6a7c', desc: '人口上限 +2 / 级。挨着发电机：吵，容量 -1',
      cost: [[1500, 0], [3000, 10], [5000, 20], [35000, 100], [140000, 400]] },
  };
  const B_ORDER = ['lab', 'workshop', 'armory', 'hangar', 'depot', 'gen', 'store', 'dorm'];
  // 指挥部：HQ_COST[lv] = 升到 lv 的花费；Lv N 要打过 N - 1 个区域 BOSS
  const HQ_COST = { 2: [6000, 20], 3: [20000, 60], 4: [280000, 600], 5: [1400000, 2000], 6: [5000000, 6000] };
  const GEN_POWER = 4, HQ_POWER0 = 6, HQ_POWER = 2, PLANT_POWER = 8, PLANT_ID = 'p5';
  // 相邻加成：from 给挨着的 to；v = 每级多少（flat：不按等级）；bad = 减益
  const ADJ = [
    { from: 'gen', to: 'lab', v: 0.02, text: (v) => `研究金币 -${Math.round(v * 100)}%` },
    { from: 'store', to: 'depot', v: 0.04, text: (v) => `制作花费 -${Math.round(v * 100)}%` },
    { from: 'gen', to: 'dorm', v: 1, flat: true, bad: true, text: (v) => `容量 -${v}` },
  ];
  const adjV = (a, lv) => a.flat ? a.v : a.v * lv;
  const DISC_MAX = 0.6;   // 同一种折扣叠加的上限
  const VEH_HANGAR = { apc: 1, heli: 2, tank: 3 };

  function newBase() { return { hq: 1, tiles: Array(BASE_COLS * BASE_ROWS).fill(null), prio: [], nextU: 1 }; }
  function baseOf(P) {
    const b = P.base || (P.base = newBase());
    if (!Array.isArray(b.tiles) || b.tiles.length !== BASE_COLS * BASE_ROWS) b.tiles = Array(BASE_COLS * BASE_ROWS).fill(null);
    if (!Array.isArray(b.prio)) b.prio = [];
    if (!b.nextU) b.nextU = 1;
    if (!b.hq) b.hq = 1;
    return b;
  }
  const rowOf = i => Math.floor(i / BASE_COLS), colOf = i => i % BASE_COLS;
  function neighbors(i) {
    const r = rowOf(i), c = colOf(i), out = [];
    if (r > 0) out.push(i - BASE_COLS);
    if (r < BASE_ROWS - 1) out.push(i + BASE_COLS);
    if (c > 0) out.push(i - 1);
    if (c < BASE_COLS - 1) out.push(i + 1);
    return out;
  }
  function openTiles(hq) { return TILE_ORDER.slice(0, 4 + 2 * (hq - 1)); }
  function tileOpen(P, i) { return i !== HQ_TILE && openTiles(baseOf(P).hq).indexOf(i) >= 0; }
  function tileUnlockLv(i) { const k = TILE_ORDER.indexOf(i); return k < 4 ? 1 : 1 + Math.ceil((k - 3) / 2); }
  function bCap(P) { return Math.min(B_MAX, baseOf(P).hq); }
  // 打过几个区域的 BOSS（轮回后也算：武器解锁记着）
  function bossCount(P) {
    let n = 0;
    for (const r of REGIONS) {
      const w = Object.keys(WEAPON_UNLOCK).find(k => WEAPON_UNLOCK[k] === r.id);
      if ((P.nodes[r.bossId] && P.nodes[r.bossId].clears > 0) || (w && P.unlockedWeapons[w])) n++;
    }
    return n;
  }
  function bCost(type, lv) { const c = BUILDINGS[type].cost[lv - 1]; return { coin: c[0], parts: c[1] }; }
  function bSpent(type, lv) { let coin = 0, parts = 0; for (let l = 1; l <= lv; l++) { const c = bCost(type, l); coin += c.coin; parts += c.parts; } return { coin, parts }; }
  function bUseOf(t) { if (!t) return 0; const d = BUILDINGS[t.b]; return t.b === 'gen' ? 0 : (d.kind === 'func' ? 2 : 1) * t.lv; }
  function powerSupply(P) {
    const B = baseOf(P);
    let s = HQ_POWER0 + HQ_POWER * B.hq;
    for (const t of B.tiles) if (t && t.b === 'gen') s += GEN_POWER * t.lv + Math.round(postAt(P, t.u, {}));   // 发电机不耗电、不会停工
    if (liberated(P, PLANT_ID)) s += PLANT_POWER;
    return s;
  }
  function powerUse(P) { let u = 0; for (const t of baseOf(P).tiles) u += bUseOf(t); return u; }
  // 停工：耗电超过供电时，按优先级从后往前停，直到够用
  function stoppedSet(P) {
    const B = baseOf(P), out = {};
    let over = powerUse(P) - powerSupply(P);
    if (over <= 0) return out;
    const live = B.tiles.filter(t => t && bUseOf(t) > 0);
    const order = live.slice().sort((a, b) => {
      const ia = B.prio.indexOf(a.u), ib = B.prio.indexOf(b.u);
      return (ia < 0 ? 1e9 : ia) - (ib < 0 ? 1e9 : ib);
    });
    for (let k = order.length - 1; k >= 0 && over > 0; k--) { out[order[k].u] = true; over -= bUseOf(order[k]); }
    return out;
  }
  function isOn(P, t, st) { return !!t && !(st || stoppedSet(P))[t.u]; }
  function findB(P, type) { const B = baseOf(P); const i = B.tiles.findIndex(t => t && t.b === type); return i < 0 ? null : { i, t: B.tiles[i] }; }
  // 单座建筑的等级（没盖 = 0）
  function bLv(P, type) { const f = findB(P, type); return f ? f.t.lv : 0; }
  function bOn(P, type) { const f = findB(P, type); return !!f && isOn(P, f.t); }
  function bCount(P, type) { return baseOf(P).tiles.filter(t => t && t.b === type).length; }
  // 给 type 的相邻加成合计（给出加成的建筑停工就不算）
  function adjBonus(P, type, i, st) {
    const B = baseOf(P);
    st = st || stoppedSet(P);
    let v = 0;
    for (const a of ADJ) {
      if (a.to !== type || a.bad) continue;
      for (const n of neighbors(i)) { const t = B.tiles[n]; if (t && t.b === a.from && !st[t.u]) v += adjV(a, t.lv); }
    }
    return v;
  }
  function traitOf(i) { return TILE_TRAIT[i] || ''; }
  // 研究金币折扣：发电机相邻 + 地下室
  function labDisc(P) {
    const f = findB(P, 'lab');
    if (!f) return 0;
    const st = stoppedSet(P);
    if (st[f.t.u]) return 0;
    return Math.min(DISC_MAX, adjBonus(P, 'lab', f.i, st) + (traitOf(f.i) === 'cellar' ? CELLAR_LAB : 0));
  }
  function craftDisc(P) {
    const f = findB(P, 'depot');
    if (!f) return 0;
    const st = stoppedSet(P);
    return st[f.t.u] ? 0 : Math.min(DISC_MAX, adjBonus(P, 'depot', f.i, st));
  }
  function defMul(P) { const f = findB(P, 'workshop'); return f && traitOf(f.i) === 'wall' && isOn(P, f.t) ? 1 + WALL_DEF : 1; }
  function collectCap(P) {
    const B = baseOf(P), st = stoppedSet(P);
    let h = COLLECT_CAP_H;
    B.tiles.forEach((t, i) => { if (t && t.b === 'store' && !st[t.u]) h += 2 * t.lv + (traitOf(i) === 'cellar' ? CELLAR_STORE : 0) + Math.round(postAt(P, t.u, st) * 10) / 10; });
    return h;
  }
  // 放在 i 这块地（等级 lv）会得到 / 失去的加成：[{ good, text }]
  function tileEffects(P, i, type, lv, ignore) {
    const B = baseOf(P), out = [], tr = traitOf(i);
    lv = lv || 1;
    if (tr && TRAITS[tr].fx[type]) out.push({ good: true, text: TRAITS[tr].name + '：' + TRAITS[tr].fx[type] });
    for (const a of ADJ) {
      for (const n of neighbors(i)) {
        if (n === ignore) continue;
        const t = B.tiles[n];
        if (!t) continue;
        if (a.from === type && t.b === a.to) out.push({ good: !a.bad, text: `挨着${BUILDINGS[a.to].name}：它的${a.text(adjV(a, lv))}` });
        if (a.to === type && t.b === a.from) out.push({ good: !a.bad, text: `挨着${BUILDINGS[a.from].name}${a.flat ? '' : ' Lv' + t.lv}：${a.text(adjV(a, t.lv))}` });
      }
    }
    return out;
  }
  // 两块相邻地块之间的加成标记：[{ a, b, good, on }]
  function adjMarks(P) {
    const B = baseOf(P), st = stoppedSet(P), out = [];
    for (let i = 0; i < B.tiles.length; i++) {
      for (const n of neighbors(i)) {
        if (n < i) continue;
        const x = B.tiles[i], y = B.tiles[n];
        if (!x || !y) continue;
        for (const a of ADJ) {
          const g = (x.b === a.from && y.b === a.to) ? x : (y.b === a.from && x.b === a.to) ? y : null;
          if (g) out.push({ a: i, b: n, good: !a.bad, on: !st[g.u] && !st[(g === x ? y : x).u] });
        }
      }
    }
    return out;
  }
  // 能不能在空地 i 盖 type：返回 '' 或原因
  function buildBlock(P, i, type) {
    const B = baseOf(P), d = BUILDINGS[type];
    if (!d) return '没有这种建筑';
    if (!tileOpen(P, i)) return '地块没开放';
    if (B.tiles[i]) return '这块地已经有建筑';
    if (!d.multi && findB(P, type)) return '已经有一座了';
    // 发电机自己不耗电：电力不够时也能盖
    if (type !== 'gen' && powerUse(P) + bUseOf({ b: type, lv: 1 }) > powerSupply(P)) return '电力不够';
    const c = bCost(type, 1);
    if (P.coins < c.coin || P.parts < c.parts) return '资源不够';
    return '';
  }
  function build(P, i, type) {
    if (buildBlock(P, i, type)) return false;
    const B = baseOf(P), c = bCost(type, 1);
    P.coins -= c.coin; P.parts -= c.parts;
    const u = B.nextU++;
    B.tiles[i] = { b: type, lv: 1, u };
    B.prio.push(u);
    return true;
  }
  function upBlock(P, i) {
    const B = baseOf(P), t = B.tiles[i];
    if (!t) return '没有建筑';
    if (t.lv >= B_MAX) return '已满级';
    if (t.lv >= bCap(P)) return `指挥部 Lv${B.hq} 时最高 Lv${bCap(P)}`;
    if (!isOn(P, t)) return '停工中';
    if (t.b !== 'gen' && powerUse(P) - bUseOf(t) + bUseOf({ b: t.b, lv: t.lv + 1 }) > powerSupply(P)) return '电力不够';
    const c = bCost(t.b, t.lv + 1);
    if (P.coins < c.coin || P.parts < c.parts) return '资源不够';
    return '';
  }
  function bUpgrade(P, i) {
    if (upBlock(P, i)) return false;
    const t = baseOf(P).tiles[i], c = bCost(t.b, t.lv + 1);
    P.coins -= c.coin; P.parts -= c.parts; t.lv++;
    return true;
  }
  // 拆除：全额返还；拆发电机后电力不够的不让拆
  function demolishBlock(P, i) {
    const B = baseOf(P), t = B.tiles[i];
    if (!t) return '没有建筑';
    if (t.b === 'gen' && powerUse(P) > powerSupply(P) - GEN_POWER * t.lv) return '拆了电力不够';
    return '';
  }
  function demolish(P, i) {
    if (demolishBlock(P, i)) return null;
    const B = baseOf(P), t = B.tiles[i], r = bSpent(t.b, t.lv);
    P.coins += r.coin; P.parts += r.parts;
    B.tiles[i] = null;
    B.prio = B.prio.filter(u => u !== t.u);
    return r;
  }
  // 搬迁 = 和另一块开放的地交换（空地也行），免费
  function moveB(P, i, j) {
    const B = baseOf(P);
    if (i === j || !B.tiles[i] || !tileOpen(P, j)) return false;
    const t = B.tiles[i]; B.tiles[i] = B.tiles[j]; B.tiles[j] = t;
    return true;
  }
  // 停工顺序往前挪一位
  function prioUp(P, u) {
    const B = baseOf(P), k = B.prio.indexOf(u);
    if (k <= 0) return false;
    B.prio[k] = B.prio[k - 1]; B.prio[k - 1] = u;
    return true;
  }
  function hqBlock(P) {
    const B = baseOf(P), next = B.hq + 1;
    if (B.hq >= HQ_MAX) return '已满级';
    if (bossCount(P) < next - 1) return `要打过 ${next - 1} 个区域 BOSS`;
    const c = HQ_COST[next];
    if (P.coins < c[0] || P.parts < c[1]) return '资源不够';
    return '';
  }
  function hqUp(P) {
    if (hqBlock(P)) return false;
    const B = baseOf(P), c = HQ_COST[B.hq + 1];
    P.coins -= c[0]; P.parts -= c[1]; B.hq++;
    return true;
  }
  // ----- 功能建筑卡住的上限 -----
  function capOf(max, lv) { return Math.min(max, Math.ceil(max * lv / B_MAX)); }
  // 研究 / 城防：返回这一项现在能升到几级
  function upCap(P, def, table) {
    const l = bLv(P, table === 'research' ? 'lab' : 'workshop');
    if (!l || (def.labLv && l < def.labLv)) return 0;
    return capOf(def.max, l);
  }
  // 升级卡在哪：'' = 能升（不看钱）
  function upGate(P, def, table) {
    const lv = P[table][def.id] || 0, bt = table === 'research' ? 'lab' : 'workshop', name = BUILDINGS[bt].name, l = bLv(P, bt);
    if (lv >= def.max) return '';
    if (!l) return `先盖${name}`;
    if (def.labLv && l < def.labLv) return `${name}要 Lv${def.labLv}`;
    if (lv >= capOf(def.max, l)) return `${name} Lv${l} 最高 ${capOf(def.max, l)} 级`;
    if (!bOn(P, bt)) return `${name}停工中`;
    return '';
  }
  function upCost(P, def, table, lv) {
    const c = costOf(def, lv);
    if (table === 'research') {
      const d = labDisc(P); if (d) c.coin = Math.ceil(c.coin * (1 - d) / 10) * 10;
      const k = Math.min(DISC_MAX, postSum(P, 'lab')); if (k && c.chip) c.chip = Math.max(1, Math.ceil(c.chip * (1 - k)));
    } else {
      const k = Math.min(DISC_MAX, postSum(P, 'workshop')); if (k) c.coin = Math.ceil(c.coin * (1 - k) / 10) * 10;
    }
    return c;
  }
  function weaponCaps(P) { const l = bLv(P, 'armory'); return { lv: capOf(WEAPON_LV_MAX, l), star: capOf(WEAPON_STAR_MAX, l) }; }
  function curWeapon(P) { const w = P.weapon || 'rifle'; return bLv(P, 'armory') && weaponUnlocked(P, w) ? w : 'rifle'; }
  function vehAllowed(P, id) { return bLv(P, 'hangar') >= (VEH_HANGAR[id] || 9); }
  function vehLvCap(P) { return capOf(VEH_LV_MAX, bLv(P, 'hangar')); }
  function supplySlots(P) { const l = bLv(P, 'depot'); return l >= 3 ? 2 : l >= 1 ? 1 : 0; }
  function supplyOpen(P, d) { return bLv(P, 'depot') >= (d.depot || 1); }
  function craftCost(P, d) { const k = 1 - craftDisc(P); return { parts: Math.ceil(d.parts * k), coin: Math.ceil(d.coin * k / 10) * 10 }; }

  // ---------- 幸存者 ----------
  // 攻城第一次收复据点救回来；有职业、品质、特长，派到基地建筑的岗位上。没有等级，不会死
  // 存档：P.people = { list 名单, wait 待安置, next 编号, pity 保底计数, init 老存档补发过 }
  // 人：{ id, n 名字, job, rar 品质 0~4, tal 特长, sex 0 男 1 女, post 岗位 '建筑编号:第几个' 或 '' }
  const JOBS = {
    res: { name: '研究员', posts: ['lab'],             color: '#5aa0d8' },
    eng: { name: '工程师', posts: ['workshop', 'gen'], color: '#d8a83a' },
    arm: { name: '军械师', posts: ['armory'],          color: '#d0663c' },
    mec: { name: '机师',   posts: ['hangar'],          color: '#7c98b0' },
    med: { name: '医生',   posts: [],                  color: '#e8e8e0', later: '医疗站（阶段 12 开放）；随队派遣全队受伤率减半' },
    sol: { name: '士兵',   posts: [],                  color: '#7aa050', later: '据点驻守、训练场、瞭望塔（阶段 12 开放）' },
    sca: { name: '拾荒者', posts: ['depot', 'store'],  color: '#a08060' },
  };
  const JOB_ORDER = ['res', 'eng', 'arm', 'mec', 'med', 'sol', 'sca'];
  const P_RAR_MUL = [1, 1.3, 1.7, 2.2, 3];
  const P_RAR_P = [0.5, 0.3, 0.14, 0.05, 0.01];
  const P_PITY = 10;          // 每 10 人保底 1 个紫以上
  const WAIT_MAX = 5;
  const OFF_JOB = 0.4;        // 不对口按 40% 算
  const TALENTS = {
    focus: { name: '专精',   text: '对口岗位效果 +30%' },
    versa: { name: '多面手', text: '不对口的岗位按 70% 算（平时 40%）' },
    dili:  { name: '勤快',   text: '岗位效果 +15%' },
    vet:   { name: '老兵',   text: '在岗时，出战全部伤害 +1%' },
  };
  const TAL_N = [0, 0, 1, 1, 2];
  const VET_DMG = 0.01;
  // 岗位效果（白色、对口时）：v × 品质倍率 × 对口系数
  const pctT = v => (Math.round(v * 1000) / 10) + '%';
  const POSTS = {
    lab:      { v: 0.05, text: v => `研究芯片花费 -${pctT(v)}` },
    workshop: { v: 0.05, text: v => `城防金币花费 -${pctT(v)}` },
    armory:   { v: 0.02, text: v => `主武器伤害 +${pctT(v)}` },
    hangar:   { v: 0.03, text: v => `载具冷却 -${pctT(v)}` },
    depot:    { v: 0.03, text: v => `每局金币 +${pctT(v)}` },
    gen:      { v: 1,    text: v => `这座发电机电力 +${Math.round(v)}（取整）` },
    store:    { v: 1,    text: v => `这座仓库上限 +${Math.round(v * 10) / 10} 小时` },
  };
  const DISMISS = [100, 250, 600, 1500, 4000];
  const SURNAME = '王李张刘陈杨黄赵周吴徐孙马朱胡郭何林罗高郑梁谢宋唐许韩冯邓曹彭曾萧田董潘袁蔡蒋余于杜叶程魏苏吕丁任沈姚卢钟姜崔谭陆范汪廖石金韦贾夏付方邹熊白孟秦邱侯江尹薛闫段雷龙黎史陶贺毛郝顾龚邵万覃武钱戴严欧莫孔向常汤康易乔赖文';
  const GIVEN = [
    ['建国', '志强', '海涛', '大鹏', '国栋', '振华', '铁柱', '小军', '浩然', '子轩', '宇航', '明远', '立新', '永刚', '卫东', '晓峰', '俊杰', '天佑', '少华', '春生'],
    ['秀英', '丽娟', '海燕', '小雪', '晓雯', '佳怡', '婉清', '春梅', '静怡', '雨桐', '红霞', '思琪', '丹丹', '玉兰', '慧敏', '若曦', '梦瑶', '晓燕', '桂芳', '欣然'],
  ];

  function peopleOf(P) {
    const d = P.people || (P.people = { list: [], wait: [], next: 1, pity: 0, init: false });
    if (!Array.isArray(d.list)) d.list = [];
    if (!Array.isArray(d.wait)) d.wait = [];
    if (!d.next) d.next = 1;
    if (!d.pity) d.pity = 0;
    return d;
  }
  // 人口上限 = 4 + 宿舍（2 / 级，水源 +1，每挨着一台发电机 -1；停工的宿舍不算）
  const POP_BASE = 4;
  function dormCap(P, i, t, st) {
    if (!t || t.b !== 'dorm' || (st || stoppedSet(P))[t.u]) return 0;
    const B = baseOf(P);
    let c = 2 * t.lv + (traitOf(i) === 'water' ? 1 : 0);
    for (const n of neighbors(i)) if (B.tiles[n] && B.tiles[n].b === 'gen') c -= 1;
    return Math.max(0, c);
  }
  function popCap(P) {
    const B = baseOf(P), st = stoppedSet(P);
    let c = POP_BASE;
    B.tiles.forEach((t, i) => { c += dormCap(P, i, t, st); });
    return c;
  }
  // 一座建筑有几个岗位：功能建筑 Lv5 两个，其余一个；宿舍没有
  function postCount(t) { return !t || !POSTS[t.b] ? 0 : BUILDINGS[t.b].kind === 'func' && t.lv >= B_MAX ? 2 : 1; }
  function postSlots(P) {
    const B = baseOf(P), out = [];
    B.tiles.forEach((t, i) => { for (let k = 0; k < postCount(t); k++) out.push({ key: t.u + ':' + k, u: t.u, i, b: t.b, k }); });
    return out;
  }
  function jobFits(job, b) { return JOBS[job].posts.indexOf(b) >= 0; }
  // 这个人在 b 岗位上的系数（品质倍率 × 对口 × 特长）
  function postMul(p, b) {
    if (!POSTS[b]) return 0;
    const fit = jobFits(p.job, b), tal = p.tal || [];
    let f = fit ? 1 : (tal.indexOf('versa') >= 0 ? 0.7 : OFF_JOB);
    if (fit && tal.indexOf('focus') >= 0) f *= 1.3;
    if (tal.indexOf('dili') >= 0) f *= 1.15;
    return f * P_RAR_MUL[p.rar];
  }
  function postVal(p, b) { return POSTS[b] ? POSTS[b].v * postMul(p, b) : 0; }
  // 岗位上的人要对得上还在的建筑：建筑拆了、岗位没了，人就回到空闲
  function postFix(P) {
    const keys = {};
    for (const s of postSlots(P)) keys[s.key] = s;
    const used = {};
    for (const p of peopleOf(P).list) {
      if (p.post && (!keys[p.post] || used[p.post])) p.post = '';
      if (p.post) used[p.post] = true;
    }
    for (const p of peopleOf(P).wait) p.post = '';
    const D = peopleOf(P);
    if (D.over) D.over = Math.min(D.over, D.wait.length);   // 补发多出来的待安置：只减不加
    return keys;
  }
  // 待安置上限：平时 5；老存档补发那一次多出来的人不算超（遣散、住进去以后上限跟着降回 5）
  function waitMax(P) { return Math.max(WAIT_MAX, peopleOf(P).over || 0); }
  function personAt(P, key) { return peopleOf(P).list.find(p => p.post === key) || null; }
  // 编号为 u 的建筑上岗位效果合计（停工不算）
  function postAt(P, u, st) {
    const B = baseOf(P), t = B.tiles.find(x => x && x.u === u);
    if (!t || !P.people || (st || stoppedSet(P))[u]) return 0;
    let v = 0;
    for (const p of P.people.list) if (p.post && +p.post.split(':')[0] === u) v += postVal(p, t.b);
    return v;
  }
  function postSum(P, type) {
    if (!P.people || !P.people.list.length) return 0;
    const f = findB(P, type);
    return f ? postAt(P, f.t.u) : 0;
  }
  function vetCount(P) {
    if (!P.people) return 0;
    const st = stoppedSet(P), keys = {};
    for (const s of postSlots(P)) keys[s.key] = s;
    return P.people.list.filter(p => p.post && keys[p.post] && !st[keys[p.post].u] && (p.tal || []).indexOf('vet') >= 0).length;
  }
  function assign(P, pid, key) {
    const D = peopleOf(P), p = D.list.find(x => x.id === pid), keys = postFix(P);
    if (!p || (key && !keys[key])) return false;
    if (key) { const o = personAt(P, key); if (o && o !== p) o.post = ''; }
    p.post = key || '';
    return true;
  }
  // 一键安排：所有人重新排，按（岗位权重 × 系数）从大到小配对
  const POST_W = { lab: 1.2, armory: 1.2, workshop: 1, gen: 1.1, depot: 0.9, hangar: 0.8, store: 0.5 };
  function autoAssign(P) {
    const D = peopleOf(P), slots = postSlots(P), st = stoppedSet(P);
    const pairs = [];
    for (const p of D.list) for (const s of slots) pairs.push({ p, s, v: (POST_W[s.b] || 1) * postMul(p, s.b) * (st[s.u] ? 0.01 : 1) + (p.tal && p.tal.indexOf('vet') >= 0 ? 0.05 : 0) });
    pairs.sort((a, b) => b.v - a.v);
    const usedP = {}, usedS = {};
    for (const p of D.list) p.post = '';
    for (const x of pairs) {
      if (usedP[x.p.id] || usedS[x.s.key]) continue;
      usedP[x.p.id] = usedS[x.s.key] = true;
      x.p.post = x.s.key;
    }
    return true;
  }
  function rollPersonRar(P, rand, min) {
    const D = peopleOf(P);
    let r = rand(), rar = 0;
    for (let k = 0; k < P_RAR_P.length; k++) { if (r < P_RAR_P[k]) { rar = k; break; } r -= P_RAR_P[k]; rar = k; }
    rar = Math.max(rar, min || 0);
    D.pity++;
    if (D.pity >= P_PITY && rar < 3) rar = 3;
    if (rar >= 3) D.pity = 0;
    return rar;
  }
  function makePerson(P, rand, min) {
    const D = peopleOf(P), rar = rollPersonRar(P, rand, min), sex = rand() < 0.5 ? 0 : 1;
    const job = JOB_ORDER[(rand() * JOB_ORDER.length) | 0];
    const pool = Object.keys(TALENTS), tal = [];
    for (let k = 0; k < TAL_N[rar]; k++) tal.push(pool.splice((rand() * pool.length) | 0, 1)[0]);
    const n = SURNAME[(rand() * SURNAME.length) | 0] + GIVEN[sex][(rand() * GIVEN[sex].length) | 0];
    return { id: D.next++, n, job, rar, tal, sex, post: '' };
  }
  // 新来的人：名单有空位进名单，否则进待安置（满了也先放着，界面上当场处理）
  function addPerson(P, p) {
    const D = peopleOf(P);
    if (D.list.length < popCap(P)) { D.list.push(p); p.where = 'list'; }
    else { D.wait.push(p); p.where = 'wait'; }
    return p;
  }
  // 名单有空位：待安置的人自动住进去
  function admit(P) {
    const D = peopleOf(P), cap = popCap(P);
    let n = 0;
    while (D.wait.length && D.list.length < cap) { const p = D.wait.shift(); delete p.where; p.post = ''; D.list.push(p); n++; }
    return n;
  }
  function dismissValue(P, p) { return Math.round(DISMISS[p.rar] * REGION_MUL[topRegionIdx(P)]); }
  function dismiss(P, pid) {
    const D = peopleOf(P);
    for (const arr of [D.wait, D.list]) {
      const k = arr.findIndex(p => p.id === pid);
      if (k < 0) continue;
      const p = arr.splice(k, 1)[0], c = dismissValue(P, p);
      P.coins += c;
      return c;
    }
    return 0;
  }
  // 替换：遣散名单里的 outId，让待安置的 inId 住进来（接手他的岗位）
  function replacePerson(P, inId, outId) {
    const D = peopleOf(P), ki = D.wait.findIndex(p => p.id === inId), ko = D.list.findIndex(p => p.id === outId);
    if (ki < 0 || ko < 0) return 0;
    const pin = D.wait.splice(ki, 1)[0], post = D.list[ko].post;
    const c = dismiss(P, outId);
    delete pin.where; pin.post = post; D.list.push(pin);
    return c;
  }
  // 第一次收复据点救回来的人：普通 1 人；特殊据点 1 人至少蓝；BOSS 据点 2 人，1 人至少紫
  function rescueFor(n) { return n.boss ? [3, 0] : n.buff ? [2] : [0]; }
  function rescue(P, n, rand) { return rescueFor(n).map(min => addPerson(P, makePerson(P, rand, min))); }
  const SIEGE_RESCUE = 0.2;
  // 老存档：幸存者上线时按已收复过的据点补发（待安置这一次不设上限）
  function peopleGrant(P, rand) {
    const D = peopleOf(P);
    if (D.init) return 0;
    D.init = true;
    rand = rand || Math.random;
    let k = 0;
    for (const id in NODES) if (P.nodes[id] && P.nodes[id].clears > 0) { rescue(P, NODES[id], rand); k += rescueFor(NODES[id]).length; }
    for (const p of D.list.concat(D.wait)) delete p.where;
    D.over = D.wait.length;
    if (k) { autoAssign(P); P.notice = (P.notice ? P.notice + ',' : '') + 'p11'; P.grant = k; }
    return k;
  }

  // ---------- 每日任务 ----------
  const TASKS = [
    { id: 'runs',   t: '打 {n} 局',             ns: [3, 4, 5],     key: 'runs' },
    { id: 'quiz',   t: '答对 {n} 张工单',       ns: [2, 3],        key: 'quiz', need: P => !!(P.quiz && P.quiz.on) },
    { id: 'wins',   t: '赢 {n} 局',             ns: [2, 3],        key: 'wins' },
    { id: 'kills',  t: '击杀 {n} 只僵尸',       ns: [2500, 4000],  key: 'kills' },
    { id: 'shield', t: '击杀 {n} 只持盾僵尸',   ns: [200, 350],    key: 'kill:shield' },
    { id: 'flyer',  t: '击杀 {n} 只飞行尸',     ns: [150, 250],    key: 'kill:flyer' },
    { id: 'elite',  t: '击杀 {n} 只精英',       ns: [3, 5],        key: 'elite' },
    { id: 'gold',   t: '拿到 {n} 张金卡',       ns: [1, 2],        key: 'gold' },
    { id: 'stars3', t: '拿一次三星',            ns: [1],           key: 'stars3' },
    { id: 'sweep',  t: '扫荡 {n} 次',           ns: [2, 3],        key: 'sweep', need: P => Object.values(P.nodes).some(r => r.stars >= 3) },
    { id: 'box',    t: '开 {n} 次补给箱',       ns: [1, 2],        key: 'box' },
    { id: 'win_gun',  t: '用枪械流赢 1 局',     ns: [1],           key: 'win:gun' },
    { id: 'win_boom', t: '用爆炸流赢 1 局',     ns: [1],           key: 'win:boom' },
    { id: 'win_elem', t: '用电冰流赢 1 局',     ns: [1],           key: 'win:elem' },
  ];

  // ---------- 存档 ----------
  function newProfile() {
    return {
      v: 4, coins: 0, chips: 0, parts: 0, fuel: 0, tickets: 0,
      base: newBase(),      // 基地：指挥部等级、地块 → { b 建筑, lv 等级, u 编号 }、停工优先级（编号，靠前的先供电）
      research: {}, defense: {}, bag: [], equip: {}, nodes: {}, stats: { runs: 0, wins: 0, kills: 0 }, nextId: 1,
      supplies: {}, box: { opened: 0, pity10: 0, pity40: 0, freeDate: '' },
      daily: { date: '', tasks: [], bonus: false, streak: 0, lastFull: '' },
      lastCollect: 0, sieges: [], siegeNext: 0,
      arsenal: { rifle: { lv: 0, star: 0, bp: 0 } }, weapon: 'rifle', unlockedWeapons: {},
      garage: {}, vehicle: '',
      abyss: { best: 0, week: '', weekBest: 0, claimed: 0 },
      codex: { kills: {}, evos: {} }, ach: {}, cycle: 1,
      cps: {},              // 攻城检查点：据点 id → { sec, snap }
      abyssUnlocked: false, notice: '',
      people: { list: [], wait: [], next: 1, pity: 0, init: false },   // 幸存者（见「幸存者」一节）
    };
  }
  function migrate(P) {
    const d = newProfile();
    for (const k in d) if (P[k] === undefined) P[k] = k === 'v' ? 2 : d[k];
    if (P.v < 3) toV3(P);
    if (P.v < 4) toV4(P);
    baseOf(P);
    peopleGrant(P);
    postFix(P);
    return P;
  }
  // 按旧存档的等级算：要把实验室、城防工坊、武器库、机库盖回对应档位（不超过指挥部上限），再加够用的发电机，一共花多少
  function rebuildCost(P, hq) {
    const cap = Math.min(B_MAX, hq), tier = (lv, max) => Math.ceil(B_MAX * lv / max);
    const need = {
      lab: Math.max(0, ...RESEARCH.map(d => Math.max(tier(P.research[d.id] || 0, d.max), (P.research[d.id] && d.labLv) || 0))),
      workshop: Math.max(0, ...DEFENSE.map(d => tier(P.defense[d.id] || 0, d.max))),
    };
    const w = P.weapon && P.arsenal[P.weapon];
    need.armory = w ? Math.max(P.weapon !== 'rifle' ? 1 : 0, tier(w.lv, WEAPON_LV_MAX), w.star) : 0;
    const v = P.vehicle && P.garage[P.vehicle];
    need.hangar = v ? Math.max(VEH_HANGAR[P.vehicle] || 1, tier(v.lv, VEH_LV_MAX)) : 0;
    let coin = 0, parts = 0, use = 0;
    for (const b in need) {
      const lv = Math.min(cap, need[b]);
      if (!lv) continue;
      const c = bSpent(b, lv); coin += c.coin; parts += c.parts; use += 2 * lv;
    }
    for (let sup = HQ_POWER0 + HQ_POWER * hq; sup < use; sup += GEN_POWER * cap) { const c = bSpent('gen', cap); coin += c.coin; parts += c.parts; }
    return { coin, parts };
  }
  // v3 → v4（基地地块上线）：研究、城防清零，花掉的芯片和金币全额返还；指挥部等级 = 1 + 打过的区域 BOSS 数，地块空着
  // 返还的金币不够把建筑盖回原来等级对应的档位：差多少补多少；建筑要的零件全补
  // 主武器、载具、装备、图鉴、消耗品、任务、据点、检查点、深渊记录都留着
  function toV4(P) {
    const ref = { coin: 0, chip: 0 };
    for (const [defs, table] of [[RESEARCH, 'research'], [DEFENSE, 'defense']]) {
      for (const d of defs) for (let l = 0; l < (P[table][d.id] || 0); l++) { const c = costOf(d, l); ref.coin += c.coin; ref.chip += c.chip; }
    }
    const hq = Math.min(HQ_MAX, 1 + bossCount(P)), rb = rebuildCost(P, hq);
    ref.addCoin = Math.max(0, rb.coin - ref.coin); ref.addParts = rb.parts;
    P.coins += ref.coin + ref.addCoin; P.chips += ref.chip; P.parts += ref.addParts;
    P.research = {}; P.defense = {};
    P.base = newBase();
    P.base.hq = hq;
    if ((P.stats && P.stats.runs > 0) || ref.coin || ref.chip) { P.notice = (P.notice ? P.notice + ',' : '') + 'v4'; P.refund = ref; }
    P.v = 4;
  }
  // v2 → v3（攻城模式上线）：地图重置，据点要用攻城重新收复；基地全部保留
  // 重置前把前哨攒的产出收掉；解锁过的武器、深渊不收回
  function toV3(P, now) {
    collect(P, now || Date.now());
    for (const w of Object.keys(DATA.WEAPONS)) if (weaponUnlocked(P, w)) P.unlockedWeapons[w] = true;
    if (abyssOpen(P)) P.abyssUnlocked = true;
    if (Object.keys(P.nodes).length) P.notice = 'v3';
    P.nodes = {}; P.sieges = []; P.siegeNext = 0; P.lastCollect = 0; P.cps = {};
    P.v = 3;
  }
  function load(storage) {
    let P = null;
    try { P = JSON.parse(storage.getItem(PROFILE_KEY)); } catch (e) { P = null; }
    // 旧版存档：迁移后存到新 key，旧 key 留着不动；没打完的那一局作废
    for (const k of OLD_KEYS) {
      if (P) break;
      try { P = JSON.parse(storage.getItem(k)); } catch (e) { P = null; }
      if (P) { try { storage.removeItem(RUN_KEY); } catch (e) { /* ignore */ } }
    }
    if (!P) {
      P = newProfile();
      // 阶段 1~2 攒下的金币带过来
      try { const old = JSON.parse(storage.getItem('zd_meta_v1')); if (old && old.coins) P.coins = Math.floor(old.coins); } catch (e) { /* 没有旧存档 */ }
    }
    const old = !(P.v >= 4);
    migrate(P);
    if (old) save(storage, P);   // 迁移完马上存到新 key，下次不再迁
    return P;
  }
  function save(storage, P) { try { storage.setItem(PROFILE_KEY, JSON.stringify(P)); } catch (e) { /* 存储满或被禁用 */ } }
  function exportText(P) { return 'ZD2:' + btoa(unescape(encodeURIComponent(JSON.stringify(P)))); }
  function importText(txt) {
    txt = (txt || '').trim();
    if (txt.indexOf('ZD2:') !== 0) throw new Error('不是尸潮防线的存档');
    const P = JSON.parse(decodeURIComponent(escape(atob(txt.slice(4)))));
    if (!P || [2, 3, 4].indexOf(P.v) < 0) throw new Error('存档版本不对');
    return migrate(P);
  }

  // ---------- 加成汇总 ----------
  function itemById(P, id) { return P.bag.find(it => it.id === id); }
  function equipped(P) { return SLOTS.map(s => itemById(P, P.equip[s.k])).filter(Boolean); }

  function bonus(P) {
    const B = DATA.defaultBonus();
    for (const id in NODES) {
      const n = NODES[id];
      if (!n.buff || !liberated(P, id)) continue;
      const f = n.buff;
      if (f.k === 'wall') B.wall *= 1 + f.v;
      else if (f.k === 'firstGreen') B.firstGreen = true;
      else if (f.k === 'planes') B.planes += f.v;
      else if (f.k === 'vehicle') B.vehMul *= 1 + f.v;
      else if (f.k === 'gun') B.gunMul *= 1 + f.v;
      else if (f.k.indexOf('el_') === 0) { mulEl(B, f.k.slice(3), f.v); if (f.k === 'el_fire') mulEl(B, 'burn', f.v); }
    }
    // 主武器等级星级、载具等级、图鉴
    B.gunMul *= weaponMul(P, curWeapon(P));
    const veh = useVehicle(P);
    if (veh) { B.vehOn = true; B.vehMul *= 1 + 0.08 * P.garage[veh].lv; }
    for (const t in P.codex.kills) { const v = codexVs(P.codex.kills[t]); if (v) B.vs[t] = (B.vs[t] || 1) * (1 + v); }
    if (P.cycle > 1) { B.dmg *= 1 + CYCLE_DMG * (P.cycle - 1); B.wall *= 1 + CYCLE_WALL * (P.cycle - 1); }
    for (const r of RESEARCH) { const l = P.research[r.id] || 0; if (l) r.b(B, l); }
    // 幸存者岗位：武器库主武器伤害、机库载具冷却、补给站每局金币；老兵在岗全部伤害 +1%
    if (P.people && P.people.list.length) {
      B.gunMul *= 1 + postSum(P, 'armory');
      B.vehCd = 1 - Math.min(DISC_MAX, postSum(P, 'hangar'));
      B.coin *= 1 + postSum(P, 'depot');
      const nv = vetCount(P); if (nv) B.dmg *= 1 + VET_DMG * nv;
    }
    // 攻城：出战的载具带队，每级车队血量 +2%
    B.convoy = veh ? 1 + VEH_CONVOY * P.garage[veh].lv : 1;
    // 城防工坊靠墙：城墙加固、装甲板、自动修复效果 +10%
    const dm = defMul(P);
    for (const d of DEFENSE) { const l = P.defense[d.id] || 0; if (l) d.b(B, d.id === 'd_turret' || d.id === 'd_mine' ? l : l * dm); }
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
      * (1 + 0.03 * B.skillEff.length) * (1 + vs * 0.06)
      * (1 + 0.35 * (B.gunMul - 1)) * (B.vehOn ? 1 + 0.14 * B.vehMul / (B.vehCd || 1) : 1);
    const w = Math.pow(B.wall / B.armor, 0.5) * Math.pow(1 + B.regen * 200, 0.2);
    return Math.round(1000 * d * w);
  }

  // 攻城战力：车队血量多算出战载具的加成
  function attackPower(B) { return power(DATA.attackBonus(B)); }
  // 据点现在打哪种仗：没收复（没打下来过，或者失守了）= 攻城；已收复 = 守城
  function nodeMode(P, id) { return liberated(P, id) ? 'defense' : 'attack'; }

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
  function regionOpen(P, r) {
    if (r.idx === 0) return true;
    const prev = REGIONS[r.idx - 1];
    return !!(P.nodes[prev.bossId] && P.nodes[prev.bossId].stars > 0);
  }
  function nodeOpen(P, id) {
    const n = NODES[id];
    const r = REGIONS.find(x => x.id === n.region);
    if (!regionOpen(P, r)) return false;
    if (n.tier === 1) return true;
    return n.links.some(l => (P.nodes[l] && P.nodes[l].stars > 0));
  }
  // 收复 = 打过且没失守
  function liberated(P, id) { const r = P.nodes[id]; return !!(r && r.stars > 0 && !r.lost); }
  function topRegionIdx(P) { let k = 0; for (const r of REGIONS) if (regionOpen(P, r)) k = r.idx; return k; }
  const REGION_MUL = [1, 1.8, 3, 4.5, 7];

  // ---------- 前哨产出 ----------
  function linkCount(P, id) { return NODES[id].links.filter(l => liberated(P, l)).length; }
  function nodeRate(P, id, now) {
    const n = NODES[id];
    if (!liberated(P, id)) return 0;
    const r = REGIONS.find(x => x.id === n.region);
    const boost = (P.nodes[id].boostUntil || 0) > now ? 2 : 1;
    return PROD[n.prod].base * r.prodMul * (n.boss ? 2 : 1) * (1 + 0.05 * linkCount(P, id)) * boost * cycleGain(P);
  }
  function pending(P, now) {
    const out = { coin: 0, parts: 0, fuel: 0, chips: 0, hours: 0 };
    if (!P.lastCollect) return out;
    const h = Math.min(collectCap(P), Math.max(0, (now - P.lastCollect) / 3600000));
    out.hours = h;
    for (const id in NODES) out[NODES[id].prod] += nodeRate(P, id, now) * h;
    for (const k of ['coin', 'parts', 'fuel', 'chips']) out[k] = Math.floor(out[k]);
    return out;
  }
  function collect(P, now) {
    const g = pending(P, now);
    P.coins += g.coin; P.parts += g.parts; P.fuel += g.fuel; P.chips += g.chips;
    P.lastCollect = now;
    return g;
  }

  // ---------- 尸潮反扑 ----------
  const H = 3600000;
  function updateSieges(P, now, rand) {
    rand = rand || Math.random;
    const out = { lost: [], started: [] };
    P.sieges = P.sieges.filter(sg => {
      if (sg.end > now) return true;
      if (P.nodes[sg.id]) { P.nodes[sg.id].lost = true; out.lost.push(sg.id); }
      return false;
    });
    const sieged = id => P.sieges.some(sg => sg.id === id);
    const eligible = Object.keys(NODES).filter(id => liberated(P, id) && !NODES[id].boss && !sieged(id));
    if (eligible.length < 3) return out;
    if (!P.siegeNext) { P.siegeNext = now + 6 * H; return out; }
    if (now < P.siegeNext) return out;
    const k = eligible.length >= 6 && rand() < 0.5 ? 2 : 1;
    for (let i = 0; i < k && eligible.length; i++) {
      const id = eligible.splice((rand() * eligible.length) | 0, 1)[0];
      P.sieges.push({ id, end: now + 8 * H });
      out.started.push(id);
    }
    P.siegeNext = now + (14 + rand() * 10) * H;
    return out;
  }
  function siegeOf(P, id) { return P.sieges.find(sg => sg.id === id) || null; }

  // ---------- 扫荡 ----------
  function sweepCost(id) { return NODES[id].boss ? SWEEP_COST.boss : SWEEP_COST.normal; }
  function canSweep(P, id) { const r = P.nodes[id]; return !!(r && r.stars >= 3 && !r.lost && P.fuel >= sweepCost(id)); }
  function sweep(P, id, now, rand) {
    rand = rand || Math.random;
    if (!canSweep(P, id)) return null;
    P.fuel -= sweepCost(id);
    const n = NODES[id], rec = P.nodes[id];
    const R = { coins: Math.floor((rec.bestCoins || 300) * 0.7), chips: n.boss ? 5 : 1, items: [], salvaged: 0 };
    if (rand() < 0.25) addItem(P, makeItem(P, rollRarity(rand, 0, bonus(P).luck + 0.05 * n.tier), rand), R);
    if (rand() < 0.1) { R.bp = { w: giveBlueprints(P, 1, rand), n: 1 }; }
    P.coins += R.coins + R.salvaged; P.chips += R.chips;
    track(P, now, 'sweep', 1);
    return R;
  }
  function addItem(P, it, R) {
    if (it.rar >= GOLD) P.stats.goldItem = true;
    if (P.bag.length >= BAG_MAX) { R.salvaged += salvageValue(it); return; }
    P.bag.push(it); R.items.push(it);
  }

  // ---------- 补给站 ----------
  // 补给站没盖、停工或配方没解锁：不能做
  function craftBlock(P, d) {
    if (!bLv(P, 'depot')) return '先盖补给站';
    if (!supplyOpen(P, d)) return `补给站要 Lv${d.depot}`;
    if (!bOn(P, 'depot')) return '补给站停工中';
    return '';
  }
  function craft(P, id) {
    const d = SUPPLIES.find(x => x.id === id);
    if (!d || craftBlock(P, d)) return false;
    const c = craftCost(P, d);
    if (P.parts < c.parts || P.coins < c.coin || (P.supplies[id] || 0) >= 99) return false;
    P.parts -= c.parts; P.coins -= c.coin;
    P.supplies[id] = (P.supplies[id] || 0) + 1;
    return true;
  }
  // 出战时消耗选中的补给，把效果加进 B；能带几个看补给站等级
  function useSupplies(P, B, ids) {
    const used = [], n = supplySlots(P);
    for (const id of ids) {
      const d = SUPPLIES.find(x => x.id === id);
      if (used.length >= n) break;
      if (!d || used.indexOf(id) >= 0 || !(P.supplies[id] > 0)) continue;
      P.supplies[id]--; d.b(B); used.push(id);
    }
    return used;
  }

  // ---------- 补给箱 ----------
  function boxFreeToday(P, now) { return P.box.freeDate !== localDate(now); }
  function openBox(P, now, rand, free) {
    rand = rand || Math.random;
    if (free) { if (!boxFreeToday(P, now)) return null; P.box.freeDate = localDate(now); }
    else { if (P.tickets < BOX_COST) return null; P.tickets -= BOX_COST; }
    const bx = P.box, mul = REGION_MUL[topRegionIdx(P)], luck = bonus(P).luck;
    bx.opened++; bx.pity10++; bx.pity40++;
    const R = { kind: '', amount: 0, item: null, salvaged: 0, items: [] };
    let rar = -1;
    if (bx.pity40 >= 40) rar = GOLD;
    else if (bx.pity10 >= 10) rar = rollRarity(rand, 3, luck);
    else {
      const x = rand();
      if (x < 0.4) rar = rollRarity(rand, 0, luck);
      else if (x < 0.58) { R.kind = 'chips'; R.amount = Math.round((5 + rand() * 10) * mul); P.chips += R.amount; }
      else if (x < 0.76) { R.kind = 'parts'; R.amount = Math.round((20 + rand() * 40) * mul); P.parts += R.amount; }
      else if (x < 0.9) { R.kind = 'fuel'; R.amount = Math.round((10 + rand() * 25) * mul); P.fuel += R.amount; }
      else { R.kind = 'bp'; R.amount = 2 + ((rand() * 3) | 0); R.weapon = giveBlueprints(P, R.amount, rand); }
    }
    if (rar >= 0) {
      if (rar >= GOLD) P.stats.goldItem = true;
      if (rar >= 3) bx.pity10 = 0;
      if (rar >= GOLD) bx.pity40 = 0;
      R.kind = 'item';
      const it = makeItem(P, rar, rand);
      addItem(P, it, R);
      R.item = it;
      if (R.salvaged) P.coins += R.salvaged;
    }
    track(P, now, 'box', 1);
    return R;
  }

  // ---------- 每日任务 ----------
  function localDate(now) {
    const d = new Date(now);
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
  function seeded(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
    return () => { h = (Math.imul(h ^ (h >>> 15), 2246822519) + 0x6D2B79F5) | 0; return ((h >>> 0) % 100000) / 100000; };
  }
  function dailyEnsure(P, now) {
    const date = localDate(now);
    if (P.daily.date === date) return P.daily;
    const rnd = seeded('zd' + date);
    const pool = TASKS.filter(t => !t.need || t.need(P));
    const tasks = [];
    let winTask = false;
    while (tasks.length < 3 && pool.length) {
      const t = pool.splice((rnd() * pool.length) | 0, 1)[0];
      if (t.key.indexOf('win:') === 0) { if (winTask) continue; winTask = true; }
      const n = t.ns[(rnd() * t.ns.length) | 0];
      tasks.push({ id: t.id, text: t.t.replace('{n}', n), key: t.key, goal: n, prog: 0, claimed: false });
    }
    P.daily = { date, tasks, bonus: false, streak: P.daily.streak || 0, lastFull: P.daily.lastFull || '' };
    return P.daily;
  }
  function track(P, now, key, n) {
    dailyEnsure(P, now);
    for (const t of P.daily.tasks) if (t.key === key && !t.claimed) t.prog = Math.min(t.goal, t.prog + n);
  }
  function taskReward(P) { const m = REGION_MUL[topRegionIdx(P)]; return { tickets: 2, coins: Math.round(300 * m) }; }
  function claimTask(P, now, i) {
    dailyEnsure(P, now);
    const t = P.daily.tasks[i];
    if (!t || t.claimed || t.prog < t.goal) return null;
    t.claimed = true;
    const r = taskReward(P);
    P.tickets += r.tickets; P.coins += r.coins;
    return r;
  }
  function claimBonus(P, now) {
    const d = dailyEnsure(P, now);
    if (d.bonus || !d.tasks.every(t => t.claimed)) return null;
    d.bonus = true;
    const yest = localDate(now - 24 * H);
    d.streak = d.lastFull === yest ? d.streak + 1 : 1;
    d.lastFull = d.date;
    const m = REGION_MUL[topRegionIdx(P)];
    const r = { tickets: 3, chips: Math.round(5 * m), streakBonus: d.streak % 7 === 0 ? 10 : 0 };
    P.tickets += r.tickets + r.streakBonus; P.chips += r.chips;
    return r;
  }

  // ---------- 结算 ----------
  // g = 结束的 Game；ctx = { mode: 'node', id } 或 { mode: 'free' }
  function finishRun(P, g, ctx, rand, now) {
    rand = rand || Math.random;
    now = now || Date.now();
    const win = g.state === 'win';
    const B = g.B;
    const R = { win, coins: Math.floor(g.coins * (win ? 1 : 0.6)), chips: 0, tickets: 0, stars: 0, newStars: 0, items: [], salvaged: 0, siege: '', newEvos: [], bp: null, abyss: null, unlocked: '', cp: 0, attack: !!g.attack };
    const abyss = !!(ctx && ctx.mode === 'abyss');
    if (ctx && ctx.mode === 'node') R.coins = Math.floor(R.coins * cycleGain(P));
    if (abyss) R.coins = Math.floor(g.coins * 0.25);   // 深渊局长，局内金币打折，主要奖励在每周里程碑
    R.chips += abyss ? Math.floor(g.elitesKilled / 3) + g.bossKilled * 3 : g.elitesKilled + g.bossKilled * 10;
    let tier = 1;
    if (ctx && ctx.mode === 'node') {
      const n = NODES[ctx.id];
      tier = n.tier;
      if (win) {
        const p = g.wallHp / g.wallMax;
        R.stars = p >= 0.8 ? 3 : p >= 0.5 ? 2 : 1;
        if (g.fromCp) R.stars = Math.min(2, R.stars);   // 从检查点出发最多 2 星
        delete P.cps[n.id];
        const rec = P.nodes[n.id] || { stars: 0, clears: 0 };
        R.newStars = Math.max(0, R.stars - rec.stars);
        R.chips += R.newStars * 3 + (rec.clears === 0 && n.boss ? 20 : 0);
        R.tickets += rec.clears === 0 && n.boss ? 5 : 0;
        if (!P.lastCollect) P.lastCollect = now;   // 第一个前哨开始产出
        // 第一次收复救回幸存者
        if (rec.clears === 0) R.people = rescue(P, n, rand);
        rec.stars = Math.max(rec.stars, R.stars); rec.clears++;
        if (rec.lost) { rec.lost = false; R.siege = 'retaken'; }
        const sg = siegeOf(P, n.id);
        if (sg) {
          P.sieges = P.sieges.filter(x => x !== sg);
          rec.boostUntil = now + 24 * H;
          R.coins = Math.floor(R.coins * 1.5); R.tickets += 2; R.siege = 'defended';
          if (rand() < SIEGE_RESCUE) R.people = (R.people || []).concat([addPerson(P, makePerson(P, rand, 0))]);
        }
        rec.bestCoins = Math.max(rec.bestCoins || 0, R.coins);
        const wasLocked = Object.keys(DATA.WEAPONS).filter(w => !weaponUnlocked(P, w));
        P.nodes[n.id] = rec;
        R.unlocked = wasLocked.filter(w => weaponUnlocked(P, w)).join(',');
        if (n.boss) { const w = giveBlueprints(P, 3, rand, g.weaponId || 'rifle'); R.bp = { w, n: 3 }; }
        if (R.stars === 3) track(P, now, 'stars3', 1);
      } else if (g.attack && g.cp && g.cp.snap) {
        setCheckpoint(P, n.id, g.cp); R.cp = g.cp.sec;
      }
    } else if (ctx && ctx.mode === 'abyss') {
      // 深渊：按打完的波数，本周每 10 波领一次奖励
      const reached = Math.max(0, g.wave - 1), A = abyssEnsure(P, now), mul = REGION_MUL[topRegionIdx(P)];
      A.best = Math.max(A.best, reached); A.weekBest = Math.max(A.weekBest, reached);
      const ms = Math.floor(A.weekBest / 10);
      R.abyss = { reached, chips: 0, tickets: 0, coins: 0, ms: [] };
      for (let m = A.claimed + 1; m <= ms; m++) {
        const c = Math.round(2 * m * mul), co = Math.round(500 * m * mul);
        R.abyss.chips += c; R.abyss.tickets += 1; R.abyss.coins += co; R.abyss.ms.push(m * 10);
      }
      A.claimed = Math.max(A.claimed, ms);
      R.chips += R.abyss.chips; R.tickets += R.abyss.tickets; R.coins += R.abyss.coins;
      tier = Math.min(8, 1 + Math.floor(reached / 8));
    } else if (g.diff && g.diff.level) {
      tier = Math.max(1, Math.round(g.diff.level * 0.8));
    }
    // 图鉴
    for (const t in (g.killsByType || {})) P.codex.kills[t] = (P.codex.kills[t] || 0) + g.killsByType[t];
    for (const id in (g.cardLv || {})) if (id.indexOf('evo_') === 0 && !P.codex.evos[id]) { P.codex.evos[id] = true; R.newEvos.push(id); R.chips += 10; }
    // 掉落
    const luck = B.luck + 0.05 * tier;
    const drops = [];
    for (let i = 0; i < g.elitesKilled; i++) if (rand() < (abyss ? 0.1 : 0.35)) drops.push(0);
    for (let i = 0; i < g.bossKilled; i++) drops.push(abyss ? 2 : 3);
    if (win) { if (rand() < 0.5 + 0.05 * tier) drops.push(0); }
    else if (rand() < 0.4 * g.wave / g.waves) drops.push(0);
    for (const min of drops) addItem(P, makeItem(P, rollRarity(rand, min, luck), rand), R);
    R.coins += R.salvaged;
    P.coins += R.coins; P.chips += R.chips; P.tickets += R.tickets;
    P.stats.runs++; if (win) P.stats.wins++; P.stats.kills += g.kills;
    // 每日任务
    track(P, now, 'runs', 1);
    if (win) track(P, now, 'wins', 1);
    track(P, now, 'kills', g.kills);
    track(P, now, 'elite', g.elitesKilled + g.bossKilled);
    track(P, now, 'gold', g.goldPicks || 0);
    for (const t in (g.killsByType || {})) track(P, now, 'kill:' + t, g.killsByType[t]);
    if (win && ctx && ctx.build) track(P, now, 'win:' + ctx.build, 1);
    return R;
  }

  // ---------- 武器库 ----------
  // 打过对应区域的 BOSS 解锁；等级用金币，星级用零件 + 蓝图
  const WEAPON_UNLOCK = { rifle: null, shotgun: 'farm', sniper: 'highway', gatling: 'port', flamer: 'chem', railgun: 'city' };
  const WEAPON_LV_MAX = 30, WEAPON_STAR_MAX = 5;
  function weaponState(P, id) { return P.arsenal[id] || (P.arsenal[id] = { lv: 0, star: 0, bp: 0 }); }
  function weaponUnlocked(P, id) {
    const r = WEAPON_UNLOCK[id];
    if (!r) return true;
    const reg = REGIONS.find(x => x.id === r);
    return !!(P.nodes[reg.bossId] && P.nodes[reg.bossId].clears > 0) || !!P.unlockedWeapons[id];
  }
  function weaponLvCost(lv) { return { coin: Math.ceil(3000 * Math.pow(1.32, lv) / 10) * 10 }; }
  function weaponStarCost(star) { return { parts: 80 * (star + 1) * (star + 1), bp: 5 * (star + 1) }; }
  function weaponMul(P, id) { const w = weaponState(P, id); return (1 + 0.04 * w.lv) * (1 + 0.15 * w.star); }
  // 武器库卡住的地方：'' = 能升（不看钱）
  function armGate(P, id, star) {
    const l = bLv(P, 'armory'), w = weaponState(P, id), cap = weaponCaps(P);
    if (star ? w.star >= WEAPON_STAR_MAX : w.lv >= WEAPON_LV_MAX) return '';
    if (!l) return '先盖武器库';
    if (star ? w.star >= cap.star : w.lv >= cap.lv) return `武器库 Lv${l} 最高${star ? ' ' + cap.star + ' 星' : ' Lv' + cap.lv}`;
    if (!bOn(P, 'armory')) return '武器库停工中';
    return '';
  }
  function weaponLvUp(P, id) {
    const w = weaponState(P, id);
    if (!weaponUnlocked(P, id) || w.lv >= WEAPON_LV_MAX || armGate(P, id)) return false;
    const c = weaponLvCost(w.lv);
    if (P.coins < c.coin) return false;
    P.coins -= c.coin; w.lv++;
    return true;
  }
  function weaponStarUp(P, id) {
    const w = weaponState(P, id);
    if (!weaponUnlocked(P, id) || w.star >= WEAPON_STAR_MAX || armGate(P, id, true)) return false;
    const c = weaponStarCost(w.star);
    if (P.parts < c.parts || w.bp < c.bp) return false;
    P.parts -= c.parts; w.bp -= c.bp; w.star++;
    return true;
  }
  // 没盖武器库只能用突击步枪
  function setWeapon(P, id) { if (weaponUnlocked(P, id) && (id === 'rifle' || bLv(P, 'armory'))) P.weapon = id; }
  // 随机给一把已解锁武器加蓝图
  function giveBlueprints(P, n, rand, id) {
    const ids = Object.keys(DATA.WEAPONS).filter(w => weaponUnlocked(P, w));
    const w = id || ids[(rand() * ids.length) | 0];
    weaponState(P, w).bp += n;
    return w;
  }

  // ---------- 机库 ----------
  const VEH_BUILD = { apc: { parts: 300, coin: 8000 }, heli: { parts: 900, coin: 25000 }, tank: { parts: 2000, coin: 70000 } };
  const VEH_LV_MAX = 20, VEH_CONVOY = 0.02;
  function vehLvCost(lv) { return { parts: Math.ceil(50 * Math.pow(1.32, lv)), coin: Math.ceil(3000 * Math.pow(1.32, lv) / 10) * 10 }; }
  // 机库卡住的地方：'' = 能造 / 能升（不看钱）
  function vehGate(P, id) {
    const l = bLv(P, 'hangar'), v = P.garage[id];
    if (!l) return '先盖机库';
    if (!vehAllowed(P, id)) return `机库要 Lv${VEH_HANGAR[id]}`;
    if (v && v.lv >= VEH_LV_MAX) return '';
    if (v && v.lv >= vehLvCap(P)) return `机库 Lv${l} 最高 Lv${vehLvCap(P)}`;
    if (!bOn(P, 'hangar')) return '机库停工中';
    return '';
  }
  function buildVehicle(P, id) {
    const c = VEH_BUILD[id];
    if (!c || P.garage[id] || vehGate(P, id) || P.parts < c.parts || P.coins < c.coin) return false;
    P.parts -= c.parts; P.coins -= c.coin;
    P.garage[id] = { lv: 0 };
    if (!P.vehicle) P.vehicle = id;
    return true;
  }
  function vehLvUp(P, id) {
    const v = P.garage[id];
    if (!v || v.lv >= VEH_LV_MAX || vehGate(P, id)) return false;
    const c = vehLvCost(v.lv);
    if (P.parts < c.parts || P.coins < c.coin) return false;
    P.parts -= c.parts; P.coins -= c.coin; v.lv++;
    return true;
  }
  function setVehicle(P, id) { if (!id || (P.garage[id] && vehAllowed(P, id))) P.vehicle = id || ''; }
  // 出战的载具：机库等级够才带得上
  function useVehicle(P) { return P.vehicle && P.garage[P.vehicle] && vehAllowed(P, P.vehicle) ? P.vehicle : ''; }

  // ---------- 无尽深渊 ----------
  function weekKey(now) {
    const d = new Date(now);
    const day = (d.getDay() + 6) % 7;            // 周一 = 0
    const mon = new Date(d.getFullYear(), d.getMonth(), d.getDate() - day);
    return localDate(mon.getTime());
  }
  function abyssOpen(P) { return P.cycle > 1 || !!P.abyssUnlocked || regionOpen(P, REGIONS[1]); }
  function abyssEnsure(P, now) {
    const wk = weekKey(now);
    if (P.abyss.week !== wk) { P.abyss.week = wk; P.abyss.weekBest = 0; P.abyss.claimed = 0; }
    return P.abyss;
  }
  function abyssDiff(P) { return { level: 0, hp: +Math.pow(power(bonus(P)) / 1000, 0.25).toFixed(2), count: 1, wall: 1, reward: REGION_MUL[topRegionIdx(P)] }; }
  function abyssSpecials(P) { return REGIONS.filter(r => regionOpen(P, r)).map(r => r.special); }

  // ---------- 图鉴 ----------
  const CODEX_TIERS = [100, 1000, 10000], CODEX_VS = [0.03, 0.06, 0.10];
  function codexTier(n) { let t = 0; while (t < CODEX_TIERS.length && n >= CODEX_TIERS[t]) t++; return t; }
  function codexVs(n) { const t = codexTier(n); return t ? CODEX_VS[t - 1] : 0; }

  // ---------- 成就 ----------
  const countLib = (P, region) => Object.keys(P.nodes).filter(id => P.nodes[id].stars > 0 && (!region || NODES[id].region === region)).length;
  const ACH = [
    { id: 'a_lib8',    t: '收复城郊农场全部 8 个据点', check: P => countLib(P, 'farm') >= 8, r: { tickets: 10 } },
    { id: 'a_quiz50',  t: '答对 50 张工单',            check: P => !!P.quiz && P.quiz.stats.right >= 50, r: { tickets: 10, chips: 20 } },
    { id: 'a_quiz200', t: '答对 200 张工单',           check: P => !!P.quiz && P.quiz.stats.right >= 200, r: { tickets: 20, chips: 60 } },
    { id: 'a_quiz500', t: '答对 500 张工单',           check: P => !!P.quiz && P.quiz.stats.right >= 500, r: { tickets: 30, chips: 150 } },
    { id: 'a_master30', t: '错题本里掌握 30 道题',     check: P => !!P.quiz && P.quiz.mastered >= 30, r: { tickets: 20, chips: 50 } },
    { id: 'a_lib16',   t: '收复 16 个据点',            check: P => countLib(P) >= 16, r: { tickets: 15, chips: 30 } },
    { id: 'a_lib40',   t: '收复全部 40 个据点',        check: P => countLib(P) >= 40, r: { tickets: 40, chips: 200 } },
    { id: 'a_k1e5',    t: '累计击杀 10 万只',          check: P => P.stats.kills >= 1e5, r: { tickets: 10 } },
    { id: 'a_k1e6',    t: '累计击杀 100 万只',         check: P => P.stats.kills >= 1e6, r: { tickets: 30, chips: 100 } },
    { id: 'a_box50',   t: '开 50 次补给箱',            check: P => P.box.opened >= 50, r: { tickets: 10 } },
    { id: 'a_gold',    t: '拿到第一件传说装备',        check: P => !!P.stats.goldItem, r: { tickets: 10 } },
    { id: 'a_evo7',    t: '集齐 7 种进化',             check: P => Object.keys(P.codex.evos).length >= 7, r: { tickets: 20, chips: 50 } },
    { id: 'a_abyss30', t: '深渊打到第 30 波',          check: P => P.abyss.best >= 30, r: { chips: 50 } },
    { id: 'a_abyss45', t: '深渊打到第 45 波',          check: P => P.abyss.best >= 45, r: { chips: 150, tickets: 20 } },
    { id: 'a_weap6',   t: '解锁全部 6 把主武器',       check: P => Object.keys(DATA.WEAPONS).every(w => weaponUnlocked(P, w)), r: { tickets: 30 } },
    { id: 'a_star5',   t: '一把主武器升到 5 星',       check: P => Object.values(P.arsenal).some(w => w.star >= 5), r: { chips: 100 } },
    { id: 'a_veh3',    t: '造齐 3 种载具',             check: P => Object.keys(VEH_BUILD).every(v => P.garage[v]), r: { tickets: 20 } },
    { id: 'a_cx1e4',   t: '任意一种僵尸击杀 1 万只',   check: P => Object.values(P.codex.kills).some(n => n >= 1e4), r: { tickets: 10 } },
    { id: 'a_cycle',   t: '完成一次轮回',              check: P => P.cycle >= 2, r: { tickets: 50, chips: 200 } },
  ];
  function claimAch(P, id) {
    const a = ACH.find(x => x.id === id);
    if (!a || P.ach[id] || !a.check(P)) return null;
    P.ach[id] = true;
    P.tickets += a.r.tickets || 0; P.chips += a.r.chips || 0;
    return a.r;
  }

  // ---------- 轮回 ----------
  // 打过市中心 BOSS 后可以轮回：地图重置、怪更强、每个据点多一个词条；基地全部保留，产出和奖励更多，每轮永久伤害 +20%、城墙 +10%
  const CYCLE_HP = 1.6, CYCLE_GAIN = 0.6, CYCLE_DMG = 0.2, CYCLE_WALL = 0.1;
  const MODS = [
    { id: 'fast',  name: '狂暴',   text: '僵尸移速 +20%',             mods: { speed: 1.2 } },
    { id: 'elite', name: '精英潮', text: '精英数量 ×2',               mods: { elite: 2 } },
    { id: 'fog',   name: '浓雾',   text: '射程 -20%',                 mods: { range: 0.8 } },
    { id: 'armor', name: '装甲',   text: '子弹伤害 -25%',             mods: { el: { ballistic: 0.75 } } },
    { id: 'swarm', name: '虫群',   text: '僵尸数量 +30%，血量 -15%',  mods: { count: 1.3, hp: 0.85 } },
    { id: 'fire',  name: '阻燃',   text: '火焰和燃烧伤害 -30%',       mods: { el: { fire: 0.7, burn: 0.7 } } },
  ];
  function cycleGain(P) { return 1 + CYCLE_GAIN * (P.cycle - 1); }
  function cycleHp(P) { return Math.pow(CYCLE_HP, P.cycle - 1); }
  function nodeMod(P, id) {
    if (P.cycle < 2) return null;
    let h = 7;
    const s = id + ':' + P.cycle;
    for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    return MODS[h % MODS.length];
  }
  // 显示用的推荐战力（轮回后按血量倍率换算）
  function nodeRec(P, id) { return Math.round(NODES[id].rec * Math.pow(cycleHp(P), 1 / 1.3)); }
  function canRebirth(P) { const b = REGIONS[REGIONS.length - 1].bossId; return !!(P.nodes[b] && P.nodes[b].clears > 0); }
  function rebirth(P) {
    if (!canRebirth(P)) return false;
    // 解锁过的武器记下来，地图重置后不收回
    for (const w of Object.keys(DATA.WEAPONS)) if (weaponUnlocked(P, w)) P.unlockedWeapons[w] = true;
    P.cycle++;
    P.nodes = {}; P.sieges = []; P.siegeNext = 0; P.lastCollect = 0; P.cps = {};
    return true;
  }

  // ---------- 主武器克制 ----------
  // 看这个据点的特色怪、地形、轮回词条，主武器打起来顺不顺：{ bad: [文字], good: [文字], score 粗略倍率 }
  const W_EL = { bullet: 'ballistic', flame: 'fire', rail: 'energy' };
  const EL_NAME = { ballistic: '子弹', fire: '火焰', energy: '激光', electric: '电', explosive: '爆炸', ice: '冰' };
  function weaponFit(P, id, w) {
    const n = NODES[id], region = REGIONS.find(r => r.id === n.region), W = DATA.WEAPONS[w], el = W_EL[W.kind], en = EL_NAME[el];
    const out = { bad: [], good: [], score: 1 };
    const foes = [region.special].concat(region.special === 'spitter' ? ['flyer'] : []);
    for (const k of foes) {
      const E = DATA.ENEMIES[k];
      if (E.fly && W.kind === 'flame') { out.bad.push(`打不到${E.name}`); out.score *= 0.6; continue; }
      const r = E.res[el] === undefined ? 1 : E.res[el];
      if (r === 0) { out.bad.push(`${E.name}不怕${en}`); out.score *= 0.6; }
      else if (r <= 0.75) { out.bad.push(`${E.name}抗${en}`); out.score *= 0.5 + 0.5 * r; }
      else if (r >= 1.25) { out.good.push(`${E.name}怕${en}`); out.score *= 1 + 0.5 * (r - 1); }
    }
    const T = DATA.TERRAIN[n.terrain], md = nodeMod(P, id);
    for (const [name, m] of [[T.name, T.el && T.el[el]], [md && md.name, md && md.mods.el && md.mods.el[el]]]) {
      if (!m || m === 1) continue;
      const t = `${name}：${en} ${m > 1 ? '+' : '-'}${Math.round(Math.abs(m - 1) * 100)}%`;
      (m < 1 ? out.bad : out.good).push(t); out.score *= m;
    }
    return out;
  }
  // 手上有更合适的主武器：返回它的 id，没有返回 ''
  function betterWeapon(P, id) {
    const cur = curWeapon(P), f0 = weaponFit(P, id, cur);
    if (!f0.bad.length || !bLv(P, 'armory')) return '';
    let best = '', bv = f0.score * weaponMul(P, cur) * 1.1;
    for (const w of Object.keys(DATA.WEAPONS)) {
      if (w === cur || !weaponUnlocked(P, w)) continue;
      const v = weaponFit(P, id, w).score * weaponMul(P, w);
      if (v > bv) { bv = v; best = w; }
    }
    return best;
  }

  // ---------- 开局参数（界面和模拟共用） ----------
  function nodeGame(P, id) {
    const n = NODES[id], region = REGIONS.find(r => r.id === n.region), md = nodeMod(P, id), mode = nodeMode(P, id);
    return { diff: { level: 0, hp: (mode === 'attack' ? n.hpA : n.hp) * (siegeOf(P, id) ? 1.15 : 1) * cycleHp(P), count: 1, wall: 1, reward: n.reward },
      waves: n.waves, terrain: n.terrain, special: region.special, mods: md ? md.mods : null, weapon: curWeapon(P), mode };
  }
  // ---------- 攻城检查点 ----------
  function checkpointOf(P, id) { const c = P.cps[id]; return c && c.snap && nodeMode(P, id) === 'attack' ? c : null; }
  function setCheckpoint(P, id, cp) { if (cp && cp.snap) P.cps[id] = { sec: cp.sec, snap: cp.snap }; }
  function clearCheckpoint(P, id) { delete P.cps[id]; }
  // 检查点只能用一次：取出来就从存档里删掉
  function takeCheckpoint(P, id) { const c = checkpointOf(P, id); delete P.cps[id]; return c; }
  function abyssGame(P) {
    return { diff: abyssDiff(P), endless: true, specials: abyssSpecials(P), terrain: 'ruins', weapon: curWeapon(P) };
  }

  // ---------- 养成操作 ----------
  function reqMet(P, def) {
    if (!def.req) return true;
    for (const k in def.req) if ((P.research[k] || 0) < def.req[k]) return false;
    return true;
  }
  function upgrade(P, def, table) {
    const lv = P[table][def.id] || 0;
    if (lv >= def.max || !reqMet(P, def) || upGate(P, def, table)) return false;
    const c = upCost(P, def, table, lv);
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
    if (it.rar >= GOLD) P.stats.goldItem = true;
    return it;
  }

  const META = {
    RESEARCH, DEFENSE, SLOTS, AFFIX, REGIONS, NODES, BAG_MAX, ENH_MAX,
    WEAPON_UNLOCK, WEAPON_LV_MAX, WEAPON_STAR_MAX, weaponState, weaponUnlocked, weaponLvCost, weaponStarCost, weaponMul, weaponLvUp, weaponStarUp, setWeapon, giveBlueprints,
    VEH_BUILD, VEH_LV_MAX, vehLvCost, buildVehicle, vehLvUp, setVehicle, useVehicle,
    weekKey, abyssOpen, abyssEnsure, abyssSpecials, abyssDiff, CODEX_TIERS, CODEX_VS, codexTier, codexVs, ACH, claimAch,
    MODS, cycleGain, cycleHp, nodeMod, nodeRec, canRebirth, rebirth, REGION_MUL, nodeGame, abyssGame,
    nodeMode, attackPower, checkpointOf, setCheckpoint, clearCheckpoint, takeCheckpoint, VEH_CONVOY,
    PROD, COLLECT_CAP_H, SUPPLIES, SWEEP_COST, BOX_COST, TASKS,
    regionOpen, liberated, topRegionIdx, linkCount, nodeRate, pending, collect, updateSieges, siegeOf,
    sweepCost, canSweep, sweep, craft, useSupplies, boxFreeToday, openBox, localDate, dailyEnsure, track, taskReward, claimTask, claimBonus,
    costOf, reqMet, makeItem, rollRarity, affText, mainText, mainValue, enhCost, salvageValue, itemScore,
    newProfile, load, save, exportText, importText, bonus, power, nodeOpen, finishRun,
    upgrade, equip, unequip, isEquipped, enhance, salvage, autoEquip, mergeOnce, itemById,
    // 基地
    BASE_COLS, BASE_ROWS, HQ_TILE, HQ_MAX, B_MAX, TILE_ORDER, TILE_TRAIT, TRAITS, BUILDINGS, B_ORDER, HQ_COST, ADJ, VEH_HANGAR,
    GEN_POWER, HQ_POWER0, HQ_POWER, PLANT_POWER, PLANT_ID, WALL_DEF, CELLAR_LAB, CELLAR_STORE,
    newBase, baseOf, neighbors, openTiles, tileOpen, tileUnlockLv, bCap, bossCount, bCost, bSpent, bUseOf, powerSupply, powerUse, stoppedSet, isOn,
    findB, bLv, bOn, bCount, adjBonus, traitOf, labDisc, craftDisc, defMul, collectCap, tileEffects, adjMarks,
    buildBlock, build, upBlock, bUpgrade, demolishBlock, demolish, moveB, prioUp, hqBlock, hqUp,
    // 幸存者
    JOBS, JOB_ORDER, P_RAR_MUL, P_RAR_P, WAIT_MAX, TALENTS, POSTS, POP_BASE, SIEGE_RESCUE,
    peopleOf, waitMax, popCap, dormCap, postCount, postSlots, jobFits, postMul, postVal, postFix, personAt, postAt, postSum, vetCount,
    assign, autoAssign, makePerson, addPerson, admit, dismissValue, dismiss, replacePerson, rescueFor, rescue, peopleGrant,
    W_EL, EL_NAME, weaponFit, betterWeapon,
    upCap, upGate, upCost, weaponCaps, curWeapon, armGate, vehAllowed, vehLvCap, vehGate, supplySlots, supplyOpen, craftCost, craftBlock, toV4, rebuildCost,
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = META;
  root.ZD_META = META;
})(typeof window !== 'undefined' ? window : globalThis);

// 数据表：技能、卡牌、品质、进化、怪物、难度、流派。改平衡只改这里。
(function (root) {
  'use strict';

  const SKILLS = {
    gun:    { name: '突击步枪',   short: '枪', color: '#e8c25a', desc: '自动射击最前排的僵尸' },
    lance:  { name: '电磁穿刺',   short: '电', color: '#6fb7ff', desc: '发射贯穿一整条线的电矛，命中麻痹' },
    air:    { name: '空投轰炸',   short: '炸', color: '#e0893f', desc: '飞机横穿战场，沿线投弹' },
    thermo: { name: '温压弹',     short: '火', color: '#ff6a3a', desc: '大范围爆炸，留下燃烧区' },
    ice:    { name: '冰爆发生器', short: '冰', color: '#8fe0ff', desc: '范围冰爆，冻结僵尸' },
    drone:  { name: '无人机',     short: '机', color: '#b6f06a', desc: '跟随无人机，激光点射' },
  };

  function baseStats() {
    return {
      // form = 形态（见 CARDS 的形态卡），后面跟的是各形态的参数
      gun:    { dmg: 30, interval: 0.34, burst: 1, spread: 1, pierce: 0, crit: 0.08, critMul: 2.2, split: 0, splitDmg: 0.5, speed: 1500, boom: false, elec: false,
        form: '', burnT: 2.5, burnK: 0, frostT: 0.6, frostK: 0 },
      lance:  { dmg: 110, cd: 3.2, count: 1, stun: 0.6, width: 24, evo: false, form: '', fieldT: 2.5, fieldK: 0, chainN: 2, chainK: 0 },
      air:    { dmg: 70, cd: 6.5, bombs: 6, radius: 80, planes: 1, evo: false, form: '', fireT: 2, fireK: 0, clusterN: 3, clusterK: 0 },
      thermo: { dmg: 140, cd: 2.8, radius: 95, fireDps: 45, fireTime: 3, shells: 1, evo: false, form: '', fireR: 0.85, vacR: 1.3, vacStun: 0 },
      ice:    { dmg: 70, cd: 4.2, radius: 115, freeze: 1.2, count: 1, evo: false, form: '', fieldT: 4, fieldK: 0, shatterK: 0, shatterN: 5, shatterR: 70 },
      drone:  { dmg: 24, interval: 0.32, count: 1, evo: false, form: '', rampK: 0, beamMax: 3, missileK: 0, missileR: 60 },
    };
  }

  // 品质：w = 出现权重，m = 数值倍率
  const RARITY = [
    { key: 'white',  name: '普通', color: '#d9d9d9', dark: '#6b6b6b', m: 1,   w: 55 },
    { key: 'green',  name: '优秀', color: '#5cc75c', dark: '#2f7a2f', m: 1.3, w: 25 },
    { key: 'blue',   name: '稀有', color: '#4a90ff', dark: '#2456a8', m: 1.6, w: 13 },
    { key: 'purple', name: '史诗', color: '#a46cff', dark: '#5b2fa8', m: 2,   w: 4 },
    { key: 'gold',   name: '传说', color: '#ffc23a', dark: '#a06a00', m: 3,   w: 1 },
  ];
  const GOLD = 4;

  // 卡牌效果 eff：
  //   mul  数值 ×(1 + v·m)          显示 +X%
  //   div  数值 ÷(1 + v·m)          显示 -X%（间隔、冷却）
  //   add  数值 + v（int: 金卡翻倍；否则 v·m）
  //   flag 打开开关（进化）
  //   set  设成 v（形态）
  //   fixed: true 不受品质倍率影响；bare: true 显示时不带 +
  // form = 形态卡：同一技能的两个形态二选一；跟进卡 req 指向形态卡
  // text 里 {0} {1} 依次替换成各条效果的显示值
  // minR = 最低品质（机制卡至少蓝色）；mech = 机制卡（出现权重低）
  const E = (path, op, v, extra) => Object.assign({ path, op, v }, extra);
  const CARDS = [
    { id: 'gun_dmg',       skill: 'gun', name: '子弹伤害', text: '枪械伤害 {0}',      max: 6, eff: [E('gun.dmg', 'mul', 0.35)] },
    { id: 'gun_rate',      skill: 'gun', name: '射速提升', text: '射击间隔 {0}',      max: 4, eff: [E('gun.interval', 'div', 0.22)] },
    { id: 'gun_burst',     skill: 'gun', kinds: ['bullet', 'rail'], name: '连发',     text: '每轮多打 {0} 发',   max: 3, mech: true, minR: 2, eff: [E('gun.burst', 'add', 1, { int: true })] },
    { id: 'gun_spread',    skill: 'gun', kinds: ['bullet', 'rail'], name: '齐射',     text: '每发并排多 {0} 颗', max: 2, mech: true, minR: 2, eff: [E('gun.spread', 'add', 2, { int: true })] },
    { id: 'gun_pierce',    skill: 'gun', kinds: ['bullet'], name: '穿透',     text: '子弹穿透 {0}',      max: 3, eff: [E('gun.pierce', 'add', 1, { int: true })] },
    { id: 'gun_crit',      skill: 'gun', name: '暴击',     text: '暴击率 {0}',        max: 3, eff: [E('gun.crit', 'add', 0.12, { pct: true })] },
    { id: 'gun_split',     skill: 'gun', kinds: ['bullet'], name: '分裂子弹', text: '子弹命中后释放 {0} 个次级子弹', max: 1, mech: true, minR: 2, eff: [E('gun.split', 'add', 2, { int: true })] },
    { id: 'gun_split_n',   skill: 'gun', kinds: ['bullet'], name: '分裂四射', text: '次级子弹 {0}',      max: 1, mech: true, minR: 2, req: 'gun_split', eff: [E('gun.split', 'add', 2, { int: true })] },
    { id: 'gun_split_dmg', skill: 'gun', kinds: ['bullet'], name: '分裂增伤', text: '次级子弹伤害 {0}',  max: 2, req: 'gun_split', eff: [E('gun.splitDmg', 'mul', 0.6)] },

    { id: 'lance_dmg',  skill: 'lance', name: '电磁增伤', text: '电磁穿刺伤害 {0}', max: 5, eff: [E('lance.dmg', 'mul', 0.45)] },
    { id: 'lance_n',    skill: 'lance', name: '电磁分流', text: '电矛数量 {0}',     max: 3, mech: true, minR: 2, eff: [E('lance.count', 'add', 1, { int: true })] },
    { id: 'lance_cd',   skill: 'lance', name: '电磁充能', text: '冷却 {0}',         max: 3, eff: [E('lance.cd', 'div', 0.18)] },
    { id: 'lance_stun', skill: 'lance', name: '麻痹延长', text: '麻痹时间 {0}',     max: 2, eff: [E('lance.stun', 'add', 0.4, { unit: ' 秒' })] },

    { id: 'air_dmg',   skill: 'air', name: '重磅炸弹', text: '轰炸伤害 {0}',      max: 5, eff: [E('air.dmg', 'mul', 0.45)] },
    { id: 'air_bombs', skill: 'air', name: '密集投弹', text: '炸弹数 {0}',        max: 3, eff: [E('air.bombs', 'add', 3, { int: true })] },
    { id: 'air_cd',    skill: 'air', name: '快速出动', text: '冷却 {0}',          max: 3, eff: [E('air.cd', 'div', 0.18)] },
    { id: 'air_plane', skill: 'air', name: '双机编队', text: '每次多出动 {0} 架', max: 1, mech: true, minR: 2, eff: [E('air.planes', 'add', 1, { int: true })] },

    { id: 'th_dmg',  skill: 'thermo', name: '温压增伤', text: '爆炸伤害 {0}',      max: 5, eff: [E('thermo.dmg', 'mul', 0.45)] },
    { id: 'th_r',    skill: 'thermo', name: '爆炸扩散', text: '爆炸范围 {0}',      max: 3, eff: [E('thermo.radius', 'mul', 0.2)] },
    { id: 'th_fire', skill: 'thermo', name: '燃油强化', text: '燃烧区伤害 {0}',    max: 3, eff: [E('thermo.fireDps', 'mul', 0.6)] },
    { id: 'th_cd',   skill: 'thermo', name: '快速装填', text: '冷却 {0}',          max: 3, eff: [E('thermo.cd', 'div', 0.18)] },
    { id: 'th_n',    skill: 'thermo', name: '温压连射', text: '每次多发射 {0} 枚', max: 2, mech: true, minR: 2, eff: [E('thermo.shells', 'add', 1, { int: true })] },

    { id: 'ice_dmg',    skill: 'ice', name: '冰爆增伤', text: '冰爆伤害 {0}', max: 5, eff: [E('ice.dmg', 'mul', 0.45)] },
    { id: 'ice_r',      skill: 'ice', name: '寒潮扩散', text: '冰爆范围 {0}', max: 3, eff: [E('ice.radius', 'mul', 0.2)] },
    { id: 'ice_freeze', skill: 'ice', name: '深度冻结', text: '冻结时间 {0}', max: 2, eff: [E('ice.freeze', 'add', 0.5, { unit: ' 秒' })] },
    { id: 'ice_cd',     skill: 'ice', name: '急速制冷', text: '冷却 {0}',     max: 3, eff: [E('ice.cd', 'div', 0.18)] },
    { id: 'ice_n',      skill: 'ice', name: '多点冰爆', text: '冰爆数量 {0}', max: 2, mech: true, minR: 2, eff: [E('ice.count', 'add', 1, { int: true })] },

    { id: 'drone_n',    skill: 'drone', name: '无人机群', text: '无人机 {0}',   max: 3, mech: true, minR: 2, eff: [E('drone.count', 'add', 1, { int: true })] },
    { id: 'drone_dmg',  skill: 'drone', name: '激光增幅', text: '激光伤害 {0}', max: 5, eff: [E('drone.dmg', 'mul', 0.45)] },
    { id: 'drone_rate', skill: 'drone', name: '高频激光', text: '射击间隔 {0}', max: 3, eff: [E('drone.interval', 'div', 0.22)] },

    // ---------- 形态（二选一，蓝卡起）和跟进卡 ----------
    { id: 'gun_f_fire', skill: 'gun', kinds: ['bullet'], form: 'fire', name: '燃烧弹头', text: '子弹命中点燃 2.5 秒，每秒烧掉子弹伤害的 {1}（持盾僵尸、飞行尸不怕火）', max: 1, mech: true, minR: 2,
      eff: [E('gun.form', 'set', 'fire'), E('gun.burnK', 'add', 0.95, { pct: true, bare: true })] },
    { id: 'gun_burn_t', skill: 'gun', kinds: ['bullet'], req: 'gun_f_fire', name: '持久燃烧', text: '燃烧持续 {0}', max: 2, eff: [E('gun.burnT', 'add', 1.5, { unit: ' 秒' })] },
    { id: 'gun_burn_k', skill: 'gun', kinds: ['bullet'], req: 'gun_f_fire', name: '高温弹芯', text: '燃烧伤害 {0}', max: 3, eff: [E('gun.burnK', 'mul', 0.6)] },
    { id: 'gun_f_frost', skill: 'gun', kinds: ['bullet'], form: 'frost', name: '冰霜弹头', text: '子弹额外造成 {1} 冰伤害，命中减速 50% 持续 0.6 秒', max: 1, mech: true, minR: 2,
      eff: [E('gun.form', 'set', 'frost'), E('gun.frostK', 'add', 0.2, { pct: true, bare: true })] },
    { id: 'gun_frost_t', skill: 'gun', kinds: ['bullet'], req: 'gun_f_frost', name: '冻伤', text: '减速持续 {0}', max: 2, eff: [E('gun.frostT', 'add', 0.8, { unit: ' 秒' })] },
    { id: 'gun_frost_k', skill: 'gun', kinds: ['bullet'], req: 'gun_f_frost', name: '寒芯', text: '冰伤害 {0}（按子弹伤害算）', max: 3, eff: [E('gun.frostK', 'add', 0.2, { pct: true })] },

    { id: 'lance_f_field', skill: 'lance', form: 'field', name: '电场残留', text: '电矛走过的路留下电场 2.5 秒，每秒造成电矛伤害的 {1} 并短暂麻痹', max: 1, mech: true, minR: 2,
      eff: [E('lance.form', 'set', 'field'), E('lance.fieldK', 'add', 0.1, { pct: true, bare: true })] },
    { id: 'lance_field_t', skill: 'lance', req: 'lance_f_field', name: '电场稳压', text: '电场持续 {0}', max: 2, eff: [E('lance.fieldT', 'add', 1, { unit: ' 秒' })] },
    { id: 'lance_field_k', skill: 'lance', req: 'lance_f_field', name: '高压电场', text: '电场伤害 {0}', max: 3, eff: [E('lance.fieldK', 'mul', 0.45)] },
    { id: 'lance_f_chain', skill: 'lance', form: 'chain', name: '链式闪电', text: '被电矛打中的僵尸（每发最多 6 个）再跳向 2 个敌人，造成 {1} 伤害并麻痹', max: 1, mech: true, minR: 2,
      eff: [E('lance.form', 'set', 'chain'), E('lance.chainK', 'add', 0.3, { pct: true, bare: true })] },
    { id: 'lance_chain_n', skill: 'lance', req: 'lance_f_chain', name: '多重跳跃', text: '每次多跳 {0} 个', max: 2, eff: [E('lance.chainN', 'add', 1, { int: true })] },
    { id: 'lance_chain_k', skill: 'lance', req: 'lance_f_chain', name: '跳跃增幅', text: '跳跃伤害 {0}', max: 3, eff: [E('lance.chainK', 'mul', 0.6)] },

    { id: 'air_f_fire', skill: 'air', form: 'fire', name: '燃烧弹', text: '每颗炸弹留下火场 2 秒，每秒造成轰炸伤害的 {1}', max: 1, mech: true, minR: 2,
      eff: [E('air.form', 'set', 'fire'), E('air.fireK', 'add', 0.5, { pct: true, bare: true })] },
    { id: 'air_fire_t', skill: 'air', req: 'air_f_fire', name: '凝固汽油', text: '火场持续 {0}', max: 2, eff: [E('air.fireT', 'add', 1, { unit: ' 秒' })] },
    { id: 'air_fire_k', skill: 'air', req: 'air_f_fire', name: '高热燃料', text: '火场伤害 {0}', max: 3, eff: [E('air.fireK', 'mul', 0.6)] },
    { id: 'air_f_cluster', skill: 'air', form: 'cluster', name: '集束弹', text: '每颗炸弹落地再分出 3 颗子炸弹，各造成 {1} 伤害', max: 1, mech: true, minR: 2,
      eff: [E('air.form', 'set', 'cluster'), E('air.clusterK', 'add', 0.6, { pct: true, bare: true })] },
    { id: 'air_cl_n', skill: 'air', req: 'air_f_cluster', name: '多弹头', text: '每颗多分出 {0} 颗子炸弹', max: 2, eff: [E('air.clusterN', 'add', 1, { int: true })] },
    { id: 'air_cl_k', skill: 'air', req: 'air_f_cluster', name: '子弹装药', text: '子炸弹伤害 {0}', max: 3, eff: [E('air.clusterK', 'mul', 0.6)] },

    { id: 'th_f_burn', skill: 'thermo', form: 'burn', name: '持久火场', text: '燃烧区持续时间翻倍，火里的僵尸减速 50%', max: 1, mech: true, minR: 2,
      eff: [E('thermo.form', 'set', 'burn'), E('thermo.fireTime', 'mul', 1, { fixed: true })] },
    { id: 'th_burn_t', skill: 'thermo', req: 'th_f_burn', name: '缓燃剂', text: '燃烧区持续 {0}', max: 2, eff: [E('thermo.fireTime', 'add', 1.5, { unit: ' 秒' })] },
    { id: 'th_burn_r', skill: 'thermo', req: 'th_f_burn', name: '火海', text: '燃烧区范围 {0}', max: 2, eff: [E('thermo.fireR', 'mul', 0.2)] },
    { id: 'th_f_vac', skill: 'thermo', form: 'vac', name: '真空吸附', text: '爆炸前把周围 1.3 倍范围内的僵尸吸向中心；爆炸伤害 {1}', max: 1, mech: true, minR: 2,
      eff: [E('thermo.form', 'set', 'vac'), E('thermo.dmg', 'mul', 0.1)] },
    { id: 'th_vac_r', skill: 'thermo', req: 'th_f_vac', name: '强力负压', text: '吸附范围 {0}', max: 2, eff: [E('thermo.vacR', 'mul', 0.15)] },
    { id: 'th_vac_s', skill: 'thermo', req: 'th_f_vac', name: '震荡', text: '被吸过来的僵尸晕眩 {0}', max: 2, eff: [E('thermo.vacStun', 'add', 0.4, { unit: ' 秒' })] },

    { id: 'ice_f_field', skill: 'ice', form: 'field', name: '冰霜地带', text: '冰爆留下冰面 4 秒，上面的僵尸减速 50%，每秒受冰爆伤害的 {1}', max: 1, mech: true, minR: 2,
      eff: [E('ice.form', 'set', 'field'), E('ice.fieldK', 'add', 0.22, { pct: true, bare: true })] },
    { id: 'ice_field_t', skill: 'ice', req: 'ice_f_field', name: '永冻层', text: '冰面持续 {0}', max: 2, eff: [E('ice.fieldT', 'add', 1.5, { unit: ' 秒' })] },
    { id: 'ice_field_k', skill: 'ice', req: 'ice_f_field', name: '刺骨寒冰', text: '冰面伤害 {0}', max: 3, eff: [E('ice.fieldK', 'mul', 0.6)] },
    { id: 'ice_f_shatter', skill: 'ice', form: 'shatter', name: '冰晶碎裂', text: '冻结结束时，被冻住的僵尸（每次最多 5 个）原地碎裂，对周围造成 {1} 冰爆伤害', max: 1, mech: true, minR: 2,
      eff: [E('ice.form', 'set', 'shatter'), E('ice.shatterK', 'add', 0.4, { pct: true, bare: true })] },
    { id: 'ice_sh_k', skill: 'ice', req: 'ice_f_shatter', name: '锋利冰晶', text: '碎裂伤害 {0}', max: 3, eff: [E('ice.shatterK', 'mul', 0.6)] },
    { id: 'ice_sh_n', skill: 'ice', req: 'ice_f_shatter', name: '连锁碎裂', text: '每次多碎 {0} 个', max: 2, eff: [E('ice.shatterN', 'add', 2, { int: true })] },

    { id: 'drone_f_beam', skill: 'drone', form: 'beam', name: '聚焦光束', text: '无人机盯住一个目标连续照射，每照一次伤害再 {1}，最高 3 倍', max: 1, mech: true, minR: 2,
      eff: [E('drone.form', 'set', 'beam'), E('drone.rampK', 'add', 0.3, { pct: true })] },
    { id: 'drone_beam_m', skill: 'drone', req: 'drone_f_beam', name: '过载透镜', text: '聚焦上限 {0}，叠加速度 {1}', max: 2, eff: [E('drone.beamMax', 'add', 0.5, { unit: ' 倍' }), E('drone.rampK', 'mul', 0.25)] },
    { id: 'drone_beam_k', skill: 'drone', req: 'drone_f_beam', name: '聚焦透镜', text: '激光伤害 {0}', max: 3, eff: [E('drone.dmg', 'mul', 0.4)] },
    { id: 'drone_f_missile', skill: 'drone', form: 'missile', name: '微型导弹', text: '每 4 次射击换成一发导弹，小范围爆炸造成 {1}激光伤害（飞行尸不受爆炸伤害）', max: 1, mech: true, minR: 2,
      eff: [E('drone.form', 'set', 'missile'), E('drone.missileK', 'add', 0.3, { bare: true, unit: ' 倍' })] },
    { id: 'drone_mis_k', skill: 'drone', req: 'drone_f_missile', name: '高爆弹头', text: '导弹伤害 {0}', max: 3, eff: [E('drone.missileK', 'mul', 0.6)] },
    { id: 'drone_mis_r', skill: 'drone', req: 'drone_f_missile', name: '破片', text: '导弹爆炸范围 {0}', max: 2, eff: [E('drone.missileR', 'mul', 0.25)] },
  ];

  // 进化卡：只出金色。need(g) = 出现条件；excl = 互斥的进化
  const lv = (g, id) => g.cardLv[id] || 0;
  const EVOS = [
    { id: 'evo_boom',   skill: 'gun', kinds: ['bullet'], name: '爆炸子弹', text: '子弹命中后爆炸，范围伤害 50%（持盾僵尸不减伤）', excl: 'evo_elec',
      need: g => lv(g, 'gun_dmg') >= 2 && lv(g, 'gun_rate') >= 1, eff: [E('gun.boom', 'flag')] },
    { id: 'evo_elec',   skill: 'gun', kinds: ['bullet'], name: '电磁子弹', text: '子弹命中后电弧跳向 2 个敌人，60% 电伤并麻痹', excl: 'evo_boom',
      need: g => g.has('lance') && lv(g, 'lance_dmg') >= 1 && lv(g, 'gun_dmg') >= 1, eff: [E('gun.elec', 'flag')] },
    { id: 'evo_lance',  skill: 'lance',  name: '电磁风暴', text: '电矛 0.3 秒后再放一次，麻痹时间翻倍',
      need: g => lv(g, 'lance_n') >= 1 && lv(g, 'lance_dmg') >= 2, eff: [E('lance.evo', 'flag')] },
    { id: 'evo_air',    skill: 'air',    name: '地毯轰炸', text: '每架飞机投三排炸弹',
      need: g => lv(g, 'air_bombs') >= 1 && lv(g, 'air_dmg') >= 1, eff: [E('air.evo', 'flag')] },
    { id: 'evo_thermo', skill: 'thermo', name: '超爆弹',   text: '爆炸后再炸一次（范围 ×1.3），燃烧区伤害 +50%',
      need: g => lv(g, 'th_dmg') >= 2 && lv(g, 'th_r') >= 1, eff: [E('thermo.evo', 'flag'), E('thermo.fireDps', 'mul', 0.5, { fixed: true })] },
    { id: 'evo_ice',    skill: 'ice',    name: '碎冰',     text: '冻结中的僵尸受到所有伤害 +60%',
      need: g => lv(g, 'ice_freeze') >= 1 && lv(g, 'ice_dmg') >= 1, eff: [E('ice.evo', 'flag')] },
    { id: 'evo_drone',  skill: 'drone',  name: '激光弹射', text: '激光再弹射 2 个目标，每次 80% 伤害',
      need: g => lv(g, 'drone_n') >= 1 && lv(g, 'drone_dmg') >= 1, eff: [E('drone.evo', 'flag')] },
  ];
  for (const e of EVOS) { e.evo = true; e.max = 1; e.minR = GOLD; }
  // 形态的跟进卡（req 指向形态卡）
  for (const c of CARDS) if (c.req && CARDS.some(f => f.id === c.req && f.form)) c.follow = true;

  // 学习新技能（枪开局就有）：品质越高，初始伤害越高
  const LEARN = [];
  for (const k of Object.keys(SKILLS)) {
    if (k === 'gun') continue;
    LEARN.push({ id: 'learn_' + k, skill: k, learn: true, name: SKILLS[k].name, text: SKILLS[k].desc, max: 1 });
  }

  // 卡池抽空时的保底卡
  const FALLBACK = [
    { id: 'repair', skill: null, name: '城墙修复', text: '城墙回复 {0} 血量', max: 999, base: 0.2 },
    { id: 'gold',   skill: null, name: '战地补给', text: '金币 +{0}',         max: 999, base: 40 },
  ];

  // 怪物。res: 受到该类型伤害的倍率，0 = 免疫。fly = 飞行（地面范围技能打不到）
  // 伤害类型：ballistic 子弹 / electric 电 / explosive 爆炸 / fire 火焰爆炸 / burn 燃烧 / ice 冰 / energy 激光
  const ENEMIES = {
    walker:  { name: '行尸',     hp: 60,  speed: 52,  r: 18, xp: 1, coin: 1, atk: 18, atkCd: 1.0, color: '#6f8f55', res: {} },
    runner:  { name: '疾跑者',   hp: 34,  speed: 105, r: 13, xp: 1, coin: 1, atk: 10, atkCd: 0.7, color: '#c9a83a', res: { ice: 1.5 } },
    shield:  { name: '持盾僵尸', hp: 150, speed: 38,  r: 21, xp: 2, coin: 2, atk: 30, atkCd: 1.2, color: '#7d8794', res: { ballistic: 0.3, burn: 0, fire: 0.6, electric: 1.5 } },
    flyer:   { name: '飞行尸',   hp: 40,  speed: 78,  r: 15, xp: 1, coin: 1, atk: 14, atkCd: 0.9, color: '#9b7ad1', fly: true, res: { explosive: 0, fire: 0, burn: 0, ballistic: 1.3 } },
    bloater: { name: '肥尸',     hp: 280, speed: 30,  r: 27, xp: 3, coin: 3, atk: 40, atkCd: 1.4, color: '#8d9440', res: { fire: 1.6, burn: 1.6, ice: 0.5, ballistic: 0.8 } },
    dog:     { name: '疯狗',     hp: 22,  speed: 150, r: 11, xp: 0.5, coin: 0.5, atk: 8, atkCd: 0.6, color: '#9a5a32', res: { ice: 1.5 } },
    // 撞车尸：进入射程后冲刺，撞到城墙造成一次大伤害后自爆；麻痹、冻结能打断冲刺
    rammer:  { name: '撞车尸',   hp: 90,  speed: 46,  r: 19, xp: 1.5, coin: 1.5, atk: 150, atkCd: 1, color: '#b0413e', ram: true, solo: true, res: { electric: 1.3 } },
    // 水鬼：从场地中段的水里冒出来，跳过逼近区
    // 毒尸：死在城墙附近会放毒雾腐蚀城墙，要在远处杀
    toxic:   { name: '毒尸',     hp: 80,  speed: 44,  r: 19, xp: 1.5, coin: 1.5, atk: 14, atkCd: 1.0, color: '#6fbf3a', solo: true, toxic: 70, res: { fire: 1.4, ice: 0.7 } },
    // 狙击尸：走进射程边缘就停下，远程打城墙
    spitter: { name: '狙击尸',   hp: 110, speed: 40,  r: 17, xp: 2, coin: 2, atk: 45, atkCd: 2.2, color: '#a07850', solo: true, ranged: true, res: { ballistic: 0.8, explosive: 1.3 } },
    drowner: { name: '水鬼',     hp: 70,  speed: 55,  r: 17, xp: 1, coin: 1, atk: 16, atkCd: 0.9, color: '#3f8f8a', solo: true, res: { ice: 0.6, electric: 1.4 } },
  };

  // 攻城模式的建筑：不会动，挂在怪物列表里，所有武器都能打。block = 挡住车队；spawn = 每隔几秒吐一批怪；brood = 最多吐几批
  // hp 是相对行尸的倍数，再按这一段的怪物数量放大（engine.js 的 structScale）
  const STRUCTS = {
    barricade: { name: '路障',     hp: 450, speed: 0, r: 64, xp: 6,  coin: 8,  atk: 0, atkCd: 1, color: '#7a6a55', struct: true, block: true, solo: true,
      res: { explosive: 1.5, ballistic: 0.8, burn: 0, ice: 0.3, electric: 0.6 } },
    nest:      { name: '尸巢',     hp: 150, speed: 0, r: 38, xp: 5,  coin: 6,  atk: 0, atkCd: 1, color: '#8a3f5a', struct: true, spawn: 2.6, brood: 6, solo: true,
      res: { fire: 1.5, burn: 1.5, ice: 0.7 } },
    core:      { name: '尸巢核心', hp: 1200, speed: 0, r: 86, xp: 30, coin: 60, atk: 0, atkCd: 1, color: '#a03050', struct: true, block: true, spawn: 2.0, solo: true,
      res: { burn: 0.5, ice: 0.5 } },
  };
  // 攻城模式的参数：一段路多长、车速、天黑时限 = timeBase + 段数 × secTime、守军数量倍率（其余由尸巢补）、
  // zspeed = 车队前进时僵尸自己走路的速度倍率（车在迎上去）、ram = 车头顶着路障 / 核心时每秒顶掉它多少血（占满血的比例）、
  // 从检查点出发的车队血量、撞开尸巢掉多少血、路障离本段起点多远
  const ATTACK = { secLen: 900, speed: 65, zspeed: 0.55, ram: { barricade: 0.16, core: 0.05 }, timeBase: 90, secTime: 34, count: 1, cpHp: 0.6, ramDmg: 0.04, barAt: 780, blockGap: 330, structExp: 0.6 };

  // 地形：range 射程倍率，speed 僵尸移速倍率，el 伤害类型倍率，road 路面左右边界，freeze 冻结加时
  const TERRAIN = {
    plain:  { name: '平原', desc: '没有特殊效果' },
    fog:    { name: '雾天', desc: '射程 -30%', range: 0.7 },
    rain:   { name: '雨天', desc: '火焰、燃烧 -30%，电 +30%', el: { fire: 0.7, burn: 0.7, electric: 1.3 } },
    bridge: { name: '窄桥', desc: '路面变窄，僵尸挤成一团', road: [160, 560] },
    night:  { name: '夜晚', desc: '射程 -20%，电 +20%', range: 0.8, el: { electric: 1.2 } },
    snow:   { name: '雪地', desc: '僵尸移速 -15%，冻结 +0.5 秒', speed: 0.85, freeze: 0.5 },
    highway: { name: '高速路', desc: '僵尸移速 +20%', speed: 1.2 },
    dock:   { name: '码头', desc: '两侧是水，水鬼多 50%', road: [110, 610], water: true, special: 1.5 },
    chemical: { name: '化工厂', desc: '场上有 6 个油桶，子弹打中会爆炸', barrels: 6 },
    ruins:  { name: '废墟', desc: '僵尸移速 -10%，射程 -10%', speed: 0.9, range: 0.9 },
  };

  // 主武器（局内第 1 个技能位）。kind：bullet 子弹 / flame 火焰锥 / rail 贯穿光束
  // dmg = 每发相对枪械基础伤害的倍率
  const WEAPONS = {
    rifle:   { name: '突击步枪', short: '枪', desc: '均衡，什么都能打', kind: 'bullet', dmg: 1, interval: 0.34, speed: 1500, pellets: 1, cone: 0, pierce: 0 },
    shotgun: { name: '霰弹枪', short: '霰', desc: '一次 6 发扇形散射，射程短，专打贴近的怪', kind: 'bullet', dmg: 1.0, interval: 0.75, speed: 1300, pellets: 6, cone: 0.55, pierce: 0, range: 700 },
    sniper:  { name: '狙击枪', short: '狙', desc: '单发高伤、自带穿透 4，有精英先打精英', kind: 'bullet', dmg: 3.3, interval: 0.8, speed: 2600, pellets: 1, cone: 0, pierce: 4, target: 'big' },
    gatling: { name: '加特林', short: '加', desc: '极快、低伤、有散布', kind: 'bullet', dmg: 0.42, interval: 0.09, speed: 1600, pellets: 1, cone: 0, jitter: 0.12, pierce: 0 },
    flamer:  { name: '喷火器', short: '喷', desc: '近距离持续火焰，一片一片烧；打不到飞行尸', kind: 'flame', dmg: 0.55, interval: 0.1, range: 480, cone: 0.34 },
    railgun: { name: '电磁炮', short: '轨', desc: '蓄力后发射贯穿整条直线的光束', kind: 'rail', dmg: 1.0, interval: 1.8, width: 26 },
  };

  // 载具：带 1 辆进战斗，冷却好了自动出击。dmg 是相对当前波怪物血量的倍率
  const VEHICLES = {
    apc:  { name: '装甲车',     desc: '沿一列冲上去，撞伤并推开僵尸', cd: 9, dmg: 1.1 },
    heli: { name: '武装直升机', desc: '出动 6 秒，盘旋扫射附近的怪', cd: 14, dur: 6, dmg: 0.12, interval: 0.1 },
    tank: { name: '坦克',       desc: '每 3 秒朝血最多的怪打一发重炮', cd: 3, dmg: 1.2, r: 90 },
  };

  // 局外加成（实验室、城防、装备汇总后交给战斗）
  function defaultBonus() {
    return {
      dmg: 1, crit: 0, el: {}, vs: {}, wall: 1, armor: 1, regen: 0, turrets: 0, mines: 0,
      rerolls: 0, luck: 0, xp: 1, coin: 1, slots: 5, startSkill: false, skillEff: [],
      medkit: 0, startPicks: 0, firstGreen: false, planes: 0, gunMul: 1, vehMul: 1, vehCd: 1, convoy: 1,
    };
  }
  // 攻城：城防照样生效（城墙血量 = 车队血量，炮塔装在车头，地雷抛在车前），出战的载具再给车队加血（convoy）
  function attackBonus(B) {
    return Object.assign({}, B, { wall: B.wall * (B.convoy || 1) });
  }

  // 难度：1~10 档，或自定义倍率。奖励倍率由三项倍率算出来
  function rewardOf(hp, count, wall) {
    return Math.max(0.2, Math.pow(hp, 0.55) * Math.pow(count, 0.6) / Math.pow(wall, 0.4));
  }
  function presetDiff(level) {
    const hp = 0.85 * Math.pow(1.24, level - 1);
    const count = 1 + 0.05 * (level - 1);
    const wall = 1;
    return { level, hp, count, wall, reward: rewardOf(hp, count, wall) };
  }
  function customDiff(hp, count, wall) {
    return { level: 0, hp, count, wall, reward: rewardOf(hp, count, wall) };
  }

  // 自动选卡的流派：偏好的技能
  const BUILDS = {
    balanced: { name: '均衡',   skills: [] },
    gun:      { name: '枪械流', skills: ['gun', 'drone', 'lance'] },
    boom:     { name: '爆炸流', skills: ['thermo', 'air', 'gun'] },
    elem:     { name: '电冰流', skills: ['lance', 'ice', 'drone'] },
  };

  const DATA = { SKILLS, CARDS, EVOS, LEARN, FALLBACK, RARITY, GOLD, ENEMIES, STRUCTS, ATTACK, attackBonus, TERRAIN, BUILDS, WEAPONS, VEHICLES, baseStats, defaultBonus, presetDiff, customDiff, WAVES: 20 };
  if (typeof module !== 'undefined' && module.exports) module.exports = DATA;
  root.ZD_DATA = DATA;
})(typeof window !== 'undefined' ? window : globalThis);

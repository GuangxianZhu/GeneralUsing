// 数据表：技能、卡牌、怪物、难度。改平衡只改这里。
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
      gun:    { dmg: 30, interval: 0.34, burst: 1, spread: 1, pierce: 0, crit: 0.08, critMul: 2.2, split: 0, splitDmg: 0.5, speed: 1500 },
      lance:  { dmg: 110, cd: 3.2, count: 1, stun: 0.6, width: 24 },
      air:    { dmg: 70, cd: 6.5, bombs: 6, radius: 80, planes: 1 },
      thermo: { dmg: 140, cd: 2.8, radius: 95, fireDps: 45, fireTime: 3, shells: 1 },
      ice:    { dmg: 70, cd: 4.2, radius: 115, freeze: 1.2, count: 1 },
      drone:  { dmg: 24, interval: 0.32, count: 1 },
    };
  }

  // rare = 紫卡（机制类，权重低）
  const CARDS = [
    { id: 'gun_dmg',       skill: 'gun', name: '子弹伤害', desc: '枪械伤害 +35%',              max: 6, apply: s => { s.gun.dmg *= 1.35; } },
    { id: 'gun_rate',      skill: 'gun', name: '射速提升', desc: '射击间隔 -18%',              max: 4, apply: s => { s.gun.interval *= 0.82; } },
    { id: 'gun_burst',     skill: 'gun', name: '连发',     desc: '每轮多打 1 发',              max: 3, rare: true, apply: s => { s.gun.burst += 1; } },
    { id: 'gun_spread',    skill: 'gun', name: '齐射',     desc: '每发并排多 2 颗子弹',        max: 2, rare: true, apply: s => { s.gun.spread += 2; } },
    { id: 'gun_pierce',    skill: 'gun', name: '穿透',     desc: '子弹穿透 +1',                max: 3, apply: s => { s.gun.pierce += 1; } },
    { id: 'gun_crit',      skill: 'gun', name: '暴击',     desc: '暴击率 +12%',                max: 3, apply: s => { s.gun.crit += 0.12; } },
    { id: 'gun_split',     skill: 'gun', name: '分裂子弹', desc: '子弹命中怪物后释放 2 个次级子弹', max: 1, rare: true, apply: s => { s.gun.split = 2; } },
    { id: 'gun_split_n',   skill: 'gun', name: '分裂四射', desc: '次级子弹 +2',                max: 1, rare: true, req: 'gun_split', apply: s => { s.gun.split += 2; } },
    { id: 'gun_split_dmg', skill: 'gun', name: '分裂增伤', desc: '次级子弹伤害 +60%',          max: 2, req: 'gun_split', apply: s => { s.gun.splitDmg *= 1.6; } },

    { id: 'lance_dmg',  skill: 'lance', name: '电磁增伤', desc: '电磁穿刺伤害 +45%', max: 5, apply: s => { s.lance.dmg *= 1.45; } },
    { id: 'lance_n',    skill: 'lance', name: '电磁分流', desc: '电矛数量 +1',       max: 3, rare: true, apply: s => { s.lance.count += 1; } },
    { id: 'lance_cd',   skill: 'lance', name: '电磁充能', desc: '冷却 -15%',         max: 3, apply: s => { s.lance.cd *= 0.85; } },
    { id: 'lance_stun', skill: 'lance', name: '麻痹延长', desc: '麻痹时间 +0.4 秒',  max: 2, apply: s => { s.lance.stun += 0.4; } },

    { id: 'air_dmg',   skill: 'air', name: '重磅炸弹', desc: '轰炸伤害 +45%', max: 5, apply: s => { s.air.dmg *= 1.45; } },
    { id: 'air_bombs', skill: 'air', name: '密集投弹', desc: '炸弹数 +3',     max: 3, apply: s => { s.air.bombs += 3; } },
    { id: 'air_cd',    skill: 'air', name: '快速出动', desc: '冷却 -15%',     max: 3, apply: s => { s.air.cd *= 0.85; } },
    { id: 'air_plane', skill: 'air', name: '双机编队', desc: '每次出动 2 架', max: 1, rare: true, apply: s => { s.air.planes += 1; } },

    { id: 'th_dmg',  skill: 'thermo', name: '温压增伤', desc: '爆炸伤害 +45%',     max: 5, apply: s => { s.thermo.dmg *= 1.45; } },
    { id: 'th_r',    skill: 'thermo', name: '爆炸扩散', desc: '爆炸范围 +20%',     max: 3, apply: s => { s.thermo.radius *= 1.2; } },
    { id: 'th_fire', skill: 'thermo', name: '燃油强化', desc: '燃烧区伤害 +60%',   max: 3, apply: s => { s.thermo.fireDps *= 1.6; } },
    { id: 'th_cd',   skill: 'thermo', name: '快速装填', desc: '冷却 -15%',         max: 3, apply: s => { s.thermo.cd *= 0.85; } },
    { id: 'th_n',    skill: 'thermo', name: '温压连射', desc: '每次多发射 1 枚',   max: 2, rare: true, apply: s => { s.thermo.shells += 1; } },

    { id: 'ice_dmg',    skill: 'ice', name: '冰爆增伤', desc: '冰爆伤害 +45%',    max: 5, apply: s => { s.ice.dmg *= 1.45; } },
    { id: 'ice_r',      skill: 'ice', name: '寒潮扩散', desc: '冰爆范围 +20%',    max: 3, apply: s => { s.ice.radius *= 1.2; } },
    { id: 'ice_freeze', skill: 'ice', name: '深度冻结', desc: '冻结时间 +0.5 秒', max: 2, apply: s => { s.ice.freeze += 0.5; } },
    { id: 'ice_cd',     skill: 'ice', name: '急速制冷', desc: '冷却 -15%',        max: 3, apply: s => { s.ice.cd *= 0.85; } },
    { id: 'ice_n',      skill: 'ice', name: '多点冰爆', desc: '冰爆数量 +1',      max: 2, rare: true, apply: s => { s.ice.count += 1; } },

    { id: 'drone_n',    skill: 'drone', name: '无人机群', desc: '无人机 +1',     max: 3, rare: true, apply: s => { s.drone.count += 1; } },
    { id: 'drone_dmg',  skill: 'drone', name: '激光增幅', desc: '激光伤害 +45%', max: 5, apply: s => { s.drone.dmg *= 1.45; } },
    { id: 'drone_rate', skill: 'drone', name: '高频激光', desc: '射击间隔 -18%', max: 3, apply: s => { s.drone.interval *= 0.82; } },
  ];

  // 学习新技能的卡（枪开局就有）
  for (const k of Object.keys(SKILLS)) {
    if (k === 'gun') continue;
    CARDS.push({ id: 'learn_' + k, skill: k, learn: true, name: SKILLS[k].name, desc: '学习' + SKILLS[k].name + '：' + SKILLS[k].desc, max: 1 });
  }

  // 卡池抽空时的保底卡
  const FALLBACK = [
    { id: 'repair', skill: null, name: '城墙修复', desc: '城墙回复 20% 血量', max: 999 },
    { id: 'gold',   skill: null, name: '战地补给', desc: '金币 +40（受奖励倍率加成）', max: 999 },
  ];

  // res: 受到该类型伤害的倍率。0 = 免疫
  const ENEMIES = {
    walker: { name: '行尸',     hp: 60,  speed: 52,  r: 18, xp: 1, coin: 1, atk: 18, atkCd: 1.0, color: '#6f8f55', res: {} },
    runner: { name: '疾跑者',   hp: 34,  speed: 105, r: 13, xp: 1, coin: 1, atk: 10, atkCd: 0.7, color: '#c9a83a', res: { ice: 1.5 } },
    shield: { name: '持盾僵尸', hp: 150, speed: 38,  r: 21, xp: 2, coin: 2, atk: 30, atkCd: 1.2, color: '#7d8794', res: { ballistic: 0.3, burn: 0, fire: 0.6, electric: 1.5 } },
  };

  // 难度：1~10 档，或自定义倍率。奖励倍率由三项倍率算出来
  function rewardOf(hp, count, wall) {
    return Math.max(0.2, Math.pow(hp, 0.55) * Math.pow(count, 0.6) / Math.pow(wall, 0.4));
  }
  function presetDiff(level) {
    const hp = 0.85 * Math.pow(1.2, level - 1);
    const count = 1 + 0.05 * (level - 1);
    const wall = 1;
    return { level, hp, count, wall, reward: rewardOf(hp, count, wall) };
  }
  function customDiff(hp, count, wall) {
    return { level: 0, hp, count, wall, reward: rewardOf(hp, count, wall) };
  }

  const DATA = { SKILLS, CARDS, FALLBACK, ENEMIES, baseStats, presetDiff, customDiff, WAVES: 20 };
  if (typeof module !== 'undefined' && module.exports) module.exports = DATA;
  root.ZD_DATA = DATA;
})(typeof window !== 'undefined' ? window : globalThis);

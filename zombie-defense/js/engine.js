// 游戏逻辑（不碰 DOM，Node 里也能跑，用来做平衡模拟）
(function (root) {
  'use strict';
  const DATA = root.ZD_DATA || (typeof require !== 'undefined' ? require('./data.js') : null);
  const { CARDS, EVOS, LEARN, FALLBACK, RARITY, GOLD, ENEMIES, BUILDS, TERRAIN, WEAPONS, VEHICLES } = DATA;
  const ALL_CARDS = CARDS.concat(LEARN, EVOS);

  const W = 720;
  const CELL = 80;
  const TOP_PAD = 240;          // 网格向上多留的空间（僵尸从屏幕外刷出来）
  const MAX_NUMS = 180;         // 同时显示的伤害数字上限
  const PAD_ORDER = { 5: [2, 1, 3, 0, 4], 6: [2, 3, 1, 4, 0, 5] }; // 技能位顺序：枪在中间
  const WAVE_LEN = 14;          // 每波最长秒数
  const SPAWN_SPAN = 10;        // 每波在多少秒内刷完
  const CROWD = 2.5;            // 小怪数量倍数（血量、经验、金币、攻击同比例除掉，总量不变，画面更多怪）
  const RANGE = 760;            // 武器射程：城墙往上这么远以内的僵尸才会被瞄准，上面是尸潮逼近区

  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function fmtNum(n) {
    if (n < 1000) return String(Math.max(1, Math.round(n)));
    if (n < 1e6) return (n / 1000).toFixed(n < 1e4 ? 1 : 0) + 'K';
    return (n / 1e6).toFixed(1) + 'M';
  }

  class Game {
    constructor(opt) {
      opt = opt || {};
      this.W = W;
      this.diff = opt.diff || DATA.presetDiff(3);
      this.rand = mulberry32(opt.seed || ((Math.random() * 1e9) | 0));
      this.showNumbers = opt.showNumbers !== false;
      this.stress = !!opt.stress;
      this.opt = { diff: this.diff, B: opt.B, waves: opt.waves, terrain: opt.terrain, special: opt.special, startSkill: opt.startSkill, ctx: opt.ctx,
        weapon: opt.weapon, vehicle: opt.vehicle, endless: opt.endless, specials: opt.specials, mods: opt.mods };
      this.ctx = opt.ctx || null;    // 界面用：这局是哪个据点
      this.B = Object.assign(DATA.defaultBonus(), opt.B || {});
      this.endless = !!opt.endless;   // 无尽深渊：没有最后一波
      this.waves = this.endless ? 9999 : (opt.waves || DATA.WAVES);
      this.terrain = TERRAIN[opt.terrain] ? opt.terrain : 'plain';
      const T = TERRAIN[this.terrain];
      this.T = { range: T.range || 1, speed: T.speed || 1, el: Object.assign({}, T.el || {}), road: T.road || [40, W - 40], freeze: T.freeze || 0, specialMul: T.special || 1, barrels: T.barrels || 0 };
      // 轮回词条
      const md = this.mods = Object.assign({ speed: 1, range: 1, count: 1, hp: 1, elite: 1, el: {} }, opt.mods || {});
      this.T.speed *= md.speed; this.T.range *= md.range;
      for (const k in md.el) this.T.el[k] = (this.T.el[k] || 1) * md.el[k];
      this.special = opt.special || null;
      this.specials = opt.specials || [];
      this.weaponId = WEAPONS[opt.weapon] ? opt.weapon : 'rifle';
      this.weapon = WEAPONS[this.weaponId];
      this.vehicle = VEHICLES[opt.vehicle] ? { id: opt.vehicle, def: VEHICLES[opt.vehicle], t: VEHICLES[opt.vehicle].cd * 0.5, run: null, active: 0, x: 0, y: 0, shotT: 0, aim: -Math.PI / 2 } : null;
      this.barrels = [];
      this.flameT = 0; this.flameAng = -Math.PI / 2; this.big = null;
      this.luck = (opt.luck || 0) + this.B.luck;   // 幸运：提高蓝卡以上的出现概率
      this.maxSlots = this.B.slots;
      this.rerolls = this.B.rerolls;
      this.xpMult = this.B.xp / this.diff.count * (this.waves < DATA.WAVES ? 1.5 : 1);
      this.setHeight(opt.H || 1280);

      this.S = DATA.baseStats();
      for (const e of this.B.skillEff) this.applyEff(e, 1);
      this.S.gun.crit += this.B.crit;
      this.S.ice.freeze += this.T.freeze;
      this.S.air.planes += this.B.planes;
      // 主武器：射速、弹速、穿透以武器为底，伤害吃武器等级和星级
      this.S.gun.interval = this.weapon.interval;
      this.S.gun.speed = this.weapon.speed || 1500;
      this.S.gun.pierce += this.weapon.pierce || 0;
      this.S.gun.dmg *= this.B.gunMul;
      this.mines = []; this.turretT = 0;
      this.elitesKilled = 0; this.bossKilled = 0;
      this.killsByType = {}; this.goldPicks = 0; this.evoPicks = 0;
      this.medkitUsed = false;
      this.firstPickMin = this.B.firstGreen ? 1 : 0;   // 雷达站：第一次升级选卡至少绿色
      this.cardLv = {};
      this.owned = ['gun'];
      this.uid = 1;
      this.enemies = [];
      this.bullets = [];
      this.nums = new Array(MAX_NUMS);
      for (let i = 0; i < MAX_NUMS; i++) this.nums[i] = { t: 0, x: 0, y: 0, s: '', style: 0 };
      this.numIdx = 0;
      this.fx = { lances: [], booms: [], fires: [], planes: [], lasers: [], shells: [], bombs: [], ices: [], echoes: [] };
      this.cd = { lance: 1, air: 2, thermo: 1, ice: 1.5 };
      this.gunT = 0; this.burstLeft = 0; this.burstT = 0;
      this.droneT = [0, 0, 0, 0]; this.droneA = 0;
      this.level = 1; this.xp = 0; this.pickQueue = []; this.cards = null;  // pickQueue: 每次待选卡的最低品质
      this.wallMax = Math.round(4300 * this.diff.wall * this.B.wall); this.wallHp = this.wallMax;
      this.kills = 0; this.coins = 0; this.time = 0;
      this.state = 'run';   // run | choose | win | lose
      this.shake = 0;
      this.dmgBySkill = {};
      // 画面用：vis 由渲染器打开；dead 收集本帧死掉的怪，shotT 最近一次开枪的时间
      this.vis = false; this.dead = []; this.shotT = -1; this.shots = 0; this.turretAim = []; this.turretShotT = -1;
      this.front = null;

      if (opt.startSkill && this.B.startSkill && DATA.SKILLS[opt.startSkill] && opt.startSkill !== 'gun') {
        this.owned.push(opt.startSkill);
        this.cardLv['learn_' + opt.startSkill] = 1;
      }
      if (this.stress) this.setupStress();
      else {
        this.startWave(1);
        for (let i = 0; i < this.B.startPicks; i++) this.pickQueue.push(2);   // 空投箱：开局送蓝卡
      }
    }

    setHeight(H) {
      this.H = H;
      this.wallY = H - 270;          // 僵尸停在这条线攻击城墙
      this.heroX = W / 2;
      this.heroY = H - 140;
      this.padY = this.wallY + 42;
      this.targetY = Math.max(90, this.wallY - RANGE * (this.T ? this.T.range : 1));
      this.cols = Math.ceil(W / CELL);
      this.rows = Math.ceil((H + TOP_PAD) / CELL);
      this.grid = [];
      for (let i = 0; i < this.cols * this.rows; i++) this.grid.push([]);
    }

    // 第 i 个技能位（按格子从左到右）的 x
    slotX(i) { return (W / this.maxSlots) * (i + 0.5); }
    padX(skill) {
      const i = this.owned.indexOf(skill);
      return this.slotX(PAD_ORDER[this.maxSlots][i]);
    }
    // 炮塔放在技能位之间的空隙里
    turretX(i) { const n = this.maxSlots, k = [1, n - 1, 2, n - 2][i]; return (W / n) * k; }

    need() { return 4 + 3 * this.level; }
    get pendingPicks() { return this.pickQueue.length; }

    // ---------- 波次 ----------
    waveHp(w) {
      const base = 1 + 0.15 * (w - 1) + 0.008 * (w - 1) * (w - 1);
      return this.endless && w > 5 ? base * Math.pow(1.3, w - 5) : base;   // 深渊 5 波以后血量每波再 ×1.3
    }

    // 10 波的据点按 20 波的节奏压缩：第 w 波相当于第 ew 波
    ew(w) { return this.endless ? w : w * DATA.WAVES / this.waves; }
    specialAt(w) { return this.endless ? (this.specials.length ? this.specials[w % this.specials.length] : null) : this.special; }

    startWave(w) {
      this.wave = w; this.waveT = 0;
      const ew = this.ew(w);
      const ec = Math.min(ew, 24);   // 数量到第 24 波封顶，再往后只涨血
      const n = Math.round((6 + 2.6 * ec + 0.09 * ec * ec) * this.diff.count * this.mods.count * CROWD);
      const sp = this.specialAt(w);
      const list = [];
      const mix = [
        ['shield', ew >= 5 ? (ew >= 8 ? 0.22 : 0.15) : 0],
        ['runner', ew >= 3 ? 0.22 : 0],
        ['flyer', ew >= 6 ? 0.12 : 0],
        ['bloater', ew >= 9 ? 0.1 : 0],
      ];
      for (let i = 0; i < n; i++) {
        let r = this.rand(), type = 'walker';
        for (const [t, p] of mix) { if (r < p) { type = t; break; } r -= p; }
        list.push({ t: (i / n) * SPAWN_SPAN + this.rand() * 0.8, type, elite: false, boss: false });
      }
      const types = ew >= 10 ? ['walker', 'runner', 'shield', 'bloater'] : ['walker', 'runner', 'shield'];
      const eliteAt = this.waves / 4;   // 20 波：5/10/15 波；10 波：5 波和最后一波
      const last = w === this.waves;
      let k = 0;
      if (this.endless) k = w % 5 === 0 ? 1 + Math.floor(w / 10) : 0;
      else if ((this.waves >= 20 && w % 5 === 0 && !last) || (this.waves < 20 && (w === Math.round(this.waves / 2) || last))) k = this.waves >= 20 ? w / eliteAt : (last ? 2 : 1);
      k = Math.round(k * this.mods.elite);
      for (let i = 0; i < k; i++) list.push({ t: 4 + i * 1.5, type: types[(this.rand() * types.length) | 0], elite: true, boss: false });
      // 区域特色怪：疯狗成群
      if (sp === 'dog' && w >= 2) {
        const packs = 1 + Math.floor(ew / 6);
        for (let p = 0; p < packs; p++) {
          const t = 1 + this.rand() * (SPAWN_SPAN - 1), x = this.T.road[0] + 30 + this.rand() * (this.T.road[1] - this.T.road[0] - 60);
          const size = 4 + ((this.rand() * 3) | 0);
          for (let i = 0; i < size; i++) list.push({ t: t + i * 0.08, type: 'dog', elite: false, boss: false, x: x + (this.rand() - 0.5) * 60 });
        }
      }
      // 撞车尸：成组冲刺
      if (sp === 'rammer' && w >= 2) {
        const groups = Math.round((1 + ew / 7) * this.diff.count);
        for (let g = 0; g < groups; g++) {
          const t = 1 + this.rand() * (SPAWN_SPAN - 1), size = 2 + ((this.rand() * 2) | 0);
          for (let i = 0; i < size; i++) list.push({ t: t + i * 0.4, type: 'rammer', elite: false, boss: false });
        }
      }
      // 水鬼：从场地中段冒出来
      if (sp === 'drowner' && w >= 2) {
        const n = Math.round((2 + ew * 0.5) * this.T.specialMul * this.diff.count);
        for (let i = 0; i < n; i++) list.push({ t: this.rand() * SPAWN_SPAN, type: 'drowner', elite: false, boss: false, mid: true });
      }
      // 毒尸
      if (sp === 'toxic' && w >= 2) {
        const m = Math.round((2 + ec * 0.45) * this.diff.count);
        for (let i = 0; i < m; i++) list.push({ t: this.rand() * SPAWN_SPAN, type: 'toxic', elite: false, boss: false });
      }
      // 狙击尸 + 成群飞行尸
      if (sp === 'spitter' && w >= 2) {
        const m = Math.round((1 + ec * 0.25) * this.diff.count);
        for (let i = 0; i < m; i++) list.push({ t: this.rand() * SPAWN_SPAN, type: 'spitter', elite: false, boss: false });
        const f = Math.round((3 + ec * 0.6) * this.diff.count * CROWD);
        const t0 = 2 + this.rand() * 5;
        for (let i = 0; i < f; i++) list.push({ t: t0 + i * 0.05, type: 'flyer', elite: false, boss: false });
      }
      if ((last && this.waves >= 20) || (this.endless && w % 10 === 0)) {
        list.push({ t: 3, type: 'shield', elite: true, boss: true });
        list.push({ t: 6, type: 'walker', elite: true, boss: false });
        list.push({ t: 7, type: 'runner', elite: true, boss: false });
      }
      list.sort((a, b) => a.t - b.t);
      this.spawnList = list; this.spawnIdx = 0;
      // 化工厂：开局在场地中段放油桶
      if (w === 1 && this.T.barrels) {
        const [L, R] = this.T.road;
        for (let i = 0; i < this.T.barrels; i++) this.barrels.push({ x: L + 40 + this.rand() * (R - L - 80), y: this.targetY + 60 + this.rand() * Math.max(60, this.wallY - this.targetY - 300) });
      }
      // 地雷：每波开局在墙前铺一排
      this.mines = [];
      for (let i = 0; i < this.B.mines; i++) {
        const [L, R] = this.T.road;
        this.mines.push({ x: L + (i + 0.5) * (R - L) / this.B.mines, y: this.wallY - 120 - this.rand() * 60 });
      }
    }

    makeEnemy(type, elite, boss, x) {
      const d = ENEMIES[type];
      const w = this.ew(this.wave || 1);
      // 难度血量倍率在前 8 波逐步生效，前期先让你升起级来
      const dHp = 1 + (this.diff.hp - 1) * Math.min(1, w / 8);
      const hpMul = this.waveHp(w) * dHp * this.mods.hp * (boss ? (this.endless ? 30 : 70) : elite ? 14 : 1);
      const cd = boss || elite || d.solo ? 1 : CROWD;
      const e = {
        uid: this.uid++, type, def: d, elite, boss,
        x: x !== undefined ? Math.max(this.T.road[0], Math.min(this.T.road[1], x)) : this.T.road[0] + this.rand() * (this.T.road[1] - this.T.road[0]),
        y: -30 - this.rand() * 50,
        hp: d.hp * hpMul / cd, maxHp: d.hp * hpMul / cd,
        r: d.r * (boss ? 2.6 : elite ? 1.7 : 1),
        speed: d.speed * (boss ? 0.5 : elite ? 0.75 : 1) * (0.9 + this.rand() * 0.2) * this.T.speed,
        xp: d.xp * (boss ? 40 : elite ? 12 : 1) / cd,
        coin: d.coin * (boss ? 60 : elite ? 15 : 1) / cd,
        atk: d.atk * (boss ? 8 : elite ? 3 : 1) / cd,
        atkCd: d.atkCd, atkT: 0.3,
        stunT: 0, frozenT: 0, slowT: 0, alive: true, fly: !!d.fly,
      };
      return e;
    }

    spawn(type, elite, boss, x, mid) {
      const e = this.makeEnemy(type, elite, boss, x);
      if (mid) {
        // 从路边的水里冒出来
        const [L, R] = this.T.road;
        e.x = this.rand() < 0.5 ? L + 15 + this.rand() * 40 : R - 15 - this.rand() * 40;
        e.y = this.targetY + 60 + this.rand() * Math.max(40, this.wallY - this.targetY - 280);
        this.fx.booms.push({ x: e.x, y: e.y, r: 36, t: 0, T: 0.5, c: '#5fb8d8' });
      }
      this.enemies.push(e);
      return e;
    }

    setupStress() {
      this.wave = 12;
      this.owned = ['gun', 'lance', 'thermo', 'ice', 'drone'];
      const lv = ['gun_dmg', 'gun_rate', 'gun_burst', 'gun_split', 'gun_split_n', 'gun_spread', 'lance_n', 'lance_n', 'th_n', 'drone_n', 'drone_n', 'ice_n'];
      for (const id of lv) { const c = CARDS.find(c => c.id === id); this.applyDef(c, 1); this.cardLv[id] = (this.cardLv[id] || 0) + 1; }
      this.S.gun.boom = true; this.S.thermo.evo = true;
      this.spawnList = []; this.spawnIdx = 0;
    }

    // ---------- 主更新 ----------
    update(dt) {
      if (this.state !== 'run') return;
      this.time += dt; this.waveT += dt;
      if (this.shake > 0) this.shake = Math.max(0, this.shake - dt * 30);

      // 刷怪
      if (this.stress) {
        let alive = 0;
        for (const e of this.enemies) if (e.alive) alive++;
        for (let i = alive; i < 300; i++) {
          const e = this.spawn(['walker', 'runner', 'shield', 'flyer', 'bloater'][(this.rand() * 5) | 0], false, false);
          e.y = -100 + this.rand() * this.wallY * 0.75;
        }
      } else {
        const L = this.spawnList;
        while (this.spawnIdx < L.length && L[this.spawnIdx].t <= this.waveT) {
          const s = L[this.spawnIdx++];
          this.spawn(s.type, s.elite, s.boss, s.x, s.mid);
        }
      }

      this.updateEnemies(dt);
      if (this.B.regen > 0) this.wallHp = Math.min(this.wallMax, this.wallHp + this.wallMax * this.B.regen * dt);
      if (this.B.medkit && !this.medkitUsed && this.wallHp > 0 && this.wallHp < this.wallMax * 0.4) {
        this.medkitUsed = true;
        this.wallHp = Math.min(this.wallMax, this.wallHp + this.wallMax * 0.3);
        this.fx.booms.push({ x: W / 2, y: this.wallY + 40, r: 260, t: 0, T: 0.8, c: '#6fe08a' });
      }
      this.buildGrid();
      this.findFront();
      this.updateMines();
      this.updateGun(dt);
      this.updateTurrets(dt);
      this.updateVehicle(dt);
      this.updateSkills(dt);
      this.updateBullets(dt);
      this.updateFx(dt);
      this.updateNums(dt);

      // 升级
      while (this.xp >= this.need()) { this.xp -= this.need(); this.level++; this.pickQueue.push(this.firstPickMin); this.firstPickMin = 0; }

      // 胜负与波次
      if (this.wallHp <= 0) { this.wallHp = 0; this.state = 'lose'; return; }
      if (!this.stress) {
        let alive = 0;
        for (const e of this.enemies) if (e.alive) alive++;
        const spawnDone = this.spawnIdx >= this.spawnList.length;
        if (this.wave >= this.waves) {
          if (spawnDone && alive === 0) { this.state = 'win'; return; }
        } else if (this.waveT >= WAVE_LEN || (spawnDone && alive === 0 && this.waveT > 2)) {
          this.startWave(this.wave + 1);
        }
      }

      if (this.pickQueue.length) {
        this.cards = this.rollCards(this.pickQueue[0]);
        this.state = 'choose';
      }
    }

    updateEnemies(dt) {
      const E = this.enemies;
      let j = 0;
      for (let i = 0; i < E.length; i++) {
        const e = E[i];
        if (!e.alive) continue;
        E[j++] = e;
        if (e.stunT > 0) e.stunT -= dt;
        if (e.frozenT > 0) e.frozenT -= dt;
        if (e.slowT > 0) e.slowT -= dt;
        if (e.ccImm > 0) e.ccImm -= dt;
        const held = e.stunT > 0 || e.frozenT > 0;
        // 韧性：累计被控 3 秒后，3 秒内免疫麻痹和冻结
        if (held && (e.ccAcc = (e.ccAcc || 0) + dt) >= 3) { e.stunT = 0; e.frozenT = 0; e.ccAcc = 0; e.ccImm = 3; }
        if (e.def.ranged && e.stopAt === undefined) e.stopAt = this.targetY + 30 + this.rand() * 140;
        const stopY = e.def.ranged ? Math.min(e.stopAt, this.wallY - e.r) : this.wallY - e.r * 0.6;
        if (e.def.ram && !held && e.y > this.targetY - 40) e.charging = true;
        if (e.y < stopY) {
          if (!held) {
            // 冲刺中的撞车尸被减速就冲不起来
            const mul = e.charging ? (e.slowT > 0 ? 0.5 : 4.5) : (e.slowT > 0 ? 0.5 : 1);
            e.y += e.speed * mul * dt;
            if (e.y > stopY) e.y = stopY;
          }
        } else if (e.def.ram) {
          // 撞墙自爆
          e.alive = false; e.lastDmg = 'ram';
          if (this.vis && this.dead.length < 200) this.dead.push(e);
          if (!this.stress) { this.wallHp -= e.atk * this.B.armor; this.shake = 10; }
          this.fx.booms.push({ x: e.x, y: e.y, r: 70, t: 0, T: 0.45, c: '#ff5a3a' });
          continue;
        } else if (!held) {
          e.atkT -= dt;
          if (e.atkT <= 0) {
            e.atkT = e.atkCd;
            if (!this.stress) { this.wallHp -= e.atk * this.B.armor; this.shake = Math.min(8, this.shake + (e.boss ? 8 : 2)); }
            if (e.def.ranged && this.fx.lasers.length < 120) this.fx.lasers.push({ x1: e.x, y1: e.y, x2: e.x + (this.rand() - 0.5) * 80, y2: this.wallY + 10, t: 0, T: 0.2, c: '#e0b070' });
          }
        }
      }
      E.length = j;
    }

    buildGrid() {
      const G = this.grid;
      for (let i = 0; i < G.length; i++) G[i].length = 0;
      for (const e of this.enemies) {
        if (!e.alive) continue;
        G[this.cellIdx(e.x, e.y)].push(e);
      }
    }

    cellIdx(x, y) {
      let cx = Math.floor(x / CELL), cy = Math.floor((y + TOP_PAD) / CELL);
      if (cx < 0) cx = 0; else if (cx >= this.cols) cx = this.cols - 1;
      if (cy < 0) cy = 0; else if (cy >= this.rows) cy = this.rows - 1;
      return cy * this.cols + cx;
    }

    // 圆形范围查询
    query(x, y, r, fn) {
      const rr = r + 50;
      let x0 = Math.floor((x - rr) / CELL), x1 = Math.floor((x + rr) / CELL);
      let y0 = Math.floor((y - rr + TOP_PAD) / CELL), y1 = Math.floor((y + rr + TOP_PAD) / CELL);
      if (x0 < 0) x0 = 0; if (x1 >= this.cols) x1 = this.cols - 1;
      if (y0 < 0) y0 = 0; if (y1 >= this.rows) y1 = this.rows - 1;
      for (let cy = y0; cy <= y1; cy++) {
        for (let cx = x0; cx <= x1; cx++) {
          const cell = this.grid[cy * this.cols + cx];
          for (let k = 0; k < cell.length; k++) {
            const e = cell[k];
            if (!e.alive) continue;
            const dx = e.x - x, dy = e.y - y, R = r + e.r;
            if (dx * dx + dy * dy <= R * R) fn(e);
          }
        }
      }
    }

    findFront() {
      let best = null, bs = -1e9, big = null;
      for (const e of this.enemies) {
        if (!e.alive || e.y < this.targetY) continue;
        const s = e.y - Math.abs(e.x - this.heroX) * 0.15;
        if (s > bs) { bs = s; best = e; }
        if (!big || e.hp > big.hp) big = e;
      }
      this.front = best; this.big = big;
    }

    // 随机挑一个偏前排的目标（三选一取最靠前）
    pickTarget(ground) {
      const E = this.enemies;
      if (!E.length) return null;
      let best = null;
      for (let k = 0; k < 3; k++) {
        for (let tries = 0; tries < 4; tries++) {
          const e = E[(this.rand() * E.length) | 0];
          if (e.alive && e.y > this.targetY && !(ground && e.fly)) { if (!best || e.y > best.y) best = e; break; }
        }
      }
      return best || (this.front && this.front.alive ? this.front : null);
    }

    // 控制：免疫期内无效，精英减半
    cc(e, field, dur) {
      if (e.ccImm > 0) return;
      if (e.elite) dur *= 0.5;
      if (e[field] < dur) e[field] = dur;
    }

    // ---------- 伤害 ----------
    damage(e, d, type, crit, src) {
      if (!e.alive) return;
      const res = e.def.res[type];
      if (res !== undefined) d *= res;
      d *= this.B.dmg * (this.B.el[type] || 1) * (this.T.el[type] || 1) * (this.B.vs[e.type] || 1);
      if (d <= 0) return;
      if (e.frozenT > 0 && this.S.ice.evo) d *= 1.6;
      e.hp -= d;
      e.hitT = this.time; e.lastDmg = type;
      this.dmgBySkill[src] = (this.dmgBySkill[src] || 0) + d;
      if (this.showNumbers) this.addNum(e.x + (this.rand() - 0.5) * e.r, e.y - e.r * 0.5, d, crit ? 1 : (type === 'burn' ? 2 : 0));
      if (e.hp <= 0) this.kill(e);
    }

    kill(e) {
      e.alive = false;
      if (this.vis && this.dead.length < 200) this.dead.push(e);
      this.kills++;
      this.killsByType[e.type] = (this.killsByType[e.type] || 0) + 1;
      if (!this.stress) this.xp += e.xp * this.xpMult;
      this.coins += e.coin * this.diff.reward * this.B.coin;
      if (e.boss) { this.pickQueue.push(3, 3); this.bossKilled++; } else if (e.elite) { this.pickQueue.push(2); this.elitesKilled++; }
      if (e.elite) this.fx.booms.push({ x: e.x, y: e.y, r: e.r * 2.2, t: 0, T: 0.5, c: '#ffd27a' });
      if (e.def.toxic) {
        this.fx.booms.push({ x: e.x, y: e.y, r: 60, t: 0, T: 1.2, c: '#7fd43a' });
        if (e.y > this.wallY - 170 && !this.stress) { this.wallHp -= e.def.toxic * this.B.armor; this.shake = Math.min(8, this.shake + 3); }
      }
    }

    addNum(x, y, d, style) {
      const n = this.nums[this.numIdx];
      this.numIdx = (this.numIdx + 1) % MAX_NUMS;
      n.t = style === 1 ? 0.9 : 0.6; n.T = n.t; n.x = x; n.y = y; n.s = fmtNum(d); n.style = style;
    }

    updateNums(dt) {
      for (const n of this.nums) if (n.t > 0) { n.t -= dt; n.y -= 40 * dt; }
    }

    // ---------- 枪 ----------
    updateGun(dt) {
      const g = this.S.gun, Wp = this.weapon;
      this.gunT -= dt;
      if (this.flameT > 0) this.flameT -= dt;
      if (Wp.kind === 'flame') {
        if (this.gunT <= 0 && this.front) { this.gunT = g.interval; this.flameTick(); }
        return;
      }
      if (this.gunT <= 0 && this.front) { this.gunT = g.interval; this.burstLeft = g.burst; this.burstT = 0; }
      if (this.burstLeft > 0) {
        this.burstT -= dt;
        if (this.burstT <= 0) { this.fireVolley(); this.burstLeft--; this.burstT = 0.07; }
      }
    }

    fireVolley() {
      const Wp = this.weapon;
      let t = Wp.target === 'big' && this.big && this.big.alive && this.big.elite ? this.big : this.front;
      if (!t || !t.alive) t = this.pickTarget();
      if (!t) return;
      const g = this.S.gun;
      const ox = this.heroX, oy = this.heroY - 30;
      const ang = Math.atan2(t.y - oy, t.x - ox);
      this.aimAng = ang; this.shotT = this.time; this.shots++;
      if (Wp.kind === 'rail') return this.fireRail(ox, oy, ang);
      const multi = Wp.pellets > 1;
      const total = Wp.pellets + (g.spread - 1);
      const life = Wp.range ? Wp.range / g.speed : 0;
      for (let k = 0; k < total; k++) {
        let a = multi ? ang + (k / (total - 1) - 0.5) * Wp.cone : ang + (k - (total - 1) / 2) * 0.06;
        if (Wp.jitter) a += (this.rand() - 0.5) * Wp.jitter;
        this.bullets.push({ x: ox, y: oy, vx: Math.cos(a) * g.speed, vy: Math.sin(a) * g.speed, dmg: g.dmg * Wp.dmg, pierce: g.pierce, primary: true, split: false, hits: [], dead: false, life, big: Wp.dmg >= 2 });
      }
    }

    // 电磁炮：贯穿整条直线
    fireRail(ox, oy, ang) {
      const g = this.S.gun, Wp = this.weapon;
      const n = g.spread;
      for (let k = 0; k < n; k++) {
        const a = ang + (k - (n - 1) / 2) * 0.08, dx = Math.cos(a), dy = Math.sin(a);
        for (const e of this.enemies) {
          if (!e.alive) continue;
          const vx = e.x - ox, vy = e.y - oy;
          if (vx * dx + vy * dy < 0) continue;
          if (Math.abs(vx * dy - vy * dx) < Wp.width + e.r) {
            const crit = this.rand() < g.crit;
            this.damage(e, g.dmg * Wp.dmg * (crit ? g.critMul : 1), 'energy', crit, 'gun');
          }
        }
        this.fx.lances.push({ pts: [ox, oy, ox + dx * 1800, oy + dy * 1800], t: 0, T: 0.3, rail: true });
      }
    }

    // 喷火器：扇形范围持续伤害
    flameTick() {
      const g = this.S.gun, Wp = this.weapon, t = this.front;
      const ox = this.heroX, oy = this.heroY - 30;
      const ang = Math.atan2(t.y - oy, t.x - ox);
      this.flameAng = ang; this.flameT = 0.15;
      const R = Wp.range, half = Wp.cone / 2;
      this.query(ox, oy - R / 2, R / 2 + 40, e => {
        const dx = e.x - ox, dy = e.y - oy, d = Math.hypot(dx, dy);
        if (d > R + e.r) return;
        let da = Math.atan2(dy, dx) - ang;
        while (da > Math.PI) da -= Math.PI * 2;
        while (da < -Math.PI) da += Math.PI * 2;
        if (Math.abs(da) > half + e.r / Math.max(d, 1)) return;
        const crit = this.rand() < g.crit;
        this.damage(e, g.dmg * Wp.dmg * (crit ? g.critMul : 1), 'fire', crit, 'gun');
      });
    }

    // ---------- 载具 ----------
    vehiclePos() { return { x: this.heroX + 120, y: this.heroY }; }
    updateVehicle(dt) {
      const V = this.vehicle;
      if (!V) return;
      const D = V.def;
      const unit = 30 * this.waveHp(this.ew(this.wave)) * this.diff.hp * this.B.vehMul;
      V.t -= dt;
      if (V.id === 'apc') {
        if (V.run) {
          const R = V.run;
          R.y -= 560 * dt;
          this.query(R.x, R.y, 40, e => {
            if (e.fly || R.hit.indexOf(e.uid) >= 0) return;
            R.hit.push(e.uid);
            this.damage(e, unit * D.dmg, 'ram', false, 'vehicle');
            if (e.alive) { e.y = Math.max(-40, e.y - 90); this.cc(e, 'stunT', 0.4); }
          });
          if (R.y < this.targetY - 120) V.run = null;
        } else if (V.t <= 0 && this.front) {
          V.t = D.cd;
          const t = this.pickTarget(true) || this.front;
          V.run = { x: Math.max(this.T.road[0] + 30, Math.min(this.T.road[1] - 30, t.x)), y: this.wallY - 20, hit: [] };
        }
      } else if (V.id === 'heli') {
        if (V.active > 0) {
          V.active -= dt;
          const t = this.front;
          if (t) { V.x += (t.x - V.x) * Math.min(1, dt * 1.2); V.y += (t.y + 120 - V.y) * Math.min(1, dt * 1.2); }
          V.shotT -= dt;
          if (V.shotT <= 0) {
            V.shotT = D.interval;
            const near = [];
            this.query(V.x, V.y - 100, 230, e => near.push(e));
            if (near.length) {
              const e = near[(this.rand() * near.length) | 0];
              this.damage(e, unit * D.dmg, 'ballistic', false, 'vehicle');
              if (this.fx.lasers.length < 120) this.fx.lasers.push({ x1: V.x, y1: V.y, x2: e.x, y2: e.y, t: 0, T: 0.08, c: '#ffe27a' });
            }
          }
          if (V.active <= 0) V.active = 0;
        } else if (V.t <= 0 && this.front) {
          V.t = D.cd; V.active = D.dur; V.x = this.heroX - 120; V.y = this.heroY; V.shotT = 0.3;
        }
      } else if (V.id === 'tank') {
        const t = this.big && this.big.alive ? this.big : this.front;
        const p = this.vehiclePos();
        if (t) V.aim = Math.atan2(t.y - p.y, t.x - p.x);
        if (V.t <= 0 && t) {
          V.t = D.cd;
          this.fx.shells.push({ sx: p.x, sy: p.y - 20, tx: t.x, ty: t.y, t: 0, T: 0.35, kind: 'tank', dmg: unit * D.dmg, r: D.r });
        }
      }
    }

    // 化工厂油桶：子弹打中就炸
    hitBarrels(b) {
      for (const br of this.barrels) {
        if (br.done) continue;
        const dx = br.x - b.x, dy = br.y - b.y;
        if (dx * dx + dy * dy > 26 * 26) continue;
        br.done = true;
        const dmg = 120 * this.waveHp(this.ew(this.wave)) * this.diff.hp;
        this.query(br.x, br.y, 130, e => this.damage(e, dmg, 'fire', false, 'barrel'));
        this.fx.booms.push({ x: br.x, y: br.y, r: 130, t: 0, T: 0.5, c: '#ff7a2a' });
        this.fx.fires.push({ x: br.x, y: br.y, r: 100, t: 3, T: 3, tick: 0, dps: dmg * 0.15 });
        return true;
      }
      return false;
    }

    updateBullets(dt) {
      const B = this.bullets, g = this.S.gun, n0 = B.length;
      for (let i = 0; i < n0; i++) {
        const b = B[i];
        if (b.dead) continue;
        b.x += b.vx * dt; b.y += b.vy * dt;
        if (b.x < -30 || b.x > W + 30 || b.y < -TOP_PAD + 20 || b.y > this.H) { b.dead = true; continue; }
        if (b.life) { b.life -= dt; if (b.life <= 0) { b.dead = true; continue; } }
        if (this.barrels.length && this.hitBarrels(b)) { b.dead = true; continue; }
        const cx = Math.floor(b.x / CELL), cy = Math.floor((b.y + TOP_PAD) / CELL);
        outer:
        for (let yy = cy - 1; yy <= cy + 1; yy++) {
          if (yy < 0 || yy >= this.rows) continue;
          for (let xx = cx - 1; xx <= cx + 1; xx++) {
            if (xx < 0 || xx >= this.cols) continue;
            const cell = this.grid[yy * this.cols + xx];
            for (let k = 0; k < cell.length; k++) {
              const e = cell[k];
              if (!e.alive) continue;
              const dx = e.x - b.x, dy = e.y - b.y, R = e.r + 6;
              if (dx * dx + dy * dy > R * R) continue;
              if (b.hits.indexOf(e.uid) >= 0) continue;
              this.bulletHit(b, e, g);
              if (b.dead) break outer;
            }
          }
        }
      }
      let j = 0;
      for (let i = 0; i < B.length; i++) if (!B[i].dead) B[j++] = B[i];
      B.length = j;
    }

    bulletHit(b, e, g) {
      const crit = this.rand() < g.crit;
      this.damage(e, b.dmg * (crit ? g.critMul : 1), 'ballistic', crit, b.src || (b.primary ? 'gun' : 'split'));
      b.hits.push(e.uid);
      if (b.primary && g.split > 0 && !b.split) {
        b.split = true;
        const base = Math.atan2(b.vy, b.vx), n = g.split, sp = g.speed * 0.8;
        for (let i = 0; i < n; i++) {
          const a = base + ((i + 0.5) / n - 0.5) * 1.8 + (this.rand() - 0.5) * 0.25;
          this.bullets.push({ x: e.x, y: e.y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, dmg: b.dmg * g.splitDmg, pierce: 0, primary: false, split: true, hits: [e.uid], dead: false });
        }
      }
      if (b.primary && g.boom) {
        this.query(e.x, e.y, 55, o => this.damage(o, b.dmg * 0.5, 'explosive', false, 'boombullet'));
        if (this.fx.booms.length < 60) this.fx.booms.push({ x: e.x, y: e.y, r: 55, t: 0, T: 0.22, c: '#ffb15a' });
      }
      if (b.primary && g.elec) this.chain(e, 2, 170, b.dmg * 0.6, 'electric', 'elecbullet', '#8cc8ff', 0.25);
      if (b.pierce > 0) b.pierce--; else b.dead = true;
    }

    // 从 e 跳向最近的 n 个其它敌人
    chain(e, n, range, dmg, type, src, color, stun) {
      const near = [];
      this.query(e.x, e.y, range, o => { if (o !== e) near.push(o); });
      if (!near.length) return;
      near.sort((a, b) => ((a.x - e.x) ** 2 + (a.y - e.y) ** 2) - ((b.x - e.x) ** 2 + (b.y - e.y) ** 2));
      for (let i = 0; i < Math.min(n, near.length); i++) {
        const o = near[i];
        this.damage(o, dmg, type, false, src);
        if (stun) this.cc(o, 'stunT', stun);
        if (this.fx.lasers.length < 120) this.fx.lasers.push({ x1: e.x, y1: e.y, x2: o.x, y2: o.y, t: 0, T: 0.15, c: color });
      }
    }

    // ---------- 地雷、炮塔 ----------
    updateMines() {
      if (!this.mines.length) return;
      for (const m of this.mines) {
        if (m.done) continue;
        let hit = false;
        this.query(m.x, m.y, 18, e => { if (!e.fly) hit = true; });
        if (!hit) continue;
        m.done = true;
        const dmg = 150 * this.waveHp(this.ew(this.wave)) * this.diff.hp;
        this.query(m.x, m.y, 95, e => this.damage(e, dmg, 'explosive', false, 'mine'));
        this.fx.booms.push({ x: m.x, y: m.y, r: 95, t: 0, T: 0.4, c: '#ff9a3a' });
      }
      this.mines = this.mines.filter(m => !m.done);
    }

    updateTurrets(dt) {
      if (!this.B.turrets || !this.front) return;
      this.turretT -= dt;
      if (this.turretT > 0) return;
      this.turretT = 0.45;
      const g = this.S.gun;
      for (let i = 0; i < this.B.turrets; i++) {
        const t = this.pickTarget();
        if (!t) break;
        const ox = this.turretX(i), oy = this.wallY + 8, a = Math.atan2(t.y - oy, t.x - ox);
        this.turretAim[i] = a; this.turretShotT = this.time;
        this.bullets.push({ x: ox, y: oy, vx: Math.cos(a) * g.speed, vy: Math.sin(a) * g.speed, dmg: g.dmg * 0.6, pierce: 0, primary: false, split: true, hits: [], dead: false, src: 'turret' });
      }
    }

    // ---------- 其它技能 ----------
    has(k) { return this.owned.indexOf(k) >= 0; }

    updateSkills(dt) {
      const S = this.S;
      for (const k of ['lance', 'air', 'thermo', 'ice']) if (this.has(k)) this.cd[k] -= dt;
      const anyone = !!this.front;

      if (this.has('lance') && this.cd.lance <= 0 && anyone) {
        this.cd.lance = S.lance.cd;
        const ox = this.padX('lance'), oy = this.padY - 20;
        for (let i = 0; i < S.lance.count; i++) {
          const t = i === 0 ? this.front : this.pickTarget();
          if (t) {
            this.fireLance(ox, oy, t.x, t.y);
            if (S.lance.evo) this.fx.echoes.push({ ox, oy, tx: t.x, ty: t.y, delay: 0.3 });
          }
        }
      }

      if (this.has('air') && this.cd.air <= 0 && anyone) {
        this.cd.air = S.air.cd;
        const rows = S.air.evo ? [-95, 0, 95] : [0];
        for (let p = 0; p < S.air.planes; p++) {
          const t = this.pickTarget(true);
          if (!t) break;
          const y = Math.min(t.y, this.wallY - 40), dir = p % 2 === 0 ? 1 : -1;
          this.fx.planes.push({ y, dir, t: 0, T: 1.1 });
          for (const dy of rows) {
            for (let i = 0; i < S.air.bombs; i++) {
              const x = 40 + (i + 0.5) * ((W - 80) / S.air.bombs);
              const delay = 0.15 + (dir > 0 ? x : W - x) / W * 0.8;
              this.fx.bombs.push({ x, y: Math.min(this.wallY - 20, y + dy + (this.rand() - 0.5) * 40), delay, dmg: S.air.dmg, r: S.air.radius, type: 'explosive', src: 'air', c: '#ffb15a' });
            }
          }
        }
      }

      if (this.has('thermo') && this.cd.thermo <= 0 && anyone) {
        this.cd.thermo = S.thermo.cd;
        const ox = this.padX('thermo'), oy = this.padY - 20;
        for (let i = 0; i < S.thermo.shells; i++) {
          const t = this.pickTarget(true);
          if (t) this.fx.shells.push({ sx: ox, sy: oy, tx: t.x, ty: t.y, t: -i * 0.12, T: 0.45 });
        }
      }

      if (this.has('ice') && this.cd.ice <= 0 && anyone) {
        this.cd.ice = S.ice.cd;
        for (let i = 0; i < S.ice.count; i++) {
          const t = this.pickTarget(true);
          if (!t) break;
          const x = t.x, y = t.y, r = S.ice.radius;
          this.query(x, y, r, e => {
            this.damage(e, S.ice.dmg, 'ice', false, 'ice');
            this.cc(e, 'frozenT', S.ice.freeze);
            e.slowT = Math.max(e.slowT, S.ice.freeze + 1.5);
          });
          this.fx.ices.push({ x, y, r, t: 0, T: 0.6 });
        }
      }

      if (this.has('drone')) {
        this.droneA += dt * 1.6;
        const n = S.drone.count;
        for (let i = 0; i < n; i++) {
          this.droneT[i] -= dt;
          if (this.droneT[i] > 0 || !anyone) continue;
          this.droneT[i] = S.drone.interval;
          const p = this.dronePos(i);
          const t = this.pickTarget();
          if (!t) continue;
          this.damage(t, S.drone.dmg, 'energy', false, 'drone');
          this.fx.lasers.push({ x1: p.x, y1: p.y, x2: t.x, y2: t.y, t: 0, T: 0.12, c: '#c8ff7a' });
          if (S.drone.evo) this.chain(t, 2, 220, S.drone.dmg * 0.8, 'energy', 'drone', '#c8ff7a', 0);
        }
      }
    }

    dronePos(i) {
      const n = this.S.drone.count, a = this.droneA + i * Math.PI * 2 / n;
      return { x: this.heroX + Math.cos(a) * 90, y: this.heroY - 50 + Math.sin(a) * 28 };
    }

    fireLance(ox, oy, tx, ty) {
      const S = this.S.lance;
      const stun = S.stun * (S.evo ? 2 : 1);
      let dx = tx - ox, dy = ty - oy;
      const L = Math.hypot(dx, dy) || 1; dx /= L; dy /= L;
      for (const e of this.enemies) {
        if (!e.alive) continue;
        const vx = e.x - ox, vy = e.y - oy;
        if (vx * dx + vy * dy < 0) continue;
        if (Math.abs(vx * dy - vy * dx) < S.width + e.r) {
          this.damage(e, S.dmg, 'electric', false, 'lance');
          this.cc(e, 'stunT', stun);
        }
      }
      // 预先算好闪电折线
      const len = 1700, pts = [ox, oy], segs = 22;
      for (let i = 1; i <= segs; i++) {
        const s = (i / segs) * len, j = i === segs ? 0 : (this.rand() - 0.5) * 26;
        pts.push(ox + dx * s - dy * j, oy + dy * s + dx * j);
      }
      this.fx.lances.push({ pts, t: 0, T: 0.28 });
    }

    updateFx(dt) {
      const F = this.fx, S = this.S;
      for (const s of F.shells) {
        s.t += dt;
        if (s.t >= s.T && !s.done && s.kind === 'tank') {
          s.done = true;
          this.query(s.tx, s.ty, s.r, e => { if (!e.fly) this.damage(e, s.dmg, 'explosive', false, 'vehicle'); });
          F.booms.push({ x: s.tx, y: s.ty, r: s.r, t: 0, T: 0.4, c: '#ffcf6a' });
          continue;
        }
        if (s.t >= s.T && !s.done) {
          s.done = true;
          this.query(s.tx, s.ty, S.thermo.radius, e => this.damage(e, S.thermo.dmg, 'fire', false, 'thermo'));
          F.booms.push({ x: s.tx, y: s.ty, r: S.thermo.radius, t: 0, T: 0.4, c: '#ff8a3a' });
          F.fires.push({ x: s.tx, y: s.ty, r: S.thermo.radius * 0.85, t: S.thermo.fireTime, T: S.thermo.fireTime, tick: 0, dps: S.thermo.fireDps });
          if (S.thermo.evo) F.bombs.push({ x: s.tx, y: s.ty, delay: 0.35, dmg: S.thermo.dmg, r: S.thermo.radius * 1.3, type: 'fire', src: 'thermo', c: '#ff5a2a' });
        }
      }
      for (const b of F.bombs) {
        b.delay -= dt;
        if (b.delay <= 0 && !b.done) {
          b.done = true;
          this.query(b.x, b.y, b.r, e => this.damage(e, b.dmg, b.type, false, b.src));
          F.booms.push({ x: b.x, y: b.y, r: b.r, t: 0, T: 0.35, c: b.c });
        }
      }
      for (const f of F.fires) {
        f.t -= dt; f.tick -= dt;
        if (f.tick <= 0) {
          f.tick = 0.25;
          this.query(f.x, f.y, f.r, e => this.damage(e, f.dps * 0.25, 'burn', false, 'thermo'));
        }
      }
      for (const l of F.echoes) {
        l.delay -= dt;
        if (l.delay <= 0 && !l.done) { l.done = true; this.fireLance(l.ox, l.oy, l.tx, l.ty); }
      }
      F.echoes = F.echoes.filter(l => !l.done);
      for (const p of F.planes) p.t += dt;
      for (const a of [F.lances, F.booms, F.lasers, F.ices]) for (const o of a) o.t += dt;

      F.shells = F.shells.filter(s => !s.done);
      F.bombs = F.bombs.filter(b => !b.done);
      F.fires = F.fires.filter(f => f.t > 0);
      F.planes = F.planes.filter(p => p.t < p.T);
      F.lances = F.lances.filter(o => o.t < o.T);
      F.booms = F.booms.filter(o => o.t < o.T);
      F.lasers = F.lasers.filter(o => o.t < o.T);
      F.ices = F.ices.filter(o => o.t < o.T);
    }

    // ---------- 卡牌 ----------
    cardAvailable(c) {
      const lv = this.cardLv[c.id] || 0;
      if (lv >= c.max) return false;
      if (c.kinds && c.kinds.indexOf(this.weapon.kind) < 0) return false;
      if (c.learn) return !this.has(c.skill) && this.owned.length < this.maxSlots;
      if (!this.has(c.skill)) return false;
      if (c.req && !this.cardLv[c.req]) return false;
      if (c.evo) return !(c.excl && this.cardLv[c.excl]) && c.need(this);
      return true;
    }

    rollRarity(min) {
      let total = 0;
      const w = RARITY.map((r, i) => { const v = i < min ? 0 : r.w * (i >= 2 ? 1 + this.luck : 1); total += v; return v; });
      let r = this.rand() * total, i = 0;
      while (i < w.length - 1 && r >= w[i]) { r -= w[i]; i++; }
      return i;
    }

    fmtEff(e, m) {
      const mm = e.fixed ? 1 : m;
      if (e.op === 'mul') return '+' + Math.round(e.v * mm * 100) + '%';
      if (e.op === 'div') return '-' + Math.round((1 - 1 / (1 + e.v * mm)) * 100) + '%';
      if (e.op === 'add') {
        const a = e.int ? e.v * (mm >= 3 ? 2 : 1) : e.v * mm;
        if (e.pct) return '+' + Math.round(a * 100) + '%';
        return '+' + (e.int ? a : String(+a.toFixed(1))) + (e.unit || '');
      }
      return '';
    }

    applyEff(e, m) {
      const [k, f] = e.path.split('.'), o = this.S[k], mm = e.fixed ? 1 : m;
      if (e.op === 'mul') o[f] *= 1 + e.v * mm;
      else if (e.op === 'div') o[f] /= 1 + e.v * mm;
      else if (e.op === 'add') o[f] += e.int ? e.v * (mm >= 3 ? 2 : 1) : e.v * mm;
      else if (e.op === 'flag') o[f] = true;
    }
    applyDef(def, m) { for (const e of def.eff) this.applyEff(e, m); }

    makeCard(def, rar) {
      const m = RARITY[rar].m;
      let text = def.text;
      if (def.learn) { if (rar > 0) text += `（初始伤害 ×${m}）`; }
      else if (def.eff) text = text.replace(/\{(\d)\}/g, (_, i) => this.fmtEff(def.eff[+i], m)).replace(/(多\S* |释放 )\+/g, '$1');
      else if (def.id === 'repair') text = text.replace('{0}', Math.round(def.base * m * 100) + '%');
      else if (def.id === 'gold') text = text.replace('{0}', Math.round(def.base * m * this.diff.reward));
      return { def, id: def.id, name: def.name, skill: def.skill, learn: !!def.learn, evo: !!def.evo, mech: !!def.mech, rar, m, text };
    }

    rollCards(minR) {
      minR = minR || 0;
      const pool = ALL_CARDS.filter(c => this.cardAvailable(c));
      const out = [];
      while (out.length < 3 && pool.length) {
        let total = 0;
        const w = pool.map(c => { const v = c.learn ? 1.4 : c.evo ? 0.9 : c.mech ? 0.55 : 1; total += v; return v; });
        let r = this.rand() * total, i = 0;
        while (i < pool.length - 1 && r > w[i]) { r -= w[i]; i++; }
        const def = pool[i]; pool.splice(i, 1);
        out.push(this.makeCard(def, def.evo ? GOLD : this.rollRarity(Math.max(def.minR || 0, minR))));
      }
      for (const f of FALLBACK) {
        if (out.length >= 3) break;
        if (f.id === 'repair' && (this.cardLv.repair || 0) >= 6) continue;   // 每局最多修 6 次墙
        out.push(this.makeCard(f, this.rollRarity(minR)));
      }
      if (!out.length) out.push(this.makeCard(FALLBACK[1], this.rollRarity(minR)));
      return out;
    }

    pick(card) {
      if (this.state !== 'choose') return;
      const d = card.def;
      if (d.learn) {
        this.owned.push(d.skill);
        this.S[d.skill].dmg *= card.m;
        if (this.cd[d.skill] !== undefined) this.cd[d.skill] = 0.3;
      } else if (d.id === 'repair') {
        this.wallHp = Math.min(this.wallMax, this.wallHp + this.wallMax * d.base * card.m);
      } else if (d.id === 'gold') {
        this.coins += d.base * card.m * this.diff.reward;
      } else {
        this.applyDef(d, card.m);
      }
      this.cardLv[d.id] = (this.cardLv[d.id] || 0) + 1;
      if (card.rar >= GOLD) this.goldPicks++;
      if (d.evo) this.evoPicks++;
      this.pickQueue.shift();
      if (this.pickQueue.length) this.cards = this.rollCards(this.pickQueue[0]);
      else { this.cards = null; this.state = 'run'; }
    }

    reroll() {
      if (this.state !== 'choose' || this.rerolls <= 0) return false;
      this.rerolls--;
      this.cards = this.rollCards(this.pickQueue[0]);
      return true;
    }

    evolved(k) {
      const S = this.S[k];
      return k === 'gun' ? (S.boom || S.elec) : !!S.evo;
    }

    // 自动选卡：进化卡最优先；按流派补技能位、加强流派技能；品质越高越想要；城墙危险时修墙
    autoPickIndex(cards, build) {
      const set = (BUILDS[build] || BUILDS.balanced).skills;
      const missing = set.filter(k => !this.has(k)).length;  // 流派技能还没学齐时，不学别的
      let best = 0, bs = -1e9;
      cards.forEach((c, i) => {
        let s = this.rand() + c.rar * 1.3;
        const inBuild = set.length > 0 && set.indexOf(c.skill) >= 0;
        if (c.evo) s += 8 + (inBuild ? 2 : 0);
        if (c.learn) s += this.owned.length < this.maxSlots ? (inBuild ? 4 : (missing > 0 ? 0.3 : 2.5)) : 0;
        else if (inBuild) s += 1.5;
        if (c.mech) s += 1;
        if (/dmg/.test(c.id)) s += 0.8;
        if (c.id === 'repair') s += this.wallHp < this.wallMax * 0.45 ? 6 : -1;
        if (c.id === 'gold') s -= 1;
        if (s > bs) { bs = s; best = i; }
      });
      return best;
    }

    // ---------- 存档 ----------
    serialize() {
      return {
        v: 2, opt: this.opt, rerolls: this.rerolls, elitesKilled: this.elitesKilled, bossKilled: this.bossKilled,
        killsByType: this.killsByType, goldPicks: this.goldPicks, evoPicks: this.evoPicks, medkitUsed: this.medkitUsed, firstPickMin: this.firstPickMin,
        diff: this.diff, S: this.S, cardLv: this.cardLv, owned: this.owned,
        wave: this.wave, waveT: this.waveT, spawnList: this.spawnList.slice(this.spawnIdx),
        level: this.level, xp: this.xp, pickQueue: this.pickQueue,
        wallHp: this.wallHp, wallMax: this.wallMax, kills: this.kills, coins: this.coins, time: this.time,
        cd: this.cd, dmgBySkill: this.dmgBySkill,
        enemies: this.enemies.filter(e => e.alive).map(e => [e.type, e.elite ? 1 : 0, e.boss ? 1 : 0, Math.round(e.x), Math.round(e.y), e.hp, e.maxHp]),
      };
    }

    static restore(data, opt) {
      const g = new Game(Object.assign({}, data.opt || {}, opt, { diff: data.diff }));
      Object.assign(g, {
        S: data.S, cardLv: data.cardLv, owned: data.owned, wave: data.wave, waveT: data.waveT,
        spawnList: data.spawnList, spawnIdx: 0, level: data.level, xp: data.xp,
        pickQueue: data.pickQueue || new Array(data.pendingPicks || 0).fill(0),
        wallHp: data.wallHp, wallMax: data.wallMax, kills: data.kills, coins: data.coins, time: data.time,
        cd: data.cd, dmgBySkill: data.dmgBySkill || {},
        rerolls: data.rerolls !== undefined ? data.rerolls : g.rerolls,
        elitesKilled: data.elitesKilled || 0, bossKilled: data.bossKilled || 0,
        killsByType: data.killsByType || {}, goldPicks: data.goldPicks || 0, evoPicks: data.evoPicks || 0,
        medkitUsed: !!data.medkitUsed, firstPickMin: data.firstPickMin || 0,
      });
      // 旧存档缺的新字段用默认值补上
      const base = DATA.baseStats();
      for (const k in base) g.S[k] = Object.assign(base[k], g.S[k]);
      g.enemies = data.enemies.map(a => {
        const e = g.makeEnemy(a[0], !!a[1], !!a[2]);
        e.x = a[3]; e.y = Math.min(a[4], g.wallY - e.r * 0.6); e.hp = a[5]; e.maxHp = a[6];
        return e;
      });
      g.state = 'run';
      if (g.pickQueue.length) { g.cards = g.rollCards(g.pickQueue[0]); g.state = 'choose'; }
      return g;
    }
  }

  const ENGINE = { Game, fmtNum, PAD_ORDER, W };
  if (typeof module !== 'undefined' && module.exports) module.exports = ENGINE;
  root.ZD_ENGINE = ENGINE;
})(typeof window !== 'undefined' ? window : globalThis);

// 游戏逻辑（不碰 DOM，Node 里也能跑，用来做平衡模拟）
(function (root) {
  'use strict';
  const DATA = root.ZD_DATA || (typeof require !== 'undefined' ? require('./data.js') : null);
  const { SKILLS, CARDS, FALLBACK, ENEMIES } = DATA;

  const W = 720;
  const CELL = 80;
  const TOP_PAD = 240;          // 网格向上多留的空间（僵尸从屏幕外刷出来）
  const MAX_NUMS = 180;         // 同时显示的伤害数字上限
  const PAD_ORDER = [2, 1, 3, 0, 4]; // 技能位顺序：枪在正中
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
      this.xpMult = 1 / this.diff.count;
      this.setHeight(opt.H || 1280);

      this.S = DATA.baseStats();
      this.cardLv = {};
      this.owned = ['gun'];
      this.uid = 1;
      this.enemies = [];
      this.bullets = [];
      this.nums = new Array(MAX_NUMS);
      for (let i = 0; i < MAX_NUMS; i++) this.nums[i] = { t: 0, x: 0, y: 0, s: '', style: 0 };
      this.numIdx = 0;
      this.fx = { lances: [], booms: [], fires: [], planes: [], lasers: [], shells: [], bombs: [], ices: [] };
      this.cd = { lance: 1, air: 2, thermo: 1, ice: 1.5 };
      this.gunT = 0; this.burstLeft = 0; this.burstT = 0;
      this.droneT = [0, 0, 0, 0]; this.droneA = 0;
      this.level = 1; this.xp = 0; this.pendingPicks = 0; this.cards = null;
      this.wallMax = Math.round(4300 * this.diff.wall); this.wallHp = this.wallMax;
      this.kills = 0; this.coins = 0; this.time = 0;
      this.state = 'run';   // run | choose | win | lose
      this.shake = 0;
      this.dmgBySkill = {};
      this.front = null;

      if (this.stress) this.setupStress();
      else this.startWave(1);
    }

    setHeight(H) {
      this.H = H;
      this.wallY = H - 270;          // 僵尸停在这条线攻击城墙
      this.heroX = W / 2;
      this.heroY = H - 140;
      this.padY = this.wallY + 42;
      this.targetY = Math.max(90, this.wallY - RANGE);
      this.cols = Math.ceil(W / CELL);
      this.rows = Math.ceil((H + TOP_PAD) / CELL);
      this.grid = [];
      for (let i = 0; i < this.cols * this.rows; i++) this.grid.push([]);
    }

    padX(skill) {
      const i = this.owned.indexOf(skill);
      return 120 + PAD_ORDER[i] * 120;
    }

    need() { return 4 + 3 * this.level; }

    // ---------- 波次 ----------
    waveHp(w) { return 1 + 0.15 * (w - 1) + 0.008 * (w - 1) * (w - 1); }

    startWave(w) {
      this.wave = w; this.waveT = 0;
      const n = Math.round((6 + 2.6 * w + 0.09 * w * w) * this.diff.count * CROWD);
      const list = [];
      const shieldP = w >= 5 ? (w >= 8 ? 0.25 : 0.15) : 0;
      const runP = w >= 3 ? 0.25 : 0;
      for (let i = 0; i < n; i++) {
        const r = this.rand();
        let type = 'walker';
        if (r < shieldP) type = 'shield';
        else if (r < shieldP + runP) type = 'runner';
        list.push({ t: (i / n) * SPAWN_SPAN + this.rand() * 0.8, type, elite: false, boss: false });
      }
      const types = ['walker', 'runner', 'shield'];
      if (w % 5 === 0 && w < DATA.WAVES) {
        for (let k = 0; k < w / 5; k++) list.push({ t: 4 + k * 1.5, type: types[(this.rand() * 3) | 0], elite: true, boss: false });
      }
      if (w === DATA.WAVES) {
        list.push({ t: 3, type: 'shield', elite: true, boss: true });
        list.push({ t: 6, type: 'walker', elite: true, boss: false });
        list.push({ t: 7, type: 'runner', elite: true, boss: false });
      }
      list.sort((a, b) => a.t - b.t);
      this.spawnList = list; this.spawnIdx = 0;
    }

    makeEnemy(type, elite, boss) {
      const d = ENEMIES[type];
      const w = this.wave || 1;
      // 难度血量倍率在前 8 波逐步生效，前期先让你升起级来
      const dHp = 1 + (this.diff.hp - 1) * Math.min(1, w / 8);
      const hpMul = this.waveHp(w) * dHp * (boss ? 70 : elite ? 14 : 1);
      const cd = boss || elite ? 1 : CROWD;
      const e = {
        uid: this.uid++, type, def: d, elite, boss,
        x: 40 + this.rand() * (W - 80), y: -30 - this.rand() * 50,
        hp: d.hp * hpMul / cd, maxHp: d.hp * hpMul / cd,
        r: d.r * (boss ? 2.6 : elite ? 1.7 : 1),
        speed: d.speed * (boss ? 0.5 : elite ? 0.75 : 1) * (0.9 + this.rand() * 0.2),
        xp: d.xp * (boss ? 40 : elite ? 12 : 1) / cd,
        coin: d.coin * (boss ? 60 : elite ? 15 : 1) / cd,
        atk: d.atk * (boss ? 8 : elite ? 3 : 1) / cd,
        atkCd: d.atkCd, atkT: 0.3,
        stunT: 0, frozenT: 0, slowT: 0, alive: true,
      };
      return e;
    }

    spawn(type, elite, boss) {
      const e = this.makeEnemy(type, elite, boss);
      this.enemies.push(e);
      return e;
    }

    setupStress() {
      this.wave = 12;
      this.owned = ['gun', 'lance', 'thermo', 'ice', 'drone'];
      const lv = ['gun_dmg', 'gun_rate', 'gun_burst', 'gun_split', 'gun_split_n', 'gun_spread', 'lance_n', 'lance_n', 'th_n', 'drone_n', 'drone_n', 'ice_n'];
      for (const id of lv) { const c = CARDS.find(c => c.id === id); c.apply(this.S); this.cardLv[id] = (this.cardLv[id] || 0) + 1; }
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
          const e = this.spawn(['walker', 'runner', 'shield'][(this.rand() * 3) | 0], false, false);
          e.y = -100 + this.rand() * this.wallY * 0.75;
        }
      } else {
        const L = this.spawnList;
        while (this.spawnIdx < L.length && L[this.spawnIdx].t <= this.waveT) {
          const s = L[this.spawnIdx++];
          this.spawn(s.type, s.elite, s.boss);
        }
      }

      this.updateEnemies(dt);
      this.buildGrid();
      this.findFront();
      this.updateGun(dt);
      this.updateSkills(dt);
      this.updateBullets(dt);
      this.updateFx(dt);
      this.updateNums(dt);

      // 升级
      while (this.xp >= this.need()) { this.xp -= this.need(); this.level++; this.pendingPicks++; }

      // 胜负与波次
      if (this.wallHp <= 0) { this.wallHp = 0; this.state = 'lose'; return; }
      if (!this.stress) {
        let alive = 0;
        for (const e of this.enemies) if (e.alive) alive++;
        const spawnDone = this.spawnIdx >= this.spawnList.length;
        if (this.wave >= DATA.WAVES) {
          if (spawnDone && alive === 0) { this.state = 'win'; return; }
        } else if (this.waveT >= WAVE_LEN || (spawnDone && alive === 0 && this.waveT > 2)) {
          this.startWave(this.wave + 1);
        }
      }

      if (this.pendingPicks > 0) {
        this.cards = this.rollCards();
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
        const held = e.stunT > 0 || e.frozenT > 0;
        const stopY = this.wallY - e.r * 0.6;
        if (e.y < stopY) {
          if (!held) {
            e.y += e.speed * (e.slowT > 0 ? 0.5 : 1) * dt;
            if (e.y > stopY) e.y = stopY;
          }
        } else if (!held) {
          e.atkT -= dt;
          if (e.atkT <= 0) {
            e.atkT = e.atkCd;
            if (!this.stress) { this.wallHp -= e.atk; this.shake = Math.min(8, this.shake + (e.boss ? 8 : 2)); }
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
      let best = null, bs = -1e9;
      for (const e of this.enemies) {
        if (!e.alive || e.y < this.targetY) continue;
        const s = e.y - Math.abs(e.x - this.heroX) * 0.15;
        if (s > bs) { bs = s; best = e; }
      }
      this.front = best;
    }

    // 随机挑一个偏前排的目标（三选一取最靠前）
    pickTarget() {
      const E = this.enemies;
      if (!E.length) return null;
      let best = null;
      for (let k = 0; k < 3; k++) {
        for (let tries = 0; tries < 4; tries++) {
          const e = E[(this.rand() * E.length) | 0];
          if (e.alive && e.y > this.targetY) { if (!best || e.y > best.y) best = e; break; }
        }
      }
      return best || (this.front && this.front.alive ? this.front : null);
    }

    // ---------- 伤害 ----------
    damage(e, d, type, crit, src) {
      if (!e.alive) return;
      const res = e.def.res[type];
      if (res !== undefined) d *= res;
      if (d <= 0) return;
      e.hp -= d;
      this.dmgBySkill[src] = (this.dmgBySkill[src] || 0) + d;
      if (this.showNumbers) this.addNum(e.x + (this.rand() - 0.5) * e.r, e.y - e.r * 0.5, d, crit ? 1 : (type === 'burn' ? 2 : 0));
      if (e.hp <= 0) this.kill(e);
    }

    kill(e) {
      e.alive = false;
      this.kills++;
      if (!this.stress) this.xp += e.xp * this.xpMult;
      this.coins += e.coin * this.diff.reward;
      if (e.elite) this.pendingPicks += e.boss ? 2 : 1;
      if (e.elite) this.fx.booms.push({ x: e.x, y: e.y, r: e.r * 2.2, t: 0, T: 0.5, c: '#ffd27a' });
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
      const g = this.S.gun;
      this.gunT -= dt;
      if (this.gunT <= 0 && this.front) { this.gunT = g.interval; this.burstLeft = g.burst; this.burstT = 0; }
      if (this.burstLeft > 0) {
        this.burstT -= dt;
        if (this.burstT <= 0) { this.fireVolley(); this.burstLeft--; this.burstT = 0.07; }
      }
    }

    fireVolley() {
      const t = this.front && this.front.alive ? this.front : this.pickTarget();
      if (!t) return;
      const g = this.S.gun;
      const ox = this.heroX, oy = this.heroY - 30;
      const ang = Math.atan2(t.y - oy, t.x - ox);
      for (let k = 0; k < g.spread; k++) {
        const a = ang + (k - (g.spread - 1) / 2) * 0.06;
        this.bullets.push({ x: ox, y: oy, vx: Math.cos(a) * g.speed, vy: Math.sin(a) * g.speed, dmg: g.dmg, pierce: g.pierce, primary: true, split: false, hits: [], dead: false });
      }
    }

    updateBullets(dt) {
      const B = this.bullets, g = this.S.gun, n0 = B.length;
      for (let i = 0; i < n0; i++) {
        const b = B[i];
        if (b.dead) continue;
        b.x += b.vx * dt; b.y += b.vy * dt;
        if (b.x < -30 || b.x > W + 30 || b.y < -TOP_PAD + 20 || b.y > this.H) { b.dead = true; continue; }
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
      this.damage(e, b.dmg * (crit ? g.critMul : 1), 'ballistic', crit, b.primary ? 'gun' : 'split');
      b.hits.push(e.uid);
      if (b.primary && g.split > 0 && !b.split) {
        b.split = true;
        const base = Math.atan2(b.vy, b.vx), n = g.split, sp = g.speed * 0.8;
        for (let i = 0; i < n; i++) {
          const a = base + ((i + 0.5) / n - 0.5) * 1.8 + (this.rand() - 0.5) * 0.25;
          this.bullets.push({ x: e.x, y: e.y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, dmg: b.dmg * g.splitDmg, pierce: 0, primary: false, split: true, hits: [e.uid], dead: false });
        }
      }
      if (b.pierce > 0) b.pierce--; else b.dead = true;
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
          if (t) this.fireLance(ox, oy, t);
        }
      }

      if (this.has('air') && this.cd.air <= 0 && anyone) {
        this.cd.air = S.air.cd;
        for (let p = 0; p < S.air.planes; p++) {
          const t = this.pickTarget();
          if (!t) break;
          const y = Math.min(t.y, this.wallY - 40), dir = p % 2 === 0 ? 1 : -1;
          this.fx.planes.push({ y, dir, t: 0, T: 1.1 });
          for (let i = 0; i < S.air.bombs; i++) {
            const x = 40 + (i + 0.5) * ((W - 80) / S.air.bombs);
            const delay = 0.15 + (dir > 0 ? x : W - x) / W * 0.8;
            this.fx.bombs.push({ x, y: y + (this.rand() - 0.5) * 40, delay, dmg: S.air.dmg, r: S.air.radius });
          }
        }
      }

      if (this.has('thermo') && this.cd.thermo <= 0 && anyone) {
        this.cd.thermo = S.thermo.cd;
        const ox = this.padX('thermo'), oy = this.padY - 20;
        for (let i = 0; i < S.thermo.shells; i++) {
          const t = this.pickTarget();
          if (t) this.fx.shells.push({ sx: ox, sy: oy, tx: t.x, ty: t.y, t: -i * 0.12, T: 0.45 });
        }
      }

      if (this.has('ice') && this.cd.ice <= 0 && anyone) {
        this.cd.ice = S.ice.cd;
        for (let i = 0; i < S.ice.count; i++) {
          const t = this.pickTarget();
          if (!t) break;
          const x = t.x, y = t.y, r = S.ice.radius;
          this.query(x, y, r, e => {
            this.damage(e, S.ice.dmg, 'ice', false, 'ice');
            e.frozenT = Math.max(e.frozenT, S.ice.freeze);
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
          this.fx.lasers.push({ x1: p.x, y1: p.y, x2: t.x, y2: t.y, t: 0, T: 0.12 });
        }
      }
    }

    dronePos(i) {
      const n = this.S.drone.count, a = this.droneA + i * Math.PI * 2 / n;
      return { x: this.heroX + Math.cos(a) * 90, y: this.heroY - 50 + Math.sin(a) * 28 };
    }

    fireLance(ox, oy, t) {
      const S = this.S.lance;
      let dx = t.x - ox, dy = t.y - oy;
      const L = Math.hypot(dx, dy) || 1; dx /= L; dy /= L;
      for (const e of this.enemies) {
        if (!e.alive) continue;
        const vx = e.x - ox, vy = e.y - oy;
        if (vx * dx + vy * dy < 0) continue;
        if (Math.abs(vx * dy - vy * dx) < S.width + e.r) {
          this.damage(e, S.dmg, 'electric', false, 'lance');
          e.stunT = Math.max(e.stunT, S.stun);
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
        if (s.t >= s.T && !s.done) {
          s.done = true;
          this.query(s.tx, s.ty, S.thermo.radius, e => this.damage(e, S.thermo.dmg, 'fire', false, 'thermo'));
          F.booms.push({ x: s.tx, y: s.ty, r: S.thermo.radius, t: 0, T: 0.4, c: '#ff8a3a' });
          F.fires.push({ x: s.tx, y: s.ty, r: S.thermo.radius * 0.85, t: S.thermo.fireTime, T: S.thermo.fireTime, tick: 0, dps: S.thermo.fireDps });
        }
      }
      for (const b of F.bombs) {
        b.delay -= dt;
        if (b.delay <= 0 && !b.done) {
          b.done = true;
          this.query(b.x, b.y, b.r, e => this.damage(e, b.dmg, 'explosive', false, 'air'));
          F.booms.push({ x: b.x, y: b.y, r: b.r, t: 0, T: 0.35, c: '#ffb15a' });
        }
      }
      for (const f of F.fires) {
        f.t -= dt; f.tick -= dt;
        if (f.tick <= 0) {
          f.tick = 0.25;
          this.query(f.x, f.y, f.r, e => this.damage(e, f.dps * 0.25, 'burn', false, 'thermo'));
        }
      }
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
      if (c.learn) return !this.has(c.skill) && this.owned.length < 5;
      if (!this.has(c.skill)) return false;
      if (c.req && !this.cardLv[c.req]) return false;
      return true;
    }

    rollCards() {
      const pool = CARDS.filter(c => this.cardAvailable(c));
      const out = [];
      while (out.length < 3 && pool.length) {
        let total = 0;
        const w = pool.map(c => { const v = c.learn ? 1.4 : c.rare ? 0.55 : 1; total += v; return v; });
        let r = this.rand() * total, i = 0;
        while (i < pool.length - 1 && r > w[i]) { r -= w[i]; i++; }
        out.push(pool[i]); pool.splice(i, 1);
      }
      for (const f of FALLBACK) if (out.length < 3) out.push(f);
      return out;
    }

    pick(card) {
      if (this.state !== 'choose') return;
      if (card.learn) {
        this.owned.push(card.skill);
        if (this.cd[card.skill] !== undefined) this.cd[card.skill] = 0.3;
      } else if (card.id === 'repair') {
        this.wallHp = Math.min(this.wallMax, this.wallHp + this.wallMax * 0.2);
      } else if (card.id === 'gold') {
        this.coins += 40 * this.diff.reward;
      } else {
        card.apply(this.S);
      }
      this.cardLv[card.id] = (this.cardLv[card.id] || 0) + 1;
      this.pendingPicks--;
      if (this.pendingPicks > 0) this.cards = this.rollCards();
      else { this.cards = null; this.state = 'run'; }
    }

    // 自动选卡：先补满技能位，再拿紫卡，城墙危险时修墙
    autoPickIndex(cards) {
      let best = 0, bs = -1e9;
      cards.forEach((c, i) => {
        let s = this.rand() * 1.2;
        if (c.learn) s += this.owned.length < 5 ? 3 : 0;
        if (c.rare) s += 2;
        if (/dmg/.test(c.id)) s += 1.2;
        if (c.id === 'repair') s += this.wallHp < this.wallMax * 0.45 ? 6 : -1;
        if (c.id === 'gold') s -= 1;
        if (s > bs) { bs = s; best = i; }
      });
      return best;
    }

    // ---------- 存档 ----------
    serialize() {
      return {
        v: 1, diff: this.diff, S: this.S, cardLv: this.cardLv, owned: this.owned,
        wave: this.wave, waveT: this.waveT, spawnList: this.spawnList.slice(this.spawnIdx),
        level: this.level, xp: this.xp, pendingPicks: this.pendingPicks + (this.state === 'choose' ? 0 : 0),
        wallHp: this.wallHp, wallMax: this.wallMax, kills: this.kills, coins: this.coins, time: this.time,
        cd: this.cd, dmgBySkill: this.dmgBySkill,
        enemies: this.enemies.filter(e => e.alive).map(e => [e.type, e.elite ? 1 : 0, e.boss ? 1 : 0, Math.round(e.x), Math.round(e.y), e.hp, e.maxHp]),
      };
    }

    static restore(data, opt) {
      const g = new Game(Object.assign({}, opt, { diff: data.diff }));
      Object.assign(g, {
        S: data.S, cardLv: data.cardLv, owned: data.owned, wave: data.wave, waveT: data.waveT,
        spawnList: data.spawnList, spawnIdx: 0, level: data.level, xp: data.xp, pendingPicks: data.pendingPicks,
        wallHp: data.wallHp, wallMax: data.wallMax, kills: data.kills, coins: data.coins, time: data.time,
        cd: data.cd, dmgBySkill: data.dmgBySkill || {},
      });
      g.enemies = data.enemies.map(a => {
        const e = g.makeEnemy(a[0], !!a[1], !!a[2]);
        e.x = a[3]; e.y = Math.min(a[4], g.wallY - e.r * 0.6); e.hp = a[5]; e.maxHp = a[6];
        return e;
      });
      g.state = 'run';
      if (g.pendingPicks > 0) { g.cards = g.rollCards(); g.state = 'choose'; }
      return g;
    }
  }

  const ENGINE = { Game, fmtNum, PAD_ORDER, W };
  if (typeof module !== 'undefined' && module.exports) module.exports = ENGINE;
  root.ZD_ENGINE = ENGINE;
})(typeof window !== 'undefined' ? window : globalThis);

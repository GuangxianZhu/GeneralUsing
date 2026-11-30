// Canvas 2D 渲染：有贴图用贴图（js/sprites.js），没有或没加载完退回几何画法
(function (root) {
  'use strict';
  const { SKILLS, ENEMIES, TERRAIN } = root.ZD_DATA;
  const { W } = root.ZD_ENGINE;
  // 缓存里新旧文件混着时 sprites.js 可能还没有：用空实现，全部走几何画法
  const AA = root.ZD_ART || { img: () => null, count: () => 0, has: () => false, tinted: () => null, rig: () => null, progress: 1,
    canvasOf: (w, h) => { const c = document.createElement('canvas'); c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h)); return c; } };
  const RIG = root.ZD_RIG;
  // 设置里关掉「贴图画面」时全部返回空，走几何画法
  let artOn = true;
  const A = {
    img: (id, k) => artOn ? AA.img(id, k) : null,
    count: id => artOn ? AA.count(id) : 0,
    has: id => artOn && AA.has(id),
    tinted: (id, k, c, a) => artOn ? AA.tinted(id, k, c, a) : null,
    rig: (id, t) => artOn ? AA.rig(id, t) : null,
    canvasOf: AA.canvasOf,
    get progress() { return AA.progress; },
  };
  const TAU = Math.PI * 2, DEG = Math.PI / 180;
  const PX = 1.25;   // 贴图像素 / 游戏单位

  // ---------------------------------------------------------------- 贴图对应表
  const ENEMY_ART = {
    walker: ['z_walker_farmer', 'z_walker_worker', 'z_walker_woman'],
    runner: ['z_runner'], shield: ['z_shield'], flyer: ['z_flyer'], bloater: ['z_bloater'], dog: ['z_dog'],
    rammer: ['z_rammer'], toxic: ['z_toxic'], spitter: ['z_spitter'], drowner: ['z_drowner'],
  };
  // 还没出图的怪：借已有角色染色顶替。[贴图, 颜色, 染色量, 贴图原本对应的怪]
  const STAND_IN = {
    rammer: ['z_walker_worker', '#c0392b', 0.45, 'walker'],
    toxic: ['z_bloater', '#7fdc3a', 0.4, 'bloater'],
    spitter: ['z_walker_woman', '#9a6a3a', 0.45, 'walker'],
    drowner: ['z_walker_farmer', '#2f8f8a', 0.5, 'walker'],
  };
  // 区域专属 BOSS：按这一波的特色怪认区域；自由挑战没有特色怪，按波数轮换
  const BOSS = { dog: ['boss_farm', '农场屠夫'], rammer: ['boss_highway', '重装撞击者'], drowner: ['boss_port', '锚链巨尸'], toxic: ['boss_chem', '毒罐巨人'], spitter: ['boss_city', '实验体'] };
  const BOSS_ORDER = ['dog', 'rammer', 'drowner', 'toxic', 'spitter'];
  function bossOf(g) {
    const sp = g.specialAt ? g.specialAt(g.wave) : g.special;
    const k = BOSS[sp] ? sp : BOSS_ORDER[Math.floor(g.wave / 10) % BOSS_ORDER.length];
    return { id: BOSS[k][0], name: BOSS[k][1] };
  }
  // 怪叫声：出场时按概率叫一声，平时随机挑场上一只低吼
  const Z_SND = { walker: 'z_walker', runner: 'z_runner', shield: 'z_walker', flyer: 'z_flyer', bloater: 'z_bloater', dog: 'z_dog', rammer: 'z_rammer', drowner: 'z_drowner', toxic: 'z_toxic', spitter: 'z_spitter' };
  const SPAWN_P = { walker: 0.2, runner: 0.45, shield: 0.12, flyer: 0.4, bloater: 0.8, dog: 0.6, rammer: 0, drowner: 1, toxic: 0.5, spitter: 0.5 };
  // 环境底噪和偶尔一声，按地形
  const AMB = { plain: ['amb_wind'], fog: ['amb_wind'], rain: ['amb_rain'], bridge: ['amb_wind', 'amb_waves'], night: ['amb_wind', 'amb_night'], snow: ['amb_snow'],
    highway: ['amb_wind'], dock: ['amb_waves', 'amb_wind'], chemical: ['amb_hum'], ruins: ['amb_wind', 'amb_fire'] };
  const AMB_ONE = { plain: 'crow', fog: 'crow', night: 'owl', bridge: 'gull', dock: 'gull', chemical: 'drip', ruins: 'far_boom', highway: 'far_boom', snow: 'crow' };
  const HERO_ART = { rifle: 'hero', shotgun: 'hero_shotgun', sniper: 'hero_sniper', gatling: 'hero_gatling', flamer: 'hero_flamer', railgun: 'hero_railgun' };
  const BG_ART = { plain: 'bg_plain', fog: 'bg_plain', night: 'bg_plain', rain: 'bg_rain', bridge: 'bg_bridge', snow: 'bg_snow', highway: 'bg_highway', dock: 'bg_dock', chemical: 'bg_chemical', ruins: 'bg_ruins' };
  const BG_STAND_IN = { highway: 'bg_plain', dock: 'bg_bridge', chemical: 'bg_plain', ruins: 'bg_plain' };
  // 路面两侧的道具 [id, 游戏里最长边]
  const PROP_SIZE = {
    prop_car_a: 150, prop_car_b: 150, prop_tractor: 130, prop_barrier: 80, prop_crates: 80, prop_haybale: 76, prop_fence: 70,
    prop_pole: 160, prop_scarecrow: 110, prop_drum: 56, prop_tires: 60, prop_bush: 64, prop_deadtree: 180, prop_rocks: 56,
  };
  const PROPS = {
    plain: ['prop_car_a', 'prop_car_b', 'prop_tractor', 'prop_barrier', 'prop_crates', 'prop_haybale', 'prop_fence', 'prop_pole', 'prop_scarecrow', 'prop_drum', 'prop_tires', 'prop_bush', 'prop_bush', 'prop_deadtree', 'prop_rocks'],
    snow: ['prop_car_a', 'prop_barrier', 'prop_drum', 'prop_deadtree', 'prop_rocks'],
    highway: ['prop_car_a', 'prop_car_b', 'prop_barrier', 'prop_barrier', 'prop_tires', 'prop_drum', 'prop_pole', 'prop_bush'],
    chemical: ['prop_drum', 'prop_drum', 'prop_barrier', 'prop_crates', 'prop_tires', 'prop_pole'],
    ruins: ['prop_car_a', 'prop_car_b', 'prop_barrier', 'prop_rocks', 'prop_rocks', 'prop_crates', 'prop_tires', 'prop_deadtree', 'prop_drum'],
  };
  PROPS.fog = PROPS.night = PROPS.rain = PROPS.plain;
  // 贴花染色：血迹压暗，冰霜偏蓝（原图太亮，浅色路面上像白斑）
  const BLOOD = { a: 0.6, tint: ['#3a0505', 0.4] };
  const FROST = ['#9fd4ff', 0.55];
  const DECAL_LIFE = { dc_blood: 9, dc_scorch: 10, dc_crater: 14, dc_frost: 3.5, dc_corpse: 6 };

  function deathKind(t) {
    if (t === 'explosive' || t === 'ram') return 'blast';
    if (t === 'ice') return 'ice';
    if (t === 'electric' || t === 'fire' || t === 'burn') return 'burn';
    return 'shot';
  }
  function hash(n) { n = (n ^ 61) ^ (n >>> 16); n = n + (n << 3); n = n ^ (n >>> 4); n = Math.imul(n, 0x27d4eb2d); return ((n ^ (n >>> 15)) >>> 0) / 4294967296; }
  function seedOf(str) { let h = 2166136261; for (let i = 0; i < str.length; i++) h = Math.imul(h ^ str.charCodeAt(i), 16777619); return (h >>> 0) || 1; }
  function fit(im, L) {   // 最长边缩放到 L
    const w = im.naturalWidth || im.width, h = im.naturalHeight || im.height, k = L / Math.max(w, h);
    return [w * k, h * k];
  }

  // 数字图集：把 0-9 . K M 预先画好，伤害数字用 drawImage 拼，比 fillText 快很多
  // 按 2 倍尺寸画、画的时候缩一半（高分屏不糊）；字体 DY 加载好以后重建一次
  const NUM_FONT = '"DY", "Arial Black", "Helvetica Neue", Arial, sans-serif';
  function buildAtlas(size, fill, stroke) {
    const R = 2, sz = size * R;
    const chars = '0123456789.KM';
    const c = document.createElement('canvas');
    const x = c.getContext('2d');
    const font = `${sz}px ${NUM_FONT}`;
    x.font = font;
    const pad = Math.ceil(sz * 0.2);
    const glyphs = {};
    let cur = 0;
    for (const ch of chars) {
      const w = Math.ceil(x.measureText(ch).width) + pad * 2;
      glyphs[ch] = { sx: cur, w };
      cur += w;
    }
    const h = Math.ceil(sz * 1.3) + pad * 2;
    c.width = cur; c.height = h;
    x.font = font; x.textBaseline = 'middle'; x.lineJoin = 'round';
    let fs = fill;
    if (Array.isArray(fill)) {                       // 竖向渐变
      fs = x.createLinearGradient(0, h / 2 - sz * 0.5, 0, h / 2 + sz * 0.5);
      fill.forEach((col, i) => fs.addColorStop(i / (fill.length - 1), col));
    }
    x.lineWidth = Math.max(5, sz * 0.2); x.strokeStyle = stroke; x.fillStyle = fs;
    for (const ch of chars) {
      const g = glyphs[ch];
      x.strokeText(ch, g.sx + pad, h / 2);
      x.fillText(ch, g.sx + pad, h / 2);
    }
    return { canvas: c, glyphs, h, pad, R };
  }

  function createRenderer(canvas) {
    const ctx = canvas.getContext('2d', { alpha: false });
    let atlases = [];
    function buildAtlases() {
      atlases = [
        buildAtlas(26, ['#ffffff', '#ffffff', '#c9cdd2'], '#16130c'),          // 普通
        buildAtlas(38, ['#fff3a0', '#ffb02e', '#ff3a22'], '#2a0505'),          // 暴击
        buildAtlas(20, ['#ffe0b0', '#ff9a3c'], '#2a1405'),                     // 燃烧
      ];
    }
    buildAtlases();
    if (document.fonts && document.fonts.load) document.fonts.load('40px DY').then(f => { if (f && f.length) buildAtlases(); }).catch(() => {});
    let view = { H: 1280, scale: 1, ox: 0, oy: 0, dpr: 1 };
    let maxDen = 1.25;   // 画布最多几像素 / 游戏单位（设置「画面清晰度」）
    let bg = null, bgKey = '';
    let K = 1, TX = 0, TY = 0;   // 当前帧的基础变换（游戏单位 → 画布像素）
    let dark = null, fogC = null;   // 夜晚黑幕、雾的离屏画布

    // ---------------------------------------------------------------- 画面状态（每局重置）
    let G = null, lastT = 0, dt = 0;
    let AS = new WeakMap(), seen = new WeakSet();
    let decals = [], parts = [], bursts = [], pickups = [], addFx = [];
    const padCd = {}, padFire = {};
    let tankShotT = -9;
    let lastShots = 0, lastLevel = 1, sparksLeft = 0, lastWall = 0, lowWarned = false, apcRun = false;
    let lastWave = 0, banner = null;   // 波次横幅
    let S = null;   // 音效（ZD_AUDIO），没开就是 null
    const snd = (n, k, pan) => { if (S) S.play(n, k, pan); };
    const panOf = x => (x / W - 0.5) * 1.4;
    let Amb = null;   // 环境音（暂停、选卡时也响），没开就是 null
    let heard = new WeakSet(), groanT = 1.5, ambT = 5, bossStepT = 0, hbT = 0;
    let lastScroll = 0, scrollStep = 0, lastCp = 0, coreSeen = false;   // 攻城：地面滚动、检查点和核心的提示
    let wrecks = [], later = [], SS = new WeakMap();   // 攻城：倒塌中的建筑和路上的残骸、延时特效、建筑的画面状态
    let cvSmokeT = 0, cvDustT = 0, cvHurtT = 0;        // 攻城：车头排气、履带扬尘、残血冒烟
    const SHOT = { rifle: 'shot_rifle', shotgun: 'shot_shotgun', sniper: 'shot_sniper', gatling: 'shot_gatling', railgun: 'shot_rail' };
    function reset(g) {
      G = g; lastT = g.time; AS = new WeakMap(); seen = new WeakSet();
      decals = []; parts = []; bursts = []; pickups = [];
      for (const k in padCd) delete padCd[k];
      for (const k in padFire) delete padFire[k];
      lastShots = g.shots || 0; lastLevel = g.level; lastWall = g.wallHp; lowWarned = false; apcRun = false;
      lastWave = g.time < 1 ? 0 : g.wave; banner = null;
      lastScroll = g.scrollY || 0; scrollStep = 0; lastCp = g.cp ? g.cp.sec : 0; coreSeen = !!g.coreDead;
      wrecks = []; later = []; SS = new WeakMap(); cvSmokeT = cvDustT = cvHurtT = 0;
      heard = new WeakSet(); for (const e of g.enemies) heard.add(e);   // 读档时场上已有的怪不再叫
      groanT = 1.5; ambT = 4 + Math.random() * 6; bossStepT = 0; hbT = 0;
      for (const k in g.fx) for (const o of g.fx[k]) seen.add(o);
      g.dead.length = 0;
    }

    function resize() {
      const cw = window.innerWidth, ch = window.innerHeight;
      const H = Math.max(1100, Math.min(1650, Math.round(W * ch / cw)));
      const scale = Math.min(cw / W, ch / H);
      // 画布密度封顶：标准 = 贴图存储分辨率 1.25 px / 游戏单位，手机不受影响，4K 大屏全屏时像素数降到约 4 成
      const dpr = Math.min(window.devicePixelRatio || 1, 2, maxDen / scale);
      canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr);
      canvas.style.width = cw + 'px'; canvas.style.height = ch + 'px';
      view = { H, scale, ox: (cw - W * scale) / 2, oy: (ch - H * scale) / 2, dpr };
      bgKey = ''; dark = null;
      return view;
    }

    // ---------------------------------------------------------------- 绘图小工具
    function base() { ctx.setTransform(K, 0, 0, K, TX, TY); }
    // 以 (ax, ay) 比例为锚点，放在 (x, y)，旋转 rot
    function rimg(im, x, y, w, h, rot, ax, ay) {
      const c = Math.cos(rot), s = Math.sin(rot);
      ctx.setTransform(K * c, K * s, -K * s, K * c, TX + K * x, TY + K * y);
      ctx.drawImage(im, -w * ax, -h * ay, w, h);
    }
    function img(im, x, y, w, h, ax, ay) { ctx.drawImage(im, x - w * ax, y - h * ay, w, h); }

    // ---------------------------------------------------------------- 背景
    function buildBackground(H, g) {
      const terrain = g.terrain;
      let tex = A.img(BG_ART[terrain]), standIn = false;
      if (!tex && BG_STAND_IN[terrain]) { tex = A.img(BG_STAND_IN[terrain]); standIn = !!tex; }
      // 攻城：地面要上下循环滚动，画布高度取整到地面图 / 虚线的整数倍，接缝才对得上
      if (!tex) return buildGeoBackground(g.attack ? Math.ceil(H / 90) * 90 : H, terrain, g.T.road, !!(TERRAIN[terrain] || {}).water);
      let th = tex.naturalHeight * W / tex.naturalWidth;
      const wallY0 = g.wallY;
      if (g.attack) { th = Math.max(1, Math.round(th)); H = Math.ceil(H / th) * th; g = { terrain, T: g.T, ctx: g.ctx, wallY: H }; }
      const c = A.canvasOf(W, H), x = c.getContext('2d');
      for (let y = 0; y < H; y += th) x.drawImage(tex, 0, y, W, th + 1);
      let s = seedOf(String((g.ctx && g.ctx.id) || terrain) + terrain);
      const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
      if (standIn) overlayTerrain(x, H, terrain, g.T.road, rnd);
      if (terrain === 'rain') {
        for (let i = 0; i < 7; i++) {
          const im = A.img('dc_puddle', i);
          if (!im) break;
          const [w, h] = fit(im, 90 + rnd() * 90);
          x.globalAlpha = 0.75; x.drawImage(im, 90 + rnd() * (W - 180) - w / 2, rnd() * (g.wallY - 60) - h / 2, w, h);
        }
        x.globalAlpha = 1;
      }
      // 道具：路面两侧，据点 id 做种子
      const list = PROPS[terrain];
      if (list) {
        const items = [];
        for (const side of [0, 1]) {
          for (let y = (g.wallY === wallY0 ? 40 : 200) + rnd() * 80; y < g.wallY - 40; y += 90 + rnd() * 120) {
            const id = list[(rnd() * list.length) | 0];
            const im = A.img(id, (rnd() * 2) | 0);
            if (!im) continue;
            const [w, h] = fit(im, PROP_SIZE[id] * (0.85 + rnd() * 0.3));
            const cx = side ? W - 24 - rnd() * 40 : 24 + rnd() * 40;
            items.push([im, cx, y, w, h, side && rnd() < 0.5]);
          }
        }
        items.sort((a, b) => a[2] - b[2]);
        for (const [im, cx, y, w, h, flip] of items) {
          let src = im;
          if (terrain === 'snow') {   // 雪地：提亮
            src = A.canvasOf(im.naturalWidth, im.naturalHeight);
            const t = src.getContext('2d');
            t.drawImage(im, 0, 0); t.globalCompositeOperation = 'source-atop'; t.globalAlpha = 0.35; t.fillStyle = '#eef4f8'; t.fillRect(0, 0, src.width, src.height);
          }
          x.fillStyle = 'rgba(0,0,0,0.22)'; x.beginPath(); x.ellipse(cx, y, w * 0.42, h * 0.08 + 4, 0, 0, TAU); x.fill();
          x.save(); x.translate(cx, y); if (flip) x.scale(-1, 1);
          x.drawImage(src, -w / 2, -h, w, h);
          x.restore();
        }
      }
      return c;
    }

    // 新区域还没出地面图时，在借用的地面上补画特征
    function overlayTerrain(x, H, terrain, road, rnd) {
      if (terrain === 'highway') {
        x.strokeStyle = 'rgba(235,235,235,0.55)'; x.lineWidth = 4; x.setLineDash([46, 54]);
        x.beginPath(); x.moveTo(W / 2 - 140, 0); x.lineTo(W / 2 - 140, H); x.moveTo(W / 2 + 140, 0); x.lineTo(W / 2 + 140, H); x.stroke();
        x.setLineDash([]);
      } else if (terrain === 'chemical') {
        for (let i = 0; i < 22; i++) {
          x.fillStyle = 'rgba(120,200,60,0.16)';
          x.beginPath(); x.ellipse(110 + rnd() * (W - 220), rnd() * H, 20 + rnd() * 40, 10 + rnd() * 18, rnd() * 3, 0, TAU); x.fill();
        }
        for (let y = 0; y < H; y += 36) { x.fillStyle = (y / 36) % 2 ? '#d8b03a' : '#26231c'; x.fillRect(84, y, 10, 36); x.fillRect(W - 94, y, 10, 36); }
      } else if (terrain === 'ruins') {
        x.fillStyle = 'rgba(60,55,50,0.25)'; x.fillRect(0, 0, W, H);
        x.strokeStyle = 'rgba(15,15,15,0.55)'; x.lineWidth = 3;
        for (let i = 0; i < 9; i++) {
          let cx = 110 + rnd() * (W - 220), cy = rnd() * H;
          x.beginPath(); x.moveTo(cx, cy);
          for (let k = 0; k < 5; k++) { cx += (rnd() - 0.5) * 70; cy += 15 + rnd() * 30; x.lineTo(cx, cy); }
          x.stroke();
        }
      }
    }

    function buildGeoBackground(H, terrain, road, water) {
      const c = A.canvasOf(W, H);
      const x = c.getContext('2d');
      const snow = terrain === 'snow', bridge = terrain === 'bridge' || water, highway = terrain === 'highway';
      x.fillStyle = snow ? '#c9cfd3' : '#3a3d37'; x.fillRect(0, 0, W, H);
      if (bridge) {
        x.fillStyle = '#26404c'; x.fillRect(0, 0, W, H);
        x.fillStyle = '#4b4e48'; x.fillRect(road[0] - 20, 0, road[1] - road[0] + 40, H);
        x.fillStyle = '#7b7f78';
        x.fillRect(road[0] - 26, 0, 8, H); x.fillRect(road[1] + 18, 0, 8, H);
        for (let y = 0; y < H; y += 60) { x.fillRect(road[0] - 30, y, 16, 10); x.fillRect(road[1] + 14, y, 16, 10); }
      } else {
        x.fillStyle = snow ? '#e4e8ea' : '#2f3530'; x.fillRect(0, 0, 90, H); x.fillRect(W - 90, 0, 90, H);
        x.fillStyle = snow ? '#9da3a6' : '#44473f'; x.fillRect(90, 0, W - 180, H);
      }
      let s = 7;
      const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
      for (let i = 0; i < 260; i++) {
        x.fillStyle = rnd() < 0.5 ? 'rgba(0,0,0,0.07)' : 'rgba(255,255,255,0.03)';
        x.beginPath(); x.arc(rnd() * W, rnd() * H, 4 + rnd() * 22, 0, TAU); x.fill();
      }
      for (let i = 0; i < 40; i++) {
        x.fillStyle = bridge ? 'rgba(120,170,190,0.18)' : snow ? 'rgba(255,255,255,0.6)' : 'rgba(40,70,40,0.5)';
        x.beginPath(); x.arc(rnd() < 0.5 ? rnd() * 80 : W - rnd() * 80, rnd() * H, 10 + rnd() * 26, 0, TAU); x.fill();
      }
      if (terrain === 'chemical' || terrain === 'ruins') overlayTerrain(x, H, terrain, road, rnd);
      x.strokeStyle = 'rgba(220,210,170,0.18)'; x.lineWidth = 6; x.setLineDash([40, 50]);
      x.beginPath(); x.moveTo(W / 2, 0); x.lineTo(W / 2, H); x.stroke();
      if (highway) {
        x.beginPath(); x.moveTo(W / 2 - 140, 0); x.lineTo(W / 2 - 140, H); x.moveTo(W / 2 + 140, 0); x.lineTo(W / 2 + 140, H); x.stroke();
        x.setLineDash([]); x.strokeStyle = 'rgba(240,240,240,0.35)'; x.lineWidth = 5;
        x.beginPath(); x.moveTo(96, 0); x.lineTo(96, H); x.moveTo(W - 96, 0); x.lineTo(W - 96, H); x.stroke();
      }
      x.setLineDash([]);
      return c;
    }

    // ---------------------------------------------------------------- 粒子、贴花、死亡
    // 粒子：伪 3D，z 是离地高度
    function part(id, k, x, y, o) {
      if (parts.length > 320) return;
      const p = { id, k, x, y, z: 0, vx: 0, vy: 0, vz: 0, g: 0, rot: 0, vr: 0, s0: 20, s1: 20, t: 0, T: 0.5, a: 1, add: false, tint: null, fade: 0.4 };
      Object.assign(p, o);
      parts.push(p);
    }
    function decal(id, x, y, size, o) {
      const n = A.count(id);
      if (!n) return;
      if (id === 'dc_corpse' && decals.filter(d => d.id === 'dc_corpse').length >= 14) return;
      if (decals.length > 90) decals.shift();
      const T = DECAL_LIFE[id] || 8;
      decals.push(Object.assign({ id, k: (Math.random() * n) | 0, x, y, s: size, rot: Math.random() * TAU, t: 0, T, a: 1, delay: 0 }, o));
    }

    function stOf(e) {
      let s = AS.get(e);
      if (!s) { s = { walk: hash(e.uid) * 3, ly: e.y, lh: e.hitT, rig: null, draw: 0, tryT: -1 }; AS.set(e, s); }
      if (!s.rig && G.time - s.tryT > 0.5) {
        s.tryT = G.time;
        const list = ENEMY_ART[e.type];
        const id = list ? list[e.uid % list.length] : null;
        let b = id && A.has(id) ? A.rig(id) : null, draw = b ? b.def.draw : 0;
        if (e.boss) {                   // BOSS 专属图：画多高按 rigs.js 的 draw（整只的高度），不跟半径走
          const bi = s.boss || (s.boss = bossOf(G));
          const bb = A.has(bi.id) ? A.rig(bi.id) : null;
          if (bb) { b = bb; draw = bb.def.draw * e.def.r / e.r; }
        }
        const si = STAND_IN[e.type];
        if (!b && si && !(id && A.has(id))) {
          b = A.rig(si[0], [si[1], si[2]]);
          if (b) draw = b.def.draw * ENEMIES[e.type].r / ENEMIES[si[3]].r;
        }
        if (b) { s.rig = b; s.draw = draw; }
      }
      return s;
    }

    function onDeath(e) {
      if (e.struct) { structDeath(e); return; }
      const s = AS.get(e) || stOf(e);
      const kind = deathKind(e.lastDmg);
      const foot = e.y + e.r - (e.fly ? 28 : 0);
      const H = s.rig ? s.draw * e.r / e.def.r : e.r * 2.2, cy = foot - H * 0.5;
      if (s.rig && bursts.length < 50) {
        const T = RIG.pose(s.rig, { walk: s.walk, atk: -1, hit: 0 });
        const life = { shot: 1.3, blast: 1.6, ice: 1.2, burn: 1.5 }[kind];
        bursts.push({ b: s.rig, st: RIG.burst(s.rig, kind, e.uid * 7 + 3, T), x: e.x, y: e.y + e.r, sc: H / s.rig.H, life, fly: e.fly });
      }
      const big = e.elite || e.boss;
      if (kind === 'shot') {
        part('fx_bloodmist', e.uid, e.x, cy, { s0: H * 0.4, s1: H * 0.9, T: 0.35, rot: Math.random() * TAU });
        decal('dc_blood', e.x, e.y + e.r * 0.6, H * 0.42, BLOOD);
        if (!e.fly && e.def !== ENEMIES.dog && (big || Math.random() < 0.35)) decal('dc_corpse', e.x, e.y + e.r * 0.3, H * 0.95, { delay: 0.95, rot: (Math.random() - 0.5) * 0.8 });
      } else if (kind === 'blast') {
        decal('dc_blood', e.x, e.y + e.r * 0.6, H * 0.5, BLOOD);
        for (let i = 0; i < (big ? 5 : 2); i++) {
          part('fx_gib', (Math.random() * 4) | 0, e.x, e.y + e.r, { z: H * 0.5, vx: (Math.random() - 0.5) * 260, vy: (Math.random() - 0.5) * 80, vz: 160 + Math.random() * 220, g: 900, vr: (Math.random() - 0.5) * 14, s0: 16, s1: 16, T: 1.1 });
        }
      } else if (kind === 'ice') {
        for (let i = 0; i < 3; i++) part('fx_iceshard', i, e.x + (Math.random() - 0.5) * e.r, cy, { vx: (Math.random() - 0.5) * 120, vy: -40 - Math.random() * 60, s0: H * 0.3, s1: H * 0.45, T: 0.45, add: true, rot: (Math.random() - 0.5) * 1.2 });
        decal('dc_frost', e.x, e.y + e.r * 0.5, H * 0.6, { T: 2.5, a: 0.4, tint: FROST });
      } else {
        part('fx_ash', 0, e.x, cy, { vy: -30, s0: H * 0.5, s1: H * 1.1, T: 1.1, a: 0.8, tint: ['#3a3430', 0.6] });
      }
      if (e.def.toxic) {
        for (let i = 0; i < 3; i++) part('fx_smoke', i, e.x + (i - 1) * 30, cy, { vx: (i - 1) * 25, vy: -12, s0: 90, s1: 190, T: 1.4, a: 0.75, tint: ['#79d23a', 0.75], rot: i });
      }
      // 金币、经验球飞向 HUD
      if (pickups.length < 30 && (big || Math.random() < 0.25)) {
        pickups.push({ id: 'drop_coin', x0: e.x, y0: cy, tx: W - 70, ty: view.H - 96, t: -Math.random() * 0.15, T: 0.75, s: big ? 30 : 22 });
        if (Math.random() < 0.6) pickups.push({ id: 'fx_xporb', x0: e.x + 10, y0: cy, tx: W / 2, ty: 70, t: -0.1, T: 0.7, s: 24, add: true });
      }
    }

    function onBoom(o) {
      const fire = !/^#(5fb8d8|7fd43a|6fe08a|b0507a)/.test(o.c);
      if (o.c === '#7fd43a') return;   // 毒雾：死亡时已出烟
      if (!fire) return;
      if (o.r >= 110) decal('dc_crater', o.x, o.y, o.r * 0.9, { rot: 0, a: 0.85 });
      else if (o.r >= 80 || (o.r >= 55 && Math.random() < 0.25)) decal('dc_scorch', o.x, o.y, o.r * 1.15, { a: 0.5 });
      if (o.r >= 60) {
        for (let i = 0; i < (o.r >= 100 ? 3 : 1); i++) part('fx_smoke', i + o.x, o.x + (Math.random() - 0.5) * o.r * 0.6, o.y - o.r * 0.2, { vy: -25, vx: (Math.random() - 0.5) * 30, s0: o.r * 0.8, s1: o.r * 1.8, T: 1.3, a: 0.55, tint: ['#3d3833', 0.7], rot: Math.random() * TAU, delay: 0.1 });
        for (let i = 0; i < 4; i++) part('fx_ember', 0, o.x, o.y, { vx: (Math.random() - 0.5) * 300, vy: (Math.random() - 0.5) * 120, vz: 100 + Math.random() * 200, g: 500, s0: 14, s1: 6, T: 0.7, add: true });
      }
    }
    function onIce(o) {
      decal('dc_frost', o.x, o.y, o.r * 1.7, { T: 3.5, a: 0.45, tint: FROST });
      for (let i = 0; i < 4; i++) {
        const a = Math.random() * TAU;
        part('fx_iceshard', i, o.x + Math.cos(a) * o.r * 0.4, o.y + Math.sin(a) * o.r * 0.3, { vx: Math.cos(a) * 120, vy: Math.sin(a) * 60 - 30, s0: 26, s1: 40, T: 0.5, add: true, rot: a + Math.PI / 2 });
      }
    }

    // 每帧：吃掉引擎这一帧的事件，推进粒子
    function step(g) {
      g.vis = true;
      if (g !== G) reset(g);
      dt = Math.max(0, Math.min(0.1, g.time - lastT)); lastT = g.time;
      // 攻城：贴花、粒子、尸块跟着地面往下走
      scrollStep = (g.scrollY || 0) - lastScroll; lastScroll = g.scrollY || 0;
      if (scrollStep) {
        for (const d of decals) d.y += scrollStep;
        for (const p of parts) p.y += scrollStep;
        for (const b of bursts) b.y += scrollStep;
        for (const w of wrecks) w.y += scrollStep;
        for (const l of later) if (l.y !== undefined) l.y += scrollStep;
        if (decals.length && decals[0].y > g.wallY + 40) decals = decals.filter(d => d.y <= g.wallY + 40);
      }
      const D = g.dead;
      if (D.length) {
        const kinds = { shot: 0, blast: 0, ice: 0, burn: 0 };
        let big = 0, px = 0;
        let nz = 0;
        for (let i = Math.max(0, D.length - 40); i < D.length; i++) {
          const e = D[i]; onDeath(e);
          if (e.struct) continue;   // 建筑倒塌有自己的声音
          kinds[deathKind(e.lastDmg)]++; px = e.x; nz++;
          if (e.boss) big = 2; else if (e.elite && !big) big = 1;
        }
        D.length = 0;
        let k = 'shot';
        for (const x in kinds) if (kinds[x] > kinds[k]) k = x;
        if (nz) snd(k === 'shot' ? 'death' : 'death_' + k, 1, panOf(px));
        if (big === 2) { snd('boss_die'); if (S) S.vibe([120, 60, 220]); } else if (big) snd('death_big', 1, panOf(px));
      }
      const F = g.fx;
      for (const o of F.booms) if (!seen.has(o)) {
        seen.add(o); onBoom(o);
        if (o.c === '#7fd43a') snd('gas'); else if (o.c === '#5fb8d8') snd('splash'); else if (o.c === '#6fe08a') snd('heal');
        else if (o.c === '#b0507a') snd('nest_spit', 1, panOf(o.x));   // 尸巢吐怪
        else if (o.r >= 60) snd('boom', o.r / 100); else snd('boom_small');
      }
      for (const o of F.ices) if (!seen.has(o)) { seen.add(o); onIce(o); snd('ice'); }
      for (const o of F.lances) if (!seen.has(o)) { seen.add(o); if (!o.rail) snd('zap'); }
      for (const o of F.lasers) if (!seen.has(o)) {
        seen.add(o);
        snd(o.c === '#c8ff7a' ? 'laser' : o.c === '#8cc8ff' ? 'chain' : o.c === '#e0b070' ? 'spit' : o.c === '#ffe27a' ? 'heli_gun' : 'laser');
      }
      for (const o of F.planes) if (!seen.has(o)) { seen.add(o); snd('jet'); }
      for (const o of F.shells) if (!seen.has(o)) { seen.add(o); snd(o.kind === 'tank' ? 'cannon' : 'launch'); if (o.kind === 'tank') tankShotT = g.time; }
      if (g.level > lastLevel) { part('fx_levelup', 0, g.heroX, g.heroY - 40, { s0: 80, s1: 320, T: 0.7, add: true }); lastLevel = g.level; snd('levelup'); if (S) S.vibe(15); }
      // 新的一波：横幅；BOSS 波换红色警报
      if (g.wave !== lastWave) {
        lastWave = g.wave;
        if (!g.stress && g.wave > 0) {
          const L = g.spawnList || [];
          const boss = L.some(o => o.boss), elite = !boss && L.some(o => o.elite), last = !g.endless && g.wave === g.waves;
          const cpNew = g.attack && g.cp && g.cp.sec !== lastCp;
          if (g.attack) lastCp = g.cp ? g.cp.sec : 0;
          banner = {
            t0: g.time, T: boss ? 2.8 : 1.7, boss,
            title: boss ? 'BOSS 来袭' : g.endless ? `深渊 · 第 ${g.wave} 波` : g.attack ? (last ? '尸巢核心' : `第 ${g.wave} 段`) : `第 ${g.wave} 波`,
            sub: boss ? bossOf(g).name : g.attack ? (last ? '打掉它，收复据点' : cpNew ? '检查点已保存' : elite ? '精英出现' : '') : last ? '最后一波' : elite ? '精英出现' : '',
            hot: boss || last || elite || cpNew,
          };
          snd(boss ? 'siren' : last || elite ? 'wave_big' : 'wave');
          if (boss && S) S.vibe([90, 60, 90, 60, 90]);
        }
      }
      // 攻城：核心打掉了，提示清场
      if (g.attack && g.coreDead && !coreSeen) {
        coreSeen = true;
        let left = 0; for (const e of g.enemies) if (e.alive) left++;
        if (left) banner = { t0: g.time, T: 2, boss: false, title: '核心已毁', sub: '清掉剩下的僵尸', hot: true };
      }
      // 城墙挨打：声音 + 大伤害时震动
      if (g.wallHp < lastWall - 0.01) {
        const k = (lastWall - g.wallHp) / g.wallMax;
        snd('wall', k * 20);
        if (S && k > 0.025) S.vibe(40);
        if (S && !lowWarned && g.wallHp / g.wallMax < 0.25) { lowWarned = true; S.vibe([60, 40, 60]); }
      }
      lastWall = g.wallHp;
      if (S && !g.stress) monsterSounds(g);
      if (Amb && !g.stress) {
        for (const n of (AMB[g.terrain] || AMB.plain)) Amb.loop(n, true);
        let alive = 0; for (const e of g.enemies) if (e.alive) alive++;
        Amb.loop('amb_horde', true, Math.min(1, alive / 60));
      }
      const V = g.vehicle;
      if (S) {
        S.loop('flame', g.flameT > 0 && g.weapon.kind === 'flame');
        S.loop('heli', !!(V && V.id === 'heli' && V.active > 0));
        S.loop('convoy', !!g.attack && g.state === 'run' && dt > 0, g.blocked ? 1 : 0.5);   // 车队引擎：顶路障时吼起来
      }
      if (V && V.id === 'apc') { if (V.run && !apcRun) snd('engine'); apcRun = !!V.run; }
      heroStep(g);
      if (g.shots !== lastShots) {
        snd(SHOT[g.weaponId] || 'shot_rifle');
        heroFire(g);
        lastShots = g.shots;
      }
      if (g.terrain === 'rain' && dt > 0) {
        for (let i = 0; i < 2; i++) part('wx_splash', 0, Math.random() * W, Math.random() * (g.wallY - 20), { s0: 12, s1: 22, T: 0.22, add: true, a: 0.55 });
      }
      for (const d of decals) d.t += dt;
      decals = decals.filter(d => d.t < d.T + d.delay);
      for (const p of parts) {
        p.t += dt;
        p.vz -= p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt; p.rot += p.vr * dt;
        if (p.g && p.z < 0) { p.z = 0; p.vz = -p.vz * 0.3; p.vx *= 0.6; p.vy *= 0.6; p.vr *= 0.5; }
      }
      parts = parts.filter(p => p.t < p.T);
      for (const b of bursts) RIG.stepBurst(b.st, b.b, dt);
      bursts = bursts.filter(b => b.st.t < b.life);
      if (later.length) {
        const now = g.time, due = later.filter(l => l.at <= now);
        if (due.length) { later = later.filter(l => l.at > now); for (const l of due) l.fn(l); }
      }
      if (wrecks.length) {
        for (const w of wrecks) w.t += dt;
        wrecks = wrecks.filter(w => w.t < w.T && w.y < g.wallY + 140);
      }
      if (g.attack && dt > 0) convoyFx(g);
      for (const p of pickups) p.t += dt;
      pickups = pickups.filter(p => p.t < p.T);
    }

    function monsterSounds(g) {
      let alive = 0, pick = null, boss = null;
      for (const e of g.enemies) {
        if (!e.alive || e.struct) continue;
        alive++;
        if (!heard.has(e)) {           // 刚出场
          heard.add(e);
          if (e.boss) { snd('boss_roar'); S.vibe([60, 40, 140]); }
          else if (Math.random() < (SPAWN_P[e.type] || 0)) snd(Z_SND[e.type] || 'z_walker', 1, panOf(e.x));
        }
        if (e.y > 0 && Math.random() * alive < 1) pick = e;   // 蓄水池抽样：随机挑一只在场上的
        if (e.boss && e.y > 0) boss = e;
        const st = AS.get(e);
        if (!st) continue;
        if (e.charging && !st.chg) { st.chg = true; snd('z_rammer', 1, panOf(e.x)); }   // 撞车尸开始冲
        if (e.hitT !== st.chit) {      // 子弹打在盾上
          if (st.chit !== undefined && e.type === 'shield' && e.lastDmg === 'ballistic') snd('clang', 1, panOf(e.x));
          st.chit = e.hitT;
        }
      }
      groanT -= dt;
      if (groanT <= 0 && pick) { snd(Z_SND[pick.type] || 'z_walker', 1, panOf(pick.x)); groanT = (0.8 + Math.random() * 1.8) / Math.min(3, 1 + alive / 25); }
      bossStepT -= dt;
      if (boss && bossStepT <= 0 && !(boss.frozenT > 0 || boss.stunT > 0)) { snd('boss_step', 1, panOf(boss.x)); bossStepT = 0.65; }
      const hp = g.wallHp / g.wallMax;
      hbT -= dt;
      if (hp > 0 && hp < 0.3 && hbT <= 0) { snd('heartbeat'); hbT = hp < 0.15 ? 0.72 : 1.05; }
      ambT -= dt;
      if (ambT <= 0) { const n = AMB_ONE[g.terrain]; if (n) snd(n, 1, (Math.random() - 0.5) * 1.6); ambT = 7 + Math.random() * 12; }
    }

    // ---------------------------------------------------------------- 主绘制
    function drawNum(n, alpha) {
      const At = atlases[n.style], R = At.R;
      const s = n.s;
      // 刚出来时放大再回弹，暴击更大还抖一下
      const age = n.T - n.t, crit = n.style === 1;
      const pop = age < 0.14 ? 1 + (crit ? 0.9 : 0.35) * (1 - age / 0.14) : 1;
      const k = pop / R;
      const jx = crit && age < 0.25 ? (Math.random() - 0.5) * 6 * (1 - age / 0.25) : 0;
      let tw = 0;
      for (let i = 0; i < s.length; i++) tw += At.glyphs[s[i]].w - At.pad * 2;
      let x = n.x + jx - (tw / 2 + At.pad) * k;
      const y = n.y - At.h / 2 * k;
      ctx.globalAlpha = alpha;
      for (let i = 0; i < s.length; i++) {
        const gl = At.glyphs[s[i]];
        ctx.drawImage(At.canvas, gl.sx, 0, gl.w, At.h, x, y, gl.w * k, At.h * k);
        x += (gl.w - At.pad * 2) * k;
      }
    }

    // 性能测试用的开关（ui.js 的性能测试改它）：lod 一律整张画、noCache 走路也逐件画、noEnemies 不画怪、noNums 不画伤害数字、noAdd 不画叠加特效
    const DBG = window.__zdPerf || (window.__zdPerf = {});
    function draw(g, info) {
      const v = view;
      const want = !(info && info.art === false);
      if (want !== artOn) { artOn = want; bgKey = ''; G = null; }
      S = (info && info.sfx) || null;
      Amb = (info && info.amb) || null;
      step(g);
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.fillStyle = '#111'; ctx.fillRect(0, 0, canvas.width, canvas.height);
      const sx = g.shake ? (Math.random() - 0.5) * g.shake : 0;
      const sy = g.shake ? (Math.random() - 0.5) * g.shake : 0;
      K = v.scale * v.dpr; TX = (v.ox + sx) * v.dpr; TY = (v.oy + sy) * v.dpr;
      base();
      const key = `${v.H}|${g.terrain}|${(g.ctx && g.ctx.id) || ''}|${A.progress >= 1}|${artOn}|${!!g.attack}`;
      // 攻城：地面跟着车队往下滚，两张接着画
      const blit = () => { if (!g.attack) { ctx.drawImage(bg, 0, 0); return; } const o = (g.scrollY || 0) % bg.height; ctx.drawImage(bg, 0, o); ctx.drawImage(bg, 0, o - bg.height); };
      if (key !== bgKey) { bg = buildBackground(v.H, g); bgKey = key; }
      // 宽屏：战场两侧接着铺镜像的地面并压暗，不留黑边
      if (v.ox > 30) {
        const n = Math.ceil(v.ox / (W * v.scale));
        for (let i = 1; i <= n; i++) {
          for (const side of [-1, 1]) {
            ctx.save();
            const x0 = side < 0 ? -W * (i - 1) : W * (i + 1);
            ctx.translate(i % 2 ? x0 : (side < 0 ? -W * i : W * i), 0);
            if (i % 2) ctx.scale(-1, 1);
            blit();
            ctx.restore();
          }
        }
        const ext = W * (n + 1);
        ctx.fillStyle = 'rgba(8,10,12,0.72)';
        ctx.fillRect(-ext, 0, ext, v.H); ctx.fillRect(W, 0, ext, v.H);
      }
      ctx.save();
      ctx.beginPath(); ctx.rect(0, 0, W, v.H); ctx.clip();
      blit();
      const F = g.fx;
      addFx.length = 0;

      drawDecals(g);
      drawMines(g);
      drawFires(F, g);
      drawFields(F, g);
      drawIces(F);
      drawBarrels(g);
      drawBursts();
      if (!DBG.noEnemies) drawEnemies(g);
      drawFieldVehicle(g);
      drawBullets(g);
      drawShells(F);
      drawBooms(F);
      drawVacs(F);
      drawLances(F, g);
      drawLasers(F, g);
      drawParts(false);
      flushAdd();
      drawPlanes(F, g);

      drawWeather(g);
      if (g.attack) drawDusk(g);
      drawWall(g);
      drawParts(true);
      flushAdd();
      drawHeli(g);
      drawPickups();

      // 伤害数字
      if (!DBG.noNums) for (const n of g.nums) if (n.t > 0) drawNum(n, Math.min(1, n.t / n.T * 1.6));
      ctx.globalAlpha = 1;

      ctx.restore();
      drawAlarm(g);
      base();
      drawBanner(g);
      if (info !== null) drawHud(g, info);
    }

    // 城墙危急 / BOSS 来袭：屏幕四周一圈红光，一闪一闪
    function drawAlarm(g) {
      let a = 0;
      const hp = g.wallHp / g.wallMax;
      if (!g.stress && hp > 0 && hp < 0.3 && g.state !== 'lose') {
        const k = (0.3 - hp) / 0.3;
        a = (0.22 + 0.3 * k) * (0.65 + 0.35 * Math.sin(g.time * (hp < 0.15 ? 9 : 5.5)));
      }
      if (banner && banner.boss) {
        const t = g.time - banner.t0, f = Math.min(1, (banner.T - t) / 0.6);
        a = Math.max(a, 0.5 * f * (0.5 + 0.5 * Math.sin(t * 11)));
      }
      if (a < 0.01) return;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      const cw = canvas.width, ch = canvas.height;
      const gr = ctx.createRadialGradient(cw / 2, ch / 2, Math.min(cw, ch) * 0.5, cw / 2, ch / 2, Math.hypot(cw, ch) * 0.6);
      gr.addColorStop(0, 'rgba(190,0,0,0)'); gr.addColorStop(1, `rgba(200,12,0,${a.toFixed(3)})`);
      ctx.fillStyle = gr; ctx.fillRect(0, 0, cw, ch);
    }

    // 波次横幅：从左边滑进来，停一会儿，往右滑走
    function drawBanner(g) {
      if (!banner) return;
      const t = g.time - banner.t0, T = banner.T;
      if (t < 0 || t > T) { banner = null; return; }
      const inT = 0.22, outT = 0.24;
      const e = t < inT ? 1 - t / inT : t > T - outT ? -(t - (T - outT)) / outT : 0;
      const slide = Math.sign(e) * e * e * W;
      const b = banner, y = view.H * 0.3, h = b.boss ? 116 : b.sub ? 92 : 74;
      ctx.save(); ctx.translate(slide, 0);
      ctx.globalAlpha = 0.94;
      plate(-20, y - h / 2, W + 40, h, 'dark', b.boss ? 'rgba(160,24,12,0.72)' : 'rgba(46,50,36,0.7)', b.boss ? 'rgba(54,4,2,0.94)' : 'rgba(10,11,8,0.94)');
      ctx.globalAlpha = 1;
      const sc = b.boss ? '#e03a22' : '#e5b52c';
      hazard(-20, y - h / 2 - 9, W + 40, 9, sc); hazard(-20, y + h / 2, W + 40, 9, sc);
      ctx.textBaseline = 'middle';
      const ty = b.sub ? y - 14 : y;
      // 标题落下来时放大回弹
      const pop = t < inT + 0.12 ? 1 + 0.25 * Math.max(0, 1 - (t - inT * 0.5) / 0.2) : 1;
      ctx.save(); ctx.translate(W / 2, ty); ctx.scale(pop, pop);
      label(b.title, 0, 0, b.boss ? 54 : 44, b.boss ? '#ffe6da' : '#f0e8c8');
      ctx.restore();
      if (b.sub) label(b.sub, W / 2, y + (b.boss ? 30 : 26), b.boss ? 26 : 22, b.boss ? '#ffd34a' : b.hot ? '#ffcb4a' : '#c9c4ab');
      ctx.restore();
    }

    // 收集起来统一用 lighter 混合画，减少切换
    function add(im, x, y, w, h, rot, a) { addFx.push(im, x, y, w, h, rot, a); }
    function flushAdd() {
      if (DBG.noAdd) addFx.length = 0;
      if (!addFx.length) return;
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < addFx.length; i += 7) {
        ctx.globalAlpha = addFx[i + 6];
        rimg(addFx[i], addFx[i + 1], addFx[i + 2], addFx[i + 3], addFx[i + 4], addFx[i + 5], 0.5, 0.5);
      }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      base();
      addFx.length = 0;
    }

    function drawDecals(g) {
      for (const d of decals) {
        const t = d.t - d.delay;
        if (t < 0) continue;
        const im = d.tint ? A.tinted(d.id, d.k, d.tint[0], d.tint[1]) : A.img(d.id, d.k);
        if (!im) continue;
        const fin = Math.min(1, t / 0.25), fout = Math.min(1, (d.T - t) / 1.5);
        ctx.globalAlpha = d.a * fin * Math.max(0, fout);
        const [w, h] = fit(im, d.s);
        rimg(im, d.x, d.y, w, h, d.rot, 0.5, 0.5);
      }
      ctx.globalAlpha = 1; base();
    }

    function drawMines(g) {
      const im = A.img('u_mine');
      for (const m of g.mines) {
        if (m.done) continue;
        if (im) img(im, m.x, m.y, 30, 30, 0.5, 0.5);
        else { ctx.fillStyle = '#3a3a3a'; ctx.beginPath(); ctx.arc(m.x, m.y, 12, 0, TAU); ctx.fill(); }
        ctx.fillStyle = (g.time * 3 | 0) % 2 ? '#ff3b2f' : '#7a1d18'; ctx.beginPath(); ctx.arc(m.x, m.y, im ? 3.5 : 5, 0, TAU); ctx.fill();
      }
    }

    function drawFires(F, g) {
      for (const f of F.fires) {
        const a = Math.min(1, f.t / 0.5);
        ctx.globalAlpha = a * 0.22; ctx.fillStyle = '#ff6a2a';
        ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, TAU); ctx.fill();
        const fl = A.img('fx_flame', 0);
        if (!fl) {
          ctx.globalAlpha = a * 0.28; ctx.fillStyle = '#ffd04a';
          ctx.beginPath(); ctx.arc(f.x, f.y, f.r * (0.45 + 0.1 * Math.sin(f.t * 12)), 0, TAU); ctx.fill();
          continue;
        }
        const n = Math.max(4, Math.min(11, f.r / 11 | 0));
        const sd = (f.x * 13 + f.y * 7) | 0;
        for (let i = 0; i < n; i++) {
          const ang = hash(sd + i) * TAU, rr = Math.sqrt(hash(sd + i * 3 + 1)) * f.r * 0.8;
          const fx = f.x + Math.cos(ang) * rr, fy = f.y + Math.sin(ang) * rr * 0.6;
          const fl2 = A.img('fx_flame', (g.time * 12 + i) | 0);
          const h = (34 + hash(sd + i * 5) * 26) * (0.85 + 0.15 * Math.sin(g.time * 17 + i)) * Math.min(1, a * 1.5);
          add(fl2, fx, fy - h * 0.4, h * 0.45, h, 0, a);
        }
      }
      ctx.globalAlpha = 1;
    }

    // 技能形态：电场（沿电矛的一条）、冰面（圆）
    function drawFields(F, g) {
      const frost = A.img('dc_frost');
      for (const f of F.fields) {
        const a = Math.min(1, f.t / 0.5) * Math.min(1, (f.T - f.t) / 0.2 + 0.25);
        if (f.k === 'elec') {
          const L = 1700, x2 = f.ox + f.dx * L, y2 = f.oy + f.dy * L;
          ctx.lineCap = 'round';
          const bolt = A.img('fx_lightning');
          ctx.globalAlpha = a * (bolt ? 0.14 : 0.22); ctx.strokeStyle = '#4aa8ff'; ctx.lineWidth = f.w * 2;
          ctx.beginPath(); ctx.moveTo(f.ox, f.oy); ctx.lineTo(x2, y2); ctx.stroke();
          const k = (g.time * 10) | 0, seg = 26;
          // 有闪电贴图：沿电场宽度并排铺 3 条（中间亮、两边暗），每条切成几段、各用不同的帧，0.1 秒换一次
          if (bolt) {
            ctx.lineCap = 'butt';
            const SEG = 6, sl = L / SEG, seed = f.ox | 0;
            for (const [off, th, al] of [[-0.55, 0.8, 0.35], [0, 1, 0.6], [0.55, 0.8, 0.35]]) {
              for (let i = 0; i < SEG; i++) {
                const h = hash(k * 13 + i * 5 + (off * 10 | 0) + seed);
                const j = (off + (h - 0.5) * 0.25) * f.w, s0 = i * sl, s1 = s0 + sl;
                const ax = f.ox + f.dx * s0 - f.dy * j, ay = f.oy + f.dy * s0 + f.dx * j;
                const bx = f.ox + f.dx * s1 - f.dy * j, by = f.oy + f.dy * s1 + f.dx * j;
                strip(A.img('fx_lightning', k + i * 7 + (off * 10 | 0)), ax, ay, bx, by, f.w * th, a * al);
              }
            }
            continue;
          }
          // 没贴图：地上窜的电弧，每段随机抖，过几帧换一次形状
          ctx.globalAlpha = a * 0.85; ctx.strokeStyle = '#cfe9ff'; ctx.lineWidth = 3;
          for (let side = -1; side <= 1; side += 2) {
            ctx.beginPath();
            for (let i = 0; i <= seg; i++) {
              const s2 = i / seg * L, j = side * f.w * 0.45 + (hash(k * 31 + i * 7 + side * 3 + (f.ox | 0)) - 0.5) * f.w * 0.9;
              const x = f.ox + f.dx * s2 - f.dy * j, y = f.oy + f.dy * s2 + f.dx * j;
              if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y);
            }
            ctx.stroke();
          }
          ctx.lineCap = 'butt';
        } else {
          ctx.globalAlpha = a * 0.2; ctx.fillStyle = '#9fe6ff';
          ctx.beginPath(); ctx.ellipse(f.x, f.y, f.r, f.r * 0.82, 0, 0, TAU); ctx.fill();
          if (frost) {
            ctx.globalAlpha = a * 0.7;
            const [w, h] = fit(frost, f.r * 2.1);
            rimg(frost, f.x, f.y, w, h * 0.85, (f.x * 0.01) % TAU, 0.5, 0.5);
          }
          ctx.globalAlpha = a * 0.55; ctx.strokeStyle = '#e8fbff'; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.ellipse(f.x, f.y, f.r, f.r * 0.82, 0, 0, TAU); ctx.stroke();
        }
      }
      ctx.globalAlpha = 1; ctx.lineWidth = 1; base();
    }
    // 真空吸附：一圈往里收的冲击环
    function drawVacs(F) {
      for (const o of F.vacs) {
        const p = o.t / o.T, r = o.r * (1 - 0.8 * p);
        ctx.globalAlpha = 0.7 * (1 - p); ctx.strokeStyle = '#d8ecff'; ctx.lineWidth = 6 * (1 - p) + 1;
        ctx.beginPath(); ctx.arc(o.x, o.y, r, 0, TAU); ctx.stroke();
        ctx.globalAlpha = 0.18 * (1 - p); ctx.fillStyle = '#9fc8ff';
        ctx.beginPath(); ctx.arc(o.x, o.y, r, 0, TAU); ctx.fill();
      }
      ctx.globalAlpha = 1; ctx.lineWidth = 1;
    }

    function drawIces(F) {
      const im = A.img('fx_frostburst');
      for (const o of F.ices) {
        const p = o.t / o.T;
        if (im) { const s = o.r * 2.3 * (0.6 + 0.4 * Math.sqrt(p)); add(im, o.x, o.y, s, s, p * 0.5, 0.75 * (1 - p * p)); continue; }
        ctx.globalAlpha = 0.45 * (1 - p); ctx.fillStyle = '#9fe6ff';
        ctx.beginPath(); ctx.arc(o.x, o.y, o.r * (0.6 + 0.4 * p), 0, TAU); ctx.fill();
        ctx.globalAlpha = 0.9 * (1 - p); ctx.strokeStyle = '#e8fbff'; ctx.lineWidth = 3; ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }

    function drawBarrels(g) {
      const im = A.img('prop_chem_drum') || A.tinted('prop_drum', 0, '#b8321f', 0.45);
      for (const br of g.barrels) {
        if (br.done) continue;
        if (im) {
          ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.beginPath(); ctx.ellipse(br.x, br.y + 19, 18, 6, 0, 0, TAU); ctx.fill();
          const [w, h] = fit(im, 52);
          img(im, br.x, br.y + 20, w, h, 0.5, 1);
          continue;
        }
        ctx.fillStyle = '#b8321f'; ctx.fillRect(br.x - 15, br.y - 19, 30, 38);
        ctx.fillStyle = '#f0c23a'; ctx.fillRect(br.x - 15, br.y - 6, 30, 7);
        ctx.strokeStyle = '#3a0f08'; ctx.lineWidth = 3; ctx.strokeRect(br.x - 15, br.y - 19, 30, 38);
      }
    }

    function drawBursts() {
      for (const b of bursts) RIG.drawBurst(ctx, b.st, b.b, b.x, b.y, b.sc, b.life);
      base();
    }

    // ---------------------------------------------------------------- 怪
    const sorted = [];
    function drawEnemies(g) {
      sorted.length = 0;
      let alive = 0;
      let structs = null;
      for (const e of g.enemies) if (e.alive) { if (e.struct) { (structs || (structs = [])).push(e); continue; } sorted.push(e); alive++; }
      sorted.sort((a, b) => (a.y + a.r) - (b.y + b.r));
      if (wrecks.length) drawWrecks(g);
      if (structs) drawStructs(g, structs);
      const lod = DBG.lod || alive > 200;   // 怪太多：整张图画，不切件
      sparksLeft = 6;
      // 影子
      ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.beginPath();
      for (const e of sorted) {
        const x = e.x + (e.fly ? 14 : 0), y = e.y + e.r + (e.fly ? 6 : 0), rx = e.r * 1.05, ry = e.r * 0.36;
        ctx.moveTo(x + rx, y); ctx.ellipse(x, y, rx, ry, 0, 0, TAU);
      }
      ctx.fill();
      // 精英 / BOSS 光圈（脚下）
      for (const e of sorted) {
        if (!e.elite) continue;
        ctx.strokeStyle = e.boss ? '#ff3b3b' : '#ffb13b'; ctx.lineWidth = 4; ctx.globalAlpha = 0.85;
        ctx.beginPath(); ctx.ellipse(e.x, e.y + e.r, e.r * 1.35, e.r * 0.5, 0, 0, TAU); ctx.stroke();
      }
      ctx.globalAlpha = 1;
      const geo = [];
      for (const e of sorted) {
        const s = stOf(e);
        if (!s.rig) { geo.push(e); continue; }
        drawEnemySprite(g, e, s, lod);
      }
      base();
      if (geo.length) drawGeoEnemies(geo);
      // 血条
      for (const e of sorted) {
        if (!e.elite) continue;
        const s = AS.get(e), H = s && s.rig ? s.draw * e.r / e.def.r : e.r * 2;
        const top = (s && s.rig ? e.y + e.r - H - (e.fly ? 28 : 0) : e.y - e.r) - 16;
        const w = e.r * 2.4, p = Math.max(0, e.hp / e.maxHp);
        ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(e.x - w / 2, top, w, 8);
        ctx.fillStyle = e.boss ? '#ff3b3b' : '#ffb13b'; ctx.fillRect(e.x - w / 2, top, w * p, 8);
      }
    }

    // ---------------------------------------------------------------- 攻城：建筑
    // 有贴图（st_barricade / st_nest / st_core）就用贴图，没有就画几何占位；两张图时血量 > 50% 用第 1 张
    // 动画：受击抖动 + 血肉碎块，被车头顶时溅血雾；尸巢呼吸、肉须蠕动、吐怪前鼓起、吐的时候喷一圈黏液；核心按心跳发光；
    // 残血：路障（生化肉墙）和尸巢一样变暗、渗液、抽搐；倒塌见 structDeath
    const FLESH = ['#5a1424', '#7a2a3a', '#3c0e18', '#8a4050'];
    const OOZE = ['#3a0812', '#5a1424', '#22050b'];   // 渗出来的暗色体液
    function sOf(e) {
      let s = SS.get(e);
      if (!s) { s = { lh: e.hitT, lb: e.brood || 0, chipT: -9, fxT: 0 }; SS.set(e, s); }
      return s;
    }
    function barSpan(g) { return [g.T.road[0] - 10, g.T.road[1] + 10]; }
    const BAR_H = 86;   // 路障贴图画多高（几何占位 70）
    const NEST_K = 3.2, CORE_K = 2.8;   // 尸巢、核心贴图的最长边 = 半径 × 这个倍数
    // 横向平铺一张条带图，最后一段按比例裁掉
    function tileX(im, L, R, y0, h) {
      const iw = im.naturalWidth || im.width, ih = im.naturalHeight || im.height, tw = iw * h / ih;
      for (let x = L; x < R; x += tw) { const ww = Math.min(tw, R - x); ctx.drawImage(im, 0, 0, iw * ww / tw, ih, x, y0, ww + 0.5, h); }
    }
    function imgK(id, p) { return A.img(id, 1) && p <= 0.5 ? 1 : 0; }
    // 建筑每帧：受击碎块、吐怪、残血冒烟
    function structEvents(g, e, s, p) {
      const bar = e.type === 'barricade';
      if (e.hitT !== s.lh) {
        s.lh = e.hitT;
        if (g.time - s.chipT > 0.1) {
          s.chipT = g.time;
          if (bar) {
            const [L, R] = barSpan(g), ram = e.lastDmg === 'ram';
            const x = ram ? L + Math.random() * (R - L) : e.x + (Math.random() - 0.5) * (R - L) * 0.7;
            chips(ram ? 6 : 2, x, e.y + 12, FLESH, { size: 8, vz: 150 });
            if (ram) {
              for (let i = 0; i < 3; i++) part('fx_bloodmist', e.uid + i, L + Math.random() * (R - L), e.y + 24, { s0: 30, s1: 80, T: 0.4, rot: Math.random() * TAU, tint: ['#3a0510', 0.35] });
              snd('st_ram'); snd('st_hit_flesh', 1, panOf(x));
            } else {
              if (Math.random() < 0.3) part('fx_bloodmist', e.uid, x, e.y, { s0: 18, s1: 42, T: 0.3, rot: Math.random() * TAU, tint: ['#3a0510', 0.35] });
              snd('st_hit_flesh', 1, panOf(x));
            }
          } else {
            const a = Math.random() * TAU;
            chips(2, e.x + Math.cos(a) * e.r * 0.5, e.y + Math.sin(a) * e.r * 0.4, FLESH, { size: 7, vz: 150 });
            if (Math.random() < 0.4) part('fx_bloodmist', e.uid, e.x + Math.cos(a) * e.r * 0.4, e.y + Math.sin(a) * e.r * 0.3, { s0: e.r * 0.3, s1: e.r * 0.7, T: 0.3, rot: a, tint: ['#3a0510', 0.35] });
            snd('st_hit_flesh', 1, panOf(e.x));
          }
        }
      }
      const b = e.brood || 0;
      if (b !== s.lb) { s.lb = b; spitFx(e); }
      // 残血：路障从几道伤口往下渗液、快塌了喷血雾，尸巢渗液；核心一直往上飘火星
      if (g.time >= s.fxT) {
        if (bar && p < 0.5) {
          s.fxT = g.time + (p < 0.25 ? 0.18 : 0.35);
          const [L, R] = barSpan(g), i = (Math.random() * 3) | 0, x = barWound(e, L, R, i);
          chips(1, x, e.y + 8, OOZE, { size: 6, vz: 40, sp: 30, T: 0.7 });
          if (p < 0.25 && Math.random() < 0.4) part('fx_bloodmist', e.uid + i, x, e.y, { s0: 20, s1: 50, T: 0.35, rot: Math.random() * TAU, tint: ['#3a0510', 0.35] });
        } else if (!bar && p < 0.5) {
          s.fxT = g.time + (p < 0.25 ? 0.35 : 0.7);
          const a = Math.random() * TAU;
          chips(1, e.x + Math.cos(a) * e.r * 0.6, e.y + Math.sin(a) * e.r * 0.5, ['#4a0c1a', '#6b1e2e'], { size: 6, vz: 60, sp: 40, T: 0.6 });
        } else if (e.type === 'core') {
          s.fxT = g.time + 0.3;
          part('fx_ember', 0, e.x + (Math.random() - 0.5) * e.r * 0.8, e.y - e.r * 0.2, { vx: (Math.random() - 0.5) * 30, vy: -50 - Math.random() * 40, s0: 10, s1: 4, T: 1.1, add: true, a: 0.8 });
        } else s.fxT = g.time + 0.3;
      }
    }
    function barWound(e, L, R, i) { return L + (0.17 + 0.33 * i) * (R - L) + (hash(e.uid + i) - 0.5) * 60; }
    // 尸巢吐怪：洞口喷一圈黏液
    function spitFx(e) {
      const y = e.y + e.r * 0.15;
      ring(e.x, y, e.r * 0.3, e.r * 1.5, 'rgba(190,80,120,0.8)', 6, 0.45);
      chips(5, e.x, y, ['#6b1e3a', '#8a3a5a', '#4a1028'], { size: 7, vz: 260, sp: 120, T: 0.8 });
      part('fx_bloodmist', e.uid, e.x, y, { s0: e.r * 0.6, s1: e.r * 1.5, T: 0.35, rot: Math.random() * TAU, tint: ['#5a1030', 0.5] });
    }
    // 肉须：从肉瘤底下伸出去，慢慢蠕动
    function tendrils(g, e, cx, cy, r, core, spr) {
      const arms = core ? 8 : 5, t = g.time;
      ctx.lineCap = 'round';
      for (let pass = 0; pass < 2; pass++) {
        ctx.strokeStyle = pass ? (core ? '#6a2638' : '#73304a') : '#2a0c16';
        ctx.lineWidth = (core ? 12 : 7) * (spr ? 0.8 : 1) * (pass ? 0.42 : 1);
        ctx.beginPath();
        for (let i = 0; i < arms; i++) {
          const a = i / arms * TAU + hash(e.uid + i) * 0.6 + 0.1 * Math.sin(t * 1.3 + i * 1.7);
          const l = r * 1.2 * (1 + hash(e.uid * 3 + i) * 0.45) * (1 + 0.07 * Math.sin(t * 2.1 + i * 2.3));
          const wig = r * 0.28 * Math.sin(t * 2.4 + i * 1.9);
          const ex = cx + Math.cos(a) * l, ey = cy + Math.sin(a) * l * 0.8;
          const mx = cx + Math.cos(a) * l * 0.55 - Math.sin(a) * wig, my = cy + Math.sin(a) * l * 0.45 + Math.cos(a) * wig * 0.8;
          ctx.moveTo(cx + Math.cos(a) * r * 0.4, cy + Math.sin(a) * r * 0.35); ctx.quadraticCurveTo(mx, my, ex, ey);
        }
        ctx.stroke();
      }
      ctx.lineCap = 'butt';
    }
    function drawStructs(g, list) {
      list.sort((a, b) => a.y - b.y);
      for (const e of list) {
        if (e.y < -160) continue;
        const s = sOf(e);
        const ht = e.hitT === undefined ? 9 : g.time - e.hitT, hit = ht < 0.12 ? 1 - ht / 0.12 : 0;
        const p = Math.max(0, e.hp / e.maxHp);
        structEvents(g, e, s, p);
        const ram = e.lastDmg === 'ram' && ht < 0.3 ? 1 - ht / 0.3 : 0;   // 被车头顶了一下
        const shk = (hit * 2.5 + ram * 5) * Math.sin(g.time * 80 + e.uid);
        const id = 'st_' + e.type, ik = imgK(id, p);
        let im = A.img(id, ik);
        let top = e.y - e.r;
        if (e.type === 'barricade') {
          // 生化肉墙：慢慢起伏，残血变暗、抽搐
          const [L, R] = barSpan(g), w = R - L, h = im ? BAR_H : 70, y0 = e.y - h / 2 + ram * 3;
          const t = g.time + hash(e.uid) * 7, br = Math.sin(t * (p < 0.3 ? 5 : 2.2)) * 0.025;
          const tw = p < 0.3 ? (hash(((g.time * 20) | 0) + e.uid) - 0.5) * 3 : 0;
          const hh = h * (1 + br), yy = y0 + h - hh;
          top = yy;
          ctx.fillStyle = 'rgba(0,0,0,0.32)'; ctx.fillRect(L + 6, y0 + h - 6, w, 14);
          ctx.save(); ctx.translate(shk + tw, 0);
          if (im) {
            if (p < 0.5) im = A.tinted(id, ik, '#14040a', p < 0.25 ? 0.4 : 0.22) || im;
            tileX(im, L, R, yy, hh);
            if (hit > 0.3) { const wi = A.tinted(id, ik, '#ffffff', 0.6); if (wi) { ctx.globalAlpha = hit * 0.22; tileX(wi, L, R, yy, hh); ctx.globalAlpha = 1; } }
          } else {
            // 一排肉瘤连成墙，上面鼓着脓包，底下拖着肉须
            const n = Math.max(5, Math.round(w / 60)), bw = w / n;
            ctx.strokeStyle = '#2a0c16'; ctx.lineWidth = 5; ctx.lineCap = 'round'; ctx.beginPath();
            for (let i = 0; i < n; i++) { const x = L + (i + 0.5) * bw, l = 18 + hash(e.uid + i * 5) * 16, wig = 6 * Math.sin(t * 2 + i); ctx.moveTo(x, yy + hh - 8); ctx.quadraticCurveTo(x + wig, yy + hh + l * 0.5, x + wig * 1.6, yy + hh + l); }
            ctx.stroke(); ctx.lineCap = 'butt';
            ctx.fillStyle = p < 0.3 ? '#4a1626' : '#6b2a40'; ctx.strokeStyle = 'rgba(20,6,10,0.8)'; ctx.lineWidth = 3;
            for (let i = 0; i < n; i++) {
              const x = L + (i + 0.5) * bw, rx = bw * (0.62 + hash(e.uid * 3 + i) * 0.2), ry = hh * (0.42 + hash(e.uid + i * 7) * 0.12) * (1 + 0.04 * Math.sin(t * 2.6 + i));
              ctx.beginPath(); ctx.ellipse(x, yy + hh * 0.55, rx, ry, 0, 0, TAU); ctx.fill(); ctx.stroke();
            }
            ctx.fillStyle = '#94455f';
            for (let i = 0; i < n * 2; i++) { const x = L + hash(e.uid * 5 + i) * w, yb = yy + hh * (0.3 + hash(e.uid + i * 11) * 0.4), pr = 5 + hash(e.uid * 2 + i) * 6; ctx.beginPath(); ctx.arc(x, yb, pr * (1 + 0.15 * Math.sin(t * 3 + i)), 0, TAU); ctx.fill(); }
            if (p < 0.6) {   // 撕开的伤口
              ctx.fillStyle = '#1a070d';
              for (let i = 0; i < (p < 0.3 ? 5 : 2); i++) { const x = L + hash(e.uid * 7 + i) * w, yb = yy + hh * (0.4 + hash(e.uid + i * 3) * 0.3); ctx.beginPath(); ctx.ellipse(x, yb, 10, 6, 0.3, 0, TAU); ctx.fill(); }
            }
            if (hit) { ctx.fillStyle = `rgba(255,220,230,${hit * 0.14})`; ctx.fillRect(L, yy, w, hh); }
          }
          ctx.restore();
        } else {
          // 尸巢 / 核心：一团会呼吸的肉瘤，快吐怪时鼓起来；核心按「咚-咚」心跳发光
          const core = e.type === 'core', r = e.r;
          const sw = e.def.spawn && e.spawnT < 0.5 ? 1 - e.spawnT / 0.5 : 0;
          const t = g.time + hash(e.uid) * 7;
          const br = Math.sin(t * (p < 0.3 ? 6 : 2.8)) * 0.035;
          const ph = (t * 0.85) % 1, beat = core ? Math.max(0, 1 - ph / 0.08) + 0.7 * Math.max(0, 1 - Math.abs(ph - 0.22) / 0.08) : 0;
          const tw = p < 0.3 ? (hash(((g.time * 20) | 0) + e.uid) - 0.5) * 3 : 0;   // 残血抽搐
          const sx = 1 + br + 0.08 * sw + 0.05 * beat, sy = 1 - br * 0.8 + 0.14 * sw + 0.06 * beat;
          const cx = e.x + shk + tw, cy = e.y;
          top = cy - r * sy;
          ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.beginPath(); ctx.ellipse(cx + 6, cy + r * 0.55, r * 1.15 * sx, r * 0.5, 0, 0, TAU); ctx.fill();
          if (!im) tendrils(g, e, cx, cy, r, core, false);
          if (im) {
            if (p < 0.5) im = A.tinted(id, ik, '#14040a', p < 0.25 ? 0.4 : 0.22) || im;
            const [w, h] = fit(im, r * (core ? CORE_K : NEST_K));
            ctx.drawImage(im, cx - w * sx / 2, cy + h * 0.45 - h * sy, w * sx, h * sy);
            if (hit > 0.3) { const wi = A.tinted(id, ik, '#ffffff', 0.6); if (wi) { ctx.globalAlpha = hit * 0.25; ctx.drawImage(wi, cx - w * sx / 2, cy + h * 0.45 - h * sy, w * sx, h * sy); ctx.globalAlpha = 1; } }
          } else {
            const rx = r * sx, ry = r * 0.86 * sy, oy = r * 0.86 * (1 - sy) * 0.5;
            ctx.fillStyle = p < 0.3 ? '#4a1626' : core ? '#5e1f33' : '#6b2a40'; ctx.strokeStyle = 'rgba(20,6,10,0.8)'; ctx.lineWidth = 4;
            ctx.beginPath(); ctx.ellipse(cx, cy + oy, rx, ry, 0, 0, TAU); ctx.fill(); ctx.stroke();
            ctx.fillStyle = core ? '#8a3350' : '#94455f';
            for (let i = 0; i < (core ? 9 : 5); i++) { const a = hash(e.uid * 5 + i) * TAU, d = r * (0.3 + hash(e.uid + i * 11) * 0.45), pr = r * (0.14 + hash(e.uid * 2 + i) * 0.12) * (1 + 0.12 * Math.sin(t * 3 + i)); ctx.beginPath(); ctx.arc(cx + Math.cos(a) * d * sx, cy + oy + Math.sin(a) * d * 0.86 * sy, pr, 0, TAU); ctx.fill(); }
            ctx.fillStyle = '#1a070d'; ctx.beginPath(); ctx.ellipse(cx, cy + oy, r * 0.38 * sx, r * 0.3 * sy, 0, 0, TAU); ctx.fill();
            ctx.fillStyle = core ? `rgba(255,${(90 + 60 * beat) | 0},60,${0.55 + 0.4 * beat})` : `rgba(210,90,120,${0.25 + 0.6 * sw})`;
            ctx.beginPath(); ctx.ellipse(cx, cy + oy, r * (core ? 0.26 : 0.22) * (1 + 0.15 * beat), r * (core ? 0.2 : 0.17) * (1 + 0.15 * beat), 0, 0, TAU); ctx.fill();
            if (hit) { ctx.fillStyle = `rgba(255,220,230,${hit * 0.16})`; ctx.beginPath(); ctx.ellipse(cx, cy + oy, rx, ry, 0, 0, TAU); ctx.fill(); }
          }
          // 洞口的光：核心跟着心跳，尸巢快吐怪时亮
          const glow = core ? 0.3 + 0.7 * beat : sw;
          if (glow > 0.02) {
            const gr0 = r * (core ? 0.8 : 0.55) * (1 + 0.2 * beat);
            const gr = ctx.createRadialGradient(cx, cy, 0, cx, cy, gr0);
            gr.addColorStop(0, core ? `rgba(255,140,60,${0.55 * glow})` : `rgba(230,90,150,${0.5 * glow})`);
            gr.addColorStop(1, 'rgba(0,0,0,0)');
            ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = gr;
            ctx.beginPath(); ctx.arc(cx, cy, gr0, 0, TAU); ctx.fill();
            ctx.globalCompositeOperation = 'source-over';
          }
        }
        // 血条 + 名字
        if (e.y > 60 && (p < 1 || e.def.block)) {
          const w = e.type === 'nest' ? 80 : 220, by = top - 18;
          ctx.fillStyle = 'rgba(0,0,0,0.65)'; ctx.fillRect(e.x - w / 2 - 2, by - 2, w + 4, 12);
          ctx.fillStyle = e.type === 'barricade' ? '#d9b24a' : '#e0508a'; ctx.fillRect(e.x - w / 2, by, w * p, 8);
          if (e.def.block) { ctx.textBaseline = 'middle'; label(e.def.name, e.x, by - 14, 18, '#f0e8c8'); }
        }
      }
      base();
    }

    // 建筑倒塌：路障（肉墙）分段瘫软、压扁成一摊烂肉留在路上（车队开过去）；尸巢先胀一下再瘪掉；核心连着炸几下再炸开
    // 核心被打掉时剩下的尸巢一个接一个塌（engine 同一帧全部判死，这里错开 0.15~0.7 秒）
    function structDeath(e) {
      const delay = G.coreDead && e.type === 'nest' && e.lastDmg === 'explosive' ? 0.15 + hash(e.uid) * 0.55 : 0;
      const w = { kind: e.type, uid: e.uid, x: e.x, y: e.y, r: e.r, t: -delay, T: e.type === 'barricade' ? 60 : e.type === 'core' ? 12 : 7 };
      if (e.type === 'barricade') {
        const [L, R] = barSpan(G), n = Math.max(4, Math.round((R - L) / 95));
        w.L = L; w.R = R; w.segs = [];
        for (let i = 0; i < n; i++) w.segs.push({ x0: L + i * (R - L) / n, w: (R - L) / n, dir: hash(e.uid * 13 + i) < 0.5 ? -1 : 1, d: hash(e.uid * 7 + i) * 0.2, f: 0.55 + hash(e.uid + i * 5) * 0.45 });
      }
      wrecks.push(w);
      if (e.type === 'nest') for (const o of G.fx.booms) if (o.x === e.x && o.y === e.y && o.c === '#ffd27a') { o.skip = true; seen.add(o); }
      if (delay) later.push({ at: G.time + delay, fn: () => collapseFx(w) }); else collapseFx(w);
      for (let i = 0; i < 3 && pickups.length < 30; i++) pickups.push({ id: 'drop_coin', x0: e.x + (i - 1) * 24, y0: e.y, tx: W - 70, ty: view.H - 96, t: -i * 0.08 - delay, T: 0.75, s: 28 });
    }
    function collapseFx(w) {
      const x = w.x, y = w.y, r = w.r;
      if (w.kind === 'barricade') {
        const L = w.L, R = w.R;
        for (let i = 0; i < 4; i++) decal('dc_blood', L + (i + 0.5) / 4 * (R - L), y + 20, 70, { a: 0.6, tint: ['#2a0306', 0.6] });
        for (let i = 0; i < 5; i++) part('fx_bloodmist', w.uid + i, L + (i + 0.5) / 5 * (R - L), y, { s0: 50, s1: 120, T: 0.45, rot: Math.random() * TAU, tint: ['#3a0510', 0.35] });
        for (let i = 0; i < 4; i++) part('fx_smoke', i, L + (i + 0.5) / 4 * (R - L), y + 10, { vx: (Math.random() - 0.5) * 40, vy: -18, s0: 50, s1: 130, T: 1.3, a: 0.55, rot: Math.random() * TAU, tint: ['#4a2030', 0.6] });
        for (let i = 0; i < 6; i++) chips(3, L + Math.random() * (R - L), y, FLESH, { size: 11, vz: 280, sp: 200, T: 1.1 });
        for (let i = 0; i < 6; i++) part('fx_gib', i % 4, L + Math.random() * (R - L), y, { z: 20, vx: (Math.random() - 0.5) * 300, vy: (Math.random() - 0.5) * 120, vz: 200 + Math.random() * 240, g: 900, vr: (Math.random() - 0.5) * 14, s0: 20, s1: 20, T: 1.2 });
        snd('nest_burst', 1, panOf(L + (R - L) * 0.3));
        later.push({ at: G.time + 0.12, fn: () => snd('nest_burst', 1, panOf(L + (R - L) * 0.7)) });
        return;
      }
      const core = w.kind === 'core';
      decal('dc_blood', x, y, r * (core ? 2.2 : 2), { a: 0.7, tint: ['#2a0306', 0.6] });
      part('fx_bloodmist', w.uid, x, y, { s0: r, s1: r * 2.4, T: 0.45, rot: Math.random() * TAU, tint: ['#3a0510', 0.35] });
      ring(x, y, r * 0.4, r * (core ? 4.5 : 2.2), core ? 'rgba(255,170,100,0.85)' : 'rgba(170,60,90,0.8)', core ? 12 : 7, core ? 0.6 : 0.45);
      chips(core ? 22 : 10, x, y, FLESH, { size: core ? 12 : 9, vz: 320, sp: core ? 300 : 200, spread: r, T: 1.2 });
      for (let i = 0; i < (core ? 8 : 4); i++) part('fx_gib', i % 4, x + (Math.random() - 0.5) * r, y, { z: 20, vx: (Math.random() - 0.5) * 360, vy: (Math.random() - 0.5) * 140, vz: 200 + Math.random() * 260, g: 900, vr: (Math.random() - 0.5) * 14, s0: 20, s1: 20, T: 1.2 });
      for (let i = 0; i < (core ? 4 : 2); i++) part('fx_smoke', i, x + (i - 1) * r * 0.5, y, { vx: (i - 1) * 25, vy: -20, s0: r, s1: r * 2.4, T: 1.3, a: 0.6, rot: i, tint: ['#4a2030', 0.6] });
      if (core) {
        for (let i = 0; i < 4; i++) later.push({ at: G.time + 0.05 + i * 0.11, fn: () => {
          const a = Math.random() * TAU, d = r * (0.2 + Math.random() * 0.6);
          part('fx_fireball', i, w.x + Math.cos(a) * d, w.y + Math.sin(a) * d * 0.7, { s0: r * 0.5, s1: r * 1.4, T: 0.45, add: true, rot: Math.random() * TAU });
        } });
        decal('dc_crater', x, y, r * 1.8, { rot: 0, a: 0.8 });
        snd('core_die'); if (S) S.vibe([80, 40, 200]);
      } else snd('nest_burst', 1, panOf(x));
    }
    function drawWrecks(g) {
      for (const w of wrecks) {
        if (w.y < -200) continue;
        if (w.kind === 'barricade') drawBarWreck(w); else drawNestWreck(g, w);
      }
      ctx.globalAlpha = 1; base();
    }
    function drawBarWreck(w) {
      const ik = imgK('st_barricade', 0), im = A.img('st_barricade', ik), dark = im && A.tinted('st_barricade', ik, '#120306', 0.6);
      const h = im ? BAR_H : 70, y0 = w.y - h / 2, L = w.L, R = w.R;
      for (const sg of w.segs) {
        const k = Math.max(0, Math.min(1, (w.t - sg.d) / 0.45)), e2 = 1 - Math.pow(1 - k, 3);
        const cx = sg.x0 + sg.w / 2;
        ctx.save();
        ctx.translate(cx + sg.dir * 6 * e2, y0 + h + 6 * e2);
        ctx.rotate(sg.dir * 0.08 * e2 * sg.f);
        ctx.scale(1 + 0.06 * e2, 1 - 0.7 * e2 * sg.f);   // 瘫软：往下压扁、往两边摊开
        ctx.beginPath(); ctx.rect(-sg.w / 2 - 1, -h, sg.w + 2, h); ctx.clip();
        if (im) {
          tileX(k >= 1 && dark ? dark : im, L - cx, R - cx, -h, h);
          if (k > 0.3 && k < 1 && dark) { ctx.globalAlpha = (k - 0.3) / 0.7; tileX(dark, L - cx, R - cx, -h, h); ctx.globalAlpha = 1; }
        } else {
          ctx.fillStyle = k >= 1 ? '#2a0c14' : '#6b2a40'; ctx.beginPath(); ctx.ellipse(0, -h * 0.45, sg.w * 0.6, h * 0.45, 0, 0, TAU); ctx.fill();
        }
        ctx.restore();
      }
    }
    function drawNestWreck(g, w) {
      const core = w.kind === 'core', r = w.r, id = 'st_' + w.kind, ik = imgK(id, 0), im = A.img(id, ik);
      let sx = 1, sy = 1, dark = 0, jit = 0;
      if (w.t < 0) jit = (Math.random() - 0.5) * 5;                                   // 等着连锁塌：抖
      else if (w.t < 0.12) sx = sy = 1 + 0.15 * w.t / 0.12;                           // 先胀一下
      else { const k = Math.min(1, (w.t - 0.12) / 0.4), e2 = 1 - (1 - k) * (1 - k); sx = 1.15 - 0.05 * e2; sy = 1.15 - 0.78 * e2; dark = e2; }
      ctx.globalAlpha = w.t > w.T - 2 ? Math.max(0, (w.T - w.t) / 2) : 1;
      const cx = w.x + jit, cy = w.y;
      if (w.t < 0 && !im) tendrils(g, w, cx, cy, r, core, false);
      if (im) {
        const src = dark > 0.5 ? (A.tinted(id, ik, '#120306', 0.6) || im) : im;
        const [ww, hh] = fit(im, r * (core ? CORE_K : NEST_K));
        ctx.drawImage(src, cx - ww * sx / 2, cy + hh * 0.45 - hh * sy, ww * sx, hh * sy);
      } else {
        ctx.fillStyle = dark > 0.5 ? '#2a0c14' : core ? '#5e1f33' : '#6b2a40';
        ctx.beginPath(); ctx.ellipse(cx, cy + r * 0.86 * (1 - sy) * 0.5, r * sx, r * 0.86 * sy, 0, 0, TAU); ctx.fill();
      }
      if (core && w.t >= 0 && w.t < 0.6) {   // 心最后亮几下
        const k = 1 - w.t / 0.6, gr0 = r * 1.2;
        const gr = ctx.createRadialGradient(cx, cy, 0, cx, cy, gr0);
        gr.addColorStop(0, `rgba(255,190,110,${k * (0.6 + 0.4 * Math.random())})`); gr.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = gr;
        ctx.beginPath(); ctx.arc(cx, cy, gr0, 0, TAU); ctx.fill();
        ctx.globalCompositeOperation = 'source-over';
      }
      ctx.globalAlpha = 1;
    }

    // 攻城：天色跟着时限变暗，最后一段时间发红
    function drawDusk(g) {
      const p = g.timeLimit ? g.clock / g.timeLimit : 0;
      if (p < 0.5) return;
      const k = Math.min(1, (p - 0.5) / 0.5);
      ctx.fillStyle = `rgba(${(60 - 44 * k) | 0},${(28 - 16 * k) | 0},${(20 + 26 * k) | 0},${0.12 + 0.34 * k})`;
      ctx.fillRect(0, 0, W, g.wallY);
    }

    function drawEnemySprite(g, e, s, lod) {
      const b = s.rig, d = e.def, A2 = b.def.anim || {};
      const held = e.frozenT > 0 || e.stunT > 0;
      const moving = Math.abs(e.y - s.ly - scrollStep) > 0.001;   // 被地面带着走不算自己在走
      s.ly = e.y;
      if (moving && !held) s.walk += dt * (A2.freq || 1.4) * (e.charging && !(e.slowT > 0) ? 2.4 : 1);
      // 攻击：贴墙后按引擎的攻击计时出动作，砸下去的瞬间对上扣血
      let atk = -1;
      const stopY = d.ranged ? Math.min(e.stopAt === undefined ? 1e9 : e.stopAt, g.wallY - e.r) : g.wallY - e.r * 0.6;
      if (!held && !moving && e.y >= stopY - 0.5) {
        if (e.atkT < 0.25) atk = 0.5 * (1 - e.atkT / 0.25);
        else if (e.atkT > e.atkCd - 0.18) atk = 0.5 + 0.5 * (e.atkCd - e.atkT) / 0.18;
      }
      const ht = e.hitT === undefined ? 9 : g.time - e.hitT;
      const hit = ht < 0.15 ? 1 - ht / 0.15 : 0;
      if (e.hitT !== s.lh) {
        s.lh = e.hitT;
        if (sparksLeft > 0 && (e.lastDmg === 'ballistic' || e.lastDmg === 'energy') && Math.random() < 0.5) {
          sparksLeft--;
          const H = s.draw * e.r / d.r;
          part('fx_hitspark', e.uid + s.walk * 9, e.x + (Math.random() - 0.5) * e.r, e.y + e.r - H * (0.45 + Math.random() * 0.3), { s0: 22, s1: 30, T: 0.1, add: true, rot: Math.random() * TAU });
        }
      }
      const H = s.draw * e.r / d.r, sc = H / b.H;
      let x = e.x;
      const foot = e.y + e.r - (e.fly ? 28 : 0) + (e.boss && s.boss ? e.r * 0.35 : 0);   // BOSS 图脚底淡，往下压一点踩到影子上
      if (e.stunT > 0) x += (Math.random() - 0.5) * 4;
      const flash = hit * 0.7, freeze = e.frozenT > 0 ? 0.85 : e.slowT > 0 ? 0.3 : 0;
      if (lod) {
        const w = b.W * sc, bob = Math.sin(s.walk * TAU * 2) * H * 0.015;
        ctx.drawImage(b.src, x - w / 2, foot - H + bob, w, H);
      } else if (atk < 0 && !DBG.noCache) {
        RIG.drawWalk(ctx, b, s.walk, x, foot, sc, { flash, freeze, hit: hit * 0.5, hitSide: e.uid & 1 ? 1 : -1 });   // 走路：用预渲染的帧
      } else {
        const T = RIG.pose(b, { walk: s.walk, atk, hit: hit * 0.5, hitSide: e.uid & 1 ? 1 : -1 });
        RIG.draw(ctx, b, T, x, foot, sc, { flash, freeze });
      }
      // 麻痹电火花、燃烧火苗
      if (e.stunT > 0 && ((g.time * 14 + e.uid) | 0) % 2) {
        const im = A.img('fx_spark_elec', (g.time * 10 + e.uid) | 0);
        if (im) add(im, x, foot - H * 0.55, H * 0.7, H * 0.7, e.uid, 0.85);
      }
      if ((e.lastDmg === 'burn' || e.lastDmg === 'fire') && ht < 0.35) {
        const k = (g.time * 10) | 0, im = A.img('fx_flame', k + e.uid);
        if (im) {
          const hh = H * 0.45;
          add(im, x + (hash(e.uid + k) - 0.5) * e.r, foot - H * (0.3 + hash(e.uid * 3 + k) * 0.4), hh * 0.45, hh, 0, 0.9);
        }
      }
    }

    function drawGeoEnemies(list) {
      const groups = new Map();
      for (const e of list) {
        let col = e.def.color;
        if (e.frozenT > 0) col = '#a9e9ff';
        else if (e.stunT > 0) col = '#c7d4ff';
        const key = e.type + col;
        let arr = groups.get(key);
        if (!arr) { arr = [col, e.type]; groups.set(key, arr); }
        arr.push(e);
      }
      for (const arr of groups.values()) {
        const col = arr[0], type = arr[1];
        ctx.fillStyle = col; ctx.strokeStyle = 'rgba(0,0,0,0.55)'; ctx.lineWidth = 3;
        ctx.beginPath();
        for (let i = 2; i < arr.length; i++) {
          const e = arr[i];
          if (type === 'runner') {
            ctx.moveTo(e.x, e.y + e.r); ctx.lineTo(e.x - e.r, e.y - e.r * 0.8); ctx.lineTo(e.x + e.r, e.y - e.r * 0.8); ctx.closePath();
          } else if (type === 'rammer') {
            ctx.rect(e.x - e.r, e.y - e.r * 0.8, e.r * 2, e.r * 1.7);
          } else if (type === 'flyer') {
            const r = e.r, f = Math.sin(e.y * 0.08) * 0.5;
            ctx.moveTo(e.x, e.y - r); ctx.lineTo(e.x + r * 0.6, e.y); ctx.lineTo(e.x, e.y + r); ctx.lineTo(e.x - r * 0.6, e.y); ctx.closePath();
            ctx.moveTo(e.x + r * 0.5, e.y); ctx.lineTo(e.x + r * 2, e.y - r * (0.6 + f)); ctx.lineTo(e.x + r * 1.6, e.y + r * 0.3); ctx.closePath();
            ctx.moveTo(e.x - r * 0.5, e.y); ctx.lineTo(e.x - r * 2, e.y - r * (0.6 + f)); ctx.lineTo(e.x - r * 1.6, e.y + r * 0.3); ctx.closePath();
          } else {
            ctx.moveTo(e.x + e.r, e.y); ctx.arc(e.x, e.y, e.r, 0, TAU);
          }
        }
        ctx.fill(); ctx.stroke();
        if (type === 'shield') {
          ctx.fillStyle = '#4b535e'; ctx.beginPath();
          for (let i = 2; i < arr.length; i++) { const e = arr[i]; ctx.rect(e.x - e.r * 1.1, e.y + e.r * 0.45, e.r * 2.2, e.r * 0.55); }
          ctx.fill();
        }
      }
    }

    // ---------------------------------------------------------------- 子弹、弹体、爆炸、电、激光
    function drawBullets(g) {
      const tr = A.img('fx_tracer');
      const mz = muzzleOf(g), ox = g.heroX, oy = g.heroY - 30, mdx = mz[0] - ox, mdy = mz[1] - oy;
      if (tr) {
        ctx.globalCompositeOperation = 'lighter';
        for (const b of g.bullets) {
          const sp = Math.hypot(b.vx, b.vy) || 1, rot = Math.atan2(b.vy, b.vx) + Math.PI / 2;
          let bx = b.x, by = b.y;
          if (b.primary) {
            const d = Math.hypot(b.x - ox, b.y - oy);
            if (d < 260) { const f = 1 - d / 260; bx += mdx * f; by += mdy * f; }
          }
          const L = b.primary ? (b.big ? 70 : 44) : 30, w = b.primary ? (b.big ? 16 : 10) : 8;
          ctx.globalAlpha = b.primary ? 1 : 0.8;
          rimg(tr, bx - b.vx / sp * L * 0.3, by - b.vy / sp * L * 0.3, w, L, rot, 0.5, 0.5);
        }
        ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; base();
      } else {
        ctx.lineCap = 'round';
        ctx.strokeStyle = '#ffe58a'; ctx.lineWidth = 5; ctx.beginPath();
        for (const b of g.bullets) if (b.primary && !b.big) { ctx.moveTo(b.x, b.y); ctx.lineTo(b.x - b.vx * 0.012, b.y - b.vy * 0.012); }
        ctx.stroke();
        ctx.strokeStyle = '#fff6c8'; ctx.lineWidth = 9; ctx.beginPath();
        for (const b of g.bullets) if (b.primary && b.big) { ctx.moveTo(b.x, b.y); ctx.lineTo(b.x - b.vx * 0.02, b.y - b.vy * 0.02); }
        ctx.stroke();
        ctx.strokeStyle = '#ff9d3c'; ctx.lineWidth = 4; ctx.beginPath();
        for (const b of g.bullets) if (!b.primary) { ctx.moveTo(b.x, b.y); ctx.lineTo(b.x - b.vx * 0.012, b.y - b.vy * 0.012); }
        ctx.stroke();
      }
      // 喷火器火焰
      if (g.flameT > 0 && g.weapon.kind === 'flame') {
        const m = muzzleOf(g), ox = m[0], oy = m[1], Rr = g.weapon.range, half = g.weapon.cone / 2, a = g.flameAng;
        const jet = A.img('fx_flamejet');
        if (jet) {
          const w = Math.tan(half) * Rr * 2.2;
          add(jet, ox + Math.cos(a) * Rr * 0.5, oy + Math.sin(a) * Rr * 0.5, w, Rr * 1.05, a + Math.PI / 2, 1);
        } else {
          const gr = ctx.createRadialGradient(ox, oy, 10, ox, oy, Rr);
          gr.addColorStop(0, 'rgba(255,240,170,0.7)'); gr.addColorStop(0.35, 'rgba(255,150,40,0.45)'); gr.addColorStop(1, 'rgba(200,40,10,0)');
          ctx.fillStyle = gr; ctx.beginPath(); ctx.moveTo(ox, oy);
          const j = 0.04 * Math.sin(g.time * 40);
          ctx.arc(ox, oy, Rr, a - half + j, a + half - j); ctx.closePath(); ctx.fill();
          const n = A.count('fx_flame');
          if (n) {
            for (let i = 0; i < 16; i++) {
              const k = (g.time * 2.2 + i / 16) % 1, d = 30 + k * Rr * 0.9, aa = a + (hash(i * 31 + ((g.time * 30) | 0)) - 0.5) * half * 1.6;
              const s = 40 + k * 120;
              add(A.img('fx_flame', i), ox + Math.cos(aa) * d, oy + Math.sin(aa) * d, s * 0.5, s, aa + Math.PI / 2, (1 - k) * 0.9);
            }
          }
        }
      }
    }

    function drawShells(F) {
      const sh = A.img('u_shell'), bomb = A.img('u_bomb');
      for (const s of F.shells) {
        if (s.t < 0) continue;
        const p = Math.min(1, s.t / s.T), tank = s.kind === 'tank';
        const arc = tank ? 0 : Math.sin(p * Math.PI) * 120;
        const x = s.sx + (s.tx - s.sx) * p, y = s.sy + (s.ty - s.sy) * p - arc;
        if (sh) {
          const vx = s.tx - s.sx, vy = (s.ty - s.sy) - (tank ? 0 : Math.cos(p * Math.PI) * Math.PI * 120);
          const sz = tank ? 26 : 30 + Math.sin(p * Math.PI) * 10;
          const [w, h] = fit(sh, sz);
          rimg(sh, x, y, w, h, Math.atan2(vy, vx) + Math.PI / 2, 0.5, 0.5);
          continue;
        }
        ctx.fillStyle = tank ? '#e8e2c8' : '#ffcf7a';
        ctx.beginPath(); ctx.arc(x, y, tank ? 9 : 11, 0, TAU); ctx.fill();
      }
      base();
      // 轰炸：预警点 + 下落的炸弹
      ctx.fillStyle = 'rgba(255,80,40,0.35)';
      for (const b of F.bombs) { ctx.beginPath(); ctx.arc(b.x, b.y, 10, 0, TAU); ctx.fill(); }
      if (bomb) {
        for (const b of F.bombs) {
          if (b.delay > 0.7) continue;
          const [w, h] = fit(bomb, 30 + b.delay * 20);
          img(bomb, b.x, b.y - b.delay * 420, w, h, 0.5, 0.5);
        }
      }
    }

    function drawBooms(F) {
      for (const o of F.booms) {
        if (o.skip || (o.c === '#b0507a' && A.count('fx_bloodmist'))) continue;   // 尸巢吐怪、尸巢被打爆：特效在 spitFx / collapseFx 里
        const p = o.t / o.T;
        if (o.c === '#cdf3ff') {   // 冰晶碎裂
          const fb = A.img('fx_frostburst');
          if (fb) { const s = o.r * 2.2 * (0.5 + 0.5 * Math.sqrt(p)); add(fb, o.x, o.y, s, s, o.x % 6, 0.9 * (1 - p)); continue; }
        }
        const fire = !/^#(5fb8d8|7fd43a|6fe08a|cdf3ff)/.test(o.c);
        const im = fire && A.img('fx_fireball', (o.x * 7 + o.y) | 0);
        if (im) {
          const s = o.r * 2.4 * (0.55 + 0.45 * Math.sqrt(p));
          add(im, o.x, o.y, s, s, (o.x % 6), p < 0.2 ? 1 : 1 - (p - 0.2) / 0.8);
          continue;
        }
        if (o.c === '#7fd43a' && A.count('fx_smoke')) continue;   // 毒雾用烟团粒子
        ctx.globalAlpha = 0.7 * (1 - p); ctx.fillStyle = o.c;
        ctx.beginPath(); ctx.arc(o.x, o.y, o.r * (0.5 + 0.5 * p), 0, TAU); ctx.fill();
        ctx.globalAlpha = 0.9 * (1 - p); ctx.fillStyle = '#fff6d0';
        ctx.beginPath(); ctx.arc(o.x, o.y, o.r * 0.35 * (1 - p), 0, TAU); ctx.fill();
      }
      ctx.globalAlpha = 1;
    }

    // 把一张横向条带图沿 (x1,y1)→(x2,y2) 拉伸
    function strip(im, x1, y1, x2, y2, thick, a) {
      const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy);
      if (L < 1) return;
      add(im, (x1 + x2) / 2, (y1 + y2) / 2, L * 1.04, thick, Math.atan2(dy, dx), a);
    }
    // 竖向条带图（贴图本身竖着）
    function vstrip(im, x1, y1, x2, y2, thick, a) {
      const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy);
      if (L < 1) return;
      add(im, (x1 + x2) / 2, (y1 + y2) / 2, thick, L, Math.atan2(dy, dx) + Math.PI / 2, a);
    }

    function drawLances(F, g) {
      for (const o of F.lances) {
        const a = 1 - o.t / o.T;
        if (o.rail) {
          const beam = A.img('fx_rail');
          if (beam) { vstrip(beam, o.pts[0], o.pts[1], o.pts[2], o.pts[3], 46 * (0.5 + 0.5 * a), a); continue; }
          ctx.globalAlpha = a;
          ctx.strokeStyle = '#38e6ff'; ctx.lineWidth = 30 * (0.6 + 0.4 * a); polyline(o.pts); ctx.stroke();
          ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 9; polyline(o.pts); ctx.stroke();
          continue;
        }
        if (A.img('fx_lightning')) {
          const p = o.pts, k = (g.time * 24) | 0;
          for (let i = 0; i + 3 < p.length; i += 2) strip(A.img('fx_lightning', k + i), p[i], p[i + 1], p[i + 2], p[i + 3], 70, a);
          continue;
        }
        ctx.globalAlpha = a;
        ctx.strokeStyle = '#4aa8ff'; ctx.lineWidth = 14; polyline(o.pts); ctx.stroke();
        ctx.strokeStyle = '#e6f4ff'; ctx.lineWidth = 4; polyline(o.pts); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }

    function drawLasers(F, g) {
      const laser = A.img('fx_laser'), bolt = A.img('fx_lightning', (g.time * 20) | 0);
      ctx.lineWidth = 3;
      for (const o of F.lasers) {
        const a = 1 - o.t / o.T;
        if (o.c === '#c8ff7a' && laser) { vstrip(laser, o.x1, o.y1, o.x2, o.y2, 12 * Math.sqrt(o.w || 1), a); continue; }
        if (o.c === '#8cc8ff' && bolt) { strip(bolt, o.x1, o.y1, o.x2, o.y2, 26, a); continue; }
        ctx.globalAlpha = a; ctx.strokeStyle = o.c || '#c8ff7a';
        ctx.beginPath(); ctx.moveTo(o.x1, o.y1); ctx.lineTo(o.x2, o.y2); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }

    // top：画在车头、城墙上面的一层（排气、扬尘）
    function drawParts(top) {
      for (const p of parts) {
        if (!p.top !== !top) continue;
        if (p.t < 0 || (p.delay && p.t < p.delay)) continue;
        if (p.id === 'chip' || p.id === 'ring') { codePart(p); continue; }
        const im = p.tint ? A.tinted(p.id, p.k, p.tint[0], p.tint[1]) : A.img(p.id, p.k);
        if (!im) continue;
        const k = p.t / p.T, s = p.s0 + (p.s1 - p.s0) * k;
        const a = p.a * (k < 1 - p.fade ? 1 : Math.max(0, (1 - k) / p.fade));
        const [w, h] = fit(im, s);
        if (p.add) { add(im, p.x, p.y - p.z, w, h, p.rot, a); continue; }
        ctx.globalAlpha = a;
        rimg(im, p.x, p.y - p.z, w, h, p.rot, 0.5, 0.5);
      }
      ctx.globalAlpha = 1; base();
    }

    // 代码画的粒子：碎块（水泥渣、血肉块）、冲击波环。不靠贴图，关了贴图也有
    function codePart(p) {
      const k = p.t / p.T, a = p.a * (k < 1 - p.fade ? 1 : Math.max(0, (1 - k) / p.fade));
      ctx.globalAlpha = a;
      if (p.id === 'ring') {
        const r = p.s0 + (p.s1 - p.s0) * (1 - (1 - k) * (1 - k));
        ctx.strokeStyle = p.col; ctx.lineWidth = p.lw * (1 - k * 0.7);
        ctx.beginPath(); ctx.ellipse(p.x, p.y, r, r * 0.62, 0, 0, TAU); ctx.stroke();
        ctx.globalAlpha = 1;
        return;
      }
      const s = p.s0, h = p.k;
      ctx.save(); ctx.translate(p.x, p.y - p.z); ctx.rotate(p.rot);
      ctx.fillStyle = p.col; ctx.strokeStyle = 'rgba(0,0,0,0.5)'; ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(-s * 0.5, -s * (0.15 + 0.3 * hash(h)));
      ctx.lineTo(s * (0.1 + 0.35 * hash(h + 1)), -s * 0.5);
      ctx.lineTo(s * 0.5, s * (0.05 + 0.35 * hash(h + 2)));
      ctx.lineTo(-s * (0.05 + 0.35 * hash(h + 3)), s * 0.45);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.restore();
      ctx.globalAlpha = 1;
    }
    // 碎块：n 块，颜色在 cols 里挑，从 (x, y) 往外崩
    function chips(n, x, y, cols, o) {
      o = o || {};
      for (let i = 0; i < n; i++) {
        const a = Math.random() * TAU, sp = (o.sp || 160) * (0.4 + Math.random() * 0.8);
        part('chip', (Math.random() * 1e6) | 0, x + (Math.random() - 0.5) * (o.spread || 20), y, {
          z: o.z || 10, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp * 0.45 + (o.vy || 0), vz: (o.vz || 200) * (0.6 + Math.random() * 0.7), g: 900,
          vr: (Math.random() - 0.5) * 16, s0: (o.size || 9) * (0.6 + Math.random() * 0.8), T: o.T || 0.9, fade: 0.3,
          col: cols[(Math.random() * cols.length) | 0], top: o.top,
        });
      }
    }
    function ring(x, y, r0, r1, col, lw, T, o) {
      part('ring', 0, x, y, Object.assign({ s0: r0, s1: r1, col, lw, T, fade: 0.6 }, o));
    }

    function drawPickups() {
      for (const p of pickups) {
        if (p.t < 0) continue;
        const im = A.img(p.id);
        if (!im) continue;
        const k = p.t / p.T, e = k * k;
        const x = p.x0 + (p.tx - p.x0) * e, y = p.y0 + (p.ty - p.y0) * e - Math.sin(k * Math.PI) * 60;
        const s = p.s * (1 - 0.3 * k);
        ctx.globalAlpha = k > 0.85 ? (1 - k) / 0.15 : 1;
        if (p.add) ctx.globalCompositeOperation = 'lighter';
        img(im, x, y, s, s, 0.5, 0.5);
        ctx.globalCompositeOperation = 'source-over';
      }
      ctx.globalAlpha = 1;
    }

    function drawPlanes(F) {
      const im = A.img('u_bomber');
      for (const p of F.planes) {
        const x = p.dir > 0 ? -100 + (W + 200) * (p.t / p.T) : W + 100 - (W + 200) * (p.t / p.T);
        if (im) {
          const [w, h] = fit(im, 170);
          ctx.globalAlpha = 0.3; ctx.fillStyle = '#000';
          ctx.beginPath(); ctx.ellipse(x + 30, p.y + 40, w * 0.4, h * 0.25, 0, 0, TAU); ctx.fill(); ctx.globalAlpha = 1;
          ctx.save(); ctx.translate(x, p.y - 30); ctx.scale(p.dir, 1); ctx.drawImage(im, -w / 2, -h / 2, w, h); ctx.restore();
          continue;
        }
        ctx.fillStyle = '#d6dbe0';
        ctx.save(); ctx.translate(x, p.y - 30); ctx.scale(p.dir, 1);
        ctx.beginPath(); ctx.moveTo(50, 0); ctx.lineTo(-40, -14); ctx.lineTo(-30, 0); ctx.lineTo(-40, 14); ctx.closePath(); ctx.fill();
        ctx.fillRect(-10, -40, 18, 80);
        ctx.restore();
      }
    }

    // ---------------------------------------------------------------- 天气
    function drawWeather(g) {
      const t = g.terrain;
      if (t === 'fog') {
        const fog = A.img('wx_fog');
        if (fog) {
          // 雾团平铺滚动，往下渐隐（离屏画好再用渐变抠掉下半）
          const s = 420, h = Math.ceil(g.targetY + 160), R = 0.5;
          if (!fogC || fogC.height !== Math.ceil(h * R)) fogC = A.canvasOf(W * R, h * R);
          const x = fogC.getContext('2d');
          x.setTransform(R, 0, 0, R, 0, 0); x.globalCompositeOperation = 'source-over';
          x.clearRect(0, 0, W, h);
          const off = (g.time * 14) % s, offy = (g.time * 4) % s;
          for (let y = -s + offy; y < h; y += s) for (let xx = -off; xx < W; xx += s) x.drawImage(fog, xx, y, s, s);
          for (let y = -s + offy * 0.6 + 150; y < h; y += s) for (let xx = -((g.time * 9 + 200) % s); xx < W; xx += s) x.drawImage(fog, xx, y, s, s);
          x.globalCompositeOperation = 'destination-in';
          const m = x.createLinearGradient(0, 0, 0, h);
          m.addColorStop(0, 'rgba(0,0,0,0.9)'); m.addColorStop(0.6, 'rgba(0,0,0,0.6)'); m.addColorStop(1, 'rgba(0,0,0,0)');
          x.fillStyle = m; x.fillRect(0, 0, W, h);
          ctx.drawImage(fogC, 0, 0, W, h);
        }
        const gr = ctx.createLinearGradient(0, 0, 0, g.targetY + 80);
        gr.addColorStop(0, `rgba(200,205,210,${fog ? 0.7 : 0.85})`); gr.addColorStop(1, 'rgba(200,205,210,0)');
        ctx.fillStyle = gr; ctx.fillRect(0, 0, W, g.targetY + 80);
      } else if (t === 'night') {
        drawNight(g);
      } else if (t === 'rain') {
        ctx.fillStyle = 'rgba(20,30,45,0.25)'; ctx.fillRect(0, 0, W, g.wallY);
        ctx.strokeStyle = 'rgba(170,190,220,0.45)'; ctx.lineWidth = 2; ctx.beginPath();
        for (let i = 0; i < 70; i++) {
          const x = (i * 97 + g.time * 120) % W, y = (i * 173 + g.time * 900) % g.wallY;
          ctx.moveTo(x, y); ctx.lineTo(x - 6, y + 26);
        }
        ctx.stroke();
      } else if (t === 'snow') {
        const fl = A.img('wx_flake');
        if (fl) ctx.globalCompositeOperation = 'lighter';
        ctx.fillStyle = 'rgba(255,255,255,0.8)';
        for (let i = 0; i < 70; i++) {
          const x = ((i * 131 + Math.sin(g.time + i) * 20) % W + W) % W, y = (i * 211 + g.time * (50 + (i % 5) * 8)) % g.wallY;
          if (fl) { const s = 7 + (i % 4) * 3; ctx.globalAlpha = 0.7; ctx.drawImage(fl, x, y, s, s); } else ctx.fillRect(x, y, 4, 4);
        }
        ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      }
    }

    // 夜晚：黑幕上用探照灯光锥抠亮
    function drawNight(g) {
      const R = 0.5, H = view.H;
      if (!dark) { dark = A.canvasOf(W * R, H * R); }
      const x = dark.getContext('2d');
      x.setTransform(1, 0, 0, 1, 0, 0);
      x.globalCompositeOperation = 'source-over';
      x.clearRect(0, 0, dark.width, dark.height);
      x.setTransform(R, 0, 0, R, 0, 0);
      const gr = x.createLinearGradient(0, 0, 0, g.wallY);
      gr.addColorStop(0, 'rgba(4,8,24,0.86)'); gr.addColorStop(Math.max(0, Math.min(1, g.targetY / g.wallY)), 'rgba(4,8,24,0.72)'); gr.addColorStop(1, 'rgba(4,8,24,0.3)');
      x.fillStyle = gr; x.fillRect(0, 0, W, g.wallY);
      x.globalCompositeOperation = 'destination-out';
      const ox = g.heroX, oy = g.wallY + 10, L = g.wallY - g.targetY + 220;
      const ang = Math.atan2((g.front ? g.front.y : g.targetY) - oy, (g.front ? g.front.x : ox) - ox);
      const cone = x.createRadialGradient(ox, oy, 20, ox, oy, L);
      cone.addColorStop(0, 'rgba(0,0,0,0.9)'); cone.addColorStop(0.7, 'rgba(0,0,0,0.6)'); cone.addColorStop(1, 'rgba(0,0,0,0)');
      x.fillStyle = cone; x.beginPath(); x.moveTo(ox, oy); x.arc(ox, oy, L, ang - 0.26, ang + 0.26); x.closePath(); x.fill();
      // 爆炸、火也照亮一圈
      for (const o of g.fx.booms) {
        const rg = x.createRadialGradient(o.x, o.y, 0, o.x, o.y, o.r * 2);
        rg.addColorStop(0, `rgba(0,0,0,${0.8 * (1 - o.t / o.T)})`); rg.addColorStop(1, 'rgba(0,0,0,0)');
        x.fillStyle = rg; x.fillRect(o.x - o.r * 2, o.y - o.r * 2, o.r * 4, o.r * 4);
      }
      for (const f of g.fx.fires) {
        const rg = x.createRadialGradient(f.x, f.y, 0, f.x, f.y, f.r * 1.6);
        rg.addColorStop(0, 'rgba(0,0,0,0.6)'); rg.addColorStop(1, 'rgba(0,0,0,0)');
        x.fillStyle = rg; x.fillRect(f.x - f.r * 1.6, f.y - f.r * 1.6, f.r * 3.2, f.r * 3.2);
      }
      ctx.drawImage(dark, 0, 0, W, H);
      // 光锥本身一点暖色
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = 0.07; ctx.fillStyle = '#ffe9b0';
      ctx.beginPath(); ctx.moveTo(ox, oy); ctx.arc(ox, oy, L, ang - 0.26, ang + 0.26); ctx.closePath(); ctx.fill();
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // ---------------------------------------------------------------- 载具
    function drawFieldVehicle(g) {
      const V = g.vehicle;
      if (!V || V.id !== 'apc' || !V.run) return;
      const x = V.run.x, y = V.run.y, im = A.img('v_apc');
      ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 3; ctx.beginPath();
      for (const dx of [-16, 0, 16]) { ctx.moveTo(x + dx, y + 40); ctx.lineTo(x + dx, y + 80); }
      ctx.stroke();
      if (im) { const [w, h] = fit(im, 96); img(im, x, y, w, h, 0.5, 0.5); return; }
      ctx.fillStyle = '#5d6b4a'; ctx.fillRect(x - 26, y - 34, 52, 68);
      ctx.fillStyle = '#7b8a62'; ctx.fillRect(x - 18, y - 22, 36, 30);
      ctx.fillStyle = '#2a2f24'; ctx.fillRect(x - 30, y - 30, 6, 60); ctx.fillRect(x + 24, y - 30, 6, 60);
    }
    function rotor(x, y, t, R, a0) {
      ctx.strokeStyle = 'rgba(220,220,220,0.55)'; ctx.lineWidth = 4;
      const a = t * 30 + (a0 || 0);
      ctx.beginPath();
      for (let k = 0; k < 2; k++) { const b = a + k * 1.57; ctx.moveTo(x - Math.cos(b) * R, y - Math.sin(b) * R); ctx.lineTo(x + Math.cos(b) * R, y + Math.sin(b) * R); }
      ctx.stroke();
      ctx.fillStyle = 'rgba(220,220,220,0.08)'; ctx.beginPath(); ctx.arc(x, y, R, 0, TAU); ctx.fill();
    }
    function drawHeliAt(x, y, t, s, spin) {
      ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.beginPath(); ctx.ellipse(x + 30 * s, y + 50 * s, 30 * s, 12 * s, 0, 0, TAU); ctx.fill();
      const im = A.img('v_heli');
      if (im) { const [w, h] = fit(im, 110 * s); img(im, x, y + 8 * s, w, h, 0.5, 0.5); }
      else {
        ctx.fillStyle = '#4e5a48'; ctx.beginPath(); ctx.ellipse(x, y, 16 * s, 30 * s, 0, 0, TAU); ctx.fill();
        ctx.fillRect(x - 4 * s, y + 20 * s, 8 * s, 34 * s);
      }
      rotor(x, y, spin ? t : 0, 50 * s, 0.4);
    }
    function drawHeli(g) {
      const V = g.vehicle;
      if (V && V.id === 'heli' && V.active > 0) drawHeliAt(V.x, V.y, g.time, 1, true);
    }
    function drawParked(g) {
      const V = g.vehicle;
      if (!V) return;
      const p = g.vehiclePos();
      if (V.id === 'tank') {
        const tank = A.img('v_tank');
        if (tank) {
          // 整车原地转向目标（炮管朝上的图，绕车身中心转），开炮时往后一顿
          const kick = Math.max(0, 1 - (G.time - (tankShotT || -9)) / 0.25);
          const [w, h] = fit(tank, 110), bx = p.x - Math.cos(V.aim) * kick * 6, by = p.y - Math.sin(V.aim) * kick * 6;
          ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.beginPath(); ctx.ellipse(p.x + 4, p.y + 10, 36, 22, 0, 0, TAU); ctx.fill();
          rimg(tank, bx, by, w, h, V.aim + Math.PI / 2, 0.5, 0.65); base();
          const mz = A.img('fx_muzzle', 1);
          if (mz && kick > 0.6) { add(mz, bx + Math.cos(V.aim) * h * 0.66, by + Math.sin(V.aim) * h * 0.66, 50, 50, V.aim, kick); flushAdd(); }
        } else {
          ctx.fillStyle = '#2a2f24'; ctx.fillRect(p.x - 34, p.y - 26, 68, 52);
          ctx.fillStyle = '#5d6b4a'; ctx.fillRect(p.x - 28, p.y - 22, 56, 44);
          ctx.fillStyle = '#7b8a62'; ctx.beginPath(); ctx.arc(p.x, p.y, 16, 0, TAU); ctx.fill();
          ctx.strokeStyle = '#7b8a62'; ctx.lineWidth = 9; ctx.lineCap = 'butt';
          ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + Math.cos(V.aim) * 46, p.y + Math.sin(V.aim) * 46); ctx.stroke();
        }
      } else if (V.id === 'apc' && !V.run) {
        const im = A.img('v_apc');
        if (im) { const [w, h] = fit(im, 80); img(im, p.x, p.y, w, h, 0.5, 0.5); }
        else {
          ctx.fillStyle = '#5d6b4a'; ctx.fillRect(p.x - 22, p.y - 30, 44, 60);
          ctx.fillStyle = '#7b8a62'; ctx.fillRect(p.x - 15, p.y - 20, 30, 26);
        }
      } else if (V.id === 'heli' && !(V.active > 0)) {
        drawHeliAt(p.x, p.y, 0, 0.75, false);
      }
      const D = V.def, ready = 1 - Math.max(0, Math.min(1, V.t / D.cd));
      if (ready < 1) {
        ctx.strokeStyle = 'rgba(255,211,74,0.8)'; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(p.x, p.y + 44, 9, -Math.PI / 2, -Math.PI / 2 + TAU * ready); ctx.stroke();
      }
    }

    function polyline(p) {
      ctx.beginPath(); ctx.moveTo(p[0], p[1]);
      for (let i = 2; i < p.length; i += 2) ctx.lineTo(p[i], p[i + 1]);
    }

    // ---------------------------------------------------------------- 城墙、技能台、英雄
    function heroRig(g) {
      const id = HERO_ART[g.weaponId] || 'hero';
      return (A.has(id) && A.rig(id)) || A.rig('hero');
    }
    // 英雄脚底、缩放、旋转、枪口位置
    // 英雄：上半身绕腰转向目标，目标在左边时整张镜像（换手），开枪有后坐、枪口火、抛壳
    // 各主武器的后坐：amp 冲量，tau 回位时间常数，pump 二段（霰弹枪上膛），jitter 持续抖动（像素），smoke 枪口烟
    const KICK = {
      rifle: { amp: 0.8, tau: 0.06 }, shotgun: { amp: 1.5, tau: 0.12, pump: 0.32, smoke: 1 }, sniper: { amp: 1.9, tau: 0.2, smoke: 1 },
      gatling: { amp: 0.3, tau: 0.05, jitter: 1.6 }, flamer: { amp: 0, tau: 0.1 }, railgun: { amp: 2, tau: 0.18, smoke: 1 },
    };
    const HS = { flip: 1, sx: 1, rot: 0, recoil: 0, pumpAt: -1, geo: null };
    function heroRig(g) {
      const id = HERO_ART[g.weaponId] || 'hero';
      return (A.has(id) && A.rig(id)) || A.rig('hero');
    }
    // 枪的自然朝向（贴图里腰 → 枪口，和竖直方向的夹角）
    function gunBase(b) {
      const p = b.def.pivot || {}, w = p.waist || [0.5, 0.56], m = p.muzzle || [0.5, 0.02];
      return Math.atan2((m[0] - w[0]) * b.W, (w[1] - m[1]) * b.H);
    }
    function heroStep(g) {
      const b = heroRig(g);
      if (!b) { HS.geo = null; return; }
      if (G !== HS.g) Object.assign(HS, { g: G, flip: 1, sx: 1, rot: 0, recoil: 0, pumpAt: -1, otherT: 0 });
      // 瞄准角：0 = 正上方，向右为正
      const ox = g.heroX, oy = g.heroY - 30;
      let th = 0;
      if (g.flameT > 0 && g.weapon.kind === 'flame') th = g.flameAng + Math.PI / 2;
      else if (g.time - g.shotT < 0.4 && g.aimAng !== undefined) th = g.aimAng + Math.PI / 2;
      else if (g.front) th = Math.atan2(g.front.x - ox, oy - g.front.y);
      th = Math.max(-75 * DEG, Math.min(75 * DEG, th));
      const base = gunBase(b);
      // 换边：目标在另一侧超过 12° 且持续 0.5 秒，整张镜像（不压扁），转角跟着镜像过去
      const other = (HS.flip > 0 && th < -12 * DEG) || (HS.flip < 0 && th > 12 * DEG);
      HS.otherT = other ? HS.otherT + dt : 0;
      if (HS.otherT > 0.5) { HS.flip = -HS.flip; HS.sx = HS.flip; HS.otherT = 0; HS.rot = -HS.rot * 0.3; }
      // 贴图里枪本来就斜朝外 base 度；对准目标只补差值，限制 ±24°：一半整个人绕脚底转，一半上半身绕腰转，
      // 身子不会大幅歪；更偏的目标枪口差一点，子弹照样从枪口飞向目标
      const want = Math.max(-24 * DEG, Math.min(24 * DEG, HS.flip * th - base));
      HS.rot += (want - HS.rot) * Math.min(1, dt * 12);
      const K = KICK[g.weaponId] || KICK.rifle;
      HS.recoil *= Math.exp(-dt / K.tau);
      if (HS.pumpAt > 0 && g.time >= HS.pumpAt) { HS.pumpAt = -1; HS.recoil += 0.45; }
      let jitter = 0;
      if (K.jitter && g.time - g.shotT < 0.15) jitter = K.jitter;
      if (g.weapon.kind === 'flame' && g.flameT > 0) jitter = 1.2;
      HS.body = HS.rot * 0.5;
      const T = RIG.pose(b, { aim: HS.rot * 0.5, recoil: Math.min(1.6, HS.recoil), breath: g.time, jitter });
      const sc = b.def.draw / b.H, fx = g.heroX, fy = g.heroY + 50;
      const bc = Math.cos(HS.body), bs = Math.sin(HS.body);
      const toWorld = (p) => {
        const lx = (p[0] - b.W / 2) * sc, ly = (p[1] - b.H) * sc;
        return [fx + (lx * bc - ly * bs) * HS.sx, fy + lx * bs + ly * bc];
      };
      const mzp = (b.def.pivot && b.def.pivot.muzzle) || [0.5, 0.02];
      const wp = (b.def.pivot && b.def.pivot.waist) || [0.5, 0.56];
      const m = toWorld(RIG.pointOf(b, T, 'upper', mzp[0], mzp[1]));
      const port = toWorld(RIG.pointOf(b, T, 'upper', wp[0] + (mzp[0] - wp[0]) * 0.45, wp[1] + (mzp[1] - wp[1]) * 0.45));
      const ang = HS.sx * (base + T.upper.r + T.root.r + HS.body);
      HS.geo = { b, T, sc, fx, fy, mx: m[0], my: m[1], px: port[0], py: port[1], dir: ang - Math.PI / 2 };
    }
    function heroFire(g) {
      const K = KICK[g.weaponId] || KICK.rifle, h = HS.geo;
      HS.recoil = Math.min(1.6, HS.recoil + K.amp);
      if (K.pump) HS.pumpAt = g.time + K.pump;
      if (!h) return;
      const k = g.weapon.kind;
      // 抛壳：从抛壳窗往枪的右侧（镜像时左侧）飞
      if (k === 'bullet' && Math.random() < (g.weaponId === 'gatling' ? 0.35 : 1)) {
        const side = h.dir + Math.PI / 2 * (HS.sx >= 0 ? 1 : -1);
        const sp = 90 + Math.random() * 70;
        part('drop_casing', 0, h.px, h.py + 40, { z: 40, vx: Math.cos(side) * sp, vy: Math.sin(side) * sp * 0.4 + 20, vz: 150 + Math.random() * 80, g: 900, vr: 18, s0: 9, s1: 9, T: 0.55 });
      }
      if (K.smoke) part('fx_smoke', g.shots, h.mx + Math.cos(h.dir) * 14, h.my + Math.sin(h.dir) * 14, { vx: Math.cos(h.dir) * 30, vy: Math.sin(h.dir) * 30 - 15, s0: 20, s1: 60, T: 0.7, a: 0.45, tint: ['#9a9590', 0.5], rot: Math.random() * TAU });
    }
    function muzzleOf(g) {
      const h = HS.geo;
      return h ? [h.mx, h.my] : [g.heroX, g.heroY - 30];
    }

    // 攻城：城墙的位置换成车队的车头（装甲撞角）。有贴图 convoy_front 就平铺，没有画几何占位
    // 动画：开着时轻微抖；被路障、核心挡住时发动机吼着往前顶（每次顶撞往前一冲）；残血冒烟、起火、车灯闪
    function drawConvoyFront(g, y, hp) {
      const run = g.state === 'run', push = g.blocked && run, moving = !g.blocked && run;
      const since = push ? 0.6 - (g.ramT || 0) : 9, lurch = since >= 0 && since < 0.2 ? -7 * Math.sin(since / 0.2 * Math.PI) : 0;
      const jig = (moving ? Math.sin(g.time * 40) * 0.8 : push ? Math.sin(g.time * 55) * 1.5 : 0) + lurch;
      const im = A.img('convoy_front', hp > 0.5 ? 0 : 1) || A.img('convoy_front');
      ctx.fillStyle = 'rgba(0,0,0,0.4)'; ctx.fillRect(0, y - 6 + jig, W, 12);
      if (im) { cvDraw(im, y + jig); if (hp <= 0.25) { const d = A.tinted('convoy_front', A.img('convoy_front', 1) ? 1 : 0, '#140c08', 0.35); if (d) cvDraw(d, y + jig); } }
      else {
        const yy = y + jig;
        // 撞角：前沿一排斜钢板
        ctx.fillStyle = '#2a2e31'; ctx.fillRect(0, yy + 20, W, 64);
        ctx.fillStyle = '#596168'; ctx.beginPath(); ctx.moveTo(0, yy + 26); ctx.lineTo(W / 2, yy - 4); ctx.lineTo(W, yy + 26); ctx.lineTo(W, yy + 54); ctx.lineTo(0, yy + 54); ctx.closePath(); ctx.fill();
        ctx.fillStyle = '#7b848b'; ctx.beginPath(); ctx.moveTo(0, yy + 26); ctx.lineTo(W / 2, yy - 4); ctx.lineTo(W, yy + 26); ctx.lineTo(W, yy + 32); ctx.lineTo(W / 2, yy + 3); ctx.lineTo(0, yy + 32); ctx.closePath(); ctx.fill();
        ctx.strokeStyle = 'rgba(0,0,0,0.6)'; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(0, yy + 26); ctx.lineTo(W / 2, yy - 4); ctx.lineTo(W, yy + 26); ctx.stroke();
        for (let x = 60; x < W; x += 120) { ctx.strokeStyle = 'rgba(0,0,0,0.35)'; ctx.beginPath(); ctx.moveTo(x, yy + 54); ctx.lineTo(x, yy + 30 - (1 - Math.abs(x - W / 2) / (W / 2)) * 28); ctx.stroke(); rivet(x - 30, yy + 44); rivet(x + 30, yy + 44); }
        hazard(0, yy + 56, W, 12);
        ctx.fillStyle = '#3d4348'; ctx.fillRect(0, yy + 68, W, 16);
        // 车灯
        for (const x of [150, W - 150]) { ctx.fillStyle = '#ffe9a8'; ctx.fillRect(x - 16, yy + 36, 32, 10); ctx.strokeStyle = '#1b1608'; ctx.lineWidth = 2; ctx.strokeRect(x - 16, yy + 36, 32, 10); }
        if (hp <= 0.5) {   // 挨打多了：焦痕
          ctx.fillStyle = 'rgba(12,10,8,0.55)';
          for (let i = 0; i < (hp <= 0.25 ? 8 : 4); i++) { ctx.beginPath(); ctx.ellipse(40 + hash(i * 7 + 3) * (W - 80), yy + 30 + hash(i * 5) * 26, 26 + hash(i) * 20, 10 + hash(i * 3) * 8, 0, 0, TAU); ctx.fill(); }
        }
      }
      // 两侧履带跟着路面转（几何占位才画，贴图自带履带）
      const o = (g.scrollY || 0) % 24;
      if (!im) for (const x of [0, W - 26]) {
        ctx.fillStyle = '#15171a'; ctx.fillRect(x, y + 4, 26, 80);
        ctx.fillStyle = '#3b4046'; for (let t = -24 + o; t < 80; t += 24) { const a = Math.max(y + 4, y + 4 + t), b = Math.min(y + 84, y + 4 + t + 10); if (b > a) ctx.fillRect(x + 3, a, 20, b - a); }
      }
      // 快散架了：车头几处起火
      if (hp < 0.2) for (let i = 0; i < 3; i++) {
        const f = A.img('fx_flame', ((G.time * 10) | 0) + i * 3);
        if (f) add(f, cvSpot(i), y + 24 + jig, 26, 52, 0, 0.75 + 0.25 * Math.sin(G.time * 15 + i));
      }
      // 车灯光柱（天色暗下来更明显；残血时一闪一闪）
      const dusk = g.timeLimit ? Math.max(0, g.clock / g.timeLimit - 0.5) * 2 : 0;
      const flick = hp < 0.25 && hash(((G.time * 12) | 0) * 7) < 0.25 ? 0.25 : 1;
      if (dusk > 0) {
        ctx.fillStyle = `rgba(255,236,170,${0.09 * dusk * flick})`;
        for (const x of [150, W - 150]) { ctx.beginPath(); ctx.moveTo(x - 14, y + 30); ctx.lineTo(x - 90, y - 380); ctx.lineTo(x + 90, y - 380); ctx.lineTo(x + 14, y + 30); ctx.closePath(); ctx.fill(); }
      }
      if (hp <= 0.25) { ctx.fillStyle = `rgba(40,6,2,${0.18 + 0.12 * Math.sin(G.time * 6)})`; ctx.fillRect(0, y - 4, W, 88); }
    }

    function cvSpot(i) { return 90 + hash(i * 17 + 5) * (W - 180); }
    // 车头贴图：比较短的（宽高比 < 6）画两辆并排各占半屏、保持比例，右边那辆镜像；底边对齐 y + 86
    function cvDraw(im, y) {
      const iw = im.naturalWidth || im.width, ih = im.naturalHeight || im.height, n = iw / ih < 6 ? 2 : 1, w = W / n, h = w * ih / iw;
      for (let i = 0; i < n; i++) {
        if (i % 2) { ctx.save(); ctx.translate(W, 0); ctx.scale(-1, 1); ctx.drawImage(im, W - (i + 1) * w, y + 86 - h, w + 0.5, h); ctx.restore(); }
        else ctx.drawImage(im, i * w, y + 86 - h, w + 0.5, h);
      }
    }
    // 攻城：车队的排气（顶撞时冒黑烟）、履带扬尘、残血冒烟；画在车头上面那层，开着的时候被甩到后面
    function convoyFx(g) {
      if (g.state !== 'run') return;
      const y = g.wallY, hp = g.wallHp / g.wallMax, push = g.blocked;
      cvSmokeT -= dt; cvDustT -= dt; cvHurtT -= dt;
      if (cvSmokeT <= 0) {
        cvSmokeT = push ? 0.07 : 0.16;
        for (const x of [44, W - 44]) part('fx_smoke', (Math.random() * 4) | 0, x + (Math.random() - 0.5) * 6, y + 96, {
          top: true, vx: (x < W / 2 ? -1 : 1) * (10 + Math.random() * 20), vy: push ? 25 : 10, s0: push ? 22 : 16, s1: push ? 95 : 60, T: push ? 1.2 : 0.9,
          a: push ? 0.6 : 0.3, rot: Math.random() * TAU, tint: push ? ['#141210', 0.85] : ['#6e6a66', 0.6] });
      }
      if (!push && cvDustT <= 0) {
        cvDustT = 0.12;
        for (const x of [13, W - 13]) part('fx_smoke', (Math.random() * 4) | 0, x, y + 86, { top: true, vx: (x < W / 2 ? -1 : 1) * 15, s0: 18, s1: 64, T: 0.7, a: 0.4, rot: Math.random() * TAU, tint: ['#8b7d66', 0.65] });
      }
      if (hp < 0.4 && cvHurtT <= 0) {
        cvHurtT = hp < 0.2 ? 0.16 : 0.3;
        const i = (Math.random() * 3) | 0;
        part('fx_smoke', i, cvSpot(i) + (Math.random() - 0.5) * 16, y + 30, { top: true, vx: 6, vy: -28, s0: 20, s1: 90, T: 1.4, a: 0.5, rot: Math.random() * TAU, tint: ['#22201e', 0.8] });
      }
    }

    function drawWall(g) {
      const y = g.wallY, H = view.H, hp = g.wallHp / g.wallMax;
      const im = A.img(hp > 0.5 ? 'wall_ok' : hp > 0.25 ? 'wall_damaged' : 'wall_critical') || A.img(hp > 0.5 ? 'wall_ok' : 'wall_damaged');
      // 墙后地面
      const fl = A.img('base_floor');
      if (fl) {
        const th = fl.naturalHeight * W / fl.naturalWidth;
        for (let yy = y + 60; yy < H; yy += th) ctx.drawImage(fl, 0, yy, W, th + 1);
        // 压暗，HUD 文字和英雄才看得清
        const gr = ctx.createLinearGradient(0, y + 60, 0, H);
        gr.addColorStop(0, 'rgba(10,12,14,0.55)'); gr.addColorStop(1, 'rgba(10,12,14,0.75)');
        ctx.fillStyle = gr; ctx.fillRect(0, y + 60, W, H - y - 60);
      }
      else {
        const gr = ctx.createLinearGradient(0, y + 84, 0, H);
        gr.addColorStop(0, '#2e3236'); gr.addColorStop(1, '#3d4246');
        ctx.fillStyle = gr; ctx.fillRect(0, y + 60, W, H - y - 60);
      }
      if (g.attack) drawConvoyFront(g, y, hp);
      else if (im) {
        const tw = im.naturalWidth / PX, th = im.naturalHeight / PX, top = y + 84 - th;
        ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.fillRect(0, y + 84, W, 10);
        for (let x = 0; x < W; x += tw) ctx.drawImage(im, x, top, tw, th);
        if (hp <= 0.25) {   // 濒危：压暗一点，残血时一闪一闪
          ctx.fillStyle = `rgba(40,6,2,${0.18 + 0.12 * Math.sin(G.time * 6)})`; ctx.fillRect(0, top, W, th);
        }
      } else {
        ctx.fillStyle = '#5b6168'; ctx.fillRect(0, y, W, 84);
        ctx.fillStyle = '#6e757d';
        for (let x = 0; x < W; x += 60) ctx.fillRect(x + 3, y + 4, 54, 34);
        ctx.fillStyle = '#4a5056'; ctx.fillRect(0, y + 78, W, 6);
      }
      // 技能台
      const empty = A.img('pad_empty');
      const used = new Set(g.owned.map(k => g.padX(k)));
      for (let i = 0; i < g.maxSlots; i++) {
        const x = g.slotX(i);
        if (empty) { if (!used.has(x)) { const [w, h] = fit(empty, 62); img(empty, x, g.padY + 26, w, h, 0.5, 1); } continue; }
        ctx.fillStyle = '#2d3238'; ctx.beginPath(); ctx.arc(x, g.padY, 30, 0, TAU); ctx.fill();
        ctx.strokeStyle = '#8b939b'; ctx.lineWidth = 3; ctx.stroke();
      }
      // 墙上炮塔
      const tb = A.img('u_turret_base'), tbar = A.img('u_turret_barrel');
      for (let i = 0; i < g.B.turrets; i++) {
        const x = g.turretX(i), ty = g.wallY + 8;
        const a = g.turretAim[i] !== undefined ? g.turretAim[i] : -Math.PI / 2;
        const kick = Math.max(0, 1 - (g.time - g.turretShotT) / 0.12);
        if (tb && tbar) {
          img(tb, x, ty, 40, 39, 0.5, 0.5);
          const [w, h] = fit(tbar, 42), bx = x - Math.cos(a) * kick * 5, by = ty - Math.sin(a) * kick * 5;
          rimg(tbar, bx, by, w, h, a + Math.PI / 2, 0.5, 0.85); base();
          const mz = A.img('fx_muzzle', i + g.shots);
          if (mz && kick > 0.5) add(mz, bx + Math.cos(a) * 38, by + Math.sin(a) * 38, 26, 26, a, kick);
          continue;
        }
        ctx.fillStyle = '#3b4148'; ctx.fillRect(x - 14, ty - 12, 28, 24);
        ctx.strokeStyle = '#c9cdd2'; ctx.lineWidth = 6;
        ctx.beginPath(); ctx.moveTo(x, ty); ctx.lineTo(x + Math.cos(a) * 26, ty + Math.sin(a) * 26); ctx.stroke();
      }
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      g.owned.forEach((k) => {
        const x = g.padX(k), sk = SKILLS[k];
        let ready = 1;
        if (g.cd[k] !== undefined) ready = 1 - Math.max(0, Math.min(1, g.cd[k] / g.S[k].cd));
        const pim = A.img('pad_' + k);
        // 冷却突然变大 = 刚放完技能
        if (g.cd[k] !== undefined) {
          if (padCd[k] !== undefined && g.cd[k] > padCd[k] + 0.3) padFire[k] = g.time;
          padCd[k] = g.cd[k];
        }
        const pulse = padFire[k] !== undefined ? Math.max(0, 1 - (g.time - padFire[k]) / 0.3) : 0;
        if (pim) {
          if (g.evolved(k)) {
            ctx.fillStyle = 'rgba(255,194,58,0.35)'; ctx.beginPath(); ctx.ellipse(x, g.padY + 22, 40, 14, 0, 0, TAU); ctx.fill();
            ctx.strokeStyle = '#ffc23a'; ctx.lineWidth = 3; ctx.stroke();
          }
          const [w, h] = fit(pim, 76);
          ctx.globalAlpha = 0.55 + 0.45 * ready;
          img(pim, x, g.padY + 26, w * (1 + 0.06 * pulse), h * (1 - 0.1 * pulse), 0.5, 1);
          ctx.globalAlpha = 1;
          if (pulse > 0) {
            const fl = A.img(k === 'lance' ? 'fx_spark_elec' : k === 'ice' ? 'fx_frostburst' : 'fx_muzzle', g.shots);
            if (fl) add(fl, x, g.padY - 26, 60 * (1.2 - pulse * 0.4), 60 * (1.2 - pulse * 0.4), pulse * 3, pulse);
          }
          if (ready < 1) {
            ctx.strokeStyle = 'rgba(0,0,0,0.55)'; ctx.lineWidth = 6;
            ctx.beginPath(); ctx.arc(x, g.padY + 26, 9, 0, TAU); ctx.stroke();
            ctx.strokeStyle = '#ffd34a'; ctx.lineWidth = 4;
            ctx.beginPath(); ctx.arc(x, g.padY + 26, 9, -Math.PI / 2, -Math.PI / 2 + TAU * ready); ctx.stroke();
          }
        } else {
          if (g.evolved(k)) {
            ctx.strokeStyle = '#ffc23a'; ctx.lineWidth = 5;
            ctx.beginPath(); ctx.arc(x, g.padY, 33, 0, TAU); ctx.stroke();
          }
          ctx.fillStyle = sk.color; ctx.globalAlpha = 0.35 + 0.65 * ready;
          ctx.beginPath(); ctx.arc(x, g.padY, 25, 0, TAU); ctx.fill();
          ctx.globalAlpha = 1;
          ctx.fillStyle = '#111'; ctx.font = '900 26px sans-serif';
          ctx.fillText(k === 'gun' ? g.weapon.short : sk.short, x, g.padY + 1);
        }
        let lv = 0;
        for (const id in g.cardLv) if (id.indexOf(k === 'thermo' ? 'th_' : k + '_') === 0) lv += g.cardLv[id];
        if (lv) {
          ctx.font = '800 18px sans-serif'; ctx.lineWidth = 4; ctx.strokeStyle = '#1a1205';
          ctx.strokeText('+' + lv, x + 30, g.padY - 22);
          ctx.fillStyle = '#ffe17a'; ctx.fillText('+' + lv, x + 30, g.padY - 22);
        }
      });
      drawHero(g);
      flushAdd();
      drawParked(g);
      // 无人机
      if (g.has('drone')) {
        const dim = A.img('u_drone');
        for (let i = 0; i < g.S.drone.count; i++) {
          const p = g.dronePos(i);
          if (dim) {
            ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.beginPath(); ctx.ellipse(p.x + 10, p.y + 30, 16, 6, 0, 0, TAU); ctx.fill();
            img(dim, p.x, p.y + Math.sin(g.time * 3 + i) * 3, 46, 35, 0.5, 0.5);
            continue;
          }
          ctx.fillStyle = '#b6f06a';
          ctx.beginPath(); ctx.moveTo(p.x, p.y - 12); ctx.lineTo(p.x + 12, p.y); ctx.lineTo(p.x, p.y + 12); ctx.lineTo(p.x - 12, p.y); ctx.closePath(); ctx.fill();
        }
      }
    }

    function drawHero(g) {
      const h = HS.geo;
      if (!h) {
        const t = g.front, ang = t ? Math.atan2(t.y - (g.heroY - 30), t.x - g.heroX) : -Math.PI / 2;
        ctx.fillStyle = '#3d6fb6'; ctx.beginPath(); ctx.arc(g.heroX, g.heroY, 28, 0, TAU); ctx.fill();
        ctx.strokeStyle = '#cfe0ff'; ctx.lineWidth = 3; ctx.stroke();
        ctx.strokeStyle = '#d9d9d9'; ctx.lineWidth = 10; ctx.lineCap = 'butt';
        ctx.beginPath(); ctx.moveTo(g.heroX, g.heroY); ctx.lineTo(g.heroX + Math.cos(ang) * 48, g.heroY + Math.sin(ang) * 48); ctx.stroke();
        return;
      }
      ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.beginPath(); ctx.ellipse(h.fx, h.fy, 30, 10, 0, 0, TAU); ctx.fill();
      ctx.save(); ctx.translate(h.fx, h.fy); ctx.scale(HS.sx, 1); ctx.rotate(HS.body || 0);
      RIG.draw(ctx, h.b, h.T, 0, 0, h.sc, {});
      ctx.restore();
      const k = g.weapon.kind, since = g.time - g.shotT;
      // 电磁炮蓄力：枪口电光越来越亮
      if (k === 'rail' && g.front) {
        const ch = 1 - Math.max(0, g.gunT) / g.S.gun.interval;
        const im = A.img('fx_spark_elec', (g.time * 14) | 0);
        if (im && ch > 0.35) add(im, h.mx, h.my, 18 + 34 * ch, 18 + 34 * ch, g.time * 9, (ch - 0.35) / 0.65);
      }
      // 枪口火
      if ((k === 'bullet' && since < 0.05) || (k === 'rail' && since < 0.12)) {
        const mz = A.img('fx_muzzle', g.shots);
        if (mz) {
          const s = g.weaponId === 'gatling' ? 34 : g.weaponId === 'shotgun' ? 64 : g.weaponId === 'sniper' ? 58 : k === 'rail' ? 70 : 46;
          add(mz, h.mx + Math.cos(h.dir) * s * 0.32, h.my + Math.sin(h.dir) * s * 0.32, s, s, g.shots * 1.3, 1);
        }
      }
      flushAdd();
    }

    // ---------------- 局内 HUD：军用工业风（钢板 + 警示条 + 凹槽进度条），字体 DY（css/game.css 里加载）
    const HUD_FONT = '"DY", "PingFang SC", "Noto Sans CJK SC", sans-serif';
    const hudTexs = {};
    if (root.document && document.fonts && document.fonts.load) document.fonts.load('20px DY').catch(() => {});
    function hudTex(name) {             // assets/ui/ui_tex_<name>.webp → 平铺图案（没有这张图就返回 null，只画渐变）
      if (!(root.ZD_UI_ASSETS || {})['ui_tex_' + name]) return null;
      let t = hudTexs[name];
      if (!t) {
        t = hudTexs[name] = { pat: null };
        const im = new Image();
        im.onload = () => {
          t.pat = ctx.createPattern(im, 'repeat');
          if (t.pat && t.pat.setTransform && root.DOMMatrix) t.pat.setTransform(new DOMMatrix().scale(0.5));
        };
        im.src = 'assets/ui/ui_tex_' + name + '.webp';
      }
      return t.pat;
    }
    function hudFont(px) { ctx.font = `${px}px ${HUD_FONT}`; }
    function plate(x, y, w, h, tex, c0, c1) {   // 钢板：纹理 + 明暗渐变 + 上亮下暗的倒角
      const pat = tex && hudTex(tex);
      if (pat) { ctx.fillStyle = pat; ctx.fillRect(x, y, w, h); }
      const gr = ctx.createLinearGradient(0, y, 0, y + h);
      gr.addColorStop(0, c0); gr.addColorStop(1, c1);
      ctx.fillStyle = gr; ctx.fillRect(x, y, w, h);
      ctx.fillStyle = 'rgba(255,255,230,0.16)'; ctx.fillRect(x, y, w, 1.5);
      ctx.fillStyle = 'rgba(0,0,0,0.55)'; ctx.fillRect(x, y + h - 2, w, 2);
    }
    function hazard(x, y, w, h, c) {    // 黄黑斜条（c 换条纹颜色）
      ctx.save(); ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
      ctx.fillStyle = '#18190f'; ctx.fillRect(x, y, w, h);
      ctx.fillStyle = c || '#e5b52c';
      for (let i = x - h; i < x + w + h; i += 22) {
        ctx.beginPath(); ctx.moveTo(i, y + h); ctx.lineTo(i + 11, y + h); ctx.lineTo(i + 11 + h, y); ctx.lineTo(i + h, y); ctx.closePath(); ctx.fill();
      }
      ctx.restore();
    }
    function rivet(x, y) {
      const gr = ctx.createRadialGradient(x - 1.2, y - 1.4, 0.5, x, y, 4.5);
      gr.addColorStop(0, '#d9dcc6'); gr.addColorStop(0.5, '#6c7059'); gr.addColorStop(1, '#262820');
      ctx.fillStyle = gr; ctx.beginPath(); ctx.arc(x, y, 4, 0, TAU); ctx.fill();
    }
    function groove(x, y, w, h, p, c0, c1) {    // 凹槽进度条：深色槽 + 分段填充 + 上沿高光
      ctx.fillStyle = '#060705'; ctx.fillRect(x - 2, y - 2, w + 4, h + 4);
      ctx.fillStyle = '#121410'; ctx.fillRect(x, y, w, h);
      if (p > 0) {
        const fw = w * p;
        const gr = ctx.createLinearGradient(0, y, 0, y + h);
        gr.addColorStop(0, c0); gr.addColorStop(1, c1);
        ctx.fillStyle = gr; ctx.fillRect(x, y, fw, h);
        ctx.fillStyle = 'rgba(0,0,0,0.35)';
        for (let i = x + 12; i < x + fw; i += 12) ctx.fillRect(i, y, 2, h);
        ctx.fillStyle = 'rgba(255,255,255,0.28)'; ctx.fillRect(x, y, fw, 2);
      }
      ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(x, y, w, 2);
    }
    function label(text, x, y, px, color, align) {
      hudFont(px); ctx.textAlign = align || 'center';
      ctx.lineWidth = 4; ctx.lineJoin = 'round'; ctx.strokeStyle = 'rgba(0,0,0,0.85)'; ctx.strokeText(text, x, y + 1);
      ctx.fillStyle = color; ctx.fillText(text, x, y);
    }
    function pill(text, x, y, align, color, px) {  // 小黑底牌子
      hudFont(px); const tw = ctx.measureText(text).width + 22, h = px + 12;
      const x0 = align === 'right' ? x - tw : x;
      ctx.fillStyle = 'rgba(8,9,6,0.78)'; ctx.fillRect(x0, y - h / 2, tw, h);
      ctx.strokeStyle = 'rgba(0,0,0,0.9)'; ctx.lineWidth = 2; ctx.strokeRect(x0, y - h / 2, tw, h);
      ctx.fillStyle = 'rgba(255,255,230,0.1)'; ctx.fillRect(x0 + 1, y + h / 2 - 2, tw - 2, 1);
      label(text, x0 + tw / 2, y + 1, px, color);
    }

    // 经验条右端：手机上局内按钮（自动 / x1 / 暂停）压到经验条那一行时，经验条停在按钮左边
    let xpCache = { key: '', end: 0, t: 0 };
    function xpEnd(v) {
      const key = v.H + 'x' + v.scale + 'x' + v.ox + 'x' + v.oy, now = performance.now();
      if (xpCache.key === key || (xpCache.key === 'hidden' && now - xpCache.t < 1000)) return xpCache.end;
      let end = W - 18;
      const hb = root.document && document.getElementById('hudBtns');
      const r = hb && hb.getBoundingClientRect();
      if (!r || !r.width) { xpCache = { key: 'hidden', end, t: now }; return end; }   // 按钮没显示（电脑版），隔 1 秒再量
      if ((r.bottom - v.oy) / v.scale > 56) end = Math.min(end, (r.left - v.ox) / v.scale - 10);
      xpCache = { key, end: Math.max(160, end), t: now };
      return xpCache.end;
    }

    function drawHud(g, info) {
      const v = view;
      ctx.setTransform(v.scale * v.dpr, 0, 0, v.scale * v.dpr, v.ox * v.dpr, v.oy * v.dpr);
      const H = v.H;
      ctx.textBaseline = 'middle';
      // 顶栏：深色钢板 + 下沿警示条
      ctx.globalAlpha = 0.92;
      plate(0, 0, W, 84, 'dark', 'rgba(60,64,48,0.55)', 'rgba(12,13,10,0.9)');
      ctx.globalAlpha = 1;
      hazard(0, 84, W, 7);
      ctx.fillStyle = '#000'; ctx.fillRect(0, 91, W, 2);
      // 攻城显示离天黑还剩多久，最后 30 秒变红闪
      const left = g.attack ? Math.max(0, g.timeLimit - g.clock) : g.time;
      const m = Math.floor(left / 60), s = Math.floor(left % 60);
      const hurry = g.attack && left < 30;
      pill(`${g.attack ? '天黑 ' : ''}${m}:${String(s).padStart(2, '0')}`, 14, 30, 'left', hurry ? ((g.time * 3 | 0) % 2 ? '#ff6a4a' : '#ffd15c') : '#c9c4ab', 20);
      label(g.stress ? '压测模式' : g.endless ? `深渊 · 第 ${g.wave} 波` : g.attack ? `攻城 · 第 ${g.wave} / ${g.waves} 段` : `第 ${g.wave} / ${g.waves} 波`, g.attack ? 270 : 250, 30, g.attack ? 28 : 32, '#f0e8c8');
      // 经验条 + 等级牌
      const p = Math.min(1, g.xp / g.need());
      groove(78, 60, xpEnd(v) - 78, 14, p, '#7cc4ff', '#2a6fc0');
      plate(10, 52, 60, 30, 'yellow', 'rgba(255,236,160,0.35)', 'rgba(150,90,0,0.55)');
      ctx.strokeStyle = '#1a1203'; ctx.lineWidth = 2; ctx.strokeRect(10, 52, 60, 30);
      hudFont(19); ctx.textAlign = 'center'; ctx.fillStyle = '#221a06'; ctx.fillText(`Lv ${g.level}`, 40, 68);
      // BOSS 血条：顶栏下面一条红钢板
      let boss = null;
      for (const e of g.enemies) if (e.boss && e.alive) { boss = e; break; }
      if (boss) {
        const by0 = 100, st = stOf(boss), name = (st.boss || (st.boss = bossOf(g))).name;
        plate(16, by0, W - 32, 38, 'dark', 'rgba(140,22,12,0.7)', 'rgba(40,4,2,0.92)');
        ctx.strokeStyle = 'rgba(10,2,1,0.95)'; ctx.lineWidth = 2; ctx.strokeRect(16, by0, W - 32, 38);
        hudFont(20); const nw = ctx.measureText(name).width;
        label(name, 28, by0 + 19, 20, '#ffd9c8', 'left');
        groove(40 + nw, by0 + 12, W - 64 - nw, 14, Math.max(0, boss.hp / boss.maxHp), '#ff7a4a', '#8a1a10');
      }
      // 底部：城墙血条钢板
      const hp = Math.max(0, g.wallHp / g.wallMax), by = H - 62;
      plate(44, by - 8, W - 88, 44, 'steel', 'rgba(110,118,88,0.55)', 'rgba(24,26,19,0.8)');
      ctx.strokeStyle = 'rgba(10,11,8,0.95)'; ctx.lineWidth = 2; ctx.strokeRect(44, by - 8, W - 88, 44);
      rivet(53, by + 14); rivet(W - 53, by + 14);
      groove(64, by, W - 128, 26, hp, hp > 0.5 ? '#8fd04a' : hp > 0.25 ? '#ffd15c' : '#ff6a4a', hp > 0.5 ? '#3f7d1c' : hp > 0.25 ? '#b9790e' : '#8a1a10');
      label(`${g.attack ? '车队' : '城墙'} ${Math.ceil(g.wallHp)} / ${g.wallMax}`, W / 2, by + 13, 19, '#f0e8c8');
      pill(`击杀 ${g.kills}`, 14, H - 98, 'left', '#e6e2cc', 19);
      pill(`金币 ${Math.floor(g.coins)}`, W - 14, H - 98, 'right', '#ffcb4a', 19);
      if (info && info.fps) {
        ctx.textAlign = 'left'; ctx.fillStyle = '#7cff7c'; ctx.font = '700 18px monospace';
        ctx.fillText(`${info.fps.toFixed(0)} fps  怪 ${g.enemies.length}  弹 ${g.bullets.length}  粒 ${parts.length}`, 20, 112);
      }
    }

    return { resize, draw, setDensity(d) { maxDen = d; }, get view() { return view; } };
  }

  root.ZD_RENDER = { createRenderer };
})(window);

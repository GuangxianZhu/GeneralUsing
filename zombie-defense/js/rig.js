// 角色切件动画：把一张角色图按切件线切成零件，按参数驱动走路、攻击、受击、死亡。
// 游戏和 rig-editor.html 共用。数据在 assets/rigs.js（window.ZD_RIGS）。
(function (root) {
  'use strict';
  const TAU = Math.PI * 2;
  const DEG = Math.PI / 180;

  const ORDER = {
    humanoid: ['legL', 'legR', 'torso', 'armL', 'armR', 'head'],
    quad: ['legL', 'legR', 'torso', 'head'],
    winged: ['armL', 'armR', 'torso'],
    static: ['torso'],
    shooter: ['legs', 'upper'],   // 英雄：腿不动，上半身（含枪）绕腰转向目标
  };
  const PART_NAMES = ['head', 'torso', 'armL', 'armR', 'legL', 'legR', 'legs', 'upper'];

  // ---------------------------------------------------------------- 切件
  // 每个零件 = 若干矩形区域的并集（像素坐标）。四肢、头往躯干方向多带 pad 像素，转动时不露缝
  function regions(def, W, H) {
    const c = def.cut;
    const pad = Math.max(2, Math.round(H * 0.025));
    if (def.type === 'shooter') {
      const hip = c.hip * H;
      return { upper: [[0, 0, W, hip + pad]], legs: [[0, hip - pad, W, H - hip + pad]] };
    }
    const apad = Math.max(1, Math.round(W * 0.012));   // 手臂往躯干里只多带一点，抬手时不带出躯干边
    const neck = c.neck * H, sh = c.sh * H, hip = c.hip * H, ab = c.armBot * H;
    const tx0 = c.tx0 * W, tx1 = c.tx1 * W, sp = c.split * W;
    const R = {};
    R.head = [[0, 0, W, neck + pad]];
    R.torso = [[0, neck, W, sh - neck], [tx0, sh, tx1 - tx0, hip - sh + pad]];
    R.armL = [[0, sh - pad, tx0 + apad, ab - sh + pad]];
    R.armR = [[tx1 - apad, sh - pad, W - tx1 + apad, ab - sh + pad]];
    R.legL = [[tx0, hip - pad, sp - tx0 + 1, ab - hip + pad], [0, ab, sp + 1, H - ab]];
    R.legR = [[sp - 1, hip - pad, tx1 - sp + 1, ab - hip + pad], [sp - 1, ab, W - sp + 1, H - ab]];
    for (const k in R) R[k] = R[k].filter(r => r[2] > 0 && r[3] > 0);
    return R;
  }

  function pivotOf(def, name, W, H) {
    const p = def.pivot || {};
    if (def.type === 'shooter' && (name === 'upper' || name === 'legs' || name === 'torso')) {
      const w = p.waist || [0.5, def.cut.hip];
      return [w[0] * W, w[1] * H];
    }
    if (p[name]) return [p[name][0] * W, p[name][1] * H];
    if (name === 'torso') return [(def.cut.split || 0.5) * W, (def.cut.hip < 1 ? def.cut.hip : 0.6) * H];
    return [W / 2, H / 2];
  }

  function makeCanvas(w, h) {
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h));
    return c;
  }

  // 同一形状染色（冰冻、焦黑、受击闪白用）
  function tinted(src, color, amount) {
    const c = makeCanvas(src.width, src.height);
    const x = c.getContext('2d');
    x.drawImage(src, 0, 0);
    x.globalCompositeOperation = 'source-atop';
    x.globalAlpha = amount;
    x.fillStyle = color;
    x.fillRect(0, 0, c.width, c.height);
    return c;
  }

  function build(def, img) {
    const W = img.naturalWidth || img.width, H = img.naturalHeight || img.height;
    const R = regions(def, W, H);
    const order = ORDER[def.type] || ORDER.humanoid;
    const parts = {};
    for (const name of order) {
      const rs = R[name];
      if (!rs || !rs.length) continue;
      let x0 = W, y0 = H, x1 = 0, y1 = 0;
      for (const r of rs) {
        x0 = Math.min(x0, r[0]); y0 = Math.min(y0, r[1]);
        x1 = Math.max(x1, r[0] + r[2]); y1 = Math.max(y1, r[1] + r[3]);
      }
      x0 = Math.max(0, Math.floor(x0)); y0 = Math.max(0, Math.floor(y0));
      x1 = Math.min(W, Math.ceil(x1)); y1 = Math.min(H, Math.ceil(y1));
      if (x1 <= x0 || y1 <= y0) continue;
      const cv = makeCanvas(x1 - x0, y1 - y0);
      const g = cv.getContext('2d');
      g.save();
      g.beginPath();
      for (const r of rs) g.rect(r[0] - x0, r[1] - y0, r[2], r[3]);
      g.clip();
      g.drawImage(img, -x0, -y0);
      g.restore();
      parts[name] = {
        name, cv, ox: x0, oy: y0, pv: pivotOf(def, name, W, H),
        white: tinted(cv, '#ffffff', 0.85), ice: tinted(cv, '#bfefff', 0.4), char: tinted(cv, '#140c08', 0.85),
      };
    }
    const ord = order.filter(n => parts[n]);
    const swapped = ord.slice(), iL = swapped.indexOf('legL'), iR = swapped.indexOf('legR');
    if (iL >= 0 && iR >= 0) { swapped[iL] = 'legR'; swapped[iR] = 'legL'; }
    return { def, W, H, order: ord, orderSwap: swapped, parts };
  }

  // ---------------------------------------------------------------- 姿势
  // st: { walk: 走路相位（圈数，持续增加）, atk: 攻击进度 0~1（<0 不攻击）, hit: 受击剩余 0~1 }
  // 返回 { root: {x, y, r, sx, sy}, 各零件: {x, y, r, sx, sy} }，x/y 单位是像素
  function pose(b, st) {
    const d = b.def, A = d.anim || {}, H = b.H;
    const T = { root: { x: 0, y: 0, r: 0, sx: 1, sy: 1 } };
    for (const n of b.order) T[n] = { x: 0, y: 0, r: 0, sx: 1, sy: 1 };
    const ph = (st.walk || 0) * TAU;
    const s = Math.sin(ph), c = Math.cos(ph);
    const rt = T.root;

    if (d.type === 'winged') {
      const f = (A.flap || 24) * DEG;
      if (T.armL) { T.armL.r = f * s; T.armL.sx = 1 - 0.18 * Math.abs(s); }
      if (T.armR) { T.armR.r = -f * s; T.armR.sx = 1 - 0.18 * Math.abs(s); }
      rt.y = -(A.bob || 0.04) * H * (0.5 + 0.5 * s);
      rt.r = (A.sway || 4) * DEG * Math.sin(ph * 0.5);
    } else if (d.type !== 'static') {
      // 两条腿差半圈交替迈步。俯视斜前方看：往前（朝镜头）的腿显得长、脚往下；往后的腿显得短、脚往上；
      // 往前迈的那半圈脚离地（抬起、膝盖往外一点），往后蹬的那半圈脚踩地
      const lift = A.lift || 0.03, lr = (A.legRot || 6) * DEG, str = A.stride !== undefined ? A.stride : (d.type === 'quad' ? 0.2 : 0.18);
      for (const [n, p, v, side] of [['legL', s, c, 1], ['legR', -s, -c, -1]]) {
        const t = T[n];
        if (!t) continue;
        const up = Math.max(0, v);
        t.sy = 1 + str * p - lift * 1.2 * up;
        t.y = -lift * H * up;
        t.r = side * lr * 0.6 * up;
      }
      T.swap = s > 0;                 // 左腿在前：左腿画在右腿上面
      rt.y = -(A.bob || 0.015) * H * (0.5 - 0.5 * Math.cos(2 * ph));
      rt.r = (A.sway || 3) * DEG * s * 0.5;
      // 手臂和对侧的腿同步：右腿往前时左臂往前
      const sw = (A.armSwing || 0) * DEG, ast = str * 0.6;
      if (T.armL) { T.armL.r = -sw * s; T.armL.sy = 1 - ast * s; }
      if (T.armR) { T.armR.r = -sw * s; T.armR.sy = 1 + ast * s; }
      if (T.head) T.head.r = (A.headTilt || 0) * DEG * Math.sin(ph + 0.6);
    }

    if (st.atk >= 0 && st.atk <= 1) {
      const e = Math.sin(Math.PI * st.atk);
      rt.y += (A.lunge || 0.06) * H * e;
      rt.sx *= 1 + 0.05 * e; rt.sy *= 1 + 0.05 * e;
      const ar = (A.armRaise || 0) * DEG * e;
      if (T.armL) T.armL.r += ar;
      if (T.armR) T.armR.r -= ar;
      if (T.head) { T.head.sy *= 1 + 0.06 * e; T.head.y += 0.02 * H * e; }
      if (d.type === 'winged') { if (T.armL) T.armL.r -= 0.6 * e; if (T.armR) T.armR.r += 0.6 * e; }
    }
    if (st.hit > 0) {
      rt.y -= 0.035 * H * st.hit;
      rt.r += 0.08 * st.hit * (st.hitSide || 1);
    }
    if (d.type === 'static' && st.recoil > 0) rt.y += (A.recoil || 0.04) * H * st.recoil;
    if (d.type === 'shooter') {
      // st: aim 上半身转角（弧度，0 = 朝正上方），recoil 0~1 后坐，breath 呼吸相位（秒），jitter 抖动像素
      const U = T.upper, L = T.legs, aim = st.aim || 0, rc = st.recoil || 0, br = st.breath || 0;
      if (U) {
        U.r = aim;
        // 后坐：沿枪的反方向（屏幕下方）退一点，肩膀往后仰（枪口上跳）
        const k = (A.recoil || 0.04) * H * rc;
        U.x = -Math.sin(aim) * k * 0.6; U.y = Math.cos(aim) * k;
        U.r += -(A.kick || 4) * DEG * rc * (aim >= 0 ? 1 : -1) * 0.5;
        U.sy = 1 - 0.03 * rc + 0.008 * Math.sin(br * 2.2);   // 呼吸起伏
        U.sx = 1 + 0.01 * rc;
        if (st.jitter) { U.x += (Math.random() - 0.5) * st.jitter; U.y += (Math.random() - 0.5) * st.jitter; }
      }
      if (L) { L.sx = 1 + 0.01 * rc; }
      rt.r = aim * 0.05 + 0.012 * Math.sin(br * 0.9);        // 重心微微左右晃
      rt.y = 0.004 * H * rc;
    }
    return T;
  }

  // ---------------------------------------------------------------- 绘制
  // (x, y) = 脚底中点（贴图底边中点），scale = 屏幕像素 / 贴图像素
  // opt: { flash: 0~1 闪白, freeze: 0~1 冰冻色, char: 0~1 焦黑, alpha }
  function draw(ctx, b, T, x, y, scale, opt) {
    opt = opt || {};
    const rt = T.root, hp = pivotOf(b.def, 'torso', b.W, b.H);
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(scale, scale);
    ctx.translate(-b.W / 2, -b.H);
    ctx.translate(hp[0] + rt.x, hp[1] + rt.y);
    ctx.rotate(rt.r);
    ctx.scale(rt.sx, rt.sy);
    ctx.translate(-hp[0], -hp[1]);
    const a0 = opt.alpha == null ? 1 : opt.alpha;
    for (const n of (T.swap ? b.orderSwap : b.order)) {
      const p = b.parts[n], t = T[n];
      ctx.save();
      ctx.translate(p.pv[0] + t.x, p.pv[1] + t.y);
      ctx.rotate(t.r);
      ctx.scale(t.sx, t.sy);
      ctx.translate(-p.pv[0], -p.pv[1]);
      drawPart(ctx, p, p.ox, p.oy, a0, opt);
      ctx.restore();
    }
    ctx.restore();
  }

  function drawPart(ctx, p, x, y, a0, opt) {
    ctx.globalAlpha = a0;
    ctx.drawImage(p.cv, x, y);
    if (opt.freeze > 0) { ctx.globalAlpha = a0 * opt.freeze; ctx.drawImage(p.ice, x, y); }
    if (opt.char > 0) { ctx.globalAlpha = a0 * opt.char; ctx.drawImage(p.char, x, y); }
    if (opt.flash > 0) { ctx.globalAlpha = a0 * opt.flash; ctx.drawImage(p.white, x, y); }
    ctx.globalAlpha = 1;
  }

  // 贴图里 (u, v) 比例的点，随零件 part 动之后在贴图坐标系（像素）里的位置；画的时候再按 draw() 的锚点换到世界坐标
  function pointOf(b, T, part, u, v) {
    const p = b.parts[part], t = T[part], rt = T.root;
    let x = u * b.W, y = v * b.H;
    if (p && t) {
      const dx = (x - p.pv[0]) * t.sx, dy = (y - p.pv[1]) * t.sy, c = Math.cos(t.r), s = Math.sin(t.r);
      x = p.pv[0] + t.x + dx * c - dy * s; y = p.pv[1] + t.y + dx * s + dy * c;
    }
    const hp = pivotOf(b.def, 'torso', b.W, b.H);
    const dx = (x - hp[0]) * rt.sx, dy = (y - hp[1]) * rt.sy, c = Math.cos(rt.r), s = Math.sin(rt.r);
    return [hp[0] + rt.x + dx * c - dy * s, hp[1] + rt.y + dx * s + dy * c];
  }

  // ---------------------------------------------------------------- 死亡：零件散开
  // kind: shot 中弹倒地 / blast 炸飞 / ice 冻碎 / burn 烧焦化灰
  // 坐标是伪 3D：x、y 在地面上，z 是离地高度（画的时候 y - z）
  function burst(b, kind, seed, T) {
    let s = (seed | 0) || 1;
    const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
    const H = b.H, cx = b.W / 2;
    const P = { shot: [0.25, 0.25, 0.35], blast: [1.6, 1.2, 1.4], ice: [0.9, 0.7, 0.9], burn: [0.08, 0.05, 0.1] }[kind] || [0.4, 0.4, 0.4];
    const out = [];
    for (const n of b.order) {
      const p = b.parts[n];
      const t = T && T[n] ? T[n] : { x: 0, y: 0, r: 0 };
      const mx = p.ox + p.cv.width / 2, my = p.oy + p.cv.height / 2;
      const dx = (mx - cx) / b.W, up = (H - my) / H;
      out.push({
        p, x: (mx - cx) + t.x, y: 0, z: (H - my) - t.y, r: t.r,
        vx: (dx * 2 + (rnd() - 0.5)) * H * P[0],
        vy: (rnd() - 0.3) * H * P[0] * 0.5,
        vz: (0.4 + up * 0.6 + rnd() * 0.4) * H * P[1] * (kind === 'shot' ? 0.6 : 1),
        vr: (rnd() - 0.5) * 12 * P[2],
      });
    }
    return { kind, pieces: out, t: 0 };
  }

  const GRAV = 4.2;   // 以贴图高度为单位的重力（每秒² 多少个 H）
  function stepBurst(st, b, dt) {
    st.t += dt;
    const H = b.H, g = GRAV * H;
    for (const q of st.pieces) {
      if (st.kind === 'burn') { q.z = Math.max(0, q.z - H * 0.5 * dt); continue; }
      q.vz -= g * dt;
      q.x += q.vx * dt; q.y += q.vy * dt; q.z += q.vz * dt; q.r += q.vr * dt;
      if (q.z < q.p.cv.height * 0.15) {   // 落地：反弹、摩擦
        q.z = q.p.cv.height * 0.15;
        if (q.vz < 0) q.vz = -q.vz * 0.3;
        q.vx *= 0.6; q.vy *= 0.6; q.vr *= 0.5;
        if (Math.abs(q.vz) < H * 0.2) q.vz = 0;
      }
    }
  }

  // 画散开的零件；life = 总时长（秒），最后 30% 淡出
  function drawBurst(ctx, st, b, x, y, scale, life) {
    life = life || 1.6;
    const k = st.t / life;
    const fade = k < 0.7 ? 1 : Math.max(0, 1 - (k - 0.7) / 0.3);
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(scale, scale);
    const list = st.pieces.slice().sort((a, b2) => a.y - b2.y);
    for (const q of list) {
      ctx.save();
      ctx.translate(q.x, q.y - q.z);
      ctx.rotate(q.r);
      let sc = 1;
      const opt = {};
      if (st.kind === 'ice') opt.freeze = 0.65;
      if (st.kind === 'burn') { opt.char = Math.min(1, st.t * 2.5); sc = Math.max(0.05, 1 - Math.max(0, st.t - 0.4) * 1.2); }
      ctx.scale(sc, sc);
      drawPart(ctx, q.p, -q.p.cv.width / 2, -q.p.cv.height / 2, fade, opt);
      ctx.restore();
    }
    ctx.restore();
    return k < 1;
  }

  // ---------------------------------------------------------------- 走路帧缓存
  // 走路姿势只跟相位有关：第一次用到时把一圈预渲染成 WALK_N 帧（贴图原分辨率），之后每只怪每帧只画 1 张图
  // 冰冻色、闪白各一套，用到哪帧才做哪帧。攻击动作不走缓存（逐件画）
  const WALK_N = 12;
  function walkCache(b) {
    if (b.walkC) return b.walkC;
    const W = b.W, H = b.H, ox = Math.ceil(W * 0.2), oy = Math.ceil(H * 0.1);
    return (b.walkC = { ox, oy, fw: W + 2 * ox, fh: Math.ceil(H * 1.32), base: [], ice: [], white: [] });
  }
  function walkFrame(b, i, kind) {
    const C = walkCache(b);
    let f = C.base[i];
    if (!f) {
      f = C.base[i] = makeCanvas(C.fw, C.fh);
      draw(f.getContext('2d'), b, pose(b, { walk: i / WALK_N, atk: -1, hit: 0 }), C.ox + b.W / 2, C.oy + b.H, 1, {});
    }
    if (kind === 'ice') return C.ice[i] || (C.ice[i] = tinted(f, '#bfefff', 0.4));
    if (kind === 'white') return C.white[i] || (C.white[i] = tinted(f, '#ffffff', 0.85));
    return f;
  }
  // 和 draw(pose(b, { walk, atk: -1, hit, hitSide })) 画出来一样；opt: { flash, freeze, alpha, hit, hitSide }
  function drawWalk(ctx, b, walk, x, y, scale, opt) {
    opt = opt || {};
    const C = walkCache(b), i = (((Math.round((walk || 0) * WALK_N)) % WALK_N) + WALK_N) % WALK_N;
    const f = walkFrame(b, i), a0 = opt.alpha == null ? 1 : opt.alpha;
    const dx = -(C.ox + b.W / 2) * scale, dy = -(C.oy + b.H) * scale, w = C.fw * scale, h = C.fh * scale;
    let px = x, py = y;
    const hit = opt.hit || 0;
    if (hit > 0) {
      // 受击：整张图往上跳、绕躯干支点侧倾（跟 pose 里 hit 的根变换一样）
      const hp = pivotOf(b.def, 'torso', b.W, b.H);
      ctx.save();
      const pvx = x + (hp[0] - b.W / 2) * scale, pvy = y + (hp[1] - b.H) * scale;
      ctx.translate(pvx, pvy - 0.035 * b.H * hit * scale);
      ctx.rotate(0.08 * hit * (opt.hitSide || 1));
      ctx.translate(-pvx, -pvy);
    }
    ctx.globalAlpha = a0;
    ctx.drawImage(f, px + dx, py + dy, w, h);
    if (opt.freeze > 0) { ctx.globalAlpha = a0 * opt.freeze; ctx.drawImage(walkFrame(b, i, 'ice'), px + dx, py + dy, w, h); }
    if (opt.flash > 0) { ctx.globalAlpha = a0 * opt.flash; ctx.drawImage(walkFrame(b, i, 'white'), px + dx, py + dy, w, h); }
    ctx.globalAlpha = 1;
    if (hit > 0) ctx.restore();
  }

  root.ZD_RIG = { build, pose, draw, drawWalk, walkFrame, WALK_N, burst, stepBurst, drawBurst, regions, pointOf, ORDER, PART_NAMES };
})(window);

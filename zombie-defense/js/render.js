// Canvas 2D 渲染（几何占位画风）
(function (root) {
  'use strict';
  const { SKILLS } = root.ZD_DATA;
  const { W } = root.ZD_ENGINE;
  const TAU = Math.PI * 2;

  // 数字图集：把 0-9 . K M 预先画好，伤害数字用 drawImage 拼，比 fillText 快很多
  function buildAtlas(size, fill, stroke) {
    const chars = '0123456789.KM';
    const c = document.createElement('canvas');
    const x = c.getContext('2d');
    const font = `900 ${size}px "Arial Black", "Helvetica Neue", Arial, sans-serif`;
    x.font = font;
    const pad = Math.ceil(size * 0.12);
    const glyphs = {};
    let cur = 0;
    for (const ch of chars) {
      const w = Math.ceil(x.measureText(ch).width) + pad * 2;
      glyphs[ch] = { sx: cur, w };
      cur += w;
    }
    const h = Math.ceil(size * 1.3) + pad * 2;
    c.width = cur; c.height = h;
    x.font = font; x.textBaseline = 'middle'; x.lineJoin = 'round';
    x.lineWidth = Math.max(3, size * 0.16); x.strokeStyle = stroke; x.fillStyle = fill;
    for (const ch of chars) {
      const g = glyphs[ch];
      x.strokeText(ch, g.sx + pad, h / 2);
      x.fillText(ch, g.sx + pad, h / 2);
    }
    return { canvas: c, glyphs, h, pad };
  }

  function createRenderer(canvas) {
    const ctx = canvas.getContext('2d', { alpha: false });
    const atlases = [
      buildAtlas(26, '#ffffff', '#1a1a1a'),   // 普通
      buildAtlas(38, '#ff4a3d', '#2a0505'),   // 暴击
      buildAtlas(20, '#ffb066', '#2a1405'),   // 燃烧
    ];
    let view = { H: 1280, scale: 1, ox: 0, oy: 0, dpr: 1 };
    let bg = null, bgKey = '';

    function resize() {
      const cw = window.innerWidth, ch = window.innerHeight;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const H = Math.max(1100, Math.min(1650, Math.round(W * ch / cw)));
      const scale = Math.min(cw / W, ch / H);
      canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr);
      canvas.style.width = cw + 'px'; canvas.style.height = ch + 'px';
      view = { H, scale, ox: (cw - W * scale) / 2, oy: (ch - H * scale) / 2, dpr };
      bgKey = '';
      return view;
    }

    function buildBackground(H, terrain, road, water) {
      const c = document.createElement('canvas');
      c.width = W; c.height = H;
      const x = c.getContext('2d');
      const snow = terrain === 'snow', bridge = terrain === 'bridge' || water, highway = terrain === 'highway';
      x.fillStyle = snow ? '#c9cfd3' : '#3a3d37'; x.fillRect(0, 0, W, H);
      // 路面：中间沥青，两侧草地 / 雪地 / 河水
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
      // 随机斑块，固定种子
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
      if (terrain === 'chemical') {
        // 化工园区：路面绿色污渍，两边黄黑警示带
        for (let i = 0; i < 22; i++) {
          x.fillStyle = 'rgba(120,200,60,0.16)';
          x.beginPath(); x.ellipse(110 + rnd() * (W - 220), rnd() * H, 20 + rnd() * 40, 10 + rnd() * 18, rnd() * 3, 0, TAU); x.fill();
        }
        for (let y = 0; y < H; y += 36) { x.fillStyle = (y / 36) % 2 ? '#d8b03a' : '#26231c'; x.fillRect(84, y, 10, 36); x.fillRect(W - 94, y, 10, 36); }
      } else if (terrain === 'ruins') {
        // 废墟：两边碎楼块，路面裂缝
        for (let i = 0; i < 46; i++) {
          const left = rnd() < 0.5, w = 14 + rnd() * 34, h = 10 + rnd() * 26;
          x.fillStyle = rnd() < 0.5 ? '#5d5a55' : '#4a4743';
          x.fillRect(left ? rnd() * 100 - 10 : W - 90 + rnd() * 100 - w, rnd() * H, w, h);
        }
        x.strokeStyle = 'rgba(15,15,15,0.55)'; x.lineWidth = 3;
        for (let i = 0; i < 9; i++) {
          let cx = 110 + rnd() * (W - 220), cy = rnd() * H;
          x.beginPath(); x.moveTo(cx, cy);
          for (let k = 0; k < 5; k++) { cx += (rnd() - 0.5) * 70; cy += 15 + rnd() * 30; x.lineTo(cx, cy); }
          x.stroke();
        }
      }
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

    function drawNum(n, alpha) {
      const A = atlases[n.style];
      const s = n.s;
      let tw = 0;
      for (let i = 0; i < s.length; i++) tw += A.glyphs[s[i]].w - A.pad * 2;
      let x = n.x - tw / 2 - A.pad;
      const y = n.y - A.h / 2;
      ctx.globalAlpha = alpha;
      for (let i = 0; i < s.length; i++) {
        const g = A.glyphs[s[i]];
        ctx.drawImage(A.canvas, g.sx, 0, g.w, A.h, x, y, g.w, A.h);
        x += g.w - A.pad * 2;
      }
    }

    function draw(g, info) {
      const v = view;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.fillStyle = '#111'; ctx.fillRect(0, 0, canvas.width, canvas.height);
      const sx = g.shake ? (Math.random() - 0.5) * g.shake : 0;
      const sy = g.shake ? (Math.random() - 0.5) * g.shake : 0;
      ctx.setTransform(v.scale * v.dpr, 0, 0, v.scale * v.dpr, (v.ox + sx) * v.dpr, (v.oy + sy) * v.dpr);
      ctx.save();
      ctx.beginPath(); ctx.rect(0, 0, W, v.H); ctx.clip();
      const key = v.H + g.terrain;
      if (key !== bgKey) { bg = buildBackground(v.H, g.terrain, g.T.road, !!(root.ZD_DATA.TERRAIN[g.terrain] || {}).water); bgKey = key; }
      ctx.drawImage(bg, 0, 0);
      const F = g.fx;
      // 地雷
      for (const m of g.mines) {
        ctx.fillStyle = '#3a3a3a'; ctx.beginPath(); ctx.arc(m.x, m.y, 12, 0, TAU); ctx.fill();
        ctx.fillStyle = (g.time * 3 | 0) % 2 ? '#ff3b2f' : '#7a1d18'; ctx.beginPath(); ctx.arc(m.x, m.y, 5, 0, TAU); ctx.fill();
      }

      // 燃烧区
      for (const f of F.fires) {
        const a = Math.min(1, f.t / 0.5) * 0.35;
        ctx.globalAlpha = a; ctx.fillStyle = '#ff6a2a';
        ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, TAU); ctx.fill();
        ctx.globalAlpha = a * 0.8; ctx.fillStyle = '#ffd04a';
        ctx.beginPath(); ctx.arc(f.x, f.y, f.r * (0.45 + 0.1 * Math.sin(f.t * 12)), 0, TAU); ctx.fill();
      }
      ctx.globalAlpha = 1;
      // 冰爆
      for (const o of F.ices) {
        const p = o.t / o.T;
        ctx.globalAlpha = 0.45 * (1 - p); ctx.fillStyle = '#9fe6ff';
        ctx.beginPath(); ctx.arc(o.x, o.y, o.r * (0.6 + 0.4 * p), 0, TAU); ctx.fill();
        ctx.globalAlpha = 0.9 * (1 - p); ctx.strokeStyle = '#e8fbff'; ctx.lineWidth = 3; ctx.stroke();
      }
      ctx.globalAlpha = 1;

      // 化工厂油桶
      for (const br of g.barrels) {
        if (br.done) continue;
        ctx.fillStyle = '#b8321f'; ctx.fillRect(br.x - 15, br.y - 19, 30, 38);
        ctx.fillStyle = '#f0c23a'; ctx.fillRect(br.x - 15, br.y - 6, 30, 7);
        ctx.strokeStyle = '#3a0f08'; ctx.lineWidth = 3; ctx.strokeRect(br.x - 15, br.y - 19, 30, 38);
      }

      drawEnemies(g);
      drawFieldVehicle(g);

      // 子弹
      ctx.lineCap = 'round';
      ctx.strokeStyle = '#ffe58a'; ctx.lineWidth = 5; ctx.beginPath();
      for (const b of g.bullets) if (b.primary && !b.big) { ctx.moveTo(b.x, b.y); ctx.lineTo(b.x - b.vx * 0.012, b.y - b.vy * 0.012); }
      ctx.stroke();
      ctx.strokeStyle = '#fff6c8'; ctx.lineWidth = 9; ctx.beginPath();
      for (const b of g.bullets) if (b.primary && b.big) { ctx.moveTo(b.x, b.y); ctx.lineTo(b.x - b.vx * 0.02, b.y - b.vy * 0.02); }
      ctx.stroke();
      // 喷火器火焰
      if (g.flameT > 0 && g.weapon.kind === 'flame') {
        const ox = g.heroX, oy = g.heroY - 30, Rr = g.weapon.range, half = g.weapon.cone / 2, a = g.flameAng;
        const gr = ctx.createRadialGradient(ox, oy, 10, ox, oy, Rr);
        gr.addColorStop(0, 'rgba(255,240,170,0.85)'); gr.addColorStop(0.35, 'rgba(255,150,40,0.6)'); gr.addColorStop(1, 'rgba(200,40,10,0)');
        ctx.fillStyle = gr; ctx.beginPath(); ctx.moveTo(ox, oy);
        const j = 0.04 * Math.sin(g.time * 40);
        ctx.arc(ox, oy, Rr, a - half + j, a + half - j); ctx.closePath(); ctx.fill();
      }
      ctx.strokeStyle = '#ff9d3c'; ctx.lineWidth = 4; ctx.beginPath();
      for (const b of g.bullets) if (!b.primary) { ctx.moveTo(b.x, b.y); ctx.lineTo(b.x - b.vx * 0.012, b.y - b.vy * 0.012); }
      ctx.stroke();

      // 温压弹弹体
      for (const s of F.shells) {
        if (s.t < 0) continue;
        const p = Math.min(1, s.t / s.T), tank = s.kind === 'tank';
        const x = s.sx + (s.tx - s.sx) * p, y = s.sy + (s.ty - s.sy) * p - (tank ? 0 : Math.sin(p * Math.PI) * 120);
        ctx.fillStyle = tank ? '#e8e2c8' : '#ffcf7a';
        ctx.beginPath(); ctx.arc(x, y, tank ? 9 : 11, 0, TAU); ctx.fill();
      }
      // 轰炸预警点
      ctx.fillStyle = 'rgba(255,80,40,0.35)';
      for (const b of F.bombs) { ctx.beginPath(); ctx.arc(b.x, b.y, 10, 0, TAU); ctx.fill(); }
      // 爆炸
      for (const o of F.booms) {
        const p = o.t / o.T;
        ctx.globalAlpha = 0.7 * (1 - p); ctx.fillStyle = o.c;
        ctx.beginPath(); ctx.arc(o.x, o.y, o.r * (0.5 + 0.5 * p), 0, TAU); ctx.fill();
        ctx.globalAlpha = 0.9 * (1 - p); ctx.fillStyle = '#fff6d0';
        ctx.beginPath(); ctx.arc(o.x, o.y, o.r * 0.35 * (1 - p), 0, TAU); ctx.fill();
      }
      ctx.globalAlpha = 1;
      // 电矛
      for (const o of F.lances) {
        const a = 1 - o.t / o.T;
        ctx.globalAlpha = a;
        if (o.rail) {
          ctx.strokeStyle = '#38e6ff'; ctx.lineWidth = 30 * (0.6 + 0.4 * a); polyline(o.pts); ctx.stroke();
          ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 9; polyline(o.pts); ctx.stroke();
          continue;
        }
        ctx.strokeStyle = '#4aa8ff'; ctx.lineWidth = 14;
        polyline(o.pts); ctx.stroke();
        ctx.strokeStyle = '#e6f4ff'; ctx.lineWidth = 4;
        polyline(o.pts); ctx.stroke();
      }
      // 激光
      ctx.lineWidth = 3;
      for (const o of F.lasers) {
        ctx.globalAlpha = 1 - o.t / o.T; ctx.strokeStyle = o.c || '#c8ff7a';
        ctx.beginPath(); ctx.moveTo(o.x1, o.y1); ctx.lineTo(o.x2, o.y2); ctx.stroke();
      }
      ctx.globalAlpha = 1;
      // 飞机
      ctx.fillStyle = '#d6dbe0';
      for (const p of F.planes) {
        const x = p.dir > 0 ? -80 + (W + 160) * (p.t / p.T) : W + 80 - (W + 160) * (p.t / p.T);
        ctx.save(); ctx.translate(x, p.y - 30); ctx.scale(p.dir, 1);
        ctx.beginPath(); ctx.moveTo(50, 0); ctx.lineTo(-40, -14); ctx.lineTo(-30, 0); ctx.lineTo(-40, 14); ctx.closePath(); ctx.fill();
        ctx.fillRect(-10, -40, 18, 80);
        ctx.restore();
      }

      drawWeather(g);
      drawWall(g);
      drawHeli(g);

      // 伤害数字
      for (const n of g.nums) if (n.t > 0) drawNum(n, Math.min(1, n.t / n.T * 1.6));
      ctx.globalAlpha = 1;

      ctx.restore();
      if (info !== null) drawHud(g, info);
    }

    function drawWeather(g) {
      const t = g.terrain;
      if (t === 'fog') {
        const gr = ctx.createLinearGradient(0, 0, 0, g.targetY + 80);
        gr.addColorStop(0, 'rgba(200,205,210,0.85)'); gr.addColorStop(1, 'rgba(200,205,210,0)');
        ctx.fillStyle = gr; ctx.fillRect(0, 0, W, g.targetY + 80);
      } else if (t === 'night') {
        const gr = ctx.createLinearGradient(0, 0, 0, g.wallY);
        gr.addColorStop(0, 'rgba(4,8,24,0.78)'); gr.addColorStop(Math.max(0, Math.min(1, g.targetY / g.wallY)), 'rgba(4,8,24,0.55)'); gr.addColorStop(1, 'rgba(4,8,24,0.15)');
        ctx.fillStyle = gr; ctx.fillRect(0, 0, W, g.wallY);
      } else if (t === 'rain') {
        ctx.fillStyle = 'rgba(20,30,45,0.25)'; ctx.fillRect(0, 0, W, g.wallY);
        ctx.strokeStyle = 'rgba(170,190,220,0.45)'; ctx.lineWidth = 2; ctx.beginPath();
        for (let i = 0; i < 70; i++) {
          const x = (i * 97 + g.time * 120) % W, y = (i * 173 + g.time * 900) % g.wallY;
          ctx.moveTo(x, y); ctx.lineTo(x - 6, y + 26);
        }
        ctx.stroke();
      } else if (t === 'snow') {
        ctx.fillStyle = 'rgba(255,255,255,0.8)';
        for (let i = 0; i < 60; i++) {
          const x = (i * 131 + Math.sin(g.time + i) * 20) % W, y = (i * 211 + g.time * 60) % g.wallY;
          ctx.fillRect(x, y, 4, 4);
        }
      }
    }

    // 装甲车冲锋（场地里）
    function drawFieldVehicle(g) {
      const V = g.vehicle;
      if (!V || V.id !== 'apc' || !V.run) return;
      const x = V.run.x, y = V.run.y;
      ctx.fillStyle = '#5d6b4a'; ctx.fillRect(x - 26, y - 34, 52, 68);
      ctx.fillStyle = '#7b8a62'; ctx.fillRect(x - 18, y - 22, 36, 30);
      ctx.fillStyle = '#2a2f24'; ctx.fillRect(x - 30, y - 30, 6, 60); ctx.fillRect(x + 24, y - 30, 6, 60);
      ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 3; ctx.beginPath();
      for (const dx of [-16, 0, 16]) { ctx.moveTo(x + dx, y + 40); ctx.lineTo(x + dx, y + 80); }
      ctx.stroke();
    }
    function drawHeliAt(x, y, t, s) {
      ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.beginPath(); ctx.ellipse(x + 30 * s, y + 50 * s, 30 * s, 12 * s, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = '#4e5a48'; ctx.beginPath(); ctx.ellipse(x, y, 16 * s, 30 * s, 0, 0, TAU); ctx.fill();
      ctx.fillRect(x - 4 * s, y + 20 * s, 8 * s, 34 * s);
      ctx.strokeStyle = 'rgba(220,220,220,0.7)'; ctx.lineWidth = 4 * s;
      const a = t * 30;
      ctx.beginPath(); ctx.moveTo(x - Math.cos(a) * 46 * s, y - Math.sin(a) * 46 * s); ctx.lineTo(x + Math.cos(a) * 46 * s, y + Math.sin(a) * 46 * s);
      ctx.moveTo(x - Math.cos(a + 1.57) * 46 * s, y - Math.sin(a + 1.57) * 46 * s); ctx.lineTo(x + Math.cos(a + 1.57) * 46 * s, y + Math.sin(a + 1.57) * 46 * s); ctx.stroke();
    }
    function drawHeli(g) {
      const V = g.vehicle;
      if (V && V.id === 'heli' && V.active > 0) drawHeliAt(V.x, V.y, g.time, 1);
    }
    // 墙后停着的载具
    function drawParked(g) {
      const V = g.vehicle;
      if (!V) return;
      const p = g.vehiclePos();
      if (V.id === 'tank') {
        ctx.fillStyle = '#2a2f24'; ctx.fillRect(p.x - 34, p.y - 26, 68, 52);
        ctx.fillStyle = '#5d6b4a'; ctx.fillRect(p.x - 28, p.y - 22, 56, 44);
        ctx.fillStyle = '#7b8a62'; ctx.beginPath(); ctx.arc(p.x, p.y, 16, 0, TAU); ctx.fill();
        ctx.strokeStyle = '#7b8a62'; ctx.lineWidth = 9; ctx.lineCap = 'butt';
        ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + Math.cos(V.aim) * 46, p.y + Math.sin(V.aim) * 46); ctx.stroke();
      } else if (V.id === 'apc' && !V.run) {
        ctx.fillStyle = '#5d6b4a'; ctx.fillRect(p.x - 22, p.y - 30, 44, 60);
        ctx.fillStyle = '#7b8a62'; ctx.fillRect(p.x - 15, p.y - 20, 30, 26);
      } else if (V.id === 'heli' && !(V.active > 0)) {
        drawHeliAt(p.x, p.y, 0, 0.75);
      }
      // 冷却环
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

    function drawEnemies(g) {
      // 按状态+类型分批画，减少状态切换
      const groups = new Map();
      for (const e of g.enemies) {
        if (!e.alive) continue;
        let col = e.def.color;
        if (e.frozenT > 0) col = '#a9e9ff';
        else if (e.stunT > 0) col = '#c7d4ff';
        const key = e.type + col;
        let arr = groups.get(key);
        if (!arr) { arr = [col, e.type]; groups.set(key, arr); }
        arr.push(e);
      }
      // 飞行尸的地面影子
      ctx.fillStyle = 'rgba(0,0,0,0.28)'; ctx.beginPath();
      for (const e of g.enemies) if (e.alive && e.fly) { ctx.moveTo(e.x + 14 + e.r, e.y + 34); ctx.ellipse(e.x + 14, e.y + 34, e.r, e.r * 0.45, 0, 0, TAU); }
      ctx.fill();
      for (const arr of groups.values()) {
        const col = arr[0], type = arr[1];
        ctx.fillStyle = col; ctx.strokeStyle = 'rgba(0,0,0,0.55)'; ctx.lineWidth = 3;
        ctx.beginPath();
        for (let i = 2; i < arr.length; i++) {
          const e = arr[i];
          if (type === 'runner') {
            ctx.moveTo(e.x, e.y + e.r); ctx.lineTo(e.x - e.r, e.y - e.r * 0.8); ctx.lineTo(e.x + e.r, e.y - e.r * 0.8); ctx.closePath();
          } else if (type === 'rammer') {
            // 方头 + 冲刺时的拖尾
            ctx.rect(e.x - e.r, e.y - e.r * 0.8, e.r * 2, e.r * 1.7);
          } else if (type === 'flyer') {
            // 菱形身体 + 两侧翅膀
            const r = e.r, f = Math.sin(e.y * 0.08) * 0.5;
            ctx.moveTo(e.x, e.y - r); ctx.lineTo(e.x + r * 0.6, e.y); ctx.lineTo(e.x, e.y + r); ctx.lineTo(e.x - r * 0.6, e.y); ctx.closePath();
            ctx.moveTo(e.x + r * 0.5, e.y); ctx.lineTo(e.x + r * 2, e.y - r * (0.6 + f)); ctx.lineTo(e.x + r * 1.6, e.y + r * 0.3); ctx.closePath();
            ctx.moveTo(e.x - r * 0.5, e.y); ctx.lineTo(e.x - r * 2, e.y - r * (0.6 + f)); ctx.lineTo(e.x - r * 1.6, e.y + r * 0.3); ctx.closePath();
          } else {
            ctx.moveTo(e.x + e.r, e.y); ctx.arc(e.x, e.y, e.r, 0, TAU);
          }
        }
        ctx.fill(); ctx.stroke();
        if (type === 'rammer') {
          ctx.strokeStyle = 'rgba(255,120,90,0.55)'; ctx.lineWidth = 4; ctx.beginPath();
          for (let i = 2; i < arr.length; i++) {
            const e = arr[i];
            if (!e.charging || e.slowT > 0) continue;
            for (const dx of [-0.6, 0, 0.6]) { ctx.moveTo(e.x + dx * e.r, e.y - e.r); ctx.lineTo(e.x + dx * e.r, e.y - e.r - 40); }
          }
          ctx.stroke();
        }
        if (type === 'drowner') {
          ctx.strokeStyle = 'rgba(140,220,230,0.6)'; ctx.lineWidth = 3; ctx.beginPath();
          for (let i = 2; i < arr.length; i++) { const e = arr[i]; ctx.moveTo(e.x + e.r + 6, e.y + 4); ctx.ellipse(e.x, e.y + 4, e.r + 6, (e.r + 6) * 0.45, 0, 0, TAU); }
          ctx.stroke();
        }
        if (type === 'bloater') {
          ctx.fillStyle = 'rgba(60,70,20,0.55)'; ctx.beginPath();
          for (let i = 2; i < arr.length; i++) { const e = arr[i]; ctx.moveTo(e.x + e.r * 0.45, e.y + e.r * 0.15); ctx.arc(e.x, e.y + e.r * 0.15, e.r * 0.45, 0, TAU); }
          ctx.fill();
        }
        if (type === 'toxic') {
          ctx.fillStyle = 'rgba(200,255,120,0.75)'; ctx.beginPath();
          for (let i = 2; i < arr.length; i++) {
            const e = arr[i];
            for (const [dx, dy, r] of [[-0.4, -0.3, 0.25], [0.35, -0.1, 0.2], [0, 0.4, 0.18]]) { ctx.moveTo(e.x + dx * e.r + r * e.r, e.y + dy * e.r); ctx.arc(e.x + dx * e.r, e.y + dy * e.r, r * e.r, 0, TAU); }
          }
          ctx.fill();
        }
        if (type === 'spitter') {
          ctx.fillStyle = '#5a3f24'; ctx.beginPath();
          for (let i = 2; i < arr.length; i++) { const e = arr[i]; ctx.moveTo(e.x - e.r * 0.35, e.y + e.r * 0.5); ctx.lineTo(e.x + e.r * 0.35, e.y + e.r * 0.5); ctx.lineTo(e.x, e.y + e.r * 1.5); ctx.closePath(); }
          ctx.fill();
        }
        if (type === 'shield') {
          ctx.fillStyle = '#4b535e'; ctx.beginPath();
          for (let i = 2; i < arr.length; i++) { const e = arr[i]; ctx.rect(e.x - e.r * 1.1, e.y + e.r * 0.45, e.r * 2.2, e.r * 0.55); }
          ctx.fill();
        }
      }
      // 精英/BOSS：光圈 + 血条
      for (const e of g.enemies) {
        if (!e.alive || !e.elite) continue;
        ctx.strokeStyle = e.boss ? '#ff3b3b' : '#ffb13b'; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(e.x, e.y, e.r + 6, 0, TAU); ctx.stroke();
        const w = e.r * 2.4, p = Math.max(0, e.hp / e.maxHp);
        ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(e.x - w / 2, e.y - e.r - 20, w, 8);
        ctx.fillStyle = e.boss ? '#ff3b3b' : '#ffb13b'; ctx.fillRect(e.x - w / 2, e.y - e.r - 20, w * p, 8);
      }
      // 燃烧/冻结小标记省略，靠颜色区分
    }

    function drawWall(g) {
      const y = g.wallY, H = view.H;
      // 城墙
      ctx.fillStyle = '#5b6168'; ctx.fillRect(0, y, W, 84);
      ctx.fillStyle = '#6e757d';
      for (let x = 0; x < W; x += 60) ctx.fillRect(x + 3, y + 4, 54, 34);
      ctx.fillStyle = '#4a5056'; ctx.fillRect(0, y + 78, W, 6);
      // 墙后
      ctx.fillStyle = '#2b2f33'; ctx.fillRect(0, y + 84, W, H - y - 84);
      // 技能位
      for (let i = 0; i < g.maxSlots; i++) {
        const x = g.slotX(i);
        ctx.fillStyle = '#2d3238'; ctx.beginPath(); ctx.arc(x, g.padY, 30, 0, TAU); ctx.fill();
        ctx.strokeStyle = '#8b939b'; ctx.lineWidth = 3; ctx.stroke();
      }
      // 墙上炮塔
      for (let i = 0; i < g.B.turrets; i++) {
        const x = g.turretX(i), y = g.wallY + 8;
        ctx.fillStyle = '#3b4148'; ctx.fillRect(x - 14, y - 12, 28, 24);
        ctx.strokeStyle = '#c9cdd2'; ctx.lineWidth = 6;
        const a = g.front ? Math.atan2(g.front.y - y, g.front.x - x) : -Math.PI / 2;
        ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(a) * 26, y + Math.sin(a) * 26); ctx.stroke();
      }
      g.owned.forEach((k) => {
        const x = g.padX(k), sk = SKILLS[k];
        let ready = 1;
        if (g.cd[k] !== undefined) ready = 1 - Math.max(0, Math.min(1, g.cd[k] / g.S[k].cd));
        if (g.evolved(k)) {
          ctx.strokeStyle = '#ffc23a'; ctx.lineWidth = 5;
          ctx.beginPath(); ctx.arc(x, g.padY, 33, 0, TAU); ctx.stroke();
        }
        ctx.fillStyle = sk.color; ctx.globalAlpha = 0.35 + 0.65 * ready;
        ctx.beginPath(); ctx.arc(x, g.padY, 25, 0, TAU); ctx.fill();
        ctx.globalAlpha = 1;
        ctx.fillStyle = '#111'; ctx.font = '900 26px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(k === 'gun' ? g.weapon.short : sk.short, x, g.padY + 1);
        let lv = 0;
        for (const id in g.cardLv) if (id.indexOf(k === 'thermo' ? 'th_' : k + '_') === 0) lv += g.cardLv[id];
        if (lv) {
          ctx.fillStyle = '#ffe17a'; ctx.font = '700 18px sans-serif';
          ctx.fillText('+' + lv, x + 26, g.padY - 22);
        }
      });
      // 英雄
      ctx.fillStyle = '#3d6fb6'; ctx.beginPath(); ctx.arc(g.heroX, g.heroY, 28, 0, TAU); ctx.fill();
      ctx.strokeStyle = '#cfe0ff'; ctx.lineWidth = 3; ctx.stroke();
      const t = g.front;
      const ang = t ? Math.atan2(t.y - g.heroY, t.x - g.heroX) : -Math.PI / 2;
      ctx.strokeStyle = '#d9d9d9'; ctx.lineWidth = 10; ctx.lineCap = 'butt';
      ctx.beginPath(); ctx.moveTo(g.heroX, g.heroY); ctx.lineTo(g.heroX + Math.cos(ang) * 48, g.heroY + Math.sin(ang) * 48); ctx.stroke();
      drawParked(g);
      // 无人机
      if (g.has('drone')) {
        ctx.fillStyle = '#b6f06a';
        for (let i = 0; i < g.S.drone.count; i++) {
          const p = g.dronePos(i);
          ctx.beginPath(); ctx.moveTo(p.x, p.y - 12); ctx.lineTo(p.x + 12, p.y); ctx.lineTo(p.x, p.y + 12); ctx.lineTo(p.x - 12, p.y); ctx.closePath(); ctx.fill();
        }
      }
    }

    function drawHud(g, info) {
      const v = view;
      ctx.setTransform(v.scale * v.dpr, 0, 0, v.scale * v.dpr, v.ox * v.dpr, v.oy * v.dpr);
      const H = v.H;
      // 顶部
      ctx.fillStyle = 'rgba(0,0,0,0.45)'; ctx.fillRect(0, 0, W, 92);
      ctx.textBaseline = 'middle'; ctx.textAlign = 'center';
      ctx.fillStyle = '#fff'; ctx.font = '700 30px sans-serif';
      ctx.fillText(g.stress ? '压测模式' : g.endless ? `深渊 · 第 ${g.wave} 波` : `第 ${g.wave} / ${g.waves} 波`, 250, 30);
      const m = Math.floor(g.time / 60), s = Math.floor(g.time % 60);
      ctx.font = '500 20px sans-serif'; ctx.fillStyle = '#ccc'; ctx.textAlign = 'left';
      ctx.fillText(`${m}:${String(s).padStart(2, '0')}`, 20, 30);
      ctx.textAlign = 'center';
      // 经验条
      const p = Math.min(1, g.xp / g.need());
      ctx.fillStyle = '#222'; ctx.fillRect(20, 62, W - 40, 16);
      ctx.fillStyle = '#4fa3ff'; ctx.fillRect(20, 62, (W - 40) * p, 16);
      ctx.fillStyle = '#fff'; ctx.font = '700 15px sans-serif';
      ctx.fillText(`Lv ${g.level}`, W / 2, 70);
      // 底部：城墙血量
      const hp = g.wallHp / g.wallMax;
      const by = H - 56;
      ctx.fillStyle = '#1b1d20'; ctx.fillRect(60, by, W - 120, 26);
      ctx.fillStyle = hp > 0.5 ? '#45c15a' : hp > 0.25 ? '#e0b23a' : '#e0473a';
      ctx.fillRect(60, by, (W - 120) * hp, 26);
      ctx.strokeStyle = '#000'; ctx.lineWidth = 2; ctx.strokeRect(60, by, W - 120, 26);
      ctx.fillStyle = '#fff'; ctx.font = '700 18px sans-serif';
      ctx.fillText(`城墙 ${Math.ceil(g.wallHp)} / ${g.wallMax}`, W / 2, by + 14);
      ctx.textAlign = 'right'; ctx.fillStyle = '#ffd34a'; ctx.font = '700 20px sans-serif';
      ctx.fillText(`金币 ${Math.floor(g.coins)}`, W - 20, H - 96);
      ctx.textAlign = 'left'; ctx.fillStyle = '#ddd';
      ctx.fillText(`击杀 ${g.kills}`, 20, H - 96);
      if (info && info.fps) {
        ctx.textAlign = 'left'; ctx.fillStyle = '#7cff7c'; ctx.font = '700 18px monospace';
        ctx.fillText(`${info.fps.toFixed(0)} fps  怪 ${g.enemies.length}  弹 ${g.bullets.length}`, 20, 112);
      }
    }

    return { resize, draw, get view() { return view; } };
  }

  root.ZD_RENDER = { createRenderer };
})(window);

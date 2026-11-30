// 答题配图：代码画 SVG（电路、时序、梯形图、机构、受力、仪表），牛皮纸底色由界面的 .qfig 给，这里只画深色线条
// ZD_QFIG.draw(spec) → '<svg …>' 字符串；spec.k 是图的种类，其余字段见各函数。Node 也能跑（tools/quiz_check.js 会把每张图画一遍）
(function (root) {
  const INK = '#2a2414', RED = '#a8321c', BLUE = '#1f4f8a';
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const n = v => +(+v).toFixed(1);
  const L = (x1, y1, x2, y2, o) => `<line x1="${n(x1)}" y1="${n(y1)}" x2="${n(x2)}" y2="${n(y2)}"${o || ''}/>`;
  const T = (x, y, s, a, o) => `<text x="${n(x)}" y="${n(y)}" text-anchor="${a || 'middle'}"${o || ''}>${esc(s)}</text>`;
  const dot = (x, y) => `<circle cx="${n(x)}" cy="${n(y)}" r="2.6" fill="${INK}"/>`;
  const svg = (w, h, body) => `<svg viewBox="0 0 ${w} ${h}" xmlns="http://www.w3.org/2000/svg" stroke="${INK}" stroke-width="2" fill="none" font-size="13" font-family="-apple-system,'PingFang SC','Noto Sans CJK SC',sans-serif" stroke-linecap="round" stroke-linejoin="round"><g>${body}</g></svg>`;
  const textStyle = ' stroke="none" fill="' + INK + '"';
  const t = (x, y, s, a) => T(x, y, s, a, textStyle);
  const tb = (x, y, s, a, c) => T(x, y, s, a, ` stroke="none" fill="${c || INK}" font-weight="700"`);

  // ---------- 元件 ----------
  // 电阻（国标矩形），水平：中心 (x,y)，长 36
  const resH = (x, y, lab, q) => `<rect x="${n(x - 18)}" y="${n(y - 6)}" width="36" height="12"${q ? ' stroke-dasharray="4 3"' : ''}/>` + (lab ? t(x, y - 11, lab) : '');
  const resV = (x, y, lab, q, side) => `<rect x="${n(x - 6)}" y="${n(y - 18)}" width="12" height="36"${q ? ' stroke-dasharray="4 3"' : ''}/>` + (lab ? t(x + (side || 1) * 12, y + 4, lab, side < 0 ? 'end' : 'start') : '');
  // 直流电源，竖着：正极在上，中心 (x,y)
  const batt = (x, y, lab) => L(x - 12, y - 4, x + 12, y - 4) + L(x - 6, y + 4, x + 6, y + 4, ' stroke-width="3.5"') + t(x + 16, y - 8, '+', 'start') + (lab ? t(x - 16, y + 4, lab, 'end') : '');
  const gnd = (x, y) => L(x, y, x, y + 6) + L(x - 10, y + 6, x + 10, y + 6) + L(x - 6, y + 10, x + 6, y + 10) + L(x - 2, y + 14, x + 2, y + 14);
  // 二极管，竖着，阴极朝 dir（1 = 朝下）
  const diodeV = (x, y, dir, color) => {
    const c = color ? ` stroke="${color}"` : '';
    return `<path d="M${n(x - 8)} ${n(y - 6 * dir)} L${n(x + 8)} ${n(y - 6 * dir)} L${n(x)} ${n(y + 6 * dir)} Z"${c}/>` + L(x - 8, y + 6 * dir, x + 8, y + 6 * dir, c);
  };
  const led = (x, y, lab) => diodeV(x, y, 1) + L(x + 10, y - 4, x + 18, y - 12) + L(x + 13, y + 2, x + 21, y - 6) + (lab ? t(x - 14, y + 4, lab, 'end') : '');
  // 按钮（常开），竖着
  const btnV = (x, y, lab) => L(x, y - 14, x, y - 8) + L(x, y + 8, x, y + 14) + L(x - 2, y - 8, x + 9, y + 6) + L(x + 4, y - 1, x + 12, y - 1) + L(x + 12, y - 6, x + 12, y + 4) + (lab ? t(x - 12, y + 4, lab, 'end') : '');

  const F = {};

  // LED 限流：{ vs: '5 V', r: 'R = ?', led: 'LED 2 V' }
  F.led = s => svg(320, 140,
    batt(50, 70, s.vs) + L(50, 66, 50, 26) + L(50, 26, 132, 26) + resH(150, 26, s.r) + L(168, 26, 240, 26) + L(240, 26, 240, 62) + led(240, 70, s.led) + L(240, 76, 240, 114) + L(240, 114, 50, 114) + L(50, 114, 50, 74)
    + (s.i ? t(200, 46, s.i) : ''));

  // 分压：{ vin: '12 V', r1: 'R1 10 kΩ', r2: 'R2 5 kΩ', out: 'Vout = ?' }
  F.divider = s => svg(320, 160,
    batt(50, 80, s.vin) + L(50, 76, 50, 20) + L(50, 20, 170, 20) + L(170, 20, 170, 40) + resV(170, 58, s.r1, false, 1) + L(170, 76, 170, 84) + dot(170, 84)
    + resV(170, 102, s.r2, false, 1) + L(170, 120, 170, 140) + L(170, 140, 50, 140) + L(50, 140, 50, 84)
    + L(170, 84, 220, 84) + `<circle cx="224" cy="84" r="4"/>` + t(234, 88, s.out || 'Vout', 'start'));

  // 两个电阻并联：{ r1: '6 Ω', r2: '3 Ω' }
  F.parallel = s => svg(320, 120,
    L(30, 60, 90, 60) + dot(90, 60) + L(90, 30, 90, 90) + L(90, 30, 142, 30) + resH(160, 30, s.r1) + L(178, 30, 230, 30) + L(90, 90, 142, 90) + resH(160, 90, s.r2) + L(178, 90, 230, 90)
    + L(230, 30, 230, 90) + dot(230, 60) + L(230, 60, 290, 60) + `<circle cx="26" cy="60" r="4"/><circle cx="294" cy="60" r="4"/>` + t(26, 82, 'A') + t(294, 82, 'B'));

  // 按钮接单片机：{ pullup: true/false }
  F.pullup = s => svg(320, 170,
    t(150, 16, 'VCC 3.3 V') + L(130, 22, 170, 22) + L(150, 22, 150, 42) + (s.pullup ? resV(150, 60, '上拉电阻', false, 1) : resV(150, 60, '？', true, 1)) + L(150, 78, 150, 90) + dot(150, 90)
    + L(150, 90, 230, 90) + `<rect x="230" y="66" width="70" height="48"/>` + t(265, 87, '单片机') + t(265, 104, '输入引脚')
    + L(150, 90, 150, 106) + btnV(150, 120, '按钮') + L(150, 134, 150, 146) + gnd(150, 146));

  // 三极管驱动继电器：{ diode: true / false / '?' }
  F.relay = s => {
    const d = s.diode === true ? diodeV(120, 62, -1) + L(120, 50, 120, 36) + L(120, 74, 120, 88) + L(120, 36, 160, 36) + L(120, 88, 160, 88)
      : s.diode === '?' ? `<rect x="104" y="44" width="32" height="36" stroke-dasharray="4 3"/>` + t(120, 67, '？') + L(120, 44, 120, 36) + L(120, 80, 120, 88) + L(120, 36, 160, 36) + L(120, 88, 160, 88) : '';
    return svg(320, 190,
      t(160, 16, '+12 V') + L(140, 22, 180, 22) + L(160, 22, 160, 44) + `<rect x="148" y="44" width="24" height="36"/>` + t(184, 66, '继电器线圈', 'start') + L(160, 80, 160, 112) + d
      + `<circle cx="160" cy="130" r="20"/>` + L(152, 118, 152, 142) + L(152, 124, 166, 112) + L(166, 112, 160, 112) + L(152, 136, 166, 148) + L(160, 150, 160, 160) + L(166, 148, 160, 150)
      + `<path d="M161 143 L166 148 L159 148" fill="${INK}"/>` + L(152, 130, 110, 130) + resH(92, 130, '') + L(74, 130, 40, 130) + t(40, 150, '单片机引脚') + gnd(160, 160) + t(196, 134, 'NPN', 'start'));
  };

  // 梯形图：{ rungs: [{ items: [['no', '启动'], ['nc', '停止'], ['coil', 'KM']], branch: { from: 0, to: 0, items: [['no', 'KM']] } }] }
  F.ladder = s => {
    const W = 320, rh = 64, rungs = s.rungs || [];
    let h = 0, body = '';
    rungs.forEach((r, ri) => {
      const y = 30 + ri * rh, cont = r.items.filter(i => i[0] !== 'coil'), coil = r.items.find(i => i[0] === 'coil');
      const x0 = 20, xe = W - 20, cx = xe - 34, slot = (cx - 30 - x0) / Math.max(1, cont.length);
      const xs = cont.map((_, i) => x0 + slot * (i + 0.5));
      const elem = (it, x, yy, below) => {
        const lab = t(x, below ? yy + 24 : yy - 14, it[1]);
        if (it[0] === 'coil') return `<circle cx="${n(x)}" cy="${n(yy)}" r="11"/>` + lab;
        return L(x - 6, yy - 9, x - 6, yy + 9) + L(x + 6, yy - 9, x + 6, yy + 9) + (it[0] === 'nc' ? L(x - 9, yy + 9, x + 9, yy - 9) : '') + lab;
      };
      let wire = L(x0, y, xs.length ? xs[0] - 6 : cx - 11, y);
      cont.forEach((it, i) => { body += elem(it, xs[i], y); wire += L(xs[i] + 6, y, i + 1 < xs.length ? xs[i + 1] - 6 : cx - 11, y); });
      if (coil) body += elem(coil, cx, y);
      wire += L(cx + 11, y, xe, y);
      body += wire;
      if (r.branch) {
        const bx1 = xs[r.branch.from] - slot * 0.5, bx2 = xs[r.branch.to] + slot * 0.5, by = y + 30;
        body += L(bx1, y, bx1, by) + L(bx2, y, bx2, by) + dot(bx1, y) + dot(bx2, y);
        const bi = r.branch.items, bs = (bx2 - bx1) / bi.length;
        let bw = '';
        bi.forEach((it, i) => { const x = bx1 + bs * (i + 0.5); body += elem(it, x, by, true); bw += L(i ? x - bs + 6 : bx1, by, x - 6, by); if (i === bi.length - 1) bw += L(x + 6, by, bx2, by); });
        body += bw;
      }
      h = y + (r.branch ? 62 : 26);
    });
    return svg(W, h + 6, L(20, 12, 20, h) + L(W - 20, 12, W - 20, h) + body);
  };

  // 时序图：{ sig: [['SCL', '11110000…'], ['SDA', '…']], marks: [{ at: 3, t: 'A' }], cell: 16 }
  // 每个字符是一格：1 高、0 低；marks.at 是第几格的左边（可以带 .5）
  F.timing = s => {
    const sig = s.sig || [], cols = Math.max(...sig.map(x => x[1].length)), lw = 46, cw = s.cell || Math.min(18, (300 - lw) / cols);
    const W = lw + cols * cw + 10, rh = 34, H = 12 + sig.length * rh + (s.marks ? 22 : 4);
    let body = '';
    sig.forEach(([name, v], i) => {
      const yHi = 14 + i * rh, yLo = yHi + 18;
      body += t(4, yLo - 4, name, 'start');
      let d = '', prev = null;
      for (let k = 0; k < v.length; k++) {
        const y = v[k] === '1' ? yHi : yLo, x = lw + k * cw;
        d += prev === null ? `M${n(x)} ${y}` : (prev !== y ? ` L${n(x)} ${prev} L${n(x)} ${y}` : '');
        prev = y;
      }
      d += ` L${n(lw + v.length * cw)} ${prev}`;
      body += `<path d="${d}" stroke="${i % 2 ? BLUE : INK}"/>`;
    });
    for (const m of s.marks || []) {
      const x = lw + m.at * cw;
      body += L(x, 8, x, H - 18, ` stroke="${RED}" stroke-width="1.2" stroke-dasharray="3 3"`) + tb(x, H - 4, m.t, 'middle', RED);
    }
    return svg(Math.ceil(W), H, body);
  };

  // 齿轮啮合：{ z1: 12, z2: 36, n1: '电机', n2: '绞盘' }
  function gearPath(cx, cy, r, z) {
    const zz = Math.max(8, Math.min(z, 40)), ro = r + 5, ri = r - 2;
    let d = '';
    for (let i = 0; i < zz; i++) {
      const a0 = (i / zz) * Math.PI * 2, a1 = a0 + Math.PI / zz * 0.45, a2 = a0 + Math.PI / zz, a3 = a2 + Math.PI / zz * 0.45;
      const P = (a, rr) => `${n(cx + Math.cos(a) * rr)} ${n(cy + Math.sin(a) * rr)}`;
      d += (i ? ' L' : 'M') + P(a0, ri) + ' L' + P(a1, ro) + ' L' + P(a2 - Math.PI / zz * 0.2, ro) + ' L' + P(a3 - Math.PI / zz * 0.25, ri);
    }
    return `<path d="${d} Z"/><circle cx="${n(cx)}" cy="${n(cy)}" r="4" fill="${INK}"/>`;
  }
  F.gear = s => {
    const k = Math.min(3.2, Math.max(0.35, s.z2 / s.z1)), R = 64, r1 = Math.max(16, Math.min(R, R / Math.sqrt(k) * 0.75)), r2 = r1 * k > 70 ? 70 : r1 * k;
    const cx1 = 30 + r1 + 10, cx2 = cx1 + r1 + r2 + 4, cy = 80;
    return svg(Math.max(320, cx2 + r2 + 20), 186, gearPath(cx1, cy, r1, s.z1) + gearPath(cx2, cy, r2, s.z2)
      + t(cx1, cy + r1 + 24, `${s.n1 || '主动'} ${s.z1} 齿`) + t(cx2, cy + r2 + 22, `${s.n2 || '从动'} ${s.z2} 齿`));
  };

  // 皮带传动：{ d1: '100 mm', d2: '200 mm', ratio: 2 }
  F.belt = s => {
    const r1 = 24, r2 = Math.min(52, r1 * (s.ratio || 2)), c1 = 70, c2 = 220, cy = 75;
    return svg(320, 150, `<circle cx="${c1}" cy="${cy}" r="${r1}"/><circle cx="${c2}" cy="${cy}" r="${n(r2)}"/>` + dot(c1, cy) + dot(c2, cy)
      + L(c1, cy - r1, c2, cy - r2, ' stroke-width="3"') + L(c1, cy + r1, c2, cy + r2, ' stroke-width="3"')
      + t(c1, cy + r2 + 26, `主动轮 ${s.d1}`) + t(c2, cy + r2 + 26 > 146 ? 146 : cy + r2 + 26, `从动轮 ${s.d2}`));
  };

  // 杠杆：{ a: '0.4 m', b: '1.6 m', load: '石板', force: '?' }  a = 支点到重物，b = 支点到手
  F.lever = s => {
    const fx = 110, y = 70;
    return svg(320, 130, L(20, y, 300, y, ' stroke-width="5"') + `<path d="M${fx} ${y + 3} L${fx - 14} ${y + 30} L${fx + 14} ${y + 30} Z"/>` + L(fx - 24, y + 30, fx + 24, y + 30)
      + `<rect x="22" y="${y - 30}" width="40" height="27"/>` + t(42, y - 36, s.load || '重物') + `<path d="M296 ${y - 44} L296 ${y - 6} M290 ${y - 14} L296 ${y - 4} L302 ${y - 14}" stroke="${RED}"/>` + tb(296, y - 50, s.force || '力', 'middle', RED)
      + L(42, y + 14, fx, y + 14, ' stroke-width="1"') + t(76, y + 28, s.a) + L(fx, y + 14 + 26, 296, y + 14 + 26, ' stroke-width="1"') + t(203, y + 56, s.b));
  };

  // 双绳吊装：{ angle: 120 }  两根绳之间的夹角
  F.sling = s => {
    const a = (s.angle || 90) / 2 * Math.PI / 180, hx = 160, hy = 22, len = 80, bx = 36;
    const dx = Math.sin(a) * len, dy = Math.cos(a) * len;
    return svg(320, 150, L(hx, 8, hx, hy) + `<circle cx="${hx}" cy="${hy + 2}" r="4"/>` + L(hx, hy + 4, hx - dx, hy + 4 + dy) + L(hx, hy + 4, hx + dx, hy + 4 + dy)
      + `<rect x="${n(hx - dx - 8)}" y="${n(hy + 4 + dy)}" width="${n(dx * 2 + 16)}" height="30"/>` + t(hx, hy + dy + 24, s.load || '发电机')
      + `<path d="M${n(hx - 18 * Math.sin(a))} ${n(hy + 4 + 18 * Math.cos(a))} A18 18 0 0 0 ${n(hx + 18 * Math.sin(a))} ${n(hy + 4 + 18 * Math.cos(a))}" stroke="${RED}" stroke-width="1.5"/>`
      + tb(hx, hy + 44 > hy + dy ? hy + 40 : hy + 44, (s.angle || 90) + '°', 'middle', RED) + (bx ? '' : ''));
  };

  // 平抛：{ h: '20 m', fast: '快', slow: '慢' }
  F.proj = s => {
    const top = 30, ground = 130, x0 = 50;
    const path = v => { let d = `M${x0} ${top}`; for (let i = 1; i <= 12; i++) { const k = i / 12; d += ` L${n(x0 + v * k)} ${n(top + (ground - top) * k * k)}`; } return d; };
    return svg(320, 150, `<rect x="10" y="${top}" width="${x0 - 10}" height="${ground - top}" stroke-dasharray="2 3"/>` + L(10, ground, 310, ground, ' stroke-width="2.5"')
      + `<path d="${path(110)}" stroke="${BLUE}" stroke-dasharray="5 4"/><path d="${path(240)}" stroke="${RED}" stroke-dasharray="5 4"/>`
      + t(x0 + 110, ground + 16, s.slow || '慢') + t(x0 + 240, ground + 16, s.fast || '快') + t(30, top - 8, s.h || '高度'));
  };

  // 指针式仪表：{ min: 0, max: 1, val: 0.35, unit: 'MPa', step: 0.2 }
  F.gauge = s => {
    const cx = 160, cy = 92, R = 70, a0 = Math.PI * 0.75, span = Math.PI * 1.5, mn = s.min || 0, mx = s.max, st = s.step || (mx - mn) / 5;
    const ang = v => a0 + (v - mn) / (mx - mn) * span;
    let body = `<circle cx="${cx}" cy="${cy}" r="${R + 8}"/>`;
    const nMaj = Math.round((mx - mn) / st);
    for (let i = 0; i <= nMaj * 5; i++) {
      const v = mn + st * i / 5, a = ang(v), maj = i % 5 === 0, r1 = R - (maj ? 12 : 6);
      body += L(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1, cx + Math.cos(a) * R, cy + Math.sin(a) * R, maj ? '' : ' stroke-width="1"');
      if (maj) body += t(cx + Math.cos(a) * (R - 26), cy + Math.sin(a) * (R - 26) + 4, String(+v.toFixed(3)));
    }
    const av = ang(s.val);
    body += L(cx, cy, cx + Math.cos(av) * (R - 6), cy + Math.sin(av) * (R - 6), ` stroke="${RED}" stroke-width="3"`) + `<circle cx="${cx}" cy="${cy}" r="5" fill="${INK}"/>` + t(cx, cy + 40, s.unit || '');
    return svg(320, 184, body);
  };

  function draw(spec) {
    if (!spec || !F[spec.k]) return '';
    return F[spec.k](spec);
  }

  const FIG = { draw, KINDS: Object.keys(F) };
  if (typeof module !== 'undefined' && module.exports) module.exports = FIG;
  root.ZD_QFIG = FIG;
})(typeof window !== 'undefined' ? window : globalThis);

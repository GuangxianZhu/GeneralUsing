// 答题工单题库 · 参数化模板：每次换一组数字，同一个种子出同一道题
// gen(rand) → { scene, q, opts, why }，opts 第一个是正确答案。干扰项来自常见算错的方式，重复的往后顺延
(function (root) {
  const B = root.ZD_QBANK = root.ZD_QBANK || { items: [], gens: [] };
  const pick = (a, r) => a[Math.floor(r() * a.length)];
  const num = v => String(+(+v).toFixed(2));
  // 正确答案 + 候选干扰项（按优先级），取前 3 个和正确答案、彼此都不同的
  function opts(right, cands, unit) {
    const out = [num(right) + unit];
    for (const c of cands) {
      if (!(c > 0) || !isFinite(c)) continue;
      const s = num(c) + unit;
      if (out.indexOf(s) < 0) out.push(s);
      if (out.length === 4) break;
    }
    return out;
  }
  B.gens.push(
    { id: 'g_flow', sub: 'P', top: 'calc', lv: 2, who: '研究员',
      gen(r) {
        const q = pick([20, 30, 40, 60], r), t = pick([15, 20, 30, 40, 45, 60], r), v = q * t / 1000;
        return { scene: `水泵流量每分钟 ${q} 升，要把 ${num(v)} 立方米的水罐灌满。`, q: '大约要多久？',
          opts: opts(t, [t / 10, t * 10, t * 2, t / 2, t + 10], ' 分钟'),
          why: `${num(v)} 立方米 = ${num(v * 1000)} 升，${num(v * 1000)} / ${q} = ${t} 分钟。1 立方米 = 1000 升，先统一成升再算。` };
      } },
    { id: 'g_power', sub: 'P', top: 'pel', lv: 1, who: '研究员',
      gen(r) {
        const i = pick([2.5, 4, 5, 6, 8, 10], r), p = i * 220, dev = pick(['电暖器', '电焊机', '电炉', '抽水泵'], r);
        return { scene: `${dev}铭牌写着 220 V ${num(p)} W。`, q: '工作时电流大约多少？',
          opts: opts(i, [i * 10, i / 10, i * 2, i / 2, i + 1], ' A'),
          why: `电流 = 功率 / 电压 = ${num(p)} / 220 = ${num(i)} A。插座和电线的额定电流不能比它小。` };
      } },
    { id: 'g_led', sub: 'E', top: 'elec', lv: 3, who: '工程师',
      gen(r) {
        const vs = pick([5, 12, 24], r), vf = pick([2, 3], r), ma = pick([10, 20], r), R = (vs - vf) / ma * 1000;
        return { scene: `用 ${vs} V 电源点亮一个 LED，LED 压降约 ${vf} V，想让它工作在 ${ma} mA。`, q: '限流电阻该选多大？',
          opts: opts(R, [vs / ma * 1000, vf / ma * 1000, (vs + vf) / ma * 1000, R * 10, R / 10], ' Ω'),
          why: `电阻上分到的电压 = ${vs} - ${vf} = ${vs - vf} V，R = ${vs - vf} V / ${ma} mA = ${num(R)} Ω。只用 ${vs} V 去除是忘了减掉 LED 自己的压降。`,
          fig: { k: 'led', vs: vs + ' V', r: 'R = ?', led: `LED ${vf} V`, i: ma + ' mA' } };
      } },
    { id: 'g_gear', sub: 'M', top: 'mech', lv: 2, who: '工程师',
      gen(r) {
        const z1 = pick([10, 12, 15, 20], r), k = pick([2, 3, 4], r), z2 = z1 * k, n = pick([1200, 1500, 1800, 3000], r);
        return { scene: `电机转速每分钟 ${n} 转，轴上 ${z1} 齿的小齿轮带动 ${z2} 齿的大齿轮。`, q: '大齿轮每分钟转多少圈？',
          opts: opts(n / k, [n * k, n, n / k / 2, n / (k + 1)], ' 转'),
          why: `传动比 = ${z2} / ${z1} = ${k}。小齿轮带大齿轮是减速：${n} / ${k} = ${num(n / k)} 转，扭矩反过来约乘 ${k}。`,
          fig: { k: 'gear', z1, z2, n1: '电机', n2: '输出' } };
      } },
    { id: 'g_uart', sub: 'E', top: 'mcu', lv: 4, who: '研究员',
      gen(r) {
        const baud = pick([9600, 19200, 38400, 115200], r), ms = pick([50, 100, 200, 500], r), n = baud / 10 * ms / 1000;
        return { scene: `串口 ${baud} 波特，格式 8N1（1 起始位、8 数据位、1 停止位），一次要发 ${n} 字节。`, q: '大约要多长时间？',
          opts: opts(ms, [ms * 0.8, ms / 10, ms * 10, ms * 1.25], ' ms'),
          why: `8N1 每字节在线上占 10 位，每秒能发 ${baud} / 10 = ${baud / 10} 字节。${n} / ${baud / 10} = ${num(ms / 1000)} 秒 = ${ms} ms。只按 8 位算会少 20%。` };
      } },
    { id: 'g_ma', sub: 'E', top: 'dev', lv: 3, who: '工程师',
      gen(r) {
        const R = pick([{ n: '压力', max: 16, u: ' bar' }, { n: '压力', max: 10, u: ' bar' }, { n: '液位', max: 4, u: ' 米' }, { n: '温度', max: 200, u: ' ℃' }, { n: '流量', max: 80, u: ' 升/分' }], r);
        const ma = pick([6, 8, 10, 12, 14, 16, 18], r), v = (ma - 4) / 16 * R.max;
        return { scene: `${R.n}变送器 4~20 mA 对应 0~${R.max}${R.u}，现在读到 ${ma} mA。`, q: `${R.n}是多少？`,
          opts: opts(v, [ma / 20 * R.max, (ma - 4) / 20 * R.max, ma / 16 * R.max, R.max - v], R.u),
          why: `有效量程 20 - 4 = 16 mA。(${ma} - 4) / 16 × ${R.max} = ${num(v)}${R.u}。直接 ${ma} / 20 去乘是忘了减掉 4 mA 零点。` };
      } },
  );

  // ---------- Q2 补充 ----------
  B.gens.push(
    { id: 'g_divider', sub: 'E', top: 'elec', lv: 3, who: '工程师',
      gen(r) {
        const vin = pick([5, 9, 12, 24], r), [r1, r2] = pick([[10, 10], [10, 5], [20, 10], [30, 10], [10, 30], [15, 5]], r), v = vin * r2 / (r1 + r2);
        return { scene: `用两个电阻分压：输入 ${vin} V，R1 = ${r1} kΩ 在上，R2 = ${r2} kΩ 在下。`, q: 'Vout（R2 两端）是多少？',
          opts: opts(v, [vin * r1 / (r1 + r2), vin * r2 / r1, vin / 2, vin * r1 / r2, vin / 3, vin * 2 / 3, vin - 1], ' V'),
          why: `串联电路里电压按电阻大小分配：Vout = ${vin} × ${r2} / (${r1} + ${r2}) = ${num(v)} V。用 R1 去算就得到了 R1 两端的电压。`,
          fig: { k: 'divider', vin: vin + ' V', r1: `R1 ${r1} kΩ`, r2: `R2 ${r2} kΩ`, out: 'Vout = ?' } };
      } },
    { id: 'g_adc', sub: 'E', top: 'mcu', lv: 2, who: '研究员',
      gen(r) {
        const bits = pick([10, 12], r), vref = pick([3.3, 5], r), f = pick([0.25, 0.5, 0.75], r), full = Math.pow(2, bits), x = full * f, v = vref * f;
        return { scene: `${bits} 位 ADC，参考电压 ${vref} V，读到的数值是 ${x}。`, q: '输入电压大约是多少？',
          opts: opts(v, [(vref === 5 ? 3.3 : 5) * f, x / 1000, vref * (1 - f), v * 2, v / 2], ' V'),
          why: `${bits} 位 ADC 满量程是 2^${bits} = ${full}。电压 = 读数 / ${full} × 参考电压 = ${x} / ${full} × ${vref} ≈ ${num(v)} V。` };
      } },
    { id: 'g_timer', sub: 'E', top: 'mcu', lv: 4, who: '研究员',
      gen(r) {
        const [mhz, ps, n] = pick([[16, 64, 250], [16, 64, 2500], [8, 8, 1000], [8, 8, 20000], [16, 256, 625], [16, 256, 6250], [8, 64, 125]], r);
        const tick = ps / mhz, ms = n * tick / 1000;
        return { scene: `定时器时钟 ${mhz} MHz，预分频 ${ps}，计满 ${n} 次产生一次中断。`, q: '中断的周期是多少？',
          opts: opts(ms, [ms / ps, ms * 10, ms / 10, ms * 2], ' ms'),
          why: `计数频率 = ${mhz} MHz / ${ps}，每计一次 ${num(tick)} µs。${n} × ${num(tick)} µs = ${num(ms)} ms。忘了除预分频，会算成 ${num(ms / ps)} ms。` };
      } },
    { id: 'g_wrench', sub: 'M', top: 'mech', lv: 3, who: '工程师',
      gen(r) {
        const f = pick([100, 150, 200, 250], r), l = pick([0.2, 0.3, 0.4, 0.5], r), t = f * l;
        return { scene: `扳手长 ${l} 米，在末端垂直于扳手用 ${f} 牛的力去拧螺栓。`, q: '施加的扭矩是多少？',
          opts: opts(t, [f / l, t * 10, t / 2, t * 2], ' N·m'),
          why: `扭矩 = 力 × 力臂 = ${f} × ${l} = ${num(t)} N·m。同样的力，扳手越长扭矩越大；斜着用力时只有垂直分量算数。` };
      } },
    { id: 'g_fall', sub: 'P', top: 'mot', lv: 4, who: '军械师',
      gen(r) {
        const h = pick([5, 20, 45, 80], r), v = Math.sqrt(2 * 10 * h);
        return { scene: `一个零件从 ${h} 米高处掉下来，不计空气阻力，g 取 10 m/s²。`, q: '落地时的速度大约是？',
          opts: opts(v, [v * 2, v / 2, Math.round(Math.sqrt(10 * h) * 10) / 10, h], ' m/s'),
          why: `势能全部变成动能：mgh = ½mv²，v = √(2gh) = √(2 × 10 × ${h}) = ${num(v)} m/s。高度变 4 倍，速度只变 2 倍。` };
      } },
    { id: 'g_par', sub: 'P', top: 'pel', lv: 2, who: '研究员',
      gen(r) {
        const [r1, r2] = pick([[6, 3], [12, 6], [10, 10], [20, 5], [30, 15], [12, 4], [8, 8]], r), R = r1 * r2 / (r1 + r2);
        return { scene: `${r1} Ω 和 ${r2} Ω 两个电阻并联。`, q: 'A、B 之间的总电阻是多少？',
          opts: opts(R, [r1 + r2, (r1 + r2) / 2, r1 * r2, Math.abs(r1 - r2), r2], ' Ω'),
          why: `并联：R = R1 × R2 / (R1 + R2) = ${r1} × ${r2} / ${r1 + r2} = ${num(R)} Ω。并联总电阻比最小的那个还小；串联才是相加（${r1 + r2} Ω）。`,
          fig: { k: 'parallel', r1: r1 + ' Ω', r2: r2 + ' Ω' } };
      } },
  );
})(typeof window !== 'undefined' ? window : globalThis);

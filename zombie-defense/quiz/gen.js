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
          why: `电阻上分到的电压 = ${vs} - ${vf} = ${vs - vf} V，R = ${vs - vf} V / ${ma} mA = ${num(R)} Ω。只用 ${vs} V 去除是忘了减掉 LED 自己的压降。` };
      } },
    { id: 'g_gear', sub: 'M', top: 'mech', lv: 2, who: '工程师',
      gen(r) {
        const z1 = pick([10, 12, 15, 20], r), k = pick([2, 3, 4], r), z2 = z1 * k, n = pick([1200, 1500, 1800, 3000], r);
        return { scene: `电机转速每分钟 ${n} 转，轴上 ${z1} 齿的小齿轮带动 ${z2} 齿的大齿轮。`, q: '大齿轮每分钟转多少圈？',
          opts: opts(n / k, [n * k, n, n / k / 2, n / (k + 1)], ' 转'),
          why: `传动比 = ${z2} / ${z1} = ${k}。小齿轮带大齿轮是减速：${n} / ${k} = ${num(n / k)} 转，扭矩反过来约乘 ${k}。` };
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
})(typeof window !== 'undefined' ? window : globalThis);

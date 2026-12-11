# -*- coding: utf-8 -*-
"""教程用的虚构设备：两路温水供给单元。位号、名称全部是编的。"""

LINES = ["A", "B"]

# 拿到手的原始 IO 表：No, 位号, 名称, 信号, 型式, 通道
def _line(s, sol0, do0, di0):
    n = "第1路" if s == "A" else "第2路"
    return [
        [f"V1{s}", f"{n} 给水阀", "DO", "气动阀", f"SOL-{sol0}"],
        [f"V2{s}", f"{n} 排液阀", "DO", "气动阀", f"SOL-{sol0 + 1}"],
        [f"V3{s}", f"{n} 回水阀", "DO", "气动阀", f"SOL-{sol0 + 2}"],
        [f"V4{s}", f"{n} 供出阀", "DO", "气动阀", f"SOL-{sol0 + 2}"],
        [f"V5{s}", f"{n} 管路排放阀", "DO", "气动阀", f"SOL-{sol0 + 3}"],
        [f"P1{s}", f"{n} 循环泵 运转", "DO", "磁力泵", f"DO-{do0:02d}"],
        [f"H1{s}", f"{n} 加热许可", "DO", "在线加热器", f"DO-{do0 + 1:02d}"],
        [f"L1{s}", f"{n} 槽 上限", "DI", "液位开关", f"DI-{di0:02d}"],
        [f"L2{s}", f"{n} 槽 定量", "DI", "液位开关", f"DI-{di0 + 1:02d}"],
        [f"L3{s}", f"{n} 槽 下限", "DI", "液位开关", f"DI-{di0 + 2:02d}"],
        [f"F1{s}", f"{n} 循环流量开关", "DI", "流量开关", f"DI-{di0 + 3:02d}"],
        [f"K1{s}", f"{n} 加热器过温开关", "DI", "温度开关", f"DI-{di0 + 4:02d}"],
        [f"T1{s}", f"{n} 槽温度", "AI", "测温电阻", f"AI-{1 if s == 'A' else 2:02d}"],
    ]

COMMON = [
    ["P9", "排水泵 运转", "DO", "气动泵", "SOL-9"],
    ["L91", "排水罐 上限", "DI", "液位开关", "DI-11"],
    ["L92", "排水罐 下限", "DI", "液位开关", "DI-12"],
    ["PW", "给水压力开关", "DI", "压力开关", "DI-13"],
    ["PA", "气源压力开关", "DI", "压力开关", "DI-14"],
    ["EMO", "急停按钮", "DI", "按钮开关", "DI-15"],
    ["LK9", "接液盘漏液传感器", "DI", "漏液传感器", "DI-16"],
]

def clean_io():
    """图纸和 IO 表完全一致时应有的 33 行。"""
    return _line("A", 1, 1, 1) + _line("B", 5, 3, 6) + [r[:] for r in COMMON]

def raw_io():
    """发给读者的原始 IO 表：埋了 3 处和图纸对不上的地方，外加 1 个错字。"""
    rows = clean_io()
    rows = [r for r in rows if r[0] != "V5B"]            # ① 少一行：图上有 V5B
    for r in rows:
        if r[0] == "F1B":
            r[0] = "F1A"                                   # ② 位号重复
        if r[0] == "L3B":
            r[1] = "第2路 槽 下线"                          # 错字
    return rows                                            # ③ LK9 在表里有、图上没有

NO_VALVES = {"V3A", "V3B"}                                 # 常开阀（图上空心）

REQUIREMENTS = [
    "本单元有两路（第1路、第2路），各自独立向用水点供给温水。排水罐、排水泵、给水、气源两路共用。",
    "上位发出「准备」指令后，向槽内给水到定量，循环加热到设定温度，然后通知上位「准备完成」。",
    "准备完成后保持温度，等待下一个指令。",
    "上位发出「供出」指令后开始向用水点供出。供出中适当补水。上位发出「停止供出」后停止。",
    "上位可以在任何时候发出「中止」指令。",
    "设定温度范围 30～80 ℃，由上位下发。",
    "异常时停止动作并关闭各阀。",
    "排水罐液位高时暂停排液。",
    "两路同时排液时，注意排水罐的容量。",
    "槽洗净功能：排液 → 给水 → 循环一定时间 → 排液，重复若干次。",
]
VAGUE = ["适当", "异常时", "各阀", "注意", "一定时间", "若干次"]

# ---------------------------------------------------------------- 配管图
COL = {"A": "#0F6E56", "B": "#B4481F", "C": "#534AB7", "M": "#333333"}

def flowsheet_svg(colored=True, with_style=True, idp=""):
    W, H = 960, 670
    out = []
    A = out.append
    def col(o):
        return COL[o] if colored else COL["M"]

    def pipe(pts, o):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        A(f'<path class="pipe own-{o}" d="{d}" fill="none" stroke="{col(o)}" stroke-width="2.5" stroke-linejoin="round"/>')

    def label(x, y, t, o, anchor="start", sub=None, size=13):
        s = f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" font-weight="600" fill="{col(o)}">{t}</text>'
        if sub:
            s += f'<text x="{x}" y="{y + 13}" text-anchor="{anchor}" font-size="10.5" fill="#555">{sub}</text>'
        return s

    def group(tag, o, inner):
        A(f'<g class="el own-{o}" data-tag="{tag}"><circle class="halo" cx="{inner[0][0]}" cy="{inner[0][1]}" r="26" fill="#FFE066" opacity="0"/>{inner[1]}</g>')

    def valve(tag, x, y, o, vert, no, lx, ly, anchor="start", sub=None):
        c = col(o)
        fill = "#fff" if no else c
        s = 11
        if vert:
            tri = f'<polygon points="{x - s},{y - s} {x + s},{y - s} {x},{y}" fill="{fill}" stroke="{c}" stroke-width="2"/><polygon points="{x - s},{y + s} {x + s},{y + s} {x},{y}" fill="{fill}" stroke="{c}" stroke-width="2"/>'
        else:
            tri = f'<polygon points="{x - s},{y - s} {x - s},{y + s} {x},{y}" fill="{fill}" stroke="{c}" stroke-width="2"/><polygon points="{x + s},{y - s} {x + s},{y + s} {x},{y}" fill="{fill}" stroke="{c}" stroke-width="2"/>'
        group(tag, o, ((x, y), tri + label(lx, ly, tag, o, anchor, sub)))

    def bubble(tag, x, y, o, letter, lx, ly, anchor="start", sub=None):
        c = col(o)
        s = f'<circle cx="{x}" cy="{y}" r="10" fill="#fff" stroke="{c}" stroke-width="2"/><text x="{x}" y="{y + 4}" text-anchor="middle" font-size="11" font-weight="700" fill="{c}">{letter}</text>'
        group(tag, o, ((x, y), s + label(lx, ly, tag, o, anchor, sub)))

    def pump(tag, x, y, o, lx, ly, sub=None):
        c = col(o)
        s = f'<circle cx="{x}" cy="{y}" r="16" fill="#fff" stroke="{c}" stroke-width="2.5"/><polygon points="{x - 7},{y - 9} {x - 7},{y + 9} {x + 10},{y}" fill="{c}"/>'
        group(tag, o, ((x, y), s + label(lx, ly, tag, o, "middle", sub)))

    A(f'<rect x="0" y="0" width="{W}" height="{H}" fill="#fff"/>')
    A(f'<text x="20" y="24" font-size="15" font-weight="700" fill="#222">两路温水供给单元 配管图（教程用，虚构）</text>')

    # 给水总管（公用）
    pipe([(20, 50), (640, 50)], "C")
    A(label(20, 42, "DIW 给水 →", "C", size=12))
    bubble("PW", 180, 50, "C", "P", 196, 44, sub=None)
    # 气源、急停
    c = col("C")
    A(f'<g class="el own-C" data-tag="PA"><circle class="halo" cx="760" cy="34" r="26" fill="#FFE066" opacity="0"/><rect x="700" y="20" width="120" height="28" rx="4" fill="#fff" stroke="{c}" stroke-width="2"/><text x="760" y="39" text-anchor="middle" font-size="12" font-weight="600" fill="{c}">气源  PA</text></g>')
    A(f'<g class="el own-C" data-tag="EMO"><circle class="halo" cx="880" cy="34" r="26" fill="#FFE066" opacity="0"/><rect x="840" y="20" width="80" height="28" rx="4" fill="#fff" stroke="{c}" stroke-width="2"/><text x="880" y="39" text-anchor="middle" font-size="12" font-weight="600" fill="{c}">EMO</text></g>')

    for s, ox in (("A", 40), ("B", 500)):
        o = s
        c = col(o)
        X = lambda v: ox + v
        n = "第1路" if s == "A" else "第2路"
        # 给水支管 + V1
        pipe([(X(110), 50), (X(110), 170)], o)
        valve(f"V1{s}", X(110), 110, o, True, False, X(128), 108, sub="给水")
        # 槽
        A(f'<g class="el own-{o}" data-tag="TK{s}"><rect x="{X(50)}" y="170" width="120" height="170" rx="4" fill="#fff" stroke="{c}" stroke-width="2.5"/>'
          f'<rect x="{X(52)}" y="232" width="116" height="106" fill="{c}" opacity="0.10"/>'
          f'<text x="{X(110)}" y="188" text-anchor="middle" font-size="12" font-weight="700" fill="{c}">{n} 槽</text></g>')
        for tag, y, nm in ((f"L1{s}", 205, "上限"), (f"L2{s}", 240, "定量"), (f"L3{s}", 318, "下限")):
            sq = f'<rect x="{X(42)}" y="{y - 7}" width="14" height="14" fill="#fff" stroke="{c}" stroke-width="2"/><text x="{X(49)}" y="{y + 4}" text-anchor="middle" font-size="10" font-weight="700" fill="{c}">L</text>'
            group(tag, o, ((X(49), y), sq + f'<text x="{X(62)}" y="{y + 4}" font-size="12" font-weight="600" fill="{c}">{tag} <tspan font-size="10.5" font-weight="400" fill="#555">{nm}</tspan></text>'))
        bubble(f"T1{s}", X(150), 285, o, "T", X(137), 289, anchor="end", sub=None)
        # 槽底 → 泵 → 流量开关 → 加热器 → 立管
        pipe([(X(110), 340), (X(110), 400), (X(184), 400)], o)
        pipe([(X(216), 400), (X(320), 400)], o)
        pipe([(X(370), 400), (X(400), 400), (X(400), 100)], o)
        pump(f"P1{s}", X(200), 400, o, X(200), 436, sub="循环泵")
        bubble(f"F1{s}", X(258), 400, o, "F", X(258), 382, anchor="middle")
        A(f'<g class="el own-{o}" data-tag="H1{s}"><circle class="halo" cx="{X(345)}" cy="400" r="34" fill="#FFE066" opacity="0"/><rect x="{X(320)}" y="385" width="50" height="30" rx="3" fill="#fff" stroke="{c}" stroke-width="2.5"/>'
          f'<path d="M{X(327)} 400 l6 -7 l6 14 l6 -14 l6 14 l6 -7" fill="none" stroke="{c}" stroke-width="1.8"/>'
          + label(X(345), 432, f"H1{s}", o, "middle", "加热器") + '</g>')
        bubble(f"K1{s}", X(345), 372, o, "K", X(360), 370)
        # 排液 V2
        pipe([(X(110), 400), (X(110), 520)], o)
        valve(f"V2{s}", X(110), 460, o, True, False, X(92), 458, "end", "排液")
        # 管路排放 V5
        pipe([(X(292), 400), (X(292), 520)], o)
        valve(f"V5{s}", X(292), 468, o, True, False, X(274), 474, "end", "管路排放")
        # 回水 V3（常开）
        pipe([(X(400), 222), (X(170), 222)], o)
        valve(f"V3{s}", X(290), 222, o, False, True, X(290), 200, "middle", None)
        A(f'<text x="{X(290)}" y="248" text-anchor="middle" font-size="10.5" fill="#555">回水</text>')
        # 供出 V4
        valve(f"V4{s}", X(400), 150, o, True, False, X(418), 148, sub="供出")
        A(f'<polygon points="{X(400)},{84} {X(393)},{100} {X(407)},{100}" fill="{c}"/>')
        A(f'<text x="{X(400)}" y="76" text-anchor="middle" font-size="12" font-weight="600" fill="{c}">↑ 用水点{"1" if s == "A" else "2"}</text>')

    # 排水总管 + 排水罐 + 排水泵（公用）
    c = col("C")
    pipe([(150, 520), (792, 520)], "C")
    pipe([(480, 520), (480, 548)], "C")
    A(f'<g class="el own-C" data-tag="TK9"><rect x="420" y="548" width="120" height="78" rx="4" fill="#fff" stroke="{c}" stroke-width="2.5"/>'
      f'<rect x="422" y="590" width="116" height="34" fill="{c}" opacity="0.10"/>'
      f'<text x="480" y="565" text-anchor="middle" font-size="12" font-weight="700" fill="{c}">排水罐</text></g>')
    for tag, y, nm in (("L91", 580, "上限"), ("L92", 612, "下限")):
        sq = f'<rect x="412" y="{y - 7}" width="14" height="14" fill="#fff" stroke="{c}" stroke-width="2"/><text x="419" y="{y + 4}" text-anchor="middle" font-size="10" font-weight="700" fill="{c}">L</text>'
        group(tag, "C", ((419, y), sq + f'<text x="432" y="{y + 4}" font-size="12" font-weight="600" fill="{c}">{tag} <tspan font-size="10.5" font-weight="400" fill="#555">{nm}</tspan></text>'))
    pipe([(540, 610), (604, 610)], "C")
    pipe([(636, 610), (720, 610)], "C")
    pump("P9", 620, 610, "C", 620, 646, sub="排水泵")
    A(f'<polygon points="736,610 720,603 720,617" fill="{c}"/>')
    A(f'<text x="744" y="614" font-size="12" font-weight="600" fill="{c}">排水出口</text>')

    # 图例
    A('<g font-size="11" fill="#333">'
      '<rect x="20" y="560" width="330" height="96" rx="6" fill="#fff" stroke="#bbb"/>'
      '<text x="32" y="578" font-weight="700">图例</text>'
      '<polygon points="34,588 34,604 44,596" fill="#333" stroke="#333" stroke-width="1.5"/><polygon points="54,588 54,604 44,596" fill="#333" stroke="#333" stroke-width="1.5"/>'
      '<text x="64" y="600">实心 = 常闭阀（不通气时关）</text>'
      '<polygon points="34,612 34,628 44,620" fill="#fff" stroke="#333" stroke-width="1.5"/><polygon points="54,612 54,628 44,620" fill="#fff" stroke="#333" stroke-width="1.5"/>'
      '<text x="64" y="624">空心 = 常开阀（不通气时开）</text>'
      '<text x="32" y="646">L 液位开关　F 流量开关　T 温度　K 过温开关　P 压力开关</text>'
      '</g>')
    if colored:
        A(f'<g font-size="12" font-weight="600"><rect x="800" y="560" width="140" height="78" rx="6" fill="#fff" stroke="#bbb"/>'
          f'<rect x="812" y="572" width="14" height="14" fill="{COL["A"]}"/><text x="834" y="584" fill="{COL["A"]}">第1路</text>'
          f'<rect x="812" y="594" width="14" height="14" fill="{COL["B"]}"/><text x="834" y="606" fill="{COL["B"]}">第2路</text>'
          f'<rect x="812" y="616" width="14" height="14" fill="{COL["C"]}"/><text x="834" y="628" fill="{COL["C"]}">公用</text></g>')
    font = "font-family=\"'Noto Sans CJK SC','Noto Sans CJK JP','Microsoft YaHei','Yu Gothic','PingFang SC',sans-serif\""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" {font} class="flow">' + "".join(out) + "</svg>"


if __name__ == "__main__":
    import sys, pathlib
    d = pathlib.Path(sys.argv[1])
    d.mkdir(parents=True, exist_ok=True)
    (d / "配管图.svg").write_text(flowsheet_svg(colored=False), encoding="utf-8")
    (d / "配管图-涂色.svg").write_text(flowsheet_svg(colored=True), encoding="utf-8")
    print(len(raw_io()), len(clean_io()))

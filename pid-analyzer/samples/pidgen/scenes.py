"""pidgen.scenes — 三张样图。内容是通用的槽、泵、阀、供给系统，不对应任何实际设备。"""
from __future__ import annotations

from .core import Doc, Style


# =====================================================================
# A：操作画面风格（黑底、绿色自动阀、纯数字位号）
# =====================================================================
def scene_a(text_mode="text", explode=False) -> Doc:
    st = Style("hmi", bg=(0, 0, 0), fg=(1, 1, 1), pipe_w=1.0, sym_w=0.8, thin_w=0.5,
               tag=(1, 1, 0), text=(1, 1, 1), tag_size=7.5, label_size=7.5,
               valve_fill=(0.0, 0.82, 0.25), actuator="square", stroke="merged")
    d = Doc(st, "sample_A_hmi", text_mode, explode)
    s = d.sheet("FLOW")
    RED, CYAN = (0.9, 0.12, 0.12), (0.2, 0.85, 0.9)

    def av(tag, x, y, rot=0, **k):
        return s.add("av", tag, x, y, rot, id="AV" + tag, **k)

    def src(label, x, y):
        return s.add("source", None, x, y, label=label)

    def dr(x, y):
        return s.add("sink", None, x, y, 90, label="DR")

    def mv(x, y):
        return s.add("valve", None, x, y, fill=None)

    n2, ca, cb = src("N2", 70, 130), src("薬液A", 70, 190), src("薬液B", 70, 240)
    diw, hdiw = src("DIW", 70, 720), src("温純水", 70, 770)

    T1 = s.add("tank", None, 640, 520, w=160, h=150, of_w=30, of_h=100, id="T1")
    t1, t2, t3 = T1.port("t1", -55, -75, "n"), T1.port("t2", -10, -75, "n"), T1.port("t3", 35, -75, "n")
    vent = T1.port("vent", 68, -75, "n")
    b1, b2, b3 = T1.port("b1", -40, 75, "s"), T1.port("b2", 0, 75, "s"), T1.port("b3", 40, 75, "s")
    r1 = T1.port("r1", 80, 65, "e")
    BA = s.add("bottle", None, 585, 330, letter="A", id="BA")
    BB = s.add("bottle", None, 630, 330, letter="B", id="BB")
    BC = s.add("bottle", None, 675, 330, letter="C", id="BC")
    FT = s.add("tank", None, 850, 540, w=60, h=80, id="FT")
    ft_top, ft_bot, ft_e = FT.port("top", 0, -40, "n"), FT.port("bottom", 0, 40, "s"), FT.port("e", 30, 0, "e")
    F1 = s.add("filter", None, 420, 440, id="F1")
    H1 = s.add("heater", None, 250, 540, 270, id="H1")
    P1 = s.add("pump", None, 330, 640, 180, id="P1")
    P2 = s.add("pump", None, 810, 620, 180, id="P2")

    # N2 母管和各路下垂支管
    j300, j420, j675, j850 = s.J(300, 130), s.J(420, 130), s.J(675, 130), s.J(850, 130)
    ja, jb, j300c = s.J(900, 360), s.J(900, 420), s.J(300, 440)
    s.run(n2, mv(110, 130), j300, j420, j675, j850, (900, 130), av("05", 900, 200, 90),
          s.add("reg", "PCV01", 900, 270, 90, fill=None), ja)
    s.run(j300, av("02", 300, 330, 90), j300c)
    s.run(j420, av("10", 420, 330, 90, fill=RED), F1["top"])
    s.run(j675, av("11", 675, 220, 90), BC["top"])
    s.run(j850, av("13", 850, 250, 90, fill=RED), ft_top)

    # 药液 → 计量瓶 → 槽
    s.run(ca, mv(110, 190), s.add("fs", "FT-01", 160, 190, tagpos="n"), av("01", 210, 190), BA["top"])
    s.run(cb, mv(110, 240), av("03", 210, 240), BB["top"])
    s.run(BA["bottom"], av("07", 585, 395, 90), t1)
    s.run(BB["bottom"], av("08", 630, 395, 90, fill=RED), t2)
    s.run(BC["bottom"], av("09", 675, 395, 90, fill=RED), t3)

    # 排气
    s.run(vent, av("33", 780, 360), ja)
    s.run(ja, jb, s.add("sink", None, 900, 470, 90, label="排気"))
    s.run(jb, av("06", 950, 420), s.add("sink", None, 1005, 420, label="排ガス分析計"))

    # 循环：溢流 → 泵 → 加热器 → 过滤器 → 槽底
    jof, jo2, j380s, jh = s.J(545, 640), s.J(735, 640), s.J(380, 640), s.J(250, 640)
    s.run(T1["ofl"], jof)
    s.run(T1["ofr"], jo2, jof, av("12", 460, 640, 180), j380s, P1, jh, H1, (250, 440), j300c,
          av("27", 350, 440), F1, av("04", 470, 440), (510, 440), (510, 620), (600, 620), b1)
    s.run(jo2, av("31", 735, 685, 90, fill=RED), dr(735, 750))
    s.run(jh, av("22", 250, 685, 90, fill=RED), dr(250, 760))
    s.run(F1["bottom"], av("16", 420, 500, 90, fill=RED), dr(420, 545))
    s.run(b3, av("20", 680, 665, 90, fill=RED), dr(680, 750))

    # 纯水、温纯水
    jmix, j380h, j640h = s.J(180, 720), s.J(380, 720), s.J(640, 720)
    s.run(diw, av("23", 120, 720), jmix, j380h, j640h, (905, 720), av("14", 905, 670, 270), (905, 540), ft_e)
    s.run(hdiw, av("24", 120, 770, fill=RED), (180, 770), jmix)
    s.run(j380h, av("25", 380, 680, 270, fill=RED), j380s)
    s.run(j640h, av("30", 640, 685, 270), b2)

    # 补液槽
    jf = s.J(850, 620)
    s.run(ft_bot, jf, P2, av("32", 775, 620, 180), (755, 620), (755, 585), r1)
    s.run(jf, av("35", 850, 665, 90, fill=RED), dr(850, 735))

    # 文字标注
    for x, y, t, a in [(330, 622, "PUMP", "c"), (236, 540, "HEATER", "r"), (431, 423, "FILTER", "l"),
                       (640, 530, "PROCESS TANK", "c"), (850, 540, "FEED", "c"), (850, 550, "TANK", "c"),
                       (810, 602, "FEED PUMP", "c")]:
        s.text(x, y, t, 7, a)
    s.text(640, 542, "T-01", 7, "c", st.tag)

    # 画面装饰：标题、状态面板、图例、按钮栏（和管线无关的图形和文字）
    s.rect(50, 40, 230, 82, fill=(1, 1, 1))
    s.text(140, 61, "フロー", 22, "c", (0, 0, 0))
    s.rect(480, 34, 720, 60)
    s.text(490, 30, "Process", 8, "l", st.tag)
    s.text(490, 47, "03.循環洗浄", 11)
    s.rect(480, 72, 880, 98)
    s.text(490, 68, "STEP No. & STEP Name", 8, "l", st.tag)
    s.text(490, 85, "05:オーバーフローリンス", 11)
    s.text(1150, 50, "2026/12/08 23:10:42", 16, "r")
    s.rect(990, 110, 1160, 390, dashes="[2 2] 0", w=0.6)
    rows = [("槽内温度", "25.8", "℃"), ("比抵抗", "17.9", "MΩ"), ("循環流量", "38.2", "L/min"),
            ("ポンプ圧力", "0.21", "MPa"), ("ヒーター出力", "0", "%"), ("N2流量", "12.0", "L/min"),
            ("薬液A濃度", "0.00", "%"), ("液面", "82", "%"), ("PCV01開度", "0.0", "%")]
    for i, (k, v, u) in enumerate(rows):
        y = 132 + i * 28
        s.text(1062, y, k, 8, "r")
        s.text(1112, y, v, 10, "r", CYAN)
        s.text(1118, y, u, 7, "l")
    s.rect(990, 630, 1160, 720, w=0.6)
    for i, (f, t) in enumerate([(st.valve_fill, "自動弁 開"), (RED, "自動弁 閉")]):
        y = 655 + i * 34
        s.poly([(1005, y - 5), (1005, y + 5), (1013, y)], fill=f, layer=2)
        s.poly([(1021, y - 5), (1021, y + 5), (1013, y)], fill=f, layer=2)
        s.line((1013, y), (1013, y - 8), layer=2)
        s.rect(1009, y - 16, 1017, y - 8, layer=2)
        s.text(1034, y, t, 8)
    names = ["警報停止", "警報", "フロー", "アナログ", "工程切換", "工程一括", "警報設定", "時刻設定", "メンテナンス", "戻る"]
    for i, t in enumerate(names):
        x0 = 50 + i * 111
        s.rect(x0, 795, x0 + 100, 828, fill=CYAN if i else (0.2, 0.9, 0.3), color=(0.1, 0.3, 0.8), w=1.2)
        s.text(x0 + 50, 811.5, t, 9, "c", (0, 0, 0))
    return d


# =====================================================================
# B：工艺流程图风格（流股号菱形、跨线弧、流向箭头、阀没有位号）
# =====================================================================
def scene_b(text_mode="text", explode=False) -> Doc:
    st = Style("pfd", fg=(0.13, 0.13, 0.13), pipe_w=0.9, sym_w=0.8, thin_w=0.45, hops=True, arrows=True,
               stroke="merged", terminal="half", tag_size=6.5, label_size=7)
    d = Doc(st, "sample_B_pfd", text_mode, explode)
    s = d.sheet("PFD")

    def V(x, y, rot=0):
        return s.add("valve", None, x, y, rot)

    feed = s.add("source", None, 90, 170, label="原料")
    V101 = s.add("drum", None, 210, 215, w=80, h=36, id="V-101")
    in1, in2, out = V101.port("in1", -15, -18, "n"), V101.port("in2", 20, -18, "n"), V101.port("out", -15, 18, "s")
    P101 = s.add("pump", "P-101", 240, 300)
    E101 = s.add("hx", "E-101", 310, 390, 90, tagpos="w")
    E102 = s.add("heater", "E-102", 440, 470)
    R101 = s.add("vessel", None, 530, 310, w=50, h=160, internals="x", id="R-101")
    E103 = s.add("hx", "E-103", 610, 420, 90, tagpos="e")
    T101 = s.add("column", None, 720, 380, w=30, h=240, internals="trays", id="T-101")
    f1, rf1, bl1 = T101.port("feed", -15, 20, "w"), T101.port("reflux", 15, -30, "e"), T101.port("boil", 15, 90, "e")
    E104 = s.add("hx", "E-104", 800, 170, tagpos="n")
    V102 = s.add("drum", None, 870, 290, w=60, h=30, id="V-102")
    v2i, v2o = V102.port("in", 0, -15, "n"), V102.port("out", 0, 15, "s")
    P102 = s.add("pump", "P-102", 830, 350, 180)
    E105 = s.add("hx", "E-105", 780, 560)
    T102 = s.add("column", None, 940, 520, w=30, h=220, internals="trays", id="T-102")
    f2, rf2, bl2 = T102.port("feed", -15, 80, "w"), T102.port("reflux", 15, -60, "e"), T102.port("boil", 15, 80, "e")
    E106 = s.add("hx", "E-106", 1010, 330, tagpos="n")
    V103 = s.add("drum", None, 1075, 400, w=60, h=30, id="V-103")
    v3i, v3v, v3o = V103.port("in", 0, -15, "n"), V103.port("vent", 18, -15, "n"), V103.port("out", 0, 15, "s")
    P103 = s.add("pump", "P-103", 1035, 460, 180)
    E107 = s.add("hx", "E-107", 1000, 690)
    E108 = s.add("hx", "E-108", 1060, 750)

    j1, j6, j2, j3, j4, j7 = s.J(310, 300), s.J(370, 470), s.J(790, 350), s.J(720, 560), s.J(1000, 460), s.J(940, 690)

    s.run(feed, in1)
    s.run(out, P101, j1)
    s.run(j1, V(310, 250, 270), (310, 150), (230, 150), in2)
    s.run(j1, E101, (310, 470), j6, E102, (530, 470), R101["bottom"])
    s.run(R101["top"], (530, 185), (610, 185), E103, (610, 530), (670, 530), (670, 400), f1)
    s.run(T101["top"], (720, 170), E104, (870, 170), v2i)
    s.run(v2o, (870, 350), P102, j2, V(762, 350, 180), rf1)
    s.run(j2, (790, 240), V(960, 240), s.add("sink", None, 1040, 240, label="軽質分"))
    s.run(T101["bottom"], j3, (720, 600), V(810, 600), f2)
    s.run(j3, E105, (830, 560), (830, 470), bl1)
    s.run(T102["top"], (940, 330), E106, (1075, 330), v3i)
    s.run(v3o, (1075, 460), P103, j4, V(977, 460, 180), rf2)
    s.run(j4, (1000, 520), V(1090, 520), s.add("sink", None, 1130, 520, label="製品A"))
    s.run(T102["bottom"], j7)
    s.run(j7, E107, (1050, 690), (1050, 600), bl2)
    s.run(j7, (940, 750), V(1000, 750), E108, s.add("sink", None, 1130, 750, label="製品B"))
    s.run(v3v, (1093, 210), (370, 210), j6)          # 回收线：横穿全图，产生跨线弧

    for n, (x, y) in enumerate([(140, 170), (310, 340), (340, 470), (490, 470), (570, 185), (640, 530),
                                (910, 240), (765, 600), (665, 210), (968, 330), (1040, 520), (370, 340),
                                (966, 750), (1100, 750)], 1):
        s.stream(x, y, n)
    for x, y, t, a in [(226, 246, "V-101", "c"), (572, 310, "R-101", "l"), (692, 300, "T-101", "r"),
                       (906, 290, "V-102", "l"), (912, 470, "T-102", "r"), (1112, 400, "V-103", "l"),
                       (292, 404, "STM", "r"), (822, 158, "CW", "l"), (802, 548, "STM", "l"),
                       (1032, 318, "CW", "l"), (1022, 678, "STM", "l"), (1082, 738, "CW", "l"), (632, 434, "CW", "l")]:
        s.text(x, y, t, 6.5, a)
    s.text(60, 60, "溶剤回収プロセス フロー図 (PFD)", 14)
    s.text(60, 80, "DWG No. PFD-100   REV.0", 8)
    return d


# =====================================================================
# C：配管计装图风格（两页、图框和标题栏、跨页连接符、仪表圆圈、虚线信号线、接头圆点）
# =====================================================================
def _frame(s, title, dwg, page):
    s.rect(25, 25, 1166, 817, w=1.2)
    s.line((950, 25), (950, 817), w=0.8)
    s.text(1058, 300, "Note", 16, "c")
    s.text(1058, 322, "(注意事項)", 12, "c")
    y0 = 520
    s.line((950, y0), (1166, y0), w=0.8)
    s.text(1058, y0 + 10, "改訂履歴", 7, "c")
    for i in range(6):
        s.line((950, y0 + 20 + i * 18), (1166, y0 + 20 + i * 18))
    for x in (972, 1060, 1088, 1114, 1140):
        s.line((x, y0 + 20), (x, y0 + 110))
    for x, t in [(961, "No."), (1016, "改訂理由"), (1074, "承認"), (1101, "審査"), (1127, "担当"), (1153, "日付")]:
        s.text(x, y0 + 101, t, 5.5, "c")
    yy = y0 + 110
    for i, t in enumerate(["日付", "名前"]):
        s.line((950, yy + 18 * (i + 1)), (1166, yy + 18 * (i + 1)))
        s.text(961, yy + 9 + 18 * i, t, 5.5, "c")
    yy += 36
    s.line((950, yy + 18), (1166, yy + 18))
    for i, t in enumerate(["承認", "審査", "担当", "製図"]):
        s.line((1058 + i * 27, yy), (1058 + i * 27, yy + 18))
        s.text(1071.5 + i * 27, yy + 9, t, 5.5, "c")
    yy += 18
    s.line((950, yy + 24), (1166, yy + 24))
    s.line((1000, yy), (1000, yy + 24))
    s.text(975, yy + 12, "ロゴ", 6, "c")
    s.text(1083, yy + 12, "客先名", 7, "c")
    yy += 24
    s.line((950, yy + 26), (1166, yy + 26))
    s.text(1058, yy + 13, "サンプル洗浄ユニット", 8, "c")
    yy += 26
    s.line((950, yy + 26), (1166, yy + 26))
    s.text(1058, yy + 13, title, 8, "c")
    yy += 26
    s.line((1130, yy), (1130, 817))
    s.text(1040, (yy + 817) / 2, dwg, 9, "c")
    s.text(1148, yy + 8, "REV", 5.5, "c")
    s.text(1148, yy + 22, "0", 8, "c")
    s.text(940, 806, f"{page}/2", 6, "r")


def scene_c(text_mode="text", explode=False) -> Doc:
    st = Style("pid", pipe_w=1.1, sym_w=0.6, thin_w=0.4, dots=True, stroke="polyline", actuator="dome",
               pump_base=True, tag_size=6, label_size=6.5, terminal="opc")
    d = Doc(st, "sample_C_pid", text_mode, explode)

    # ---------------- 第 1 页：供给系统 ----------------
    s = d.sheet("PID-001 供給系統")
    _frame(s, "P&ID 供給系統", "PID-001", 1)
    add = s.add

    def opc_in(sh, x, y, label, sub, link=None):
        return sh.add("source", None, x, y, label=label, sub=sub, link=link)

    def opc_out(sh, x, y, label, sub, link=None, rot=0):
        return sh.add("sink", None, x, y, rot, label=label, sub=sub, link=link)

    def bub(sh, func, num, x, y, dcs=False):
        return sh.add("inst", None, x, y, func=func, num=num, dcs=dcs, id=f"{func}-{num}")

    # DIW
    jp1, jd, jt1 = s.J(340, 170), s.J(540, 170), s.J(700, 170)
    s.run(opc_in(s, 110, 170, "UT-001", "DIW 供給"), add("mv", "MV-101", 160, 170), add("filter", "FL-101", 220, 170),
          add("reg", "RG-101", 290, 170), jp1, add("fs", "FS-101", 400, 170), add("av", "AV-101", 470, 170), jd,
          add("cv", "CV-101", 600, 170), jt1, opc_out(s, 880, 170, "PID-002", "A: T-201 へ", "A"))
    s.run(bub(s, "PI", "101", 340, 132)["s"], jp1, kind="tap")
    # 温纯水
    jt, jt2 = s.J(290, 260), s.J(700, 260)
    s.run(opc_in(s, 110, 260, "UT-002", "温純水 供給"), add("mv", "MV-102", 160, 260), add("filter", "FL-102", 220, 260),
          jt, add("av", "AV-103", 470, 260), add("cv", "CV-102", 600, 260), jt2,
          opc_out(s, 880, 260, "PID-002", "B: T-201 へ", "B"))
    s.run(bub(s, "TI", "102", 290, 222)["s"], jt, kind="tap")
    s.run(jt1, add("av", "AV-107", 700, 215, 90, tagpos="e"), jt2)
    # N2
    jp3, jn = s.J(290, 350), s.J(410, 350)
    s.run(opc_in(s, 110, 350, "UT-003", "N2 供給"), add("mv", "MV-103", 160, 350), add("reg", "RG-102", 220, 350), jp3,
          add("filter", "FL-103", 350, 350), jn, add("av", "AV-104", 470, 350), add("cv", "CV-103", 600, 350),
          opc_out(s, 880, 350, "PID-002", "C: T-201 へ", "C"))
    s.run(bub(s, "PI", "103", 290, 312)["s"], jp3, kind="tap")
    # 药液缓冲罐
    V101 = add("tank", None, 300, 580, w=70, h=100, id="V-101")
    vin, vn2, vvent = V101.port("in", -15, -50, "n"), V101.port("n2", 10, -50, "n"), V101.port("vent", 25, -50, "n")
    vout, vlv = V101.port("out", 0, 50, "s"), V101.port("lvl", 35, 0, "e")
    s.text(300, 590, "V-101", 7, "c")
    s.run(opc_in(s, 110, 470, "UT-004", "薬液 供給"), add("mv", "MV-104", 160, 470), add("av", "AV-106", 230, 470), vin)
    s.run(jn, add("av", "AV-105", 410, 420, 90), (410, 500), (310, 500), vn2)
    s.run(vvent, (325, 440), opc_out(s, 880, 440, "PID-002", "E: 排気 EXH", "E"))
    s.run(vlv, bub(s, "LI", "101", 380, 580)["w"], kind="tap")
    # 双泵并联
    jdr, jsa, jda, jdb, jc = s.J(300, 700), s.J(430, 770), s.J(430, 600), s.J(500, 600), s.J(540, 600)
    jpa, jpb = s.J(430, 664), s.J(500, 664)
    s.run(vout, jdr, (300, 770), jsa, add("mv", "MV-105", 430, 748, 270), add("pump", "P-101A", 430, 715, 270),
          add("cv", "CV-104", 430, 680, 270), jpa, add("mv", "MV-107", 430, 645, 270), jda)
    s.run(jsa, (500, 770), add("mv", "MV-106", 500, 748, 270, tagpos="e"), add("pump", "P-101B", 500, 715, 270, tagpos="e"),
          add("cv", "CV-105", 500, 680, 270, tagpos="e"), jpb, add("mv", "MV-108", 500, 645, 270, tagpos="e"), jdb)
    s.run(jpa, bub(s, "PG", "101A", 458, 664)["w"], kind="tap")
    s.run(jpb, bub(s, "PG", "101B", 528, 664)["w"], kind="tap")
    FS102, FCV = add("fs", "FS-102", 600, 600), add("av", "FCV-101", 680, 600)
    s.run(jda, jdb, jc, FS102, FCV, add("cv", "CV-106", 750, 600), opc_out(s, 880, 600, "PID-002", "D: T-201 へ", "D"))
    s.run(jd, add("av", "AV-102", 540, 215, 90, tagpos=(-11, 0, "c"), tagrot=90), jc)
    fic = bub(s, "FIC", "101", 640, 545, dcs=True)
    s.run(FS102["sig"], (600, 545), fic["w"], kind="signal")
    s.run(fic["e"], (680, 545), FCV["act"], kind="signal")
    s.run(jdr, add("mv", "MV-109", 250, 700, 180), opc_out(s, 190, 700, "PID-002", "F: 排液 DRAIN", "F", rot=180))
    for i, (tag, name, spec) in enumerate([("V-101", "薬液バッファタンク", "50L, PFA"),
                                           ("P-101A/B", "薬液供給ポンプ", "5L/min x 0.3MPa"),
                                           ("FL-101/102", "純水フィルター", "0.1um"),
                                           ("FL-103", "N2フィルター", "0.01um")]):
        x = 200 + i * 190
        s.text(x, 52, tag, 8, "c")
        s.text(x, 66, name, 8, "c")
        s.text(x, 80, spec, 7, "c")

    # ---------------- 第 2 页：槽和循环系统 ----------------
    s2 = d.sheet("PID-002 槽・循環系統")
    _frame(s2, "P&ID 槽・循環系統", "PID-002", 2)
    a2 = s2.add
    T = a2("tank", None, 620, 420, w=180, h=160, of_w=30, of_h=110, id="T-201")
    tchem, tvent = T.port("chem", -60, -80, "n"), T.port("vent", 60, -80, "n")
    bn2, bin_, bret, bdr = (T.port("b_n2", -70, 80, "s"), T.port("b_in", -30, 80, "s"),
                            T.port("b_ret", 10, 80, "s"), T.port("b_dr", 50, 80, "s"))
    lv = T.port("lv", 120, 0, "e")
    s2.text(620, 430, "T-201", 8, "c")
    # 纯水、温纯水汇合后从槽底进
    jm = s2.J(260, 150)
    s2.run(opc_in(s2, 110, 150, "PID-001", "A: DIW", "A"), a2("av", "AV-201", 180, 150), jm, a2("fs", "FS-201", 320, 150),
           (440, 150), (440, 560), (590, 560), bin_)
    s2.run(opc_in(s2, 110, 200, "PID-001", "B: 温純水", "B"), a2("av", "AV-202", 180, 200), (260, 200), jm)
    s2.run(opc_in(s2, 110, 250, "PID-001", "D: 薬液", "D"), a2("av", "AV-203", 180, 250), tchem)
    s2.run(opc_in(s2, 110, 300, "PID-001", "C: N2", "C"), a2("av", "AV-204", 180, 300), (300, 300),
           a2("av", "AV-205", 300, 360, 90, tagpos=(-11, 0, "c"), tagrot=90), (300, 600), (550, 600), bn2)
    # 循环
    jo, jo2, jps, jhd, jtc = s2.J(515, 640), s2.J(725, 640), s2.J(320, 640), s2.J(240, 640), s2.J(340, 450)
    HE = a2("heater", "HE-201", 240, 540, 270)
    s2.run(T["ofl"], jo)
    s2.run(T["ofr"], jo2, jo, a2("pump", "P-201", 400, 640, 180), jps, jhd, HE, (240, 450), jtc,
           a2("filter", "FL-201", 385, 450), (470, 450), (470, 580), (630, 580), bret)
    s2.run(jps, bub(s2, "PS", "201", 320, 676)["n"], kind="tap")
    tic = bub(s2, "TIC", "201", 340, 410, dcs=True)
    s2.run(tic["s"], jtc, kind="tap")
    s2.run(tic["w"], (275, 410), (275, 540), HE["sig"], kind="signal")
    # 排液母管
    jd0, jd1, jd2 = s2.J(240, 720), s2.J(670, 720), s2.J(725, 720)
    s2.run(opc_in(s2, 110, 720, "PID-001", "F: 排液", "F"), jd0, jd1, jd2, opc_out(s2, 880, 720, "UT-009", "排液 DRAIN"))
    s2.run(jhd, a2("mv", "MV-201", 240, 680, 90), jd0)
    s2.run(bdr, a2("av", "AV-206", 670, 680, 90), jd1)
    s2.run(jo2, a2("av", "AV-207", 725, 680, 90, tagpos="e"), jd2)
    # 排气和液位
    jex = s2.J(680, 110)
    s2.run(opc_in(s2, 110, 110, "PID-001", "E: V-101 排気", "E"), jex, opc_out(s2, 880, 110, "UT-008", "排気 EXH"))
    s2.run(tvent, jex)
    s2.run(lv, bub(s2, "LS", "201", 790, 420)["w"], kind="tap")
    for i, (tag, name, spec) in enumerate([("T-201", "リンス槽", "120L, PVDF"), ("P-201", "循環ポンプ", "40L/min"),
                                           ("HE-201", "インラインヒーター", "6kW"), ("FL-201", "循環フィルター", "0.05um")]):
        x = 200 + i * 190
        s2.text(x, 52, tag, 8, "c")
        s2.text(x, 66, name, 8, "c")
        s2.text(x, 80, spec, 7, "c")
    return d


# =====================================================================
# D：压力测试。大图幅、小字、管线很密，到处是拐弯和交叉，外加点划线框
# =====================================================================
def chain_rect(s, x0, y0, x1, y1, mode="segments", pat=(12.0, 2.0, 1.0, 2.0), w=None):
    """点划线（一长一短）画的矩形框。mode=pattern 用 PDF 的虚线属性；segments 把每一小段单独画出来。"""
    w = w or s.style.thin_w
    if mode == "pattern":
        s.rect(x0, y0, x1, y1, w=w, dashes="[%g %g %g %g] 0" % pat)
        return
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        L = abs(b[0] - a[0]) + abs(b[1] - a[1])
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        t, k = 0.0, 0
        while t < L - 1e-6:
            seg = pat[k % 4]
            if k % 2 == 0:
                e = min(L, t + seg)
                s.line((a[0] + ux * t, a[1] + uy * t), (a[0] + ux * e, a[1] + uy * e), w=w)
            t += seg
            k += 1


def scene_d(text_mode="text", explode=False, rows=45, cols=4, tees=12, seed=7, dash="segments", look="std") -> Doc:
    """look="fine"：另一种常见的画法——线一样细、符号只有一个半字高、接头画粗圆环、交叉处横线断开、
    手动阀涂黑、管头是带代号的圆圈、位号不带横杠用等宽字体。走线和 look="std" 完全是同一套。"""
    import random
    rnd = random.Random(seed)
    fine = look == "fine"
    if fine:
        st = Style("fine", pipe_w=0.5, sym_w=0.5, thin_w=0.35, dots=True, junction="ring", breaks=True, stroke="merged",
                   actuator="square", pump_base=False, tag_size=6, label_size=6, terminal="circle", sym_scale=0.55)
        d = Doc(st, "sample_E_fine", "outline-mono" if text_mode == "outline" else text_mode, explode)
    else:
        st = Style("pid", pipe_w=0.9, sym_w=0.5, thin_w=0.35, dots=True, stroke="polyline", actuator="dome",
                   pump_base=False, tag_size=6, label_size=6, terminal="opc")
        d = Doc(st, "sample_D_dense", text_mode, explode)
    SP, RH, BG, M = 5.0, 34.0, 32.0, 32.0            # 管间距、行距、区块之间多留的空、走线区离设备列的距离
    nblk = 3
    per = rows // nblk
    gw = 2 * M + (2 * rows + 2 * tees - 1) * SP
    X0, Y0 = 150.0, 110.0
    W = X0 + (cols - 1) * gw + 150
    H = Y0 + rows * RH + nblk * BG + 60
    s = d.sheet("DENSE-001", size=(W, H))
    s.regions = []
    s.rect(20, 20, W - 20, H - 20, w=1.2)
    cx = [X0 + i * gw for i in range(cols)]
    blk = [min(j // per, nblk - 1) for j in range(rows)]
    cy = [Y0 + j * RH + blk[j] * BG for j in range(rows)]
    last = {max(j for j in range(rows) if blk[j] == b) for b in range(nblk)}
    kinds = ["av", "av", "av", "mv", "valve", "cv", "fs", "pump", "heater"]
    pre = {"av": "AV", "mv": "MV", "valve": "HV", "cv": "CV", "fs": "FS", "pump": "P", "heater": "H"}
    cnt = {}
    dev = {}
    for i in range(cols):
        for j in range(rows):
            k = rnd.choice(kinds)
            cnt[k] = cnt.get(k, 0) + 1
            opt = {"fill": st.fg} if fine and k == "mv" else {}
            dev[i, j] = s.add(k, f"{pre[k]}{'' if fine else '-'}{(i + 1) * 1000 + cnt[k]}", cx[i], cy[j], **opt)
    for j in range(rows):
        s.run(s.add("source", None, cx[0] - 40, cy[j], label=f"S{j + 1}" if fine else f"UT-{j + 1:03d}"), dev[0, j])
        s.run(dev[cols - 1, j], s.add("sink", None, cx[-1] + 40, cy[j], label=f"D{j + 1}" if fine else f"DR-{j + 1:03d}"))

    for g in range(cols - 1):
        gx = cx[g] + M
        lane = [gx + k * SP for k in range(2 * rows + 2 * tees)]
        tee_l, out_l = lane[:tees], lane[tees:tees + rows]
        in_l, mrg_l = lane[tees + rows:tees + 2 * rows], lane[tees + 2 * rows:]
        rnd.shuffle(tee_l); rnd.shuffle(out_l); rnd.shuffle(in_l); rnd.shuffle(mrg_l)
        slots = []
        for j in range(rows - 1):
            offs = (9, 14, 27.5, 40, 46, 52, 58) if j in last else (9, 14, 19, 24)
            slots += [cy[j] + o for o in offs]
        rnd.shuffle(slots)
        perm = list(range(rows))
        rnd.shuffle(perm)                         # 第 j 行的出口接到下一列的第 perm[j] 行
        tj = {}                                   # 行 -> 这一行出线上的三通
        mj = {}                                   # 行 -> 这一行进线上的三通
        branches = []
        for k in range(tees):
            a, b = rnd.randrange(rows), rnd.randrange(rows)
            j1, j2 = s.J(tee_l[k], cy[a]), s.J(mrg_l[k], cy[b])
            tj.setdefault(a, []).append(j1)
            mj.setdefault(b, []).append(j2)
            branches.append((j1, j2))
        for j in range(rows):
            t = perm[j]
            xl, xr, ym = out_l[j], in_l[t], slots.pop()
            seq = [dev[g, j]] + sorted(tj.get(j, []), key=lambda c: c.x)
            seq += [(xl, cy[j]), (xl, ym), (xr, ym), (xr, cy[t])]
            seq += sorted(mj.get(t, []), key=lambda c: c.x) + [dev[g + 1, t]]
            s.run(*seq)
        for j1, j2 in branches:
            ym = slots.pop()
            s.run(j1, (j1.x, ym), (j2.x, ym), j2)

    # 点划线框：每列每个区块一个小框，中间两列的每个区块再套一个大框
    def members(i0, i1, b):
        return [dev[i, j].id for i in range(i0, i1 + 1) for j in range(rows) if blk[j] == b]

    for b in range(nblk):
        js = [j for j in range(rows) if blk[j] == b]
        top, bot = cy[js[0]], cy[js[-1]]
        for i in range(cols):
            name = f"UNIT {chr(65 + i)}{b + 1}"
            box = (cx[i] - 19, top - 27, cx[i] + 19, bot + 15.7)
            chain_rect(s, *box, mode=dash)
            s.text(box[0] + 2, top - 21.5, name, 6, "l")
            s.regions.append({"name": name, "page": s.index, "bbox": list(box), "members": members(i, i, b)})
        if cols >= 4:
            name = f"SYSTEM {b + 1}"
            box = (cx[1] - 26, top - 32, cx[2] + 26, bot + 21)
            chain_rect(s, *box, mode=dash)
            s.text(box[0] + 2, top - 38.5, name, 6, "l")
            s.regions.append({"name": name, "page": s.index, "bbox": list(box), "members": members(1, 2, b)})
    return d


def scene_e(text_mode="text", explode=False, **k) -> Doc:
    return scene_d(text_mode, explode, rows=30, cols=4, tees=8, seed=11, look="fine", **k)


SCENES = {"A_hmi": scene_a, "B_pfd": scene_b, "C_pid": scene_c, "D_dense": scene_d, "E_fine": scene_e}

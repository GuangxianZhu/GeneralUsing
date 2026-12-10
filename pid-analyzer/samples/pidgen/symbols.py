"""pidgen.symbols — 符号库。

每个符号在局部坐标里画：流向沿 +x，原点是符号中心，执行器在 -y 一侧。
SYMBOLS[kind] = {"ports": f(comp)->{名: (lx, ly, 朝向)}, "bbox": f(comp)->(x0,y0,x1,y1), "draw": f(g, comp, style)}
"""
from __future__ import annotations

import math

SIDE = {"n": (0, -1), "s": (0, 1), "e": (1, 0), "w": (-1, 0)}


def _inline(half):
    return lambda c: {"a": (-half, 0, "w"), "b": (half, 0, "e")}


def _box(x0, y0, x1, y1):
    return lambda c: (x0, y0, x1, y1)


# ---------------- 阀 ----------------
def _bowtie(g, c, st):
    f = c.opt.get("fill", st.valve_fill)
    g.poly([(-8, -5), (-8, 5), (0, 0)], fill=f)
    g.poly([(8, -5), (8, 5), (0, 0)], fill=f)


def _actuator(g, c, st):
    g.line((0, 0), (0, -8))
    if st.actuator == "square":
        g.rect(-4, -16, 4, -8, fill=c.opt.get("act_fill", st.act_fill))
    else:
        g.path([("m", (-6, -8)), ("c", (-6, -16), (6, -16), (6, -8)), ("l", (-6, -8))], close=True)


def d_valve(g, c, st):
    _bowtie(g, c, st)


def d_av(g, c, st):
    _bowtie(g, c, st)
    _actuator(g, c, st)


def d_mv(g, c, st):
    _bowtie(g, c, st)
    g.line((0, 0), (0, -7))
    g.line((-4, -7), (4, -7))


def d_cv(g, c, st):
    g.poly([(-6, -5), (-6, 5), (6, 0)], fill=st.fg if c.opt.get("solid", True) else None)
    g.line((6, -5), (6, 5))


def d_v3(g, c, st):
    _bowtie(g, c, st)
    g.poly([(-5, 8), (5, 8), (0, 0)], fill=c.opt.get("fill", st.valve_fill))
    if c.opt.get("act", True):
        _actuator(g, c, st)


def d_reg(g, c, st):
    _bowtie(g, c, st)
    g.line((0, 0), (0, -8))
    g.path([("m", (-6, -8)), ("c", (-6, -16), (6, -16), (6, -8)), ("l", (-6, -8))], close=True)
    g.poly([(5, -11), (11, -11), (11, -4)], close=False)


# ---------------- 机器和容器 ----------------
def d_pump(g, c, st):
    g.circle((0, 0), 9)
    g.line((-2.5, -8.6), (9, 0))
    g.line((-2.5, 8.6), (9, 0))
    if c.opt.get("base", st.pump_base) and c.rot in (0, 180):
        g.line((-6, 6.8), (-9, 13))
        g.line((6, 6.8), (9, 13))
        g.line((-11.5, 13), (11.5, 13))


def b_pump(c):
    base = c.opt.get("base", c.sheet.style.pump_base) and c.rot in (0, 180)
    return (-9, -9, 9, 13 if base else 9)


def d_filter(g, c, st):
    g.rect(-7, -12, 7, 12)
    g.line((-7, 12), (7, -12), dashes="[2 2] 0", w=st.thin_w)


def d_heater(g, c, st):
    g.rect(-14, -7, 14, 7)
    g.poly([(-10, 0), (-6, -4), (-2, 4), (2, -4), (6, 4), (10, 0)], close=False)


def d_hx(g, c, st):
    g.circle((0, 0), 10)
    g.poly([(-15, 7), (-5, 7), (5, -7), (15, -7)], close=False)
    g.poly([(15, -7), (10.5, -9.3), (10.5, -4.7)], fill=st.fg, color=False)


def d_fs(g, c, st):
    g.rect(-9, -5, 9, 5)
    g.poly([(-3, 3), (3, 3), (0, -3)])


def d_inst(g, c, st):
    g.circle((0, 0), 8)
    if c.opt.get("dcs"):
        g.rect(-8, -8, 8, 8)
    num = str(c.opt["num"])
    g.text((0, -2.7), c.opt["func"], 5, "c", st.tag)
    g.text((0, 3.3), num, 5 if len(num) <= 3 else 4, "c", st.tag)


def p_tank(c):
    w, h = c.opt["w"], c.opt["h"]
    ports = {}
    ow, oh = c.opt.get("of_w"), c.opt.get("of_h")
    if ow:
        ports["ofl"] = (-w / 2 - ow / 2, oh / 2, "s")
        ports["ofr"] = (w / 2 + ow / 2, oh / 2, "s")
    return ports


def b_tank(c):
    w, h = c.opt["w"], c.opt["h"]
    ow = c.opt.get("of_w", 0)
    return (-w / 2 - ow, -h / 2, w / 2 + ow, h / 2)


def d_tank(g, c, st):
    w, h = c.opt["w"], c.opt["h"]
    if c.opt.get("closed", True):
        g.rect(-w / 2, -h / 2, w / 2, h / 2)
    else:
        g.poly([(-w / 2, -h / 2), (-w / 2, h / 2), (w / 2, h / 2), (w / 2, -h / 2)], close=False)
    if c.opt.get("level", True):
        ly = -h / 2 + c.opt.get("level_dy", 14)
        g.line((-w / 2, ly), (w / 2, ly), dashes="[3 2] 0", w=st.thin_w)
    ow, oh = c.opt.get("of_w"), c.opt.get("of_h")
    if ow:
        g.poly([(-w / 2 - ow, -oh / 2), (-w / 2 - ow, oh / 2), (-w / 2, oh / 2)], close=False)
        g.poly([(w / 2 + ow, -oh / 2), (w / 2 + ow, oh / 2), (w / 2, oh / 2)], close=False)


def p_vessel(c):
    h = c.opt["h"]
    return {"top": (0, -h / 2, "n"), "bottom": (0, h / 2, "s")}


def d_vessel(g, c, st):
    w, h = c.opt["w"], c.opt["h"]
    cap = w * 0.38
    t, b = -h / 2 + cap, h / 2 - cap
    g.path([("m", (-w / 2, t)), ("c", (-w / 2, t - cap * 4 / 3), (w / 2, t - cap * 4 / 3), (w / 2, t)),
            ("l", (w / 2, b)), ("c", (w / 2, b + cap * 4 / 3), (-w / 2, b + cap * 4 / 3), (-w / 2, b))], close=True)
    inner = c.opt.get("internals")
    if inner == "x":
        g.line((-w / 2, t + 6), (w / 2, t + 6), w=st.thin_w)
        g.line((-w / 2, b - 6), (w / 2, b - 6), w=st.thin_w)
        g.line((-w / 2, t + 6), (w / 2, b - 6), w=st.thin_w)
        g.line((w / 2, t + 6), (-w / 2, b - 6), w=st.thin_w)
    elif inner == "trays":
        n = int((b - t) // 14)
        for i in range(1, n):
            y = t + i * (b - t) / n
            g.line((-w / 2 + 2, y), (w / 2 - 2, y), dashes="[2 2] 0", w=st.thin_w)


def d_drum(g, c, st):
    w, h = c.opt["w"], c.opt["h"]
    cap = h * 0.38
    l, r = -w / 2 + cap, w / 2 - cap
    g.path([("m", (l, -h / 2)), ("l", (r, -h / 2)),
            ("c", (r + cap * 4 / 3, -h / 2), (r + cap * 4 / 3, h / 2), (r, h / 2)),
            ("l", (l, h / 2)), ("c", (l - cap * 4 / 3, h / 2), (l - cap * 4 / 3, -h / 2), (l, -h / 2))], close=True)


def d_bottle(g, c, st):
    g.rect(-8, -14, 8, 16)
    g.rect(-3, -20, 3, -14)
    if c.opt.get("letter"):
        g.text((0, 2), c.opt["letter"], 7, "c")


# ---------------- 源、汇、跨页连接符 ----------------
def _anchor(d):
    if d[0] > 0.5:
        return "l"
    if d[0] < -0.5:
        return "r"
    return "c"


def _shape(c):
    return c.opt.get("shape") or c.sheet.style.terminal


def p_source(c):
    return {"o": (0, 0, "e")}


def p_sink(c):
    return {"i": (0, 0, "w")}


CIRCLE_R = 8.0                                                 # 圆圈管头的半径（页面单位，不跟符号缩放）


def _cr(c):
    return CIRCLE_R / c.sheet.style.sym_scale


def b_source(c):
    s = _shape(c)
    if s == "circle":
        return (-2 * _cr(c), -_cr(c), 0, _cr(c))
    return {"text": (-14, -3, 0, 3), "half": (-18, -9, 0, 9), "opc": (-52, -9, 0, 9)}[s]


def b_sink(c):
    s = _shape(c)
    if s == "circle":
        return (0, -_cr(c), 2 * _cr(c), _cr(c))
    return {"text": (0, -3, 14, 3), "half": (0, -9, 18, 9), "opc": (0, -9, 52, 9)}[s]


def _half(g, st, cx, filled_left):
    g.circle((cx, 0), 9)
    pts = []
    for i in range(13):
        a = math.pi / 2 + math.pi * i / 12
        x = math.cos(a) * 9 * (1 if filled_left else -1)
        pts.append((cx + x, math.sin(a) * 9))
    g.poly(pts, fill=st.fg, color=False)


def d_source(g, c, st):
    s, label = _shape(c), c.opt.get("label", "")
    if s == "circle":
        g.circle((-_cr(c), 0), _cr(c))
        g.text((-_cr(c), 0), label, st.tag_size, "c")
    elif s == "text":
        g.line((-14, 0), (-6, 0), w=st.pipe_w, color=st.pipe)
        g.poly([(-7, -3), (-7, 3), (0, 0)], fill=st.pipe, color=False)
        d = g.dir(-1, 0)
        off = 18 if abs(d[0]) > 0.5 else 22
        g.text((-off, 0), label, st.label_size + 1, _anchor(d))
    elif s == "half":
        _half(g, st, -9, True)
        x, y = g.P((-9, 0))
        g.s.text(x, y - 17, label, st.label_size + 1, "c")
    else:
        g.poly([(0, 0), (-9, -9), (-52, -9), (-52, 9), (-9, 9)])
        g.text((-30, -3.2), label, 5.5, "c")
        if c.opt.get("sub"):
            g.text((-30, 3.8), c.opt["sub"], 5.5, "c")


def d_sink(g, c, st):
    s, label = _shape(c), c.opt.get("label", "")
    if s == "circle":
        g.circle((_cr(c), 0), _cr(c))
        g.text((_cr(c), 0), label, st.tag_size, "c")
    elif s == "text":
        g.line((0, 0), (8, 0), w=st.pipe_w, color=st.pipe)
        g.poly([(8, -3), (8, 3), (14, 0)], fill=st.pipe, color=False)
        d = g.dir(1, 0)
        off = 18 if abs(d[0]) > 0.5 else 22
        g.text((off, 0), label, st.label_size + 1, _anchor(d))
    elif s == "half":
        _half(g, st, 9, False)
        x, y = g.P((9, 0))
        g.s.text(x, y - 17, label, st.label_size + 1, "c")
    else:
        g.poly([(0, -9), (43, -9), (52, 0), (43, 9), (0, 9)])
        g.text((23, -3.2), label, 5.5, "c")
        if c.opt.get("sub"):
            g.text((23, 3.8), c.opt["sub"], 5.5, "c")


def _none(g, c, st):
    pass


SYMBOLS = {
    "junction": {"ports": lambda c: {"c": (0, 0, None)}, "bbox": _box(0, 0, 0, 0), "draw": _none},
    "valve": {"ports": _inline(8), "bbox": _box(-8, -5, 8, 5), "draw": d_valve},
    "av": {"ports": lambda c: {"a": (-8, 0, "w"), "b": (8, 0, "e"), "act": (0, -16, "n")},
           "bbox": _box(-8, -16, 8, 5), "draw": d_av},
    "mv": {"ports": _inline(8), "bbox": _box(-8, -7, 8, 5), "draw": d_mv},
    "cv": {"ports": _inline(6), "bbox": _box(-6, -5, 6, 5), "draw": d_cv},
    "v3": {"ports": lambda c: {"a": (-8, 0, "w"), "b": (8, 0, "e"), "c": (0, 8, "s")},
           "bbox": _box(-8, -16, 8, 8), "draw": d_v3},
    "reg": {"ports": _inline(8), "bbox": _box(-8, -14, 11, 5), "draw": d_reg},
    "pump": {"ports": _inline(9), "bbox": b_pump, "draw": d_pump},
    "filter": {"ports": lambda c: {"a": (-7, 0, "w"), "b": (7, 0, "e"), "top": (0, -12, "n"), "bottom": (0, 12, "s")},
               "bbox": _box(-7, -12, 7, 12), "draw": d_filter},
    "heater": {"ports": lambda c: {"a": (-14, 0, "w"), "b": (14, 0, "e"), "sig": (0, -7, "n")},
               "bbox": _box(-14, -7, 14, 7), "draw": d_heater},
    "hx": {"ports": _inline(10), "bbox": _box(-15, -10, 15, 10), "draw": d_hx},
    "fs": {"ports": lambda c: {"a": (-9, 0, "w"), "b": (9, 0, "e"), "sig": (0, -5, "n")},
           "bbox": _box(-9, -5, 9, 5), "draw": d_fs},
    "inst": {"ports": lambda c: {"n": (0, -8, "n"), "s": (0, 8, "s"), "e": (8, 0, "e"), "w": (-8, 0, "w")},
             "bbox": _box(-8, -8, 8, 8), "draw": d_inst, "notag": True,
             "truth_tag": lambda c: f"{c.opt['func']}-{c.opt['num']}"},
    "tank": {"ports": p_tank, "bbox": b_tank, "draw": d_tank, "notag": True},
    "vessel": {"ports": p_vessel, "bbox": lambda c: (-c.opt["w"] / 2, -c.opt["h"] / 2, c.opt["w"] / 2, c.opt["h"] / 2),
               "draw": d_vessel, "notag": True},
    "column": {"ports": p_vessel, "bbox": lambda c: (-c.opt["w"] / 2, -c.opt["h"] / 2, c.opt["w"] / 2, c.opt["h"] / 2),
               "draw": d_vessel, "notag": True},
    "drum": {"ports": lambda c: {}, "bbox": lambda c: (-c.opt["w"] / 2, -c.opt["h"] / 2, c.opt["w"] / 2, c.opt["h"] / 2),
             "draw": d_drum, "notag": True},
    "bottle": {"ports": lambda c: {"top": (0, -20, "n"), "bottom": (0, 16, "s")},
               "bbox": _box(-8, -20, 8, 16), "draw": d_bottle, "notag": True},
    "source": {"ports": p_source, "bbox": b_source, "draw": d_source, "notag": True},
    "sink": {"ports": p_sink, "bbox": b_sink, "draw": d_sink, "notag": True},
}

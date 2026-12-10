"""pidgen.core — 矢量配管计装图样图生成器（带标准答案）。

用法见 scenes.py。坐标单位是 PDF 点，原点在左上角。
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import pymupdf

from .symbols import SYMBOLS, SIDE

A3 = (1191.0, 842.0)
EPS = 0.01
PIPING = ("process", "minor")
ARROW_TARGETS = {"tank", "vessel", "drum", "column", "hx", "heater", "sink", "bottle"}

_FONTS: dict[str, pymupdf.Font] = {}


def font_for(s: str) -> pymupdf.Font:
    key = "helv" if all(ord(ch) < 128 for ch in s) else "japan"
    if key not in _FONTS:
        _FONTS[key] = pymupdf.Font(key)
    return _FONTS[key]


@dataclass
class Style:
    name: str
    bg: tuple | None = None
    fg: tuple = (0, 0, 0)
    pipe: tuple | None = None
    pipe_w: float = 1.0
    sym_w: float = 0.7
    thin_w: float = 0.45
    text: tuple | None = None
    tag: tuple | None = None
    tag_size: float = 6.5
    label_size: float = 7.0
    valve_fill: tuple | None = None
    act_fill: tuple | None = None
    actuator: str = "square"      # square | dome
    dots: bool = False            # 接头画实心圆点
    hops: bool = False            # 不相连的交叉画跨线弧
    arrows: bool = False          # 管线进设备处画箭头
    stroke: str = "merged"        # merged: 共线线段合并成长线; polyline: 每段走线一条折线
    signal_dash: str = "[4 3] 0"
    pump_base: bool = False
    terminal: str = "text"        # text | half | opc | circle
    sym_scale: float = 1.0        # 符号整体缩放（字不跟着缩）：<1 时符号相对文字更小
    junction: str = "dot"         # dots=True 时接头的画法：dot 实心圆点 | ring 粗圆环
    breaks: bool = False          # 不相连的交叉：横线在交叉处断开一小段（stroke=merged 时有效）

    def __post_init__(self):
        self.pipe = self.pipe or self.fg
        self.text = self.text or self.fg
        self.tag = self.tag or self.fg


class Port:
    __slots__ = ("comp", "name", "x", "y", "d")

    def __init__(self, comp, name, x, y, d):
        self.comp, self.name, self.x, self.y, self.d = comp, name, x, y, d

    @property
    def xy(self):
        return (self.x, self.y)


class Comp:
    def __init__(self, sheet, kind, tag, x, y, rot, flip, cid, opt):
        self.sheet, self.kind, self.tag = sheet, kind, tag
        self.x, self.y, self.rot = float(x), float(y), rot
        self.flip = (rot in (180, 270)) if flip is None else flip
        self.id, self.opt = cid, opt
        self.sym = SYMBOLS[kind]
        self.ports: dict[str, Port] = {}
        for name, (lx, ly, side) in self.sym["ports"](self).items():
            self.port(name, lx, ly, side)

    def tfv(self, dx, dy):
        if self.flip:
            dy = -dy
        r = self.rot
        if r == 0:
            return (dx, dy)
        if r == 90:
            return (-dy, dx)
        if r == 180:
            return (-dx, -dy)
        if r == 270:
            return (dy, -dx)
        raise ValueError(r)

    def tf(self, lx, ly):
        k = self.sheet.style.sym_scale
        dx, dy = self.tfv(lx * k, ly * k)
        return (self.x + dx, self.y + dy)

    def port(self, name, lx, ly, side=None):
        d = self.tfv(*SIDE[side]) if side else None
        x, y = self.tf(lx, ly)
        p = Port(self, name, x, y, d)
        self.ports[name] = p
        return p

    def __getitem__(self, name):
        return self.ports[name]

    @property
    def bbox(self):
        x0, y0, x1, y1 = self.sym["bbox"](self)
        pts = [self.tf(x0, y0), self.tf(x1, y1), self.tf(x0, y1), self.tf(x1, y0)]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))


@dataclass
class Pipe:
    id: str
    a: Port
    b: Port
    pts: list
    kind: str
    run: int
    arrow: bool

    @property
    def segs(self):
        return [(self.pts[i], self.pts[i + 1]) for i in range(len(self.pts) - 1)]


def _axis(d):
    if d is None:
        return None
    return "h" if abs(d[0]) > abs(d[1]) else "v"


def _aligned(a, b):
    return abs(a[0] - b[0]) < EPS or abs(a[1] - b[1]) < EPS


def _simplify(pts):
    out = []
    for p in pts:
        if out and abs(out[-1][0] - p[0]) < EPS and abs(out[-1][1] - p[1]) < EPS:
            continue
        out.append((float(p[0]), float(p[1])))
    i = 1
    while i < len(out) - 1:
        a, b, c = out[i - 1], out[i], out[i + 1]
        if (abs(a[0] - b[0]) < EPS and abs(b[0] - c[0]) < EPS) or (
            abs(a[1] - b[1]) < EPS and abs(b[1] - c[1]) < EPS
        ):
            del out[i]
        else:
            i += 1
    return out


class G:
    """符号绘制上下文：局部坐标 → 页面坐标。"""

    def __init__(self, sheet, comp, layer=2):
        self.s, self.c, self.layer = sheet, comp, layer

    def P(self, pt):
        return self.c.tf(*pt)

    def path(self, items, **k):
        out = []
        for it in items:
            out.append((it[0],) + tuple(self.P(p) for p in it[1:]))
        self.s.path(out, layer=self.layer, **k)

    def line(self, a, b, **k):
        self.path([("m", a), ("l", b)], **k)

    def poly(self, pts, close=True, **k):
        self.path([("m", pts[0])] + [("l", p) for p in pts[1:]], close=close, **k)

    def rect(self, x0, y0, x1, y1, **k):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], **k)

    def circle(self, c, r, **k):
        self.s.circle(self.P(c), r * self.s.style.sym_scale, layer=self.layer, **k)

    def text(self, lpt, s, size=None, anchor="c", color=None):
        x, y = self.P(lpt)
        self.s.text(x, y, s, size, anchor, color)

    def dir(self, dx, dy):
        return self.c.tfv(dx, dy)


class Sheet:
    def __init__(self, doc, index, name, size=A3):
        self.doc, self.index, self.name = doc, index, name
        self.w, self.h = size
        self.style: Style = doc.style
        self.comps: list[Comp] = []
        self.pipes: list[Pipe] = []
        self.nruns = 0
        self.ops = {i: [] for i in range(5)}
        self.texts = []
        self.warnings: list[str] = []
        self.ncross = 0

    # ---------- 基本图元（页面坐标） ----------
    def path(self, items, close=False, fill=None, color=None, w=None, dashes=None, layer=0):
        st = self.style
        col = st.fg if color is None else (None if color is False else color)
        self.ops[layer].append(("path", items, close, fill, col, w or st.sym_w, dashes))

    def line(self, a, b, **k):
        self.path([("m", a), ("l", b)], **k)

    def poly(self, pts, close=True, **k):
        self.path([("m", pts[0])] + [("l", p) for p in pts[1:]], close=close, **k)

    def rect(self, x0, y0, x1, y1, **k):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], **k)

    def circle(self, c, r, fill=None, color=None, w=None, layer=0):
        st = self.style
        col = st.fg if color is None else (None if color is False else color)
        self.ops[layer].append(("circle", c, r, fill, col, w or st.sym_w))

    def text(self, x, y, s, size=None, anchor="l", color=None, rotate=0):
        st = self.style
        self.texts.append((x, y, s, size or st.label_size, anchor, color or st.text, rotate))

    # ---------- 元件和管线 ----------
    def add(self, kind, tag=None, x=0, y=0, rot=0, flip=None, id=None, **opt) -> Comp:
        cid = self.doc.new_id(kind, id or tag)
        c = Comp(self, kind, tag, x, y, rot, flip, cid, opt)
        self.comps.append(c)
        return c

    def J(self, x, y) -> Comp:
        return self.add("junction", None, x, y)

    def stream(self, x, y, n):
        """PFD 的流股号菱形，盖在管线上，不是节点。"""
        r = 9
        fill = self.style.bg or (1, 1, 1)
        self.poly([(x - r, y), (x, y - r), (x + r, y), (x, y + r)], fill=fill, layer=3)
        self.text(x, y, str(n), 7, "c")

    def run(self, *items, kind="process", arrow=None):
        """按顺序把端口、元件、接头连起来。元组是拐点，字符串是走线提示（hv / vh / hvh@x / vhv@y）。"""
        seq, wps, hint = [], [], None
        for it in items:
            if isinstance(it, str):
                hint = it
                continue
            if isinstance(it, tuple):
                wps.append((float(it[0]), float(it[1])))
                continue
            if isinstance(it, Comp):
                if it.kind == "junction":
                    ein = eout = it.ports["c"]
                elif "a" in it.ports and "b" in it.ports:
                    ein, eout = it.ports["a"], it.ports["b"]
                elif len(it.ports) == 1:
                    ein = eout = next(iter(it.ports.values()))
                else:
                    raise ValueError(f"{it.id}: 需要指定端口")
            elif isinstance(it, Port):
                ein = eout = it
            else:
                raise TypeError(it)
            seq.append((ein, eout, wps, hint))
            wps, hint = [], None
        rid = self.nruns
        self.nruns += 1
        made = []
        for i in range(1, len(seq)):
            p, (q, _, w_, h_) = seq[i - 1][1], seq[i]
            pts = self._route(p, q, w_, h_)
            ar = arrow
            if ar is None:
                ar = self.style.arrows and kind in PIPING and q.comp.kind in ARROW_TARGETS
            pipe = Pipe(f"L{self.index + 1}-{len(self.pipes) + 1:03d}", p, q, pts, kind, rid, bool(ar))
            self._check_ends(pipe)
            self.pipes.append(pipe)
            made.append(pipe)
        return made

    def _route(self, p, q, wps, hint):
        pts = [p.xy] + wps + [q.xy]
        ax, bx = _axis(p.d), _axis(q.d)
        if not wps and not _aligned(p.xy, q.xy):
            mid = None
            form = None
            if hint:
                form, _, m = hint.partition("@")
                mid = float(m) if m else None
            if form is None:
                if ax == "h" and bx == "h":
                    form = "hvh"
                elif ax == "v" and bx == "v":
                    form = "vhv"
                elif ax == "h" or bx == "v":
                    form = "hv"
                elif ax == "v" or bx == "h":
                    form = "vh"
                else:
                    form = "hv"
            if form == "hv":
                pts = [p.xy, (q.x, p.y), q.xy]
            elif form == "vh":
                pts = [p.xy, (p.x, q.y), q.xy]
            elif form == "hvh":
                mx = (p.x + q.x) / 2 if mid is None else mid
                pts = [p.xy, (mx, p.y), (mx, q.y), q.xy]
            elif form == "vhv":
                my = (p.y + q.y) / 2 if mid is None else mid
                pts = [p.xy, (p.x, my), (q.x, my), q.xy]
            else:
                raise ValueError(hint)
        elif wps:
            out = [pts[0]]
            for i in range(1, len(pts)):
                a, b = out[-1], pts[i]
                if not _aligned(a, b):
                    if hint in ("hv", "vh"):
                        f = hint
                    elif i == 1 and ax:
                        f = "hv" if ax == "h" else "vh"
                    elif i == len(pts) - 1 and bx:
                        f = "vh" if bx == "h" else "hv"
                    else:
                        f = "hv"
                    out.append((b[0], a[1]) if f == "hv" else (a[0], b[1]))
                out.append(b)
            pts = out
        return _simplify(pts)

    def _check_ends(self, pipe):
        pts = pipe.pts
        if len(pts) < 2:
            self.warnings.append(f"{pipe.id}: 零长度管线 {pipe.a.comp.id}->{pipe.b.comp.id}")
            return
        for port, a, b, sign in ((pipe.a, pts[0], pts[1], 1), (pipe.b, pts[-1], pts[-2], 1)):
            if port.d is None:
                continue
            v = (b[0] - a[0], b[1] - a[1])
            if (v[0] * port.d[0] + v[1] * port.d[1]) * sign <= 0:
                self.warnings.append(f"{pipe.id}: 从 {port.comp.id}.{port.name} 的出线方向不对")

    # ---------- 校验 ----------
    def check(self):
        w = self.warnings
        st = self.style
        jxy = {(round(c.x, 1), round(c.y, 1)) for c in self.comps if c.kind == "junction"}
        segs = []
        for p in self.pipes:
            if p.kind not in PIPING:
                continue
            for a, b in p.segs:
                segs.append((p, a, b))
        # 走线穿过别的元件
        for p, a, b in segs:
            for c in self.comps:
                if c.kind == "junction" or c is p.a.comp or c is p.b.comp:
                    continue
                x0, y0, x1, y1 = c.bbox
                x0, y0, x1, y1 = x0 + 0.5, y0 + 0.5, x1 - 0.5, y1 - 0.5
                sx0, sx1 = sorted((a[0], b[0]))
                sy0, sy1 = sorted((a[1], b[1]))
                if sx1 >= x0 and sx0 <= x1 and sy1 >= y0 and sy0 <= y1:
                    w.append(f"{p.id}: 穿过元件 {c.id}")
        # 端点或拐点压在别的线上却没有接头；共线重叠
        for i, (p, a, b) in enumerate(segs):
            for q, c, d in segs[i + 1:]:
                if q is p:
                    continue
                for pt in (a, b):
                    if _on_seg(pt, c, d) and (round(pt[0], 1), round(pt[1], 1)) not in jxy:
                        w.append(f"{p.id}/{q.id}: 点 {pt} 压线但没有接头")
                for pt in (c, d):
                    if _on_seg(pt, a, b) and (round(pt[0], 1), round(pt[1], 1)) not in jxy:
                        w.append(f"{q.id}/{p.id}: 点 {pt} 压线但没有接头")
                if _overlap(a, b, c, d) > 0.5:
                    w.append(f"{p.id}/{q.id}: 共线重叠")
        # 四通接头没有圆点时分不清
        if not st.dots:
            deg = {}
            for p in self.pipes:
                if p.kind in PIPING:
                    for port in (p.a, p.b):
                        if port.comp.kind == "junction":
                            deg[port.comp.id] = deg.get(port.comp.id, 0) + 1
            for k, v in deg.items():
                if v >= 4:
                    w.append(f"{k}: 四通接头但画风没有圆点")
        # 元件互相重叠
        cs = [c for c in self.comps if c.kind != "junction"]
        for i, c in enumerate(cs):
            for d in cs[i + 1:]:
                a, b = c.bbox, d.bbox
                if a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5:
                    w.append(f"元件重叠: {c.id} / {d.id}")
        return w

    # ---------- 渲染 ----------
    def _symbol_ops(self):
        st = self.style
        deg = {}
        for p in self.pipes:
            for port in (p.a, p.b):
                deg[port.comp.id] = deg.get(port.comp.id, 0) + 1
        for c in self.comps:
            if c.kind == "junction":
                if st.dots and deg.get(c.id, 0) >= 3:
                    if st.junction == "ring":
                        self.circle((c.x, c.y), 1.9, fill=st.bg or (1, 1, 1), color=st.pipe, w=1.9, layer=3)
                    else:
                        self.circle((c.x, c.y), 1.9, fill=st.pipe, color=False, layer=3)
                continue
            c.sym["draw"](G(self, c), c, st)
            self._tag(c)

    def _tag(self, c):
        if not c.tag or c.sym.get("notag"):
            return
        st = self.style
        x0, y0, x1, y1 = c.bbox
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        pos = c.opt.get("tagpos") or ("s" if c.rot in (0, 180) else "w")
        sz, g = st.tag_size, 3
        rot = c.opt.get("tagrot", 0)
        if isinstance(pos, tuple):
            self.text(c.x + pos[0], c.y + pos[1], c.tag, sz, pos[2] if len(pos) > 2 else "c", st.tag, rot)
        elif pos == "n":
            self.text(cx, y0 - g - sz * 0.4, c.tag, sz, "c", st.tag, rot)
        elif pos == "s":
            self.text(cx, y1 + g + sz * 0.4, c.tag, sz, "c", st.tag, rot)
        elif pos == "e":
            self.text(x1 + g, cy, c.tag, sz, "l", st.tag, rot)
        elif pos == "w":
            self.text(x0 - g, cy, c.tag, sz, "r", st.tag, rot)

    def _pipe_ops(self):
        st = self.style
        width = {"process": st.pipe_w, "minor": st.pipe_w * 0.6, "tap": st.thin_w, "signal": st.thin_w}
        jxy = {(round(c.x, 1), round(c.y, 1)) for c in self.comps if c.kind == "junction"}
        merged = {}
        for kind in PIPING:
            segs = [s for p in self.pipes if p.kind == kind for s in p.segs]
            merged[kind] = _merge(segs)
        all_h = [h for k in PIPING for h in merged[k][0]]
        all_v = [v for k in PIPING for v in merged[k][1]]
        # 交叉点（不相连）
        cross = {}
        for (y, x1, x2) in all_h:
            for (x, y1, y2) in all_v:
                if x1 + EPS < x < x2 - EPS and y1 + EPS < y < y2 - EPS:
                    if (round(x, 1), round(y, 1)) in jxy:
                        continue
                    cross.setdefault((y, x1, x2), []).append(x)
        self.ncross = sum(len(v) for v in cross.values())
        self.crossings = [(x, y) for (y, _, _), xs in cross.items() for x in xs]

        if st.stroke == "merged":
            for kind in PIPING:
                hs, vs = merged[kind]
                w = width[kind]
                for (x, y1, y2) in vs:
                    self.line((x, y1), (x, y2), color=st.pipe, w=w, layer=1)
                for (y, x1, x2) in hs:
                    cuts = sorted(cross.get((y, x1, x2), [])) if (st.hops or st.breaks) else []
                    r, cur = (2.6 if st.breaks else 4.0), x1
                    for cx in cuts:
                        if cx - r > cur:
                            self.line((cur, y), (cx - r, y), color=st.pipe, w=w, layer=1)
                        if not st.breaks:
                            self.path([("m", (cx - r, y)), ("c", (cx - r, y - 1.33 * r), (cx + r, y - 1.33 * r), (cx + r, y))],
                                      color=st.pipe, w=w, layer=1)
                        cur = max(cur, cx + r)
                    self.line((cur, y), (x2, y), color=st.pipe, w=w, layer=1)
        else:
            for rid in range(self.nruns):
                ps = [p for p in self.pipes if p.run == rid and p.kind in PIPING]
                chain = None
                for p in ps:
                    if chain and p.a.comp.kind == "junction" and chain[-1] == p.pts[0]:
                        chain += p.pts[1:]
                    else:
                        if chain:
                            self.poly(_simplify(chain), close=False, color=st.pipe, w=width[ps[0].kind], layer=1)
                        chain = list(p.pts)
                if chain:
                    self.poly(_simplify(chain), close=False, color=st.pipe, w=width[ps[0].kind], layer=1)

        for p in self.pipes:
            if p.kind == "tap":
                self.poly(p.pts, close=False, color=st.pipe, w=width["tap"], layer=1)
            elif p.kind == "signal":
                self.poly(p.pts, close=False, color=st.pipe, w=width["signal"], dashes=st.signal_dash, layer=1)
            if p.arrow:
                (x1, y1), (x2, y2) = p.pts[-2], p.pts[-1]
                ln = max(abs(x2 - x1), abs(y2 - y1)) or 1
                ux, uy = (x2 - x1) / ln, (y2 - y1) / ln
                L, Wd = 6.5, 2.4
                bx, by = x2 - ux * L, y2 - uy * L
                self.poly([(x2, y2), (bx - uy * Wd, by + ux * Wd), (bx + uy * Wd, by - ux * Wd)],
                          fill=st.pipe, color=False, layer=3)

    def _text_geom_ops(self):
        from .textgeom import text_paths
        for (x, y, s, size, anchor, color, rot) in self.texts:
            wd, paths = text_paths(s, size, self.doc.text_mode)
            ox = -wd / 2 if anchor == "c" else (-wd if anchor == "r" else 0.0)
            oy = size * 0.35

            def T(p, ox=ox, oy=oy, x=x, y=y, rot=rot):
                lx, ly = ox + p[0], oy + p[1]
                if rot == 0:
                    return (x + lx, y + ly)
                if rot == 90:
                    return (x + ly, y - lx)
                if rot == 270:
                    return (x - ly, y + lx)
                return (x - lx, y - ly)

            for kind, items in paths:
                out = [(it[0],) + tuple(T(p) for p in it[1:]) for it in items]
                if kind == "stroke":
                    self.path(out, color=color, w=max(0.3, size * 0.055), layer=4)
                else:
                    self.path(out, fill=color, color=False, layer=4)
        self.texts = []

    def render(self, page):
        st = self.style
        self._pipe_ops()
        self._symbol_ops()
        if self.doc.text_mode != "text":
            self._text_geom_ops()
        shape = page.new_shape()
        if st.bg is not None:
            shape.draw_rect(page.rect)
            shape.finish(color=None, fill=st.bg)
        for layer in sorted(self.ops):
            for op in self.ops[layer]:
                if op[0] == "path" and self.doc.explode and op[4] is not None and layer in (1, 2):
                    _, items, close, fill, col, w, dashes = op
                    pts = [("m", items[0][1])] + list(items[1:])
                    if close and items[-1][-1] != items[0][1]:
                        pts.append(("l", items[0][1]))
                    if fill is not None:
                        last = None
                        for it in items:
                            if it[0] == "m":
                                last = pymupdf.Point(it[1])
                            elif it[0] == "l":
                                shape.draw_line(last, pymupdf.Point(it[1]))
                                last = pymupdf.Point(it[1])
                            else:
                                shape.draw_bezier(last, pymupdf.Point(it[1]), pymupdf.Point(it[2]), pymupdf.Point(it[3]))
                                last = pymupdf.Point(it[3])
                        shape.finish(color=None, fill=fill)
                    last = None
                    for it in pts:
                        if it[0] == "m":
                            last = pymupdf.Point(it[1])
                            continue
                        if it[0] == "l":
                            shape.draw_line(last, pymupdf.Point(it[1]))
                            last = pymupdf.Point(it[1])
                        else:
                            shape.draw_bezier(last, pymupdf.Point(it[1]), pymupdf.Point(it[2]), pymupdf.Point(it[3]))
                            last = pymupdf.Point(it[3])
                        shape.finish(color=col, fill=None, width=w, dashes=dashes, closePath=False, lineJoin=0)
                elif op[0] == "path":
                    _, items, close, fill, col, w, dashes = op
                    last = None
                    for it in items:
                        if it[0] == "m":
                            last = pymupdf.Point(it[1])
                        elif it[0] == "l":
                            p = pymupdf.Point(it[1])
                            shape.draw_line(last, p)
                            last = p
                        else:
                            p = pymupdf.Point(it[3])
                            shape.draw_bezier(last, pymupdf.Point(it[1]), pymupdf.Point(it[2]), p)
                            last = p
                    shape.finish(color=col, fill=fill, width=w, dashes=dashes, closePath=close, lineJoin=0)
                else:
                    _, c, r, fill, col, w = op
                    shape.draw_circle(pymupdf.Point(c), r)
                    shape.finish(color=col, fill=fill, width=w)
        shape.commit()
        plain = {}
        for (x, y, s, size, anchor, color, rot) in self.texts:
            f = font_for(s)
            wd = f.text_length(s, fontsize=size)
            x0 = x - wd / 2 if anchor == "c" else (x - wd if anchor == "r" else x)
            base = y + size * 0.35
            if rot == 0:
                tw = plain.setdefault(color, pymupdf.TextWriter(page.rect))
                tw.append((x0, base), s, font=f, fontsize=size)
            else:
                tw = pymupdf.TextWriter(page.rect)
                tw.append((x0, base), s, font=f, fontsize=size)
                tw.write_text(page, color=color, morph=(pymupdf.Point(x, y), pymupdf.Matrix(rot)))
        for color, tw in plain.items():
            tw.write_text(page, color=color)


def _on_seg(pt, a, b):
    """pt 是否落在线段 a-b 上（含端点）。"""
    if abs(a[0] - b[0]) < EPS:
        return abs(pt[0] - a[0]) < EPS and min(a[1], b[1]) - EPS <= pt[1] <= max(a[1], b[1]) + EPS
    return abs(pt[1] - a[1]) < EPS and min(a[0], b[0]) - EPS <= pt[0] <= max(a[0], b[0]) + EPS


def _overlap(a, b, c, d):
    if abs(a[0] - b[0]) < EPS and abs(c[0] - d[0]) < EPS and abs(a[0] - c[0]) < EPS:
        lo = max(min(a[1], b[1]), min(c[1], d[1]))
        hi = min(max(a[1], b[1]), max(c[1], d[1]))
        return hi - lo
    if abs(a[1] - b[1]) < EPS and abs(c[1] - d[1]) < EPS and abs(a[1] - c[1]) < EPS:
        lo = max(min(a[0], b[0]), min(c[0], d[0]))
        hi = min(max(a[0], b[0]), max(c[0], d[0]))
        return hi - lo
    return -1


def _merge(segs):
    H, V = {}, {}
    for (a, b) in segs:
        if abs(a[1] - b[1]) < EPS:
            H.setdefault(round(a[1], 2), []).append(tuple(sorted((a[0], b[0]))))
        elif abs(a[0] - b[0]) < EPS:
            V.setdefault(round(a[0], 2), []).append(tuple(sorted((a[1], b[1]))))
        else:
            raise ValueError(f"斜线: {a} {b}")
    out = []
    for D in (H, V):
        res = []
        for k, ivs in D.items():
            ivs.sort()
            lo, hi = ivs[0]
            for (l2, h2) in ivs[1:]:
                if l2 <= hi + EPS:
                    hi = max(hi, h2)
                else:
                    res.append((k, lo, hi))
                    lo, hi = l2, h2
            res.append((k, lo, hi))
        out.append(res)
    return out[0], out[1]


class Doc:
    def __init__(self, style: Style, name: str, text_mode: str = "text", explode: bool = False):
        self.style, self.name = style, name
        self.explode = explode        # True: 每条线段单独成一条路径（模拟把图块打散后导出的 PDF）
        self.text_mode = text_mode    # text: 可选中; geom: 单线笔画; outline / outline-serif: 印刷字体轮廓
        self.sheets: list[Sheet] = []
        self._ids = set()
        self._count = {}

    def new_id(self, kind, want=None):
        if want and want not in self._ids:
            self._ids.add(want)
            return want
        base = want or kind
        while True:
            self._count[base] = self._count.get(base, 0) + 1
            cid = f"{base}#{self._count[base]}"
            if cid not in self._ids:
                self._ids.add(cid)
                return cid

    def sheet(self, name, size=A3) -> Sheet:
        s = Sheet(self, len(self.sheets), name, size)
        self.sheets.append(s)
        return s

    def save(self, pdf_path):
        pdf = pymupdf.open()
        for sh in self.sheets:
            page = pdf.new_page(width=sh.w, height=sh.h)
            sh.render(page)
        pdf.set_metadata({"title": self.name, "creator": "pidgen", "producer": "pidgen"})
        pdf.save(pdf_path, deflate=True, garbage=3)
        pdf.close()

    def truth(self):
        nodes, edges, links = [], [], {}
        for sh in self.sheets:
            for c in sh.comps:
                n = {"id": c.id, "kind": c.kind, "tag": c.sym["truth_tag"](c) if "truth_tag" in c.sym else c.tag,
                     "page": sh.index, "x": round(c.x, 2), "y": round(c.y, 2),
                     "bbox": [round(v, 2) for v in c.bbox]}
                for key in ("label", "sub", "shape", "link"):
                    if c.opt.get(key) is not None:
                        n[key] = c.opt[key]
                nodes.append(n)
                if c.opt.get("link"):
                    links.setdefault(c.opt["link"], []).append(c.id)
            for p in sh.pipes:
                edges.append({"id": p.id, "kind": p.kind, "page": sh.index,
                              "a": p.a.comp.id, "a_port": p.a.name, "b": p.b.comp.id, "b_port": p.b.name,
                              "points": [[round(x, 2), round(y, 2)] for x, y in p.pts]})
        return {
            "name": self.name, "style": self.style.name,
            "pages": [{"index": s.index, "name": s.name, "width": s.w, "height": s.h,
                       "crossings": [[round(x, 2), round(y, 2)] for x, y in getattr(s, "crossings", [])]}
                      for s in self.sheets],
            "nodes": nodes, "edges": edges,
            "regions": [r for sh in self.sheets for r in getattr(sh, "regions", [])],
            "offpage_links": [{"link": k, "nodes": v} for k, v in sorted(links.items())],
        }

    def save_truth(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.truth(), f, ensure_ascii=False, indent=1)

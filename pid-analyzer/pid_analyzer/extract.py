"""第 1 步：把 PDF 页面拆成图元（描线的线段和曲线、填充图形、可选中的文字）。"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pymupdf

from .geom import bbox_of, flatten


@dataclass
class Stroke:
    i: int
    kind: str            # 'l' 直线 | 'c' 曲线
    a: tuple
    b: tuple
    poly: list           # 用来算距离的折线（曲线被打散）
    w: float
    dashed: bool
    sub: int             # 所属子路径
    orient: str | None   # 'h' | 'v' | None
    role: str = ""
    loop: int = -1       # 所属的封闭图形编号，-1 表示不在封闭图形里

    @property
    def length(self):
        return math.hypot(self.b[0] - self.a[0], self.b[1] - self.a[1])


@dataclass
class Sub:
    i: int
    strokes: list
    closed: bool
    bbox: tuple
    has_curve: bool
    has_diag: bool
    dashed: bool
    filled: bool
    is_rect: bool


@dataclass
class Fill:
    i: int
    bbox: tuple
    color: tuple | None
    subs: list           # 每个子路径是一串 ('l', a, b) / ('c', a, b, c, d)
    nline: int
    ncurve: int
    role: str = ""


@dataclass
class PageData:
    index: int
    w: float
    h: float
    strokes: list = field(default_factory=list)
    subs: list = field(default_factory=list)
    fills: list = field(default_factory=list)
    words: list = field(default_factory=list)     # (x0, y0, x1, y1, 文字)
    bg: tuple | None = None
    nimages: int = 0


def _pt(p):
    return (float(p.x), float(p.y))


def _split(items):
    """把一条路径按连续性拆成子路径，每个子路径是 [('l', a, b) | ('c', p0, p1, p2, p3)]。"""
    out, cur, last = [], [], None
    for it in items:
        k = it[0]
        if k == "l":
            seg = ("l", _pt(it[1]), _pt(it[2]))
        elif k == "c":
            seg = ("c", _pt(it[1]), _pt(it[2]), _pt(it[3]), _pt(it[4]))
        elif k in ("re", "qu"):
            if k == "re":
                r = it[1]
                c = [_pt(r.tl), _pt(r.tr), _pt(r.br), _pt(r.bl)]
            else:
                q = it[1]
                c = [_pt(q.ul), _pt(q.ur), _pt(q.lr), _pt(q.ll)]
            if cur:
                out.append((cur, False))
            out.append(([("l", c[j], c[(j + 1) % 4]) for j in range(4)], True))
            cur, last = [], None
            continue
        else:
            continue
        a = seg[1]
        if last is None or abs(a[0] - last[0]) > 0.05 or abs(a[1] - last[1]) > 0.05:
            if cur:
                out.append((cur, False))
            cur = []
        cur.append(seg)
        last = seg[-1]
    if cur:
        out.append((cur, False))
    res = []
    for segs, is_rect in out:
        first, end = segs[0][1], segs[-1][-1]
        closed = len(segs) >= 2 and abs(first[0] - end[0]) < 0.05 and abs(first[1] - end[1]) < 0.05
        res.append((segs, closed, is_rect))
    return res


def _is_dashed(d):
    s = d.get("dashes") or ""
    return any(ch.isdigit() and ch != "0" for ch in s.split("]")[0])


def load_page(page, index) -> PageData:
    try:
        page.remove_rotation()
    except Exception:
        pass
    r = page.rect
    pd = PageData(index, r.width, r.height)
    pd.words = [tuple(w[:8]) for w in page.get_text("words")]
    pd.nimages = len(page.get_image_info())
    area = r.width * r.height
    for d in page.get_drawings():
        typ = d["type"]
        subs = _split(d["items"])
        if not subs:
            continue
        rect = d["rect"]
        if typ == "f" and abs(rect) >= 0.9 * area and len(d["items"]) <= 6:
            pd.bg = d.get("fill")
            continue
        if typ in ("s", "fs"):
            w = float(d.get("width") or 0.0)
            dashed = _is_dashed(d)
            for segs, closed, is_rect in subs:
                si = len(pd.subs)
                ids, pts_all, has_c, has_d = [], [], False, False
                for seg in segs:
                    if seg[0] == "l":
                        a, b = seg[1], seg[2]
                        if math.hypot(b[0] - a[0], b[1] - a[1]) < 0.02:
                            continue
                        tol = 0.05 + 0.002 * math.hypot(b[0] - a[0], b[1] - a[1])
                        orient = "h" if abs(a[1] - b[1]) <= tol else ("v" if abs(a[0] - b[0]) <= tol else None)
                        poly = [a, b]
                        has_d = has_d or orient is None
                    else:
                        a, b = seg[1], seg[4]
                        orient = None
                        poly = flatten(seg[1], seg[2], seg[3], seg[4])
                        has_c = True
                    st = Stroke(len(pd.strokes), seg[0], a, b, poly, w, dashed, si, orient)
                    pd.strokes.append(st)
                    ids.append(st.i)
                    pts_all += poly
                if ids:
                    pd.subs.append(Sub(si, ids, closed, bbox_of(pts_all), has_c, has_d, dashed, typ == "fs", is_rect))
        if typ == "f":
            nl = sum(1 for segs, _, _ in subs for s in segs if s[0] == "l")
            nc = sum(1 for segs, _, _ in subs for s in segs if s[0] == "c")
            pd.fills.append(Fill(len(pd.fills), (rect.x0, rect.y0, rect.x1, rect.y1), d.get("fill"),
                                 [segs for segs, _, _ in subs], nl, nc))
    return pd


def load(path, pages=None):
    doc = pymupdf.open(path)
    out = []
    for i in range(doc.page_count):
        if pages and (i + 1) not in pages:
            continue
        out.append(load_page(doc[i], i))
    return doc, out

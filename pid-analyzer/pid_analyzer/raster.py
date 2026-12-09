"""从图片里认管网（不依赖 PDF 里存的是矢量还是图片）。

流程：二值化 → 量出字高 u → 找横线竖线 → 剩下的墨迹分成“字”和“符号块” → 拼成管网。
长度阈值都以字高 u 为单位。坐标单位是像素。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Seg:
    o: str            # "h" / "v"
    c: float          # 横线的 y / 竖线的 x
    lo: float
    hi: float
    t: float          # 粗细
    dash: bool = False
    frame: bool = False
    px: tuple = None

    @property
    def length(self):
        return self.hi - self.lo

    def pt(self, t):
        return (t, self.c) if self.o == "h" else (self.c, t)


@dataclass
class Blob:
    i: int
    bbox: tuple       # x0, y0, x1, y1（含）
    area: int
    kind: str = ""    # glyph / dot / hop / arrow / sym / bit / noise
    mask: np.ndarray | None = None
    ports: list = field(default_factory=list)

    @property
    def w(self):
        return self.bbox[2] - self.bbox[0] + 1

    @property
    def h(self):
        return self.bbox[3] - self.bbox[1] + 1

    @property
    def ctr(self):
        return ((self.bbox[0] + self.bbox[2]) / 2, (self.bbox[1] + self.bbox[3]) / 2)


def binarize(gray):
    hist = np.bincount(gray.ravel(), minlength=256)
    dark_bg = hist[:100].sum() > hist[156:].sum()        # 黑底白线的图
    if dark_bg:
        gray = 255 - gray
        hist = hist[::-1]
    bg = int(hist[150:].argmax()) + 150
    return (gray < bg - 70).astype(np.uint8), bg


def text_height(ink):
    """图上小字的字高（像素）：小连通块高度的众数。"""
    n, _, st, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    h, w = st[1:, cv2.CC_STAT_HEIGHT], st[1:, cv2.CC_STAT_WIDTH]
    sel = (h >= 5) & (h <= 60) & (w <= 60) & (w >= 2)
    hist = np.bincount(h[sel], minlength=62).astype(float)
    sm = hist + np.roll(hist, 1) + np.roll(hist, -1)
    return float(max(6, int(sm[6:].argmax()) + 6))


def find_lines(ink, u, lmin_u=1.8, tmax_u=0.75):
    """横线、竖线。返回 (线段列表, 每条线段的像素切片)。"""
    L = int(round(max(lmin_u * u, 16)))
    segs = []
    for o in ("h", "v"):
        k = cv2.getStructuringElement(cv2.MORPH_RECT, (L, 1) if o == "h" else (1, L))
        m = cv2.morphologyEx(ink, cv2.MORPH_OPEN, k)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        for i in range(1, n):
            x, y, w, h, a = (int(v) for v in st[i])
            t, ln = (h, w) if o == "h" else (w, h)
            if t > 3 * u or ln < L:
                continue                                   # 大片涂黑的东西不是线
            if t > tmax_u * u and a > 0.6 * w * h and ln < 6 * t:
                continue                                   # 粗短的实心块（箭头、涂黑的阀）
            sg = Seg("h", y + (h - 1) / 2, x, x + w - 1, t) if o == "h" else Seg("v", x + (w - 1) / 2, y, y + h - 1, t)
            sg.px = (slice(y, y + h), slice(x, x + w), lab[y:y + h, x:x + w] == i)
            segs.append(sg)
    return segs


def paint(shape, segs):
    m = np.zeros(shape, np.uint8)
    for s in segs:
        ys, xs, mm = s.px
        m[ys, xs] |= mm.astype(np.uint8)
    return m


def find_blobs(ink, line_mask, u):
    """去掉线以后剩下的墨迹，按连通块分开。"""
    rest = ink & (1 - line_mask)
    n, lab, st, _ = cv2.connectedComponentsWithStats(rest, connectivity=8)
    blobs = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < 3:
            continue
        b = Blob(len(blobs), (int(x), int(y), int(x + w - 1), int(y + h - 1)), int(a))
        b.mask = (lab[y:y + h, x:x + w] == i)
        blobs.append(b)
    return blobs, rest


# ------------------------------------------------------------------ 线的整理
def _collinear_groups(segs, o, tol):
    ss = sorted((s for s in segs if s.o == o), key=lambda s: s.c)
    grp = []
    for s in ss:
        if grp and s.c - grp[-1].c > tol:
            yield sorted(grp, key=lambda s: s.lo)
            grp = []
        grp.append(s)
    if grp:
        yield sorted(grp, key=lambda s: s.lo)


def _gap_ink(ink, o, c, a, b, half):
    """两段共线线段之间的缺口里的墨迹。返回 (离轴的墨迹像素数, 轴上的像素数, 子图)。"""
    c0, c1 = int(round(c - half)), int(round(c + half)) + 1
    a, b = int(a) + 1, int(b)
    if b <= a:
        return 0, 0, None
    sub = ink[max(c0, 0):c1, a:b] if o == "h" else ink[a:b, max(c0, 0):c1].T
    k = int(round(c)) - max(c0, 0)
    on = sub[max(k - 2, 0):k + 3].sum()
    return int(sub.sum() - on), int(on), sub


def find_dashes(segs, ink, u, tol):
    """虚线 / 点划线：共线、缺口干净、长度规整的一串线段。返回 [(o, c, lo, hi, t)]，并把这些线段标成 dash。

    缺口里有别的线穿过也允许接着串（框线和管线交叉很常见），但一串里干净的缺口要占一半以上：
    每个缺口都有线穿过的，是“管线在交叉处断开”，不是虚线。
    """
    import bisect
    runs = []
    perp = {"h": sorted((s.c, s.lo, s.hi) for s in segs if s.o == "v"), "v": sorted((s.c, s.lo, s.hi) for s in segs if s.o == "h")}

    pending = []

    def accept(run):
        for x in run:
            x.dash = True
        runs.append((run[0].o, float(np.mean([x.c for x in run])), run[0].lo, run[-1].hi, run[0].t))

    def close_run(run, clean):
        n = len(run)
        if n < 3:
            if n == 2 and clean and max(x.length for x in run) <= 16 * u:
                pending.append(list(run))
            return
        weak = sum(clean) < 2 or sum(clean) < 0.5 * len(clean)
        ls = sorted(x.length for x in run[1:-1]) or sorted(x.length for x in run)
        cl = []
        for v in ls:
            if cl and v <= cl[-1][0] * 1.3 + 2:
                cl[-1][1] += 1
            else:
                cl.append([v, 1])
        cl.sort(key=lambda c: -c[1])
        if sum(c[1] for c in cl[:2]) < 0.7 * len(ls):
            return
        if weak:
            pending.append(list(run))                      # 缺口里几乎都有线穿过：先放着，看能不能接到确认的虚线上
            return
        accept(run)

    for o in ("h", "v"):
        pc = [p[0] for p in perp[o]]
        for grp in _collinear_groups(segs, o, tol):
            run, clean = [grp[0]], []
            for s in grp[1:]:
                a = run[-1]
                g = s.lo - a.hi
                ok = None
                if 0.3 * u <= g <= 4.5 * u and max(a.length, s.length) <= 40 * u:
                    off, on, _ = _gap_ink(ink, o, (a.c + s.c) / 2, a.hi, s.lo, 0.8 * u)
                    i0, i1 = bisect.bisect_left(pc, a.hi + 1), bisect.bisect_right(pc, s.lo - 1)
                    ncr = sum(1 for (_, lo, hi) in perp[o][i0:i1] if lo < a.c - tol and hi > a.c + tol)
                    if off <= 2:
                        ok = True
                    elif ncr and off <= ncr * (a.t + 3) * 1.7 * u + 4:
                        ok = False                         # 能接着串，但这个缺口不算干净
                if ok is None:
                    close_run(run, clean)
                    run, clean = [s], []
                else:
                    run.append(s)
                    clean.append(ok)
            close_run(run, clean)
    snap = 4.5 * u

    def tips(o, c, lo, hi):
        return [(lo, c), (hi, c)] if o == "h" else [(c, lo), (c, hi)]

    changed = True
    while changed and pending:
        changed = False
        known = [(o, c, lo, hi, tips(o, c, lo, hi)) for (o, c, lo, hi, _) in runs]
        rest = []
        for run in pending:
            o, c, lo, hi = run[0].o, float(np.mean([x.c for x in run])), run[0].lo, run[-1].hi
            hits = 0
            for p in tips(o, c, lo, hi):
                for (o2, c2, lo2, hi2, tp) in known:
                    if o2 != o and any(abs(p[0] - q[0]) <= snap and abs(p[1] - q[1]) <= snap for q in tp):
                        hits += 1
                        break
                    if o2 == o and abs(c2 - c) <= tol and (0 <= lo - hi2 <= 14 * u or 0 <= lo2 - hi <= 14 * u):
                        hits += 1
                        break
            if hits >= (1 if len(run) >= 3 else 2):
                accept(run)
                changed = True
            else:
                rest.append(run)
        pending = rest
    return runs


def find_small_boxes(segs, ink, u, tol, max_u=8.0):
    """两条等长的平行短线、两头有墨迹连着 = 小方框（符号的外框），不是管线。"""
    out = set()
    for o in ("h", "v"):
        ss = [s for s in segs if s.o == o and not s.dash and s.length <= max_u * u]
        ss.sort(key=lambda s: (round(s.lo / (2 * tol)), s.c))
        by = {}
        for s in ss:
            by.setdefault(round(s.lo / (2 * tol)), []).append(s)
        for key, lst in by.items():
            cand = lst + by.get(key + 1, [])
            cand.sort(key=lambda s: s.c)
            for i, a in enumerate(cand):
                for b in cand[i + 1:]:
                    d = b.c - a.c
                    if d > max_u * u:
                        break
                    if d < 0.5 * u or abs(a.lo - b.lo) > tol or abs(a.hi - b.hi) > tol:
                        continue
                    good = 0
                    bulge = int(d / 2) + 2                 # 两头可能是往外鼓的圆弧
                    for e, sgn in ((min(a.lo, b.lo), -1), (max(a.hi, b.hi), 1)):
                        e0, e1 = (int(e) - bulge, int(e) + 3) if sgn < 0 else (int(e) - 2, int(e) + bulge + 1)
                        y0, y1 = int(a.c), int(b.c) + 1
                        sub = ink[y0:y1, max(e0, 0):e1] if o == "h" else ink[max(e0, 0):e1, y0:y1].T
                        if not (sub.size and sub.max(axis=1).mean() >= 0.85):
                            continue
                        out0, out1 = max(y0 - 4, 0), y1 + 3    # 框外紧挨着的两行：都有墨迹说明这条边是穿过去的线
                        n0, n1 = max(int(e) - 2, 0), int(e) + 3
                        r0 = ink[out0, n0:n1] if o == "h" else ink[n0:n1, out0]
                        lim = ink.shape[0] if o == "h" else ink.shape[1]
                        r1 = (ink[out1, n0:n1] if o == "h" else ink[n0:n1, out1]) if out1 < lim else np.zeros(1)
                        if not (r0.any() and r1.any()):
                            good += 1
                    if good == 2:
                        out.add(id(a))
                        out.add(id(b))
    return out


def bridge(pipes, ink, u, tol):
    """一根管在别的管经过的地方断开一小段（或画成跨线小圆弧）：把两段接成一根。"""
    import bisect
    perp = {"h": sorted((s.c, s.lo, s.hi) for s in pipes if s.o == "v"), "v": sorted((s.c, s.lo, s.hi) for s in pipes if s.o == "h")}
    out, nb, nh = [], 0, 0
    for o in ("h", "v"):
        pc = [p[0] for p in perp[o]]
        for grp in _collinear_groups(pipes, o, tol):
            cur = grp[0]
            for s in grp[1:]:
                g = s.lo - cur.hi
                join = False
                if 0 < g <= 12.0 * u:
                    i0, i1 = bisect.bisect_left(pc, cur.hi + 1), bisect.bisect_right(pc, s.lo - 1)
                    ncr = sum(1 for (_, lo, hi) in perp[o][i0:i1] if lo < cur.c - tol and hi > cur.c + tol)
                    off0, _, _ = _gap_ink(ink, o, (cur.c + s.c) / 2, cur.hi, s.lo, 0.8 * u)
                    off, on, sub = _gap_ink(ink, o, (cur.c + s.c) / 2, cur.hi, s.lo, 1.0 * g + 2)
                    if ncr and off0 <= ncr * (cur.t + 1) * 1.6 * u * 1.2 + 4:
                        join = True
                        nb += 1
                    elif sub is not None and 0.5 * u <= g <= 2.6 * u:
                        k = sub.shape[0] // 2
                        up, dn = int(sub[:max(k - 2, 0)].sum()), int(sub[k + 3:].sum())
                        cover = sub.max(axis=0).mean()
                        if cover >= 0.7 and on <= 0.4 * g * 3 and max(up, dn) >= 0.6 * g and min(up, dn) <= 0.15 * max(up, dn) and up + dn <= 4.5 * g:
                            join = True                    # 跨线小圆弧：墨迹只在线的一侧，薄薄一圈
                            nh += 1
                if join:
                    cur = Seg(o, (cur.c + s.c) / 2, cur.lo, s.hi, max(cur.t, s.t))
                else:
                    out.append(cur)
                    cur = s
            out.append(cur)
    return out, nb, nh


# ------------------------------------------------------------------ 字和符号
def pick_glyphs(blobs, u):
    """像字的连通块：大小合适，而且能和邻居排成一串（横排，或竖排）。返回 {blob.i: 串号} 和串的列表。"""
    cand = [b for b in blobs if 0.3 * u <= max(b.w, b.h) <= 1.7 * u and b.area >= 4
            and not (b.area >= 0.9 * b.w * b.h and min(b.w, b.h) >= 0.55 * u)]
    cell = max(int(2 * u), 8)
    grid = {}
    for b in cand:
        grid.setdefault((int(b.ctr[0] // cell), int(b.ctr[1] // cell)), []).append(b)
    link = {"h": {}, "v": {}}
    for b in cand:
        gx, gy = int(b.ctr[0] // cell), int(b.ctr[1] // cell)
        for o in ("h", "v"):
            best = None
            for dx in (-1, 0, 1, 2):
                for dy in (-1, 0, 1, 2):
                    for q in grid.get((gx + dx, gy + dy), ()):
                        if q is b:
                            continue
                        if o == "h":
                            gap = q.bbox[0] - b.bbox[2]
                            ov = min(b.bbox[3], q.bbox[3]) - max(b.bbox[1], q.bbox[1]) + 1
                            base = min(b.h, q.h)
                            tall = max(b.h, q.h)
                        else:
                            gap = q.bbox[1] - b.bbox[3]
                            ov = min(b.bbox[2], q.bbox[2]) - max(b.bbox[0], q.bbox[0]) + 1
                            base = min(b.w, q.w)
                            tall = max(b.w, q.w)
                        # 正着的字高大于宽，转了 90° 的字宽大于高：明显是另一种朝向的，不往这个方向串
                        wrong = (b.w > 1.25 * b.h and q.w > 1.25 * q.h) if o == "h" else (b.h > 1.25 * b.w and q.h > 1.25 * q.w)
                        if -0.2 * u <= gap <= 1.25 * u and ov >= 0.6 * base and tall <= 1.5 * u and not wrong:
                            if best is None or gap < best[0]:
                                best = (gap, q)
            if best:
                link[o][b.i] = best[1].i
    byi = {b.i: b for b in cand}
    strings, owner = [], {}
    for o in ("h", "v"):
        nxt = link[o]
        heads = set(nxt) - set(nxt.values())
        for hd in heads:
            chain, cur, seen = [hd], hd, {hd}
            while cur in nxt and nxt[cur] not in seen:
                cur = nxt[cur]
                chain.append(cur)
                seen.add(cur)
            if len(chain) >= 2:
                strings.append((o, chain))
    strings.sort(key=lambda s: -len(s[1]))
    final = []
    for o, chain in strings:
        keep = [i for i in chain if i not in owner]
        if len(keep) >= 2 and len(keep) >= 0.6 * len(chain):
            for i in keep:
                owner[i] = len(final)
            final.append((o, [byi[i] for i in keep]))
    return owner, final


def find_markers(ink, u, t):
    """连接点标记：比线粗得多的实心小圆（实心点，或者中间带小孔的粗圆环）。返回 [(cx, cy, r)]。"""
    d = int(max(3, round(2 * t + 1)))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d))
    solid = cv2.dilate(cv2.erode(ink, k), k) & ink
    cnts, _ = cv2.findContours(solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out, rest = [], []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if not (0.4 * u <= max(w, h) <= 2.0 * u) or min(w, h) < 0.75 * max(w, h):
            rest.append((x, y, w, h, c))
            continue
        (cx, cy), r = cv2.minEnclosingCircle(c)
        if cv2.contourArea(c) >= 0.74 * math.pi * r * r and r >= 1.5:
            out.append((float(cx), float(cy), float(r)))
        else:
            rest.append((x, y, w, h, c))
    if len(out) >= 5:                                      # 几个连接点挨在一起连成一排：按个头拆开
        ds = sorted(2 * r for (_, _, r) in out)
        D = ds[len(ds) // 2]
        for x, y, w, h, c in rest:
            small, big = min(w, h), max(w, h)
            k = round(big / D)
            if abs(small - D) <= 0.22 * D and 2 <= k <= 10 and abs(big - k * D) <= 0.3 * D and cv2.contourArea(c) >= 0.68 * (w - 1) * (h - 1):
                for j in range(k):
                    f = (j + 0.5) / k
                    out.append((x + w * f, y + h / 2, D / 2) if w >= h else (x + w / 2, y + h * f, D / 2))
    return out


class Underlines:
    """紧贴在一串字下面、和这串字差不多长的线，是下划线或引出线。只有一头悬空的才按这个去掉——
    两头都接着东西的短管旁边也常常贴着位号，不能删。"""

    def __init__(self, strings, u):
        import bisect
        self.bisect = bisect
        self.u = u
        self.rows = {"h": [], "v": []}
        for o, bl in strings:
            if len(bl) < 3:
                continue
            x0, y0 = min(b.bbox[0] for b in bl), min(b.bbox[1] for b in bl)
            x1, y1 = max(b.bbox[2] for b in bl), max(b.bbox[3] for b in bl)
            self.rows[o].append((y1, x0, x1) if o == "h" else (x1, y0, y1))   # 竖排（逆时针转 90°）的“下沿”在右边
        for o in self.rows:
            self.rows[o].sort()
        self.keys = {o: [r[0] for r in self.rows[o]] for o in self.rows}

    def hit(self, o, c, lo, hi):
        u = self.u
        i0, i1 = self.bisect.bisect_left(self.keys[o], c - 0.75 * u), self.bisect.bisect_right(self.keys[o], c - 1)
        for (base, a0, a1) in self.rows[o][i0:i1]:
            if lo >= a0 - 1.2 * u and hi <= a1 + 1.2 * u and hi - lo >= 0.6 * (a1 - a0):
                return True
        return False


def classify_group(mask, w, h, area, u, t=2.0):
    big, small = max(w, h), min(w, h)
    if big < 0.35 * u or area < 6:
        return "noise"
    if small <= t + 2 and big >= 0.5 * u and area >= 0.6 * big * max(small - 1, 1):
        return "stub"                                      # 一小段直线：当导线
    if big <= 5 * u and area <= (w + h) * (t + 1.5) * 0.75 and area >= 0.5 * max(w, h):
        m8 = mask.astype(np.uint8)
        n_cc, _ = cv2.connectedComponents(m8, connectivity=8)
        if n_cc == 2 and cv2.erode(m8, np.ones((int(t) + 2, int(t) + 2), np.uint8)).sum() == 0:
            return "stub"                                  # 一根细线（圆角弯头、斜线）：当导线
    if small >= 1.6 * u and area <= 0.45 * w * h:
        e = int(t + 2)
        inner = mask[e:-e, e:-e] if mask.shape[0] > 2 * e and mask.shape[1] > 2 * e else mask[:0]
        if inner.sum() <= 0.12 * area:
            return "frame"                                 # 空心方框
    cnts, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    pts = np.vstack(cnts)
    hull = cv2.convexHull(pts)
    ha = cv2.contourArea(hull) / max(1.0, (w - 1) * (h - 1))
    if big <= 1.9 * u and small >= 0.7 * big and 0.66 <= ha <= 0.9 and small >= 0.4 * u:
        return "dot"
    if 0.7 * u <= big <= 2.8 * u and small >= 0.45 * big and 0.38 <= ha <= 0.64 and len(hull) >= 3:
        _, tri = cv2.minEnclosingTriangle(hull.astype(np.float32))
        if tri is not None and cv2.contourArea(tri) <= 1.25 * max(cv2.contourArea(hull), 1.0):
            return "arrow"
    return "sym"


# ------------------------------------------------------------------ 管网
def analyze(gray, cfg=None, font=None):
    """灰度图 → {"u","pipes","groups","nodes","edges","strings","dash_runs","stats"}，坐标是像素。"""
    cfg = cfg or {}
    ink, bg = binarize(gray)
    u = cfg.get("unit_px") or text_height(ink)
    tol = max(2.0, 0.3 * u)
    segs = find_lines(ink, u)
    dash_runs = find_dashes(segs, ink, u, tol)
    boxed = find_small_boxes(segs, ink, u, tol)
    lp = cfg.get("pipe_min_u", 1.8) * u
    pipes0 = [s for s in segs if not s.dash and id(s) not in boxed and s.length >= lp]
    thick = sorted(s.t for s in pipes0)
    tmed = thick[len(thick) // 2] if thick else 2
    for s in pipes0:
        s.frame = s.t >= max(2.5 * tmed, tmed + 3)             # 特别粗的线是图框
    line_mask = paint(ink.shape, pipes0 + [s for s in segs if s.dash])
    pipes, n_break, n_hop = bridge([s for s in pipes0 if not s.frame], ink, u, tol)
    H, W = ink.shape
    markers = find_markers(ink, u, tmed)
    mlab = np.zeros((H, W), np.int32)
    for k, (cx, cy, r_) in enumerate(markers):
        cv2.circle(mlab, (int(round(cx)), int(round(cy))), int(round(r_ + 2)), k + 1, -1)
    line_mask[mlab > 0] = 1

    # 剩下的墨迹：字、符号
    blobs, rest = find_blobs(ink, line_mask, u)
    owner, strings = pick_glyphs(blobs, u)
    if font is not None:                                       # 认不出字的短串多半是符号的碎片，放回符号里
        from .rtext import string_glyphs
        kept = []
        for o, bl in strings:
            sc = [font.read(c)[1] for _, c in string_glyphs(o, bl)]
            if len(bl) <= 3 and float(np.mean(sc)) < 0.78:
                for b in bl:
                    owner.pop(b.i, None)
            else:
                kept.append((o, bl))
        strings = kept
    under = Underlines(strings, u)
    # 特别粗的线：连在一起的算一个大件（槽体之类），贯穿整页的是图框
    thick = [s for s in pipes0 if s.frame]
    elab = np.zeros((H, W), np.int32)
    equip = {}
    if thick:
        par = list(range(len(thick)))

        def find(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i

        def box(s):
            return (s.lo - 2, s.c - s.t / 2 - 2, s.hi + 2, s.c + s.t / 2 + 2) if s.o == "h" else (s.c - s.t / 2 - 2, s.lo - 2, s.c + s.t / 2 + 2, s.hi + 2)

        bx = [box(s) for s in thick]
        order = sorted(range(len(thick)), key=lambda i: bx[i][0])
        for a_i, i in enumerate(order):
            for j in order[a_i + 1:]:
                if bx[j][0] > bx[i][2]:
                    break
                if bx[j][1] <= bx[i][3] and bx[i][1] <= bx[j][3]:
                    par[find(i)] = find(j)
        comps = {}
        for i in range(len(thick)):
            comps.setdefault(find(i), []).append(i)
        for k, ids in enumerate(comps.values(), 1):
            x0 = min(bx[i][0] for i in ids); y0 = min(bx[i][1] for i in ids)
            x1 = max(bx[i][2] for i in ids); y1 = max(bx[i][3] for i in ids)
            if x1 - x0 >= 0.7 * W or y1 - y0 >= 0.7 * H or len(ids) < 2:
                continue
            equip[k] = (int(x0), int(y0), int(x1), int(y1))
            for i in ids:
                b = bx[i]
                elab[max(int(b[1]), 0):int(b[3]) + 1, max(int(b[0]), 0):int(b[2]) + 1] = k
    sym = rest.copy()
    for b in blobs:
        if b.i in owner:
            x0, y0, x1, y1 = b.bbox
            sym[y0:y1 + 1, x0:x1 + 1][b.mask] = 0
    r = 1
    grown = cv2.dilate(sym, cv2.getStructuringElement(cv2.MORPH_RECT, (2 * r + 1, 2 * r + 1)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(grown, connectivity=8)
    groups = {}
    for i in range(1, n):
        x, y, w, h, a = (int(v) for v in st[i])
        m = (lab[y:y + h, x:x + w] == i) & (sym[y:y + h, x:x + w] > 0)
        kind = classify_group(m, w - 2 * r, h - 2 * r, int(m.sum()), u, tmed)
        if kind == "dot":
            kind = "sym"                                       # 连接点已经单独找过了，这里的小圆是符号
        groups[i] = {"id": i, "bbox": (x + r, y + r, x + w - 1 - r, y + h - 1 - r), "kind": kind, "area": int(m.sum()), "ports": 0}
    # 小方框当成一个单元：框里的符号、短线都并进来，管线穿过框边的地方是接口；大方框只是个框，不导通
    unit_max = cfg.get("unit_box_u", 9.0) * u
    for i, g in list(groups.items()):
        if g["kind"] != "frame":
            continue
        x0, y0, x1, y1 = g["bbox"]
        if max(x1 - x0, y1 - y0) > unit_max:
            g["kind"] = "bigframe"
            continue
        sub = lab[y0:y1 + 1, x0:x1 + 1]
        for j in np.unique(sub):
            j = int(j)
            if j and j != i and groups[j]["kind"] in ("sym", "stub", "arrow", "noise", "frame"):
                bx0, by0, bx1, by1 = groups[j]["bbox"]
                if bx0 >= x0 - 2 and by0 >= y0 - 2 and bx1 <= x1 + 2 and by1 <= y1 + 2:
                    groups[j]["kind"] = "merged"
        ok = np.isin(sub, [j for j in np.unique(sub) if j == 0 or j == i or groups[int(j)]["kind"] == "merged"])
        sub[ok] = i
        g["kind"] = "sym"
        g["unit"] = True
    reach = int(round(0.45 * u))
    WIRE = ("mark", "stub")

    # 顶点
    pts, grid_v = [], {}

    def vkey(p):
        return (int(p[0] // tol), int(p[1] // tol))

    def vertex(p):
        x, y = int(round(p[0])), int(round(p[1]))
        if 0 <= x < W and 0 <= y < H:
            y0, y1, x0, x1 = max(y - 1, 0), y + 2, max(x - 1, 0), x + 2
            mk = int(mlab[y0:y1, x0:x1].max())
            if mk:
                return ("m", mk)
            g = int(lab[y0:y1, x0:x1].max())
            if g and groups[g]["kind"] in ("stub", "sym"):
                return ("g", g)
        kx, ky = vkey(p)
        for i in (kx - 1, kx, kx + 1):
            for j in (ky - 1, ky, ky + 1):
                for vid in grid_v.get((i, j), ()):
                    q = pts[vid]
                    if abs(q[0] - p[0]) <= tol and abs(q[1] - p[1]) <= tol:
                        return ("p", vid)
        pts.append((float(p[0]), float(p[1])))
        grid_v.setdefault((kx, ky), []).append(len(pts) - 1)
        return ("p", len(pts) - 1)

    att = {id(p): [] for p in pipes}                           # 每根管上的挂接点 (t0, t1, 节点)
    arrows = []
    for p in pipes:
        c = int(round(p.c))
        a, b = max(int(p.lo) - reach, 0), int(p.hi) + reach + 1
        if p.o == "h":
            band = lab[max(c - 1, 0):c + 2, a:min(b, W)].max(axis=0)
            mband = mlab[max(c - 1, 0):c + 2, a:min(b, W)].max(axis=0)
        else:
            band = lab[a:min(b, H), max(c - 1, 0):c + 2].max(axis=1)
            mband = mlab[a:min(b, H), max(c - 1, 0):c + 2].max(axis=1)
        band = np.where(mband > 0, -mband, band)               # 负数 = 连接点标记
        k = 0
        runs = []
        while k < len(band):
            g = int(band[k])
            if g:
                j = k
                while j + 1 < len(band) and band[j + 1] == g:
                    j += 1
                runs.append((g, a + k, a + j))
                k = j + 1
            else:
                k += 1
        merged = {}
        for g, s0, s1 in runs:                                 # 同一个符号在一根管上只算一处
            if g in merged and s0 - merged[g][1] <= 3 * u:
                merged[g][1] = s1
            else:
                merged.setdefault(g, [s0, s1])
        ends = {"lo": None, "hi": None}
        for g, (s0, s1) in merged.items():
            kind = "mark" if g < 0 else groups[g]["kind"]
            if kind == "arrow":
                arrows.append((p, (s0 + s1) / 2, g))
                continue
            if kind in ("noise", "bigframe", "merged"):
                continue
            at_lo, at_hi = s0 <= p.lo + reach, s1 >= p.hi - reach
            if at_lo and at_hi and kind == "sym" and p.length > 4 * u:
                continue                                       # 一个大框把整根线罩住了，不算接口
            t0, t1 = max(s0, p.lo), min(s1, p.hi)
            if kind == "mark":
                t0 = t1 = min(max((s0 + s1) / 2, p.lo), p.hi)
            att[id(p)].append((t0, t1, ("m", -g) if g < 0 else ("g", g)))
            if at_lo:
                ends["lo"] = g
            if at_hi:
                ends["hi"] = g
        for key, t_end in (("lo", p.lo), ("hi", p.hi)):
            if ends[key] is not None:
                continue
            x, y = (int(round(v)) for v in p.pt(t_end))
            e = int(elab[max(y - reach, 0):y + reach + 1, max(x - reach, 0):x + reach + 1].max()) if equip else 0
            att[id(p)].append((t_end, t_end, ("e", e) if e else vertex(p.pt(t_end))))
    # 管和管：拐角、T 接、带连接点的交叉
    import bisect
    vs = sorted((p for p in pipes if p.o == "v"), key=lambda p: p.c)
    vc = [p.c for p in vs]
    n_cross = n_tee = 0
    for h in pipes:
        if h.o != "h":
            continue
        for v in vs[bisect.bisect_left(vc, h.lo - tol):bisect.bisect_right(vc, h.hi + tol)]:
            if not (v.lo - tol <= h.c <= v.hi + tol):
                continue
            te = tol + max(h.t, v.t)
            end_h = v.c - h.lo <= te or h.hi - v.c <= te
            end_v = h.c - v.lo <= te or v.hi - h.c <= te
            p = (v.c, h.c)
            if end_h or end_v:
                node = vertex(p)
                n_tee += 1
            else:
                y, x = int(round(h.c)), int(round(v.c))
                mk = int(mlab[max(y - 2, 0):y + 3, max(x - 2, 0):x + 3].max())
                if not mk:
                    n_cross += 1
                    continue
                node = ("m", mk)
            att[id(h)].append((min(max(v.c, h.lo), h.hi),) * 2 + (node,))
            att[id(v)].append((min(max(h.c, v.lo), v.hi),) * 2 + (node,))
    # 边
    raw = []
    for p in pipes:
        lst = sorted(att[id(p)], key=lambda t: (t[0], t[1]))
        for (a0, a1, na), (b0, b1, nb_) in zip(lst, lst[1:]):
            if na == nb_ or b0 - a1 < 0:
                continue
            raw.append((na, nb_, [p.pt(a1), p.pt(b0)]))
    # 符号直接贴着连接点（中间那一小截线短到算不上管）：也算连上
    for k, (cx, cy, r_) in enumerate(markers):
        rr = int(round(r_ + 4))
        x0, y0 = max(int(cx) - rr, 0), max(int(cy) - rr, 0)
        sub = lab[y0:int(cy) + rr + 1, x0:int(cx) + rr + 1]
        yy, xx = np.ogrid[:sub.shape[0], :sub.shape[1]]
        ring = ((xx + x0 - cx) ** 2 + (yy + y0 - cy) ** 2 <= rr * rr)
        for g in np.unique(sub[ring]):
            if g and groups[int(g)]["kind"] in ("sym", "stub"):
                raw.append((("m", k + 1), ("g", int(g)), [(cx, cy), (cx, cy)]))
    adj = {}
    for k, (a, b, _) in enumerate(raw):
        adj.setdefault(a, []).append((b, k))
        adj.setdefault(b, []).append((a, k))
    seen_n, dropped = set(), 0
    for start in list(adj):
        if start in seen_n:
            continue
        comp, stack, ks = [], [start], set()
        seen_n.add(start)
        while stack:
            nd = stack.pop()
            comp.append(nd)
            for (o2, k2) in adj[nd]:
                ks.add(k2)
                if o2 not in seen_n:
                    seen_n.add(o2)
                    stack.append(o2)
        solid = any(nd[0] in ("m", "e") or (nd[0] == "g" and groups[nd[1]]["kind"] == "sym") for nd in comp)
        total = sum(abs(raw[k][2][0][0] - raw[k][2][1][0]) + abs(raw[k][2][0][1] - raw[k][2][1][1]) for k in ks)
        if not solid and total < 10 * u:
            for nd in comp:
                del adj[nd]
            dropped += 1
    for (kind, g) in list(adj):
        if kind == "g":
            groups[g]["ports"] = len({k for (_, k) in adj[(kind, g)]})

    def is_dev(nd):
        return nd[0] == "e" or (nd[0] == "g" and groups[nd[1]]["kind"] == "sym")

    keep = {nd for nd in adj if is_dev(nd) or len(adj[nd]) != 2}
    nodes, name = [], {}
    for nd in sorted(keep, key=str):
        if is_dev(nd):
            x0, y0, x1, y1 = equip[nd[1]] if nd[0] == "e" else groups[nd[1]]["bbox"]
            d = {"type": "device", "bbox": [x0, y0, x1, y1], "x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "ports": len(adj[nd]),
                 "gid": None if nd[0] == "e" else nd[1], "thick": nd[0] == "e"}
        else:
            if nd[0] == "m":
                x, y = markers[nd[1] - 1][:2]
            elif nd[0] == "g":
                b = groups[nd[1]]["bbox"]
                x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            else:
                x, y = pts[nd[1]]
            d = {"type": "junction" if len(adj[nd]) >= 3 else "open", "bbox": [x - 3, y - 3, x + 3, y + 3], "x": x, "y": y,
                 "ports": len(adj[nd]), "mark": nd[0] == "m"}
        d["id"] = f"n{len(nodes)}"
        name[nd] = d["id"]
        nodes.append(d)
    edges, seen = [], set()
    for nd in keep:
        for (o, k) in adj[nd]:
            if k in seen:
                continue
            seen.add(k)
            a, b, pl = raw[k]
            path = list(pl) if a == nd else list(reversed(pl))
            cur, prev = o, k
            while cur not in keep:
                nx = [(o2, k2) for (o2, k2) in adj[cur] if k2 != prev]
                if len(nx) != 1:
                    break
                o2, k2 = nx[0]
                seen.add(k2)
                a2, b2, pl2 = raw[k2]
                path += list(pl2) if a2 == cur else list(reversed(pl2))
                cur, prev = o2, k2
            if cur in keep:
                edges.append({"id": f"e{len(edges)}", "a": name[nd], "b": name[cur], "points": [[round(x, 1), round(y, 1)] for x, y in path]})
    byid = {d["id"]: d for d in nodes}
    inc = {}
    for e in edges:
        inc.setdefault(e["a"], []).append(e)
        inc.setdefault(e["b"], []).append(e)
    n_cap, dead_n, dead_e = 0, set(), set()
    for d in nodes:
        if d["type"] != "junction" or d.get("mark") or len(inc.get(d["id"], [])) != 3:
            continue
        arms = []
        for e in inc[d["id"]]:
            o = byid[e["b"] if e["a"] == d["id"] else e["a"]]
            ln = abs(e["points"][0][0] - e["points"][-1][0]) + abs(e["points"][0][1] - e["points"][-1][1])
            if o["type"] == "open" and len(e["points"]) == 2 and ln <= 2.5 * u:
                arms.append((e, o))
        if len(arms) == 2 and (abs(arms[0][1]["x"] - arms[1][1]["x"]) <= tol or abs(arms[0][1]["y"] - arms[1][1]["y"]) <= tol):
            for e, o in arms:
                dead_e.add(e["id"])
                dead_n.add(o["id"])
            d["type"], d["cap"], d["ports"] = "open", True, 1
            n_cap += 1
    n_under = 0
    for e in edges:                                            # 字下面的下划线 / 引出线：一头悬空的才去掉
        if e["id"] in dead_e or len(e["points"]) != 2:
            continue
        a, b = byid[e["a"]], byid[e["b"]]
        if (a["type"] == "open") == (b["type"] == "open"):
            continue
        (xa, ya), (xb, yb) = e["points"]
        o = "h" if abs(ya - yb) <= abs(xa - xb) else "v"
        c, lo, hi = (ya, min(xa, xb), max(xa, xb)) if o == "h" else (xa, min(ya, yb), max(ya, yb))
        if under.hit(o, c, lo, hi):
            dead_e.add(e["id"])
            dead_n.add(a["id"] if a["type"] == "open" else b["id"])
            n_under += 1
    nodes = [d for d in nodes if d["id"] not in dead_n]
    edges = [e for e in edges if e["id"] not in dead_e]
    left = {}
    for e in edges:
        left[e["a"]] = left.get(e["a"], 0) + 1
        left[e["b"]] = left.get(e["b"], 0) + 1
    for d in nodes:
        if d["type"] == "device":
            d["ports"] = left.get(d["id"], 0)
    res = {"u": u, "tol": tol, "ink": ink, "pipes": pipes, "groups": groups, "lab": lab, "nodes": nodes, "edges": edges, "markers": markers,
           "strings": strings, "dash_runs": dash_runs, "arrows": arrows, "blobs": blobs,
           "stats": {"segs": len(segs), "pipes": len(pipes), "dash_segs": sum(s.dash for s in segs), "dash_runs": len(dash_runs),
                     "boxed": len(boxed), "bridged_break": n_break, "bridged_hop": n_hop, "cross_pass": n_cross, "tee_corner": n_tee,
                     "strings": len(strings), "glyphs": len(owner),
                     "markers": len(markers), "groups": {k: sum(1 for g in groups.values() if g["kind"] == k) for k in ("stub", "arrow", "sym", "bigframe", "merged", "noise")}, "units": sum(1 for g in groups.values() if g.get("unit")),
                     "devices": sum(1 for d in nodes if d["type"] == "device"), "junctions": sum(1 for d in nodes if d["type"] == "junction"),
                     "open": sum(1 for d in nodes if d["type"] == "open"), "edges": len(edges), "dropped_bits": dropped,
                     "underlines": n_under, "caps": n_cap, "thick_parts": len(equip)}}
    return res

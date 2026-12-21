"""从图片里认管网（不依赖 PDF 里存的是矢量还是图片）。

流程：二值化 → 量出字高 u → 找横线竖线 → 剩下的墨迹分成“字”和“符号块” → 拼成管网。
长度阈值都以字高 u 为单位。坐标单位是像素。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import SimpleNamespace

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


def _inside_solid(ink, sg):
    """贴着这条短线的一侧大部分是墨：它是符号里的一笔（涂黑图形最宽的一行、紧贴着涂黑部分的框边），不是线。
    ink 里要先把连接点圆环擦掉：方框的边常常夹在两个圆环之间。"""
    ys, xs, _ = sg.px
    y0, y1, x0, x1 = ys.start, ys.stop, xs.start, xs.stop
    d = 2
    if sg.o == "h":
        a = ink[max(y0 - d, 0):y0, x0:x1].any(axis=0).mean() if y0 > 0 else 0.0
        b = ink[y1:y1 + d, x0:x1].any(axis=0).mean() if y1 < ink.shape[0] else 0.0
    else:
        a = ink[y0:y1, max(x0 - d, 0):x0].any(axis=1).mean() if x0 > 0 else 0.0
        b = ink[y0:y1, x1:x1 + d].any(axis=1).mean() if x1 < ink.shape[1] else 0.0
    return max(a, b) >= 0.7


def _band(mask):
    """横着放的一条线的像素 → (第一行, 最后一行)：只数铺满了四分之一以上的行，线头上粘着的一点符号不算进粗细里。"""
    cover = mask.mean(axis=1)
    rows = np.nonzero(cover >= 0.25)[0]
    if len(rows) == 0:
        rows = np.nonzero(cover)[0]
    return int(rows.min()), int(rows.max())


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
            mask = lab[y:y + h, x:x + w] == i
            prof = mask.sum(axis=0 if o == "h" else 1)         # 沿线每一处的粗细
            tm = float(np.median(prof))
            if prof.max() <= max(2 * tm, tm + 3):
                sg = Seg("h", y + (h - 1) / 2, x, x + w - 1, t) if o == "h" else Seg("v", x + (w - 1) / 2, y, y + h - 1, t)
                sg.px = (slice(y, y + h), slice(x, x + w), mask)
                segs.append(sg)
                continue
            # 细线中间鼓出一团（线穿过涂黑的阀）：鼓出来的那一段是符号，不是线，在那里把线断开
            thin = prof <= tm + 2
            k0 = 0
            while k0 < len(thin):
                if not thin[k0]:
                    k0 += 1
                    continue
                k1 = k0
                while k1 + 1 < len(thin) and thin[k1 + 1]:
                    k1 += 1
                if k1 - k0 + 1 >= L:
                    sub = mask[:, k0:k1 + 1] if o == "h" else mask[k0:k1 + 1, :]
                    rows = np.nonzero(sub.any(axis=1 if o == "h" else 0))[0]
                    r0, r1 = int(rows.min()), int(rows.max())
                    if o == "h":
                        sg = Seg("h", y + (r0 + r1) / 2, x + k0, x + k1, r1 - r0 + 1)
                        sg.px = (slice(y + r0, y + r1 + 1), slice(x + k0, x + k1 + 1), sub[r0:r1 + 1, :])
                    else:
                        sg = Seg("v", x + (r0 + r1) / 2, y + k0, y + k1, r1 - r0 + 1)
                        sg.px = (slice(y + k0, y + k1 + 1), slice(x + r0, x + r1 + 1), sub[:, r0:r1 + 1])
                    segs.append(sg)
                k0 = k1 + 1
    return segs


def cut_solids(segs, ink, u):
    """线穿过涂黑的阀（两个实心三角尖对尖，或者一个实心三角顶着一道短杠）：那一段是符号，线在那里断开。
    看的是每一处紧贴着线、和线连成一片的墨有多厚，所以阀画得再小也认得出。
    线上的箭头、圆环、斜着穿过去的线、碰到线的字都不算。ink 里要先把连接点擦掉。"""
    perp = {"h": paint(ink.shape, [s for s in segs if s.o == "v"]), "v": paint(ink.shape, [s for s in segs if s.o == "h"])}
    K = int(round(3 * u))
    L = int(round(max(1.8 * u, 16)))
    out, n_cut = [], 0
    cut_solids.last = []
    for s in segs:
        ys, xs, mask = s.px
        if s.o == "h":
            a0, a1, b0, b1, img, pm, own = ys.start, ys.stop, xs.start, xs.stop, ink, perp["h"], mask
        else:
            a0, a1, b0, b1, img, pm, own = xs.start, xs.stop, ys.start, ys.stop, ink.T, perp["v"].T, mask.T
        n = b1 - b0
        side = []
        for band, edge in ((img[max(a0 - K, 0):a0, b0:b1][::-1], a0 - 1), (img[a1:a1 + K, b0:b1], a1)):
            if band.shape[0] == 0:
                side.append(np.zeros(n, np.int64))
                continue
            z = band == 0
            run = np.where(z.any(axis=0), z.argmax(axis=0), band.shape[0])
            px_ = pm[edge, b0:b1] > 0                           # 那里是一根垂直的线（交叉、三通、拐角）：不算
            px_ = px_ | np.roll(px_, 1) | np.roll(px_, -1) | np.roll(px_, 2) | np.roll(px_, -2)
            run[px_] = 0
            side.append(run)
        up, dn = side
        extra = up + dn
        big = extra >= 3
        hole = (img[a0:a1, b0:b1] == 0).any(axis=0)            # 线自己这几行里有白点：那是圆环之类带孔的图形
        runs, k = [], 0
        while k < n:
            if not big[k]:
                k += 1
                continue
            k1 = k
            while k1 + 1 < n and big[k1 + 1]:
                k1 += 1
            runs.append((k, k1))
            k = k1 + 1
        cuts = []
        if runs:
            gap = max(s.t + 2, 0.25 * u)                       # 两个三角尖对尖：中间细的那一小段不算断
            grp = [[runs[0]]]
            for r in runs[1:]:
                if r[0] - grp[-1][-1][1] - 1 <= gap:
                    grp[-1].append(r)
                else:
                    grp.append([r])
            for g in grp:
                g0, g1 = g[0][0], g[-1][1]
                e = extra[g0:g1 + 1].astype(float)
                m_ = float(e.max())
                if g1 - g0 + 1 < max(0.9 * u, 3 * s.t + 3) or m_ < max(0.5 * u, 2 * s.t + 2):
                    continue                                   # 太小：斜线穿过、字碰到线、小圆点
                bg_ = big[g0:g1 + 1]
                if e[bg_].mean() < 0.3 * m_ or int((hole[g0:g1 + 1] & bg_).sum()) >= 2:
                    continue
                d_ = np.abs(up[g0:g1 + 1] - dn[g0:g1 + 1])[bg_]
                if (d_ <= np.maximum(2, 0.35 * e[bg_])).mean() < 0.75:
                    continue                                   # 只长在线的一侧、或者两侧对不上：斜线、贴着线的字
                q = max(2, len(e) // 4)
                if min(e[:q].max(), e[-q:].max()) < 0.7 * m_:
                    continue                                   # 有一头是尖的：线上的箭头，不是符号
                p_ = 2 + int(e[2:-2].argmin())
                if e[p_] > 0.65 * m_:
                    continue
                if not (0.33 <= p_ / (len(e) - 1) <= 0.67):
                    # 最细的地方靠一头：一个实心三角，尖上顶着一道短杠（单向阀）——杠很窄，杠后面线还接着走。
                    # 箭头顶着圆圈的不算：线到圆圈就停了
                    right = p_ > 0.5 * (len(e) - 1)
                    spike = e[p_ + 1:] if right else e[:p_]
                    beyond = (n - 1 - g1) if right else g0
                    if not (len(spike) <= max(2 * s.t + 3, 0.4 * u) and spike.max(initial=0.0) >= 0.6 * m_ and beyond >= 0.8 * u):
                        continue
                kk = int(m_) + 2
                win = (img[max(a0 - kk, 0):a1 + kk, max(b0 + g0 - 1, 0):b0 + g1 + 2] == 0).astype(np.uint8)
                nh, hl, hs, _ = cv2.connectedComponentsWithStats(win, connectivity=4)
                if any(hs[j][4] >= 2 and hs[j][0] > 0 and hs[j][1] > 0 and hs[j][0] + hs[j][2] < win.shape[1] and hs[j][1] + hs[j][3] < win.shape[0]
                       for j in range(1, nh)):
                    continue                                   # 里面有白洞：圆环、打网点的箭头
                cuts.append((g0, g1))
        if not cuts:
            out.append(s)
            continue
        n_cut += len(cuts)
        for (c0, c1) in cuts:
            cut_solids.last.append((s.o, s.c, b0 + c0, b0 + c1))
        k0 = 0
        for (c0, c1) in cuts + [(n, n)]:
            k1 = c0 - 1
            if k1 - k0 + 1 >= L:
                sub = own[:, k0:k1 + 1]
                rows = np.nonzero(sub.any(axis=1))[0]
                r0, r1 = int(rows.min()), int(rows.max())
                t0, t1 = _band(sub)
                if s.o == "h":
                    sg = Seg("h", a0 + (t0 + t1) / 2, b0 + k0, b0 + k1, t1 - t0 + 1, dash=s.dash, frame=s.frame)
                    sg.px = (slice(a0 + r0, a0 + r1 + 1), slice(b0 + k0, b0 + k1 + 1), sub[r0:r1 + 1, :])
                else:
                    sg = Seg("v", a0 + (t0 + t1) / 2, b0 + k0, b0 + k1, t1 - t0 + 1, dash=s.dash, frame=s.frame)
                    sg.px = (slice(b0 + k0, b0 + k1 + 1), slice(a0 + r0, a0 + r1 + 1), sub[r0:r1 + 1, :].T)
                out.append(sg)
            k0 = c1 + 1
    return out, n_cut


cut_solids.last = []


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


def _gap_ink(ink, o, c, a, b, half, t=2):
    """两段共线线段之间的缺口里的墨迹。返回 (离轴的墨迹像素数, 轴上的像素数, 子图)。t: 线的粗细，轴上那一带跟着它变宽。"""
    c0, c1 = int(round(c - half)), int(round(c + half)) + 1
    a, b = int(a) + 1, int(b)
    if b <= a:
        return 0, 0, None
    sub = ink[max(c0, 0):c1, a:b] if o == "h" else ink[a:b, max(c0, 0):c1].T
    k = int(round(c)) - max(c0, 0)
    w = max(2, int(math.ceil(t / 2.0)) + 1)
    on = sub[max(k - w, 0):k + w + 1].sum()
    return int(sub.sum() - on), int(on), sub


def _unexplained(ink, o, c, a, b, t, cross, w):
    """一条线上从 a 到 b 的缺口里，有多长是说不清的：既没有线本身剩下的墨，也不在横穿过去的管（cross: 它们的位置）旁边 w 以内。
    一根管被一排管打断时，缺口全都能说清；两根不相干的管只是碰巧在一条直线上时，中间会有一大段空白。"""
    a, b = int(a) + 1, int(b)
    if b <= a:
        return 0
    k = int(round(c))
    h = max(1, int(math.ceil(t / 2.0)))
    band = ink[max(k - h, 0):k + h + 1, a:b] if o == "h" else ink[a:b, max(k - h, 0):k + h + 1].T
    cov = band.max(axis=0) > 0
    for x in cross:
        cov[max(int(x - w) - a, 0):max(int(x + w) + 1 - a, 0)] = True
    return int((~cov).sum())


def find_dashes(segs, ink, u, tol, markers=()):
    """虚线 / 点划线：共线、缺口干净、长度规整的一串线段。返回 [(o, c, lo, hi, t)]，并把这些线段标成 dash。

    缺口里有别的线穿过也允许接着串（框线和管线交叉很常见），但一串里干净的缺口要占一半以上：
    每个缺口都有线穿过的，是“管线在交叉处断开”，不是虚线。
    """
    import bisect
    runs = []
    perp = {"h": sorted((s.c, s.lo, s.hi, s.t) for s in segs if s.o == "v"), "v": sorted((s.c, s.lo, s.hi, s.t) for s in segs if s.o == "h")}
    mk = {"h": sorted((cx, cy, r_) for (cx, cy, r_) in markers), "v": sorted((cy, cx, r_) for (cx, cy, r_) in markers)}
    mk_t = {o: [m[0] for m in mk[o]] for o in mk}

    pending = []

    def accept(run):
        for x in run:
            x.dash = True
        runs.append((run[0].o, float(np.mean([x.c for x in run])), run[0].lo, run[-1].hi, run[0].t))

    def hooked(sg):
        """线段两头是不是都拐了弯连着别的线（一排方框各自的一条边排成一列，看起来也像虚线，但每一段两头都连着框的另两条边）。"""
        k, d = 3, int(sg.t) + 4
        c0, c1 = int(sg.c - sg.t / 2.0) - d, int(sg.c + sg.t / 2.0) + 2
        n_ = 0
        for end in (int(sg.lo), int(sg.hi)):
            if sg.o == "v":
                a_ = ink[max(end - k, 0):end + k + 1, max(c0, 0):max(c0 + d - 2, 0)].any()
                b_ = ink[max(end - k, 0):end + k + 1, c1:c1 + d - 2].any()
            else:
                a_ = ink[max(c0, 0):max(c0 + d - 2, 0), max(end - k, 0):end + k + 1].any()
                b_ = ink[c1:c1 + d - 2, max(end - k, 0):end + k + 1].any()
            n_ += bool(a_ or b_)
        return n_ == 2

    def close_run(run, clean, brk=()):
        n = len(run)
        if n >= 2 and sum(1 for x in run if hooked(x)) > 0.5 * n:
            return
        if n >= 2 and brk and all(brk):
            return                                         # 每个缺口的正中间都有一根线穿过去：是一根管被一排管打断，不是虚线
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
            run, clean, brk = [grp[0]], [], []
            for s in grp[1:]:
                a = run[-1]
                g = s.lo - a.hi
                ok, mid = None, False
                j0, j1 = bisect.bisect_left(mk_t[o], a.hi - 0.5 * u), bisect.bisect_right(mk_t[o], s.lo + 0.5 * u)
                on_marker = any(abs(c_ - a.c) <= r_ + tol for (_, c_, r_) in mk[o][j0:j1])       # 缺口里有连接点：这是管，虚线上不会有连接点
                if 0.3 * u <= g <= 4.5 * u and max(a.length, s.length) <= 40 * u and not on_marker:
                    off, on, _ = _gap_ink(ink, o, (a.c + s.c) / 2, a.hi, s.lo, min(max(g, 0.45 * u), 0.55 * u))     # 只看近旁：框名常常紧贴着框线写
                    i0, i1 = bisect.bisect_left(pc, a.hi + 1), bisect.bisect_right(pc, s.lo - 1)
                    xs_ = [(x_, t_) for (x_, lo, hi, t_) in perp[o][i0:i1] if lo < a.c - tol and hi > a.c + tol]
                    ncr = len(xs_)
                    if off <= 2:
                        ok = True
                    elif ncr and off <= sum(max(a.t, t_) + 3 for (_, t_) in xs_) * 1.7 * u + 4:
                        ok = False                         # 能接着串，但这个缺口不算干净
                        # 断口的样子：两头到最近那根管的距离差不多（这就是断口的半宽）；
                        # 中间每一处要么在某根管旁边这么宽以内，要么线本身还剩着一小截
                        d1, d2 = xs_[0][0] - a.hi, s.lo - xs_[-1][0]
                        mid = (abs(d1 - d2) <= max(0.4 * min(d1, d2), 2.0)
                               and _unexplained(ink, o, (a.c + s.c) / 2, a.hi, s.lo, a.t, [x_ for (x_, _) in xs_], max(d1, d2) + 0.15 * u) <= 0.3 * u)
                if ok is None:
                    close_run(run, clean, brk)
                    run, clean, brk = [s], [], []
                else:
                    run.append(s)
                    clean.append(ok)
                    brk.append(mid)
            close_run(run, clean, brk)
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


def close_frames(runs, ink, u):
    """框的四条边里有三条认出来了、第四条被压在上面的字打断：那条边的位置上墨迹还占一半以上，就补上。直接加进 runs，返回补了几条。"""
    n = 0
    near = 3.0 * u
    for o in ("h", "v"):
        side = sorted((r for r in runs if r[0] == o), key=lambda r: r[1])
        cross = [r for r in runs if r[0] != o]
        for i, a in enumerate(side):
            for b in side[i + 1:]:
                if b[1] - a[1] < 3 * u or abs(a[2] - b[2]) > 0.5 * u or abs(a[3] - b[3]) > 0.5 * u:
                    continue
                have = [any(abs(r[1] - end) <= near and abs(r[2] - a[1]) <= near and abs(r[3] - b[1]) <= near for r in cross)
                        for end in (min(a[2], b[2]), max(a[3], b[3]))]
                for k_, end, out_ in ((0, min(a[2], b[2]), -1), (1, max(a[3], b[3]), 1)):
                    # 这一侧已经有一条占了大半的边（在框线端点上或再靠外一点，拐角处被字盖住了一截）：不缺
                    have[k_] = have[k_] or any(-0.3 * u <= (r[1] - end) * out_ <= near and r[2] >= a[1] - 0.5 * u and r[3] <= b[1] + 0.5 * u
                                               and r[3] - r[2] >= 0.8 * (b[1] - a[1])
                                               for r in cross)
                if have[0] == have[1]:
                    continue
                end = max(a[3], b[3]) if have[0] else min(a[2], b[2])
                lo, hi, best = int(a[1]), int(b[1]) + 1, None
                for c in range(max(int(end - 0.5 * u), 0), int(end + 0.5 * u) + 1):
                    ln = ink[c, lo:hi] if o == "v" else ink[lo:hi, c] if c < ink.shape[1] else ink[:0, 0]
                    if o == "v" and c >= ink.shape[0]:
                        break
                    if ln.size and (best is None or ln.mean() > best[0]):
                        best = (float(ln.mean()), c)
                if best and best[0] >= 0.55:
                    runs.append(("h" if o == "v" else "v", float(best[1]), a[1], b[1], a[4]))
                    n += 1
    return n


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
                        lim = ink.shape[0] if o == "h" else ink.shape[1]
                        # 直的边应该就在线头上。线头上没有、隔开一小段才有一条从上到下的直线：那是从旁边经过的管，不是框的边
                        colcov = sub.mean(axis=0)
                        k_e = int(e) - max(e0, 0)
                        w_ = int(a.t) + 2
                        if colcov[max(k_e - w_, 0):k_e + w_ + 1].max(initial=0.0) < 0.85 and colcov.max() >= 0.85:
                            continue
                        n0, n1 = max(int(e) - 2, 0), int(e) + 3
                        r0 = ink[out0, n0:n1] if o == "h" else ink[n0:n1, out0]
                        r1 = (ink[out1, n0:n1] if o == "h" else ink[n0:n1, out1]) if out1 < lim else np.zeros(1)
                        if not (r0.any() and r1.any()):
                            good += 1
                    if good == 2:
                        out.add(id(a))
                        out.add(id(b))
    return out


def _arc_flat(ink, s, u):
    """大圆弧（封头、换热器的弧边）最平的那一小段：两头的墨都朝同一侧慢慢弯过去。圆角弯头弯得急，不会算进来。"""
    if s.length > 6 * u:
        return False
    img = ink if s.o == "h" else ink.T
    c, H, W = s.c, img.shape[0], img.shape[1]
    off = []
    for end, sgn in ((s.lo, -1), (s.hi, 1)):
        prev = c
        for d in range(1, int(round(u)) + 1):                  # 一列一列跟着墨走
            x = int(round(end)) + sgn * d
            if not 0 <= x < W:
                return False
            y0 = max(int(round(prev)) - 4, 0)
            ys = np.nonzero(img[y0:min(int(round(prev)) + 5, H), x])[0]
            if len(ys) == 0 or len(ys) > s.t + 4:
                return False
            prev = y0 + float(ys.mean())
        off.append(prev - c)
    return off[0] * off[1] > 0 and all(1.5 <= abs(v) <= 0.45 * u for v in off)


def symbol_strokes(ink, segs, u, hole_max_u=16.0):
    """哪些横竖线其实是符号的笔画，不是管。看的是线围出来的小“洞”（封闭的空白）：
    - 洞的其余边界大半是斜线、弧线（阀的三角、带尖的接续符号）→ 贴着这个洞的横竖线是符号的边；
    - 洞里装着字（带框的仪表、接续框、标注框）→ 围着它的线是框，不是管。
    纯由横竖线围成的空洞这里不管（小方框、管线绕成的回路由别的规则分）。返回这些线的 id 集合。"""
    H, W = ink.shape
    seglab = np.zeros((H, W), np.int32)
    for k, sg in enumerate(segs, 1):
        ys, xs, m = sg.px
        sub = seglab[ys, xs]
        sub[m] = k
    n, bl, st, _ = cv2.connectedComponentsWithStats((ink == 0).astype(np.uint8), connectivity=4)
    k5 = np.ones((5, 5), np.uint8)
    out = set()
    shells = []
    labelled = []                                              # 装着字的框（接续符号、带框的仪表）：(x0, y0, x1, y1)
    def shell_of(i, x, y, w, h, a):
        """大的空白：两条直边加一两段跨过整个宽度的弧（封头）围成的规整凸形 → 罐、塔这类大件的外壳。"""
        if min(w, h) < 4 * u or a < 0.6 * w * h:
            return False
        X0, Y0, X1, Y1 = max(x - 3, 0), max(y - 3, 0), min(x + w + 3, W), min(y + h + 3, H)
        hm = (bl[Y0:Y1, X0:X1] == i).astype(np.uint8)
        cnts, _ = cv2.findContours(hm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            return False
        big = max(cnts, key=cv2.contourArea)
        fill = np.zeros_like(hm)
        cv2.drawContours(fill, [big], -1, 1, -1)
        if cv2.contourArea(big) < 0.88 * cv2.contourArea(cv2.convexHull(big)):
            return False
        ring = (cv2.dilate(fill, k5) > 0) & (fill == 0) & (ink[Y0:Y1, X0:X1] > 0)
        sl = seglab[Y0:Y1, X0:X1]
        short = np.array([1] + [1 if sg.length < 0.5 * min(w, h) else 0 for sg in segs], np.uint8)
        ns = (ring & (short[sl] > 0)).astype(np.uint8)        # 弧线，加上弧顶被当成短直线的那一小截
        if ns.sum() < 0.1 * ring.sum():
            return False                                       # 全是横竖线围的：方的另有规则
        nn, nl, sst, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(ns, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)), connectivity=8)
        nl[ns == 0] = 0                                        # 封头正中接着一根管时，弧会被切成两半：合上再数
        sst = sst.copy()
        sst[:, 4] = np.bincount(nl.ravel(), minlength=nn)[:nn]
        # 封头是一整段弧：跨过大半个宽度，而且里面直线的成分很少（一串“短管—阀—短管”也能跨过去，但那大半是直线）
        heads = [k for k in range(1, nn) if max(sst[k][2], sst[k][3]) >= 0.5 * min(w, h)
                 and ((nl == k) & (sl > 0)).sum() <= 0.4 * sst[k][4]]
        # 封头在外壳的一端，横跨整个宽度；夹在管线之间的阀也能凑出斜线，但它只占边上的一小段
        W_, H_ = hm.shape[1], hm.shape[0]
        at_end = lambda k: ((sst[k][2] >= 0.75 * w and (sst[k][1] <= 5 or sst[k][1] + sst[k][3] >= H_ - 5))
                            or (sst[k][3] >= 0.75 * h and (sst[k][0] <= 5 or sst[k][0] + sst[k][2] >= W_ - 5)))
        if not all(at_end(k) for k in heads):
            return False
        if not (1 <= len(heads) <= 2) or sum(int(sst[k][4]) for k in heads) < 0.8 * ns.sum():
            return False
        ry, rx = np.nonzero(ring)
        walls = []
        for k in np.unique(sl[ring]):
            k = int(k)
            if not k:
                continue
            sg = segs[k - 1]
            sel = sl[ry, rx] == k
            along = rx[sel] if sg.o == "h" else ry[sel]
            if len(np.unique(along)) >= 0.7 * sg.length:
                walls.append(sg)
        if sum(1 for sg in walls if sg.length >= 0.5 * min(w, h)) < 2:
            return False
        shells.append(((X0, Y0, X1, Y1), cv2.dilate(ring.astype(np.uint8), k5) > 0, walls))
        return True

    for i in range(1, n):
        x, y, w, h, a = (int(v) for v in st[i])
        if x == 0 or y == 0 or x + w >= W or y + h >= H:
            continue                                           # 通到图边上的是“外面”
        if min(w, h) < 0.6 * u or a < 0.3 * u * u:
            continue
        if 8 * u <= max(w, h) <= hole_max_u * u and min(w, h) >= 4 * u and shell_of(i, x, y, w, h, a):
            continue                                           # 个头小一些的罐
        big_hole = max(w, h) > hole_max_u * u or min(w, h) > 0.5 * hole_max_u * u
        if big_hole:
            if max(w, h) > 120 * u:
                continue
            if shell_of(i, x, y, w, h, a):
                continue
            if max(w, h) > 60 * u:
                continue                                       # 再大的不规则空白就是管线之间的空地了
        X0, Y0, X1, Y1 = max(x - 3, 0), max(y - 3, 0), min(x + w + 3, W), min(y + h + 3, H)
        hm = (bl[Y0:Y1, X0:X1] == i).astype(np.uint8)
        ring = (cv2.dilate(hm, k5) > 0) & (ink[Y0:Y1, X0:X1] > 0)
        sl = seglab[Y0:Y1, X0:X1]
        ids = sl[ring]
        if ids.size == 0:
            continue
        # 洞里有没有字：洞中间的“岛”（字的墨迹）
        cnts, hier = cv2.findContours(hm, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        isl = [cv2.boundingRect(c) for c, hh in zip(cnts, hier[0]) if hh[3] >= 0] if hier is not None else []
        isl = [b for b in isl if 0.3 * u <= max(b[2], b[3]) <= 1.8 * u]
        holds_text = False
        if len(isl) >= 2 and not big_hole:
            ix0 = min(b[0] for b in isl); iy0 = min(b[1] for b in isl)
            ix1 = max(b[0] + b[2] for b in isl); iy1 = max(b[1] + b[3] for b in isl)
            holds_text = (ix1 - ix0) * (iy1 - iy0) >= 0.05 * w * h
        total = int(ids.size)
        nonseg = int((ids == 0).sum())
        ry, rx = np.nonzero(ring)
        if holds_text:
            # 围着字的必须是一个独立的框：每条边都只有框那么长。有哪条线比框长（路过的管），就不是框
            for k in np.unique(ids):
                k = int(k)
                if k:
                    sg = segs[k - 1]
                    sel = sl[ry, rx] == k
                    n_adj = len(np.unique(rx[sel] if sg.o == "h" else ry[sel]))
                    if n_adj <= sg.t + 0.5 * u:
                        continue                               # 只是线头顶在框上：接在框上的管，不算框的边
                    if n_adj < 0.7 * sg.length:
                        holds_text = False
                        break
            if holds_text:
                labelled.append((x, y, x + w - 1, y + h - 1))
        # 符号自己围出来的洞是规整的凸形（三角、半圆）；管线和符号之间夹出来的空当形状不规则，方的留给小方框那条规则
        ext = [c for c, hh in zip(cnts, hier[0]) if hh[3] < 0] if hier is not None else []
        hull_a = cv2.contourArea(cv2.convexHull(max(ext, key=cv2.contourArea))) if ext else 0.0
        shaped = hull_a > 0 and a >= 0.88 * hull_a and a <= 0.85 * w * h
        for k in np.unique(ids):
            k = int(k)
            if not k:
                continue
            sg = segs[k - 1]
            sel = sl[ry, rx] == k
            along = rx[sel] if sg.o == "h" else ry[sel]
            if len(np.unique(along)) < 0.7 * sg.length:
                continue                                       # 这条线比洞长得多：是路过的管
            mine = int(sel.sum())
            if holds_text or (shaped and nonseg >= 0.5 * max(total - mine, 1)):
                out.add(id(sg))
    symbol_strokes.labelled = labelled
    return out, shells


def find_tanks(pipes, u, tol, min_u=6.0):
    """细线画的大方框、里面没有别的线穿过：是槽、罐这类大件，不是四根管。返回 [(上, 下, 左, 右)]。"""
    m = 2 * tol
    hs = sorted((s for s in pipes if s.o == "h" and s.length >= min_u * u), key=lambda s: s.lo)
    vs = [s for s in pipes if s.o == "v" and s.length >= min_u * u]
    out, used = [], set()
    for i, top in enumerate(hs):
        for bot in hs[i + 1:]:
            if bot.lo - top.lo > m:
                break
            for a_, b_ in ((top, bot), (bot, top)):
                if b_.c - a_.c < min_u * u or abs(a_.hi - b_.hi) > m or id(a_) in used or id(b_) in used:
                    continue
                left = [v for v in vs if abs(v.c - a_.lo) <= m and abs(v.lo - a_.c) <= m and abs(v.hi - b_.c) <= m]
                right = [v for v in vs if abs(v.c - a_.hi) <= m and abs(v.lo - a_.c) <= m and abs(v.hi - b_.c) <= m]
                if not left or not right:
                    continue
                rect = (a_, b_, left[0], right[0])
                ids = {id(q) for q in rect}
                x0, x1, y0, y1 = left[0].c + m, right[0].c - m, a_.c + m, b_.c - m
                inside = False
                for q in pipes:
                    if id(q) in ids:
                        continue
                    if q.o == "h" and y0 < q.c < y1 and min(q.hi, x1) - max(q.lo, x0) >= 0.5 * q.length:
                        inside = True
                    elif q.o == "v" and x0 < q.c < x1 and min(q.hi, y1) - max(q.lo, y0) >= 0.5 * q.length:
                        inside = True
                    if inside:
                        break
                if not inside:
                    out.append(rect)
                    used |= ids
    return out


def page_border(pipes, shape, tol):
    """图框：几乎贯穿整页、两头都和同样贯穿整页的线拐角相接的线。图框比管线粗多少各家画法不一样，不靠粗细认。"""
    Hh, Ww = shape
    hs = [s for s in pipes if s.o == "h" and s.length >= 0.8 * Ww]
    vs = [s for s in pipes if s.o == "v" and s.length >= 0.8 * Hh]
    out = []
    for a, others in [(h, vs) for h in hs] + [(v, hs) for v in vs]:
        if all(any(abs(b.c - end) <= tol + b.t and min(abs(b.lo - a.c), abs(b.hi - a.c)) <= tol + a.t for b in others) for end in (a.lo, a.hi)):
            out.append(a)
    return out


def line_weight(segs, q=0.5):
    """线的粗细，按长度加权取分位数：长的管线说了算，符号的短笔画不搅局。"""
    ss = sorted(segs, key=lambda s: s.t)
    total = sum(s.length for s in ss)
    if not ss or total <= 0:
        return 2
    acc = 0.0
    for s in ss:
        acc += s.length
        if acc >= q * total:
            return s.t
    return ss[-1].t


def drop_shadows(pipes, u):
    """粗墨团（实心圆环、收缩符号）的上下沿会多找出一两根贴着真管线的短线：去掉。返回 (留下的, 去掉几根)。"""
    import bisect
    by = {"h": sorted((p for p in pipes if p.o == "h"), key=lambda p: p.c),
          "v": sorted((p for p in pipes if p.o == "v"), key=lambda p: p.c)}
    cs = {o: [p.c for p in by[o]] for o in by}
    out, n = [], 0
    for p in pipes:
        shadow = False
        if p.length <= 4 * u:
            lst = by[p.o]
            for q in lst[bisect.bisect_left(cs[p.o], p.c - 0.45 * u):bisect.bisect_right(cs[p.o], p.c + 0.45 * u)]:
                if q is p or q.t < p.t or (q.t == p.t and q.length <= p.length):
                    continue
                if min(p.hi, q.hi) - max(p.lo, q.lo) >= 0.6 * p.length:
                    shadow = True
                    break
        if shadow:
            n += 1
        else:
            out.append(p)
    return out, n


def _turns(ink, perp, o, c, a, b, u, tol):
    """从 a 到 b 的缺口中间，是不是有一根垂直的管在这条轴线上到头、而且轴线上只有它的一侧有墨：那是个拐角，
    这一头的线到这里就拐走了，不能再接到对面去。perp: 和 o 垂直的管 [(位置, 起, 止, 粗)]，按位置排好序。"""
    import bisect
    ps = [q[0] for q in perp]
    k = max(2, int(round(0.3 * u)))
    y = int(round(c))
    for (pc_, lo, hi, t_) in perp[bisect.bisect_right(ps, a + tol):bisect.bisect_left(ps, b - tol)]:
        if min(abs(lo - c), abs(hi - c)) > tol + t_ or (lo < c - tol - t_ and hi > c + tol + t_):
            continue
        h = int(math.ceil(t_ / 2.0)) + 1
        x = int(round(pc_))
        side = []
        for i0, i1 in ((x - h - k, x - h), (x + h + 1, x + h + 1 + k)):
            win = ink[max(y - 1, 0):y + 2, max(i0, 0):max(i1, 0)] if o == "h" else ink[max(i0, 0):max(i1, 0), max(y - 1, 0):y + 2].T
            side.append(bool(win.size) and win.max(axis=0).mean() >= 0.6)
        if side[0] != side[1]:
            return True
    return False


def bridge(pipes, ink, u, tol):
    """一根管在别的管经过的地方断开一小段（或画成跨线小圆弧）：把两段接成一根。"""
    import bisect
    perp = {"h": sorted((s.c, s.lo, s.hi, s.t) for s in pipes if s.o == "v"), "v": sorted((s.c, s.lo, s.hi, s.t) for s in pipes if s.o == "h")}
    out, nb, nh = [], 0, 0

    def dangling(o, c, end, sgn, t):
        """线头是不是悬空的：没有拐弯或 T 接到别的管上，前面也没有紧挨着符号。"""
        lst = perp[o]
        i0, i1 = bisect.bisect_left(pc, end - tol - t), bisect.bisect_right(pc, end + tol + t)
        if any(lo - tol <= c <= hi + tol for (_, lo, hi, _t) in lst[i0:i1]):
            return False
        a, b = (end, end + 0.35 * u) if sgn > 0 else (end - 0.35 * u, end)
        off, on, _ = _gap_ink(ink, o, c, a, b, 0.7 * u, t)
        return off <= 2

    def corner(o, c, end, t):
        """线头是不是一个拐角：有一根垂直的管正好在这里到头（拐过去了）。拐了弯的线不会再隔着缺口接着往前走。"""
        i0, i1 = bisect.bisect_left(pc, end - tol - t), bisect.bisect_right(pc, end + tol + t)
        return any(min(abs(lo - c), abs(hi - c)) <= tol + t and not (lo < c - tol - t and hi > c + tol + t) for (_, lo, hi, _t) in perp[o][i0:i1])

    for o in ("h", "v"):
        pc = [p[0] for p in perp[o]]
        for grp in _collinear_groups(pipes, o, tol):
            cur = grp[0]
            for s in grp[1:]:
                g = s.lo - cur.hi
                join = False
                if 0 < g <= 400.0 * u:
                    i0, i1 = bisect.bisect_left(pc, cur.hi + 1), bisect.bisect_right(pc, s.lo - 1)
                    xt_ = [(pc_, t_) for (pc_, lo, hi, t_) in perp[o][i0:i1] if lo < cur.c - tol and hi > cur.c + tol]
                    xs_ = [x_ for (x_, _t) in xt_]
                    ncr = len(xs_)
                    budget = sum(max(cur.t, t_) + 1 for (_x, t_) in xt_) * 1.6 * u * 1.2 + 4     # 横穿过去的那几根管自己的墨
                    off0, _, sub0 = _gap_ink(ink, o, (cur.c + s.c) / 2, cur.hi, s.lo, 0.8 * u, cur.t)
                    off, on, sub = (_gap_ink(ink, o, (cur.c + s.c) / 2, cur.hi, s.lo, 1.0 * g + 2, cur.t) if g <= 2.6 * u else (0, 0, None))
                    # 很长的缺口：一排密密的管从中间穿过时，这根线被断成好几小截，短的那些不够长、没算成管。
                    # 缺口里每一处都得说得清（线还在，或者正好是被横穿的管打断的口子），两个线头也都得是悬空的
                    if not (ncr and off0 <= budget):
                        ok_ = False
                    elif g <= 2.6 * u:
                        ok_ = True                         # 一个断口
                    elif g <= 12.0 * u:
                        ok_ = not corner(o, cur.c, cur.hi, cur.t) and not corner(o, s.c, s.lo, s.t)    # 两头都不能是拐角
                    else:
                        ok_ = (_unexplained(ink, o, (cur.c + s.c) / 2, cur.hi, s.lo, cur.t, xs_, 1.1 * u) <= 0.5 * u
                               and dangling(o, cur.c, cur.hi, 1, cur.t) and dangling(o, s.c, s.lo, -1, s.t))
                    if ok_ and g > 2.6 * u and _turns(ink, perp[o], o, (cur.c + s.c) / 2, cur.hi, s.lo, u, tol):
                        ok_ = False
                    if ok_:
                        join = True                        # 很长的缺口：两个线头都得是悬空的（没拐弯、没接符号），才算同一根管被一排管打断
                        nb += 1
                    elif sub is not None and 0.5 * u <= g <= 2.6 * u:
                        k = sub.shape[0] // 2
                        a0_ = int(cur.hi) + 1
                        own = np.zeros(sub.shape[1], bool)     # 被跨过去的那根管自己占的几列不看
                        for (x_, t_) in xt_:
                            own[max(int(x_ - t_ / 2.0 - 1) - a0_, 0):max(int(x_ + t_ / 2.0 + 2) - a0_, 0)] = True
                        if own.any() and (~own).sum() >= 0.4 * g:
                            sub = sub[:, ~own]
                        up, dn = int(sub[:max(k - 2, 0)].sum()), int(sub[k + 3:].sum())
                        cover = sub.max(axis=0).mean()
                        if cover >= 0.7 and on <= 0.4 * g * max(3.0, cur.t) and max(up, dn) >= 0.6 * g and min(up, dn) <= 0.15 * max(up, dn) \
                                and up + dn <= max(4.5, 2.0 * cur.t) * g:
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
def _solid_triangle(b, u):
    """涂黑的三角（流向箭头的箭头尖）：不是字。"""
    if min(b.w, b.h) < 0.5 * u or not (0.36 * b.w * b.h <= b.area <= 0.68 * b.w * b.h):
        return False
    pts = cv2.findNonZero(b.mask.astype(np.uint8))
    hull = cv2.convexHull(pts)
    ha = cv2.contourArea(hull)
    if ha <= 0 or b.area < 0.86 * (ha + 0.5 * cv2.arcLength(hull, True)):
        return False                                           # 不是实心的凸图形
    _, tri = cv2.minEnclosingTriangle(hull)
    return tri is not None and ha >= 0.82 * cv2.contourArea(tri)


def pick_glyphs(blobs, u, skip=()):
    """像字的连通块：大小合适，而且能和邻居排成一串（横排，或竖排）。返回 {blob.i: 串号} 和串的列表。
    skip: 两头都顶着管线头的连通块——那是串在管上的符号，个头再像字也不是字。"""
    cand = [b for b in blobs if 0.3 * u <= max(b.w, b.h) <= 1.7 * u and b.area >= 4 and b.i not in skip
            and not (b.area >= 0.9 * b.w * b.h and min(b.w, b.h) >= 0.55 * u) and not _solid_triangle(b, u)]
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
    d = int(max(3, 2.5 * t))                               # 比线粗两倍半以上的实心小圆才算（按比例，不加固定的像素数）
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d))
    solid = cv2.dilate(cv2.erode(ink, k), k) & ink
    # 按连通块一个个看（不能只取最外层轮廓：图框是一圈粗线时，框里的东西全都算“里面”，一个也取不到）
    n_, lab_, st_, _ = cv2.connectedComponentsWithStats(solid, connectivity=8)
    out, rest = [], []
    k2 = np.ones((int(math.ceil(t)) + 2,) * 2, np.uint8)

    def in_arrow(cx, cy, r):
        """这个“圆点”其实是箭头肚子里能塞下的最大的圆：把细线磨掉以后，剩下的那一块是个实心三角。"""
        q = int(math.ceil(3.5 * r))
        X0, Y0 = max(int(cx) - q, 0), max(int(cy) - q, 0)
        win = cv2.morphologyEx(ink[Y0:int(cy) + q + 1, X0:int(cx) + q + 1], cv2.MORPH_OPEN, k2)
        n2, l2, s2, _c = cv2.connectedComponentsWithStats(np.ascontiguousarray(win), connectivity=4)
        j = int(l2[min(int(cy) - Y0, win.shape[0] - 1), min(int(cx) - X0, win.shape[1] - 1)])
        if not j:
            return False
        x, y, w, h, a = (int(v) for v in s2[j])
        if x == 0 or y == 0 or x + w == win.shape[1] or y + h == win.shape[0]:
            return False
        hull = cv2.convexHull(cv2.findNonZero((l2[y:y + h, x:x + w] == j).astype(np.uint8)))
        ha = cv2.contourArea(hull)                             # 三角的尖被磨掉一点以后还占外接三角形的八成以上，圆只占六成
        return ha > 0 and a >= 0.86 * (ha + 0.5 * cv2.arcLength(hull, True)) and ha >= 0.8 * cv2.contourArea(cv2.minEnclosingTriangle(hull)[1])

    for i in range(1, n_):
        x, y, w, h, _a = (int(v) for v in st_[i])
        if max(w, h) > 25 * u or max(w, h) < 0.3 * u:
            continue
        cc, _ = cv2.findContours((lab_[y:y + h, x:x + w] == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c = max(cc, key=cv2.contourArea) + np.array([[x, y]])
        if not (0.4 * u <= max(w, h) <= 2.0 * u) or min(w, h) < 0.75 * max(w, h):
            rest.append((x, y, w, h, c))
            continue
        (cx, cy), r = cv2.minEnclosingCircle(c)
        if cv2.contourArea(c) >= 0.74 * math.pi * r * r and r >= 1.5:
            if in_arrow(cx, cy, r):
                continue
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


def split_circle_rows(lab, groups, u, t=2.0):
    """几个带字的圆圈紧挨着排成一排（旁边还可能粘着连接点、节流符号），会连成一个块：把每个圆单独切出来，
    免得各自的管线在这里短接。找圆用的是“圆环围出来的那个洞”——洞是圆的，直径两三个字高。返回切了几个块。"""
    n_split = 0
    nxt = max(groups) + 1 if groups else 1
    H, W = lab.shape
    for gid, g in list(groups.items()):
        if g["kind"] != "sym":
            continue
        x0, y0, x1, y1 = g["bbox"]
        w, h = x1 - x0 + 1, y1 - y0 + 1
        if min(w, h) < 2.2 * u or max(w, h) < 4.0 * u or max(w, h) > 40 * u:
            continue
        mg = 2                                             # 标签图是膨胀过的，比外框大一圈
        X0, Y0 = max(x0 - mg, 0), max(y0 - mg, 0)
        sub = lab[Y0:min(y1 + 1 + mg, H), X0:min(x1 + 1 + mg, W)]
        m = (sub == gid).astype(np.uint8)
        cnts, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        if hier is None:
            continue
        circles = []
        for c, hh in zip(cnts, hier[0]):
            if hh[3] < 0:
                continue                                   # 外轮廓
            a = cv2.contourArea(c)
            (cx, cy), r = cv2.minEnclosingCircle(c)
            if 0.9 * u <= r <= 3.2 * u and a >= 0.8 * math.pi * r * r:
                circles.append((cx, cy, r))
        if len(circles) < 2:
            continue
        yy, xx = np.mgrid[:sub.shape[0], :sub.shape[1]]
        dist = [(xx - cx) ** 2 + (yy - cy) ** 2 for (cx, cy, r) in circles]
        near = np.argmin(np.stack(dist), axis=0)
        for k, (cx, cy, r) in enumerate(circles):
            rr = r + t + 3
            sel = (sub == gid) & (near == k) & (dist[k] <= rr * rr)
            if not sel.any():
                continue
            ys, xs = np.nonzero(sel)
            nid = nxt
            nxt += 1
            sub[sel] = nid
            groups[nid] = {"id": nid, "bbox": (X0 + int(xs.min()) + 1, Y0 + int(ys.min()) + 1, X0 + int(xs.max()) - 1, Y0 + int(ys.max()) - 1),
                           "kind": "sym", "area": int(sel.sum()), "ports": 0, "round": True}
        # 相邻两个圆之间留一条缝，免得管线的接触带同时碰到两个
        ids = sub.copy()
        ids[~np.isin(sub, list(range(nxt - len(circles), nxt)))] = 0
        seam = (cv2.dilate(ids.astype(np.float32), np.ones((3, 3), np.uint8)) != ids) & (ids > 0) & \
               (cv2.erode(np.where(ids > 0, ids, 1e9).astype(np.float32), np.ones((3, 3), np.uint8)) != ids)
        sub[seam] = 0
        rest = sub == gid
        if rest.sum() < 6:
            g["kind"] = "noise"
        else:
            ys, xs = np.nonzero(rest)
            g["bbox"] = (X0 + int(xs.min()) + 1, Y0 + int(ys.min()) + 1, X0 + int(xs.max()) - 1, Y0 + int(ys.max()) - 1)
            g["area"] = int(rest.sum())
            if max(xs.max() - xs.min(), ys.max() - ys.min()) < 0.8 * u:
                g["kind"] = "noise"
        n_split += 1
    return n_split


def open_boxes(lab, groups, sym, u, t=2.0):
    """一个方框里装着两个以上的符号（一组阀），进出的短线又把它们和框连成了一整块：把框剥掉，里面的符号各算各的。
    只装着一个符号的框不动（那是一个带框的仪表）。返回剥了几个。"""
    n_open = 0
    nxt = max(groups) + 1 if groups else 1
    tb = int(round(t)) + 3
    for gid, g in list(groups.items()):
        if g["kind"] != "sym":
            continue
        x0, y0, x1, y1 = g["bbox"]
        w, h = x1 - x0 + 1, y1 - y0 + 1
        if min(w, h) < 2.5 * u or max(w, h) > 14 * u:
            continue
        sub = lab[y0:y1 + 1, x0:x1 + 1]
        m = (sub == gid)
        cov = sorted((m[:3].any(axis=0).mean(), m[-3:].any(axis=0).mean(), m[:, :3].any(axis=1).mean(), m[:, -3:].any(axis=1).mean()))
        if cov[2] < 0.85 or cov[0] < 0.5:
            continue                                           # 四条边不齐，不是方框（允许两条边被连接点、进出的管打断）
        inner = np.zeros_like(m, np.uint8)
        inner[tb:-tb, tb:-tb] = m[tb:-tb, tb:-tb]
        n, il, st, _ = cv2.connectedComponentsWithStats(inner, connectivity=8)
        ink_in = sym[y0:y1 + 1, x0:x1 + 1] > 0
        # 标签图比墨迹胖一圈，框边的那圈会剩下细条：里面没有墨迹的不算
        parts = [k for k in range(1, n) if max(st[k][2], st[k][3]) >= 0.9 * u and (ink_in & (il == k)).sum() >= 0.5 * u]
        others = 0                                             # 框里另外自成一块的符号
        for j in np.unique(sub):
            j = int(j)
            if j and j != gid and groups[j]["kind"] == "sym":
                bx0, by0, bx1, by1 = groups[j]["bbox"]
                if bx0 >= x0 and by0 >= y0 and bx1 <= x1 and by1 <= y1 and max(bx1 - bx0, by1 - by0) >= 0.9 * u:
                    others += 1
        if len(parts) + others < 2:
            continue
        for k in range(1, n):
            px, py, pw, ph, pa = (int(v) for v in st[k])
            sel = il == k
            nid = nxt
            nxt += 1
            sub[sel] = nid
            mk = sel[py:py + ph, px:px + pw] & ink_in[py:py + ph, px:px + pw]
            kind = classify_group(mk, pw - 2, ph - 2, int(mk.sum()), u, t) if max(pw, ph) >= 0.35 * u else "noise"
            groups[nid] = {"id": nid, "bbox": (x0 + px + 1, y0 + py + 1, x0 + px + pw - 2, y0 + py + ph - 2),
                           "kind": "sym" if kind == "dot" else kind, "area": int(mk.sum()), "ports": 0}
        g["kind"] = "bigframe"
        n_open += 1
    return n_open


def mark_round(lab, groups, u):
    """给空心圆圈打记号。圆圈只认正对着接上来的线：别的线、连接点从旁边擦过去不算连上。"""
    n = 0
    for gid, g in groups.items():
        if g["kind"] != "sym" or g.get("round"):
            continue
        x0, y0, x1, y1 = g["bbox"]
        w, h = x1 - x0 + 1, y1 - y0 + 1
        if not (2.2 * u <= min(w, h) and max(w, h) <= 6.5 * u) or abs(w - h) > 0.15 * max(w, h):
            continue
        m = (lab[y0:y1 + 1, x0:x1 + 1] == gid).astype(np.uint8)
        pts = cv2.findNonZero(m)
        if pts is None or len(pts) < 8:
            continue
        fill = cv2.contourArea(cv2.convexHull(pts)) / float(w * h)
        core = m[int(h * 0.3):int(h * 0.7) + 1, int(w * 0.3):int(w * 0.7) + 1]
        if 0.68 <= fill <= 0.86 and not core.any() and g["area"] <= 0.45 * w * h:
            g["round"] = True
            n += 1
    return n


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
            cc, hh = cv2.findContours(m8, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
            hole = max((cv2.contourArea(c) for c, h_ in zip(cc, hh[0]) if h_[3] >= 0), default=0.0)
            around = cv2.contourArea(cv2.convexHull(cv2.findNonZero(m8)))     # 圆圈被接上来的管切开一个口子时没有洞，但还是绕了一大圈
            if hole < 0.25 * w * h and (around < 0.6 * w * h or small < 2.0 * u):   # 围成一圈的细线是符号的外框，不是导线
                return "stub"                              # 一根细线（圆角弯头、斜线）：当导线
    if small >= 1.6 * u and area <= 0.45 * w * h:
        e = int(max(t + 2, 0.4 * u))                           # 框线可能比管线粗，分辨率高的时候差得更明显
        inner = mask[e:-e, e:-e] if mask.shape[0] > 2 * e and mask.shape[1] > 2 * e else mask[:0]
        if inner.sum() <= 0.12 * area:
            return "frame"                                 # 空心方框
    cnts, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    pts = np.vstack(cnts)
    hull = cv2.convexHull(pts)
    ha = cv2.contourArea(hull) / max(1.0, (w - 1) * (h - 1))
    if big <= 1.9 * u and small >= 0.7 * big and 0.66 <= ha <= 0.9 and small >= 0.4 * u:
        return "dot"
    if 0.7 * u <= big <= 2.8 * u and small >= 0.45 * big and 0.38 <= ha <= 0.72 and len(hull) >= 3:
        _, tri = cv2.minEnclosingTriangle(hull.astype(np.float32))
        # 外形稍胖一点的三角只有涂实的才算箭头：空心的三角外形是单向阀、流量计这类设备
        if tri is not None and cv2.contourArea(tri) <= 1.25 * max(cv2.contourArea(hull), 1.0) \
                and (ha <= 0.64 or area >= 0.8 * cv2.contourArea(hull)):
            return "arrow"
    # 箭头尖上还带着一小截管（管在箭头处被切断后剩下的）：把细的那几行、几列去掉再看是不是三角
    m8 = mask.astype(np.uint8)
    for axis in (1, 0):
        wide = m8.sum(axis=axis) > t + 2
        if wide.any() and not wide.all():
            core = m8[wide, :] if axis == 1 else m8[:, wide]
            ys, xs = np.nonzero(core)
            if len(ys) < 12:
                continue
            ch_, cw_ = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
            cb, cs = max(ch_, cw_), min(ch_, cw_)
            hull2 = cv2.convexHull(cv2.findNonZero(core))
            ha2 = cv2.contourArea(hull2) / max(1.0, (cw_ - 1) * (ch_ - 1))
            if 0.7 * u <= cb <= 2.8 * u and cs >= 0.45 * cb and 0.38 <= ha2 <= 0.72 and len(hull2) >= 3 and core.sum() >= 0.6 * area \
                    and core.sum() >= 0.8 * cv2.contourArea(hull2):
                _, tri = cv2.minEnclosingTriangle(hull2.astype(np.float32))
                if tri is not None and cv2.contourArea(tri) <= 1.25 * max(cv2.contourArea(hull2), 1.0):
                    return "arrow"
    return "sym"


# ------------------------------------------------------------------ 管网
def _half_arrow(lab, gid, g, pipes, u):
    x0, y0, x1, y1 = g["bbox"]
    w, h = x1 - x0 + 1, y1 - y0 + 1
    big, small = max(w, h), min(w, h)
    if not (0.7 * u <= big <= 2.2 * u and small <= 0.8 * u and g["area"] >= 0.35 * w * h):
        return False
    o = "h" if w >= h else "v"
    lo, hi, e0, e1 = (x0, x1, y0, y1) if o == "h" else (y0, y1, x0, x1)
    for p in pipes:
        if p.o != o or p.lo > lo + 0.15 * big or p.hi < hi - 0.15 * big:
            continue
        if min(abs(e0 - p.c), abs(e1 - p.c)) > p.t / 2 + 2.5:
            continue
        m = (lab[y0:y1 + 1, x0:x1 + 1] == gid).astype(np.uint8)
        hull = cv2.convexHull(cv2.findNonZero(m))
        ha = cv2.contourArea(hull)
        if g["area"] < 0.8 * ha or not 0.35 <= ha / max((w - 1) * (h - 1), 1) <= 0.72:
            continue
        _, tri = cv2.minEnclosingTriangle(hull.astype(np.float32))
        if tri is not None and cv2.contourArea(tri) <= 1.35 * ha:
            return True
    return False


def analyze(gray, cfg=None, font=None):
    """灰度图 → {"u","pipes","groups","nodes","edges","strings","dash_runs","stats"}，坐标是像素。"""
    cfg = cfg or {}
    ink, bg = binarize(gray)
    u = cfg.get("unit_px") or text_height(ink)
    tol = max(2.0, 0.3 * u)
    segs = find_lines(ink, u)
    lp = cfg.get("pipe_min_u", 1.8) * u
    long0 = [s for s in segs if s.length >= lp]
    markers = find_markers(ink, u, line_weight(long0, 0.5))
    ink_nm = ink.copy()
    for (cx, cy, r_) in markers:
        cv2.circle(ink_nm, (int(round(cx)), int(round(cy))), int(round(r_ + 2)), 0, -1)
    segs = [s for s in segs if s.length > 4 * u or not _inside_solid(ink_nm, s)]
    segs, n_solid = cut_solids(segs, ink_nm, u)
    dash_runs = find_dashes(segs, ink, u, tol, markers)
    n_closed = close_frames(dash_runs, ink, u)
    boxed = find_small_boxes(segs, ink, u, tol)
    lp = cfg.get("pipe_min_u", 1.8) * u
    strokes, shells = symbol_strokes(ink, [s for s in segs if not s.dash and id(s) not in boxed and s.length >= lp], u)
    strokes = set(strokes) | {id(s) for s in segs if not s.dash and id(s) not in boxed and _arc_flat(ink, s, u)}
    pipes0 = [s for s in segs if not s.dash and id(s) not in boxed and id(s) not in strokes and s.length >= lp]
    tmed = line_weight(pipes0, 0.5)
    for s in pipes0:
        s.frame = s.t >= max(2.5 * tmed, tmed + 3)             # 特别粗的线是图框
    border = page_border(pipes0, ink.shape, tol)
    for s in border:
        s.frame = True
    for (_, _, walls) in shells:
        for s in walls:
            s.frame = True                                     # 带封头的罐、塔：直边不是管
    tanks = find_tanks([s for s in pipes0 if not s.frame], u, tol)
    for rect in tanks:
        for s in rect:
            s.frame = True                                     # 和粗线画的槽体一样处理：四条边合成一个大件
    line_mask = paint(ink.shape, pipes0 + [s for s in segs if s.dash])
    kept, n_shadow = drop_shadows([s for s in pipes0 if not s.frame], u)
    pipes, n_break, n_hop = bridge(kept, ink, u, tol)
    H, W = ink.shape
    mlab = np.zeros((H, W), np.int32)
    for k, (cx, cy, r_) in enumerate(markers):
        cv2.circle(mlab, (int(round(cx)), int(round(cy))), int(round(r_ + 2)), k + 1, -1)
    line_mask[mlab > 0] = 1

    # 剩下的墨迹：字、符号
    frame_mask = paint(ink.shape, [s for s in segs if id(s) in strokes])
    blobs, _ = find_blobs(ink, np.maximum(line_mask, frame_mask), u)
    edge_mask = np.maximum(frame_mask, paint(ink.shape, [s for s in segs if id(s) in boxed]))
    rest = ink & (1 - (line_mask & (1 - edge_mask)))           # 框边、符号的边被管线顶到的那几个像素留着，免得被切成两半
    Hh, Ww = ink.shape
    for s in pipes0:
        if s.dash or s.t < 3:                                  # 两个像素以内的口子，后面给符号归块时自己会合上
            continue
        k = int(s.t) + 2
        half = int(math.ceil(s.t / 2.0)) + 1
        c = int(round(s.c))
        for end, sgn in ((int(s.lo), 1), (int(s.hi), -1)):
            a, b = (end, end + k) if sgn > 0 else (end - k + 1, end + 1)
            if s.o == "v":
                ya, yb, xa, xb = max(a, 0), min(b, Hh), max(c - half, 0), min(c + half + 1, Ww)
                side1 = rest[ya:yb, max(xa - 2, 0):xa].any()
                side2 = rest[ya:yb, xb:xb + 2].any()
            else:
                xa, xb, ya, yb = max(a, 0), min(b, Ww), max(c - half, 0), min(c + half + 1, Hh)
                side1 = rest[max(ya - 2, 0):ya, xa:xb].any()
                side2 = rest[yb:yb + 2, xa:xb].any()
            if side1 and side2:
                rest[ya:yb, xa:xb] = ink[ya:yb, xa:xb]
    # 两个以上的管线头顶在同一个连通块上：它是串在管上的符号（阀的个头常常和字差不多，光看大小分不开）
    blab = np.zeros((Hh, Ww), np.int32)
    for b in blobs:
        x0, y0, x1, y1 = b.bbox
        blab[y0:y1 + 1, x0:x1 + 1][b.mask] = b.i + 1
    hits = {}
    for s in pipes:
        k = int(s.t) + 3
        hw_ = max(1, int(math.ceil(s.t / 2.0)))
        c = int(round(s.c))
        for a_, b_ in ((int(s.lo) - k, int(s.lo)), (int(s.hi) + 1, int(s.hi) + k + 1)):
            a_, b_ = max(a_, 0), max(b_, 0)
            win = blab[max(c - hw_, 0):c + hw_ + 1, a_:b_] if s.o == "h" else blab[a_:b_, max(c - hw_, 0):c + hw_ + 1]
            for i in np.unique(win):
                if i:
                    hits[int(i) - 1] = hits.get(int(i) - 1, 0) + 1
    owner, strings = pick_glyphs(blobs, u, {i for i, n_ in hits.items() if n_ >= 2})
    if font is not None:                                       # 认不出字的短串多半是符号的碎片，放回符号里
        from .rtext import string_glyphs
        kept = []
        for o, bl in strings:
            sc = [font.read(c)[1] for _, c in string_glyphs(o, bl, u)]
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
            if x1 - x0 >= 0.7 * W or y1 - y0 >= 0.7 * H:
                border += [thick[i] for i in ids if thick[i] not in border]
            if x1 - x0 >= 0.7 * W or y1 - y0 >= 0.7 * H or len(ids) < 2:
                continue
            equip[k] = (int(x0), int(y0), int(x1), int(y1))
            for i in ids:
                b = bx[i]
                elab[max(int(b[1]), 0):int(b[3]) + 1, max(int(b[0]), 0):int(b[2]) + 1] = k
    for (bx_, ring_, walls) in shells:                         # 外壳整圈（直边 + 封头的弧）算一个大件
        k = max(equip, default=0) + 1001
        X0, Y0, X1, Y1 = bx_
        equip[k] = (X0, Y0, X1 - 1, Y1 - 1)
        sub = elab[Y0:Y1, X0:X1]
        sub[ring_] = k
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
        if kind == "sym":
            # 两个连接点挨在一起，圆环重叠的那一片：它只是把这两个连接点连起来的导线，不是符号（画面放大后这一片变厚，别当成设备）
            mk_ = mlab[y:y + h, x:x + w][m]
            if (mk_ > 0).mean() >= 0.7 and len(np.unique(mk_[mk_ > 0])) >= 2:
                kind = "stub"
        groups[i] = {"id": i, "bbox": (x + r, y + r, x + w - 1 - r, y + h - 1 - r), "kind": kind, "area": int(m.sum()), "ports": 0}
    for (bx_, ring_, walls) in shells:                         # 封头的弧已经算在外壳里了，不再另当导线
        X0, Y0, X1, Y1 = bx_
        ids_, cnt_ = np.unique(lab[Y0:Y1, X0:X1][ring_], return_counts=True)
        for j, c_ in zip(ids_, cnt_):
            j = int(j)
            if j and groups[j]["kind"] in ("stub", "sym", "noise") and c_ >= 0.5 * groups[j]["area"]:
                groups[j]["kind"] = "merged"
    n_half = 0
    for gid, g in groups.items():                              # 粗管穿过实心箭头，箭头被管切成上下两半：每一半是贴着管的实心小三角，不是符号
        if g["kind"] in ("sym", "stub") and _half_arrow(lab, gid, g, pipes, u):
            g["kind"] = "noise"
            n_half += 1
        elif g["kind"] == "sym" and max(g["bbox"][2] - g["bbox"][0], g["bbox"][3] - g["bbox"][1]) < 2.8 * u:
            x0, y0, x1, y1 = g["bbox"]                         # 两半在箭头尖上还连着：把管补回去，看是不是一个实心三角
            m = (lab[y0:y1 + 1, x0:x1 + 1] == gid) & (sym[y0:y1 + 1, x0:x1 + 1] > 0)
            full = m | ((ink[y0:y1 + 1, x0:x1 + 1] > 0) & (line_mask[y0:y1 + 1, x0:x1 + 1] > 0))
            if full.sum() > 1.1 * m.sum() and _solid_triangle(SimpleNamespace(mask=full, w=x1 - x0 + 1, h=y1 - y0 + 1, area=int(full.sum())), u):
                g["kind"] = "arrow"
                n_half += 1
    n_check = 0
    for gid, g in groups.items():
        if g["kind"] != "arrow":
            continue
        x0, y0, x1, y1 = g["bbox"]
        size = max(x1 - x0, y1 - y0) + 1
        for p in pipes:
            if p.length > 1.7 * size or p.length < 0.6 * size:
                continue
            if p.o == "v":
                near = min(abs(p.c - x0), abs(p.c - x1)) <= p.t + max(3, 0.2 * size) and abs((p.lo + p.hi) / 2 - (y0 + y1) / 2) <= 0.3 * size
            else:
                near = min(abs(p.c - y0), abs(p.c - y1)) <= p.t + max(3, 0.2 * size) and abs((p.lo + p.hi) / 2 - (x0 + x1) / 2) <= 0.3 * size
            if not near:
                continue
            ys, xs, m = p.px
            grow = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            sub = lab[ys, xs]
            sub[grow & (sub == 0)] = gid
            g["kind"] = "sym"
            g["bbox"] = (min(x0, xs.start), min(y0, ys.start), max(x1, xs.stop - 1), max(y1, ys.stop - 1))
            pipes.remove(p)
            n_check += 1
            break
    n_boxes = open_boxes(lab, groups, sym, u, tmed)
    n_rows = split_circle_rows(lab, groups, u, tmed)
    n_round = mark_round(lab, groups, u)
    # 小方框当成一个单元：框里的符号、短线都并进来，管线穿过框边的地方是接口；大方框只是个框，不导通
    unit_max = cfg.get("unit_box_u", 9.0) * u
    for i, g in list(groups.items()):
        if g["kind"] != "frame":
            continue
        x0, y0, x1, y1 = g["bbox"]
        if max(x1 - x0, y1 - y0) > unit_max:
            # 大的空心框一般只是围栏；但框里直接写着字的（接续符号、标注框）是一个带字的符号
            if any(abs(lx0 - x0) <= 0.6 * u and abs(ly0 - y0) <= 0.6 * u and abs(lx1 - x1) <= 0.6 * u and abs(ly1 - y1) <= 0.6 * u
                   for (lx0, ly0, lx1, ly1) in getattr(symbol_strokes, "labelled", ())):
                g["kind"] = "sym"
                g["unit"] = True
                continue
            g["kind"] = "bigframe"
            continue
        sub = lab[y0:y1 + 1, x0:x1 + 1]
        inner = 0
        for j in np.unique(sub):
            j = int(j)
            if j and j != i and groups[j]["kind"] == "sym":
                bx0, by0, bx1, by1 = groups[j]["bbox"]
                if bx0 >= x0 - 2 and by0 >= y0 - 2 and bx1 <= x1 + 2 and by1 <= y1 + 2 and max(bx1 - bx0, by1 - by0) >= 0.9 * u:
                    inner += 1
        if inner >= 2:
            g["kind"] = "bigframe"                             # 框里有两个以上的符号（一组阀）：框只是围栏，里面各算各的
            continue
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

    def vertex(p, hw=1):
        x, y = int(round(p[0])), int(round(p[1]))
        if 0 <= x < W and 0 <= y < H:
            y0, y1, x0, x1 = max(y - hw, 0), y + hw + 1, max(x - hw, 0), x + hw + 1
            mk = int(mlab[y0:y1, x0:x1].max())
            if mk:
                return ("m", mk)
            g = int(lab[y0:y1, x0:x1].max())
            if g and groups[g]["kind"] in ("stub", "sym", "arrow") and not groups[g].get("round"):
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
    graze, round_end, tee_end, has_att, sym_end, side_att = [], [], set(), set(), set(), []
    for p in pipes:
        c = int(round(p.c))
        a, b = max(int(p.lo) - reach, 0), int(p.hi) + reach + 1
        hw = max(1, int(math.ceil(p.t / 2.0)))                 # 往两侧看多宽跟着线的粗细走：线粗了，贴着它的符号离中线也远了
        if p.o == "h":
            band = lab[max(c - hw, 0):c + hw + 1, a:min(b, W)].max(axis=0)
            mband = mlab[max(c - hw, 0):c + hw + 1, a:min(b, W)].max(axis=0)
        else:
            band = lab[a:min(b, H), max(c - hw, 0):c + hw + 1].max(axis=1)
            mband = mlab[a:min(b, H), max(c - hw, 0):c + hw + 1].max(axis=1)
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
                arrows.append((p, (s0 + s1) / 2, g))           # 箭头本身当导线：管在箭头处被切断的、箭头顶着符号的，都靠它接上
            if kind in ("noise", "bigframe", "merged"):
                continue
            at_lo, at_hi = s0 <= p.lo + reach, s1 >= p.hi - reach
            if at_lo and at_hi and kind == "sym" and p.length > 4 * u:
                continue                                       # 一个大框把整根线罩住了，不算接口
            t0, t1 = max(s0, p.lo), min(s1, p.hi)
            if kind == "mark":
                t0 = t1 = min(max((s0 + s1) / 2, p.lo), p.hi)
            if kind == "sym" and groups[g].get("round"):
                if not (at_lo or at_hi):
                    bx0, by0, bx1, by1 = groups[g]["bbox"]
                    mid, half = ((by0 + by1) / 2, (by1 - by0) / 2) if p.o == "h" else ((bx0 + bx1) / 2, (bx1 - bx0) / 2)
                    if abs(c - mid) >= 0.7 * half:             # 没从圆心附近穿过，只是擦着边
                        graze.append((p, t0, t1, g))
                        continue
                elif not (at_lo and at_hi):
                    key = "lo" if at_lo else "hi"
                    round_end.append((p, t0, t1, g, key))      # 线头顶着圆圈：等管和管的关系算完再定
                    ends[key] = g
                    continue
            if kind == "sym":
                has_att.add(g)
                if at_lo:
                    sym_end.add((id(p), "lo"))
                if at_hi:
                    sym_end.add((id(p), "hi"))
                if not (at_lo or at_hi) and not groups[g].get("unit"):
                    bx0, by0, bx1, by1 = groups[g]["bbox"]
                    a_, b_ = (by0, by1) if p.o == "h" else (bx0, bx1)
                    if a_ >= c - p.t - 2 or b_ <= c + p.t + 2:     # 整个符号在管的一侧：是侧面接上来的分支
                        tm_ = (t0 + t1) / 2
                        pts.append(p.pt(tm_))
                        nd_ = ("p", len(pts) - 1)
                        att[id(p)].append((tm_, tm_, nd_))
                        side_att.append((nd_, ("g", g), p.pt(tm_)))
                        continue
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
            att[id(p)].append((t_end, t_end, ("e", e) if e else vertex(p.pt(t_end), hw)))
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
            if end_h != end_v:
                # 线头其实是扎进一个符号里的，另一根线只是贴着符号从这里穿过去：没有连接点就算交叉，不算 T 接
                e_ = (id(h), "lo" if v.c - h.lo <= te else "hi") if end_h else (id(v), "lo" if h.c - v.lo <= te else "hi")
                y, x = int(round(h.c)), int(round(v.c))
                if e_ in sym_end and not int(mlab[max(y - 2, 0):y + 3, max(x - 2, 0):x + 3].max()):
                    n_cross += 1
                    continue
            if end_h or end_v:
                node = vertex(p, max(1, int(math.ceil(max(h.t, v.t) / 2.0))))
                n_tee += 1
                if end_h:
                    tee_end.add((id(h), "lo" if v.c - h.lo <= te else "hi"))
                if end_v:
                    tee_end.add((id(v), "lo" if h.c - v.lo <= te else "hi"))
            else:
                y, x = int(round(h.c)), int(round(v.c))
                mk = int(mlab[max(y - 2, 0):y + 3, max(x - 2, 0):x + 3].max())
                if not mk:
                    n_cross += 1
                    continue
                node = ("m", mk)
            att[id(h)].append((min(max(v.c, h.lo), h.hi),) * 2 + (node,))
            att[id(v)].append((min(max(h.c, v.lo), v.hi),) * 2 + (node,))
    # 圆圈：线头正对着顶上来才算接上。线头同时是和另一根管的 T 接/拐角时，圆圈只是紧挨着；擦边的也一样。
    # 这两种只在圆圈没有别的接管时才算数。
    late = []
    for (p, t0, t1, g, key) in round_end:
        if (id(p), key) in tee_end:
            late.append((p, t0, t1, g))
        else:
            att[id(p)].append((t0, t1, ("g", g)))
            has_att.add(g)
    late += graze
    lone = {g for (_, _, _, g) in late if g not in has_att}
    for (p, t0, t1, g) in late:
        if g in lone:
            att[id(p)].append((t0, t1, ("g", g)))
    has_att |= lone
    # 边
    raw = []
    for p in pipes:
        lst = sorted(att[id(p)], key=lambda t: (t[0], t[1]))
        for (a0, a1, na), (b0, b1, nb_) in zip(lst, lst[1:]):
            if na == nb_ or b0 - a1 < 0:
                continue
            raw.append((na, nb_, [p.pt(a1), p.pt(b0)]))
    for (nd_, gnode, pt_) in side_att:
        raw.append((nd_, gnode, [pt_, pt_]))
    # 管线头上的箭头直接顶着一个符号（带字的圆圈、设备）：算接上
    wired = {nd for (a_, b_, _) in raw for nd in (a_, b_)}
    k5 = np.ones((5, 5), np.uint8)
    for gid, g in groups.items():
        if g["kind"] != "arrow" or ("g", gid) not in wired:
            continue
        x0, y0, x1, y1 = g["bbox"]
        X0, Y0 = max(x0 - 4, 0), max(y0 - 4, 0)
        sub = lab[Y0:y1 + 5, X0:x1 + 5]
        near = cv2.dilate((sub == gid).astype(np.uint8), k5) > 0
        for j in np.unique(sub[near]):
            j = int(j)
            if j and j != gid and groups[j]["kind"] == "sym":
                ctr = ((x0 + x1) / 2, (y0 + y1) / 2)
                raw.append((("g", gid), ("g", j), [ctr, ctr]))
    # 符号直接贴着连接点（中间那一小截线短到算不上管）：也算连上
    linked = {(a_[1], b_[1]) if a_[0] == "m" else (b_[1], a_[1]) for (a_, b_, _) in raw
              if {a_[0], b_[0]} == {"m", "g"}}                  # 已经靠一小段管连上的（连接点, 符号）
    for k, (cx, cy, r_) in enumerate(markers):
        rr = int(round(r_ + 4))
        x0, y0 = max(int(cx) - rr, 0), max(int(cy) - rr, 0)
        sub = lab[y0:int(cy) + rr + 1, x0:int(cx) + rr + 1]
        yy, xx = np.ogrid[:sub.shape[0], :sub.shape[1]]
        ring = ((xx + x0 - cx) ** 2 + (yy + y0 - cy) ** 2 <= rr * rr)
        for g in np.unique(sub[ring]):
            if g and groups[int(g)]["kind"] in ("sym", "stub"):
                if groups[int(g)].get("round") and int(g) in has_att:
                    continue                                   # 圆圈自己有接管，连接点只是挨着
                if (k + 1, int(g)) in linked:
                    continue                                   # 已经连着了，不重复算一个接口
                raw.append((("m", k + 1), ("g", int(g)), [(cx, cy), (cx, cy)]))
    adj = {}
    for k, (a, b, _) in enumerate(raw):
        adj.setdefault(a, []).append((b, k))
        adj.setdefault(b, []).append((a, k))
    seen_n, dropped, loose = set(), 0, []

    def on_border(q):
        return any((abs(q[1] - b.c) <= tol + b.t and b.lo - tol <= q[0] <= b.hi + tol) if b.o == "h" else
                   (abs(q[0] - b.c) <= tol + b.t and b.lo - tol <= q[1] <= b.hi + tol) for b in border)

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
        if not solid and border and any(on_border(q) for k in ks for q in (raw[k][2][0], raw[k][2][-1])):
            for nd in comp:                                    # 接在图框上、又不带任何符号的线：标题栏、表格，不是管
                del adj[nd]
            dropped += 1
            continue
        if not solid and total < 10 * u:
            # 两头都紧挨着一根横穿过去的管：是一根管被两边的管截出来的一小段，留着，后面和对面的线头接上
            ends_ = [nd for nd in comp if len(adj[nd]) == 1]
            faced = 0
            for nd in ends_:
                o2, k2 = adj[nd][0]
                pl = raw[k2][2]
                tip, far = (pl[0], pl[-1]) if raw[k2][0] == nd else (pl[-1], pl[0])
                if nd[0] == "g":
                    bx = groups[nd[1]]["bbox"]
                    ctr = ((bx[0] + bx[2]) / 2.0, (bx[1] + bx[3]) / 2.0)
                    if abs(ctr[0] - tip[0]) + abs(ctr[1] - tip[1]) >= 2:
                        tip, far = ctr, tip
                dx_, dy_ = tip[0] - far[0], tip[1] - far[1]
                if abs(dx_) + abs(dy_) < 2:
                    continue
                o_ = "h" if abs(dx_) >= abs(dy_) else "v"
                sg_ = 1 if dx_ + dy_ > 0 else -1
                t_, c_ = (tip[0], tip[1]) if o_ == "h" else (tip[1], tip[0])
                if any(p.o != o_ and 0 < (p.c - t_) * sg_ <= 1.5 * u and p.lo < c_ - tol and p.hi > c_ + tol for p in pipes):
                    faced += 1
            if len(ends_) >= 2 and (faced == len(ends_) or (faced and len(ks) >= 2) or total >= 2 * u):
                continue
            for k in ks:
                (xa, ya), (xb, yb) = raw[k][2][0], raw[k][2][-1]
                if abs(xa - xb) + abs(ya - yb) >= 1.5 * u:
                    o_ = "h" if abs(xa - xb) >= abs(ya - yb) else "v"
                    loose.append((xa, ya, o_, 0, -1))
                    loose.append((xb, yb, o_, 0, -1))
            for nd in comp:
                del adj[nd]
            dropped += 1
    for (kind, g) in list(adj):
        if kind == "g":
            groups[g]["ports"] = len({k for (_, k) in adj[(kind, g)]})

    def is_dev(nd):
        return nd[0] == "e" or (nd[0] == "g" and groups[nd[1]]["kind"] == "sym")

    keep = {nd for nd in adj if is_dev(nd) or len(adj[nd]) != 2 or nd[0] == "m"}    # 连接点标记总是一个节点，哪怕只认出两根线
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
            d = {"type": "junction" if len(adj[nd]) >= 3 or (nd[0] == "m" and len(adj[nd]) == 2) else "open", "bbox": [x - 3, y - 3, x + 3, y + 3], "x": x, "y": y,
                 "ports": len(adj[nd]), "mark": nd[0] == "m"}
        d["id"] = f"n{len(nodes)}"
        name[nd] = d["id"]
        nodes.append(d)
    for gid, g in groups.items():
        if g["kind"] == "sym" and ("g", gid) not in adj and min(g["bbox"][2] - g["bbox"][0], g["bbox"][3] - g["bbox"][1]) >= 0.8 * u:
            x0, y0, x1, y1 = g["bbox"]
            nodes.append({"type": "device", "bbox": [x0, y0, x1, y1], "x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "ports": 0,
                          "gid": gid, "thick": False, "id": f"n{len(nodes)}"})
    edges, seen = [], set()
    for nd in sorted(keep, key=str):                           # 固定顺序：同一张图每次跑出来的结果要一模一样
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
    n_handle = 0
    for e in edges:
        if e["id"] in dead_e or len(e["points"]) != 2:
            continue
        a, b = byid[e["a"]], byid[e["b"]]
        if {a["type"], b["type"]} != {"device", "open"}:
            continue
        o_ = a if a["type"] == "open" else b
        (xa, ya), (xb, yb) = e["points"]
        if abs(xa - xb) + abs(ya - yb) <= 1.6 * u and len(inc.get(o_["id"], [])) == 1 and not o_.get("cap"):
            dead_e.add(e["id"])
            dead_n.add(o_["id"])
            n_handle += 1
    # 两头都悬空的线，线头隔着一小段干净的空白正对着另一条这种线的线头或拐角：是长划线画的框，不是管
    live = [e for e in edges if e["id"] not in dead_e]
    deg = {}
    for e in live:
        deg[e["a"]] = deg.get(e["a"], 0) + 1
        deg[e["b"]] = deg.get(e["b"], 0) + 1
    floats = [e for e in live if e["a"] != e["b"] and all(byid[n]["type"] == "open" and deg[n] == 1 and not byid[n].get("cap") for n in (e["a"], e["b"]))]
    tips = []
    for k, e in enumerate(floats):
        P = e["points"]
        for seq in (P, P[::-1]):
            q = next((q for q in seq[1:] if abs(q[0] - seq[0][0]) + abs(q[1] - seq[0][1]) >= 2), None)
            if q is None:
                continue
            dx, dy = seq[0][0] - q[0], seq[0][1] - q[1]
            tips.append((seq[0][0], seq[0][1], "h" if abs(dx) >= abs(dy) else "v", 1 if dx + dy > 0 else -1, k))
    matched = {}
    cand = tips + loose
    for (x, y, o, sgn, k) in tips:
        for (x2, y2, o2, sgn2, k2) in cand:
            if k2 == k:
                continue
            ahead, side = ((x2 - x) * sgn, abs(y2 - y)) if o == "h" else ((y2 - y) * sgn, abs(x2 - x))
            if not (0.3 * u <= ahead <= 6.5 * u and side <= 0.5 * u):
                continue
            if o2 == o and sgn2 == sgn:
                continue                                       # 朝同一个方向，不是面对面
            c, a, b = (y, min(x, x2), max(x, x2)) if o == "h" else (x, min(y, y2), max(y, y2))
            off, on, _ = _gap_ink(ink, o, c, a, b, 0.6 * u)
            if off <= 2 and (on <= 1 or (o2 != o and on <= 2.0 * u)):
                matched.setdefault(k, set()).add((x, y))
                if k2 >= 0:
                    matched.setdefault(k2, set()).add((x2, y2))
    n_bound = 0
    for k, e in enumerate(floats):
        if len(matched.get(k, ())) < 2:
            continue
        P = e["points"]
        for (xa, ya), (xb, yb) in zip(P, P[1:]):
            if abs(xa - xb) + abs(ya - yb) < 2:
                continue
            if abs(ya - yb) <= abs(xa - xb):
                dash_runs.append(("h", (ya + yb) / 2, min(xa, xb), max(xa, xb), tmed))
            else:
                dash_runs.append(("v", (xa + xb) / 2, min(ya, yb), max(ya, yb), tmed))
        dead_e.add(e["id"])
        dead_n.update((e["a"], e["b"]))
        n_bound += 1
    n_corner = 0
    for _pass in range(8):                                     # 一根管两头都可能要接：接完一轮，用新接成的管再找一轮
        # 断开式交叉正好落在拐角上：线头隔着一根横穿的管，对着另一根垂直的线的线头——这两个线头是同一根管的拐角
        live = [e for e in edges if e["id"] not in dead_e]
        deg = {}
        for e in live:
            deg[e["a"]] = deg.get(e["a"], 0) + 1
            deg[e["b"]] = deg.get(e["b"], 0) + 1
        otips = []
        for e in live:
            for nid, seq in ((e["a"], e["points"]), (e["b"], e["points"][::-1])):
                d = byid[nid]
                if d["type"] != "open" or deg[nid] != 1 or d.get("cap") or d.get("mark") or e["a"] == e["b"]:
                    continue
                # 线头上还带着一小截（短到没算成管的那一段，常常是拐角）：线头的位置和朝向按这一小截算
                p0 = [d["x"], d["y"]]
                seq = ([p0] + list(seq)) if abs(p0[0] - seq[0][0]) + abs(p0[1] - seq[0][1]) >= 2 else seq
                q = next((q for q in seq[1:] if abs(q[0] - seq[0][0]) + abs(q[1] - seq[0][1]) >= 2), None)
                if q is None:
                    continue
                dx, dy = seq[0][0] - q[0], seq[0][1] - q[1]
                otips.append((seq[0][0], seq[0][1], "h" if abs(dx) >= abs(dy) else "v", 1 if dx + dy > 0 else -1, e, nid))
        used_e, n_before = set(), n_corner
        perp_ = {o_: sorted((p.c, p.lo, p.hi, p.t) for p in pipes if p.o != o_) for o_ in ("h", "v")}
        # 对面也可以是一个连接点（圆环、圆点）：线在到达连接点之前被横穿的管打断了一下
        mk_r = {(round(cx), round(cy)): r_ for (cx, cy, r_) in markers}
        mk_tips = [(d["x"], d["y"], None, mk_r.get((round(d["x"]), round(d["y"])), 0.5 * u), None, d["id"])
                   for d in nodes if d.get("mark") and d["id"] not in dead_n]
        for (x, y, o, sgn, e, nid) in otips:
            if e["id"] in used_e:
                continue
            best = None
            for (x2, y2, o2, sgn2, e2, nid2) in otips + mk_tips:
                if e2 is e or (e2 is not None and e2["id"] in used_e):
                    continue
                face = e2 is not None and o2 == o                  # 两个线头在一条直线上面对面：一头是拐角上那一小截（短到没算成管）
                if face and sgn2 != -sgn:
                    continue
                ahead, side = ((x2 - x) * sgn, abs(y2 - y)) if o == "h" else ((y2 - y) * sgn, abs(x2 - x))
                if not (0.3 * u <= ahead <= 400.0 * u and side <= 0.5 * u):
                    continue
                lo_, hi_ = (min(x, x2), max(x, x2)) if o == "h" else (min(y, y2), max(y, y2))
                c_ = y if o == "h" else x
                xs_ = [p.c for p in pipes if p.o != o and lo_ < p.c < hi_ and p.lo < c_ - tol and p.hi > c_ + tol]
                ncr = len(xs_)
                if not ncr:
                    continue
                if face or ahead > 2 * cfg.get("break_u", 1.6) * u:
                    # 隔得远的：中间只能有横穿过去的那几根管，不能有别的东西
                    trim = 0 if face else (tmed + 2) if e2 is not None else (sgn2 + 3)      # 对面那根线（或连接点）自己的墨不算
                    a_, b_ = (lo_, hi_ - trim) if (x2 if o == "h" else y2) > (x if o == "h" else y) else (lo_ + trim, hi_)
                    off_, _, sub_ = _gap_ink(ink, o, c_, a_, b_, 0.8 * u, tmed)
                    if off_ > ncr * (tmed + 1) * 1.6 * u * 1.2 + 4:
                        continue
                    if _turns(ink, perp_[o], o, c_, a_, b_, u, tol):
                        continue
                    if ahead > 12.0 * u and _unexplained(ink, o, c_, a_, b_, tmed, xs_, 1.1 * u) > 0.5 * u:
                        continue                                   # 更远的：这一路上每一处都得说得清——线还在，或者是被横穿的管打断的口子
                if best is None or ahead < best[0]:
                    best = (ahead, x2, y2, e2, nid2)
            if best is None:
                continue
            _, x2, y2, e2, nid2 = best
            pa = e["points"] if e["b"] == nid else e["points"][::-1]          # 另一头 → 这个线头
            if e2 is None:                                                     # 接到连接点上
                edges.append({"id": f"c{n_corner}", "a": e["a"] if e["b"] == nid else e["b"], "b": nid2,
                              "points": [list(q) for q in pa] + [[x2, y2]]})
                byid[nid2]["ports"] = byid[nid2].get("ports", 0) + 1
                if byid[nid2]["type"] == "open" and byid[nid2]["ports"] >= 2:
                    byid[nid2]["type"] = "junction"
                used_e.add(e["id"])
                dead_e.add(e["id"])
                dead_n.add(nid)
                n_corner += 1
                continue
            pb = e2["points"] if e2["a"] == nid2 else e2["points"][::-1]      # 对面的线头 → 它的另一头
            edges.append({"id": f"c{n_corner}", "a": e["a"] if e["b"] == nid else e["b"], "b": e2["b"] if e2["a"] == nid2 else e2["a"],
                          "points": [list(q) for q in pa] + [[x2, y2]] + [list(q) for q in pb]})
            used_e.update((e["id"], e2["id"]))
            dead_e.update((e["id"], e2["id"]))
            dead_n.update((nid, nid2))
            n_corner += 1
        if n_corner == n_before:
            break
    # 连接点至少有三根线。两个连接点隔着横穿的管面对面、各自都还差一根：中间那一截太短，被两边的断口吃光了，把它们接上
    arms = {}
    for e in edges:
        if e["id"] not in dead_e:
            arms[e["a"]] = arms.get(e["a"], 0) + 1
            arms[e["b"]] = arms.get(e["b"], 0) + 1
    lack = [d for d in nodes if d.get("mark") and d["id"] not in dead_n and arms.get(d["id"], 0) == 2]
    n_facing = 0
    for i, a in enumerate(lack):
        for b in lack[i + 1:]:
            if arms[a["id"]] != 2 or arms[b["id"]] != 2:
                continue
            dx, dy = abs(a["x"] - b["x"]), abs(a["y"] - b["y"])
            o = "h" if dx >= dy else "v"
            if not (0.8 * u <= max(dx, dy) <= 4.0 * u and min(dx, dy) <= tol / 2):
                continue
            lo_, hi_, c_ = (min(a["x"], b["x"]), max(a["x"], b["x"]), a["y"]) if o == "h" else (min(a["y"], b["y"]), max(a["y"], b["y"]), a["x"])
            if any(p.o != o and lo_ < p.c < hi_ and p.lo < c_ - tol and p.hi > c_ + tol for p in pipes):
                edges.append({"id": f"f{n_facing}", "a": a["id"], "b": b["id"], "points": [[a["x"], a["y"]], [b["x"], b["y"]]]})
                for d in (a, b):
                    arms[d["id"]] += 1
                    d["ports"], d["type"] = arms[d["id"]], "junction"
                n_facing += 1
    # 前面为了等着接线而留下的小段，到这里两头还都悬空的：丢掉
    live = [e for e in edges if e["id"] not in dead_e]
    deg = {}
    for e in live:
        deg[e["a"]] = deg.get(e["a"], 0) + 1
        deg[e["b"]] = deg.get(e["b"], 0) + 1
    for e in live:
        if e["a"] == e["b"] or not all(byid[n]["type"] == "open" and deg[n] == 1 and not byid[n].get("cap") and not byid[n].get("mark") for n in (e["a"], e["b"])):
            continue
        P = e["points"]
        if sum(abs(xa - xb) + abs(ya - yb) for (xa, ya), (xb, yb) in zip(P, P[1:])) < 10 * u:
            dead_e.add(e["id"])
            dead_n.update((e["a"], e["b"]))
            dropped += 1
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
           "stats": {"line": round(float(tmed), 1), "segs": len(segs), "pipes": len(pipes), "dash_segs": sum(s.dash for s in segs), "dash_runs": len(dash_runs),
                     "boxed": len(boxed), "closed_frames": n_closed, "cut_solid": n_solid, "bridged_break": n_break, "bridged_hop": n_hop, "cross_pass": n_cross, "tee_corner": n_tee,
                     "strings": len(strings), "glyphs": len(owner),
                     "markers": len(markers), "half_arrows": n_half, "groups": {k: sum(1 for g in groups.values() if g["kind"] == k) for k in ("stub", "arrow", "sym", "bigframe", "merged", "noise")}, "units": sum(1 for g in groups.values() if g.get("unit")),
                     "devices": sum(1 for d in nodes if d["type"] == "device"), "junctions": sum(1 for d in nodes if d["type"] == "junction"),
                     "open": sum(1 for d in nodes if d["type"] == "open"), "edges": len(edges), "dropped_bits": dropped,
                     "underlines": n_under, "caps": n_cap, "thick_parts": len(equip), "circle_rows": n_rows, "round": n_round, "shadow_pipes": n_shadow, "boundary_lines": n_bound, "opened_boxes": n_boxes, "handles": n_handle, "corner_breaks": n_corner, "facing_marks": n_facing, "symbol_strokes": len(strokes), "check_valves": n_check, "tanks": len(tanks), "shells": len(shells)}}
    return res

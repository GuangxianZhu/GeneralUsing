"""几何小工具：距离、相交、空间索引、并查集。"""
from __future__ import annotations

import math


def dist_pt_seg(p, a, b):
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    if d2 < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / d2
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def seg_cross(a, b, c, d):
    """两条线段是否真的相交（穿过或碰到）。"""
    o1, o2, o3, o4 = _orient(a, b, c), _orient(a, b, d), _orient(c, d, a), _orient(c, d, b)
    return (o1 * o2 <= 0) and (o3 * o4 <= 0) and not (o1 == o2 == o3 == o4 == 0)


def seg_dist(a, b, c, d):
    if seg_cross(a, b, c, d):
        return 0.0
    return min(dist_pt_seg(a, c, d), dist_pt_seg(b, c, d), dist_pt_seg(c, a, b), dist_pt_seg(d, a, b))


def flatten(p0, p1, p2, p3, n=12):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def bbox_of(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def bbox_union(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def bbox_gap(a, b):
    """两个外接框之间的空隙距离，重叠时为 0。"""
    dx = max(a[0] - b[2], b[0] - a[2], 0)
    dy = max(a[1] - b[3], b[1] - a[3], 0)
    return math.hypot(dx, dy)


def bbox_inside(a, b, m=0.0):
    return a[0] >= b[0] - m and a[1] >= b[1] - m and a[2] <= b[2] + m and a[3] <= b[3] + m


def pt_in_bbox(p, b, m=0.0):
    return b[0] - m <= p[0] <= b[2] + m and b[1] - m <= p[1] <= b[3] + m


class UF:
    def __init__(self):
        self.p = {}

    def find(self, x):
        p = self.p
        if x not in p:
            p[x] = x
            return x
        root = x
        while p[root] != root:
            root = p[root]
        while p[x] != root:
            p[x], x = root, p[x]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


class Grid:
    """均匀网格索引：按外接框登记，按外接框查询。"""

    def __init__(self, cell=40.0):
        self.cell = cell
        self.d = {}

    def _cells(self, b):
        c = self.cell
        for i in range(int(math.floor(b[0] / c)), int(math.floor(b[2] / c)) + 1):
            for j in range(int(math.floor(b[1] / c)), int(math.floor(b[3] / c)) + 1):
                yield (i, j)

    def add(self, item, b):
        for k in self._cells(b):
            self.d.setdefault(k, []).append(item)

    def query(self, b):
        seen = set()
        for k in self._cells(b):
            for it in self.d.get(k, ()):
                if it not in seen:
                    seen.add(it)
                    yield it


class PointIndex:
    """把距离在 tol 以内的点并成同一个顶点。"""

    def __init__(self, tol):
        self.tol = tol
        self.pts = []
        self.grid = {}

    def _key(self, p):
        return (int(math.floor(p[0] / self.tol)), int(math.floor(p[1] / self.tol)))

    def find(self, p):
        kx, ky = self._key(p)
        best, bd = None, self.tol
        for i in (kx - 1, kx, kx + 1):
            for j in (ky - 1, ky, ky + 1):
                for vid in self.grid.get((i, j), ()):
                    q = self.pts[vid]
                    d = math.hypot(q[0] - p[0], q[1] - p[1])
                    if d <= bd:
                        best, bd = vid, d
        return best

    def get(self, p):
        v = self.find(p)
        if v is None:
            v = len(self.pts)
            self.pts.append((float(p[0]), float(p[1])))
            self.grid.setdefault(self._key(p), []).append(v)
        return v

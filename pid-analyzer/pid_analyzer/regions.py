"""虚线和点划线。

两件事：
1. 把“打散成一小段一小段”的虚线 / 点划线认出来，免得被当成几百根短管子。
2. 虚线围成的框当成“区域”，每个设备记下自己在哪个框里。
"""
from __future__ import annotations

import bisect
import math
import statistics

from .geom import Grid, bbox_gap


# ------------------------------------------------------------------ 打散的虚线
def _groups(items, eps):
    """items: [(c, ...)]，按 c 排好序后把 c 相差不到 eps 的归成一组。"""
    items.sort(key=lambda t: t[0])
    cur = []
    for it in items:
        if cur and it[0] - cur[-1][0] > eps:
            yield cur
            cur = []
        cur.append(it)
    if cur:
        yield cur


def _nclusters(vals, ratio=1.3):
    vals = sorted(vals)
    n, base = 0, None
    for v in vals:
        if base is None or v > base * ratio + 1e-6:
            n += 1
            base = max(v, 1e-6)
    return n


def find_dashes(pd, u, tol, cfg):
    """找出共线、等间隔、两头都悬空的短线段串，标成虚线。返回虚线段 [(方向, c, lo, hi)]。"""
    S = pd.strokes
    gmax, lmax, gmin = cfg["dash_gap_u"] * u, cfg["dash_len_u"] * u, 0.3 * tol
    runs = []
    by_orient = {"h": [], "v": []}
    for s in S:
        if s.kind != "l" or not s.orient:
            continue
        ax = 0 if s.orient == "h" else 1
        lo, hi = sorted((s.a[ax], s.b[ax]))
        c = (s.a[1 - ax] + s.b[1 - ax]) / 2
        if s.dashed:                                   # PDF 自带虚线属性的，本来就认得
            runs.append((s.orient, c, lo, hi, s.w))
        elif hi - lo <= lmax:
            by_orient[s.orient].append((c, lo, hi, s.i, s.w))
    # 所有线的端点和包围盒，用来判断“缺口两边是不是悬空”“缺口里是不是有别的线穿过”
    ends = Grid(max(4 * u, 8.0))
    boxes = Grid(max(8 * u, 16.0))
    for s in S:
        for p in (s.a, s.b):
            ends.add((s.i, p), (p[0], p[1], p[0], p[1]))
        xs, ys = [p[0] for p in s.poly], [p[1] for p in s.poly]
        boxes.add(s.i, (min(xs), min(ys), max(xs), max(ys)))

    def attached(p, own):
        return any(i not in own and math.dist(p, q) <= tol for (i, q) in ends.query((p[0] - tol, p[1] - tol, p[0] + tol, p[1] + tol)))

    def crossed(orient, c, lo, hi, own):
        b = (lo, c - tol, hi, c + tol) if orient == "h" else (c - tol, lo, c + tol, hi)
        for i in boxes.query(b):
            t = S[i]
            if i in own or t.kind != "l" or t.orient in (None, orient):
                continue
            ax = 0 if orient == "h" else 1
            tc = t.a[ax]
            t0, t1 = sorted((t.a[1 - ax], t.b[1 - ax]))
            if lo - 0.5 * tol <= tc <= hi + 0.5 * tol and t0 - tol <= c <= t1 + tol:
                return True
        return False

    cands, dupmap = [], {}                             # (方向, c, [(lo, hi, i, w, c)])
    for orient, items in by_orient.items():
        for grp in _groups(items, 0.3 * tol):
            grp.sort(key=lambda t: t[1])
            cur = []
            for (c, lo, hi, i, w) in grp:
                if cur:
                    g = lo - cur[-1][1]
                    same_w = abs(w - cur[-1][3]) <= 0.05 * max(w, cur[-1][3], 0.1)
                    if g <= gmin and abs(lo - cur[-1][0]) <= gmin and abs(hi - cur[-1][1]) <= gmin:
                        dupmap.setdefault(cur[-1][2], []).append(i)
                        continue                       # 同一段画了两遍
                    if not (gmin < g <= gmax and same_w):
                        cands.append((orient, statistics.fmean(t[4] for t in cur), cur))
                        cur = []
                cur.append((lo, hi, i, w, c))
            if cur:
                cands.append((orient, statistics.fmean(t[4] for t in cur), cur))

    def regular(orient, c, run):
        n = len(run)
        gaps = [run[k + 1][0] - run[k][1] for k in range(n - 1)]
        med = statistics.median(gaps)
        if sum(0.6 * med <= g <= 1.6 * med for g in gaps) < 0.8 * len(gaps):
            return False
        inner = [hi - lo for (lo, hi, *_r) in run[1:-1]]
        if len(inner) >= 3 and _nclusters(inner) > 2:
            return False
        own = {t[2] for t in run} | {i for t in run for i in dupmap.get(t[2], ())}
        pts = []
        for k in range(n - 1):
            for v in (run[k][1], run[k + 1][0]):
                pts.append((v, c) if orient == "h" else (c, v))
        if sum(attached(p, own) for p in pts) > 0.25 * len(pts):
            return False                               # 缺口两边接着别的线（比如跨线的小圆弧）
        ncross = sum(crossed(orient, c, run[k][1], run[k + 1][0], own) for k in range(n - 1))
        return ncross < 0.5 * len(gaps)                # 每个缺口里都穿着一根线，那是“断开式交叉”

    accepted, pending = [], []
    for orient, c, run in cands:
        if len(run) >= 4 and regular(orient, c, run):
            accepted.append((orient, c, run))
        elif len(run) <= 6:
            pending.append((orient, c, run))
    # 框的短边可能只有两三段：一头接在已经认出来的虚线端点上的，也算进来
    tips = Grid(max(4 * u, 8.0))

    def tip_pts(orient, c, run):
        lo, hi = run[0][0], run[-1][1]
        return [(lo, c), (hi, c)] if orient == "h" else [(c, lo), (c, hi)]

    def add_tips(orient, c, run):
        for p in tip_pts(orient, c, run):
            tips.add((p, orient, run[0][3]), (p[0], p[1], p[0], p[1]))

    for a in accepted:
        add_tips(*a)
    changed = True
    while changed and pending:
        changed, rest = False, []
        for orient, c, run in pending:
            w, hits = run[0][3], 0
            for p in tip_pts(orient, c, run):
                m = gmax + tol
                if any(o != orient and abs(w - w2) <= 0.05 * max(w, w2, 0.1) and math.dist(p, q) <= m
                       for (q, o, w2) in tips.query((p[0] - m, p[1] - m, p[0] + m, p[1] + m))):
                    hits += 1
            if hits == 2 or (hits == 1 and len(run) >= 2):
                accepted.append((orient, c, run))
                add_tips(orient, c, run)
                changed = True
            else:
                rest.append((orient, c, run))
        pending = rest
    for orient, c, run in accepted:
        for t in run:
            S[t[2]].dashed = True
            for i in dupmap.get(t[2], ()):
                S[i].dashed = True
        runs.append((orient, c, run[0][0], run[-1][1], run[0][3]))
    return runs


# ------------------------------------------------------------------ 虚线围成的区域
class Regions:
    def __init__(self):
        self.items = []          # [{"id","page","bbox","parent","name","rect"}]
        self.xs, self.ys, self.face, self.rid = [], [], {}, {}

    def locate(self, x, y):
        """点 (x, y) 落在哪个区域里（最里层的），没有就返回 None。"""
        if not self.items:
            return None
        i, j = bisect.bisect_right(self.xs, x) - 1, bisect.bisect_right(self.ys, y) - 1
        return self.rid.get(self.face.get((i, j)))


def build_regions(pd, runs, u, tol, cfg, prefix):
    out = Regions()
    gmax = cfg["dash_gap_u"] * u
    snap = gmax + tol
    far = max(cfg.get("region_corner_u", 0.0) * u, snap)       # 拐角：两条虚线各差一小截没碰到，只要两个线头离得近也算拐过去了
    H = [[c, lo, hi] for (o, c, lo, hi, w) in runs if o == "h"]
    V = [[c, lo, hi] for (o, c, lo, hi, w) in runs if o == "v"]
    if len(H) < 2 or len(V) < 2:
        return out

    def merge(rs):
        res = []
        for grp in _groups([tuple(r) for r in rs], 0.5 * tol):
            c = statistics.fmean(t[0] for t in grp)
            grp.sort(key=lambda t: t[1])
            cur = None
            for (_, lo, hi) in grp:
                if cur and lo <= cur[2] + max(snap, cfg.get("region_bridge_u", 0) * u):
                    cur[2] = max(cur[2], hi)
                else:
                    cur = [c, lo, hi]
                    res.append(cur)
        return res

    H, V = merge(H), merge(V)
    H0, V0 = [list(r) for r in H], [list(r) for r in V]
    # 拐角处两条虚线不一定正好碰上，把端点吸到垂直的那条上
    hang = {}                                          # (脊线方向, 脊线序号, 朝哪边) -> [(齿的位置 c, 齿的自由端坐标)]
    for A, B0, spine in ((H, V0, "v"), (V, H0, "h")):
        for r in A:
            hit = {}
            for k in (1, 2):
                best = None
                for bi, (c2, lo2, hi2) in enumerate(B0):
                    d = abs(c2 - r[k])
                    if far <= snap:
                        ok, cost = d <= snap and lo2 - snap <= r[0] <= hi2 + snap, d
                    else:
                        # 拐角（两个线头挨着）按两边各差多少算；顶在别的虚线半腰上的（T 接）要更近才算，免得里层的框角被吸到外层框的边上
                        side = min(abs(lo2 - r[0]), abs(hi2 - r[0]))
                        tee = d <= snap and lo2 - snap <= r[0] <= hi2 + snap
                        corner = d <= far and side <= far
                        ok = tee or corner
                        # 真拐角上两条线各自正对着对方的轴线，只有一个方向差一截；两个方向都差的是里外两层框的角挨着
                        cost = d + side + 4 * min(d, side) if corner else 2 * d
                    if ok and (best is None or cost < best[0]):
                        best = (cost, c2, bi)
                if best:
                    r[k] = best[1]
                    hit[k] = best[2]
            if len(hit) == 1:                              # 一头接在别的虚线上、另一头悬空：像梳子的一根齿
                k = next(iter(hit))
                hang.setdefault((spine, hit[k], k), []).append((r[0], r[3 - k]))
    # 梳子形（一条长虚线上垂下几条平行的短虚线、底下不封口）：相邻两根齿之间按较短的那根封口
    if cfg.get("region_comb", False):
        for (spine, bi, k), teeth in hang.items():
            teeth.sort()
            for (c1, e1), (c2, e2) in zip(teeth, teeth[1:]):
                e = max(e1, e2) if k == 2 else min(e1, e2)     # k=1：齿的起点接在脊线上，自由端是 hi，取较小的
                (H if spine == "h" else V).append([e, c1, c2])
    xs = sorted({-1e9, 1e9} | {r[0] for r in V} | {r[k] for r in H for k in (1, 2)})
    ys = sorted({-1e9, 1e9} | {r[0] for r in H} | {r[k] for r in V for k in (1, 2)})

    def canon(vals):
        res = []
        for v in vals:
            if not res or v - res[-1] > 0.5 * tol:
                res.append(v)
        return res

    xs, ys = canon(xs), canon(ys)
    nx, ny = len(xs) - 1, len(ys) - 1
    if nx * ny > 3_000_000:
        return out

    def idx(vals, v):
        i = bisect.bisect_left(vals, v - 0.5 * tol)
        return min(i, len(vals) - 1)

    vwall, hwall = set(), set()                        # vwall(i, j): 格子 (i-1, j) 和 (i, j) 之间有墙
    for (c, lo, hi) in V:
        i = idx(xs, c)
        for j in range(idx(ys, lo), idx(ys, hi)):
            vwall.add((i, j))
    for (c, lo, hi) in H:
        j = idx(ys, c)
        for i in range(idx(xs, lo), idx(xs, hi)):
            hwall.add((i, j))
    face, nface = {}, 0
    for i0 in range(nx):
        for j0 in range(ny):
            if (i0, j0) in face:
                continue
            face[(i0, j0)] = nface
            stack = [(i0, j0)]
            while stack:
                i, j = stack.pop()
                for (a, b, blocked) in ((i - 1, j, (i, j) in vwall), (i + 1, j, (i + 1, j) in vwall),
                                        (i, j - 1, (i, j) in hwall), (i, j + 1, (i, j + 1) in hwall)):
                    if not blocked and 0 <= a < nx and 0 <= b < ny and (a, b) not in face:
                        face[(a, b)] = nface
                        stack.append((a, b))
            nface += 1
    outside = face[(0, 0)]
    info = {}
    for (i, j), f in face.items():
        if f == outside:
            continue
        d = info.setdefault(f, [1e18, 1e18, -1e18, -1e18, 0.0])
        d[0], d[1] = min(d[0], xs[i]), min(d[1], ys[j])
        d[2], d[3] = max(d[2], xs[i + 1]), max(d[3], ys[j + 1])
        d[4] += (xs[i + 1] - xs[i]) * (ys[j + 1] - ys[j])
    adj = {}
    for (i, j) in vwall:
        if 0 < i < nx and j < ny:
            a, b = face[(i - 1, j)], face[(i, j)]
            if a != b:
                adj.setdefault(a, set()).add(b)
                adj.setdefault(b, set()).add(a)
    for (i, j) in hwall:
        if 0 < j < ny and i < nx:
            a, b = face[(i, j - 1)], face[(i, j)]
            if a != b:
                adj.setdefault(a, set()).add(b)
                adj.setdefault(b, set()).add(a)
    depth, parent, queue = {outside: 0}, {outside: None}, [outside]
    for f in queue:
        for g in sorted(adj.get(f, ())):
            if g not in depth:
                depth[g], parent[g] = depth[f] + 1, f
                queue.append(g)
    keep = {f for f, d in info.items() if d[2] - d[0] >= 2 * u and d[3] - d[1] >= 2 * u and f in depth}

    def up(f):
        p = parent.get(f)
        while p is not None and p not in keep:
            p = parent.get(p)
        return p

    rid = {}
    for f in sorted(keep, key=lambda f: (depth[f], info[f][1], info[f][0])):
        rid[f] = f"{prefix}r{len(rid)}"
    for f, r in rid.items():
        d = info[f]
        p = up(f)
        out.items.append({"id": r, "page": pd.index, "name": None, "bbox": [round(v, 2) for v in d[:4]],
                          "parent": rid.get(p), "rect": abs(d[4] - (d[2] - d[0]) * (d[3] - d[1])) < 1e-6 * max(d[4], 1)})
    # 小到不算区域的面，里面的点归到它外面那一层
    for f in set(face.values()):
        if f not in rid:
            p = up(f)
            if p in rid:
                rid[f] = rid[p]
    out.xs, out.ys, out.face, out.rid = xs, ys, face, rid
    return out


def join_split(regions, pipes, u):
    """按图片认时，一根被交叉打断成小截的管会冒充框边，把一个框切成两半：一半有名字，另一半没有。
    两半的上下（左右）边对齐，中间那道边和一根管重合、或者是里层小框的边时，合回一个框。
    pipes: [("h"|"v", 位置, 起, 止)]"""
    items = regions.items
    eps = 1.0 * u

    def explained(o, c, lo, hi, skip):
        span = sum(max(0.0, min(hi, b) - max(lo, a)) for (o2, c2, a, b) in pipes if o2 == o and abs(c2 - c) <= 0.35 * u)
        if span >= 0.6 * (hi - lo):
            return True
        for r in items:
            b = r["bbox"]
            sides, a0, a1 = ((b[0], b[2]), b[1], b[3]) if o == "v" else ((b[1], b[3]), b[0], b[2])
            if r not in skip and min(abs(v - c) for v in sides) <= 0.35 * u and lo - eps <= a0 and a1 <= hi + eps and a1 - a0 >= 0.8 * (hi - lo):
                return True
        return False

    again = True
    while again:
        again = False
        for r in [r for r in items if r.get("unnamed")]:
            b = r["bbox"]
            for q in items:
                if q is r or q.get("unnamed") or q["page"] != r["page"]:
                    continue
                a = q["bbox"]
                for o, i in (("v", 0), ("h", 1)):
                    j = 1 - i
                    if abs(a[j] - b[j]) > eps or abs(a[j + 2] - b[j + 2]) > eps:
                        continue
                    lo, hi = min(a[j], b[j]), max(a[j + 2], b[j + 2])
                    first, second = (a, b) if a[i] <= b[i] else (b, a)
                    if second[i] > first[i + 2] + eps or second[i + 2] < first[i + 2] - eps or second[i] <= first[i] + eps:
                        continue                               # 中间隔着空，或者一个套着另一个
                    if explained(o, first[i + 2], lo, hi, (q, r)) and explained(o, second[i], lo, hi, (q, r)):
                        again = True
                        break
                if again:
                    q["bbox"] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    items.remove(r)
                    for k, v in regions.rid.items():
                        if v == r["id"]:
                            regions.rid[k] = q["id"]
                    for x in items:
                        if x.get("parent") == r["id"]:
                            x["parent"] = q["id"]
                    break
            if again:
                break
    for n, r in enumerate([r for r in items if r.get("unnamed")], 1):
        r["name"] = f"区域{n}"


def name_regions(regions, texts, free, u, is_tag):
    """给每个框找名字：贴着框边、离框角最近、不像位号的那行字。free(li) 表示这行字还没被别的东西用掉。"""
    lim = 1.5 * u
    pairs = []
    for ri, r in enumerate(regions.items):
        b = r["bbox"]
        edges = ((b[0], b[1], b[2], b[1]), (b[0], b[3], b[2], b[3]), (b[0], b[1], b[0], b[3]), (b[2], b[1], b[2], b[3]))
        corners = ((b[0], b[1]), (b[2], b[1]), (b[0], b[3]), (b[2], b[3]))
        for li, ln in enumerate(texts):
            t = ln.text.strip()
            if len(t) < 2 or not free(li) or is_tag(t) or all(ch in "?-. " for ch in t):
                continue
            tb = ln.bbox
            if tb[2] < b[0] - lim or tb[0] > b[2] + lim or tb[3] < b[1] - lim or tb[1] > b[3] + lim:
                continue
            gap = min(bbox_gap(tb, e) for e in edges)
            if gap > lim:
                continue
            ctr = ((tb[0] + tb[2]) / 2, (tb[1] + tb[3]) / 2)
            under = 0.6 * u if ctr[1] > b[3] - 0.5 * u else 0.0      # 名字习惯写在框的上沿：夹在上下两个框中间的，归下面那个
            pairs.append((gap + under + 0.05 * min(math.dist(ctr, c) for c in corners), ri, li))
    pairs.sort()
    used_r, used_l = set(), set()
    for _, ri, li in pairs:
        if ri in used_r or li in used_l:
            continue
        used_r.add(ri)
        used_l.add(li)
        regions.items[ri]["name"] = texts[li].text.strip()
    n = 0
    for r in regions.items:
        if not r["name"]:
            n += 1
            r["name"] = f"区域{n}"
            r["unnamed"] = True
    return used_l

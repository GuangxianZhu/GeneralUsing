"""第 3 步：图元 -> 管网图（设备、接头、管段、管头）。

思路：
  1. 每条描线先分角色：横竖直线是“线”（管线候选），斜线、曲线、封闭图形是“符号笔画”，虚线单独放。
  2. 线按共线合并，按 T 字接头和圆点交叉切开，得到顶点和线段。
  3. 符号笔画按“碰在一起”聚成符号；线的端点碰到符号就是这个符号的接口。
  4. 属于符号的短线（阀杆、手柄、挡板、底座）用几条规则归还给符号，循环到不再变化。
  5. 文字贴给符号，管头和跨页连接符配对，输出节点和边。
"""
from __future__ import annotations

import math
import re
import statistics
from collections import Counter
from dataclasses import dataclass

from .geom import (Grid, PointIndex, UF, bbox_gap, bbox_inside, bbox_of, bbox_union, dist_pt_seg, pt_in_bbox, seg_dist)
from .glyphs import lines_from_words, to_glyphs
from .regions import build_regions, find_dashes, name_regions


@dataclass
class Wire:
    o: str
    c: float
    lo: float
    hi: float
    w: float
    frame: bool
    ids: list

    def pt(self, t):
        return (t, self.c) if self.o == "h" else (self.c, t)

    @property
    def bbox(self):
        return (self.lo, self.c, self.hi, self.c) if self.o == "h" else (self.c, self.lo, self.c, self.hi)

    @property
    def length(self):
        return self.hi - self.lo


def _expand(b, m):
    return (b[0] - m, b[1] - m, b[2] + m, b[3] + m)


def _fill_shape(f):
    """填充图形是不是三角形（箭头）或圆点。"""
    if len(f.subs) != 1:
        return None, None
    sub = f.subs[0]
    if all(it[0] == "l" for it in sub):
        vs = []
        for it in sub:
            for p in it[1:]:
                if not any(abs(p[0] - q[0]) < 0.05 and abs(p[1] - q[1]) < 0.05 for q in vs):
                    vs.append(p)
        if len(vs) == 3:
            return "tri", vs
    elif all(it[0] == "c" for it in sub) and len(sub) >= 2:
        w, h = f.bbox[2] - f.bbox[0], f.bbox[3] - f.bbox[1]
        if abs(w - h) <= 0.25 * max(w, h):
            return "disc", ((f.bbox[0] + f.bbox[2]) / 2, (f.bbox[1] + f.bbox[3]) / 2)
    return None, None


def _merge(wires, gap):
    out = []
    for o in ("h", "v"):
        ws = sorted((w for w in wires if w.o == o), key=lambda w: (w.c, w.lo))
        i = 0
        while i < len(ws):
            j = i
            while j + 1 < len(ws) and ws[j + 1].c - ws[i].c <= gap:
                j += 1
            grp = sorted(ws[i:j + 1], key=lambda w: w.lo)
            cur = grp[0]
            cur = Wire(o, cur.c, cur.lo, cur.hi, cur.w, cur.frame, list(cur.ids))
            for w in grp[1:]:
                if w.lo <= cur.hi + gap:
                    cur.hi = max(cur.hi, w.hi)
                    cur.w = max(cur.w, w.w)
                    cur.frame = cur.frame or w.frame
                    cur.ids += w.ids
                else:
                    out.append(cur)
                    cur = Wire(o, w.c, w.lo, w.hi, w.w, w.frame, list(w.ids))
            out.append(cur)
            i = j + 1
    return out


def _on_wire(p, w, tol):
    if w.o == "h":
        if abs(p[1] - w.c) <= tol and w.lo - tol <= p[0] <= w.hi + tol:
            return min(max(p[0], w.lo), w.hi)
    else:
        if abs(p[0] - w.c) <= tol and w.lo - tol <= p[1] <= w.hi + tol:
            return min(max(p[1], w.lo), w.hi)
    return None


class State:
    pass


def _prepare_strokes(pd, tol):
    """去掉重复的描线；把成对的实心三角形（涂黑的阀）补成符号笔画；找出首尾相接的封闭图形。"""
    from .extract import Stroke, Sub
    S = pd.strokes
    seen = set()
    for s in S:
        key = (s.kind,) + tuple(sorted((round(s.a[0], 2), round(s.a[1], 2), round(s.b[0], 2), round(s.b[1], 2))))
        if s.kind == "c":
            key += (round(s.poly[len(s.poly) // 2][0], 2), round(s.poly[len(s.poly) // 2][1], 2))
        if key in seen:
            s.role = "dup"
        seen.add(key)
    # 只填充、不描边的三角形：两个共用一个顶点的是阀体
    tris = []
    for f in pd.fills:
        kind, vs = _fill_shape(f)
        if kind == "tri":
            tris.append((f, vs))
    idx = PointIndex(tol)
    owner = {}
    for k, (f, vs) in enumerate(tris):
        for p in vs:
            owner.setdefault(idx.get(p), set()).add(k)
    paired = set()
    for ks in owner.values():
        if len(ks) >= 2:
            paired |= ks
    for k in paired:
        f, vs = tris[k]
        f.role = "symfill"
        si = len(pd.subs)
        ids = []
        for j in range(3):
            a, b = vs[j], vs[(j + 1) % 3]
            tl = 0.05 + 0.002 * math.dist(a, b)
            orient = "h" if abs(a[1] - b[1]) <= tl else ("v" if abs(a[0] - b[0]) <= tl else None)
            st = Stroke(len(S), "l", a, b, [a, b], 0.0, False, si, orient)
            S.append(st)
            ids.append(st.i)
        pd.subs.append(Sub(si, ids, True, bbox_of(vs), False, True, False, True, False))
    # 封闭图形：把描线的端点当顶点、描线当边。不在任何回路上的边（桥、悬挂的枝）去掉以后，
    # 剩下的连通块如果每个顶点都连着偶数条边，就是首尾相接的封闭图形。
    ep = PointIndex(0.45 * tol)
    ends, adjv = {}, {}
    for s in S:
        if s.dashed or s.role == "dup":
            continue
        va, vb = ep.get(s.a), ep.get(s.b)
        if va == vb:
            continue
        ends[s.i] = (va, vb)
        adjv.setdefault(va, []).append((vb, s.i))
        adjv.setdefault(vb, []).append((va, s.i))
    bridges = set()
    disc, low, timer = {}, {}, 0
    for root in adjv:
        if root in disc:
            continue
        disc[root] = low[root] = timer
        timer += 1
        stack = [(root, -1, iter(adjv[root]))]
        while stack:
            v, pe, it = stack[-1]
            advanced = False
            for (w, e) in it:
                if e == pe:
                    continue
                if w in disc:
                    low[v] = min(low[v], disc[w])
                else:
                    disc[w] = low[w] = timer
                    timer += 1
                    stack.append((w, e, iter(adjv[w])))
                    advanced = True
                    break
            if not advanced:
                stack.pop()
                if stack:
                    pv = stack[-1][0]
                    low[pv] = min(low[pv], low[v])
                    if low[v] > disc[pv]:
                        bridges.add(pe)
    uf, degc = UF(), Counter()
    for i, (va, vb) in ends.items():
        if i not in bridges:
            uf.union(va, vb)
            degc[va] += 1
            degc[vb] += 1
    comp = {}
    for i, (va, vb) in ends.items():
        if i not in bridges:
            comp.setdefault(uf.find(va), []).append(i)
    loops = {}
    for root, ids in comp.items():
        vs = {v for i in ids for v in ends[i]}
        if len(ids) >= 2 and all(degc[v] % 2 == 0 for v in vs):
            for i in ids:
                S[i].loop = root
            loops[root] = {"strokes": ids, "maxdeg": max(degc[v] for v in vs),
                           "bbox": bbox_of([p for i in ids for p in S[i].poly])}
    pd.loops = loops


def _analyze(pd, u, cfg, unions, final=False):
    tol = cfg["tol"]
    S = pd.strokes
    st = State()

    # ---- 线：合并、跨线弧补齐
    raw = []
    for s in S:
        if s.role in ("wire", "frame") and s.orient:
            if s.orient == "h":
                raw.append(Wire("h", (s.a[1] + s.b[1]) / 2, min(s.a[0], s.b[0]), max(s.a[0], s.b[0]), s.w, s.role == "frame", [s.i]))
            else:
                raw.append(Wire("v", (s.a[0] + s.b[0]) / 2, min(s.a[1], s.b[1]), max(s.a[1], s.b[1]), s.w, s.role == "frame", [s.i]))
    wires = _merge(raw, 0.5 * tol)
    ends = PointIndex(tol)
    end_info = {}
    for wi, w in enumerate(wires):
        for t in (w.lo, w.hi):
            end_info.setdefault(ends.get(w.pt(t)), []).append(wi)
    hop_max = cfg["hop_u"] * u
    extra = []
    for sub in pd.subs:
        if sub.closed or not sub.has_curve:
            continue
        run = []
        for i in sub.strokes + [None]:
            s = S[i] if i is not None else None
            if s is not None and s.kind == "c" and s.role in ("sym", "hop"):
                run.append(s)
                continue
            if run:
                a, b = run[0].a, run[-1].b
                pts = [p for r in run for p in r.poly]
                for o, ax in (("h", 0), ("v", 1)):
                    if abs(a[1 - ax] - b[1 - ax]) <= 0.45 * tol:
                        L = abs(a[ax] - b[ax])
                        sag = max(abs(p[1 - ax] - a[1 - ax]) for p in pts)
                        if 1.5 * tol < L <= hop_max and 0.15 * L <= sag <= hop_max:
                            va, vb = ends.find(a), ends.find(b)
                            ok = va is not None and vb is not None and \
                                any(wires[k].o == o for k in end_info.get(va, [])) and \
                                any(wires[k].o == o for k in end_info.get(vb, []))
                            if ok:
                                extra.append(Wire(o, a[1 - ax], min(a[ax], b[ax]), max(a[ax], b[ax]), run[0].w, False, []))
                                for r in run:
                                    r.role = "hop"
                run = []
    # 断开式交叉：一根线在另一根线经过的地方断开一小段（不画圆弧）。缺口里正好穿过一根垂直的线，就把缺口补上
    brk = cfg["break_u"] * u
    if brk > 0:
        wg = Grid(max(8 * u, 16.0))
        for wi, w in enumerate(wires):
            wg.add(wi, w.bbox)
        for o in ("h", "v"):
            ws = sorted((w for w in wires if w.o == o and not w.frame), key=lambda w: (round(w.c / tol), w.lo))
            for a, b in zip(ws, ws[1:]):
                g = b.lo - a.hi
                if abs(b.c - a.c) > 0.5 * tol or not (1.5 * tol < g <= brk) or abs(a.w - b.w) > 0.3 * max(a.w, b.w, 0.1):
                    continue
                box = (a.hi, a.c - tol, b.lo, a.c + tol) if o == "h" else (a.c - tol, a.hi, a.c + tol, b.lo)
                for k in wg.query(box):
                    p = wires[k]
                    if p.o != o and a.hi + 0.3 * tol < p.c < b.lo - 0.3 * tol and p.lo < a.c - tol and p.hi > a.c + tol:
                        extra.append(Wire(o, a.c, a.hi, b.lo, a.w, False, []))
                        break
    if extra:
        wires = _merge(wires + extra, 0.5 * tol)
    if final:
        wires = [w for w in wires if not w.frame]      # 图框和标题栏的线不进管网

    # ---- 符号：碰在一起的符号笔画聚成一个
    uf = UF()
    sgrid = Grid(24.0)
    sym_ids = [s.i for s in S if s.role == "sym"]
    for i in sym_ids:
        uf.find(i)
        s = S[i]
        for k in range(len(s.poly) - 1):
            sgrid.add((i, k), _expand(bbox_of((s.poly[k], s.poly[k + 1])), tol))
    for sub in pd.subs:
        ids = [i for i in sub.strokes if S[i].role == "sym"]
        for i in ids[1:]:
            uf.union(ids[0], i)
    for i in sym_ids:
        s = S[i]
        for k in range(len(s.poly) - 1):
            p, q = s.poly[k], s.poly[k + 1]
            for (j, m) in sgrid.query(bbox_of((p, q))):
                if j <= i or S[j].sub == s.sub or uf.find(i) == uf.find(j):
                    continue
                t = S[j]
                if seg_dist(p, q, t.poly[m], t.poly[m + 1]) <= tol:
                    uf.union(i, j)
    for a, b in unions:
        if S[a].role == "sym" and S[b].role == "sym":
            uf.union(a, b)
    groups = {}
    for i in sym_ids:
        groups.setdefault(uf.find(i), []).append(i)
    clusters, cid_of = [], {}
    for ids in groups.values():
        pts = [p for i in ids for p in S[i].poly]
        subs = {S[i].sub for i in ids}
        clusters.append({"strokes": ids, "bbox": bbox_of(pts), "closed": any(S[i].loop >= 0 for i in ids),
                         "subs": subs})
        for i in ids:
            cid_of[i] = len(clusters) - 1

    # ---- 线穿过符号（符号压在没断开的管线上）：把符号盖住的那段切掉
    sym_max = cfg["symbol_max_u"] * u
    cut_cids, new_wires = set(), []
    for w in wires:
        if w.frame:
            new_wires.append(w)
            continue
        cross = {}
        for (i, k) in sgrid.query(_expand(w.bbox, tol)):
            s = S[i]
            p, q = s.poly[k], s.poly[k + 1]
            ax = 0 if w.o == "h" else 1
            if abs(p[1 - ax] - q[1 - ax]) < 1e-6:
                continue
            if min(p[1 - ax], q[1 - ax]) - 1e-6 <= w.c <= max(p[1 - ax], q[1 - ax]) + 1e-6:
                t = p[ax] + (w.c - p[1 - ax]) * (q[ax] - p[ax]) / (q[1 - ax] - p[1 - ax])
                if w.lo + tol < t < w.hi - tol:
                    cross.setdefault(cid_of[i], []).append(t)
        cuts = sorted((min(ts), max(ts), c) for c, ts in cross.items()
                      if len(ts) >= 2 and 1.5 * tol < max(ts) - min(ts) <= 2 * sym_max)
        if not cuts:
            new_wires.append(w)
            continue
        lo = w.lo
        for a, b, c in cuts:
            cut_cids.add(c)
            if a - lo > 0.45 * tol:
                new_wires.append(Wire(w.o, w.c, lo, a, w.w, False, w.ids))
            lo = max(lo, b)
        if w.hi - lo > 0.45 * tol:
            new_wires.append(Wire(w.o, w.c, lo, w.hi, w.w, False, w.ids))
    wires = new_wires

    # ---- 顶点：端点、T 字接头、符号笔画端点落在线上、带圆点的交叉
    wgrid = Grid(40.0)
    for wi, w in enumerate(wires):
        wgrid.add(wi, _expand(w.bbox, tol))
    splits = [{w.lo, w.hi} for w in wires]
    for wi, w in enumerate(wires):
        for t in (w.lo, w.hi):
            p = w.pt(t)
            for wj in wgrid.query((p[0], p[1], p[0], p[1])):
                if wj != wi:
                    c = _on_wire(p, wires[wj], tol)
                    if c is not None:
                        splits[wj].add(c)
    for i in sym_ids:
        for p in (S[i].a, S[i].b):
            for wj in wgrid.query((p[0], p[1], p[0], p[1])):
                c = _on_wire(p, wires[wj], tol)
                if c is not None:
                    splits[wj].add(c)
    for d in st_dots(pd, u, cfg):
        hs = [wj for wj in wgrid.query((d[0], d[1], d[0], d[1])) if _on_wire(d, wires[wj], 1.7 * tol) is not None]
        if any(wires[k].o == "h" for k in hs) and any(wires[k].o == "v" for k in hs):
            for wj in hs:
                splits[wj].add(_on_wire(d, wires[wj], 1.7 * tol))
    V = PointIndex(tol)
    edges = []
    wire_verts = []
    for wi, w in enumerate(wires):
        vs = []
        for t in sorted(splits[wi]):
            v = V.get(w.pt(t))
            if not vs or vs[-1] != v:
                vs.append(v)
        wire_verts.append(vs)
        for a, b in zip(vs, vs[1:]):
            edges.append((a, b, wi))

    # ---- 箭头：尖和底各碰到一个线端时，把两个线端连起来；同时记下流向
    arrows = []
    amax = cfg["arrow_u"] * u
    for f in pd.fills:
        kind, vs = _fill_shape(f)
        if kind != "tri" or f.role == "symfill" or max(f.bbox[2] - f.bbox[0], f.bbox[3] - f.bbox[1]) > amax:
            continue
        def on_sym(p):
            return any(dist_pt_seg(p, S[i].poly[k2], S[i].poly[k2 + 1]) <= tol
                       for (i, k2) in sgrid.query((p[0], p[1], p[0], p[1])))
        if all(on_sym(p) for p in vs):
            f.role = "symfill"          # 三个角都压在符号笔画上：是符号的涂黑，不是箭头
            continue
        d = [(math.dist(vs[i], vs[(i + 1) % 3]), i) for i in range(3)]
        _, k = min(d)
        base = ((vs[k][0] + vs[(k + 1) % 3][0]) / 2, (vs[k][1] + vs[(k + 1) % 3][1]) / 2)
        tip = vs[(k + 2) % 3]
        vt = V.find(tip)
        vb = None
        for v2, p in enumerate(V.pts):
            if v2 != vt and pt_in_bbox(p, f.bbox, tol) and dist_pt_seg(p, base, tip) <= tol:
                vb = v2
                break
        on_wire = vt is not None or vb is not None or any(
            _on_wire(base, wires[wj], tol) is not None for wj in wgrid.query((base[0], base[1], base[0], base[1])))
        if not on_wire:
            continue
        f.role = "arrow"
        L = math.dist(base, tip) or 1.0
        arrows.append({"base": base, "tip": tip, "dir": ((tip[0] - base[0]) / L, (tip[1] - base[1]) / L),
                       "vt": vt, "vb": vb})
        if vt is not None and vb is not None:
            edges.append((vb, vt, -1))

    # ---- 接口：线上的顶点碰到哪个符号
    contact = {}
    for v, p in enumerate(V.pts):
        best, bd = None, tol
        for (i, k) in sgrid.query((p[0], p[1], p[0], p[1])):
            d = dist_pt_seg(p, S[i].poly[k], S[i].poly[k + 1])
            if d <= bd:
                best, bd = cid_of[i], d
        if best is not None:
            contact[v] = best

    deg = Counter()
    adj = {}
    for ei, (a, b, wi) in enumerate(edges):
        deg[a] += 1
        deg[b] += 1
        adj.setdefault(a, []).append((b, ei))
        adj.setdefault(b, []).append((a, ei))
    cuf = UF()
    for a, b, _ in edges:
        cuf.union(a, b)
    comps = {}
    for wi, vs in enumerate(wire_verts):
        if vs:
            comps.setdefault(cuf.find(vs[0]), {"wires": set(), "verts": set()})
            comps[cuf.find(vs[0])]["wires"].add(wi)
            comps[cuf.find(vs[0])]["verts"].update(vs)

    st.wires, st.clusters, st.cid_of, st.cut_cids = wires, clusters, cid_of, cut_cids
    st.V, st.edges, st.wire_verts, st.contact, st.deg, st.adj = V, edges, wire_verts, contact, deg, adj
    st.comps, st.cuf, st.arrows, st.sgrid = comps, cuf, arrows, sgrid
    return st


def st_dots(pd, u, cfg):
    dmax = cfg["dot_u"] * u
    out = []
    for f in pd.fills:
        kind, c = _fill_shape(f)
        if kind == "disc" and max(f.bbox[2] - f.bbox[0], f.bbox[3] - f.bbox[1]) <= dmax:
            out.append(c)
    return out


def _rules(pd, st, u, cfg):
    """把属于符号的短线归还给符号。返回 (要改成符号笔画的描线号, 要并起来的符号对, 要当作图框的描线号)。"""
    tol = cfg["tol"]
    S, wires, clusters = pd.strokes, st.wires, st.clusters
    to_sym, unions, to_frame = set(), [], set()
    long_w, stem, bar, margin = cfg["long_wire_u"] * u, cfg["stem_u"] * u, cfg["bar_u"] * u, cfg["margin_u"] * u

    cl_contacts = {}
    for v, c in st.contact.items():
        cl_contacts.setdefault(c, []).append(v)

    # 挡板：两头悬空的短线，中间碰着符号
    for wi, vs in enumerate(st.wire_verts):
        w = wires[wi]
        if w.frame or len(vs) < 3 or w.length > bar:
            continue
        if all(st.deg[v] == 1 and v not in st.contact for v in (vs[0], vs[-1])) and any(v in st.contact for v in vs[1:-1]):
            to_sym.update(w.ids)

    for root, comp in st.comps.items():
        ws = [wires[i] for i in comp["wires"]]
        if any(w.frame for w in ws):
            for w in ws:
                to_frame.update(w.ids)
            continue
        cids = {st.contact[v] for v in comp["verts"] if v in st.contact}
        maxlen = max(w.length for w in ws)
        cb = ws[0].bbox
        for w in ws[1:]:
            cb = bbox_union(cb, w.bbox)
        if len(cids) == 1:
            c = next(iter(cids))
            b = clusters[c]["bbox"]
            m = min(0.6 * max(b[2] - b[0], b[3] - b[1]), margin)
            if (maxlen <= long_w and bbox_inside(cb, _expand(b, max(m, 3 * tol)))) or \
                    (clusters[c]["closed"] and bbox_inside(cb, b, tol)):
                for w in ws:
                    to_sym.update(w.ids)
            continue
        # 连杆：一条短线，两头各碰一个符号，其中一个符号再没有别的线
        if len(ws) == 1 and len(cids) == 2 and ws[0].length <= stem and len(comp["verts"]) == 2:
            x, y = list(cids)
            others = {c: [v for v in cl_contacts[c] if v not in comp["verts"]] for c in (x, y)}
            leaf = [c for c in (x, y) if not others[c]]
            if len(leaf) == 2:
                ok = True
            elif len(leaf) == 1:
                host = x if leaf[0] == y else y
                ok = True
                if len(others[host]) == 1:
                    p = st.V.pts[others[host][0]]
                    w = ws[0]
                    if abs((p[1] if w.o == "h" else p[0]) - w.c) <= tol:
                        ok = False          # 和主管线共线：是管头，不是附件
            else:
                ok = False
            if ok:
                to_sym.update(ws[0].ids)

    # 设备的附属外形（溢流槽之类）：从搭在大设备上的线出发，沿拐角一路走，走到悬空或回到设备，全程贴着设备
    sym_max = cfg["symbol_max_u"] * u
    arrow_pts = [a["base"] for a in st.arrows] + [a["tip"] for a in st.arrows]
    end_wires = {}
    for wi, vs in enumerate(st.wire_verts):
        if vs and not wires[wi].frame:
            end_wires.setdefault(vs[0], []).append(wi)
            end_wires.setdefault(vs[-1], []).append(wi)
    for wi, vs in enumerate(st.wire_verts):
        if not vs or wires[wi].frame:
            continue
        for start, far in ((vs[0], vs[-1]), (vs[-1], vs[0])):
            c = st.contact.get(start)
            if c is None or not clusters[c]["closed"]:
                continue
            b = clusters[c]["bbox"]
            bw, bh = b[2] - b[0], b[3] - b[1]
            if max(bw, bh) <= sym_max:
                continue
            zone = _expand(b, 0.5 * min(bw, bh))
            chain, cur, end = [wi], wi, far
            ok = False
            for _ in range(8):
                if not bbox_inside(wires[cur].bbox, zone):
                    break
                if st.contact.get(end) == c:
                    ok = True
                    break
                if end in st.contact:
                    break
                nxt = [k for k in end_wires.get(end, []) if k != cur]
                if not nxt:
                    ok = st.deg[end] == 1 and not any(math.dist(st.V.pts[end], a) <= 3 * tol for a in arrow_pts)
                    break
                if len(nxt) != 1:
                    break
                cur = nxt[0]
                chain.append(cur)
                vv = st.wire_verts[cur]
                end = vv[-1] if vv[0] == end else vv[0]
            if ok:
                for k in chain:
                    to_sym.update(wires[k].ids)

    # 包含：没有接口的小符号落在封闭符号里面，并进去
    cgrid = Grid(60.0)
    for ci, c in enumerate(clusters):
        if c["closed"]:
            cgrid.add(ci, c["bbox"])
    for ci, c in enumerate(clusters):
        for cj in cgrid.query(c["bbox"]):
            bj = clusters[cj]["bbox"]
            small = max(bj[2] - bj[0], bj[3] - bj[1]) <= sym_max      # 符号大小的封闭图形，里面的东西都算它的
            if ci in cl_contacts and not small:
                continue
            if cj != ci and bbox_inside(c["bbox"], clusters[cj]["bbox"], tol) and \
                    not bbox_inside(clusters[cj]["bbox"], c["bbox"], tol):
                unions.append((c["strokes"][0], clusters[cj]["strokes"][0]))
                break
    to_sym = {i for i in to_sym if S[i].role == "wire"}
    to_frame = {i for i in to_frame if S[i].role != "frame"}
    return to_sym, unions, to_frame


# ---------------------------------------------------------------- 文字
_DIGIT = {"O": "0", "o": "0", "D": "0", "Q": "0", "I": "1", "l": "1", "i": "1", "S": "5", "s": "5", "B": "8",
          "Z": "2", "z": "2", "G": "6", "b": "6", "g": "9", "q": "9", "A": "4", "T": "7"}
_LETTER = {"0": "O", "1": "I", "5": "S", "8": "B", "2": "Z", "6": "G", "4": "A", "7": "T"}


def refine_lines(lines, cfg, dictionary, learned=None):
    """用位号词典和位号的形式（字母-数字）修正读出来的字。"""
    by_len = {}
    for t in dictionary or ():
        by_len.setdefault(len(t), []).append(t)
    dset = set(dictionary or ())
    learned = {} if learned is None else learned      # 位图 -> 各个字的票数；整份文档共用

    def raw(ln, w):
        return "".join(c["ch"] for c in ln.chars[w["i0"]:w["i1"]])

    confirmed = []
    for ln in lines:
        if ln.source != "glyph":
            continue
        for w in ln.words:
            text = raw(ln, w)
            n = len(text)
            if text in dset:
                confirmed.append((ln, w, text))
                continue
            cs = ln.chars[w["i0"]:w["i1"]]
            if cs and min((c["alts"][0][1] if c["alts"] else 0.0) for c in cs) >= 0.9:
                continue                    # 每个字都读得很有把握：只是不在词典里的位号，不动它
            cands = []
            for cand in by_len.get(n, ()):
                cost, ok = 0.0, True
                for ch, c in zip(cand, cs):
                    if ch == c["ch"]:
                        continue
                    top = c["alts"][0][1] if c["alts"] else 0.0
                    sc = next((s for a, s in c["alts"] if a == ch), None)
                    if sc is not None and sc >= top - 0.25:
                        cost += (top - sc) + 0.05       # 词典里的字是这个位置的候选之一，分数差得不多
                    elif top < 0.6:
                        cost += 0.5                     # 这个位置本来就没读清
                    else:
                        ok = False
                        break
                if ok:
                    cands.append((cost, cand))
            cands.sort()
            if cands and cands[0][0] <= 0.6 and (len(cands) == 1 or cands[1][0] - cands[0][0] >= 0.1):
                confirmed.append((ln, w, cands[0][1]))
    for ln, w, text in confirmed:
        for ch, c in zip(text, ln.chars[w["i0"]:w["i1"]]):
            c["ch"] = ch
            c["fixed"] = True
            if c.get("bits") is not None:
                learned.setdefault(c["bits"], Counter())[ch] += 1
    # 词典确认过的字形当作这份图自己的模板：别的词里长得一样（重叠 90% 以上）的字，按同一个字读
    from .glyphs import _shifts, popcount
    own = []
    for bits, v in learned.items():
        ch, n = v.most_common(1)[0]
        if n >= 2 and n >= 0.9 * sum(v.values()):
            own.append((bits, popcount(bits), ch))
    if own:
        memo = {}
        for ln in lines:
            if ln.source != "glyph":
                continue
            for c in ln.chars:
                bits = c.get("bits")
                if bits is None or c.get("fixed"):
                    continue
                if bits not in memo:
                    pc, best = popcount(bits), (0.0, None)
                    for tb, tp, ch in own:
                        if tp > 1.5 * pc or pc > 1.5 * tp:
                            continue
                        iou = max(popcount(sv & tb) / (pc + tp - popcount(sv & tb)) for sv in _shifts(bits))
                        if iou > best[0]:
                            best = (iou, ch)
                    memo[bits] = best
                iou, ch = memo[bits]
                top = c["alts"][0][1] if c["alts"] else 0.0
                if ch and iou >= 0.9 and iou > top + 0.03:
                    c["ch"] = ch
                    c["alts"] = [(ch, iou)] + [a for a in c["alts"] if a[0] != ch]
    # 位号形式：横杠前面应是字母，后面应是数字（最后一位可以是字母）
    for ln in lines:
        if ln.source != "glyph":
            continue
        for w in ln.words:
            cs = ln.chars[w["i0"]:w["i1"]]
            text = "".join(c["ch"] for c in cs)
            if text.count("-") == 1 and 0 < text.index("-") < len(text) - 1 and 3 <= len(text) <= 10:
                k = text.index("-")
                for i, c in enumerate(cs):
                    if c.get("fixed") or i == k:
                        continue
                    ch = c["ch"]
                    top = c["alts"][0][1] if c["alts"] else 0.0
                    if i < k and not ch.isalpha():
                        alt = next((a for a, s in c["alts"] if a.isalpha() and a.isupper() and s >= top - 0.15), None)
                        c["ch"] = alt or _LETTER.get(ch, ch)
                    elif i < k and ch.islower():
                        c["ch"] = ch.upper()
                    elif i > k and not ch.isdigit() and not (i == len(cs) - 1 and ch.isupper()):
                        alt = next((a for a, s in c["alts"] if a.isdigit() and s >= top - 0.15), None)
                        c["ch"] = alt or _DIGIT.get(ch, ch)
            w["text"] = "".join(c["ch"] for c in cs)
        ln.text = " ".join(w["text"] for w in ln.words)


def _is_tag(text, cfg):
    return any(re.match(p, text) for p in cfg["tag_patterns"])


def _cls_of(tag, cfg):
    m = re.match(r"[A-Z]+", tag or "")
    if not m:
        return None
    pre = m.group(0)
    best = None
    for cls, prefixes in cfg["classes"].items():
        for p in prefixes:
            if pre == p:
                return cls
            if pre.startswith(p) and (best is None or len(p) > best[0]):
                best = (len(p), cls)
    return best[1] if best else None


def _shape(pd, cl, tol):
    S = pd.strokes
    kinds = set()
    for lid in {S[i].loop for i in cl["strokes"] if S[i].loop >= 0}:
        lp = pd.loops[lid]
        sts = [S[i] for i in lp["strokes"]]
        b = lp["bbox"]
        if all(s.kind == "l" for s in sts) and lp["maxdeg"] >= 4 and sum(1 for s in sts if not s.orient) >= 4:
            kinds.add("bowtie")
        elif all(s.kind == "c" for s in sts) and abs((b[2] - b[0]) - (b[3] - b[1])) <= 0.2 * max(b[2] - b[0], b[3] - b[1]):
            kinds.add("circle")
        elif len(sts) == 4 and all(s.orient for s in sts):
            kinds.add("rect")
        else:
            kinds.add("poly")
    for k in ("bowtie", "circle", "rect", "poly"):
        if k in kinds:
            return k
    return "other"


# ---------------------------------------------------------------- 一页
def recognize_page(pd, cfg, reader, dictionary=None):
    tol = cfg["tol"]
    S = pd.strokes
    # 文字
    if len(pd.words) >= 5:
        lines = lines_from_words(pd.words)
    elif reader is not None:
        lines = reader.read(to_glyphs(pd.fills))
        if not hasattr(reader, "learned"):
            reader.learned = {}
        refine_lines(lines, cfg, dictionary, reader.learned)
    else:
        lines = []
    hs = [ln.h for ln in lines if len(ln.text) >= 2 and ln.conf >= 0.6 and ln.h > 0]
    u = cfg["unit"] or (statistics.median(hs) if hs else 4.5)
    cfg = dict(cfg)
    cfg["tol"] = tol = cfg.get("tol") or cfg["tol_u"] * u      # “碰到”的距离跟着文字大小走

    # 初始角色
    dash_runs = find_dashes(pd, u, tol, cfg)
    _prepare_strokes(pd, tol)
    area = pd.w * pd.h
    sym_max = cfg["symbol_max_u"] * u
    for s in S:
        if s.role == "dup":
            continue
        if s.dashed:
            s.role = "dash"
        elif s.loop >= 0:
            lp = pd.loops[s.loop]
            b = lp["bbox"]
            big = (b[2] - b[0]) * (b[3] - b[1]) >= 0.5 * area
            s.role = "frame" if (big and len(lp["strokes"]) == 4 and all(S[i].orient for i in lp["strokes"])) else "sym"
        else:
            sub = pd.subs[s.sub]
            b = sub.bbox
            if sub.has_diag and max(b[2] - b[0], b[3] - b[1]) <= sym_max:
                s.role = "sym"
            else:
                s.role = "wire" if s.orient else "sym"

    unions = []
    for _ in range(6):
        st = _analyze(pd, u, cfg, unions)
        to_sym, un, to_frame = _rules(pd, st, u, cfg)
        new_un = [p for p in un if p not in unions]
        if not to_sym and not new_un and not to_frame:
            break
        for i in to_sym:
            S[i].role = "sym"
        for i in to_frame:
            S[i].role = "frame"
        unions += new_un
    st = _analyze(pd, u, cfg, unions, final=True)
    V, clusters, contact, deg, adj, edges, wires = st.V, st.clusters, st.contact, st.deg, st.adj, st.edges, st.wires

    # ---- 节点
    nodes, node_of_v, dev_of_c = [], {}, {}
    pfx = f"p{pd.index + 1}"

    def add(d):
        d["id"] = f"{pfx}n{len(nodes)}"
        d["page"] = pd.index
        nodes.append(d)
        return d

    ports = {}
    for v, c in contact.items():
        ports.setdefault(c, []).append(v)
    for c, vs in ports.items():
        b = clusters[c]["bbox"]
        n = add({"type": "device", "cls": None, "tag": None, "labels": [], "bbox": [round(x, 2) for x in b],
                 "x": round((b[0] + b[2]) / 2, 2), "y": round((b[1] + b[3]) / 2, 2), "ports": len(vs),
                 "shape": _shape(pd, clusters[c], tol), "_c": c})
        dev_of_c[c] = n
        for v in vs:
            node_of_v[v] = n["id"]
    for v, p in enumerate(V.pts):
        if v in node_of_v or deg[v] == 0:
            continue
        if deg[v] >= 3:
            n = add({"type": "junction", "x": round(p[0], 2), "y": round(p[1], 2),
                     "bbox": [round(p[0] - 2, 2), round(p[1] - 2, 2), round(p[0] + 2, 2), round(p[1] + 2, 2)]})
            node_of_v[v] = n["id"]
        elif deg[v] == 1:
            n = add({"type": "open", "label": None, "role": None, "x": round(p[0], 2), "y": round(p[1], 2),
                     "bbox": [round(p[0] - 3, 2), round(p[1] - 3, 2), round(p[0] + 3, 2), round(p[1] + 3, 2)], "_v": v})
            node_of_v[v] = n["id"]

    # ---- 边：从节点出发沿着度为 2 的顶点一直走到下一个节点
    out_edges, seen = [], set()
    for v0 in list(node_of_v):
        for (nb, ei) in adj.get(v0, ()):
            if ei in seen:
                continue
            seen.add(ei)
            path, cur, prev_e = [v0, nb], nb, ei
            wmax = wires[edges[ei][2]].w if edges[ei][2] >= 0 else 0.0
            while cur not in node_of_v:
                nxt = [(o, e) for (o, e) in adj[cur] if e != prev_e]
                if len(nxt) != 1:
                    break
                o, e = nxt[0]
                seen.add(e)
                if edges[e][2] >= 0:
                    wmax = max(wmax, wires[edges[e][2]].w)
                path.append(o)
                cur, prev_e = o, e
            if cur not in node_of_v:
                continue
            a, b = node_of_v[v0], node_of_v[cur]
            if a == b and len(path) <= 3 and nodes[int(a.split("n")[1])]["type"] == "device":
                continue
            pts = [[round(V.pts[v][0], 2), round(V.pts[v][1], 2)] for v in path]
            out_edges.append({"id": f"{pfx}e{len(out_edges)}", "a": a, "b": b, "page": pd.index, "kind": "pipe",
                              "points": pts, "w": round(wmax, 2), "_va": v0, "_vb": cur})

    # ---- 文字贴到符号上
    marker_fids = {f.i for f in pd.fills if f.role in ("arrow", "symfill")}
    dot_pts = st_dots(pd, u, cfg)
    # 箭头和符号的涂黑如果被当成字混进了某一行，去掉它们重读一遍
    if reader is not None and any(ln.source == "glyph" and len(ln.chars) > 1 and
                                  any(c["fid"] in marker_fids for c in ln.chars) for ln in lines):
        lines = reader.read(to_glyphs([f for f in pd.fills if f.i not in marker_fids]))
        refine_lines(lines, cfg, dictionary, reader.learned)
    texts = []
    for ln in lines:
        if ln.source == "glyph" and len(ln.chars) == 1:
            c = ln.chars[0]
            if c["fid"] in marker_fids:
                continue
            ctr = ((c["bbox"][0] + c["bbox"][2]) / 2, (c["bbox"][1] + c["bbox"][3]) / 2)
            if any(math.dist(ctr, d) < 0.45 * tol for d in dot_pts) and V.find(ctr) is not None:
                continue
            if ln.conf < 0.6:
                continue
        texts.append(ln)
    devs = [n for n in nodes if n["type"] == "device"]
    dgrid = Grid(60.0)
    for i, n in enumerate(devs):
        dgrid.add(i, _expand(n["bbox"], cfg["label_dist_u"] * u))
    used_words = set()
    inside = {}
    for li, ln in enumerate(texts):
        ctr = ((ln.bbox[0] + ln.bbox[2]) / 2, (ln.bbox[1] + ln.bbox[3]) / 2)
        best = None
        for i in dgrid.query((ctr[0], ctr[1], ctr[0], ctr[1])):
            n = devs[i]
            if clusters[n["_c"]]["closed"] and pt_in_bbox(ctr, n["bbox"]):
                a = (n["bbox"][2] - n["bbox"][0]) * (n["bbox"][3] - n["bbox"][1])
                if best is None or a < best[0]:
                    best = (a, i)
        if best:
            inside.setdefault(best[1], []).append(li)
    for i, lis in inside.items():
        n = devs[i]
        lis.sort(key=lambda li: texts[li].bbox[1])
        ws = [w["text"] for li in lis for w in texts[li].words]
        n["labels"] = [texts[li].text for li in lis]
        tag = next((w for w in ws if _is_tag(w, cfg)), None)
        if tag is None and len(lis) == 2 and all(len(texts[li].words) == 1 for li in lis):
            joined = f"{texts[lis[0]].text}-{texts[lis[1]].text}"
            if _is_tag(joined, cfg) and texts[lis[0]].text.isalpha():
                tag = joined
        if tag:
            n["tag"] = tag
        for li in lis:
            used_words.update((li, k) for k in range(len(texts[li].words)))
    # 虚线框 = 区域。框的名字先占掉，免得被当成设备旁边的说明
    regions = build_regions(pd, dash_runs, u, tol, cfg, pfx)
    for li in name_regions(regions, texts, lambda li: not any((li, k) in used_words for k in range(len(texts[li].words))),
                           u, lambda t: _is_tag(t, cfg)):
        used_words.update((li, k) for k in range(len(texts[li].words)))
    fgrid, floating = Grid(60.0), []
    for ci, c in enumerate(clusters):
        b = c["bbox"]
        if ci not in dev_of_c and c["closed"] and max(b[2] - b[0], b[3] - b[1]) <= 2 * sym_max:
            fgrid.add(len(floating), b)
            floating.append(ci)
    held = {}
    for li, ln in enumerate(texts):
        if any((li, k) in used_words for k in range(len(ln.words))):
            continue
        ctr = ((ln.bbox[0] + ln.bbox[2]) / 2, (ln.bbox[1] + ln.bbox[3]) / 2)
        best = None
        for i in fgrid.query((ctr[0], ctr[1], ctr[0], ctr[1])):
            b = clusters[floating[i]]["bbox"]
            if pt_in_bbox(ctr, b):
                a = (b[2] - b[0]) * (b[3] - b[1])
                if best is None or a < best[0]:
                    best = (a, floating[i])
        if best:
            held.setdefault(best[1], []).append(li)
    for ci, lis in held.items():
        lis.sort(key=lambda li: texts[li].bbox[1])
        tag = None
        if len(lis) == 2 and all(len(texts[li].words) == 1 for li in lis) and texts[lis[0]].text.isalpha():
            joined = f"{texts[lis[0]].text}-{texts[lis[1]].text}"
            tag = joined if _is_tag(joined, cfg) else None
        if tag:
            b = clusters[ci]["bbox"]
            n = add({"type": "device", "cls": None, "tag": tag, "labels": [texts[li].text for li in lis],
                     "bbox": [round(x, 2) for x in b], "x": round((b[0] + b[2]) / 2, 2),
                     "y": round((b[1] + b[3]) / 2, 2), "ports": 0, "shape": _shape(pd, clusters[ci], tol), "_c": ci})
            devs.append(n)
            for li in lis:
                used_words.update((li, k) for k in range(len(texts[li].words)))
    pairs = []
    tag_dist = cfg["tag_dist_u"] * u
    for li, ln in enumerate(texts):
        for k, w in enumerate(ln.words):
            if (li, k) in used_words or not _is_tag(w["text"], cfg):
                continue
            for i in dgrid.query(_expand(w["bbox"], 0)):
                n = devs[i]
                if n["tag"]:
                    continue
                g = bbox_gap(w["bbox"], n["bbox"])
                if g <= tag_dist:
                    pairs.append((g, li, k, i))
    pairs.sort()
    orphan = set()
    for g, li, k, i in pairs:
        if (li, k) in used_words or devs[i]["tag"]:
            continue
        devs[i]["tag"] = texts[li].words[k]["text"]
        devs[i]["tag_conf"] = round(texts[li].conf, 2)
        used_words.add((li, k))
    for li, ln in enumerate(texts):
        for k, w in enumerate(ln.words):
            if (li, k) not in used_words and _is_tag(w["text"], cfg):
                orphan.add((li, k))

    # ---- 节点类别
    issues = []
    code_re = re.compile(cfg["offpage_code"])
    for n in devs:
        c = n["_c"]
        b = n["bbox"]
        size = max(b[2] - b[0], b[3] - b[1])
        numeric = n["labels"] and all(t.replace(" ", "").isdigit() for t in n["labels"])
        coded = any(code_re.match(t) for t in n["labels"])
        if coded or (n["ports"] == 1 and n["shape"] == "poly" and n["labels"]):
            n["type"] = "terminal"
            n["tag"] = None
        elif n["tag"]:
            n["cls"] = _cls_of(n["tag"], cfg)
            if n["cls"] == "tank" or (n["shape"] in ("rect", "poly") and size > sym_max):
                n["type"] = "equipment"
                if n["cls"] in ("valve", "check_valve", "sensor", None):
                    n["cls"] = "tank"
        elif c in st.cut_cids and numeric:
            n["type"] = "label"
        elif n["ports"] == 1 and n["shape"] != "bowtie" and (n["labels"] or n["shape"] in ("poly", "circle")):
            n["type"] = "terminal"
        elif size > sym_max:
            n["type"] = "equipment"
            n["cls"] = "tank"
        else:
            n["cls"] = "valve" if n["shape"] == "bowtie" else None
    label_dist = cfg["label_dist_u"] * u

    def nearest_text(p, exclude_used=True):
        best = None
        for li, ln in enumerate(texts):
            if exclude_used and all((li, k) in used_words for k in range(len(ln.words))):
                continue
            g = bbox_gap((p[0], p[1], p[0], p[1]), ln.bbox)
            if g <= label_dist and (best is None or g < best[0]):
                best = (g, ln.text)
        return best[1] if best else None

    def role_of(label):
        up = (label or "").upper()
        toks = set(re.findall(r"[A-Z0-9]+", up))
        if toks & set(cfg["sinks"]):
            return "sink"
        if toks & set(cfg["sources"]):
            return "source"
        return None

    for n in nodes:
        if n["type"] == "terminal":
            label = " / ".join(n["labels"]) if n["labels"] else nearest_text((n["x"], n["y"]))
            n["label"] = label
            n["role"] = role_of(label)
            for t in n["labels"]:
                m = code_re.match(t)
                if m:
                    n["code"] = m.group(1)
        elif n["type"] == "open":
            p = (n["x"], n["y"])
            n["label"] = nearest_text(p)
            n["role"] = role_of(n["label"])
            v = n["_v"]
            nb = adj[v][0][0]
            q = V.pts[nb]
            inward = (q[0] - p[0], q[1] - p[1])
            for a in st.arrows:
                if math.dist(a["base"], p) <= 2.5 * u or math.dist(a["tip"], p) <= 2.5 * u:
                    dot = a["dir"][0] * inward[0] + a["dir"][1] * inward[1]
                    if abs(dot) > 1e-6:
                        n["arrow"] = "source" if dot > 0 else "sink"
                        n["role"] = n["role"] or n["arrow"]
                    break

    # ---- 待确认清单
    for n in nodes:
        if n["type"] == "device" and not n["tag"]:
            issues.append({"type": "untagged", "page": pd.index, "node": n["id"], "bbox": n["bbox"],
                           "msg": f"符号没有位号（形状 {n['shape']}，{n['ports']} 个接口）"})
        elif n["type"] == "open" and not n["role"]:
            issues.append({"type": "open_end", "page": pd.index, "node": n["id"], "bbox": n["bbox"],
                           "msg": f"管线悬空，旁边的文字: {n['label'] or '无'}"})
        elif n["type"] == "terminal" and not n["role"] and not n.get("code"):
            issues.append({"type": "terminal", "page": pd.index, "node": n["id"], "bbox": n["bbox"],
                           "msg": f"管头分不清是来源还是去向，文字: {n['label'] or '无'}"})
    for li, k in sorted(orphan):
        w = texts[li].words[k]
        issues.append({"type": "orphan_tag", "page": pd.index, "bbox": [round(x, 2) for x in w["bbox"]],
                       "tag": w["text"], "msg": f"位号 {w['text']} 旁边没找到符号"})
    for ln in texts:
        if ln.source == "glyph" and ln.conf < 0.6 and any(_is_tag(w["text"], cfg) for w in ln.words):
            issues.append({"type": "low_conf", "page": pd.index, "bbox": [round(x, 2) for x in ln.bbox],
                           "msg": f"文字读得没把握: {ln.text}"})

    for n in nodes:
        n.pop("_c", None)
        n.pop("_v", None)
        if n["type"] in ("device", "equipment", "terminal"):
            n["region"] = regions.locate(n["x"], n["y"])
    for e in out_edges:
        e.pop("_va", None)
        e.pop("_vb", None)
    return {
        "page": {"index": pd.index, "width": pd.w, "height": pd.h, "unit": round(u, 2),
                 "text_source": "pdf" if len(pd.words) >= 5 else ("glyph" if lines else "none")},
        "nodes": nodes, "edges": out_edges, "issues": issues, "regions": regions.items,
        "texts": [{"page": pd.index, "bbox": [round(x, 2) for x in ln.bbox], "text": ln.text,
                   "conf": round(ln.conf, 2), "rot": ln.rot} for ln in texts],
        "stats": {"wires": len(wires), "symbols": len(clusters), "dashes": sum(1 for s in S if s.dashed)},
    }


def pair_offpage(res):
    """跨页连接符按编号配对：同一个编号在两页上各有一个，就连起来。"""
    by_code = {}
    for n in res["nodes"]:
        if n.get("code"):
            by_code.setdefault(n["code"], []).append(n)
    for code, ns in sorted(by_code.items()):
        if len(ns) == 2 and ns[0]["page"] != ns[1]["page"]:
            res["edges"].append({"id": f"x{code}", "a": ns[0]["id"], "b": ns[1]["id"], "page": None,
                                 "kind": "offpage", "points": [], "code": code})
            for n in ns:
                n["role"] = "offpage"
        else:
            for n in ns:
                res["issues"].append({"type": "offpage", "page": n["page"], "node": n["id"], "bbox": n["bbox"],
                                      "msg": f"跨页编号 {code} 没配成对（找到 {len(ns)} 个）"})


def recognize(path, cfg, dictionary=None, pages=None):
    from .extract import load
    from .glyphs import Reader

    doc, pds = load(path, pages)
    reader = None
    if any(len(pd.words) < 5 for pd in pds):
        reader = Reader(cfg)
    res = {"file": str(path), "pages": [], "nodes": [], "edges": [], "texts": [], "issues": [], "regions": [], "fonts": []}
    for pd in pds:
        r = recognize_page(pd, cfg, reader, dictionary)
        res["pages"].append(r["page"])
        for k in ("nodes", "edges", "texts", "issues", "regions"):
            res[k] += r[k]
    if reader is not None:
        res["fonts"] = reader.fonts_used
    pair_offpage(res)
    for r in res["regions"]:
        if r.get("unnamed"):
            res["issues"].append({"type": "region", "page": r["page"], "region": r["id"], "bbox": r["bbox"],
                                  "msg": f"虚线框没读出名字，暂时叫「{r['name']}」"})
    known = {n.get("tag") for n in res["nodes"] if n.get("tag")}
    res["issues"] = [i for i in res["issues"] if not (i["type"] == "orphan_tag" and i["tag"] in known)]
    res["issues"] = [i for i in res["issues"]
                     if not (i["type"] == "terminal" and any(n["id"] == i.get("node") and n.get("role") for n in res["nodes"]))]
    return doc, res

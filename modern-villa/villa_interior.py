"""室内硬装：隔墙、楼梯、各房间地面、固定柜体、卫浴洁具、灯具。由 build_villa.py 调用。

软装（沙发、床、椅、植物、车等）不在这里，位置见 villa_plan.SOFT_ANCHORS。
"""
import math

import villa_plan as vp

PART_T = 0.10          # 隔墙厚
DOOR_W, DOOR_H = 0.9, 2.1
SLAB_T = 0.30
WALL_T = 0.30          # 外墙厚（和 build_villa 一致）
ROOF_Z = vp.FLOOR_Z["2F"] + vp.FLOOR_HEIGHT["2F"]


# ----------------------------------------------------------------------------
# 隔墙
# ----------------------------------------------------------------------------
def _on_outline(level, x, y):
    pts = vp.OUTLINES[level]
    for i, (ax, ay) in enumerate(pts):
        bx, by = pts[(i + 1) % len(pts)]
        if ax == bx and abs(x - ax) < 1e-9 and min(ay, by) - 1e-9 <= y <= max(ay, by) + 1e-9:
            return True
        if ay == by and abs(y - ay) < 1e-9 and min(ax, bx) - 1e-9 <= x <= max(ax, bx) + 1e-9:
            return True
    return False


CEILING = {"B1": -SLAB_T, "1F": vp.FLOOR_HEIGHT["1F"] - SLAB_T, "2F": ROOF_Z - 0.05}
CEIL_DROP = 0.07          # 涂料吊顶板底面比结构顶低这么多
LINE_T = 0.010            # 隔墙上加贴的饰面板厚


def ceiling_z(level, room_name):
    """房间完成面吊顶高度（绝对标高）。"""
    return CEILING[level] - (CEIL_DROP if vp.finish(room_name)[1] else 0.0)


def partition_pieces(level):
    """隔墙线段，带上实际砌筑范围和门洞位置：
    [(x0, y0, x1, y1, vertical, a0, a1, door)]，door = (d0, d1) 或 None。"""
    out = []
    for x0, y0, x1, y1, kind in vp.partitions(level):
        vertical = x0 == x1
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        d = 0.2                                                    # 墙两侧各是哪个房间
        sides = [vp.room_at(level, mx - d, my) if vertical else vp.room_at(level, mx, my - d),
                 vp.room_at(level, mx + d, my) if vertical else vp.room_at(level, mx, my + d)]
        names = {r[0] for r in sides if r}
        a0, a1 = (y0, y1) if vertical else (x0, x1)
        # 端头如果顶到外轮廓，就缩回到外墙厚度以内，避免和外墙面共面
        if _on_outline(level, x0, y0):
            a0 += 0.15
        if _on_outline(level, x1, y1):
            a1 -= 0.15
        door = None
        if kind == "door" and a1 - a0 >= DOOR_W + 0.2:
            mid = next((c for (lv, a, b), c in vp.DOOR_AT.items() if lv == level and {a, b} == names), (a0 + a1) / 2)
            door = (mid - DOOR_W / 2, mid + DOOR_W / 2)
        out.append((x0, y0, x1, y1, vertical, a0, a1, door))
    return out


def build_partitions(B):
    for level in ("B1", "1F", "2F"):
        z0, z1 = vp.FLOOR_Z[level], CEILING[level]
        h = PART_T / 2
        for x0, y0, x1, y1, vertical, a0, a1, door in partition_pieces(level):

            def put(group, mat, b0, b1, zz0, zz1, t0=-h, t1=h):
                if b1 - b0 < 1e-6 or zz1 - zz0 < 1e-6:
                    return
                if vertical:
                    B.box(group, mat, x0 + t0, b0, zz0, x0 + t1, b1, zz1)
                else:
                    B.box(group, mat, b0, y0 + t0, zz0, b1, y0 + t1, zz1)

            def skirt(b0, b1):
                """隔墙两侧的深色踢脚，卫生间等房间不做。"""
                m_ = (b0 + b1) / 2
                for sgn in (-1, 1):
                    px, py = (x0 + sgn * 0.3, m_) if vertical else (m_, y0 + sgn * 0.3)
                    room = vp.room_at(level, px, py)
                    if room is None or room[0] in vp.VOIDS or any(k in room[0] for k in vp.SKIRT_SKIP):
                        continue
                    t = (h, h + 0.006) if sgn > 0 else (-h - 0.006, -h)
                    put("Trim", "metal", b0, b1, z0 + 0.02, z0 + 0.08, *t)

            def solid(b0, b1):
                """一段实墙，遇到室内窗就留洞装玻璃。"""
                wins = [w for w in vp.INTERIOR_WINDOWS if w[0] == level
                        and ((vertical and w[1] == w[3] == x0 and b0 <= w[2] and w[4] <= b1)
                             or (not vertical and w[2] == w[4] == y0 and b0 <= w[1] and w[3] <= b1))]
                cur = b0
                for w in sorted(wins, key=lambda w: w[2] if vertical else w[1]):
                    w0, w1 = (w[2], w[4]) if vertical else (w[1], w[3])
                    s_, t_ = z0 + w[5], z0 + w[6]
                    put("Partitions", "plaster", cur, w0, z0, z1)
                    skirt(cur, w0)
                    put("Partitions", "plaster", w0, w1, z0, s_)
                    put("Partitions", "plaster", w0, w1, t_, z1)
                    skirt(w0, w1)
                    f = 0.03                                     # 深色金属窗套 + 玻璃
                    put("Glazing", "metal", w0, w1, s_, s_ + f, -h - 0.01, h + 0.01)
                    put("Glazing", "metal", w0, w1, t_ - f, t_, -h - 0.01, h + 0.01)
                    put("Glazing", "metal", w0, w0 + f, s_ + f, t_ - f, -h - 0.01, h + 0.01)
                    put("Glazing", "metal", w1 - f, w1, s_ + f, t_ - f, -h - 0.01, h + 0.01)
                    put("Glazing", "glass", w0 + f, w1 - f, s_ + f, t_ - f, -0.005, 0.005)
                    cur = w1
                put("Partitions", "plaster", cur, b1, z0, z1)
                skirt(cur, b1)

            if door is None:
                solid(a0, a1)
                continue
            d0, d1 = door
            solid(a0, d0)
            solid(d1, a1)
            put("Partitions", "plaster", d0, d1, z0 + DOOR_H, z1)
            n_door = sum(1 for d in B.doors if d["name"].startswith(f"Door_{level}_")) + 1
            zb, zt = z0 + 0.02, z0 + DOOR_H - 0.01
            if vertical:
                parts = [("oak", (x0 - 0.02, d0 + 0.01, zb, x0 + 0.02, d1 - 0.01, zt)),
                         ("metal", (x0 - 0.07, d1 - 0.14, z0 + 1.0, x0 + 0.07, d1 - 0.12, z0 + 1.02)),
                         ("metal", (x0 - 0.07, d1 - 0.14, z0 + 1.0, x0 - 0.05, d1 - 0.04, z0 + 1.02)),
                         ("metal", (x0 + 0.05, d1 - 0.14, z0 + 1.0, x0 + 0.07, d1 - 0.04, z0 + 1.02))]
                B.door(f"Door_{level}_{n_door:02d}", parts, (x0, d0 + 0.01), level=level)
            else:
                parts = [("oak", (d0 + 0.01, y0 - 0.02, zb, d1 - 0.01, y0 + 0.02, zt)),
                         ("metal", (d1 - 0.14, y0 - 0.07, z0 + 1.0, d1 - 0.12, y0 + 0.07, z0 + 1.02)),
                         ("metal", (d1 - 0.14, y0 - 0.07, z0 + 1.0, d1 - 0.04, y0 - 0.05, z0 + 1.02)),
                         ("metal", (d1 - 0.14, y0 + 0.05, z0 + 1.0, d1 - 0.04, y0 + 0.07, z0 + 1.02))]
                B.door(f"Door_{level}_{n_door:02d}", parts, (d0 + 0.01, y0), level=level)


def room_inner(level, rect):
    """房间净空矩形（墙面到墙面），以及每一边是什么：outline / partition / open。
    返回 ((x0, y0, x1, y1), {"W": 类型, "E": ..., "S": ..., "N": ...})。"""
    x0, y0, x1, y1 = rect
    parts = vp.partitions(level)

    def side(vertical, c, lo, hi):
        if _on_outline(level, *((c, (lo + hi) / 2) if vertical else ((lo + hi) / 2, c))):
            return "outline"
        for px0, py0, px1, py1, _ in parts:
            if vertical and px0 == px1 == c and min(py1, hi) - max(py0, lo) > 0.05:
                return "partition"
            if not vertical and py0 == py1 == c and min(px1, hi) - max(px0, lo) > 0.05:
                return "partition"
        return "open"

    kinds = {"W": side(True, x0, y0, y1), "E": side(True, x1, y0, y1),
             "S": side(False, y0, x0, x1), "N": side(False, y1, x0, x1)}
    off = {"outline": WALL_T, "partition": PART_T / 2, "open": 0.0}
    inner = (x0 + off[kinds["W"]], y0 + off[kinds["S"]], x1 - off[kinds["E"]], y1 - off[kinds["N"]])
    return inner, kinds


def _glazed(level, rect, s):
    """房间这一边是不是落地玻璃为主。"""
    x0, y0, x1, y1 = rect
    for g in vp.GLAZING:
        if g[0] != level:
            continue
        if s in "WE" and g[1] == g[3] == (x0 if s == "W" else x1) and min(g[4], y1) - max(g[2], y0) > 0.5 * (y1 - y0):
            return True
        if s in "SN" and g[2] == g[4] == (y0 if s == "S" else y1) and min(g[3], x1) - max(g[1], x0) > 0.5 * (x1 - x0):
            return True
    return False


def build_ceilings(B):
    """涂料吊顶板：四周留 3 cm 阴影缝，落地玻璃一侧留 16 cm 窗帘盒。"""
    for level, rooms in vp.ROOMS.items():
        zc = CEILING[level]
        nested = [r[1:] for r in rooms if r[0] in vp.NESTED]
        for r in rooms:
            name, rect = r[0], r[1:]
            mat = None if name in vp.VOIDS else vp.finish(name)[1]
            if not mat:
                continue
            (ix0, iy0, ix1, iy1), kinds = room_inner(level, rect)
            gap = {s: (0.0 if kinds[s] == "open" else 0.16 if _glazed(level, rect, s) else 0.03) for s in "WESN"}
            panel = (ix0 + gap["W"], iy0 + gap["S"], ix1 - gap["E"], iy1 - gap["N"])
            holes = [] if level == "B1" else [vp.STAIR_HOLE]
            if name not in vp.NESTED:
                holes += [(n[0] - 0.08, n[1] - 0.08, n[2] + 0.08, n[3] + 0.08) for n in nested]
            if level == "1F":                                   # 入户门廊是室外，不吊顶
                pt = vp.PORTAL
                holes.append((pt["x0"] - 0.05, 18.0 - pt["depth"] - 0.1, pt["x1"] + 0.05, 18.0))
            for c in cells_minus(panel, holes):
                B.box("Ceilings", mat, c[0], c[1], zc - CEIL_DROP, c[2], c[3], zc - 0.02)
            for s in "WESN":                                    # 窗帘盒里的深色轨道
                if gap[s] != 0.16:
                    continue
                if s == "W":
                    B.box("Trim", "metal", ix0 + 0.07, iy0 + 0.05, zc - 0.02, ix0 + 0.09, iy1 - 0.05, zc - 0.001)
                elif s == "E":
                    B.box("Trim", "metal", ix1 - 0.09, iy0 + 0.05, zc - 0.02, ix1 - 0.07, iy1 - 0.05, zc - 0.001)
                elif s == "S":
                    B.box("Trim", "metal", ix0 + 0.05, iy0 + 0.07, zc - 0.02, ix1 - 0.05, iy0 + 0.09, zc - 0.001)
                else:
                    B.box("Trim", "metal", ix0 + 0.05, iy1 - 0.09, zc - 0.02, ix1 - 0.05, iy1 - 0.07, zc - 0.001)


def line_room(B, level, room_name, mat, z_top=None):
    """给房间里的隔墙面加贴一层饰面板（卫生间的石材）。外墙那几面在外墙里已经换了饰面。"""
    r = next(r for r in vp.ROOMS[level] if r[0] == room_name)
    x0, y0, x1, y1 = r[1:]
    (ix0, iy0, ix1, iy1), kinds = room_inner(level, r[1:])
    z0 = vp.FLOOR_Z[level] + 0.02
    z1 = z_top if z_top is not None else ceiling_z(level, room_name)
    for px0, py0, px1, py1, vertical, a0, a1, door in partition_pieces(level):
        for s, c in (("W", x0), ("E", x1)) if vertical else (("S", y0), ("N", y1)):
            if (px0 if vertical else py0) != c:
                continue
            lo, hi = (iy0, iy1) if vertical else (ix0 + LINE_T, ix1 - LINE_T)
            b0, b1 = max(a0, lo), min(a1, hi)
            if b1 - b0 < 0.05:
                continue
            sgn = 1 if s in "WS" else -1
            f0, f1 = sorted((c + sgn * PART_T / 2, c + sgn * (PART_T / 2 + LINE_T)))

            def put(q0, q1, zz0, zz1):
                if q1 - q0 < 1e-6:
                    return
                if vertical:
                    B.box("Linings", mat, f0, q0, zz0, f1, q1, zz1)
                else:
                    B.box("Linings", mat, q0, f0, zz0, q1, f1, zz1)

            if door and door[0] < b1 and door[1] > b0:
                put(b0, door[0], z0, z1)
                put(door[1], b1, z0, z1)
                put(max(door[0], b0), min(door[1], b1), vp.FLOOR_Z[level] + DOOR_H, z1)
            else:
                put(b0, b1, z0, z1)


# ----------------------------------------------------------------------------
# 楼梯
# ----------------------------------------------------------------------------
def build_stairs(B):
    s = vp.STAIR
    n, going = s["risers"], s["going"]
    xa, xb = s["x0"] + 0.05, s["x1"] - 0.05
    for base in (vp.FLOOR_Z["B1"], vp.FLOOR_Z["1F"]):
        rise = 3.3 / n
        for i in range(1, n):
            y_hi = s["y_bottom"] - (i - 1) * going
            B.box("Stairs", "timber", xa, y_hi - going - 0.02, base + i * rise - 0.05, xb, y_hi, base + i * rise)
        # 两根钢斜梁
        ya, yb = s["y_bottom"], s["y_top"]
        za, zb = base + rise - 0.05, base + (n - 1) * rise - 0.05 + rise * 0.0
        slope = (zb - za) / (ya - going - yb) if ya - going != yb else 0
        y_s, y_e = ya - going / 2, yb + going / 2            # 第一级和最后一级踏步中点
        z_s = base + rise - 0.05
        z_e = base + (n - 1) * rise - 0.05
        for bx in (xa + 0.12, xb - 0.20):
            B.hexa("Stairs", "metal",
                   [(bx, y_s, z_s - 0.22), (bx + 0.08, y_s, z_s - 0.22), (bx + 0.08, y_e, z_e - 0.22), (bx, y_e, z_e - 0.22)],
                   [(bx, y_s, z_s - 0.001), (bx + 0.08, y_s, z_s - 0.001), (bx + 0.08, y_e, z_e - 0.001), (bx, y_e, z_e - 0.001)])
        # 两侧斜玻璃栏板
        for gx in (s["x0"] + 0.01, s["x1"] - 0.03):
            B.hexa("Glazing", "glass",
                   [(gx, ya, base + 0.05), (gx + 0.015, ya, base + 0.05), (gx + 0.015, yb, base + 3.3 + 0.05), (gx, yb, base + 3.3 + 0.05)],
                   [(gx, ya, base + 1.05), (gx + 0.015, ya, base + 1.05), (gx + 0.015, yb, base + 3.3 + 1.05), (gx, yb, base + 3.3 + 1.05)])
    # 一层楼板洞口护栏（下地下室的那个洞）：东西两侧通长
    x0, y0, x1, y1 = vp.STAIR_HOLE
    B.box("Glazing", "glass", x0 - 0.05, y0, 0.02, x0 - 0.035, y1, 1.1)
    B.box("Glazing", "glass", x1 + 0.03, y0, 0.02, x1 + 0.045, y1, 1.1)
    # 二层：洞口西侧和北端护栏，楼梯顶平台东侧和南侧（窗帘缝边）护栏
    z = vp.FLOOR_Z["2F"]
    sx0, sy0, sx1, sy1 = vp.CURTAIN_SLOT
    B.box("Glazing", "glass", x0 - 0.05, y0, z + 0.02, x0 - 0.035, y1, z + 1.1)
    B.box("Glazing", "glass", x0 - 0.05, y1 + 0.02, z + 0.02, x1, y1 + 0.035, z + 1.1)
    B.box("Glazing", "glass", x1 - 0.02, sy1, z + 0.02, x1 - 0.005, y0, z + 1.1)
    B.box("Glazing", "glass", sx0 - 0.05, sy1 + 0.005, z + 0.02, x1 - 0.02, sy1 + 0.02, z + 1.1)
    B.box("Glazing", "glass", sx0 - 0.05, sy0 + WALL_T + 0.01, z + 0.02, sx0 - 0.035, sy1 + 0.005, z + 1.1)


# ----------------------------------------------------------------------------
# 地面
# ----------------------------------------------------------------------------
def cells_minus(rect, holes):
    """矩形减去若干矩形，返回剩余的小矩形列表。"""
    x0, y0, x1, y1 = rect
    xs = sorted({x0, x1, *[min(max(v, x0), x1) for h in holes for v in (h[0], h[2])]})
    ys = sorted({y0, y1, *[min(max(v, y0), y1) for h in holes for v in (h[1], h[3])]})
    out = []
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if not any(h[0] < cx < h[2] and h[1] < cy < h[3] for h in holes):
                out.append((xs[i], ys[j], xs[i + 1], ys[j + 1]))
    return out


def build_floors(B):
    pt = vp.PORTAL
    for level, rooms in vp.ROOMS.items():
        z = vp.FLOOR_Z[level]
        nested = [r[1:] for r in rooms if r[0] in vp.NESTED]
        for r in rooms:
            name, rect = r[0], r[1:]
            if name in vp.VOIDS:
                continue
            holes = [] if level == "B1" else [vp.STAIR_HOLE]
            if level == "2F":
                holes.append(vp.CURTAIN_SLOT)
            if name not in vp.NESTED:
                holes += nested
            if level == "1F":                      # 入户门廊那块是室外石材，另做
                holes.append((pt["x0"] + pt["fin"], 18.0 - pt["depth"], pt["x1"] - pt["fin"], 18.0))
            for c in cells_minus(rect, holes):
                B.box("Floors", vp.floor_material(name), c[0], c[1], z, c[2], c[3], z + 0.02)


# ----------------------------------------------------------------------------
# 筒灯
# ----------------------------------------------------------------------------
def build_downlights(B):
    for level, rooms in vp.ROOMS.items():
        nested = [r[1:] for r in rooms if r[0] in vp.NESTED]
        for r in rooms:
            name, (x0, y0, x1, y1) = r[0], r[1:]
            if name in vp.VOIDS or "客厅" in name or "车库" in name or "影音" in name:
                continue
            zc = ceiling_z(level, name)
            nx, ny = max(1, round((x1 - x0) / 1.8)), max(1, round((y1 - y0) / 1.8))
            for i in range(nx):
                for j in range(ny):
                    px = x0 + (x1 - x0) * (i + 0.5) / nx
                    py = y0 + (y1 - y0) * (j + 0.5) / ny
                    h = vp.STAIR_HOLE
                    if h[0] - 0.1 < px < h[2] + 0.1 and h[1] - 0.1 < py < h[3] + 0.1:
                        continue
                    if name not in vp.NESTED and any(n[0] < px < n[2] and n[1] < py < n[3] for n in nested):
                        continue
                    B.cyl("Lights", "metal", px, py, zc - 0.012, zc, 0.07, n=20)
                    B.cyl("Lights", "downlight", px, py, zc - 0.016, zc - 0.012, 0.05, n=20)


# ----------------------------------------------------------------------------
# 固定柜体小件。rect = (x0, y0, x1, y1)；side = 柜门/正面朝向（N/S/E/W）
# ----------------------------------------------------------------------------
def _fronts(B, rect, z0, z1, side, mat, handles=True):
    """在柜体正面贴一排门板，板间留 4 mm 缝。"""
    x0, y0, x1, y1 = rect
    along_x = side in "NS"
    L = (x1 - x0) if along_x else (y1 - y0)
    n = max(1, round(L / 0.55))
    w, gap, proud = L / n, 0.004, 0.018
    for i in range(n):
        a0 = (x0 if along_x else y0) + i * w + gap
        a1 = (x0 if along_x else y0) + (i + 1) * w - gap
        hx = a1 - 0.05 if i % 2 == 0 else a0 + 0.03        # 拉手成对靠拢
        if side == "S":
            B.box("Builtins", mat, a0, y0 - proud, z0 + gap, a1, y0, z1 - gap)
            hb = (hx, y0 - proud - 0.02, hx + 0.02, y0 - proud)
        elif side == "N":
            B.box("Builtins", mat, a0, y1, z0 + gap, a1, y1 + proud, z1 - gap)
            hb = (hx, y1 + proud, hx + 0.02, y1 + proud + 0.02)
        elif side == "W":
            B.box("Builtins", mat, x0 - proud, a0, z0 + gap, x0, a1, z1 - gap)
            hb = (x0 - proud - 0.02, hx, x0 - proud, hx + 0.02)
        else:
            B.box("Builtins", mat, x1, a0, z0 + gap, x1 + proud, a1, z1 - gap)
            hb = (x1 + proud, hx, x1 + proud + 0.02, hx + 0.02)
        if handles:
            zm = (z0 + z1) / 2
            hl = min(0.5, (z1 - z0) * 0.4)
            B.box("Builtins", "metal", hb[0], hb[1], zm - hl / 2, hb[2], hb[3], zm + hl / 2)


def wardrobe(B, rect, z, h, side, mat="walnut"):
    """通顶柜：柜体侧板和门板同材质，底下一条内缩的深色踢脚。"""
    B.box("Builtins", "carcass", rect[0] + 0.03, rect[1] + 0.03, z, rect[2] - 0.03, rect[3] - 0.03, z + 0.08)
    B.box("Builtins", mat, rect[0], rect[1], z + 0.08, rect[2], rect[3], z + h)
    _fronts(B, rect, z + 0.08, z + h, side, mat)


def cabinet_run(B, rect, z, h, side, mat="walnut", top="stone"):
    B.box("Builtins", "carcass", rect[0], rect[1], z, rect[2], rect[3], z + h)
    _fronts(B, rect, z + 0.08, z + h, side, mat, handles=False)
    if top:
        B.box("Builtins", top, rect[0] - 0.02, rect[1] - 0.02, z + h, rect[2] + 0.02, rect[3] + 0.02, z + h + 0.04)


def bookcase(B, rect, z, h, side, mat="walnut", bay=0.85, pitch=0.37):
    """开放格子书架。side 是敞开的一面。"""
    x0, y0, x1, y1 = rect
    t = 0.025
    along_x = side in "NS"
    back = {"S": (x0, y1 - t, x1, y1), "N": (x0, y0, x1, y0 + t), "W": (x1 - t, y0, x1, y1), "E": (x0, y0, x0 + t, y1)}[side]
    B.box("Builtins", mat, back[0], back[1], z, back[2], back[3], z + h)
    L = (x1 - x0) if along_x else (y1 - y0)
    n = max(1, round(L / bay))
    w = L / n
    a_base = x0 if along_x else y0
    body = {"S": (y0, y1 - t), "N": (y0 + t, y1), "W": (x0, x1 - t), "E": (x0 + t, x1)}[side]   # 进深方向范围

    def put(a0, a1, z0, z1):
        if along_x:
            B.box("Builtins", mat, a0, body[0], z0, a1, body[1], z1)
        else:
            B.box("Builtins", mat, body[0], a0, z0, body[1], a1, z1)

    for i in range(n + 1):
        a = a_base + i * w
        a = min(max(a, a_base), a_base + L - t)
        put(a, a + t, z, z + h)
    rows = int(h / pitch)
    for i in range(n):
        a0, a1 = a_base + i * w + t, a_base + (i + 1) * w
        if i == n - 1:
            a1 = a_base + L - t
        for k in range(rows + 1):
            zz = min(z + k * (h - t) / rows, z + h - t)
            put(a0, a1, zz, zz + t)


def open_wardrobe(B, rect, z, h, side, mat="walnut"):
    """衣帽间开放衣柜：上面两层搁板 + 挂衣杆 + 下面抽屉柜。"""
    x0, y0, x1, y1 = rect
    bookcase(B, rect, z + 1.9, h - 1.9, side, mat=mat, bay=0.9, pitch=0.35)
    along_x = side in "NS"
    t = 0.025
    L = (x1 - x0) if along_x else (y1 - y0)
    n = max(1, round(L / 0.9))
    for i in range(n + 1):                                         # 落地侧板
        a = (x0 if along_x else y0) + min(i * L / n, L - t)
        if along_x:
            B.box("Builtins", mat, a, y0, z, a + t, y1, z + 1.9)
        else:
            B.box("Builtins", mat, x0, a, z, x1, a + t, z + 1.9)
    if along_x:
        ym = (y0 + y1) / 2
        B.box("Builtins", "metal", x0 + t, ym - 0.012, z + 1.75, x1 - t, ym + 0.012, z + 1.775)
        B.box("Builtins", "carcass", x0 + t, y0 + 0.02, z, x1 - t, y1 - 0.02, z + 0.5)
    else:
        xm = (x0 + x1) / 2
        B.box("Builtins", "metal", xm - 0.012, y0 + t, z + 1.75, xm + 0.012, y1 - t, z + 1.775)
        B.box("Builtins", "carcass", x0 + 0.02, y0 + t, z, x1 - 0.02, y1 - t, z + 0.5)


def wall_ref(wall, c):
    """给 wbox 用的"墙面基准"：wall 这面墙的完成面在坐标 c，沿墙坐标直接用世界坐标。"""
    return {"N": (0, 0, 0, c), "S": (0, c, 0, 0), "W": (c, 0, 0, 0), "E": (0, 0, c, 0)}[wall]


def wbox(B, group, mat, rect, wall, u0, u1, v0, v1, z0, z1):
    """贴墙构件：rect 靠 wall 那面墙；u 沿墙（从 rect 的起点量），v 是离墙的距离。"""
    x0, y0, x1, y1 = rect
    if wall == "N":
        B.box(group, mat, x0 + u0, y1 - v1, z0, x0 + u1, y1 - v0, z1)
    elif wall == "S":
        B.box(group, mat, x0 + u0, y0 + v0, z0, x0 + u1, y0 + v1, z1)
    elif wall == "W":
        B.box(group, mat, x0 + v0, y0 + u0, z0, x0 + v1, y0 + u1, z1)
    else:
        B.box(group, mat, x1 - v1, y0 + u0, z0, x1 - v0, y0 + u1, z1)


def headboard_wall(B, wall, c, u0, u1, z, h=1.25, stands=()):
    """床头墙：橡木护墙板 + 顶部搁板和藏灯槽 + 一体的悬挑床头柜。stands = [(u0, u1), ...]。"""
    ref = wall_ref(wall, c)

    def w(g, m, a0, a1, v0, v1, z0, z1):
        wbox(B, g, m, ref, wall, a0, a1, v0, v1, z0, z1)

    w("Builtins", "oak", u0, u1, 0.0, 0.03, z + 0.02, z + h)                  # 护墙板，底部留 2 cm 阴影缝
    w("Builtins", "oak", u0, u1, 0.0, 0.11, z + h, z + h + 0.035)             # 顶部搁板
    w("Builtins", "oak", u0, u1, 0.095, 0.11, z + h + 0.035, z + h + 0.06)    # 挡光条
    w("Lights", "cove", u0 + 0.05, u1 - 0.05, 0.03, 0.07, z + h + 0.035, z + h + 0.043)
    for s0, s1 in stands:
        w("Builtins", "oak", s0, s1, 0.03, 0.42, z + 0.38, z + 0.52)
        w("Lights", "cove", s0 + 0.04, s1 - 0.04, 0.05, 0.08, z + 0.372, z + 0.38)


def niche(B, wall, c, u0, u1, z0, z1):
    """墙面壁龛：深色石材内衬 + 顶部一条灯。"""
    ref = wall_ref(wall, c)
    wbox(B, "Sanitary", "darkstone", ref, wall, u0, u1, 0.0, 0.006, z0, z1)
    wbox(B, "Lights", "cove", ref, wall, u0 + 0.02, u1 - 0.02, 0.006, 0.014, z1 - 0.015, z1 - 0.005)


def shelf(B, rect, z, mat="walnut", t=0.05):
    B.box("Builtins", mat, rect[0], rect[1], z, rect[2], rect[3], z + t)


# ----------------------------------------------------------------------------
# 卫浴洁具
# ----------------------------------------------------------------------------
def vanity(B, rect, z, wall, basins=1, mirror_top=2.25):
    """悬挑的一体式石材台盆 + 橡木抽屉 + 悬浮无框镜（上下沿各一条柔光）。rect 靠 wall 那面墙。"""
    x0, y0, x1, y1 = rect
    L, D = ((x1 - x0), (y1 - y0)) if wall in "NS" else ((y1 - y0), (x1 - x0))

    def w(g, m, a0, a1, v0, v1, z0, z1):
        wbox(B, g, m, rect, wall, a0, a1, v0, v1, z0, z1)

    w("Builtins", "oak", 0.03, L - 0.03, 0.0, D - 0.04, z + 0.38, z + 0.66)
    w("Lights", "cove", 0.06, L - 0.06, 0.03, 0.06, z + 0.372, z + 0.38)
    holes = []
    for i in range(basins):
        cu = L * (i + 0.5) / basins
        bw = min(0.62, L / basins - 0.24)
        holes.append((cu - bw / 2, 0.12, cu + bw / 2, D - 0.07))
        w("Sanitary", "metal", cu - 0.045, cu + 0.045, 0.0, 0.008, z + 0.98, z + 1.06)     # 入墙龙头
        w("Sanitary", "metal", cu - 0.012, cu + 0.012, 0.008, 0.17, z + 1.01, z + 1.03)
    for c in cells_minus((0, 0, L, D), holes):                       # 石材台面，盆的位置凹下去
        w("Sanitary", "stonewall", c[0], c[2], c[1], c[3], z + 0.66, z + 0.86)
    for hx0, hv0, hx1, hv1 in holes:
        w("Sanitary", "stonewall", hx0, hx1, hv0, hv1, z + 0.66, z + 0.76)
    m0, m1 = z + 1.12, z + mirror_top
    w("Sanitary", "mirror", 0.0, L, 0.03, 0.036, m0, m1)
    w("Lights", "cove", 0.02, L - 0.02, 0.012, 0.028, m1 - 0.03, m1 + 0.012)
    w("Lights", "cove", 0.02, L - 0.02, 0.012, 0.028, m0 - 0.012, m0 + 0.03)


def toilet(B, bx, by, z, facing):
    """壁挂马桶。(bx, by) 是靠墙那一边的中点，facing 是人坐着面朝的方向。"""
    w, d = 0.36, 0.54
    dx, dy = {"E": (1, 0), "W": (-1, 0), "N": (0, 1), "S": (0, -1)}[facing]
    if dx:
        B.box("SanitarySoft", "ceramic", bx, by - w / 2, z + 0.10, bx + dx * d, by + w / 2, z + 0.40)
        B.box("Sanitary", "ceramic", bx + dx * 0.04, by - w / 2 + 0.01, z + 0.40, bx + dx * (d - 0.01), by + w / 2 - 0.01, z + 0.425)
        B.box("Sanitary", "metal", bx, by - 0.12, z + 0.95, bx + dx * 0.012, by + 0.12, z + 1.11)
    else:
        B.box("SanitarySoft", "ceramic", bx - w / 2, by, z + 0.10, bx + w / 2, by + dy * d, z + 0.40)
        B.box("Sanitary", "ceramic", bx - w / 2 + 0.01, by + dy * 0.04, z + 0.40, bx + w / 2 - 0.01, by + dy * (d - 0.01), z + 0.425)
        B.box("Sanitary", "metal", bx - 0.12, by, z + 0.95, bx + 0.12, by + dy * 0.012, z + 1.11)


def shower(B, rect, z, glass):
    """淋浴区：深色石材地面 + 线性地漏 + 固定玻璃隔断（底部金属槽收口）+ 顶喷。
    glass = [(x0, y0, x1, y1), ...] 玻璃线段。"""
    x0, y0, x1, y1 = rect
    B.box("Sanitary", "darkstone", x0, y0, z, x1, y1, z + 0.006)
    if x1 - x0 > y1 - y0:
        B.box("Sanitary", "metal", x0 + 0.1, y1 - 0.12, z + 0.006, x1 - 0.1, y1 - 0.06, z + 0.009)
    else:
        B.box("Sanitary", "metal", x1 - 0.12, y0 + 0.1, z + 0.006, x1 - 0.06, y1 - 0.1, z + 0.009)
    for gx0, gy0, gx1, gy1 in glass:
        if gx0 == gx1:
            B.box("Glazing", "glass", gx0 - 0.005, gy0, z + 0.02, gx0 + 0.005, gy1, z + 2.1)
            B.box("Glazing", "metal", gx0 - 0.012, gy0, z, gx0 + 0.012, gy1, z + 0.02)
        else:
            B.box("Glazing", "glass", gx0, gy0 - 0.005, z + 0.02, gx1, gy0 + 0.005, z + 2.1)
            B.box("Glazing", "metal", gx0, gy0 - 0.012, z, gx1, gy0 + 0.012, z + 0.02)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    B.cyl("Sanitary", "metal", cx, cy, z + 2.20, z + 2.22, 0.13)
    B.cyl("Sanitary", "metal", cx, cy, z + 2.22, z + 2.55, 0.012, n=8)


def tub(B, rect, z):
    """整体石材体块浴缸：宽边 + 白色内胆 + 侧边龙头。"""
    inner = (rect[0] + 0.13, rect[1] + 0.13, rect[2] - 0.13, rect[3] - 0.13)
    for c in cells_minus(rect, [inner]):
        B.box("Sanitary", "stonewall", c[0], c[1], z, c[2], c[3], z + 0.58)
    B.box("Sanitary", "ceramic", inner[0], inner[1], z, inner[2], inner[3], z + 0.14)
    ym = (rect[1] + rect[3]) / 2
    B.box("Sanitary", "metal", rect[0] + 0.04, ym - 0.015, z + 0.58, rect[0] + 0.07, ym + 0.015, z + 0.80)
    B.box("Sanitary", "metal", rect[0] + 0.07, ym - 0.012, z + 0.78, rect[0] + 0.24, ym + 0.012, z + 0.80)


def _pendant(B, cx, cy, z_bottom, z_ceiling, r=0.11, h=0.28):
    B.cyl("Lights", "metal", cx, cy, z_bottom + h, z_ceiling, 0.006, n=6)
    B.cyl("Lights", "metal", cx, cy, z_bottom + h - 0.02, z_bottom + h + 0.04, r * 0.55, n=20)
    B.cyl("Lights", "glow", cx, cy, z_bottom, z_bottom + h - 0.02, r, n=20)


# ----------------------------------------------------------------------------
# 一层
# ----------------------------------------------------------------------------
def build_1f(B):
    z = vp.FLOOR_Z["1F"] + 0.02
    top = lambda room: ceiling_z("1F", room) - z - 0.01            # 通顶柜体的高度
    # 客厅：北墙橡木饰面（四周留阴影缝）+ 内凹的波浪竖条浮雕（顶部洗墙灯）+ 悬挑矮柜（柜底灯带）+ 通高组合吊灯
    ax0, ax1, az0, az1 = 10.7, 13.9, 0.90, 2.40                    # 浮雕壁龛，中线 x = 12.3 对沙发
    for c in cells_minus((7.52, z + 0.02, 15.38, 2.98), [(ax0, az0, ax1, az1)]):
        B.box("Builtins", "oak", c[0], 17.66, c[1], c[2], 17.69, c[3])
    B.box("Lights", "cove", 7.6, 17.665, 2.984, 15.3, 17.695, 2.994)
    B.box("Builtins", "darkstone", ax0, 17.682, az0, ax1, 17.69, az1)              # 壁龛深色底板
    fw = 0.012                                                                     # 深色金属收边框
    for c in cells_minus((ax0 - fw, az0 - fw, ax1 + fw, az1 + fw), [(ax0, az0, ax1, az1)]):
        B.box("Builtins", "metal", c[0], 17.654, c[1], c[2], 17.66, c[3])
    B.box("Lights", "cove", ax0 + 0.03, 17.555, az1 - 0.012, ax1 - 0.03, 17.575, az1 - 0.004)  # 顶部洗墙灯
    pitch = 0.05
    n = int(round((ax1 - ax0 - 0.04) / pitch))
    for i in range(n):                                                             # 竖条出墙深度沿两道正弦起伏
        u = (i + 0.5) / n
        d = 0.012 + 0.085 * (0.5 + 0.36 * math.sin(u * math.tau * 1.5 - 0.6) + 0.14 * math.sin(u * math.tau * 4.0 + 1.1))
        fx = ax0 + 0.02 + i * pitch
        B.box("Builtins", "plaster", fx + 0.001, 17.682 - d, az0 + 0.02, fx + pitch - 0.001, 17.682, az1 - 0.03)
    B.box("Builtins", "walnut", 9.9, 17.26, 0.30, 14.7, 17.66, 0.58)
    B.box("Builtins", "darkstone", 9.88, 17.24, 0.58, 14.72, 17.66, 0.61)
    B.box("Lights", "cove", 10.0, 17.5, 0.288, 14.6, 17.62, 0.30)
    for px, py, pz, r in ((11.7, 12.7, 3.2, 0.17), (12.35, 13.25, 2.75, 0.21), (12.95, 12.75, 3.6, 0.16),
                          (12.1, 12.25, 4.0, 0.14), (12.6, 13.65, 4.3, 0.17), (11.5, 13.4, 3.85, 0.13),
                          (13.15, 13.35, 3.1, 0.13)):
        _pendant(B, px, py, pz, ROOF_Z - 0.05, r=r, h=r * 2.3)
    # 餐厅：条形吊灯 + 餐桌上方的橡木吊顶板（四周藏灯）
    B.box("Lights", "glow", 17.7, 12.22, 1.62, 19.7, 12.28, 1.66)
    B.box("Lights", "metal", 17.68, 12.20, 1.66, 19.72, 12.30, 1.70)
    zc = ceiling_z("1F", "餐厅")
    for cx in (17.9, 19.5):
        B.cyl("Lights", "metal", cx, 12.25, 1.70, zc - 0.09, 0.005, n=6)
    B.box("Ceilings", "metal", 17.22, 11.57, zc - 0.04, 20.18, 12.93, zc)
    B.box("Ceilings", "oak", 17.1, 11.45, zc - 0.09, 20.3, 13.05, zc - 0.04)
    for c in cells_minus((17.14, 11.49, 20.26, 13.01), [(17.17, 11.52, 20.23, 12.98)]):
        B.box("Lights", "cove", c[0], c[1], zc - 0.035, c[2], c[3], zc - 0.025)
    # 厨房：石材瀑布边中岛（带水槽）、北墙地柜（灶台、石材背板、带灯搁板、薄板烟机）、东墙通顶高柜（嵌入电器）
    B.box("Builtins", "metal", 16.76, 15.13, z, 19.64, 15.81, z + 0.10)                 # 内缩踢脚
    B.box("Builtins", "walnut", 16.68, 15.06, z + 0.10, 19.72, 15.88, z + 0.84)
    for ex0, ex1 in ((16.60, 16.68), (19.72, 19.80)):
        B.box("Builtins", "stonewall", ex0, 14.86, z, ex1, 15.89, z + 0.90)
    B.box("Builtins", "stonewall", 16.68, 14.86, z + 0.84, 19.72, 15.89, z + 0.90)
    B.box("Builtins", "metal", 17.2, 15.26, z + 0.90, 17.9, 15.66, z + 0.906)
    B.box("Builtins", "metal", 17.53, 15.69, z + 0.90, 17.56, 15.72, z + 1.22)
    B.box("Builtins", "metal", 17.535, 15.52, z + 1.20, 17.555, 15.69, z + 1.22)
    cabinet_run(B, (15.6, 17.12, 21.0, 17.69), z, 0.86, "S", top="stonewall")
    B.box("Builtins", "blackglass", 18.1, 17.2, z + 0.90, 19.0, 17.62, z + 0.906)
    B.box("Builtins", "stonewall", 15.6, 17.688, z + 0.90, 21.0, 17.70, 2.1)             # 背板到高窗窗台
    B.box("Builtins", "metal", 18.0, 17.24, 1.62, 19.1, 17.688, 1.70)                    # 薄板烟机
    B.box("Lights", "cove", 18.1, 17.3, 1.612, 19.0, 17.36, 1.62)
    for sx0, sx1 in ((15.7, 17.8), (19.3, 20.9)):
        B.box("Builtins", "oak", sx0, 17.44, 1.48, sx1, 17.688, 1.52)
        B.box("Lights", "cove", sx0 + 0.05, 17.62, 1.472, sx1 - 0.05, 17.66, 1.48)
    wardrobe(B, (21.05, 14.52, 21.69, 17.69), z, top("厨房"), "W")
    for oz0, oz1 in ((0.85, 1.42), (1.47, 1.95)):                                        # 嵌入式烤箱、蒸箱
        B.box("Builtins", "blackglass", 21.024, 16.22, oz0, 21.032, 16.80, oz1)
    B.box("Trim", "metal", 15.5, 14.49, z, 22.0 - WALL_T, 14.51, z + 0.002)              # 木地板和石材地面的交接条
    B.box("Trim", "metal", 15.49, 14.51, z, 15.51, 18.0 - WALL_T, z + 0.002)
    # 玄关：进门左手北墙全身镜
    B.box("Sanitary", "mirror", 6.80, 17.688, z + 0.3, 7.40, 17.697, z + 2.3)
    # 玄关：客卫和洗衣房两扇门之间的通顶鞋柜；门厅西墙悬挑矮鞋柜 + 换鞋凳
    wardrobe(B, (3.55, 15.74, 3.92, 16.43), z, top("玄关"), "E", mat="oak")
    sc = (3.55, 12.98, 3.90, 14.78)
    B.box("Builtins", "oak", *sc[:2], z + 0.18, *sc[2:], z + 0.78)
    _fronts(B, sc, z + 0.18, z + 0.78, "E", "oak", handles=False)
    B.box("Builtins", "darkstone", 3.55, 12.96, z + 0.78, 3.93, 14.80, z + 0.81)
    B.box("Lights", "cove", 3.60, 13.05, z + 0.172, 3.66, 14.70, z + 0.18)
    B.box("Builtins", "walnut", 3.55, 12.06, z + 0.39, 3.95, 12.98, z + 0.45)
    B.box("Builtins", "walnut", 3.557, 12.06, z, 3.95, 12.10, z + 0.39)
    hx0, hy0, hx1, hy1 = vp.STAIR_HOLE
    B.box("Trim", "metal", 4.9 + PART_T / 2, 9.99, z, 7.0 - WALL_T, 10.01, z + 0.002)       # 石材和木地板的交接条
    B.box("Trim", "metal", 7.49, 10.0 + WALL_T, z, 7.51, hy0, z + 0.002)
    B.box("Trim", "metal", 7.49, hy1, z, 7.51, 18.0 - WALL_T, z + 0.002)
    # 客卫
    toilet(B, 0.74, 16.06, z, "N")                                          # 石材隔断挡住门口视线
    B.box("Partitions", "stonewall", 1.15, 16.06, z, 1.23, 16.65, ceiling_z("1F", "客卫"))
    vanity(B, (1.6, 17.2, 2.9, 17.70), z, "N", mirror_top=2.0)             # 上面是横向高窗
    # 洗衣房：南墙一排台面 + 两台嵌入式机器 + 通顶高柜
    cabinet_run(B, (1.75, 13.06, 2.85, 13.66), z, 0.86, "N", mat="lacquer")
    B.box("Builtins", "stone", 0.33, 13.04, z + 0.86, 1.75, 13.68, z + 0.90)
    for a in (0.36, 1.06):
        B.box("Builtins", "lacquer", a, 13.06, z, a + 0.66, 13.66, z + 0.86)
        B.box("Builtins", "blackglass", a + 0.13, 13.66, z + 0.28, a + 0.53, 13.668, z + 0.68)
    wardrobe(B, (2.87, 13.06, 3.44, 13.66), z, top("洗衣房"), "N", mat="lacquer")
    # 储藏：西墙搁架
    bookcase(B, (0.32, 10.08, 0.80, 12.92), z, 2.2, "E", mat="oak", bay=0.95, pitch=0.44)
    # 书房：北墙 = 下面一排封闭矮柜 + 上面书架（两格带门、层板灯）；南墙 = 通长书桌 + 胡桃木背板 + 带灯搁板
    sh0, sh1 = vp.STUDY_SHELF
    cabinet_run(B, (sh0, 9.47, sh1, 9.94), z, 0.74, "S", top="walnut")
    bz, bh = z + 0.78, top("书房") - 0.78
    bookcase(B, (sh0, 9.57, sh1, 9.94), bz, bh, "S", pitch=0.42)
    bw = (sh1 - sh0) / 6
    for i in (1, 4):
        _fronts(B, (sh0 + i * bw + 0.02, 9.57, sh0 + (i + 1) * bw - 0.005, 9.94), bz, bz + bh, "S", "walnut")
    rows = int(bh / 0.42)
    for i in (0, 2, 3, 5):
        for k in (1, 3):
            zz = bz + k * (bh - 0.025) / rows
            B.box("Lights", "cove", sh0 + i * bw + 0.08, 9.895, zz - 0.012, sh0 + (i + 1) * bw - 0.06, 9.91, zz)
    B.box("Builtins", "walnut", 0.32, 5.555, z + 0.75, 3.4, 5.57, z + 1.50)
    shelf(B, (0.32, 5.56, 3.4, 6.25), z + 0.71, t=0.04)
    B.box("Builtins", "walnut", 3.36, 5.56, z, 3.4, 6.25, z + 0.71)
    B.box("Builtins", "walnut", 0.32, 5.58, z + 0.15, 0.92, 6.22, z + 0.71)
    shelf(B, (0.32, 5.555, 3.4, 5.80), z + 1.50, t=0.04)
    B.box("Lights", "cove", 0.4, 5.60, z + 1.492, 3.3, 5.64, z + 1.50)
    # 客卧：北墙 = 通顶嵌入衣柜 + 床头墙（护墙板、灯槽、一体床头柜）
    wardrobe(B, (0.31, 5.0, 2.95, 5.45), z, top("客卧"), "S", mat="oak")
    headboard_wall(B, "N", 5.45, 2.97, 5.70, z, stands=[(2.99, 3.55), (5.45, 5.70)])
    # 客卧卫
    shower(B, (0.31, 1.31, 1.5, 2.4), z, [(1.5, 1.31, 1.5, 2.4)])
    niche(B, "S", 1.30, 0.55, 1.15, z + 1.0, z + 1.3)
    toilet(B, 2.74, 1.9, z, "W")
    vanity(B, (0.30, 2.45, 0.82, 3.12), z, "W")


# ----------------------------------------------------------------------------
# 二层
# ----------------------------------------------------------------------------
def build_2f(B):
    z = vp.FLOOR_Z["2F"] + 0.02
    top = lambda room: ceiling_z("2F", room) - z - 0.01
    # 次卧 A：南墙两组通顶衣柜 + 门上吊柜连成一面；北墙床头墙
    h = top("次卧 A")
    wardrobe(B, (2.33, 13.06, 3.44, 13.6), z, h, "N", mat="oak")
    wardrobe(B, (0.31, 13.06, 1.33, 13.6), z, h, "N", mat="oak")
    wardrobe(B, (1.33, 13.06, 2.33, 13.6), z + 2.14, h - 2.14, "N", mat="oak")
    headboard_wall(B, "N", 17.70, 0.31, 3.44, z, stands=[(0.33, 0.80), (2.70, 3.20)])
    # 次卧 A 卫
    vanity(B, (0.9, 10.06, 2.2, 10.58), z, "S")
    toilet(B, 0.30, 12.0, z, "E")
    shower(B, (2.45, 10.06, 3.44, 11.9), z, [(2.45, 10.06, 2.45, 11.9)])
    niche(B, "E", 3.44, 10.6, 11.2, z + 1.0, z + 1.3)
    # 主卧：北墙整面通高橡木饰面（房门同材质，藏在墙面里）+ 床头灯缝 + 悬挑矮柜
    zt = ceiling_z("2F", "主卧") - 0.02
    for u0, u1, z0 in ((0.31, 3.39, z + 0.02), (4.31, 6.69, z + 0.02), (3.39, 4.31, z + 2.085)):
        B.box("Builtins", "oak", u0, 5.435, z0, u1, 5.45, zt)
    B.box("Lights", "cove", 0.40, 5.428, z + 1.10, 3.34, 5.436, z + 1.115)
    for u0, u1 in ((0.50, 1.07), (3.11, 3.36)):                                          # 床两侧悬挑床头柜
        B.box("Builtins", "oak", u0, 5.03, z + 0.38, u1, 5.435, z + 0.52)
    B.box("Builtins", "walnut", 4.5, 5.0, z + 0.25, 6.6, 5.435, z + 0.66)
    B.box("Builtins", "darkstone", 4.48, 4.98, z + 0.66, 6.62, 5.435, z + 0.69)
    B.box("Lights", "cove", 4.6, 5.28, z + 0.242, 6.5, 5.40, z + 0.25)
    # 衣帽间：南北两面 = 开放挂衣区 + 一段封闭通顶柜，挂衣区顶上藏灯；东墙全身镜
    h = top("衣帽间")
    open_wardrobe(B, (1.25, 9.38, 2.9, 9.94), z, h, "S")
    wardrobe(B, (0.31, 9.38, 1.25, 9.94), z, h, "S")
    open_wardrobe(B, (0.31, 5.56, 1.95, 6.12), z, h, "N")
    wardrobe(B, (1.95, 5.56, 2.9, 6.12), z, h, "N")
    B.box("Lights", "cove", 1.35, 9.86, z + 1.888, 2.8, 9.90, z + 1.90)
    B.box("Lights", "cove", 0.4, 5.60, z + 1.888, 1.85, 5.64, z + 1.90)
    B.box("Sanitary", "mirror", 2.94, 8.4, z + 0.1, 2.949, 9.2, z + 2.2)
    # 主卫：南端 = 马桶间 + 淋浴间（石材隔墙分开），东墙双人一体台盆，北端整体石材浴缸
    B.box("Partitions", "stonewall", 5.62, 5.56, z, 5.70, 6.75, ceiling_z("2F", "主卫"))
    toilet(B, 5.19, 5.56, z, "N")
    shower(B, (5.70, 5.56, 6.70, 6.75), z, [(6.40, 6.75, 6.70, 6.75)])
    niche(B, "E", 6.70, 5.95, 6.6, z + 1.0, z + 1.3)
    vanity(B, (6.14, 7.55, 6.70, 9.0), z, "E", basins=2)
    tub(B, (4.76, 9.04, 6.70, 9.94), z)
    niche(B, "N", 9.94, 5.2, 6.3, z + 0.95, z + 1.25)
    # 次卧 B：西墙床头墙，北墙两扇门之间通顶衣柜
    headboard_wall(B, "W", 15.55, 10.31, 14.44, z, stands=[(10.45, 11.05), (12.95, 13.55)])
    wardrobe(B, (17.0, 13.95, 20.18, 14.44), z, top("次卧 B"), "S", mat="oak")
    # 茶室：东北角悬浮木地台 + 三张榻榻米；东南角壁龛（落掛、立柱、洗墙灯）；北墙脚洗墙灯；西墙低位内窗
    px0 = 16.9                                                                           # 地台西边线，再往西是东连廊
    B.box("Builtins", "metal", px0 + 0.08, 15.68, z, 19.45, 17.70, z + 0.05)
    B.box("Builtins", "oak", px0, 15.60, z + 0.05, 19.45, 17.70, z + 0.21)
    B.box("Lights", "cove", px0 + 0.1, 15.64, z + 0.04, 19.4, 15.67, z + 0.05)
    B.box("Lights", "cove", px0 + 0.04, 15.7, z + 0.04, px0 + 0.07, 17.65, z + 0.05)
    B.box("Builtins", "oak", px0, 15.60, z + 0.21, 19.45, 15.65, z + 0.25)                # 地台木边框
    B.box("Builtins", "oak", px0, 15.65, z + 0.21, px0 + 0.05, 17.70, z + 0.25)
    B.box("Builtins", "tatami", px0 + 0.05, 15.65, z + 0.21, 19.45, 17.70, z + 0.25)
    mw = (19.45 - px0 - 0.05) / 3
    for k in range(4):                                                                   # 榻榻米包边
        hx = px0 + 0.05 + k * mw
        B.box("Builtins", "heri", max(px0 + 0.05, hx - 0.025), 15.65, z + 0.25, min(19.45, hx + 0.025), 17.70, z + 0.2515)
    for k in range(18):                                                                  # 东连廊和茶室之间的通高木格栅
        gy = 15.62 + k * 0.12
        if gy + 0.045 < 17.695:
            B.box("Builtins", "oak", 16.80, gy, z, 16.86, gy + 0.045, CEILING["2F"])
    B.box("Lights", "cove", 17.0, 17.665, z + 0.25, 19.3, 17.69, z + 0.262)
    zr = CEILING["2F"]
    B.box("Builtins", "walnut", 18.2, 14.55, z, 19.45, 15.55, z + 0.10)                   # 壁龛地板
    B.box("Builtins", "oak", 18.2, 15.48, z + 0.10, 18.27, 15.55, zr)                     # 立柱
    B.box("Builtins", "oak", 18.27, 15.49, z + 1.95, 19.45, 15.54, z + 2.07)              # 落掛
    B.box("Partitions", "plaster", 18.27, 15.495, z + 2.07, 19.45, 15.535, zr)            # 落掛上面的垂壁
    B.box("Lights", "cove", 18.35, 15.40, z + 2.05, 19.4, 15.44, z + 2.062)
    # 次卧 B 卫
    vanity(B, (19.56, 15.5, 20.08, 16.9), z, "W")
    toilet(B, 21.70, 15.5, z, "W")
    shower(B, (20.4, 16.7, 21.70, 17.70), z, [(20.4, 16.7, 20.4, 17.70)])
    niche(B, "N", 17.70, 20.7, 21.4, z + 1.0, z + 1.3)


# ----------------------------------------------------------------------------
# 地下一层
# ----------------------------------------------------------------------------
def build_b1(B):
    z = vp.FLOOR_Z["B1"] + 0.02
    zc = CEILING["B1"]
    # 车库：车位线、挡轮杆、工作台、条形灯
    for lx in (16.05, 18.72, 21.38):
        B.box("Builtins", "lacquer", lx, 10.6, z, lx + 0.1, 15.9, z + 0.003)
    for lx in (16.15, 18.80):
        B.box("Builtins", "concrete", lx + 0.45, 10.9, z, lx + 2.15, 11.05, z + 0.10)
    cabinet_run(B, (9.9, 10.32, 13.2, 10.92), z, 0.86, "N", mat="lacquer", top="walnut")
    B.box("Builtins", "oak", 9.9, 10.31, z + 1.1, 13.2, 10.33, z + 2.2)
    wardrobe(B, (9.56, 11.0, 10.1, 13.35), z, 2.6, "E", mat="lacquer")                    # 一体化工具收纳柜
    B.box("Builtins", "metal", 21.62, 13.0, z + 1.0, 21.70, 13.3, z + 1.5)               # 充电桩预留
    B.box("Lights", "cove", 21.612, 13.12, z + 1.38, 21.62, 13.18, z + 1.40)
    for lx in (12.2, 14.95, 17.65, 20.35):
        B.box("Lights", "metal", lx - 0.06, 11.0, zc - 0.05, lx + 0.06, 17.0, zc)
        B.box("Lights", "striplight", lx - 0.04, 11.02, zc - 0.058, lx + 0.04, 16.98, zc - 0.05)
    # 健身房：北墙通长镜面
    B.box("Sanitary", "mirror", 0.5, 17.68, z + 0.1, 5.2, 17.69, z + 2.3)
    # 设备间：两个储水罐 + 配电箱
    for cy in (10.72, 11.65):
        B.cyl("Builtins", "lacquer", 0.95, cy, z, z + 1.7, 0.38)
        B.cyl("Builtins", "metal", 0.95, cy, z + 1.7, z + 2.0, 0.03, n=8)
    B.box("Builtins", "metal", 1.8, 12.29, z + 1.0, 2.6, 12.35, z + 1.9)
    # 地下卫生间：西端淋浴，马桶在石材隔断后，南墙台盆
    shower(B, (0.31, 12.46, 1.5, 14.44), z, [(1.5, 12.46, 1.5, 13.45)])
    niche(B, "S", 12.46, 0.6, 1.2, z + 1.0, z + 1.3)
    toilet(B, 2.06, 12.46, z, "N")
    B.box("Partitions", "stonewall", 2.62, 12.46, z, 2.70, 13.12, ceiling_z("B1", "地下卫"))
    vanity(B, (2.9, 12.46, 4.4, 12.98), z, "S")
    # 影音室：东墙屏幕、后排地台带一级台阶、南北墙吸音木格栅、台阶灯带
    B.box("Builtins", "blackglass", 6.66, 4.5, z + 0.55, 6.69, 8.5, z + 2.55)
    B.box("Builtins", "screen", 6.64, 4.6, z + 0.65, 6.66, 8.4, z + 2.45)
    B.box("Builtins", "carpet", 1.9, 3.31, z, 2.2, 9.94, z + 0.15)
    B.box("Builtins", "carpet", 0.31, 3.31, z, 1.9, 9.94, z + 0.30)
    B.box("Lights", "glow", 2.2, 3.4, z + 0.12, 2.208, 9.85, z + 0.14)
    B.box("Lights", "glow", 1.9, 3.4, z + 0.27, 1.908, 9.85, z + 0.29)
    x = 0.4
    while x < 6.5:
        B.box("Builtins", "timber", x, 3.31, z, x + 0.06, 3.35, zc)
        if not 5.72 < x < 6.72:                                # 北墙门洞处不做
            B.box("Builtins", "timber", x, 9.90, z, x + 0.06, 9.94, zc)
        x += 0.14
    for px in (1.1, 2.7, 4.3, 5.6):
        for py in (4.6, 6.6, 8.6):
            B.cyl("Lights", "downlight", px, py, zc - 0.016, zc - 0.012, 0.035, n=16)


def build_all(B):
    build_partitions(B)
    build_stairs(B)
    build_floors(B)
    build_ceilings(B)
    build_downlights(B)
    for level, rooms in vp.ROOMS.items():
        for r in rooms:
            if "卫" in r[0]:
                line_room(B, level, r[0], "stonewall")
    build_1f(B)
    build_2f(B)
    build_b1(B)

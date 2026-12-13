"""室内硬装：隔墙、楼梯、各房间地面、固定柜体、卫浴洁具、灯具。由 build_villa.py 调用。

软装（沙发、床、椅、植物、车等）不在这里，位置见 villa_plan.SOFT_ANCHORS。
"""
import villa_plan as vp

PART_T = 0.10          # 隔墙厚
DOOR_W, DOOR_H = 0.9, 2.1
SLAB_T = 0.30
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


def build_partitions(B):
    ceil = {"B1": -SLAB_T, "1F": vp.FLOOR_HEIGHT["1F"] - SLAB_T, "2F": ROOF_Z - 0.05}
    for level in ("B1", "1F", "2F"):
        z0, z1 = vp.FLOOR_Z[level], ceil[level]
        h = PART_T / 2
        for x0, y0, x1, y1, kind in vp.partitions(level):
            vertical = x0 == x1

            def put(group, mat, a0, a1, zz0, zz1, t=h):
                if vertical:
                    B.box(group, mat, x0 - t, a0, zz0, x0 + t, a1, zz1)
                else:
                    B.box(group, mat, a0, y0 - t, zz0, a1, y0 + t, zz1)

            a0, a1 = (y0, y1) if vertical else (x0, x1)
            # 端头如果顶到外轮廓，就缩回到外墙厚度以内，避免和外墙面共面
            if _on_outline(level, x0, y0):
                a0 += 0.15
            if _on_outline(level, x1, y1):
                a1 -= 0.15
            if kind == "solid" or a1 - a0 < DOOR_W + 0.2:
                put("Partitions", "plaster", a0, a1, z0, z1)
                continue
            mid = (a0 + a1) / 2
            d0, d1 = mid - DOOR_W / 2, mid + DOOR_W / 2
            put("Partitions", "plaster", a0, d0, z0, z1)
            put("Partitions", "plaster", d1, a1, z0, z1)
            put("Partitions", "plaster", d0, d1, z0 + DOOR_H, z1)
            n_door = sum(1 for d in B.doors if d["name"].startswith(f"Door_{level}_")) + 1
            zb, zt = z0 + 0.02, z0 + DOOR_H - 0.01
            if vertical:
                parts = [("timber", (x0 - 0.02, d0 + 0.01, zb, x0 + 0.02, d1 - 0.01, zt)),
                         ("metal", (x0 - 0.07, d1 - 0.14, z0 + 1.0, x0 + 0.07, d1 - 0.12, z0 + 1.02)),
                         ("metal", (x0 - 0.07, d1 - 0.14, z0 + 1.0, x0 - 0.05, d1 - 0.04, z0 + 1.02)),
                         ("metal", (x0 + 0.05, d1 - 0.14, z0 + 1.0, x0 + 0.07, d1 - 0.04, z0 + 1.02))]
                B.door(f"Door_{level}_{n_door:02d}", parts, (x0, d0 + 0.01), level=level)
            else:
                parts = [("timber", (d0 + 0.01, y0 - 0.02, zb, d1 - 0.01, y0 + 0.02, zt)),
                         ("metal", (d1 - 0.14, y0 - 0.07, z0 + 1.0, d1 - 0.12, y0 + 0.07, z0 + 1.02)),
                         ("metal", (d1 - 0.14, y0 - 0.07, z0 + 1.0, d1 - 0.04, y0 - 0.05, z0 + 1.02)),
                         ("metal", (d1 - 0.14, y0 + 0.05, z0 + 1.0, d1 - 0.04, y0 + 0.07, z0 + 1.02))]
                B.door(f"Door_{level}_{n_door:02d}", parts, (d0 + 0.01, y0), level=level)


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
        # 两侧斜玻璃栏板（地下那跑靠墙，不做）
        if base == vp.FLOOR_Z["1F"]:
            for gx in (s["x0"] + 0.01, s["x1"] - 0.03):
                B.hexa("Glazing", "glass",
                       [(gx, ya, base + 0.05), (gx + 0.015, ya, base + 0.05), (gx + 0.015, yb, base + 3.3 + 0.05), (gx, yb, base + 3.3 + 0.05)],
                       [(gx, ya, base + 1.05), (gx + 0.015, ya, base + 1.05), (gx + 0.015, yb, base + 3.3 + 1.05), (gx, yb, base + 3.3 + 1.05)])
    # 一层楼板洞口护栏（下地下室的那个洞）
    x0, y0, x1, y1 = vp.STAIR_HOLE
    B.box("Glazing", "glass", x0 - 0.05, y0, 0.02, x0 - 0.035, y1, 1.1)
    B.box("Glazing", "glass", x1 + 0.03, y0, 0.02, x1 + 0.045, 14.45, 1.1)
    # 二层楼板洞口护栏
    z = vp.FLOOR_Z["2F"]
    B.box("Glazing", "glass", x0 - 0.05, y0, z + 0.02, x0 - 0.035, y1, z + 1.1)
    B.box("Glazing", "glass", x0 - 0.05, y1 + 0.02, z + 0.02, x1 - 0.04, y1 + 0.035, z + 1.1)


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
            if name not in vp.NESTED:
                holes += nested
            if level == "1F":                      # 入户门廊那块是室外石材，另做
                holes.append((pt["x0"] + pt["fin"], 18.0 - pt["depth"], pt["x1"] - pt["fin"], 18.0))
            for c in cells_minus(rect, holes):
                B.box("Floors", vp.floor_material(name), c[0], c[1], z, c[2], c[3], z + 0.02)


# ----------------------------------------------------------------------------
# 筒灯
# ----------------------------------------------------------------------------
CEILING = {"B1": -SLAB_T, "1F": vp.FLOOR_HEIGHT["1F"] - SLAB_T, "2F": ROOF_Z - 0.05}


def build_downlights(B):
    for level, rooms in vp.ROOMS.items():
        zc = CEILING[level]
        nested = [r[1:] for r in rooms if r[0] in vp.NESTED]
        for r in rooms:
            name, (x0, y0, x1, y1) = r[0], r[1:]
            if name in vp.VOIDS or "客厅" in name or "车库" in name or "影音" in name:
                continue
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
    B.box("Builtins", "carcass", rect[0], rect[1], z, rect[2], rect[3], z + h)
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


def headboard(B, rect, z, h=1.2):
    """贴墙的木饰面床头背板。"""
    B.box("Builtins", "timber", rect[0], rect[1], z, rect[2], rect[3], z + h)


def shelf(B, rect, z, mat="walnut", t=0.05):
    B.box("Builtins", mat, rect[0], rect[1], z, rect[2], rect[3], z + t)


# ----------------------------------------------------------------------------
# 卫浴洁具
# ----------------------------------------------------------------------------
def vanity(B, rect, z, wall):
    """台盆柜 + 台上盆 + 龙头 + 镜子（带灯带）。wall = 靠哪面墙。"""
    x0, y0, x1, y1 = rect
    B.box("Builtins", "walnut", x0, y0, z + 0.30, x1, y1, z + 0.80)
    B.box("Builtins", "stone", x0 - 0.01, y0 - 0.01, z + 0.80, x1 + 0.01, y1 + 0.01, z + 0.84)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    bw, bd = (0.52, 0.34) if wall in "NS" else (0.34, 0.52)
    outer = (cx - bw / 2, cy - bd / 2, cx + bw / 2, cy + bd / 2)
    inner = (outer[0] + 0.025, outer[1] + 0.025, outer[2] - 0.025, outer[3] - 0.025)
    for c in cells_minus(outer, [inner]):
        B.box("Sanitary", "ceramic", c[0], c[1], z + 0.84, c[2], c[3], z + 0.96)
    B.box("Sanitary", "ceramic", inner[0], inner[1], z + 0.84, inner[2], inner[3], z + 0.86)
    m0, m1 = z + 1.05, z + 2.0
    if wall == "N":
        B.box("Sanitary", "metal", cx - 0.015, y1 - 0.06, z + 0.84, cx + 0.015, y1 - 0.03, z + 1.06)
        B.box("Sanitary", "metal", cx - 0.012, y1 - 0.18, z + 1.04, cx + 0.012, y1 - 0.06, z + 1.06)
        B.box("Sanitary", "mirror", x0, y1 - 0.012, m0, x1, y1 - 0.002, m1)
        B.box("Lights", "glow", x0, y1 - 0.03, m1, x1, y1 - 0.002, m1 + 0.02)
    elif wall == "S":
        B.box("Sanitary", "metal", cx - 0.015, y0 + 0.03, z + 0.84, cx + 0.015, y0 + 0.06, z + 1.06)
        B.box("Sanitary", "metal", cx - 0.012, y0 + 0.06, z + 1.04, cx + 0.012, y0 + 0.18, z + 1.06)
        B.box("Sanitary", "mirror", x0, y0 + 0.002, m0, x1, y0 + 0.012, m1)
        B.box("Lights", "glow", x0, y0 + 0.002, m1, x1, y0 + 0.03, m1 + 0.02)
    elif wall == "W":
        B.box("Sanitary", "metal", x0 + 0.03, cy - 0.015, z + 0.84, x0 + 0.06, cy + 0.015, z + 1.06)
        B.box("Sanitary", "metal", x0 + 0.06, cy - 0.012, z + 1.04, x0 + 0.18, cy + 0.012, z + 1.06)
        B.box("Sanitary", "mirror", x0 + 0.002, y0, m0, x0 + 0.012, y1, m1)
        B.box("Lights", "glow", x0 + 0.002, y0, m1, x0 + 0.03, y1, m1 + 0.02)
    else:
        B.box("Sanitary", "metal", x1 - 0.06, cy - 0.015, z + 0.84, x1 - 0.03, cy + 0.015, z + 1.06)
        B.box("Sanitary", "metal", x1 - 0.18, cy - 0.012, z + 1.04, x1 - 0.06, cy + 0.012, z + 1.06)
        B.box("Sanitary", "mirror", x1 - 0.012, y0, m0, x1 - 0.002, y1, m1)
        B.box("Lights", "glow", x1 - 0.03, y0, m1, x1 - 0.002, y1, m1 + 0.02)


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
    """淋浴区：深色石材地面 + 固定玻璃隔断 + 顶喷。glass = [(x0, y0, x1, y1), ...] 玻璃线段。"""
    x0, y0, x1, y1 = rect
    B.box("Sanitary", "plinth", x0, y0, z, x1, y1, z + 0.008)
    for gx0, gy0, gx1, gy1 in glass:
        if gx0 == gx1:
            B.box("Glazing", "glass", gx0 - 0.005, gy0, z, gx0 + 0.005, gy1, z + 2.1)
        else:
            B.box("Glazing", "glass", gx0, gy0 - 0.005, z, gx1, gy0 + 0.005, z + 2.1)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    B.cyl("Sanitary", "metal", cx, cy, z + 2.20, z + 2.22, 0.13)
    B.cyl("Sanitary", "metal", cx, cy, z + 2.22, z + 2.55, 0.012, n=8)


def tub(B, rect, z):
    """嵌入式浴缸：石材围边 + 白色内胆。"""
    inner = (rect[0] + 0.10, rect[1] + 0.10, rect[2] - 0.10, rect[3] - 0.10)
    for c in cells_minus(rect, [inner]):
        B.box("Sanitary", "stone", c[0], c[1], z, c[2], c[3], z + 0.56)
    B.box("Sanitary", "ceramic", inner[0], inner[1], z, inner[2], inner[3], z + 0.10)
    B.box("Sanitary", "metal", rect[0] + 0.03, (rect[1] + rect[3]) / 2 - 0.015, z + 0.56,
          rect[0] + 0.06, (rect[1] + rect[3]) / 2 + 0.015, z + 0.78)
    B.box("Sanitary", "metal", rect[0] + 0.06, (rect[1] + rect[3]) / 2 - 0.012, z + 0.76,
          rect[0] + 0.22, (rect[1] + rect[3]) / 2 + 0.012, z + 0.78)


def _pendant(B, cx, cy, z_bottom, z_ceiling, r=0.11, h=0.28):
    B.cyl("Lights", "metal", cx, cy, z_bottom + h, z_ceiling, 0.006, n=6)
    B.cyl("Lights", "metal", cx, cy, z_bottom + h - 0.02, z_bottom + h + 0.04, r * 0.55, n=20)
    B.cyl("Lights", "glow", cx, cy, z_bottom, z_bottom + h - 0.02, r, n=20)


# ----------------------------------------------------------------------------
# 一层
# ----------------------------------------------------------------------------
def build_1f(B):
    z = vp.FLOOR_Z["1F"] + 0.02
    # 客厅：北墙木饰面 + 悬挑矮柜 + 通高吊灯组
    B.box("Builtins", "timber", 7.6, 17.66, z, 15.4, 17.69, 3.0)
    B.box("Builtins", "walnut", 9.4, 17.26, 0.30, 14.2, 17.66, 0.62)
    for px, py, pz in ((11.2, 12.7, 3.3), (11.75, 13.2, 2.9), (12.3, 12.75, 3.6), (11.6, 12.4, 3.9), (12.0, 13.5, 4.2)):
        _pendant(B, px, py, pz, ROOF_Z - 0.05)
    # 餐厅：条形吊灯
    B.box("Lights", "glow", 17.7, 12.22, 1.62, 19.7, 12.28, 1.66)
    B.box("Lights", "metal", 17.68, 12.20, 1.66, 19.72, 12.30, 1.70)
    for cx in (17.9, 19.5):
        B.cyl("Lights", "metal", cx, 12.25, 1.70, 3.0, 0.005, n=6)
    # 厨房：中岛（带水槽）、北墙地柜（带灶台）、东墙高柜
    cabinet_run(B, (16.6, 15.27, 20.2, 16.13), z, 0.86, "N")
    _fronts(B, (16.6, 15.27, 20.2, 16.13), z + 0.08, z + 0.86, "S", "walnut", handles=False)
    B.box("Builtins", "metal", 17.2, 15.5, z + 0.895, 17.9, 15.9, z + 0.905)
    B.box("Builtins", "metal", 17.53, 15.93, z + 0.90, 17.56, 15.96, z + 1.20)
    B.box("Builtins", "metal", 17.535, 15.76, z + 1.18, 17.555, 15.93, z + 1.20)
    cabinet_run(B, (15.6, 17.12, 21.0, 17.69), z, 0.86, "S")
    B.box("Builtins", "blackglass", 18.1, 17.2, z + 0.90, 19.0, 17.62, z + 0.906)
    wardrobe(B, (21.05, 14.7, 21.69, 17.69), z, 2.4, "W")
    # 客卫
    toilet(B, 0.30, 17.0, z, "E")
    vanity(B, (1.5, 17.2, 2.9, 17.69), z, "N")
    # 洗衣房：南墙一排台面 + 两台嵌入式机器 + 高柜
    cabinet_run(B, (1.75, 13.06, 2.85, 13.66), z, 0.86, "N", mat="lacquer")
    B.box("Builtins", "stone", 0.33, 13.04, z + 0.86, 1.75, 13.68, z + 0.90)
    for a in (0.36, 1.06):
        B.box("Builtins", "lacquer", a, 13.06, z, a + 0.66, 13.66, z + 0.86)
        B.box("Builtins", "blackglass", a + 0.13, 13.66, z + 0.28, a + 0.53, 13.668, z + 0.68)
    wardrobe(B, (2.87, 13.06, 3.44, 13.66), z, 2.4, "N", mat="lacquer")
    # 储藏：两面墙的搁架
    bookcase(B, (0.32, 10.08, 0.80, 12.92), z, 2.2, "E", mat="timber", bay=0.95, pitch=0.44)
    # 书房：北墙通高书架 + 南墙固定书桌
    bookcase(B, (0.35, 9.57, 5.40, 9.94), z, 2.9, "S")
    shelf(B, (0.8, 5.56, 3.2, 6.25), z + 0.71, t=0.04)
    B.box("Builtins", "walnut", 0.8, 5.56, z, 0.84, 6.25, z + 0.71)
    B.box("Builtins", "walnut", 2.6, 5.58, z + 0.15, 3.2, 6.22, z + 0.71)
    # 客卧：北墙衣柜 + 床头背板 + 两个悬挑床头板
    wardrobe(B, (0.35, 4.98, 2.9, 5.44), z, 2.6, "S")
    headboard(B, (3.2, 5.40, 5.75, 5.44), z)
    shelf(B, (3.22, 5.10, 3.55, 5.40), z + 0.45)
    shelf(B, (5.45, 5.10, 5.73, 5.40), z + 0.45)
    # 客卧卫
    shower(B, (0.31, 1.31, 1.5, 2.4), z, [(1.5, 1.31, 1.5, 2.4)])
    toilet(B, 2.75, 1.9, z, "W")
    vanity(B, (0.32, 2.45, 0.82, 3.12), z, "W")


# ----------------------------------------------------------------------------
# 二层
# ----------------------------------------------------------------------------
def build_2f(B):
    z = vp.FLOOR_Z["2F"] + 0.02
    # 次卧 A
    wardrobe(B, (2.35, 13.06, 3.44, 13.6), z, 2.6, "N")
    wardrobe(B, (0.32, 13.06, 1.2, 13.6), z, 2.6, "N")
    headboard(B, (0.6, 17.66, 2.9, 17.69), z)
    # 次卧 A 卫
    vanity(B, (0.9, 10.06, 2.2, 10.56), z, "S")
    toilet(B, 0.30, 12.0, z, "E")
    shower(B, (2.45, 10.06, 3.44, 11.9), z, [(2.45, 10.06, 2.45, 11.9)])
    # 主卧
    headboard(B, (4.4, 5.40, 6.65, 5.44), z)
    shelf(B, (4.35, 5.10, 4.58, 5.40), z + 0.45)
    shelf(B, (6.62, 5.10, 6.82, 5.40), z + 0.45)
    B.box("Builtins", "walnut", 0.5, 5.0, z + 0.25, 3.0, 5.44, z + 0.70)
    # 衣帽间
    open_wardrobe(B, (0.35, 9.38, 2.9, 9.94), z, 2.6, "S")
    open_wardrobe(B, (0.35, 5.56, 2.9, 6.12), z, 2.6, "N")
    # 主卫
    shower(B, (4.76, 5.56, 6.69, 6.75), z, [(5.5, 6.75, 6.69, 6.75)])
    vanity(B, (6.15, 7.0, 6.69, 8.6), z, "E")
    toilet(B, 4.75, 8.72, z, "E")
    tub(B, (4.9, 9.1, 6.65, 9.9), z)
    # 次卧 B
    headboard(B, (15.56, 10.9, 15.60, 13.1), z)
    wardrobe(B, (18.1, 13.95, 20.15, 14.44), z, 2.6, "S")
    # 茶室：抬高的榻榻米地台
    B.box("Builtins", "walnut", 16.4, 16.0, z, 19.44, 17.69, z + 0.21)
    B.box("Builtins", "tatami", 16.45, 16.05, z + 0.21, 19.44, 17.69, z + 0.25)
    # 次卧 B 卫
    vanity(B, (19.56, 15.5, 20.06, 16.9), z, "W")
    toilet(B, 21.70, 15.5, z, "W")
    shower(B, (20.4, 16.7, 21.69, 17.69), z, [(20.4, 16.7, 20.4, 17.69)])


# ----------------------------------------------------------------------------
# 地下一层
# ----------------------------------------------------------------------------
def build_b1(B):
    z = vp.FLOOR_Z["B1"] + 0.02
    zc = CEILING["B1"]
    # 车库：车位线、挡轮杆、工作台、条形灯
    for lx in (13.6, 16.3, 19.0, 21.6):
        B.box("Builtins", "lacquer", lx, 10.6, z, lx + 0.1, 15.9, z + 0.003)
    for lx in (13.7, 16.4, 19.1):
        B.box("Builtins", "concrete", lx + 0.45, 10.9, z, lx + 2.15, 11.05, z + 0.10)
    cabinet_run(B, (9.9, 10.32, 13.2, 10.92), z, 0.86, "N", mat="lacquer", top="walnut")
    B.box("Builtins", "timber", 9.9, 10.31, z + 1.1, 13.2, 10.33, z + 2.2)
    for lx in (12.2, 14.95, 17.65, 20.35):
        B.box("Lights", "metal", lx - 0.06, 11.0, zc - 0.05, lx + 0.06, 17.0, zc)
        B.box("Lights", "striplight", lx - 0.04, 11.02, zc - 0.058, lx + 0.04, 16.98, zc - 0.05)
    # 健身房：北墙通长镜面
    B.box("Sanitary", "mirror", 0.5, 17.68, z + 0.1, 5.2, 17.69, z + 2.3)
    # 设备间：两个储水罐 + 配电箱
    for cy in (11.0, 12.1):
        B.cyl("Builtins", "lacquer", 0.95, cy, z, z + 1.7, 0.38)
        B.cyl("Builtins", "metal", 0.95, cy, z + 1.7, z + 2.0, 0.03, n=8)
    B.box("Builtins", "metal", 1.8, 14.38, z + 1.0, 2.6, 14.44, z + 1.9)
    # 影音室：东墙屏幕、向西抬高的两级地台、南北墙吸音木格栅、台阶灯带
    B.box("Builtins", "blackglass", 6.66, 4.3, z + 0.45, 6.69, 8.7, z + 2.65)
    B.box("Builtins", "screen", 6.64, 4.4, z + 0.55, 6.66, 8.6, z + 2.55)
    B.box("Builtins", "carpet", 1.9, 3.31, z, 3.5, 9.94, z + 0.15)
    B.box("Builtins", "carpet", 0.31, 3.31, z, 1.9, 9.94, z + 0.30)
    B.box("Lights", "glow", 3.5, 3.4, z + 0.12, 3.508, 9.85, z + 0.14)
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
    build_downlights(B)
    build_1f(B)
    build_2f(B)
    build_b1(B)

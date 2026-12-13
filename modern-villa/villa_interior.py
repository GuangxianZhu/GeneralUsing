"""室内部分：隔墙、楼梯、客厅和餐厨家具、灯具。由 build_villa.py 调用。"""
import math
import random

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
            put("Doors", "timber", d0 + 0.01, d1 - 0.01, z0 + 0.02, z0 + DOOR_H - 0.01, t=0.02)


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
# 家具小件
# ----------------------------------------------------------------------------
def _legs(B, x0, y0, x1, y1, z0, z1, t=0.04, inset=0.05, mat="metal"):
    for lx in (x0 + inset, x1 - inset - t):
        for ly in (y0 + inset, y1 - inset - t):
            B.box("Furniture", mat, lx, ly, z0, lx + t, ly + t, z1)


def _sofa(B, x0, y0, x1, y1, facing="S", mat="fabric", arm=0.18, arm_h=0.64):
    """沙发。facing 是人坐下后面朝的方向（S/N/E/W）。x0..x1, y0..y1 是占地范围。"""
    def T(u0, v0, w0, u1, v1, w1, group="Soft", m=mat):
        # u 沿沙发长度 0..L，v 从前沿 0 到靠背 D
        if facing == "S":
            B.box(group, m, x0 + u0, y0 + v0, w0, x0 + u1, y0 + v1, w1)
        elif facing == "N":
            B.box(group, m, x0 + u0, y1 - v1, w0, x0 + u1, y1 - v0, w1)
        elif facing == "W":
            B.box(group, m, x0 + v0, y0 + u0, w0, x0 + v1, y0 + u1, w1)
        else:
            B.box(group, m, x1 - v1, y0 + u0, w0, x1 - v0, y0 + u1, w1)

    L = (x1 - x0) if facing in "SN" else (y1 - y0)
    D = (y1 - y0) if facing in "SN" else (x1 - x0)
    T(0, 0, 0.14, L, D, 0.40)                                   # 底座
    T(0, 0.02, 0.14, arm, D, arm_h)                              # 扶手
    T(L - arm, 0.02, 0.14, L, D, arm_h)
    T(arm, D - 0.22, 0.40, L - arm, D, 0.84)                    # 靠背
    seats = max(1, round((L - 2 * arm) / 0.75))
    w = (L - 2 * arm) / seats
    for i in range(seats):
        T(arm + i * w + 0.01, 0.0, 0.40, arm + (i + 1) * w - 0.01, D - 0.22, 0.56)             # 坐垫
        T(arm + i * w + 0.03, D - 0.38, 0.56, arm + (i + 1) * w - 0.03, D - 0.22, 0.92)        # 靠垫
    for u in (0.06, L - 0.10):
        for v in (0.06, D - 0.10):
            T(u, v, 0.0, u + 0.04, v + 0.04, 0.14, group="Furniture", m="metal")


def _chair(B, cx, cy, facing="S", mat="fabric"):
    """餐椅，占地约 0.46 × 0.50。"""
    w, d = 0.46, 0.48
    x0, y0 = cx - w / 2, cy - d / 2
    if facing in "EW":
        x0, y0 = cx - d / 2, cy - w / 2
    sx, sy = (w, d) if facing in "SN" else (d, w)
    B.box("Soft", mat, x0, y0, 0.42, x0 + sx, y0 + sy, 0.48)
    bt = 0.05
    if facing == "S":
        B.box("Soft", mat, x0, y0 + sy - bt, 0.48, x0 + sx, y0 + sy, 0.86)
    elif facing == "N":
        B.box("Soft", mat, x0, y0, 0.48, x0 + sx, y0 + bt, 0.86)
    elif facing == "W":
        B.box("Soft", mat, x0 + sx - bt, y0, 0.48, x0 + sx, y0 + sy, 0.86)
    else:
        B.box("Soft", mat, x0, y0, 0.48, x0 + bt, y0 + sy, 0.86)
    _legs(B, x0, y0, x0 + sx, y0 + sy, 0.0, 0.42, t=0.025, inset=0.02)


def _plant(B, cx, cy, z0, height=1.9, seed=1):
    """盆栽：陶盆 + 细枝干 + 一圈大叶片（近似琴叶榕）。"""
    rnd = random.Random(seed)
    B.cyl("Furniture", "pot", cx, cy, z0, z0 + 0.45, 0.24)
    B.cyl("Furniture", "soil", cx, cy, z0 + 0.45, z0 + 0.46, 0.21)
    B.cyl("Plants", "bark", cx, cy, z0 + 0.45, z0 + height * 0.8, 0.02, n=8)
    for i in range(46):
        t = rnd.uniform(0.35, 1.0)
        zc = z0 + height * t
        ang = rnd.uniform(0, 2 * math.pi)
        tilt = rnd.uniform(-0.5, 0.5)
        ln = rnd.uniform(0.28, 0.42)
        wd = ln * 0.55
        r0 = 0.03
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy, dx
        pts = []
        for u, v in ((0, 0), (0.3, 0.5), (0.75, 0.42), (1, 0), (0.75, -0.42), (0.3, -0.5)):
            r = r0 + u * ln
            pts.append((cx + dx * r + px * v * wd, cy + dy * r + py * v * wd, zc + tilt * u * ln - 0.08 * u * u))
        B.poly("Plants", "leaf", pts)


def _pendant(B, cx, cy, z_bottom, z_ceiling, r=0.11, h=0.28):
    B.cyl("Lights", "metal", cx, cy, z_bottom + h, z_ceiling, 0.006, n=6)
    B.cyl("Lights", "metal", cx, cy, z_bottom + h - 0.02, z_bottom + h + 0.04, r * 0.55, n=20)
    B.cyl("Lights", "glow", cx, cy, z_bottom, z_bottom + h - 0.02, r, n=20)


# ----------------------------------------------------------------------------
# 客厅、餐厅、厨房
# ----------------------------------------------------------------------------
def build_living(B):
    f = 0.02    # 木地板面
    # 北墙木饰面 + 悬挑矮柜
    B.box("Furniture", "timber", 7.6, 17.66, f, 15.4, 17.69, 3.0)
    B.box("Furniture", "walnut", 9.4, 17.26, 0.30, 14.2, 17.66, 0.62)
    # 地毯
    B.box("Soft", "rug", 9.2, 11.5, f, 14.5, 15.9, f + 0.018)
    # 三人位沙发：背靠北，面朝泳池
    _sofa(B, 10.3, 14.55, 13.3, 15.55, facing="S")
    # 东侧两把单椅，面朝西
    _sofa(B, 13.55, 11.95, 14.40, 12.80, facing="W", mat="leather", arm=0.09, arm_h=0.56)
    _sofa(B, 13.55, 13.15, 14.40, 14.00, facing="W", mat="leather", arm=0.09, arm_h=0.56)
    # 茶几：胡桃木面 + 金属腿
    B.box("Furniture", "walnut", 10.9, 12.55, 0.32, 12.6, 13.45, 0.37)
    _legs(B, 10.9, 12.55, 12.6, 13.45, f, 0.32, t=0.03, inset=0.06)
    B.box("Furniture", "stone", 11.1, 12.75, 0.37, 11.55, 13.05, 0.40)        # 托盘
    B.cyl("Furniture", "pot", 12.2, 13.1, 0.37, 0.55, 0.06)                   # 花瓶
    # 西侧边几 + 落地灯
    B.cyl("Furniture", "walnut", 9.85, 15.0, 0.50, 0.53, 0.22)
    B.cyl("Furniture", "metal", 9.85, 15.0, f, 0.50, 0.02, n=8)
    B.cyl("Furniture", "metal", 9.85, 15.0, f, f + 0.02, 0.16)
    B.cyl("Lights", "metal", 13.75, 15.2, f, f + 0.02, 0.17)
    B.cyl("Lights", "metal", 13.75, 15.2, f, 1.45, 0.012, n=8)
    B.cyl("Lights", "glow", 13.75, 15.2, 1.45, 1.78, 0.17)
    # 通高空间的吊灯组
    for i, (px, py, pz) in enumerate(((11.2, 12.7, 3.3), (11.75, 13.2, 2.9), (12.3, 12.75, 3.6),
                                      (11.6, 12.4, 3.9), (12.0, 13.5, 4.2))):
        _pendant(B, px, py, pz, ROOF_Z - 0.05)
    # 植物
    _plant(B, 8.4, 10.9, f, height=2.2, seed=3)
    _plant(B, 14.8, 17.0, f, height=1.7, seed=7)


def build_dining_kitchen(B):
    f = 0.02
    # 餐桌 + 6 把椅子
    B.box("Furniture", "walnut", 17.3, 11.75, 0.71, 20.1, 12.75, 0.75)
    _legs(B, 17.3, 11.75, 20.1, 12.75, f, 0.71, t=0.05, inset=0.12)
    for cx in (17.85, 18.7, 19.55):
        _chair(B, cx, 11.45, facing="N")
        _chair(B, cx, 13.05, facing="S")
    # 餐桌上方条形吊灯
    B.box("Lights", "glow", 17.7, 12.22, 1.62, 19.7, 12.28, 1.66)
    B.box("Lights", "metal", 17.68, 12.20, 1.66, 19.72, 12.30, 1.70)
    for cx in (17.9, 19.5):
        B.cyl("Lights", "metal", cx, 12.25, 1.70, 3.0, 0.005, n=6)
    # 中岛
    B.box("Furniture", "walnut", 16.6, 15.25, f, 20.2, 16.15, 0.88)
    B.box("Furniture", "stone", 16.55, 15.20, 0.88, 20.25, 16.20, 0.92)
    # 北墙一排地柜 + 台面，东墙高柜
    B.box("Furniture", "walnut", 15.6, 17.12, f, 21.0, 17.69, 0.88)
    B.box("Furniture", "stone", 15.6, 17.10, 0.88, 21.0, 17.69, 0.92)
    B.box("Furniture", "walnut", 21.05, 14.7, f, 21.69, 17.69, 2.4)
    # 吧凳
    for cx in (17.4, 18.4, 19.4):
        B.cyl("Soft", "leather", cx, 14.85, 0.66, 0.72, 0.18)
        B.cyl("Furniture", "metal", cx, 14.85, f, 0.66, 0.02, n=8)
        B.cyl("Furniture", "metal", cx, 14.85, f, f + 0.02, 0.17)


def build_all(B):
    build_partitions(B)
    build_stairs(B)
    build_living(B)
    build_dining_kitchen(B)

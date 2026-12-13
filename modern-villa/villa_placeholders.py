"""软装占位：按 villa_plan.SOFT_ANCHORS 的位置摆简单体块，只用来看比例和构图。

正式软装由别的流程替换。build_villa.py 加 --placeholders 才会生成。
"""

import villa_plan as vp


def _box_facing(B, a, facing, u0, v0, w0, u1, v1, w1, group, mat):
    """u 沿宽度方向，v 从前沿（人面朝的一侧）往后。a = (x0, y0, x1, y1)。"""
    x0, y0, x1, y1 = a
    if facing == "S":
        B.box(group, mat, x0 + u0, y0 + v0, w0, x0 + u1, y0 + v1, w1)
    elif facing == "N":
        B.box(group, mat, x0 + u0, y1 - v1, w0, x0 + u1, y1 - v0, w1)
    elif facing == "W":
        B.box(group, mat, x0 + v0, y0 + u0, w0, x0 + v1, y0 + u1, w1)
    else:
        B.box(group, mat, x1 - v1, y0 + u0, w0, x1 - v0, y0 + u1, w1)


def _dims(a, facing):
    L = (a[2] - a[0]) if facing in "SN" else (a[3] - a[1])
    D = (a[3] - a[1]) if facing in "SN" else (a[2] - a[0])
    return L, D


def _sofa(B, a, z, facing, mat="fabric", arm=0.18, arm_h=0.64):
    L, D = _dims(a, facing)

    def T(u0, v0, w0, u1, v1, w1, group="Soft", m=mat):
        _box_facing(B, a, facing, u0, v0, z + w0, u1, v1, z + w1, group, m)

    T(0, 0, 0.14, L, D, 0.40)
    T(0, 0.02, 0.14, arm, D, arm_h)
    T(L - arm, 0.02, 0.14, L, D, arm_h)
    T(arm, D - 0.22, 0.40, L - arm, D, 0.84)
    seats = max(1, round((L - 2 * arm) / 0.75))
    w = (L - 2 * arm) / seats
    for i in range(seats):
        T(arm + i * w + 0.01, 0.0, 0.40, arm + (i + 1) * w - 0.01, D - 0.22, 0.56)
        T(arm + i * w + 0.03, D - 0.38, 0.56, arm + (i + 1) * w - 0.03, D - 0.22, 0.92)


def _bed(B, a, z, facing):
    L, D = _dims(a, facing)

    def T(u0, v0, w0, u1, v1, w1, group="Soft", m="fabric"):
        _box_facing(B, a, facing, u0, v0, z + w0, u1, v1, z + w1, group, m)

    T(0, 0, 0.05, L, D, 0.30, group="Placeholders", m="walnut")
    T(0.03, 0.03, 0.30, L - 0.03, D - 0.03, 0.52, m="linen")
    for u in (0.12, L / 2 + 0.06):
        T(u, D - 0.52, 0.52, u + L / 2 - 0.18, D - 0.10, 0.66, m="linen")


def _table(B, a, z, h, mat="walnut", leg=0.04):
    x0, y0, x1, y1 = a
    B.box("Placeholders", mat, x0, y0, z + h - 0.04, x1, y1, z + h)
    for lx in (x0 + 0.06, x1 - 0.06 - leg):
        for ly in (y0 + 0.06, y1 - 0.06 - leg):
            B.box("Placeholders", "metal", lx, ly, z, lx + leg, ly + leg, z + h - 0.04)


def _chair(B, a, z, facing):
    L, D = _dims(a, facing)
    _box_facing(B, a, facing, 0, 0, z + 0.42, L, D, z + 0.48, "Soft", "fabric")
    _box_facing(B, a, facing, 0, D - 0.05, z + 0.48, L, D, z + 0.86, "Soft", "fabric")
    _table(B, (a[0] + 0.02, a[1] + 0.02, a[2] - 0.02, a[3] - 0.02), z, 0.42, mat="metal", leg=0.025)


def build_all(B):
    for i, (aid, level, kind, x0, y0, x1, y1, facing, room) in enumerate(vp.SOFT_ANCHORS):
        if aid.startswith("L-"):
            continue  # 客厅已由 villa_soft 接管
        a = (x0, y0, x1, y1)
        z = vp.FLOOR_Z[level] + 0.02
        if room == "木平台":
            z = 0.0
        if level == "B1" and room == "影音室":
            z += 0.30 if x1 <= 1.9 else 0.15 if x1 <= 3.5 else 0.0
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if kind in ("cinema_sofa", "outdoor_sofa"):
            _sofa(B, a, z, facing)
        elif kind == "armchair":
            _sofa(B, a, z, facing, mat="leather", arm=0.09, arm_h=0.56)
        elif kind == "bed":
            _bed(B, a, z, facing)
        elif kind == "rug":
            B.box("Soft", "rug", x0, y0, z, x1, y1, z + 0.018)
        elif kind == "dining_table":
            _table(B, a, z, 0.75, leg=0.05)
        elif kind == "tea_table":
            _table(B, a, z + 0.25, 0.30, leg=0.04)
        elif kind in ("dining_chair", "desk_chair"):
            _chair(B, a, z, facing)
        elif kind == "bar_stool":
            B.cyl("Soft", "leather", cx, cy, z + 0.64, z + 0.70, 0.18)
            B.cyl("Placeholders", "metal", cx, cy, z, z + 0.64, 0.02, n=8)
        elif kind == "floor_cushion":
            B.box("Soft", "fabric", x0, y0, z + 0.25, x1, y1, z + 0.31)
        # 其余类型（车、健身器材、躺椅等）不做占位，只在定位表里留位置

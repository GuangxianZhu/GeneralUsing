"""一键生成暖现代别墅（阶段二：建筑外壳 + 庭院）。

用法（两种都行）：
    blender -b -P build_villa.py -- --render --samples 256 --res 1920x1080
    python build_villa.py --render          # 需要 pip install bpy

输出在 out/：villa.blend 和各机位的预览图。
"""
import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "plan"))
import villa_plan as vp  # noqa: E402

WALL_T = 0.30      # 外墙厚
SLAB_T = 0.30      # 楼板厚
EPS = 0.02         # 楼板从外墙面内缩，避免共面闪烁
ROOF_Z = vp.FLOOR_Z["2F"] + vp.FLOOR_HEIGHT["2F"]   # 6.5
VOID = next(r for r in vp.ROOMS["2F"] if r[0] in vp.VOIDS)[1:]


# ----------------------------------------------------------------------------
# 网格收集器：所有方盒按 (分组, 材质) 攒起来，最后每组生成一个物体
# ----------------------------------------------------------------------------
class Builder:
    def __init__(self):
        self.parts = {}

    def _part(self, group, mat):
        return self.parts.setdefault((group, mat), ([], []))

    def box(self, group, mat, x0, y0, z0, x1, y1, z1):
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        z0, z1 = sorted((z0, z1))
        if x1 - x0 < 1e-5 or y1 - y0 < 1e-5 or z1 - z0 < 1e-5:
            return
        verts, faces = self._part(group, mat)
        n = len(verts)
        verts += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                  (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        faces += [(n, n + 3, n + 2, n + 1), (n + 4, n + 5, n + 6, n + 7),
                  (n, n + 1, n + 5, n + 4), (n + 1, n + 2, n + 6, n + 5),
                  (n + 2, n + 3, n + 7, n + 6), (n + 3, n, n + 4, n + 7)]

    def quad(self, group, mat, pts):
        verts, faces = self._part(group, mat)
        n = len(verts)
        verts += list(pts)
        faces.append((n, n + 1, n + 2, n + 3))

    def commit(self, materials):
        for (group, mat), (verts, faces) in self.parts.items():
            mesh = bpy.data.meshes.new(f"{group}_{mat}")
            mesh.from_pydata(verts, [], faces)
            mesh.materials.append(materials[mat])
            mesh.update()
            obj = bpy.data.objects.new(f"{group}_{mat}", mesh)
            coll = bpy.data.collections.get(group)
            if coll is None:
                coll = bpy.data.collections.new(group)
                bpy.context.scene.collection.children.link(coll)
            coll.objects.link(obj)


# ----------------------------------------------------------------------------
# 材质（全程序化，不依赖外部贴图）
# ----------------------------------------------------------------------------
def _new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    return m, nt, bsdf, out


def _noise_color(nt, bsdf, c1, c2, scale, stretch=(1, 1, 1), bump=0.0, bump_scale=None, detail=6.0):
    """两色噪波混合 + 可选凹凸。坐标用物体坐标（物体都在原点，等于世界坐标）。"""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (*c1, 1)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    if bump:
        nz2 = nt.nodes.new("ShaderNodeTexNoise")
        nz2.inputs["Scale"].default_value = bump_scale or scale * 8
        nz2.inputs["Detail"].default_value = 8.0
        nt.links.new(mp.outputs["Vector"], nz2.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.02
        nt.links.new(nz2.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])


def _see_through_shadow(nt, bsdf, out):
    """让阳光能穿过玻璃和水面：阴影光线直接当透明处理。"""
    lp = nt.nodes.new("ShaderNodeLightPath")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.92, 0.96, 0.95, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])


def make_materials():
    M = {}

    m, nt, b, o = _new_mat("清水混凝土")
    _noise_color(nt, b, (0.27, 0.27, 0.26), (0.40, 0.39, 0.37), 1.2, bump=0.25, bump_scale=60)
    b.inputs["Roughness"].default_value = 0.75
    M["concrete"] = m

    m, nt, b, o = _new_mat("木饰面")
    _noise_color(nt, b, (0.30, 0.16, 0.07), (0.50, 0.29, 0.14), 3.0, stretch=(14, 14, 0.6),
                 bump=0.3, bump_scale=6)
    b.inputs["Roughness"].default_value = 0.5
    M["timber"] = m

    m, nt, b, o = _new_mat("木平台")
    _noise_color(nt, b, (0.33, 0.20, 0.11), (0.52, 0.34, 0.19), 3.0, stretch=(0.5, 9, 9),
                 bump=0.4, bump_scale=5)
    b.inputs["Roughness"].default_value = 0.6
    M["deck"] = m

    m, nt, b, o = _new_mat("木地板")
    _noise_color(nt, b, (0.45, 0.30, 0.17), (0.62, 0.44, 0.27), 2.5, stretch=(0.4, 8, 8))
    b.inputs["Roughness"].default_value = 0.35
    M["floor"] = m

    m, nt, b, o = _new_mat("深色金属")
    b.inputs["Base Color"].default_value = (0.03, 0.03, 0.035, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.4
    M["metal"] = m

    m, nt, b, o = _new_mat("玻璃")
    b.inputs["Base Color"].default_value = (0.95, 0.98, 0.97, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.0
    b.inputs["IOR"].default_value = 1.45
    _see_through_shadow(nt, b, o)
    M["glass"] = m

    m, nt, b, o = _new_mat("池水")
    b.inputs["Base Color"].default_value = (0.90, 0.98, 0.99, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.02
    b.inputs["IOR"].default_value = 1.33
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.5
    nz.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.12
    bp.inputs["Distance"].default_value = 0.05
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    _see_through_shadow(nt, b, o)
    M["water"] = m

    m, nt, b, o = _new_mat("泳池砖")
    _noise_color(nt, b, (0.35, 0.72, 0.80), (0.45, 0.82, 0.88), 12.0)
    b.inputs["Roughness"].default_value = 0.3
    M["pool_tile"] = m

    m, nt, b, o = _new_mat("草坪")
    _noise_color(nt, b, (0.035, 0.09, 0.02), (0.08, 0.16, 0.04), 0.8, bump=0.6, bump_scale=300, detail=10)
    b.inputs["Roughness"].default_value = 0.9
    M["lawn"] = m

    m, nt, b, o = _new_mat("石材铺地")
    _noise_color(nt, b, (0.50, 0.48, 0.44), (0.62, 0.60, 0.56), 4.0, bump=0.15, bump_scale=40)
    b.inputs["Roughness"].default_value = 0.6
    M["stone"] = m

    m, nt, b, o = _new_mat("沥青")
    _noise_color(nt, b, (0.035, 0.035, 0.035), (0.07, 0.07, 0.07), 30.0, bump=0.5, bump_scale=200)
    b.inputs["Roughness"].default_value = 0.85
    M["asphalt"] = m

    m, nt, b, o = _new_mat("白色涂料")
    b.inputs["Base Color"].default_value = (0.85, 0.84, 0.81, 1)
    b.inputs["Roughness"].default_value = 0.8
    M["plaster"] = m
    return M


# ----------------------------------------------------------------------------
# 几何工具
# ----------------------------------------------------------------------------
def cells_minus(rect, holes):
    """矩形减去若干矩形，返回剩余的小矩形列表。"""
    x0, y0, x1, y1 = rect
    xs = sorted({x0, x1, *[min(max(v, x0), x1) for h in holes for v in (h[0], h[2])]})
    ys = sorted({y0, y1, *[min(max(v, y0), y1) for h in holes for v in (h[1], h[3])]})
    out = []
    for i in range(len(xs) - 1):
        col = []
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            inside = any(h[0] < cx < h[2] and h[1] < cy < h[3] for h in holes)
            if not inside:
                if col and abs(col[-1][3] - ys[j]) < 1e-9:      # 竖向合并
                    col[-1] = (xs[i], col[-1][1], xs[i + 1], ys[j + 1])
                else:
                    col.append((xs[i], ys[j], xs[i + 1], ys[j + 1]))
        out += col
    return out


def outline_edges(level):
    pts = vp.OUTLINES[level]
    return [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]


def inset_rect(rect, level):
    """矩形的边如果落在外轮廓上，就内缩 EPS。"""
    x0, y0, x1, y1 = rect
    r = [x0, y0, x1, y1]
    for (ax, ay), (bx, by) in outline_edges(level):
        if ax == bx:   # 竖边
            lo, hi = sorted((ay, by))
            if y0 >= lo - 1e-9 and y1 <= hi + 1e-9:
                if abs(x0 - ax) < 1e-9:
                    r[0] = x0 + EPS
                if abs(x1 - ax) < 1e-9:
                    r[2] = x1 - EPS
        else:          # 横边
            lo, hi = sorted((ax, bx))
            if x0 >= lo - 1e-9 and x1 <= hi + 1e-9:
                if abs(y0 - ay) < 1e-9:
                    r[1] = y0 + EPS
                if abs(y1 - ay) < 1e-9:
                    r[3] = y1 - EPS
    return r


# ----------------------------------------------------------------------------
# 外墙 + 门窗
# ----------------------------------------------------------------------------
def level_openings(level):
    """本层全部洞口：(x0, y0, x1, y1, z0, z1, 类型)，z 为绝对高度。"""
    z = vp.FLOOR_Z[level]
    h = vp.FLOOR_HEIGHT[level]
    ops = []
    for g in vp.GLAZING:
        if g[0] != level:
            continue
        head = z + h - SLAB_T
        on_void = g[2] == g[4] == VOID[1] and g[1] >= VOID[0] and g[3] <= VOID[2]
        if level == "1F" and on_void:
            head = z + h                      # 客厅通高，一层玻璃直接顶到二层玻璃
        ops.append((g[1], g[2], g[3], g[4], z, head, "glazing"))
    for w in vp.WINDOWS:
        if w[0] == level:
            ops.append((w[1], w[2], w[3], w[4], z + w[5], z + w[6], "window"))
    if level == "1F":
        d = next(d for d in vp.DOORS if d[0] == "1F")
        ops.append((d[1] - 0.7, d[2], d[1] + 0.7, d[2], z, z + 2.6, "door"))
    if level == "B1":
        gx0, gy, gx1, _, gh = vp.GARAGE_DOOR
        ops.append((gx0, gy, gx1, gy, z, z + gh, "garage"))
    return ops


def wall_material(level, cx, cy):
    if level == "2F" and cy < 10:
        return "timber"                       # 西翼二层整体包木饰面
    return "concrete"


def build_walls(B, level):
    z0 = vp.FLOOR_Z[level]
    z1 = z0 + vp.FLOOR_HEIGHT[level]
    if level == "B1":
        z1 = -SLAB_T
    ops = level_openings(level)
    edges = outline_edges(level)
    for i, ((ax, ay), (bx, by)) in enumerate(edges):
        horiz = ay == by
        dx, dy = (bx - ax), (by - ay)
        ln = math.hypot(dx, dy)
        nx, ny = -dy / ln, dx / ln                    # 向内法线（轮廓逆时针）
        c = ay if horiz else ax                       # 墙所在的固定坐标
        # 凸角处两面墙会叠在一起，共面的重复面渲染出来是黑条：
        # 让"离开"凸角的那面墙晚 WALL_T 起步
        (px, py), _ = edges[i - 1]
        convex = (ax - px) * dy - (ay - py) * dx > 0
        s0 = (ax if horiz else ay) + (WALL_T * (dx + dy) / ln if convex else 0.0)
        lo, hi = sorted((s0, bx if horiz else by))

        def put(group, mat, a0, a1, zz0, zz1, d0, d1):
            """沿墙 a0..a1，墙厚方向从外墙面往里 d0..d1。"""
            if horiz:
                B.box(group, mat, a0, c + ny * d0, zz0, a1, c + ny * d1, zz1)
            else:
                B.box(group, mat, c + nx * d0, a0, zz0, c + nx * d1, a1, zz1)

        mine = []
        for o in ops:
            if horiz and o[1] == o[3] == c and o[0] >= lo - 1e-9 and o[2] <= hi + 1e-9 and o[0] != o[2]:
                mine.append((o[0], o[2], o[4], o[5], o[6]))
            if not horiz and o[0] == o[2] == c and o[1] >= lo - 1e-9 and o[3] <= hi + 1e-9 and o[1] != o[3]:
                mine.append((o[1], o[3], o[4], o[5], o[6]))
        mine.sort()

        cuts = sorted({lo, hi, *[v for m in mine for v in m[:2]], *([10.0] if lo < 10.0 < hi else [])})
        for a0, a1 in zip(cuts, cuts[1:]):
            mid = (a0 + a1) / 2
            cx, cy = (mid, c) if horiz else (c, mid)
            mat = wall_material(level, cx, cy)
            op = next((m for m in mine if m[0] <= mid <= m[1]), None)
            if op is None:
                put("Walls", mat, a0, a1, z0, z1, 0, WALL_T)
                continue
            _, _, oz0, oz1, kind = op
            put("Walls", mat, a0, a1, z0, oz0, 0, WALL_T)        # 窗台下
            put("Walls", mat, a0, a1, oz1, z1, 0, WALL_T)        # 窗顶上
            if kind in ("glazing", "window"):
                put("Glazing", "glass", a0, a1, oz0, oz1, 0.14, 0.16)
                fw = 0.06
                put("Glazing", "metal", a0, a1, oz0, oz0 + fw, 0.10, 0.20)
                put("Glazing", "metal", a0, a1, oz1 - fw, oz1, 0.10, 0.20)
                n = max(1, math.ceil((a1 - a0) / 2.0))
                for i in range(n + 1):
                    p = a0 + (a1 - a0) * i / n
                    p0 = min(max(p - fw / 2, a0), a1 - fw)
                    put("Glazing", "metal", p0, p0 + fw, oz0, oz1, 0.10, 0.20)
            elif kind == "door":
                put("Doors", "timber", a0, a1, oz0, oz1, 0.10, 0.16)
                put("Doors", "metal", a1 - 0.12, a1 - 0.08, oz0 + 0.9, oz0 + 1.3, 0.04, 0.10)   # 拉手
            elif kind == "garage":
                put("Doors", "metal", a0, a1, oz0, oz1, 0.10, 0.16)


# ----------------------------------------------------------------------------
# 楼板、屋顶
# ----------------------------------------------------------------------------
BAR = (0, 10, 22, 18)
WING = (0, 1, 7, 10)


def build_slabs(B):
    # 地下室底板
    for r in ((0, 10, 22, 18), (0, 3, 7, 10)):
        B.box("Slabs", "concrete", r[0], r[1], -3.6, r[2], r[3], -3.3)
    # 一层楼板 + 木地板
    for r in (BAR, WING):
        x0, y0, x1, y1 = inset_rect(r, "1F")
        if r is WING:
            y1 = 10.0
        B.box("Slabs", "concrete", x0, y0, -SLAB_T, x1, y1, 0)
        if r is BAR:
            B.box("Floors", "floor", x0 + WALL_T, 10.0, 0, x1 - WALL_T, y1 - WALL_T, 0.02)
        else:
            B.box("Floors", "floor", x0 + WALL_T, y0 + WALL_T, 0, x1 - 0.1, 10.0, 0.02)
    # 二层楼板（客厅上空留洞）
    z = vp.FLOOR_Z["2F"]
    for r in ((0, 10, 7.5, 18), (15.5, 10, 22, 18), (7.5, 16.5, 15.5, 18), WING):
        x0, y0, x1, y1 = inset_rect(r, "2F")
        B.box("Slabs", "concrete", x0, y0, z - SLAB_T, x1, y1, z)
        B.box("Floors", "floor", x0 + 0.01, y0 + 0.01, z, x1 - 0.01, y1 - 0.01, z + 0.02)
    # 连廊和楼梯厅朝客厅上空的玻璃栏板
    B.box("Glazing", "glass", 7.5, 16.48, z, 15.5, 16.5, z + 1.1)
    B.box("Glazing", "glass", 7.48, 10.3, z, 7.5, 16.5, z + 1.1)
    # 屋顶：混凝土板 + 木吊顶一直延伸到挑檐底
    for r in ((-0.6, 8.2, 22.8, 18.6), (-0.6, -0.5, 8.6, 8.2)):
        B.box("Roof", "concrete", r[0], r[1], ROOF_Z, r[2], r[3], ROOF_Z + 0.35)
        B.box("Roof", "timber", r[0], r[1], ROOF_Z - 0.05, r[2], r[3], ROOF_Z)
    # 屋顶深色金属收边（只做一圈檐口，不盖住屋面）
    f0, f1 = ROOF_Z - 0.07, ROOF_Z + 0.40
    for r in ((-0.63, 18.6, 22.83, 18.63), (22.8, 8.17, 22.83, 18.6), (8.6, 8.17, 22.8, 8.2),
              (8.6, -0.53, 8.63, 8.17), (-0.63, -0.53, 8.6, -0.5), (-0.63, -0.5, -0.6, 18.6)):
        B.box("Roof", "metal", r[0], r[1], f0, r[2], r[3], f1)
    # 一层餐厅和西翼上方的出挑雨篷板（二层楼板外伸）
    B.box("Slabs", "concrete", 15.5, 8.6, z - 0.2, 22.3, 9.99, z)
    # 入户雨篷
    B.box("Roof", "metal", 3.3, 18.0, 2.75, 7.7, 19.8, 2.87)


def build_screens(B):
    """二层连廊北立面的竖向木格栅 + 入户门周围木饰面。"""
    z0, z1 = vp.FLOOR_Z["2F"], ROOF_Z
    x = 7.5
    while x < 15.5 - 0.05:
        B.box("Screens", "timber", x, 18.06, z0, x + 0.05, 18.20, z1)
        x += 0.16
    for zz in (z0 + 0.05, (z0 + z1) / 2, z1 - 0.1):
        B.box("Screens", "metal", 7.5, 18.0, zz, 15.5, 18.06, zz + 0.04)
    # 入户门两侧木饰面
    d = next(d for d in vp.DOORS if d[0] == "1F")
    B.box("Screens", "timber", 3.5, 18.0, 0, d[1] - 0.7, 18.03, 2.75)
    B.box("Screens", "timber", d[1] + 0.7, 18.0, 0, 7.5, 18.03, 2.75)
    B.box("Screens", "timber", d[1] - 0.7, 18.0, 2.6, d[1] + 0.7, 18.03, 2.75)


# ----------------------------------------------------------------------------
# 庭院
# ----------------------------------------------------------------------------
def build_site(B):
    sx0, sy0, sx1, sy1 = vp.SITE
    px0, py0, px1, py1 = vp.POOL
    rx0, ry0, rx1, ry1 = vp.RAMP
    ramp_hole = (rx0 - 0.25, ry0, rx1 + 0.25, sy1)
    building = [BAR, WING]

    # 草坪
    holes = building + [vp.POOL, vp.TERRACE, ramp_hole, vp.ENTRY_PATH]
    for c in cells_minus(vp.SITE, holes):
        B.box("Site", "lawn", c[0], c[1], -0.25, c[2], c[3], -0.04)
    # 木平台
    for c in cells_minus(vp.TERRACE, building + [vp.POOL]):
        B.box("Site", "deck", c[0], c[1], -0.25, c[2], c[3], 0.0)
    # 泳池：池底、池壁、水
    depth = 1.5
    B.box("Pool", "pool_tile", px0 - 0.2, py0 - 0.2, -depth - 0.2, px1 + 0.2, py1 + 0.2, -depth)
    for r in ((px0 - 0.2, py0 - 0.2, px0, py1 + 0.2), (px1, py0 - 0.2, px1 + 0.2, py1 + 0.2),
              (px0, py0 - 0.2, px1, py0), (px0, py1, px1, py1 + 0.2)):
        B.box("Pool", "pool_tile", r[0], r[1], -depth, r[2], r[3], -0.26)
    B.box("Pool", "water", px0 + 0.01, py0 + 0.01, -depth + 0.01, px1 - 0.01, py1 - 0.01, -0.12)   # 略小于池体，避免共面
    # 入户步道
    ex0, ey0, ex1, ey1 = vp.ENTRY_PATH
    B.box("Site", "stone", ex0, ey0, -0.25, ex1, ey1, -0.01)
    B.box("Site", "stone", 3.3, 18.0, -0.25, 7.7, 19.8, 0.0)          # 门前平台
    # 车库坡道 + 两侧挡土墙
    drop = vp.FLOOR_Z["B1"]
    B.quad("Site", "asphalt", [(rx0, ry1, -0.04), (rx0, ry0, drop), (rx1, ry0, drop), (rx1, ry1, -0.04)])
    B.box("Site", "concrete", rx0 - 0.25, ry0, drop - 0.3, rx0, ry1, 0.15)
    B.box("Site", "concrete", rx1, ry0, drop - 0.3, rx1 + 0.25, ry1, 0.15)
    # 围墙（北侧给步道和坡道留口）
    t, h = 0.25, 2.2
    B.box("Site", "concrete", sx0, sy0, -0.25, sx1, sy0 + t, h)
    B.box("Site", "concrete", sx0, sy0, -0.25, sx0 + t, sy1, h)
    B.box("Site", "concrete", sx1 - t, sy0, -0.25, sx1, sy1, h)
    for a, b in ((sx0, ex0), (ex1, rx0 - 0.25), (rx1 + 0.25, sx1)):
        B.box("Site", "concrete", a, sy1 - t, -0.25, b, sy1, h)
    B.box("Doors", "timber", ex0, sy1 - 0.15, 0.0, ex1, sy1 - 0.10, 2.0)   # 院门
    # 街道和场地外的地面
    B.box("Site", "asphalt", sx0 - 60, sy1, -0.25, sx1 + 60, sy1 + 9, -0.04)
    for c in cells_minus((sx0 - 60, sy0 - 60, sx1 + 60, sy1 + 60),
                         [vp.SITE, (sx0 - 60, sy1, sx1 + 60, sy1 + 9)]):
        B.box("Site", "lawn", c[0], c[1], -0.25, c[2], c[3], -0.05)


# ----------------------------------------------------------------------------
# 光照、相机、渲染
# ----------------------------------------------------------------------------
def setup_light():
    sun_dir = Vector((0.30, 0.70, -0.62)).normalized()      # 光线前进方向：太阳在南偏西，光往北偏东照
    light = bpy.data.lights.new("Sun", "SUN")
    light.energy = 6.5
    light.angle = math.radians(0.6)
    light.color = (1.0, 0.96, 0.9)
    sun = bpy.data.objects.new("Sun", light)
    sun.rotation_euler = sun_dir.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(sun)

    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    sky = nt.nodes.new("ShaderNodeTexSky")
    types = [e.identifier for e in sky.bl_rna.properties["sky_type"].enum_items]
    for t in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
        if t in types:
            sky.sky_type = t
            break
    if hasattr(sky, "sun_disc"):
        sky.sun_disc = False
    if hasattr(sky, "sun_elevation"):
        sky.sun_elevation = math.asin(-sun_dir.z)
        sky.sun_rotation = math.atan2(-sun_dir.x, -sun_dir.y)
    if hasattr(sky, "sun_direction"):
        sky.sun_direction = -sun_dir
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.25


CAMERAS = {
    "01_庭院主视角": ((25.0, -1.0, 1.7), (9.0, 12.5, 3.0), 24),
    "02_鸟瞰": ((34.0, -16.0, 22.0), (10.0, 13.0, 0.0), 32),
    "03_客厅向外": ((11.5, 17.3, 1.6), (13.0, 4.0, 0.8), 20),
    "04_街道入口": ((-1.0, 38.5, 1.7), (9.0, 18.0, 3.0), 26),
}


def setup_cameras():
    cams = {}
    for name, (loc, target, lens) in CAMERAS.items():
        cam = bpy.data.cameras.new(name)
        cam.lens = lens
        cam.clip_end = 500
        obj = bpy.data.objects.new(name, cam)
        obj.location = loc
        obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(obj)
        cams[name] = obj
    bpy.context.scene.camera = cams["01_庭院主视角"]
    return cams


def setup_render(samples, res, device):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transparent_max_bounces = 16
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    used = "CPU"
    if device != "cpu":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == kind]
                if gpus:
                    for d in prefs.devices:
                        d.use = d.type == kind
                    sc.cycles.device = "GPU"
                    used = f"GPU {kind}: {gpus[0].name}"
                    break
            except (TypeError, RuntimeError):
                continue
    print("渲染设备:", used)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true", help="生成后渲染全部机位")
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--device", default="auto", choices=["auto", "cpu"])
    ap.add_argument("--only", default="", help="只渲染名字里含这个词的机位")
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    args = ap.parse_args(argv)

    errs = vp.check()
    if errs:
        sys.exit("\n".join(errs))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.scene.world is None:
        bpy.context.scene.world = bpy.data.worlds.new("World")

    mats = make_materials()
    B = Builder()
    for level in ("B1", "1F", "2F"):
        build_walls(B, level)
    build_slabs(B)
    build_screens(B)
    build_site(B)
    B.commit(mats)

    setup_light()
    cams = setup_cameras()
    res = tuple(int(v) for v in args.res.lower().split("x"))
    setup_render(args.samples, res, args.device)

    os.makedirs(args.out, exist_ok=True)
    blend = os.path.join(args.out, "villa.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    print("已保存", blend)

    if args.render:
        for name, cam in cams.items():
            if args.only and args.only not in name:
                continue
            bpy.context.scene.camera = cam
            bpy.context.scene.render.filepath = os.path.join(args.out, name + ".jpg")
            bpy.ops.render.render(write_still=True)
            print("已渲染", bpy.context.scene.render.filepath)


if __name__ == "__main__":
    main()

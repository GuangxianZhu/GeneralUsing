"""山庄外部环境：地形、湖、道路、山林和十处配套设施。尺寸和位置全部来自 plan/estate_plan.py。

build_all(mats) 在 build_villa.main() 里调用；export_glb(path) 给网页导出一份轻量模型。
"""
import json
import math
import os
import random

import bpy
import numpy as np
from mathutils import Vector

import estate_plan as ep
import villa_plan as vp

TREE_NAMES = ["阔叶A", "阔叶B", "阔叶C", "针叶A", "针叶B", "针叶C", "红枫", "灌木"]
STATE = {}
PREFIX = ("E_", "Forest_", "Meadow", "T_", "TL_", "Leaf_")      # 这些名字开头的物体属于山庄


# ----------------------------------------------------------------------------
# 材质
# ----------------------------------------------------------------------------
def _haze(nt, out, density=1 / 2300.0, color=(.50, .63, .80), strength=.62):
    """空气透视：离相机越远越偏天空色。只对相机直接看到的光线起作用。"""
    src = out.inputs["Surface"].links[0].from_socket
    cam = nt.nodes.new("ShaderNodeCameraData")
    lp = nt.nodes.new("ShaderNodeLightPath")
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = -density
    ex = nt.nodes.new("ShaderNodeMath"); ex.operation = "EXPONENT"
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    only = nt.nodes.new("ShaderNodeMath"); only.operation = "MULTIPLY"
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    mix = nt.nodes.new("ShaderNodeMixShader")
    L = nt.links.new
    L(cam.outputs["View Distance"], mul.inputs[0]); L(mul.outputs[0], ex.inputs[0]); L(ex.outputs[0], inv.inputs[1])
    L(inv.outputs[0], only.inputs[0]); L(lp.outputs["Is Camera Ray"], only.inputs[1])
    L(only.outputs[0], mix.inputs["Fac"]); L(src, mix.inputs[1]); L(em.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs["Surface"])


def _bump(nt, bsdf, scale, strength, dist, detail=6):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = dist
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return nz


def make_materials(mats):
    from build_villa import _new_mat, _noise_color
    M = dict(mats)
    M["e_spring"] = mats["water"].copy()
    M["e_spring"].name = "e_spring"

    m, nt, b, o = _new_mat("e_ground")                     # 地形：顶点色 + 近处细节噪声
    at = nt.nodes.new("ShaderNodeVertexColor"); at.layer_name = "Col"
    nz = _bump(nt, b, 2.2, .7, .12, 10)
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value = .55
    ramp.inputs["To Max"].default_value = 1.45
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], hsv.inputs["Value"])
    nt.links.new(at.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .95
    b.inputs["Specular IOR Level"].default_value = .15
    _haze(nt, o)
    M["e_ground"] = m

    m, nt, b, o = _new_mat("e_lake")
    b.inputs["Base Color"].default_value = (.009, .024, .021, 1)
    b.inputs["Roughness"].default_value = .04
    b.inputs["IOR"].default_value = 1.33
    _bump(nt, b, .55, .11, .10, 5)
    _haze(nt, o)
    M["e_lake"] = m

    def flat(key, rgb, rough=.6, metal=0.0, emit=0.0):
        m, nt, b, o = _new_mat(key)
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if emit:
            b.inputs["Emission Color"].default_value = (*rgb, 1)
            b.inputs["Emission Strength"].default_value = emit
        M[key] = m

    def noisy(key, a, c, scale, rough, **k):
        m, nt, b, o = _new_mat(key)
        _noise_color(nt, b, a, c, scale, **k)
        b.inputs["Roughness"].default_value = rough
        M[key] = m

    noisy("e_path", (.30, .26, .20), (.44, .39, .31), 9, .9, bump=.6, bump_scale=60)
    noisy("e_shingle", (.055, .055, .058), (.10, .10, .105), 5, .7, stretch=(1, 1, 9), bump=.6, bump_scale=9)
    noisy("e_rock", (.060, .057, .048), (.155, .145, .125), 2.2, .85, bump=.9, bump_scale=7)
    noisy("e_tea", (.028, .070, .014), (.060, .125, .026), 14, .75, bump=1.0, bump_scale=30)
    noisy("e_soil", (.05, .032, .02), (.09, .06, .035), 9, .95, bump=.7, bump_scale=30)
    flat("e_line", (.80, .80, .78), .6)
    flat("e_court", (.030, .115, .19), .75)
    flat("e_courtout", (.055, .17, .10), .8)
    flat("e_green", (.05, .30, .14), .5)
    flat("e_red", (.42, .06, .035), .5)
    flat("e_lamp", (1.0, .76, .48), .5, emit=6.0)
    flat("e_ceiling", (1.0, .78, .52), .6, emit=1.1)
    flat("e_ember", (1.0, .30, .06), .8, emit=9.0)

    def leaf(key, c1, c2, trans):
        m, nt, b, o = _new_mat(key)
        info = nt.nodes.new("ShaderNodeObjectInfo")
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
        mix.inputs[6].default_value, mix.inputs[7].default_value = (*c1, 1), (*c2, 1)
        nt.links.new(info.outputs["Random"], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = .55
        b.inputs["Specular IOR Level"].default_value = .25
        tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
        nt.links.new(mix.outputs[2], tr.inputs["Color"])
        ms = nt.nodes.new("ShaderNodeMixShader"); ms.inputs["Fac"].default_value = trans
        nt.links.new(b.outputs[0], ms.inputs[1]); nt.links.new(tr.outputs[0], ms.inputs[2])
        nt.links.new(ms.outputs[0], o.inputs["Surface"])
        _haze(nt, o)
        M[key] = m

    leaf("e_leaf", (.050, .105, .018), (.115, .165, .030), .34)
    leaf("e_leaf2", (.075, .135, .026), (.150, .190, .040), .34)
    leaf("e_needle", (.014, .042, .016), (.034, .070, .026), .15)
    leaf("e_maple", (.30, .035, .012), (.46, .10, .016), .38)
    leaf("e_grass", (.075, .125, .025), (.150, .175, .045), .35)
    m, nt, b, o = _new_mat("e_bark")
    _noise_color(nt, b, (.055, .040, .028), (.115, .088, .062), 6, stretch=(3, 3, .5), bump=.8, bump_scale=14)
    b.inputs["Roughness"].default_value = .9
    _haze(nt, o)
    M["e_bark"] = m
    return M


# ----------------------------------------------------------------------------
# 网格工具
# ----------------------------------------------------------------------------
def _coll(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def _mesh(name, verts, faces, mats, idx=None, smooth=False, coll="Estate"):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts, float).tolist(), [], [tuple(int(i) for i in f) for f in faces])
    for m in mats:
        me.materials.append(m)
    if idx is not None:
        me.polygons.foreach_set("material_index", np.asarray(idx, np.int32))
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.update()
    ob = bpy.data.objects.new(name, me)
    if coll == "EstateRoads" or name == "E_tea_rows":
        from build_villa import _box_uv
        _box_uv(me)
    if coll:
        _coll(coll).objects.link(ob)
    return ob


class Place:
    """把方盒按"场地原点 + 转角"摆到世界坐标里。"""

    def __init__(self, B, x, y, z, ang=0.0, group="Facilities"):
        self.B, self.o, self.g = B, (x, y, z), group
        self.c, self.s = math.cos(math.radians(ang)), math.sin(math.radians(ang))

    def p(self, x, y, z):
        return (self.o[0] + x * self.c - y * self.s, self.o[1] + x * self.s + y * self.c, self.o[2] + z)

    def box(self, mat, x0, y0, z0, x1, y1, z1):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
        if min(x1 - x0, y1 - y0, z1 - z0) < 1e-5:
            return
        r = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
        self.B.hexa(self.g, mat, [self.p(a, b, z0) for a, b in r], [self.p(a, b, z1) for a, b in r])

    def cyl(self, mat, x, y, z0, z1, r, n=16):
        q = self.p(x, y, 0)
        self.B.cyl(self.g, mat, q[0], q[1], self.o[2] + z0, self.o[2] + z1, r, n)

    def hexa(self, mat, bottom, top):
        self.B.hexa(self.g, mat, [self.p(*v) for v in bottom], [self.p(*v) for v in top])

    def beam(self, mat, a, b, t):
        """两点之间的方杆。"""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        u = d.cross(Vector((0, 0, 1)))
        u = (u.normalized() if u.length > 1e-3 else Vector((1, 0, 0))) * t / 2
        v = d.cross(u).normalized() * t / 2
        ring = lambda c: [tuple(c - u - v), tuple(c + u - v), tuple(c + u + v), tuple(c - u + v)]
        self.hexa(mat, ring(a), ring(b))

    # ---- 建筑构件 ----
    def glazing(self, x0, y0, x1, y1, z0, z1, module=1.5):
        """落地玻璃墙：一段直线，按模数分格。"""
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, round(L / module))
        alongx = abs(x1 - x0) > abs(y1 - y0)
        dx, dy = (0, .03) if alongx else (.03, 0)
        self.box("glass", x0 - dx * .3, y0 - dy * .3, z0 + .06, x1 + dx * .3, y1 + dy * .3, z1 - .06)
        for zz in (z0, z1 - .07):
            self.box("metal", x0 - dx, y0 - dy, zz, x1 + dx, y1 + dy, zz + .07)
        for i in range(n + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            self.box("metal", x - .03, y - .035, z0 + .02, x + .03, y + .035, z1 - .02)

    def slab_roof(self, x0, y0, x1, y1, z, over=1.4, t=.32):
        """平屋顶：木吊顶、深色檐口、碎石屋面、压顶。"""
        X0, Y0, X1, Y1 = x0 - over, y0 - over, x1 + over, y1 + over
        self.box("timber", X0 + .05, Y0 + .05, z, X1 - .05, Y1 - .05, z + .06)
        for r in ((X0, Y0, X1, Y0 + .12), (X0, Y1 - .12, X1, Y1), (X0, Y0 + .12, X0 + .12, Y1 - .12), (X1 - .12, Y0 + .12, X1, Y1 - .12)):
            self.box("metal", r[0], r[1], z + .02, r[2], r[3], z + t + .10)
        self.box("gravel", X0 + .12, Y0 + .12, z + .06, X1 - .12, Y1 - .12, z + t)

    def gable(self, x0, y0, x1, y1, z, rise, over=.9, wall="timber"):
        """坡屋顶，屋脊沿 x 方向；山墙用木板封。"""
        ym, t = (y0 + y1) / 2, .22
        k = rise / (ym - y0)
        ex0, ex1, ey0, ey1 = x0 - over, x1 + over, y0 - over, y1 + over
        ze = z - over * k
        for ya in (ey0, ey1):
            self.hexa("e_shingle", [(ex0, ya, ze), (ex1, ya, ze), (ex1, ym, z + rise), (ex0, ym, z + rise)],
                      [(ex0, ya, ze + t), (ex1, ya, ze + t), (ex1, ym, z + rise + t), (ex0, ym, z + rise + t)])
        self.box("metal", ex0 - .02, ym - .12, z + rise + t - .05, ex1 + .02, ym + .12, z + rise + t + .06)
        for xa in (x0 + .02, x1 - .14):
            self.hexa(wall, [(xa, y0, z), (xa + .12, y0, z), (xa + .12, y1, z), (xa, y1, z)],
                      [(xa, ym - .02, z + rise - .02), (xa + .12, ym - .02, z + rise - .02), (xa + .12, ym + .02, z + rise - .02), (xa, ym + .02, z + rise - .02)])

    def rail(self, pts, z, glass=True, h=1.05):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            L = math.hypot(bx - ax, by - ay)
            n = max(1, round(L / 1.6))
            alongx = abs(bx - ax) > abs(by - ay)
            e = (.0, .008) if alongx else (.008, .0)
            if glass:
                self.box("glass", ax - e[0], ay - e[1], z + .08, bx + e[0], by + e[1], z + h - .08)
            else:
                for zz in (.35, .65):
                    self.box("metal", ax - e[0], ay - e[1], z + zz, bx + e[0], by + e[1], z + zz + .016)
            f = (.0, .03) if alongx else (.03, .0)
            self.box("timber", ax - f[0], ay - f[1], z + h - .05, bx + f[0], by + f[1], z + h)
            for i in range(n + 1):
                x, y = ax + (bx - ax) * i / n, ay + (by - ay) * i / n
                self.box("metal", x - .02, y - .02, z, x + .02, y + .02, z + h - .05)

    def table_set(self, x, y, z, r=.42):
        self.cyl("walnut", x, y, z + .70, z + .74, r, 20)
        self.cyl("metal", x, y, z, z + .70, .04, 8)
        for a in range(4):
            cx, cy = x + math.cos(a * math.pi / 2 + .78) * (r + .32), y + math.sin(a * math.pi / 2 + .78) * (r + .32)
            self.box("leather", cx - .22, cy - .22, z + .40, cx + .22, cy + .22, z + .47)
            bx, by = cx + math.cos(a * math.pi / 2 + .78) * .20, cy + math.sin(a * math.pi / 2 + .78) * .20
            self.box("leather", bx - .16, by - .16, z + .47, bx + .16, by + .16, z + .82)
            self.box("metal", cx - .03, cy - .03, z, cx + .03, cy + .03, z + .40)

    def lamp(self, x, y, z=0.0, h=3.6):
        self.cyl("metal", x, y, z - .3, z + h, .045, 10)
        self.cyl("metal", x, y, z, z + .12, .11, 12)
        self.cyl("e_lamp", x, y, z + h, z + h + .26, .10, 12)
        self.cyl("metal", x, y, z + h + .26, z + h + .31, .15, 12)

    def bollard(self, x, y, z=0.0):
        self.cyl("metal", x, y, z - .2, z + .62, .05, 10)
        self.cyl("e_lamp", x, y, z + .62, z + .72, .045, 10)
        self.cyl("metal", x, y, z + .72, z + .75, .055, 10)

    def bench(self, x, y, z, along_x=True, L=1.8):
        a, b = (L / 2, .22) if along_x else (.22, L / 2)
        self.box("timber", x - a, y - b, z + .40, x + a, y + b, z + .46)
        for s in (-.7, .7):
            q = (s * L / 2, 0) if along_x else (0, s * L / 2)
            self.box("concrete", x + q[0] - .12, y + q[1] - .16, z - .05, x + q[0] + .12, y + q[1] + .16, z + .40)


# ----------------------------------------------------------------------------
# 地形、湖、道路
# ----------------------------------------------------------------------------
def build_terrain(T, M):
    ny, nx = T.X.shape
    V = np.c_[T.X.ravel(), T.Y.ravel(), T.Z.ravel()]
    j, i = np.meshgrid(np.arange(ny - 1), np.arange(nx - 1), indexing="ij")
    cx, cy = (T.xs[i] + T.xs[i + 1]) / 2, (T.ys[j] + T.ys[j + 1]) / 2
    s = vp.SITE
    keep = ~((cx > s[0]) & (cx < s[2]) & (cy > s[1]) & (cy < s[3]))
    a = (j * nx + i)[keep]
    F = np.c_[a, a + 1, a + nx + 1, a + nx]
    ob = _mesh("E_terrain", V, F, [M["e_ground"]], smooth=True)
    col = ob.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    C = np.ones((len(V), 4), np.float32)
    C[:, :3] = np.clip(T.colors().reshape(-1, 3), 0, 1)
    col.data.foreach_set("color", C.ravel())
    return ob


def build_lake(M):
    th = np.linspace(0, 2 * math.pi, 180, endpoint=False)
    r = ep.shore_radius(th) + 5
    rings, verts = [1.0, .8, .5, .2], []
    for k in rings:
        verts += [(ep.LAKE[0] + q * k * math.cos(t), ep.LAKE[1] + q * k * math.sin(t), ep.LAKE_Z) for q, t in zip(r, th)]
    n = len(th)
    faces = [(a * n + i, a * n + (i + 1) % n, (a + 1) * n + (i + 1) % n, (a + 1) * n + i) for a in range(3) for i in range(n)]
    faces.append(tuple(3 * n + i for i in range(n)))
    return _mesh("E_lake", verts, faces, [M["e_lake"]])


def build_roads(T, M):
    """路面是一条带厚度的带子，沥青路两侧有路缘石，中间一条虚线。"""
    level = {"onsen": -.012, "garden": -.02, "gate": -.008, "nb1": -.016, "nb2": -.016, "nb3": -.016, "nb4": -.016}
    for k, (name, line, width, mat) in enumerate(T.paths):
        L = line.copy()
        L[:, 2] += level.get(name, 0) if width > 3 else -.03 - .002 * k
        t = np.gradient(L[:, :2], axis=0)
        t /= np.hypot(*t.T)[:, None]
        nrm = np.c_[-t[:, 1], t[:, 0]]

        def strip(o0, o1, up, down, key, tag, rows=slice(None)):
            P, N = L[rows], nrm[rows]
            n = len(P)
            A = np.c_[P[:, :2] + N * o0, P[:, 2] + up]
            B_ = np.c_[P[:, :2] + N * o1, P[:, 2] + up]
            C, D = A - (0, 0, down), B_ - (0, 0, down)
            V = np.vstack([A, B_, C, D])
            F = []
            for i in range(n - 1):
                F += [(i, i + 1, n + i + 1, n + i), (i, 2 * n + i, 2 * n + i + 1, i + 1), (n + i, n + i + 1, 3 * n + i + 1, 3 * n + i)]
            F += [(0, n, 3 * n, 2 * n), (n - 1, 3 * n - 1, 4 * n - 1, 2 * n - 1)]
            _mesh(f"E_{name}_{tag}", V, F, [M[key]], coll="EstateRoads")

        w = width / 2
        strip(-w, w, 0, .5, {"asphalt": "asphalt", "gravel": "gravel", "path": "e_path"}[mat], "bed")
        if name == "main":                                   # 双黄线太城市，只用一条白色虚线
            for a in range(4, len(L) - 6, 6):
                strip(-.06, .06, .006, .004, "e_line", f"dash{a}", slice(a, a + 3))


def road_furniture(T, B):
    """路灯和步道矮灯。"""
    taken = [(p[0], p[1], p[2] / 2) for p in T.paths for p in []]
    for name, line, width, mat in T.paths:
        if name.startswith("nb") or name == "garden":
            continue
        seg = np.r_[0, np.cumsum(np.hypot(*np.diff(line[:, :2], axis=0).T))]
        gap = 28.0 if width > 3 else 13.0
        for n, s in enumerate(np.arange(gap / 2, seg[-1], gap)):
            i = min(int(np.searchsorted(seg, s)), len(line) - 2)
            x, y, z = line[i]
            if abs(x) > 330:
                continue
            t = line[i + 1, :2] - line[i, :2]
            t = t / np.hypot(*t)
            side = 1 if n % 2 else -1
            q = np.array((x, y)) + side * (width / 2 + (.75 if width > 3 else .28)) * np.array((-t[1], t[0]))
            # 不立在别的路面上，也不立在别墅门口
            if any(ep.path_dist(np.array([q[0]]), np.array([q[1]]), P[1], P[2] / 2 + .3)[0][0] < P[2] / 2 + .2 for P in T.paths):
                continue
            if vp.SITE[0] - 1 < q[0] < vp.SITE[2] + 1 and vp.SITE[1] < q[1] < 43:
                continue
            P = Place(B, q[0], q[1], float(T.at(q[0], q[1])), group="RoadLights")
            P.lamp(0, 0) if width > 3 else P.bollard(0, 0)


def frontage(B):
    """别墅门口：人行道、步道和坡道接到山庄路上；南侧矮墙加玻璃栏板。"""
    sx0, sy0, sx1, sy1 = vp.SITE
    y1 = 45.9 - 3.5
    rx0, rx1 = vp.RAMP[0], vp.RAMP[2]
    top = ep.PAD_Z + .10
    B.box("Site", "asphalt", rx0, sy1 - 1.0, -.25, rx1, y1 + .05, -.036)
    for a, b in ((sx0 - 3.0, rx0), (rx1, sx1 + 3.0)):
        B.box("Site", "stone", a, sy1 + .001, -.25, b, y1 - .15, top)
        B.box("Site", "coping", a, y1 - .15, -.25, b, y1, top + .03)


# ----------------------------------------------------------------------------
# 配套设施
# ----------------------------------------------------------------------------
def gatehouse(B):
    _, x, y, w, d, z, _ = ep.FACILITIES["F01"]
    P = Place(B, x, y, z, 13)
    # 门卫室在路南
    P.box("stone", -4.2, -9.4, -.4, 4.2, -4.4, .06)
    P.box("concrete", -3.6, -9.0, .06, -.4, -5.2, 2.9)
    P.glazing(-.4, -5.2, 3.6, -5.2, .06, 2.9); P.glazing(3.6, -9.0, 3.6, -5.2, .06, 2.9); P.glazing(-.4, -9.0, 3.6, -9.0, .06, 2.9)
    P.box("floor", -.4, -9.0, .06, 3.6, -5.2, .08)
    P.box("walnut", .2, -6.4, .08, 3.0, -5.8, 1.05)
    P.box("e_ceiling", 0, -8.6, 2.84, 3.2, -5.6, 2.88)
    P.slab_roof(-3.6, -9.0, 3.6, -5.2, 2.9, 1.0)
    # 大雨篷跨过车道
    P.slab_roof(-3.0, -4.6, 3.0, 6.6, 5.0, .6, .38)
    for px in (-2.4, 2.4):
        for py in (-4.35, 6.0):
            P.box("timber", px - .16, py - .16, -.3, px + .16, py + .16, 5.0)
    for py in (-2.0, 2.0):
        P.box("e_ceiling", -2.0, py - .06, 4.97, 2.0, py + .06, 4.995)
    # 道闸
    for py, s in ((-4.0, 1), (4.0, -1)):
        P.box("metal", -.18, py - .18, -.1, .18, py + .18, 1.1)
        P.box("e_line", -.04, py, .92, .04, py + s * 3.7, 1.02)
        for q in (.6, 1.8, 3.0):
            P.box("e_red", -.045, py + s * q, .915, .045, py + s * (q + .5), 1.025)
    # 北侧景墙：错落三片混凝土墙加绿篱
    for i, (a, b, h) in enumerate(((-9.5, -3.6, 1.5), (-4.4, 3.4, 2.3), (2.6, 9.5, 1.7))):
        yy = 7.6 + i % 2 * .55
        P.box("concrete_board", a, yy, -.5, b, yy + .4, h)
        P.box("coping", a - .04, yy - .04, h, b + .04, yy + .44, h + .06)
    P.box("hedge", -9.0, 6.9, -.2, -3.4, 7.5, .55)
    P.box("hedge", 3.4, 6.9, -.2, 9.0, 7.5, .55)


def clubhouse(B, T):
    _, x, y, w, d, z, _ = ep.FACILITIES["F02"]
    P = Place(B, x, y, z)
    P.box("stone", -22, -14.2, -.6, 22, 14, .05)                               # 台基
    fz = .06
    # 主厅（餐厅）：东西长，朝湖通长玻璃
    P.box("floor", -14, -9, .05, 14, 1.6, .07)
    P.box("concrete", -14, 1.6, .05, 14, 2.0, 4.4)
    P.box("concrete", 14, -9, .05, 14.4, 2.0, 4.4)
    P.glazing(-14, -9, 14, -9, fz, 4.4, 2.0); P.glazing(-14, -9, -14, 1.6, fz, 4.4, 1.8)
    P.box("timber", -10, 2.0, .05, 6, 2.06, 4.4)
    P.slab_roof(-14, -9, 14.4, 2.0, 4.4, 1.9, .42)
    P.box("walnut", -9.5, .55, .07, 5.5, 1.15, 1.12); P.box("darkstone", -9.6, .45, 1.12, 5.6, 1.2, 1.17)   # 吧台
    P.box("oak", -9.5, 1.45, .07, 5.5, 1.58, 3.4)
    for i in range(3):
        P.box("cove", -9.3, 1.36, 1.5 + i * .62, 5.3, 1.40, 1.53 + i * .62)
    for i in range(7):
        for yy in (-7.0, -3.8):
            P.table_set(-11.6 + i * 3.7, yy, .07)
        P.cyl("metal", -11.6 + i * 3.7, -5.4, 2.95, 4.4, .008, 6)
        P.cyl("glow", -11.6 + i * 3.7, -5.4, 2.6, 2.95, .20, 18)
    P.box("e_ceiling", -13, -5.45, 4.36, 13, -5.35, 4.385)
    # 二层茶吧：横跨在主厅西段上方，错开的体块
    z2 = 4.95
    P.box("concrete", -19.5, -6.6, z2 - .28, -5.0, 6.0, z2)
    P.box("floor", -19.3, -6.4, z2, -5.2, 5.8, z2 + .02)
    P.glazing(-19.3, -5.4, -5.2, -5.4, z2 + .02, z2 + 3.1, 1.76); P.glazing(-19.3, -5.4, -19.3, 5.8, z2 + .02, z2 + 3.1, 1.6)
    P.box("timber", -5.4, -5.4, z2, -5.2, 5.8, z2 + 3.1); P.box("timber", -19.3, 5.6, z2, -5.2, 5.8, z2 + 3.1)
    P.slab_roof(-19.3, -5.4, -5.2, 5.8, z2 + 3.1, 1.3, .36)
    P.box("e_ceiling", -18.5, -1.0, z2 + 3.06, -6.2, -.9, z2 + 3.08)
    for i in range(4):
        P.table_set(-17.4 + i * 3.4, -3.4, z2 + .02)
    P.rail([(-19.3, -6.5), (-5.1, -6.5)], z2)
    for px, py in ((-18.9, -5.0), (-18.9, .2), (-18.9, 5.4)):
        P.box("concrete", px - .22, py - .22, .05, px + .22, py + .22, z2 - .28)
    # 北侧入口
    P.box("concrete", -3.4, 2.06, .05, -3.1, 7.4, 3.3); P.box("concrete", 3.1, 2.06, .05, 3.4, 7.4, 3.3)
    P.slab_roof(-3.4, 2.6, 3.4, 7.0, 3.3, .5, .3)
    P.box("walnut", -1.1, 2.06, .07, 1.1, 2.14, 2.7)
    P.box("water", 5.2, 5.4, .02, 13.8, 10.4, .10)
    for r in ((5.0, 5.2, 14.0, 5.4), (5.0, 10.4, 14.0, 10.6), (5.0, 5.4, 5.2, 10.4), (13.8, 5.4, 14.0, 10.4)):
        P.box("darkstone", r[0], r[1], 0, r[2], r[3], .22)
    # 临湖挑台：木平台一直伸到水上
    top = .04
    y_end = -31.0
    P.box("deck", -16, y_end, top - .10, 16, -14.2, top)
    P.box("metal", -16.05, y_end - .05, top - .34, 16.05, -14.2, top - .10)
    for i in range(9):
        for yy in (y_end + .6, y_end + 6, y_end + 11.5):
            P.cyl("concrete", -15.4 + i * 3.85, yy, -7.0, top - .34, .16, 12)
    P.rail([(-15.95, -14.3), (-15.95, y_end + .05), (15.95, y_end + .05), (15.95, -14.3)], top)
    for i in range(6):
        P.table_set(-12.5 + i * 5, -27.8, top)
        if i % 2 == 0:                                                         # 遮阳伞
            q = -12.5 + i * 5
            P.cyl("timber", q, -27.8, top + .74, top + 2.6, .03, 8)
            n = 8
            for a in range(n):
                a0, a1 = 2 * math.pi * a / n, 2 * math.pi * (a + 1) / n
                c, e = (q, -27.8, top + 2.85), 1.55
                p0, p1 = (q + e * math.cos(a0), -27.8 + e * math.sin(a0), top + 2.35), (q + e * math.cos(a1), -27.8 + e * math.sin(a1), top + 2.35)
                P.hexa("linen", [p0, p1, c, c], [(p0[0], p0[1], p0[2] + .02), (p1[0], p1[1], p1[2] + .02), (c[0], c[1], c[2] + .02), (c[0], c[1], c[2] + .02)])
    for px in (-20, 20):
        for py in (-12, 12):
            P.lamp(px, py, .05)
    P.box("hedge", -21.4, 12.6, 0, -4.5, 13.4, .8); P.box("hedge", 4.5, 12.6, 0, 21.4, 13.4, .8)


def parking(B, cars):
    _, x, y, w, d, z, _ = ep.FACILITIES["F03"]
    P = Place(B, x, y, z)
    P.box("asphalt", -14, -16, -.3, 14, 16.5, .02)
    for r in ((-14.2, -16.2, 14.2, -16), (-14.2, -16, -14, 16.5), (14, -16, 14.2, 16.5)):
        P.box("coping", r[0], r[1], -.3, r[2], r[3], .14)
    for side in (-1, 1):
        for i in range(9):
            yy = -14 + i * 2.7
            P.box("e_line", side * 8.4, yy - .05, .02, side * 13.4, yy + .05, .026)
        for i in range(8):
            yy = -12.65 + i * 2.7
            P.box("concrete", side * 12.9, yy - .8, .02, side * 13.05, yy + .8, .12)
            if side > 0:                                                       # 东侧 8 个充电位
                P.box("lacquer", 13.45, yy - .18, .02, 13.70, yy + .18, 1.45)
                P.box("blackglass", 13.44, yy - .12, 1.0, 13.45, yy + .12, 1.3)
                P.box("e_court", 8.6, yy - 1.2, .021, 8.9, yy + 1.2, .027)
    # 会所和停车场之间的步道
    P.box("stone", -24.8, 5.5, -.3, -14.2, 8.0, .045)
    spots = [(-10.9, -9.95, 1), (-10.9, -4.55, 1), (10.8, -7.25, -1), (10.8, 3.55, -1), (-10.9, 3.55, 1)]
    for n, (cx, cy, s) in enumerate(spots):
        if not cars:
            break
        src = cars[n % len(cars)]
        me = src.data
        bb = np.array([v.co[:] for v in me.vertices])
        c = (bb.min(0) + bb.max(0)) / 2
        ob = bpy.data.objects.new(f"E_car{n}", me)
        a = math.pi / 2 * s
        off = Vector((c[0] * math.cos(a) - c[1] * math.sin(a), c[0] * math.sin(a) + c[1] * math.cos(a), bb[:, 2].min()))
        ob.rotation_euler = (0, 0, a)
        ob.location = Vector((x + cx, y + cy, z + .02)) - off
        _coll("EstateCars").objects.link(ob)


def pier(B, T):
    x = ep.FACILITIES["F04"][1]
    z = ep.LAKE_Z + .75
    P = Place(B, x, 0, z)
    y0, y1 = -88.4, -134.0
    gz = float(T.at(x, y0)) - z
    P.hexa("deck", [(-1.2, y0, gz - .2), (1.2, y0, gz - .2), (1.2, y0 - 4, -.12), (-1.2, y0 - 4, -.12)],
           [(-1.2, y0, gz + .06), (1.2, y0, gz + .06), (1.2, y0 - 4, 0), (-1.2, y0 - 4, 0)])
    n = int((y0 - 4 - y1) / .15)
    for i in range(n):                                                          # 一块块铺的木板
        yy = y0 - 4 - i * .15
        P.box("deck", -1.2, yy - .142, -.05, 1.2, yy, 0)
    P.box("metal", -1.15, y1, -.075, 1.15, y0 - 4, -.055)
    P.box("timber", -1.1, y1, -.22, -.95, y0 - 4, -.05); P.box("timber", .95, y1, -.22, 1.1, y0 - 4, -.05)
    for i in range(15):
        yy = y0 - 4.3 - i * 2.95
        for sx in (-1.28, 1.28):
            P.cyl("bark", sx, yy, -4.5, .9 if i % 2 == 0 else .12, .09, 10)
            if i % 2 == 0:
                P.cyl("e_lamp", sx, yy, .9, .98, .07, 10)
    P.rail([(-1.12, y0 - 4.3), (-1.12, y1)], 0, glass=False)
    # 湖心亭：四坡顶
    c, h = y1 - 3.5, 3.5
    P.box("deck", -h, c - h, -.12, h, c + h, .03)
    P.box("metal", -h - .03, c - h - .03, -.36, h + .03, c + h + .03, -.12)
    for sx in (-1, 0, 1):
        for sy in (-1, 0, 1):
            P.cyl("bark", sx * 3.0, c + sy * 3.0, -5, -.36, .13, 10)
    for sx in (-1, 1):
        for sy in (-1, 1):
            P.box("timber", sx * 2.9 - .11, c + sy * 2.9 - .11, .03, sx * 2.9 + .11, c + sy * 2.9 + .11, 2.75)
    for s in (-1, 1):
        P.box("timber", -3.1, c + s * 2.9 - .08, 2.55, 3.1, c + s * 2.9 + .08, 2.75)
        P.box("timber", s * 2.9 - .08, c - 2.8, 2.52, s * 2.9 + .08, c + 2.8, 2.72)
    e = 4.3
    lo = [(-e, c - e, 2.62), (e, c - e, 2.62), (e, c + e, 2.62), (-e, c + e, 2.62)]
    hi = [(-.25, c - .25, 4.7), (.25, c - .25, 4.7), (.25, c + .25, 4.7), (-.25, c + .25, 4.7)]
    P.hexa("timber", lo, [(a, b, q - .03) for a, b, q in hi])
    P.hexa("e_shingle", [(a, b, q + .012) for a, b, q in lo], [(a, b, q + .18) for a, b, q in hi])
    P.cyl("metal", 0, c, 4.85, 5.25, .09, 10)
    for s in (-1, 1):
        P.bench(s * 2.55, c, .03, along_x=False, L=4.6)
    P.bench(0, c - 2.55, .03, L=4.2)
    P.cyl("glow", 0, c, 2.35, 2.65, .18, 16)
    # 码头平台和两条手划船
    P.box("deck", 1.2, -118, -.42, 4.2, -110, -.32)
    for yy in (-117.6, -114, -110.4):
        P.cyl("bark", 4.05, yy, -4.5, .25, .09, 10)
    P.box("deck", 1.2, -111.2, -.21, 1.7, -110.2, -.16)
    for k, (bx, by) in enumerate(((5.3, -115.8), (5.35, -111.6))):
        boat(P, bx, by, -.75, .08 if k else -.05)
    for sx in (-1.6, 1.6):
        P.bench(sx * 2.6, y0 + 4.2, float(T.at(x + sx * 2.6, y0 + 4.2)) - z)


def boat(P, x, y, z, yaw):
    """木划艇：几道截面放样出来的船壳，z 是水面。"""
    st = [(-1.9, .34, .02, .50), (-1.3, .58, -.12, .42), (0, .70, -.16, .36), (1.1, .56, -.12, .42), (1.75, .26, .02, .54), (2.05, .03, .30, .64)]
    c, s = math.cos(yaw), math.sin(yaw)
    q = lambda u, v, w: (x + u * c - v * s, y + v * c + u * s, z + w)
    for (a0, w0, b0, t0), (a1, w1, b1, t1) in zip(st, st[1:]):
        for sg in (-1, 1):
            sec0 = [(sg * w0 * .45, b0), (sg * w0, t0)]
            sec1 = [(sg * w1 * .45, b1), (sg * w1, t1)]
            o = .035 * sg
            P.hexa("timber", [q(sec0[0][0], a0, sec0[0][1]), q(sec1[0][0], a1, sec1[0][1]), q(sec1[1][0], a1, sec1[1][1]), q(sec0[1][0], a0, sec0[1][1])],
                   [q(sec0[0][0] - o, a0, sec0[0][1] + .02), q(sec1[0][0] - o, a1, sec1[0][1] + .02), q(sec1[1][0] - o, a1, sec1[1][1]), q(sec0[1][0] - o, a0, sec0[1][1])])
        P.hexa("oak", [q(-w0 * .45, a0, b0 - .03), q(w0 * .45, a0, b0 - .03), q(w1 * .45, a1, b1 - .03), q(-w1 * .45, a1, b1 - .03)],
               [q(-w0 * .45, a0, b0), q(w0 * .45, a0, b0), q(w1 * .45, a1, b1), q(-w1 * .45, a1, b1)])
    P.hexa("timber", [q(-.32, -1.93, .02), q(.32, -1.93, .02), q(.32, -1.89, .02), q(-.32, -1.89, .02)],
           [q(-.33, -1.93, .5), q(.33, -1.93, .5), q(.33, -1.89, .5), q(-.33, -1.89, .5)])
    for a, w in ((-1.25, .52), (-.1, .64), (1.0, .53)):
        P.hexa("oak", [q(-w, a - .13, .20), q(w, a - .13, .20), q(w, a + .13, .20), q(-w, a + .13, .20)],
               [q(-w, a - .13, .235), q(w, a - .13, .235), q(w, a + .13, .235), q(-w, a + .13, .235)])
    for sg in (-1, 1):
        P.beam("oak", q(sg * .3, -1.4, .30), q(sg * .42, 1.1, .46), .045)


def rock(B_name, x, y, z, r, seed, M, flat=.62):
    """石头：扰动过的球。"""
    rng = random.Random(seed)
    ph = [rng.uniform(0, 6.28) for _ in range(6)]
    sx, sy = rng.uniform(.8, 1.3), rng.uniform(.8, 1.25)
    V, F, nu, nv = [], [], 14, 9
    for j in range(nv + 1):
        for i in range(nu):
            a, b = 2 * math.pi * i / nu, math.pi * j / nv
            d = Vector((math.cos(a) * math.sin(b), math.sin(a) * math.sin(b), math.cos(b)))
            q = 1 + .16 * math.sin(3 * d.x + ph[0]) * math.cos(2.6 * d.y + ph[1]) + .11 * math.sin(5 * d.z + ph[2] + 3 * d.x) + .05 * math.sin(9 * d.y + ph[3])
            V.append((x + d.x * r * q * sx, y + d.y * r * q * sy, z + max(d.z, -.5) * r * q * flat))
    for j in range(nv):
        for i in range(nu):
            k = (i + 1) % nu
            F.append((j * nu + i, (j + 1) * nu + i, (j + 1) * nu + k, j * nu + k))
    return V, F


def rocks(name, items, M):
    V, F = [], []
    for n, (x, y, z, r) in enumerate(items):
        v, f = rock("", x, y, z, r, n * 7 + 3, M)
        o = len(V)
        V += v
        F += [tuple(i + o for i in q) for q in f]
    _mesh(name, V, F, [M["e_rock"]], smooth=True, coll="EstateRocks")


def onsen(B, T, M):
    _, x, y, w, d, z, _ = ep.FACILITIES["F05"]
    P = Place(B, x, y, z)

    def hall(x0, y0, x1, y1, south_open):
        P.box("stone", x0 - .6, y0 - .6, -.5, x1 + .6, y1 + .6, .20)
        P.box("oak", x0, y0, .20, x1, y1, .24)
        P.box("darkstone", x0, y1 - .25, .20, x1, y1, 2.9)
        P.box("timber", x0, y0 + .0, .20, x0 + .2, y1 - .25, 2.9)
        P.box("timber", x1 - .2, y0, .20, x1, y1 - .25, 2.9)
        P.glazing(x0 + .2, y0 + .05, x1 - .2, y0 + .05, .24, 2.9, 1.3)
        xx = x0 + .2
        while south_open and xx < x0 + (x1 - x0) * .38:                         # 局部木格栅遮挡视线
            P.box("timber", xx, y0 - .28, .24, xx + .05, y0 - .16, 2.9)
            xx += .17
        P.box("timber", x0 - .1, y0 - .1, 2.9, x1 + .1, y1 + .1, 3.02)
        P.gable(x0, y0, x1, y1, 3.02, 2.0, 1.1)
        P.box("e_ceiling", x0 + .6, (y0 + y1) / 2 - .05, 2.87, x1 - .6, (y0 + y1) / 2 + .05, 2.895)

    hall(-15, 3.6, -2.2, 10.2, True)
    hall(3.2, 3.6, 14.4, 10.2, True)
    # 连廊
    P.box("deck", -2.2, 5.0, -.3, 3.2, 8.4, .19)
    for px in (-1.4, 2.4):
        for py in (5.2, 8.2):
            P.box("timber", px - .07, py - .07, .19, px + .07, py + .07, 2.75)
    P.slab_roof(-1.6, 5.2, 2.6, 8.2, 2.75, .15, .18)
    # 庭院木平台和露天汤池
    P.box("deck", -15, -1.6, -.3, 14.4, 2.95, .16)
    cx, cy, rx, ry = -1.0, -7.4, 6.6, 4.0
    n = 40
    ring = [(cx + rx * (1 + .10 * math.sin(3 * t + .5)) * math.cos(t), cy + ry * (1 + .10 * math.sin(2 * t + 1)) * math.sin(t))
            for t in (2 * math.pi * i / n for i in range(n))]
    B.poly("Pool", "e_spring", [P.p(a, b, .10) for a, b in ring])
    B.poly("Pool", "darkstone", [P.p(a, b, .035) for a, b in ring])
    rng = random.Random(5)
    items = []
    for i in range(n):
        a, b = ring[i]
        r = rng.uniform(.26, .48)
        q = P.p(a + (a - cx) * .05, b + (b - cy) * .07, .06)
        items.append((*q, r))
        if i % 3 == 0:
            q = P.p(a + (a - cx) * .17 + rng.uniform(-.2, .2), b + (b - cy) * .22, .04)
            items.append((*q, r * 1.35))
    rocks("E_onsen_rocks", items, M)
    P.box("e_path", -17, -13.6, -.3, 17, -1.6, .012)
    # 出水竹筒石台、灯笼
    P.box("darkstone", 4.6, -3.9, 0, 5.4, -3.2, .85); P.beam("timber", (4.9, -3.6, .92), (4.0, -4.6, .72), .09)
    for px, py in ((-12, -4.5), (10.5, -4.0), (9.5, -11.5), (-11, -11.0)):
        P.box("stone", px - .2, py - .2, 0, px + .2, py + .2, .5); P.box("e_lamp", px - .15, py - .15, .5, px + .15, py + .15, .8)
        P.hexa("stone", [(px - .32, py - .32, .8), (px + .32, py - .32, .8), (px + .32, py + .32, .8), (px - .32, py + .32, .8)],
               [(px - .08, py - .08, 1.02), (px + .08, py - .08, 1.02), (px + .08, py + .08, 1.02), (px - .08, py + .08, 1.02)])
    # 竹篱笆围在东西两侧
    for sx in (-17.2, 17.0):
        for i in range(70):
            yy = -13.4 + i * .2
            P.box("oak", sx, yy, -.2, sx + .06, yy + .15, 1.75)
        for zz in (.4, 1.4):
            P.box("walnut", sx + .06, -13.4, zz, sx + .11, .6, zz + .06)


def tea(B, T, M):
    x0, y0, x1, y1 = ep.TEA_FIELD
    rng = random.Random(9)
    V, F = [], []
    prof = [(-.62, .0), (-.60, .42), (-.40, .72), (0, .80), (.40, .72), (.60, .42), (.62, .0)]
    y = y0 + 1.2
    row = 0
    while y < y1 - .8:
        ph = rng.uniform(0, 6)
        for a, b in ((x0 + 1, -63.6), (-61.8, x1 - 1)):                          # 中间留一条采茶道
            n = int((b - a) / .8)
            base = len(V)
            for i in range(n + 1):
                xx = a + (b - a) * i / n
                yy = y + 1.1 * math.sin(xx * .055 + .4) + .06 * math.sin(xx * 1.9 + ph)
                k = (.72 if i in (0, n) else 1) * (1 + .07 * math.sin(xx * 1.3 + ph) + rng.uniform(-.04, .04))
                g = float(T.at(xx, yy))
                V += [(xx, yy + u * k, g - .15 + (v + .15) * k) for u, v in prof]
            m = len(prof)
            for i in range(n):
                for q in range(m - 1):
                    c = base + i * m + q
                    F.append((c, c + m, c + m + 1, c + 1))
            F.append(tuple(base + q for q in range(m)))
            F.append(tuple(base + n * m + q for q in reversed(range(m))))
        y += ep.TEA_ROW
        row += 1
    _mesh("E_tea_rows", V, F, [M["e_tea"]], smooth=True)
    leaves = int(1.0 * 60 * 55)                                                 # 垄面上支棱的嫩叶
    V, F = np.asarray(V), []
    nr = np.random.default_rng(12)
    m = len(prof)
    keep = np.flatnonzero((np.arange(len(V)) % m >= 1) & (np.arange(len(V)) % m <= 5) & (np.arange(len(V)) < len(V) - m))
    pick = nr.choice(keep, leaves * 60)
    t1, t2 = nr.random((2, len(pick), 1))
    nxt = np.minimum(pick + m, len(V) - 1)
    ok = np.hypot(*(V[nxt] - V[pick])[:, :2].T) < 1.2
    pick, nxt, t1, t2 = pick[ok], nxt[ok], t1[ok], t2[ok]
    side = np.where(pick % m < 5, pick + 1, pick)
    c = V[pick] + (V[nxt] - V[pick]) * t1 + (V[side] - V[pick]) * t2
    d = nr.normal(0, 1, (len(c), 3)); d[:, 2] = np.abs(d[:, 2]) + .5
    d /= np.linalg.norm(d, axis=1)[:, None]
    w = np.cross(d, nr.normal(0, 1, (len(c), 3))); w /= np.linalg.norm(w, axis=1)[:, None]
    L = nr.uniform(.05, .10, (len(c), 1))
    Q = np.stack([c, c + d * L * .5 + w * L * .28, c + d * L, c + d * L * .5 - w * L * .28], 1).reshape(-1, 3)
    _mesh("Leaf_tea", Q, np.arange(len(Q)).reshape(-1, 4), [M["e_leaf2"]])
    # 茶亭在坡顶
    px, py = -62.5, 4.0
    g = float(T.at(px, py))
    P = Place(B, px, py, g)
    P.box("stone", -3.4, -2.6, -.9, 3.4, 2.6, .18)
    P.box("oak", -3.1, -2.3, .18, 3.1, 2.3, .22)
    for sx in (-2.8, 2.8):
        for sy in (-2.0, 2.0):
            P.box("timber", sx - .09, sy - .09, .18, sx + .09, sy + .09, 2.7)
    P.box("timber", -2.95, 1.92, .22, 2.95, 2.08, 1.1)
    P.box("timber", -3.0, -2.1, 2.62, 3.0, -1.94, 2.78); P.box("timber", -3.0, 1.94, 2.62, 3.0, 2.1, 2.78)
    P.gable(-2.95, -2.1, 2.95, 2.1, 2.78, 1.25, .95)
    P.box("walnut", -.9, -.4, .55, .9, .4, .61); P.box("walnut", -.6, -.3, .22, .6, .3, .55)
    P.bench(0, 1.45, .22, L=4.4); P.bench(-1.0, -1.1, .22, L=1.6); P.bench(1.0, -1.1, .22, L=1.6)
    P.cyl("glow", 0, 0, 2.2, 2.5, .17, 16)


def tennis(B):
    _, x, y, w, d, z, _ = ep.FACILITIES["F07"]
    P = Place(B, x, y, z)
    P.box("e_courtout", -19.5, -18.5, -.3, 19.5, 18.5, .02)
    t = .05
    for cx in (-9.0, 9.0):
        P.box("e_court", cx - 5.485, -11.885, .015, cx + 5.485, 11.885, .026)

        def line(a, b, c, e):
            P.box("e_line", cx + a, b, .02, cx + c, e, .032)
        for sx in (-5.485, 5.435, -4.115, 4.065):
            line(sx, -11.885, sx + t, 11.885)
        for sy in (-11.885, 11.835):
            line(-5.435, sy, 5.435, sy + t)
        for sy in (-6.40, 6.35):
            line(-4.065, sy, 4.065, sy + t)
        line(-.025, -6.35, .025, 6.35)
        # 球网：网格用细条
        for i in range(74):
            P.box("metal", cx - 6.4 + i * .175, -.004, .06, cx - 6.392 + i * .175, .004, .93)
        for zz in np.arange(.10, .9, .16):
            P.box("metal", cx - 6.4, -.0045, zz, cx + 6.4, .0045, zz + .008)
        P.box("e_line", cx - 6.4, -.02, .92, cx + 6.4, .02, .98)
        for s in (-6.4, 6.4):
            P.cyl("metal", cx + s, 0, .02, 1.07, .045, 10)
    for sy in (-1.6, 1.6):
        P.bench(0, sy, .02, along_x=False, L=1.6)
    # 围网：立柱、横杆、竖丝；东侧留门
    H = 3.4
    edges = [((-19.4, -18.4), (19.4, -18.4)), ((-19.4, 18.4), (19.4, 18.4)), ((-19.4, -18.4), (-19.4, 18.4)),
             ((19.4, -18.4), (19.4, 9.0)), ((19.4, 11.0), (19.4, 18.4))]
    for (ax, ay), (bx, by) in edges:
        L = math.hypot(bx - ax, by - ay)
        n = round(L / 3.2)
        ux, uy = (bx - ax) / L, (by - ay) / L
        for i in range(n + 1):
            P.cyl("metal", ax + (bx - ax) * i / n, ay + (by - ay) * i / n, 0, H, .035, 8)
        for zz in (.08, 1.7, H - .05):
            P.box("metal", ax - .02 * abs(uy), ay - .02 * abs(ux), zz, bx + .02 * abs(uy), by + .02 * abs(ux), zz + .04)
        for i in range(int(L / .16)):
            q = (i + .5) * .16
            P.box("metal", ax + ux * q - .003, ay + uy * q - .003, .1, ax + ux * q + .003, ay + uy * q + .003, H - .05)
    for sx in (-19.9, 19.9):
        for sy in (-9, 9 if sx < 0 else 5):
            P.cyl("metal", sx, sy, -.3, 8.0, .08, 10)
            s = 1 if sx < 0 else -1
            P.box("metal", sx - .06, sy - .5, 7.9, sx + s * .9, sy + .5, 8.02)
            P.box("e_line", sx + s * .1, sy - .42, 7.87, sx + s * .85, sy + .42, 7.90)
    P.box("stone", 19.5, 8.6, -.3, 21, 14.6, .015)


def lookout(B, T):
    _, x, y, w, d, z, _ = ep.FACILITIES["F08"]
    P = Place(B, x, y, z)
    P.box("stone", -6, -5.2, -.4, 6, 5.5, .04)
    # 向南挑出的木平台，钢梁和斜撑
    P.box("deck", -5, -14, -.02, 5, -5.2, .10)
    for sx in (-4.6, 0, 4.6):
        P.box("metal", sx - .12, -13.9, -.42, sx + .12, -4.6, -.02)
        gx, gy = x + sx, y - 9.5
        P.beam("metal", (sx, -12.6, -.35), (sx, -9.0, float(T.at(gx, gy + .5)) - z - .4), .20)
        g2 = float(T.at(gx, gy - 1.5)) - z
        P.cyl("concrete", sx, -9.0, g2 - 1.0, min(float(T.at(gx, gy + .5)) - z + .25, -.44), .32, 14)
    P.rail([(-4.95, -5.3), (-4.95, -13.95), (4.95, -13.95), (4.95, -5.3)], .10)
    P.box("concrete", -5.4, 3.0, .04, 5.4, 3.35, 3.0)
    for sx in (-5.0, 5.0):
        P.box("timber", sx - .12, -3.2, .04, sx + .12, -2.96, 3.0)
    P.slab_roof(-5.2, -3.2, 5.2, 3.3, 3.0, .7, .3)
    P.bench(0, 2.4, .04, L=8.0)
    P.cyl("metal", 2.6, -12.6, .10, 1.15, .05, 10); P.beam("metal", (2.6, -12.9, 1.28), (2.6, -12.3, 1.18), .16)
    P.box("e_ceiling", -4.5, .4, 2.97, 4.5, .5, 2.995)


def garden(B, M, rng=random.Random(3)):
    _, x, y, w, d, z, _ = ep.FACILITIES["F09"]
    P = Place(B, x, y, z)
    P.box("gravel", -16.5, -13.5, -.3, 16.5, 13.5, .02)
    # 玻璃温室
    x0, x1, y0, y1, h, r = -13.5, .5, 2.0, 11.0, 2.7, 2.2
    P.box("plinth", x0 - .1, y0 - .1, 0, x1 + .1, y1 + .1, .06)
    ym = (y0 + y1) / 2
    for a, b in (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))):
        P.box("concrete", a[0] - .08, a[1] - .08, .06, b[0] + .08, b[1] + .08, .55)
    for yy in (y0, y1):
        P.glazing(x0, yy, x1, yy, .55, h, 1.4)
    for xx in (x0, x1):
        P.glazing(xx, y0, xx, y1, .55, h, 1.5)
    for ya in (y0, y1):
        P.hexa("glass", [(x0, ya, h + .02), (x1, ya, h + .02), (x1, ym, h + r), (x0, ym, h + r)],
               [(x0, ya, h + .035), (x1, ya, h + .035), (x1, ym, h + r + .015), (x0, ym, h + r + .015)])
        for i in range(11):
            xx = x0 + (x1 - x0) * i / 10
            P.beam("metal", (xx, ya, h + .03), (xx, ym, h + r + .02), .055)
    P.beam("metal", (x0 - .1, ym, h + r + .04), (x1 + .1, ym, h + r + .04), .10)
    plants = []
    for yy in (3.4, 6.5, 9.6):
        P.box("oak", x0 + .8, yy - .55, .06, x1 - .8, yy + .55, .72); P.box("e_soil", x0 + .86, yy - .49, .72, x1 - .86, yy + .49, .76)
        plants += [(x0 + 1.2 + i * .62, yy + rng.uniform(-.25, .25), .74, rng.uniform(.18, .34)) for i in range(19)]
    # 种植箱 2 × 4
    for i in range(4):
        for j in range(2):
            bx, by = -12.0 + i * 5.6, -10.4 + j * 5.0
            P.box("timber", bx - 1.9, by - .9, .02, bx + 1.9, by + .9, .55); P.box("e_soil", bx - 1.82, by - .82, .55, bx + 1.82, by + .82, .58)
            plants += [(bx - 1.55 + a * .52, by - .5 + b * .5, .56, rng.uniform(.16, .30)) for a in range(7) for b in range(3)]
    # 果树架：东侧
    P.box("lawn", 3.5, 1.2, -.3, 16.0, 13.2, .04)
    V, F, mi = [], [], []
    for a, b, c, r in plants:
        q = P.p(a, b, c)
        k = len(V)
        for m in range(26):
            t = rng.uniform(0, 6.28); e = rng.uniform(.15, 1.3); L = r * rng.uniform(.7, 1.25); wd = r * .32
            dx, dy, dz = math.cos(t) * math.cos(e), math.sin(t) * math.cos(e), math.sin(e)
            sx_, sy_ = -math.sin(t) * wd, math.cos(t) * wd
            i0 = len(V)
            V += [q, (q[0] + dx * L * .55 + sx_, q[1] + dy * L * .55 + sy_, q[2] + dz * L * .6), (q[0] + dx * L, q[1] + dy * L, q[2] + dz * L * .95),
                  (q[0] + dx * L * .55 - sx_, q[1] + dy * L * .55 - sy_, q[2] + dz * L * .6)]
            F.append((i0, i0 + 1, i0 + 2, i0 + 3))
    _mesh("E_crops", V, F, [M["e_leaf2"]])


def camp(B, M):
    _, x, y, w, d, z, _ = ep.FACILITIES["F10"]
    P = Place(B, x, y, z)
    P.cyl("e_path", 0, 0, -.3, .02, 6.2, 48)
    P.cyl("metal", 0, 0, .02, .30, .35, 24)
    P.cyl("metal", 0, 0, .30, .46, .85, 32)
    P.cyl("e_ember", 0, 0, .46, .475, .72, 28)
    for i in range(5):
        a = i * 1.256
        P.beam("bark", (math.cos(a) * .5, math.sin(a) * .5, .50), (-math.cos(a) * .15, -math.sin(a) * .15, .78), .11)
    n = 40
    for i in range(n):                                                            # 环形坐凳，留三个口
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        if i % 14 in (12, 13):
            continue
        pt = lambda r, a, zz: (r * math.cos(a), r * math.sin(a), zz)
        q = lambda zz, r0, r1: [pt(r0, a0, zz), pt(r1, a0, zz), pt(r1, a1, zz), pt(r0, a1, zz)]
        P.hexa("concrete", q(.0, 3.75, 4.25), q(.40, 3.75, 4.25)); P.hexa("oak", q(.402, 3.70, 4.32), q(.46, 3.70, 4.32))
    for a in (.4, 2.5, 1.5):
        P.bollard(6.0 * math.cos(a), 6.0 * math.sin(a))


def neighbor(B, x, y, z, ang, n):
    """邻居别墅：和主别墅同一套语言的简化版，正面朝南。"""
    P = Place(B, x, y, z, ang)
    if n % 2:
        P.o = P.p(0, 0, 0)
    m = -1 if n % 2 else 1
    X = lambda a, b: (min(a * m, b * m), max(a * m, b * m))
    P.box("stone", -13, -10, -.7, 13, 9.5, .05)
    a, b = X(-9, 9)
    P.box("floor", a, -2.6, .05, b, 6, .07)
    P.box("concrete", a, 5.7, .05, b, 6, 3.2)
    for xx in (a, b - .3):
        P.box("concrete", xx, -2.6, .05, xx + .3, 5.7, 3.2)
    P.glazing(a + .3, -2.55, b - .3, -2.55, .07, 3.2, 1.7)
    P.box("oak", a + .3, 1.5, .07, b - .3, 1.62, 3.2)
    P.box("concrete", a - .2, -3.4, 3.2, b + .2, 6.2, 3.55)
    a, b = X(-9, 4.5)
    P.box("concrete", a, 5.7, 3.55, b, 6, 6.5)
    P.box("timber", a, -2.6, 3.55, a + .3, 5.7, 6.5); P.box("timber", b - .3, -2.6, 3.55, b, 5.7, 6.5)
    P.box("oak", a + .3, 1.5, 3.55, b - .3, 1.62, 6.5)
    P.glazing(a + .3, -2.55, b - .3, -2.55, 3.55, 6.5, 1.65)
    P.slab_roof(a, -2.6, b, 6, 6.5, 1.2, .36)
    P.box("e_ceiling", a + 1, -.6, 6.46, b - 1, -.5, 6.485); P.box("e_ceiling", -7, -.6, 3.16, 7, -.5, 3.185)
    # 二层窗带（北立面）和入户门
    for i in range(4):
        q = a + 1.6 + i * 3.0
        P.box("blackglass", q, 5.99, 5.2, q + 1.8, 6.03, 6.1); P.box("metal", q - .05, 5.98, 5.12, q + 1.85, 6.05, 5.2)
    P.box("walnut", 2.0, 5.99, .07, 3.3, 6.05, 2.5); P.box("metal", .9, 5.98, 2.6, 4.4, 7.6, 2.75)
    P.box("deck", -9, -9.4, -.2, 9, -2.6, .062)
    P.box("water", -5, -8.4, -.1, 5, -5.2, .068)
    for r in ((-5.3, -8.7, 5.3, -8.4), (-5.3, -5.2, 5.3, -4.9), (-5.3, -8.4, -5, -5.2), (5, -8.4, 5.3, -5.2)):
        P.box("coping", r[0], r[1], 0, r[2], r[3], .09)
    P.box("hedge", -13, -11.2, -.5, 13, -10.1, .75)


# ----------------------------------------------------------------------------
# 树
# ----------------------------------------------------------------------------
def _tube(V, F, I, path, radii, n, mat):
    base = len(V)
    for i, (p, r) in enumerate(zip(path, radii)):
        p = Vector(p)
        t = (Vector(path[min(i + 1, len(path) - 1)]) - Vector(path[max(i - 1, 0)])).normalized()
        u = t.orthogonal().normalized()
        v = t.cross(u)
        for k in range(n):
            a = 2 * math.pi * k / n
            V.append(tuple(p + (u * math.cos(a) + v * math.sin(a)) * r))
    for i in range(len(path) - 1):
        for k in range(n):
            q = (k + 1) % n
            F.append((base + i * n + k, base + i * n + q, base + (i + 1) * n + q, base + (i + 1) * n + k)); I.append(mat)


def broadleaf(seed, h, spread, leaves, leaf, blobs=26, low=.30):
    """阔叶树：主干、分枝，叶子贴着一团团树冠表面长。"""
    rng = random.Random(seed)
    V, F, I = [], [], []
    lean = (rng.uniform(-.3, .3), rng.uniform(-.3, .3))
    trunk = [(lean[0] * t * t, lean[1] * t * t, h * .72 * t) for t in (0, .12, .35, .6, .8, 1)]
    r0 = h * .024
    _tube(V, F, I, trunk, [r0 * 1.5, r0, r0 * .85, r0 * .6, r0 * .4, r0 * .15], 7, 1)
    C = []
    for i in range(blobs):
        t = (i + .5) / blobs
        zc = h * (low + (1 - low) * (t ** .8)) - h * .06
        env = math.sin(math.pi * min(.97, .22 + .74 * t)) ** .7
        a = i * 2.399 + rng.uniform(-.4, .4)
        rr = spread * env * math.sqrt(rng.uniform(.18, .8))
        C.append((Vector((rr * math.cos(a), rr * math.sin(a), zc)), spread * rng.uniform(.30, .46)))
    for c, r in C[::2]:
        b = Vector(trunk[2]).lerp(Vector(trunk[4]), min(1, max(0, (c.z / h - .3) * 1.3)))
        mid = b.lerp(c, .5) + Vector((0, 0, -.05 * h))
        _tube(V, F, I, [b, mid, c], [r0 * .42, r0 * .25, r0 * .08], 5, 1)
    top = Vector((0, 0, h * .55))
    for i in range(leaves):
        c, r = C[rng.randrange(blobs)]
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(.25, 1))).normalized()
        p = c + Vector((d.x, d.y, d.z * .78)) * r * rng.uniform(.72, 1.05)
        nrm = (d + Vector((rng.gauss(0, .45), rng.gauss(0, .45), rng.gauss(.3, .45)))).normalized()
        u = nrm.orthogonal().normalized()
        u.rotate(__import__("mathutils").Quaternion(nrm, rng.uniform(0, 6.28)))
        v = nrm.cross(u)
        s = leaf * rng.uniform(.7, 1.3)
        k = len(V)
        V += [tuple(p - u * s), tuple(p + v * s * .52 - nrm * s * .12), tuple(p + u * s), tuple(p - v * s * .52 - nrm * s * .12)]
        F.append((k, k + 1, k + 2, k + 3)); I.append(0)
    return V, F, I


def conifer(seed, h, spread, whorls, per, segs=5):
    """针叶树：一层层下垂的枝条，每根枝条两侧是成排的针叶片。"""
    rng = random.Random(seed)
    V, F, I = [], [], []
    r0 = h * .013
    _tube(V, F, I, [(0, 0, 0), (0, 0, h * .4), (0, 0, h * .8), (0, 0, h)], [r0 * 1.4, r0, r0 * .5, r0 * .08], 7, 1)
    for w in range(whorls):
        t = w / (whorls - 1)
        z = h * (.13 + .85 * t)
        L = spread * ((1 - t) ** .85 * .97 + .045) * rng.uniform(.88, 1.08)
        n = max(4, round(per * (1 - t * .55)))
        for b in range(n):
            a = 2 * math.pi * (b + rng.uniform(-.3, .3)) / n + w * 1.1
            l = L * rng.uniform(.75, 1.1)
            d, q = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            up = .10 + .35 * t
            pt = lambda s: Vector((0, 0, z + l * (up * s - .50 * s * s + .16 * s ** 4))) + d * l * s
            for k in range(segs):
                s0, s1 = .10 + .90 * k / segs, .10 + .90 * (k + 1.25) / segs
                p0, p1 = pt(s0), pt(min(s1, 1.04))
                wid = l * .27 * (1 - .72 * s0) + .05
                for sg in (-1, 1):
                    dr = Vector((0, 0, -wid * rng.uniform(.25, .55)))
                    i0 = len(V)
                    V += [tuple(p0), tuple(p1), tuple(p1 + q * sg * wid * .55 + d * l * .07 + dr * .8), tuple(p0 + q * sg * wid + d * l * .10 + dr)]
                    F.append((i0, i0 + 1, i0 + 2, i0 + 3) if sg < 0 else (i0, i0 + 3, i0 + 2, i0 + 1)); I.append(0)
    return V, F, I


def shrub(seed, r, leaves, leaf):
    rng = random.Random(seed)
    V, F, I = [], [], []
    C = [(Vector((rng.uniform(-.5, .5) * r, rng.uniform(-.5, .5) * r, r * rng.uniform(.3, .6))), r * rng.uniform(.4, .6)) for _ in range(6)]
    for i in range(leaves):
        c, q = rng.choice(C)
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), abs(rng.gauss(.2, 1)))).normalized()
        p = c + d * q * rng.uniform(.7, 1.05)
        n = (d + Vector((rng.gauss(0, .5), rng.gauss(0, .5), rng.gauss(.2, .5)))).normalized()
        u = n.orthogonal().normalized(); v = n.cross(u); s = leaf * rng.uniform(.7, 1.3); k = len(V)
        V += [tuple(p - u * s), tuple(p + v * s * .5), tuple(p + u * s), tuple(p - v * s * .5)]
        F.append((k, k + 1, k + 2, k + 3)); I.append(0)
    return V, F, I


def tree_meshes(M, lite=False):
    """8 种树。lite 是网页用的低面数版，外形相同，叶片少而大。"""
    k = .14 if lite else 1.0
    g = 2.6 if lite else 1.0
    n = lambda v: max(12, int(v * k))
    spec = [
        (broadleaf(11, 10.5, 3.7, n(5200), .19 * g), "e_leaf"), (broadleaf(23, 12.5, 4.1, n(6000), .20 * g, 30), "e_leaf"),
        (broadleaf(37, 8.6, 3.5, n(4300), .18 * g, 22, .24), "e_leaf2"),
        (conifer(5, 15.5, 2.9, 19 if lite else 30, 8 if lite else 13, 2 if lite else 5), "e_needle"),
        (conifer(6, 18.5, 3.2, 21 if lite else 34, 8 if lite else 13, 2 if lite else 5), "e_needle"),
        (conifer(8, 12.0, 2.7, 16 if lite else 24, 8 if lite else 12, 2 if lite else 5), "e_needle"),
        (broadleaf(51, 5.2, 2.7, n(3600), .13 * g, 18, .34), "e_maple"), (shrub(4, .9, n(900), .085 * g), "e_leaf2"),
    ]
    out = []
    for name, ((V, F, I), leaf) in zip(TREE_NAMES, spec):
        ob = _mesh(("T_" if not lite else "TL_") + name, V, F, [M[leaf], M["e_bark"]], I, coll=None)
        out.append(ob)
    return out


def plant_trees(T, M):
    """每种树一个"发生器"网格：一个小方片就是一棵树，方片大小是缩放、朝向是转角。"""
    A = ep.trees(T)
    STATE["trees"] = A
    protos = tree_meshes(M)
    for k, pr in enumerate(protos):
        S = A[A[:, 0] == k]
        if not len(S):
            continue
        instancer("Forest_" + TREE_NAMES[k], S[:, 1:6], pr, "Forest")


def instancer(name, S, proto, coll):
    """S = x, y, z, 缩放, 转角；每行一个小方片，proto 实例到方片上。"""
    c, s, h = np.cos(S[:, 4]), np.sin(S[:, 4]), S[:, 3] / 2
    q = [np.c_[S[:, 0] + (u * c - v * s) * h, S[:, 1] + (u * s + v * c) * h, S[:, 2]] for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    V = np.stack(q, 1).reshape(-1, 3)
    ob = _mesh(name, V, np.arange(len(V)).reshape(-1, 4), [], coll=coll)
    ob.instance_type = "FACES"
    ob.use_instance_faces_scale = True
    ob.instance_faces_scale = 1.0
    ob.show_instancer_for_render = ob.show_instancer_for_viewport = False
    _coll(coll).objects.link(proto)
    proto.parent = ob


def plant_grass(T, M):
    rng = random.Random(21)
    V, F = [], []
    for _ in range(46):
        a, r = rng.uniform(0, 6.28), .34 * math.sqrt(rng.random())
        x, y, h = r * math.cos(a), r * math.sin(a), rng.uniform(.10, .30)
        b = rng.uniform(0, 6.28)
        dx, dy, w = math.cos(b) * h * .45, math.sin(b) * h * .45, .009
        sx, sy = -math.sin(b) * w, math.cos(b) * w
        k = len(V)
        V += [(x - sx, y - sy, 0), (x + sx, y + sy, 0), (x + dx * .35 + sx * .8, y + dy * .35 + sy * .8, h * .62),
              (x + dx * .35 - sx * .8, y + dy * .35 - sy * .8, h * .62), (x + dx, y + dy, h)]
        F += [(k, k + 1, k + 2, k + 3), (k + 3, k + 2, k + 4)]
    instancer("Meadow", ep.grass(T), _mesh("T_草丛", V, F, [M["e_grass"]], coll=None), "Forest")


def shore_details(T, M):
    """湖岸石头和草坡上的草丛。"""
    rng = np.random.default_rng(8)
    items = []
    while len(items) < 420:
        a = rng.uniform(0, 2 * math.pi)
        r = float(ep.shore_radius(np.array(a))) + rng.normal(.2, 1.6)
        x, y = ep.LAKE[0] + r * math.cos(a), ep.LAKE[1] + r * math.sin(a)
        if abs(x - ep.FACILITIES["F04"][1]) < 3.2:
            continue
        items.append((x, y, float(T.at(x, y)) + .05, float(rng.gamma(2.2, .20)) + .14))
    rocks("E_shore_rocks", items, M)


# ----------------------------------------------------------------------------
# 总装
# ----------------------------------------------------------------------------
def build_all(mats):
    from build_villa import Builder
    errs = ep.check()
    if errs:
        raise SystemExit("\n".join(errs))
    M = make_materials(mats)
    T = ep.Terrain()
    STATE["T"], STATE["M"] = T, M
    build_terrain(T, M)
    build_lake(M)
    build_roads(T, M)
    B = Builder()
    frontage(B)
    road_furniture(T, B)
    gatehouse(B)
    clubhouse(B, T)
    parking(B, [o for o in bpy.data.objects if o.name.startswith("V-0")])
    pier(B, T)
    onsen(B, T, M)
    tea(B, T, M)
    tennis(B)
    lookout(B, T)
    garden(B, M)
    camp(B, M)
    for n, (x, y, z, a) in enumerate(ep.NEIGHBORS):
        neighbor(B, x, y, z, a, n)
    B.parts = {("E_" + g, m): v for (g, m), v in B.parts.items()}
    B.commit(M)
    shore_details(T, M)
    plant_trees(T, M)
    plant_grass(T, M)
    return T


# ----------------------------------------------------------------------------
# 网页导出
# ----------------------------------------------------------------------------
def _b64(a):
    import base64
    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()


def export_web(out_dir):
    """estate.glb：道路、设施和低面数树。地形、树木位置压成整数数组放进返回的字典。"""
    T, M = STATE["T"], STATE["M"]
    skip = ("E_terrain", "E_lake", "E_shore_rocks", "E_car")
    temp = tree_meshes(M, lite=True)
    for o in temp:
        bpy.context.scene.collection.objects.link(o)
    rng = np.random.default_rng(8)
    items = []
    for a in rng.uniform(0, 2 * math.pi, 150):
        r = float(ep.shore_radius(np.array(a))) + rng.normal(.2, 1.4)
        x, y = ep.LAKE[0] + r * math.cos(a), ep.LAKE[1] + r * math.sin(a)
        if abs(x - ep.FACILITIES["F04"][1]) > 3.2:
            items.append((x, y, float(T.at(x, y)) + .05, float(rng.gamma(2.2, .22)) + .2))
    rocks("E_web_rocks", items, M)
    temp.append(bpy.data.objects["E_web_rocks"])
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        o.select_set(o.type == "MESH" and o.name.startswith(("E_", "TL_")) and not o.name.startswith(skip))
    path = os.path.join(out_dir, "estate.glb")
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_yup=True, export_cameras=False, export_lights=False,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT", export_vertex_color="NONE")
    print("已导出", path, f"{os.path.getsize(path) / 1e6:.1f} MB")
    for o in temp:
        bpy.data.objects.remove(o)

    z0, dz = float(T.Z.min()), float(np.ptp(T.Z)) / 65535
    c = np.clip(T.colors(), 0, 1)
    srgb = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
    A = STATE["trees"]
    G = ep.grass(T)
    th = np.linspace(0, 2 * math.pi, 180, endpoint=False)
    r = ep.shore_radius(th)
    nodes, edges = ep.nav(T)
    cars = [{"src": o.data.name, "p": list(o.location), "r": o.rotation_euler.z} for o in bpy.data.objects if o.name.startswith("E_car")]
    R = lambda v: [round(float(q), 3) for q in v]
    return {
        "xs": R(T.xs), "ys": R(T.ys), "z0": z0, "dz": dz, "z": _b64(np.round((T.Z - z0) / dz).astype("<u2")), "c": _b64(np.round(srgb * 255).astype("u1")),
        "tree_names": TREE_NAMES,
        "trees": {"n": len(A), "k": _b64(A[:, 0].astype("u1")), "xy": _b64(np.round(A[:, 1:3] * 20).astype("<i2") if np.abs(A[:, 1:3]).max() < 1638 else np.round(A[:, 1:3] * 10).astype("<i2")),
                  "q": 20 if np.abs(A[:, 1:3]).max() < 1638 else 10, "s": _b64(np.round(A[:, 4] * 100).astype("u1")), "r": _b64((A[:, 5] / 6.2832 * 255).astype("u1"))},
        "grass": {"n": len(G), "xy": _b64(np.round(G[:, :2] * 100).astype("<i2")), "s": _b64(np.round(G[:, 3] * 100).astype("u1"))},
        "lake_z": ep.LAKE_Z, "shore": [R((ep.LAKE[0] + q * math.cos(t), ep.LAKE[1] + q * math.sin(t))) for q, t in zip(r, th)],
        "paths": [{"w": w, "m": m, "p": [R(q) for q in line[::4, :2]] + [R(line[-1, :2])]} for _, line, w, m in T.paths],
        "facilities": [{"id": k, "name": f[0], "at": R(f[1:3]), "size": R(f[3:5]), "note": f[6]} for k, f in ep.FACILITIES.items()],
        "tea": list(ep.TEA_FIELD), "neighbors": [R(q[:2]) for q in ep.NEIGHBORS], "walls": [R(w) for w in ep.walls()], "cars": cars,
        "nav": {"nodes": [{"id": n[0], "level": "1F", "pos": R(n[1:3]), "z": round(float(n[3]), 3), "name": n[4], "look": n[5]} for n in nodes],
                "edges": [list(e) for e in edges]},
        "tour": [{"node": k, "title": ep.FACILITIES[k][0], "text": ep.FACILITIES[k][6] + "。"} for k in ep.TOUR_ORDER],
    }

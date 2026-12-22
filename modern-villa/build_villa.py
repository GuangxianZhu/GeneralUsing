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
sys.path.insert(0, HERE)
import villa_plan as vp  # noqa: E402
import villa_interior  # noqa: E402
import villa_soft  # noqa: E402
import villa_estate  # noqa: E402
import villa_placeholders  # noqa: E402
import export_web  # noqa: E402

WALL_T = 0.30      # 外墙厚
SLAB_T = 0.30      # 楼板厚
EPS = 0.02         # 楼板从外墙面内缩，避免共面闪烁
LINING_T = 0.03    # 外墙内侧饰面层厚（算在墙厚里）
ROOF_Z = vp.FLOOR_Z["2F"] + vp.FLOOR_HEIGHT["2F"]   # 6.5
VOID = next(r for r in vp.ROOMS["1F"] if "客厅" in r[0])[1:]          # 通高玻璃的范围按一层客厅算


def _box_uv(mesh, origin=(0.0, 0.0, 0.0)):
    """按面的朝向做盒式投影贴图坐标，单位是米（网页端的贴图靠它平铺）。"""
    uv = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            x, y, z = v.x + origin[0], v.y + origin[1], v.z + origin[2]
            if az >= ax and az >= ay:
                uv.data[li].uv = (x, y)
            elif ax >= ay:
                uv.data[li].uv = (y, z)
            else:
                uv.data[li].uv = (x, z)


# ----------------------------------------------------------------------------
# 网格收集器：所有方盒按 (分组, 材质) 攒起来，最后每组生成一个物体
# ----------------------------------------------------------------------------
class Builder:
    def __init__(self):
        self.parts = {}
        self.doors = []

    def door(self, name, parts, hinge, kind="swing", level="1F"):
        """单独成物体的门，原点在门轴上（网页里要能开合）。parts = [(材质, (x0, y0, z0, x1, y1, z1)), ...]"""
        self.doors.append({"name": name, "parts": parts, "hinge": hinge, "kind": kind, "level": level})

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

    def hexa(self, group, mat, bottom, top):
        """任意六面体：bottom、top 各 4 个点，顺序一致。"""
        verts, faces = self._part(group, mat)
        n = len(verts)
        verts += list(bottom) + list(top)
        faces += [(n, n + 3, n + 2, n + 1), (n + 4, n + 5, n + 6, n + 7),
                  (n, n + 1, n + 5, n + 4), (n + 1, n + 2, n + 6, n + 5),
                  (n + 2, n + 3, n + 7, n + 6), (n + 3, n, n + 4, n + 7)]

    def cyl(self, group, mat, cx, cy, z0, z1, r, n=24):
        verts, faces = self._part(group, mat)
        b = len(verts)
        for z in (z0, z1):
            for i in range(n):
                a = 2 * math.pi * i / n
                verts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
        faces.append(tuple(b + i for i in reversed(range(n))))
        faces.append(tuple(b + n + i for i in range(n)))
        for i in range(n):
            j = (i + 1) % n
            faces.append((b + i, b + j, b + n + j, b + n + i))

    def poly(self, group, mat, pts):
        verts, faces = self._part(group, mat)
        n = len(verts)
        verts += list(pts)
        faces.append(tuple(range(n, n + len(pts))))

    def commit(self, materials):
        coll = bpy.data.collections.new("Doors")
        bpy.context.scene.collection.children.link(coll)
        for d in self.doors:
            hx, hy = d["hinge"]
            sub = Builder()
            for mat, b in d["parts"]:
                sub.box("d", mat, b[0] - hx, b[1] - hy, b[2], b[3] - hx, b[4] - hy, b[5])
            verts, faces, slots, mats_used = [], [], [], []
            for (_, mat), (v, f) in sub.parts.items():
                off = len(verts)
                verts += v
                faces += [tuple(i + off for i in face) for face in f]
                slots += [len(mats_used)] * len(f)
                mats_used.append(mat)
            mesh = bpy.data.meshes.new(d["name"])
            mesh.from_pydata(verts, [], faces)
            for mat in mats_used:
                mesh.materials.append(materials[mat])
            for poly, slot in zip(mesh.polygons, slots):
                poly.material_index = slot
            mesh.update()
            _box_uv(mesh, (hx, hy, 0.0))
            obj = bpy.data.objects.new(d["name"], mesh)
            obj.location = (hx, hy, 0.0)
            coll.objects.link(obj)
        for (group, mat), (verts, faces) in self.parts.items():
            mesh = bpy.data.meshes.new(f"{group}_{mat}")
            mesh.from_pydata(verts, [], faces)
            mesh.materials.append(materials[mat])
            mesh.update()
            _box_uv(mesh)
            obj = bpy.data.objects.new(f"{group}_{mat}", mesh)
            coll = bpy.data.collections.get(group)
            if coll is None:
                coll = bpy.data.collections.new(group)
                bpy.context.scene.collection.children.link(coll)
            coll.objects.link(obj)
            if group in ("Soft", "SanitarySoft"):                       # 软包家具：倒圆角 + 平滑着色
                mod = obj.modifiers.new("Bevel", "BEVEL")
                mod.width = 0.03
                mod.segments = 4
                for poly in mesh.polygons:
                    poly.use_smooth = True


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


def _math(nt, op, a, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _formwork(nt, bsdf, panel_w=1.8, panel_h=0.825, floor=False, holes=True, joint_w=0.007, dark=0.5):
    """清水混凝土模板分缝 + 拉杆孔。只作用在竖直面上；分缝高度对齐楼层线（3.3 / 4）。"""
    color = bsdf.inputs["Base Color"].links[0].from_socket
    normal = bsdf.inputs["Normal"].links[0].from_socket if bsdf.inputs["Normal"].links else None
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sn = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sn.inputs[0])
    x, y, z = sp.outputs[0], sp.outputs[1], sp.outputs[2]
    facing_x = _math(nt, "GREATER_THAN", _math(nt, "ABSOLUTE", sn.outputs[0]), 0.5)
    u = _math(nt, "ADD", x, _math(nt, "MULTIPLY", facing_x, _math(nt, "SUBTRACT", y, x)))
    vertical = _math(nt, "LESS_THAN", _math(nt, "ABSOLUTE", sn.outputs[2]), 0.5)
    if floor:                                  # 地砖：只在水平面上按 x、y 分缝，不要拉杆孔
        u, z = x, y
        vertical = _math(nt, "GREATER_THAN", _math(nt, "ABSOLUTE", sn.outputs[2]), 0.5)

    def near(coord, period, offset):          # 到最近一条网格线的距离（米）
        t = _math(nt, "FRACT", _math(nt, "DIVIDE", _math(nt, "SUBTRACT", coord, offset), period))
        return _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 0.5, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", t, 0.5))), period)

    joint = _math(nt, "MAXIMUM", _math(nt, "LESS_THAN", near(u, panel_w, 0.0), joint_w),
                  _math(nt, "LESS_THAN", near(z, panel_h, 0.0), joint_w))
    hu, hv = near(u, panel_w / 3, panel_w / 6), near(z, panel_h / 2, panel_h / 4)
    dist = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", hu, hu), _math(nt, "MULTIPLY", hv, hv)))
    hole_mask = _math(nt, "LESS_THAN", dist, 0.018 if (holes and not floor) else -1.0)
    mask = _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", joint, hole_mask), vertical)

    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    nt.links.new(color, hsv.inputs["Color"])
    nt.links.new(_math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", mask, dark)), hsv.inputs["Value"])
    nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 1.0
    bp.inputs["Distance"].default_value = 0.01
    nt.links.new(_math(nt, "SUBTRACT", 1.0, mask), bp.inputs["Height"])
    if normal is not None:
        nt.links.new(normal, bp.inputs["Normal"])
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
    _noise_color(nt, b, (0.29, 0.29, 0.28), (0.37, 0.36, 0.35), 0.7, bump=0.2, bump_scale=90, detail=12)
    _formwork(nt, b)
    b.inputs["Roughness"].default_value = 0.7
    M["concrete"] = m

    m, nt, b, o = _new_mat("深灰石材勒脚")
    _noise_color(nt, b, (0.07, 0.07, 0.075), (0.12, 0.12, 0.125), 6.0, bump=0.15, bump_scale=60)
    b.inputs["Roughness"].default_value = 0.55
    M["plinth"] = m

    m, nt, b, o = _new_mat("绿篱")
    _noise_color(nt, b, (0.02, 0.07, 0.015), (0.06, 0.15, 0.03), 30.0, bump=1.0, bump_scale=90, detail=10)
    b.inputs["Roughness"].default_value = 0.8
    M["hedge"] = m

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

    m, nt, b, o = _new_mat("浅白橡木地板")
    _noise_color(nt, b, (0.50, 0.42, 0.32), (0.64, 0.56, 0.45), 2.5, stretch=(0.4, 8, 8))
    b.inputs["Roughness"].default_value = 0.5
    M["floor"] = m

    m, nt, b, o = _new_mat("橡木饰面")                 # 室内墙面木饰面：竖纹，0.6 m 一道自然分缝
    _noise_color(nt, b, (0.44, 0.31, 0.19), (0.58, 0.43, 0.28), 3.0, stretch=(12, 12, 0.5),
                 bump=0.15, bump_scale=6)
    _formwork(nt, b, panel_w=0.6, panel_h=50.0, holes=False, joint_w=0.003, dark=0.55)
    b.inputs["Roughness"].default_value = 0.5
    M["oak"] = m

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
    tc = nt.nodes.new("ShaderNodeTexCoord")              # 轻微的玻璃不平整，让反射有变化
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.35
    nz.inputs["Detail"].default_value = 1.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.03
    bp.inputs["Distance"].default_value = 0.2
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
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
    _noise_color(nt, b, (0.045, 0.085, 0.02), (0.09, 0.14, 0.035), 0.8, bump=0.6, bump_scale=300, detail=10)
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

    m, nt, b, o = _new_mat("围墙混凝土")          # 带横向模板纹
    _noise_color(nt, b, (0.27, 0.27, 0.26), (0.40, 0.39, 0.37), 1.2)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "Z"
    wv.inputs["Scale"].default_value = 1.6
    wv.inputs["Distortion"].default_value = 0.3
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.5
    bp.inputs["Distance"].default_value = 0.03
    nt.links.new(wv.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.75
    M["concrete_board"] = m

    m, nt, b, o = _new_mat("屋面碎石")
    _noise_color(nt, b, (0.20, 0.19, 0.18), (0.38, 0.36, 0.34), 60.0, bump=0.8, bump_scale=120)
    b.inputs["Roughness"].default_value = 0.9
    M["gravel"] = m

    m, nt, b, o = _new_mat("浅色压顶石")
    _noise_color(nt, b, (0.62, 0.60, 0.56), (0.74, 0.72, 0.68), 5.0, bump=0.1, bump_scale=50)
    b.inputs["Roughness"].default_value = 0.5
    M["coping"] = m

    m, nt, b, o = _new_mat("布艺")
    _noise_color(nt, b, (0.55, 0.52, 0.47), (0.66, 0.63, 0.58), 40.0, bump=0.4, bump_scale=400)
    b.inputs["Roughness"].default_value = 0.9
    M["fabric"] = m

    m, nt, b, o = _new_mat("皮革")
    _noise_color(nt, b, (0.36, 0.17, 0.07), (0.46, 0.24, 0.11), 6.0, bump=0.15, bump_scale=250)
    b.inputs["Roughness"].default_value = 0.45
    M["leather"] = m

    m, nt, b, o = _new_mat("地毯")
    _noise_color(nt, b, (0.60, 0.57, 0.50), (0.74, 0.71, 0.64), 25.0, bump=0.8, bump_scale=500)
    b.inputs["Roughness"].default_value = 1.0
    M["rug"] = m

    m, nt, b, o = _new_mat("胡桃木")
    _noise_color(nt, b, (0.14, 0.07, 0.035), (0.27, 0.15, 0.08), 3.0, stretch=(1.2, 12, 12))
    b.inputs["Roughness"].default_value = 0.35
    M["walnut"] = m

    m, nt, b, o = _new_mat("灯罩")
    b.inputs["Base Color"].default_value = (1.0, 0.85, 0.65, 1)
    b.inputs["Emission Color"].default_value = (1.0, 0.72, 0.42, 1)
    b.inputs["Emission Strength"].default_value = 12.0
    M["glow"] = m

    m, nt, b, o = _new_mat("陶盆")
    b.inputs["Base Color"].default_value = (0.09, 0.09, 0.085, 1)
    b.inputs["Roughness"].default_value = 0.6
    M["pot"] = m

    m, nt, b, o = _new_mat("盆土")
    b.inputs["Base Color"].default_value = (0.03, 0.02, 0.015, 1)
    M["soil"] = m

    m, nt, b, o = _new_mat("枝干")
    b.inputs["Base Color"].default_value = (0.12, 0.08, 0.05, 1)
    M["bark"] = m

    m, nt, b, o = _new_mat("叶片")
    _noise_color(nt, b, (0.03, 0.10, 0.02), (0.07, 0.20, 0.04), 8.0)
    b.inputs["Roughness"].default_value = 0.4
    M["leaf"] = m

    m, nt, b, o = _new_mat("柜体内侧")
    b.inputs["Base Color"].default_value = (0.05, 0.03, 0.02, 1)
    b.inputs["Roughness"].default_value = 0.6
    M["carcass"] = m

    m, nt, b, o = _new_mat("白色烤漆")
    b.inputs["Base Color"].default_value = (0.82, 0.82, 0.80, 1)
    b.inputs["Roughness"].default_value = 0.35
    M["lacquer"] = m

    m, nt, b, o = _new_mat("白瓷")
    b.inputs["Base Color"].default_value = (0.92, 0.92, 0.91, 1)
    b.inputs["Roughness"].default_value = 0.08
    M["ceramic"] = m

    m, nt, b, o = _new_mat("镜面")
    b.inputs["Base Color"].default_value = (0.9, 0.9, 0.9, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.02
    M["mirror"] = m

    m, nt, b, o = _new_mat("黑玻璃")
    b.inputs["Base Color"].default_value = (0.01, 0.01, 0.012, 1)
    b.inputs["Roughness"].default_value = 0.05
    M["blackglass"] = m

    m, nt, b, o = _new_mat("投影幕")
    b.inputs["Base Color"].default_value = (0.85, 0.85, 0.85, 1)
    b.inputs["Roughness"].default_value = 0.9
    M["screen"] = m

    m, nt, b, o = _new_mat("石材地砖")
    _noise_color(nt, b, (0.55, 0.53, 0.50), (0.66, 0.64, 0.60), 2.0)
    _formwork(nt, b, panel_w=1.2, panel_h=1.2, floor=True)
    b.inputs["Roughness"].default_value = 0.3
    M["tile"] = m

    m, nt, b, o = _new_mat("车库地坪")
    _noise_color(nt, b, (0.20, 0.21, 0.22), (0.27, 0.28, 0.29), 1.5)
    b.inputs["Roughness"].default_value = 0.2
    M["epoxy"] = m

    m, nt, b, o = _new_mat("橡胶地垫")
    _noise_color(nt, b, (0.03, 0.03, 0.03), (0.06, 0.06, 0.06), 80.0, bump=0.3, bump_scale=300)
    b.inputs["Roughness"].default_value = 0.8
    M["rubber"] = m

    m, nt, b, o = _new_mat("深色地毯")
    _noise_color(nt, b, (0.035, 0.04, 0.06), (0.06, 0.07, 0.10), 60.0, bump=0.8, bump_scale=500)
    b.inputs["Roughness"].default_value = 1.0
    M["carpet"] = m

    m, nt, b, o = _new_mat("榻榻米")
    _noise_color(nt, b, (0.50, 0.50, 0.28), (0.62, 0.61, 0.36), 6.0, stretch=(1, 60, 1), bump=0.3, bump_scale=40)
    b.inputs["Roughness"].default_value = 0.8
    M["tatami"] = m

    m, nt, b, o = _new_mat("床品")
    _noise_color(nt, b, (0.78, 0.76, 0.72), (0.86, 0.84, 0.80), 30.0, bump=0.3, bump_scale=300)
    b.inputs["Roughness"].default_value = 0.9
    M["linen"] = m

    m, nt, b, o = _new_mat("筒灯")
    b.inputs["Base Color"].default_value = (1.0, 0.9, 0.78, 1)
    b.inputs["Emission Color"].default_value = (1.0, 0.82, 0.62, 1)
    b.inputs["Emission Strength"].default_value = 250.0
    M["downlight"] = m

    m, nt, b, o = _new_mat("条形灯")
    b.inputs["Base Color"].default_value = (1.0, 0.95, 0.88, 1)
    b.inputs["Emission Color"].default_value = (1.0, 0.92, 0.82, 1)
    b.inputs["Emission Strength"].default_value = 50.0
    M["striplight"] = m

    m, nt, b, o = _new_mat("暖白涂料")
    b.inputs["Base Color"].default_value = (0.87, 0.85, 0.80, 1)
    b.inputs["Roughness"].default_value = 0.85
    M["plaster"] = m

    m, nt, b, o = _new_mat("米灰石材墙面")             # 卫生间墙面大板：1.2 × 2.4 m 细缝
    _noise_color(nt, b, (0.60, 0.57, 0.51), (0.72, 0.69, 0.63), 1.2, detail=10.0)
    _formwork(nt, b, panel_w=1.2, panel_h=2.4, holes=False, joint_w=0.002, dark=0.35)
    b.inputs["Roughness"].default_value = 0.4
    M["stonewall"] = m

    m, nt, b, o = _new_mat("米灰石材地面")             # 同色系哑光
    _noise_color(nt, b, (0.56, 0.53, 0.48), (0.67, 0.64, 0.58), 1.2, detail=10.0)
    _formwork(nt, b, panel_w=1.2, panel_h=0.6, floor=True, joint_w=0.002, dark=0.35)
    b.inputs["Roughness"].default_value = 0.65
    M["stonefloor"] = m

    m, nt, b, o = _new_mat("深色天然石材")
    _noise_color(nt, b, (0.05, 0.05, 0.05), (0.12, 0.11, 0.10), 2.0, detail=10.0)
    b.inputs["Roughness"].default_value = 0.3
    M["darkstone"] = m

    m, nt, b, o = _new_mat("间接灯带")                 # 藏在柜底、床头、镜后的暖光
    b.inputs["Base Color"].default_value = (1.0, 0.86, 0.68, 1)
    b.inputs["Emission Color"].default_value = (1.0, 0.70, 0.42, 1)
    b.inputs["Emission Strength"].default_value = 24.0
    M["cove"] = m

    m, nt, b, o = _new_mat("榻榻米包边")
    b.inputs["Base Color"].default_value = (0.035, 0.045, 0.04, 1)
    b.inputs["Roughness"].default_value = 0.9
    M["heri"] = m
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
        pt = vp.PORTAL
        ops.append((pt["x0"] + pt["fin"], 18, pt["x1"] - pt["fin"], 18, z, z + pt["head_1f"], "recess"))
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

        def wall(a0, a1, zz0, zz1, mat):
            """一段实墙。内侧 LINING_T 厚按相邻房间换饰面；落地的段带一条内凹感的深色踢脚。"""
            if zz1 - zz0 < 1e-6:
                return
            edges_along = {r[1 if horiz else 2] for r in vp.ROOMS[level]} | {r[3 if horiz else 4] for r in vp.ROOMS[level]}
            cs = sorted({a0, a1, *[v for v in edges_along if a0 + 1e-6 < v < a1 - 1e-6]})
            for s0, s1 in zip(cs, cs[1:]):
                m_ = (s0 + s1) / 2
                px_, py_ = (m_, c + ny * (WALL_T + 0.2)) if horiz else (c + nx * (WALL_T + 0.2), m_)
                room = vp.room_at(level, px_, py_)
                fin = vp.finish(room[0])[0] if room and room[0] not in vp.VOIDS else None
                if fin and fin != mat:
                    put("Walls", mat, s0, s1, zz0, zz1, 0, WALL_T - LINING_T)
                    put("Linings", fin, s0, s1, zz0, zz1, WALL_T - LINING_T, WALL_T)
                else:
                    put("Walls", mat, s0, s1, zz0, zz1, 0, WALL_T)
                if fin == "plaster" and abs(zz0 - z0) < 1e-6 and not any(k in room[0] for k in vp.SKIRT_SKIP):
                    put("Trim", "metal", s0, s1, z0 + 0.02, z0 + 0.08, WALL_T, WALL_T + 0.006)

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
                wall(a0, a1, z0, z1, mat)
                if level == "1F":
                    put("Plinth", "plinth", a0, a1, z0, z0 + 0.30, -0.04, 0)
                continue
            _, _, oz0, oz1, kind = op
            if level == "1F" and oz0 - z0 >= 0.30:
                put("Plinth", "plinth", a0, a1, z0, z0 + 0.30, -0.04, 0)
            wall(a0, a1, z0, oz0, mat)                           # 窗台下
            wall(a0, a1, oz1, z1, mat)                           # 窗顶上
            if kind in ("glazing", "window"):
                fw = 0.06
                n = max(1, math.ceil((a1 - a0) / 2.0))
                for i in range(n):
                    b0, b1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
                    is_open = any(lv == level and (ax_ == "x") == horiz and abs(cc - c) < 1e-6 and b0 < pos < b1
                                  for lv, ax_, cc, pos in vp.SLIDING_OPEN)
                    if is_open:                 # 这一格推开：玻璃滑到旁边一格的内侧
                        s0, s1 = (b0 - (b1 - b0), b0) if i > 0 else (b1, b1 + (b1 - b0))
                        put("Glazing", "glass", s0 + 0.05, s1 + 0.05, oz0 + fw, oz1 - fw, 0.19, 0.21)
                    else:
                        put("Glazing", "glass", b0, b1, oz0, oz1, 0.14, 0.16)
                put("Glazing", "metal", a0, a1, oz0, oz0 + fw, 0.10, 0.20)
                put("Glazing", "metal", a0, a1, oz1 - fw, oz1, 0.10, 0.20)
                for i in range(n + 1):
                    p = a0 + (a1 - a0) * i / n
                    p0 = min(max(p - fw / 2, a0), a1 - fw)
                    put("Glazing", "metal", p0, p0 + fw, oz0, oz1, 0.10, 0.20)
            elif kind == "door":
                put("Doors", "timber", a0, a1, oz0, oz1, 0.10, 0.16)
                put("Doors", "metal", a1 - 0.12, a1 - 0.08, oz0 + 0.9, oz0 + 1.3, 0.04, 0.10)   # 拉手
            elif kind == "garage":
                B.door("Door_garage", [("metal", (a0, c + ny * 0.10, oz0, a1, c + ny * 0.16, oz1))],
                       (a0, c + ny * 0.13), kind="lift", level="B1")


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
        if r is BAR:
            for c in cells_minus((x0, y0, x1, y1), [vp.STAIR_HOLE]):
                B.box("Slabs", "concrete", c[0], c[1], -SLAB_T, c[2], c[3], 0)
        else:
            B.box("Slabs", "concrete", x0, y0, -SLAB_T, x1, y1, 0)
    # 二层楼板（客厅上空留洞）
    z = vp.FLOOR_Z["2F"]
    st, by = vp.STAIR, vp.BRIDGE_Y0
    for r in ((0, 10, st["x0"], 18), (15.5, 10, 22, 18), (st["x0"], by, 15.5, 18),
              (st["x0"], vp.CURTAIN_SLOT[3], st["x1"], by), WING):
        x0, y0, x1, y1 = inset_rect(r, "2F")
        for c in cells_minus((x0, y0, x1, y1), [vp.STAIR_HOLE]):
            B.box("Slabs", "concrete", c[0], c[1], z - SLAB_T, c[2], c[3], z)
    # 连廊朝客厅上空的玻璃栏板（楼梯洞口和顶平台的栏板在 villa_interior.build_stairs）
    B.box("Glazing", "glass", st["x1"], by, z, 15.5, by + 0.02, z + 1.1)
    # 屋顶：混凝土板 + 木吊顶一直延伸到挑檐底
    for r in ((-0.6, 8.2, 22.8, 18.6), (-0.6, -0.5, 8.6, 8.2)):
        B.box("Roof", "concrete", r[0], r[1], ROOF_Z, r[2], r[3], ROOF_Z + 0.35)
        B.box("Roof", "timber", r[0], r[1], ROOF_Z - 0.05, r[2], r[3], ROOF_Z)
    # 屋顶深色金属收边（只做一圈檐口，不盖住屋面）
    f0, f1 = ROOF_Z - 0.07, ROOF_Z + 0.40
    for r in ((-0.63, 18.6, 22.83, 18.63), (22.8, 8.17, 22.83, 18.6), (8.6, 8.17, 22.8, 8.2),
              (8.6, -0.53, 8.63, 8.17), (-0.63, -0.53, 8.6, -0.5), (-0.63, -0.5, -0.6, 18.6)):
        B.box("Roof", "metal", r[0], r[1], f0, r[2], r[3], f1)
    # 女儿墙（从檐口退进 0.5 m）+ 金属压顶 + 屋面碎石
    pz0, pz1 = ROOF_Z + 0.35, ROOF_Z + 0.80
    for r in ((-0.1, 17.9, 22.3, 18.1), (22.1, 8.7, 22.3, 17.9), (8.1, 8.7, 22.1, 8.9),
              (7.9, 0.0, 8.1, 8.9), (-0.1, 0.0, 7.9, 0.2), (-0.1, 0.2, 0.1, 17.9)):
        B.box("Roof", "concrete", r[0], r[1], pz0, r[2], r[3], pz1)
        w = (r[2] - r[0]) > (r[3] - r[1])
        B.box("Roof", "metal", r[0] - (0 if w else 0.03), r[1] - (0.03 if w else 0), pz1,
              r[2] + (0 if w else 0.03), r[3] + (0.03 if w else 0), pz1 + 0.04)
    B.box("Roof", "gravel", 0.1, 8.9, pz0, 22.1, 17.9, pz0 + 0.03)
    B.box("Roof", "gravel", 0.1, 0.2, pz0, 7.9, 8.9, pz0 + 0.03)
    # 一层餐厅和西翼上方的出挑雨篷板（二层楼板外伸）
    B.box("Slabs", "concrete", 15.5, 8.6, z - 0.2, 22.3, 9.99, z)


def _metal_frame(B, x0, x1, z0, z1, fin, proj, sill=False):
    """贴在北墙外的深色金属框套：两侧竖板 + 顶板（+ 底板）。"""
    B.box("Facade", "metal", x0, 18.0, z0, x0 + fin, 18.0 + proj, z1 + fin)
    B.box("Facade", "metal", x1 - fin, 18.0, z0, x1, 18.0 + proj, z1 + fin)
    B.box("Facade", "metal", x0 + fin, 18.0, z1, x1 - fin, 18.0 + proj, z1 + fin)
    if sill:
        B.box("Facade", "metal", x0 + fin, 18.0, z0, x1 - fin, 18.0 + proj, z0 + fin)


def build_screens(B):
    """北立面：落地带框木格栅 + 通高入户体块（内退门廊）。"""
    head = ROOF_Z - SLAB_T                       # 6.2，北立面所有洞口的统一顶标高
    pt = vp.PORTAL
    fin, proj = pt["fin"], 0.30

    # 木格栅：从地面到 6.2，外面一圈金属框
    sx0, sx1 = vp.SCREEN
    _metal_frame(B, sx0, sx1, 0.0, head, fin, proj, sill=True)
    x = sx0 + fin + 0.05
    while x < sx1 - fin - 0.06:
        B.box("Facade", "timber", x, 18.10, fin, x + 0.05, 18.24, head)
        x += 0.16
    for zz in (1.1, 3.25, 5.3):
        B.box("Facade", "metal", sx0 + fin, 18.04, zz, sx1 - fin, 18.10, zz + 0.05)

    # 入户体块：金属框把一层门廊和二层高窗框成一个整体
    px0, px1 = pt["x0"], pt["x1"]
    ix0, ix1 = px0 + fin, px1 - fin
    h1 = pt["head_1f"]
    _metal_frame(B, px0, px1, 0.0, head, fin, proj)
    B.box("Facade", "timber", ix0, 18.0, h1, ix1, 18.04, vp.FLOOR_Z["2F"])        # 门廊与高窗之间的木饰面
    # 门廊内衬：两侧和顶面木饰面，地面石材
    yb = 18.0 - pt["depth"]                       # 门所在的面
    lin = 0.08
    B.box("Facade", "timber", ix0, yb, 0.02, ix0 + lin, 17.98, h1 - lin)
    B.box("Facade", "timber", ix1 - lin, yb, 0.02, ix1, 17.98, h1 - lin)
    B.box("Facade", "timber", ix0, yb, h1 - lin, ix1, 17.98, h1)
    B.box("Facade", "plaster", ix0, yb - 0.06, h1, ix1, 17.70, 3.0)                # 门廊上方封板（室内一侧）
    B.box("Facade", "stone", ix0 + lin, yb, 0.02, ix1 - lin, 17.98, 0.035)
    # 门：一樘 1.2 m 宽的整板木门 + 两侧玻璃 + 通长拉手
    dx0, dx1 = 4.95, 6.15
    door_parts = [("walnut", (dx0, yb - 0.06, 0.02, dx1, yb, h1 - lin)),
                  ("metal", (dx1 - 0.16, yb + 0.05, 0.5, dx1 - 0.13, yb + 0.08, 2.1)),
                  ("metal", (dx1 - 0.155, yb, 0.6, dx1 - 0.135, yb + 0.05, 0.62)),
                  ("metal", (dx1 - 0.155, yb, 2.0, dx1 - 0.135, yb + 0.05, 2.02))]
    B.door("Door_entry", door_parts, (dx0, yb - 0.03), level="1F")
    for a, b_ in ((ix0 + lin, dx0), (dx1, ix1 - lin)):
        B.box("Glazing", "glass", a, yb - 0.04, 0.02, b_, yb - 0.02, h1 - lin)
        B.box("Glazing", "metal", a, yb - 0.06, h1 - lin - 0.04, b_, yb, h1 - lin)
        B.box("Glazing", "metal", a, yb - 0.06, 0.02, b_, yb, 0.06)
    B.cyl("Lights", "glow", (ix0 + ix1) / 2, 18.0 - pt["depth"] / 2, h1 - lin - 0.01, h1 - lin + 0.01, 0.06)


# ----------------------------------------------------------------------------
# 庭院
# ----------------------------------------------------------------------------
def build_site(B):
    sx0, sy0, sx1, sy1 = vp.SITE
    px0, py0, px1, py1 = vp.POOL
    rx0, ry0, rx1, ry1 = vp.RAMP
    ramp_hole = (rx0 - 0.25, ry0, rx1 + 0.25, sy1)
    building = [BAR, WING]

    def grow(r, d):
        return (r[0] - d, r[1] - d, r[2] + d, r[3] + d)

    pool_zone = grow(vp.POOL, 0.42)                 # 泳池 + 压顶石 + 溢水槽
    tx0, ty0, tx1, ty1 = vp.TERRACE
    curbs = [(tx0, ty0 - 0.12, tx1 + 0.12, ty0), (tx1, ty0, tx1 + 0.12, ty1)]
    # 草坪
    pt = vp.PORTAL
    stoop = (pt["x0"], 18.0, pt["x1"], 19.6)                                   # 门前平台
    planter = (vp.SCREEN[0], 19.5, vp.SCREEN[1], 20.3)                          # 格栅前的矮景墙花池
    gravel = cells_minus((-0.5, 18.0, 22.5, 18.5), [stoop, ramp_hole])          # 墙根碎石散水带
    gravel += [(-0.5, 0.5, 0.0, 18.0), (22.0, 10.0, 22.5, 18.0), (0.0, 0.5, 7.0, 1.0)]
    for c in gravel:
        B.box("Site", "gravel", c[0], c[1], -0.25, c[2], c[3], -0.02)
    B.box("Site", "concrete_board", planter[0], planter[1], -0.25, planter[2], planter[3], 0.45)
    B.box("Soft", "hedge", planter[0] + 0.08, planter[1] + 0.08, 0.38, planter[2] - 0.08, planter[3] - 0.08, 1.0)
    holes = building + [pool_zone, vp.TERRACE, ramp_hole, vp.ENTRY_PATH, stoop, planter] + curbs + gravel
    for c in cells_minus(vp.SITE, holes):
        B.box("Site", "lawn", c[0], c[1], -0.25, c[2], c[3], -0.04)
    # 木平台 + 与草坪交界的路缘石
    for c in cells_minus(vp.TERRACE, building + [pool_zone]):
        B.box("Site", "deck", c[0], c[1], -0.25, c[2], c[3], 0.0)
    for c in curbs:
        B.box("Site", "coping", c[0], c[1], -0.25, c[2], c[3], 0.02)
    # 泳池：池底、池壁、水
    depth = 1.5
    B.box("Pool", "pool_tile", px0 - 0.2, py0 - 0.2, -depth - 0.2, px1 + 0.2, py1 + 0.2, -depth)
    for r in ((px0 - 0.2, py0 - 0.2, px0, py1 + 0.2), (px1, py0 - 0.2, px1 + 0.2, py1 + 0.2),
              (px0, py0 - 0.2, px1, py0), (px0, py1, px1, py1 + 0.2)):
        B.box("Pool", "pool_tile", r[0], r[1], -depth, r[2], r[3], -0.03)
    B.box("Pool", "water", px0 + 0.01, py0 + 0.01, -depth + 0.01, px1 - 0.01, py1 - 0.01, -0.05)   # 略小于池体，避免共面
    # 压顶石（向池内挑出 3 cm）和外圈溢水槽格栅
    for c in cells_minus(grow(vp.POOL, 0.30), [grow(vp.POOL, -0.03)]):
        B.box("Pool", "coping", c[0], c[1], -0.03, c[2], c[3], 0.03)
    for c in cells_minus(pool_zone, [grow(vp.POOL, 0.30)]):
        B.box("Pool", "metal", c[0], c[1], -0.25, c[2], c[3], -0.005)
    # 下水台阶：西端通长 4 级
    for i in range(1, 5):
        B.box("Pool", "pool_tile", px0 + 0.02 + 0.35 * (i - 1), py0 + 0.02, -depth + 0.02,
              px0 + 0.02 + 0.35 * i, py1 - 0.02, -0.05 - 0.28 * i)
    # 入户步道
    ex0, ey0, ex1, ey1 = vp.ENTRY_PATH
    B.box("Site", "stone", ex0, ey0, -0.25, ex1, ey1, -0.01)
    B.box("Site", "stone", stoop[0], stoop[1], -0.25, stoop[2], stoop[3], 0.0)
    # 车库坡道 + 两侧挡土墙
    drop = vp.FLOOR_Z["B1"]
    B.quad("Site", "asphalt", [(rx0, ry1, -0.04), (rx0, ry0, drop), (rx1, ry0, drop), (rx1, ry1, -0.04)])
    for a, b_ in ((rx0 - 0.25, rx0), (rx1, rx1 + 0.25)):                # 挡土墙做成和围墙同一套语言
        B.box("Site", "concrete_board", a, ry0 + 0.01, drop - 0.3, b_, ry1 - 0.36, 0.45)
        B.box("Site", "coping", a - 0.05, ry0 + 0.01, 0.45, b_ + 0.05, ry1 - 0.36, 0.51)
    # 围墙（北侧给步道和坡道留口）：加厚 + 模板纹 + 压顶石
    t, h = 0.35, 2.2
    walls = [(sx0, sy0 + t, sx0 + t, sy1 - t), (sx1 - t, sy0 + t, sx1, sy1 - t)]
    walls += [(a, sy1 - t, b, sy1) for a, b in ((sx0, ex0), (ex1, rx0 - 0.25), (rx1 + 0.25, sx1))]
    # 南侧朝湖：矮墙加玻璃栏板，客厅和泳池能直接望到湖面
    B.box("Site", "concrete_board", sx0, sy0, -1.6, sx1, sy0 + t, 0.25)
    B.box("Site", "coping", sx0 - 0.05, sy0 - 0.05, 0.25, sx1 + 0.05, sy0 + t + 0.05, 0.31)
    n = 20
    for i in range(n):
        xa, xb = sx0 + 0.2 + (sx1 - sx0 - 0.4) * i / n, sx0 + 0.2 + (sx1 - sx0 - 0.4) * (i + 1) / n
        B.box("Glazing", "glass", xa + 0.03, sy0 + t / 2 - 0.008, 0.33, xb - 0.03, sy0 + t / 2 + 0.008, 1.22)
        B.box("Site", "metal", xa - 0.025, sy0 + t / 2 - 0.025, 0.31, xa + 0.025, sy0 + t / 2 + 0.025, 1.24)
    B.box("Site", "metal", sx0 + 0.15, sy0 + t / 2 - 0.03, 1.24, sx1 - 0.15, sy0 + t / 2 + 0.03, 1.28)
    for r in walls:
        B.box("Site", "concrete_board", r[0], r[1], -0.25, r[2], r[3], h)
        w = (r[2] - r[0]) > (r[3] - r[1])
        B.box("Site", "coping", r[0] - (0 if w else 0.05), r[1] - (0.05 if w else 0), h,
              r[2] + (0 if w else 0.05), r[3] + (0.05 if w else 0), h + 0.06)
    B.door("Door_gate", [("timber", (ex0, sy1 - 0.20, 0.0, ex1, sy1 - 0.15, 2.0))], (ex0, sy1 - 0.175), level="1F")   # 院门


# ----------------------------------------------------------------------------
# 光照、相机、渲染
# ----------------------------------------------------------------------------
SUN_DIR = (0.30, 0.70, -0.62)      # 光线前进方向：太阳在南偏西，光往北偏东照


def setup_light():
    sun_dir = Vector(SUN_DIR).normalized()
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
    "03_客厅向外": ((12.3, 17.3, 1.6), (13.0, 4.0, 0.8), 20),
    "04_街道入口": ((-1.0, 38.5, 1.7), (9.0, 18.0, 3.0), 26),
    "05_客厅全景": ((15.1, 10.7, 1.5), (9.6, 15.6, 1.7), 18),
    "06_餐厨": ((15.9, 10.6, 1.5), (20.0, 16.5, 1.1), 17),
    "07_书房": ((4.55, 5.9, 1.5), (1.5, 9.6, 1.3), 17),
    "08_客卧": ((6.5, 1.6, 1.5), (2.4, 5.2, 1.1), 17),
    "09_主卧": ((6.2, 1.8, 4.8), (1.6, 4.9, 4.1), 17),
    "10_主卫": ((5.0, 6.9, 4.9), (6.2, 9.6, 4.1), 15),
    "11_衣帽间": ((2.6, 7.75, 4.8), (0.6, 8.6, 4.4), 14),
    "12_茶室": ((17.05, 14.8, 4.8), (18.6, 17.4, 3.9), 15),
    "13_次卧B卫": ((20.6, 14.9, 4.9), (20.6, 17.5, 4.1), 14),
    "14_车库": ((10.2, 17.2, -1.7), (18.0, 12.0, -2.5), 15),
    "15_影音室": ((0.9, 9.3, -1.5), (6.7, 6.3, -2.0), 15),
    "16_玄关": ((5.55, 16.85, 1.6), (6.6, 10.5, 1.3), 15),
    "17_门厅看楼梯": ((4.0, 11.2, 1.6), (8.6, 16.6, 1.5), 15),
    "18_二层连廊": ((8.3, 17.3, 4.9), (15.0, 16.3, 4.2), 15),
    "21_门口到楼梯": ((4.6, 14.6, 1.6), (7.6, 17.0, 1.0), 15),
    "20_景观走廊": ((5.8, 9.7, 1.6), (5.9, 3.0, 1.3), 15),
    "22_主卫淋浴": ((4.95, 8.8, 4.9), (6.1, 6.2, 4.1), 15),
    "23_客卫": ((3.3, 17.0, 1.6), (0.6, 16.6, 0.8), 15),
    "24_门厅鞋柜": ((6.6, 11.6, 1.6), (3.6, 14.6, 0.9), 15),
    "25_东连廊": ((14.9, 16.9, 4.9), (17.2, 15.2, 4.2), 15),
    "26_地下卫生间": ((5.2, 13.7, -1.7), (1.6, 13.2, -2.4), 15),
    "19_二层楼梯厅": ((4.0, 17.3, 4.9), (8.0, 10.6, 4.1), 15),
    "40_山庄全景": ((112.0, 128.0, 72.0), (22.0, -80.0, -12.0), 24),
    "41_湖上望别墅": ((38.0, -168.0, -6.5), (8.0, 0.0, 3.0), 38),
    "42_会所": ((104.0, -146.0, -6.2), (146.0, -112.0, -5.0), 28),
    "43_温泉汤屋": ((-81.0, -127.5, -6.6), (-92.0, -110.0, -7.0), 22),
    "44_茶田": ((-31.0, -52.0, 1.5), (-72.0, -12.0, -2.0), 26),
    "45_网球场": ((122.0, -38.0, 4.0), (92.0, -10.0, -3.0), 26),
    "46_观景台": ((56.5, 139.4, 24.0), (36.0, 30.0, -8.0), 22),
    "47_山庄大门": ((257.0, 86.2, 10.4), (230.0, 79.5, 10.2), 24),
    "48_湖心亭": ((29.0, -104.0, -8.6), (13.0, -134.0, -8.8), 26),
    "49_主卧望湖": ((3.2, 3.6, 4.9), (9.0, -60.0, -4.5), 20),
    "50_果蔬园": ((-147.0, 1.2, 4.9), (-167.0, 18.0, 2.8), 21),
    "51_篝火营地": ((-31.0, -82.5, -7.2), (-42.0, -98.0, -9.6), 24),
}


def setup_cameras():
    cams = {}
    for name, (loc, target, lens) in CAMERAS.items():
        cam = bpy.data.cameras.new(name)
        cam.lens = lens
        cam.clip_end = 6000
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
    ap.add_argument("--placeholders", action="store_true", help="摆上软装占位体块（沙发、床、桌椅等）")
    ap.add_argument("--no-estate", action="store_true", help="不生成山庄外部环境，只要别墅和院子")
    ap.add_argument("--export-soft", default="", help="单独导出软装 GLB")
    ap.add_argument("--export-web", default="", metavar="DIR", help="导出网页用的 villa.glb 和 villa_data.json 到这个目录")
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
    villa_interior.build_all(B)
    villa_soft.build_all(B)
    if args.placeholders:
        villa_placeholders.build_all(B)
    B.commit(mats)
    if not args.no_estate:
        villa_estate.build_all(mats)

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

    if args.export_soft:
        villa_soft.export_glb(args.export_soft)
    if args.export_web:
        export_web.export(args.export_web, mats, B, SUN_DIR)


if __name__ == "__main__":
    main()

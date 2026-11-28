# -*- coding: utf-8 -*-
"""qsbl：给 model.py 用的建模小函数库（在 Blender 里运行）。model.py 第一行写 `from qsbl import *`。

单位毫米，角度是度，Z 朝上。基本体的「at」是底面中心（球是球心），沿 axis 的正方向长出去。

基本体（都返回新物体）
  box(name, x, y, z, at=(0,0,0))                    长方体，底面中心在 at
  cylinder(name, d, h, at=(0,0,0), axis="z", seg=64)  圆柱
  tube(name, d_out, d_in, h, at=(0,0,0), axis="z")    圆管
  cone(name, d1, d2, h, at=(0,0,0), axis="z")         圆台（d1 底面直径，d2 顶面直径，可以是 0）
  hex_prism(name, s, h, at=(0,0,0), axis="z")         六角柱，s 是对边距离（螺母、螺栓头）
  sphere(name, d, at=(0,0,0))                         球，at 是球心

布尔（工具物体用完自动删掉）
  cut(target, *tools)        从 target 里减掉 tools
  union(target, *others)     合并成一个物体
  hole(obj, d, at, axis="z", depth=None)
      在 obj 上打孔：孔口中心在 at，沿 -axis 方向往里钻（axis="z" 就是从上往下）。depth=None 直接打穿。

摆放
  move(obj, dx=0, dy=0, dz=0)          平移
  place(obj, x, y, z)                  把原点放到这个位置
  rotate(obj, x=0, y=0, z=0)           绕原点转（度），按 X → Y → Z 的顺序
  copy(obj, name)                      复制一个
  array_circle(obj, n, center=(0,0))   绕 Z 轴均匀复制成 n 个（含原来那个），返回列表
  mirror_copy(obj, name, axis="x")     沿某个平面镜像复制（x 表示关于 YZ 平面）

其他
  color(obj, c)    上色：c 是 (r, g, b)（0~1）或名字 steel / aluminum / brass / copper / black / white / gray / red / green / blue / orange / yellow
  info(obj)        返回 {"size": [x, y, z], "min": [...], "max": [...], "center": [...]}，调试时 print 出来看
  名字以下划线开头的物体（_cutter 之类）当成辅助物体，检查和导出时会忽略。
"""
import sys

if __name__ == "__main__":
    print(__doc__)
    sys.exit(0)

import math  # noqa: E402

import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

__all__ = ["box", "cylinder", "tube", "cone", "hex_prism", "sphere", "cut", "union", "hole", "move", "place", "rotate",
           "copy", "array_circle", "mirror_copy", "color", "info", "bpy", "bmesh", "math", "Vector", "Matrix"]

AXES = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1)),
        "-x": Vector((-1, 0, 0)), "-y": Vector((0, -1, 0)), "-z": Vector((0, 0, -1))}
COLORS = {"steel": (0.62, 0.64, 0.67), "aluminum": (0.80, 0.81, 0.83), "brass": (0.78, 0.62, 0.30), "copper": (0.72, 0.45, 0.30),
          "black": (0.08, 0.08, 0.09), "white": (0.92, 0.92, 0.92), "gray": (0.45, 0.45, 0.47), "red": (0.80, 0.15, 0.12),
          "green": (0.20, 0.60, 0.25), "blue": (0.15, 0.35, 0.75), "orange": (0.95, 0.50, 0.10), "yellow": (0.95, 0.80, 0.15)}


def _err(func, param, value, want):
    raise ValueError("%s() 的参数 %s 不对：现在是 %r，应该是%s" % (func, param, value, want))


def _pos(func, v, param="at"):
    try:
        v = tuple(float(x) for x in v)
    except TypeError:
        _err(func, param, v, "三个数 (x, y, z)，单位毫米")
    if len(v) != 3:
        _err(func, param, v, "三个数 (x, y, z)，单位毫米")
    return Vector(v)


def _positive(func, **kw):
    for k, v in kw.items():
        if not isinstance(v, (int, float)) or v <= 0:
            _err(func, k, v, "大于 0 的数（毫米）")


def _axis(func, axis):
    if isinstance(axis, str) and axis.lower() in AXES:
        return AXES[axis.lower()]
    _err(func, "axis", axis, ' "x"、"y"、"z"（或者 "-x" "-y" "-z"）之一')


def _name(func, name):
    if not isinstance(name, str) or not name.strip():
        _err(func, "name", name, "一个名字（英文，比如 \"Nut\"）")
    if name in bpy.data.objects:
        raise ValueError("%s()：已经有叫「%s」的物体了，每个零件要起不同的名字" % (func, name))
    return name


def _orient(axis_vec):
    """把 +Z 转到 axis_vec 的旋转矩阵。"""
    z = Vector((0, 0, 1))
    if (axis_vec - z).length < 1e-9:
        return Matrix.Identity(4)
    if (axis_vec + z).length < 1e-9:
        return Matrix.Rotation(math.pi, 4, "X")
    return z.rotation_difference(axis_vec).to_matrix().to_4x4()


def _make(name, bm, at, axis="z"):
    """bm 是以原点为底面中心、沿 +Z 长的网格：转到 axis 方向，放到 at。"""
    bm.transform(_orient(_axis("_make", axis)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = at
    return ob


def box(name, x, y, z, at=(0, 0, 0)):
    _name("box", name)
    _positive("box", x=x, y=y, z=z)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.transform(Matrix.Translation((0, 0, 0.5)))
    bm.transform(Matrix.Diagonal((x, y, z, 1)))
    return _make(name, bm, _pos("box", at))


def cone(name, d1, d2, h, at=(0, 0, 0), axis="z", seg=64):
    _name("cone", name)
    _positive("cone", d1=d1, h=h)
    if not isinstance(d2, (int, float)) or d2 < 0:
        _err("cone", "d2", d2, "大于等于 0 的数")
    seg = int(seg)
    if seg < 3:
        _err("cone", "seg", seg, "3 以上的整数")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=d1 / 2, radius2=d2 / 2, depth=h)
    bm.transform(Matrix.Translation((0, 0, h / 2)))
    return _make(name, bm, _pos("cone", at), axis)


def cylinder(name, d, h, at=(0, 0, 0), axis="z", seg=64):
    _positive("cylinder", d=d, h=h)
    return cone(name, d, d, h, at, axis, seg)


def hex_prism(name, s, h, at=(0, 0, 0), axis="z"):
    _positive("hex_prism", s=s, h=h)
    ob = cone(name, s / math.cos(math.pi / 6), s / math.cos(math.pi / 6), h, at, axis, seg=6)
    return ob


def tube(name, d_out, d_in, h, at=(0, 0, 0), axis="z", seg=64):
    _positive("tube", d_out=d_out, d_in=d_in, h=h)
    if d_in >= d_out:
        _err("tube", "d_in", d_in, "小于 d_out（%g）的数" % d_out)
    ob = cylinder(name, d_out, h, at, axis, seg)
    a = _axis("tube", axis)
    inner = cylinder("_tube_inner", d_in, h + 2, Vector(at) - a * 1, axis, seg)
    return cut(ob, inner)


def sphere(name, d, at=(0, 0, 0), seg=48):
    _name("sphere", name)
    _positive("sphere", d=d)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=d / 2)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = _pos("sphere", at)
    return ob


def _bake(ob):
    """把修改器的结果固化到网格里（不依赖 bpy.ops，后台也稳）。"""
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = ob.name
    if old.users == 0:
        bpy.data.meshes.remove(old)


def _remove(ob):
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    if me is not None and me.users == 0:
        bpy.data.meshes.remove(me)


def _check_obj(func, ob, param="target"):
    if not isinstance(ob, bpy.types.Object) or ob.type != "MESH":
        _err(func, param, ob, "一个网格物体（box()、cylinder() 这些函数的返回值）")


def _boolean(func, target, others, op):
    _check_obj(func, target)
    if not others:
        raise ValueError("%s()：至少要给一个工具物体" % func)
    for t in others:
        _check_obj(func, t, "工具物体")
        if t == target:
            raise ValueError("%s()：工具物体不能是 target 自己" % func)
    vol0 = _volume(target)
    for t in others:
        m = target.modifiers.new("qs_bool", "BOOLEAN")
        m.operation = op
        m.object = t
        try:
            m.solver = "EXACT"
        except (TypeError, AttributeError):
            pass
        _bake(target)
    for t in others:
        _remove(t)
    if op == "DIFFERENCE" and vol0 > 0 and abs(_volume(target) - vol0) < 1e-6:
        print("提醒：%s() 之后「%s」的体积没变，工具物体可能根本没碰到它（位置算错了？）" % (func, target.name))
    return target


def _volume(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    v = abs(bm.calc_volume(signed=True))
    bm.free()
    return v


def cut(target, *tools):
    return _boolean("cut", target, tools, "DIFFERENCE")


def union(target, *others):
    return _boolean("union", target, others, "UNION")


def _world_bbox(ob):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def hole(obj, d, at, axis="z", depth=None, seg=48):
    _check_obj("hole", obj, "obj")
    _positive("hole", d=d)
    a = _axis("hole", axis)
    at = _pos("hole", at)
    bpy.context.view_layer.update()
    lo, hi = _world_bbox(obj)
    if depth is None:                                  # 打穿：沿轴线把整个零件盖住，两头各多 1 mm
        span = (hi - lo).length + 2
        start = at - a * span
        length = span * 2
    else:
        _positive("hole", depth=depth)
        start = at - a * depth
        length = depth + 1                             # 孔口外多伸 1 mm，避免和表面重合
    c = cylinder("_hole_cutter", d, length, start, axis, seg)   # 从 start 沿 a 长 length：盖住 at 往里 depth 再加孔口外 1 mm
    before = _volume(obj)
    cut(obj, c)
    if abs(_volume(obj) - before) < 1e-6:
        print("提醒：hole() 没在「%s」上打出孔：孔的位置 %s 沿 %s 方向没有穿过这个零件" % (obj.name, tuple(round(x, 2) for x in at), axis))
    return obj


def move(obj, dx=0, dy=0, dz=0):
    _check_obj("move", obj, "obj")
    obj.location += Vector((dx, dy, dz))
    return obj


def place(obj, x, y, z):
    _check_obj("place", obj, "obj")
    obj.location = Vector((x, y, z))
    return obj


def rotate(obj, x=0, y=0, z=0):
    _check_obj("rotate", obj, "obj")
    r = (Matrix.Rotation(math.radians(z), 4, "Z") @ Matrix.Rotation(math.radians(y), 4, "Y") @
         Matrix.Rotation(math.radians(x), 4, "X"))
    loc = obj.matrix_world.to_translation()
    obj.matrix_world = Matrix.Translation(loc) @ r @ Matrix.Translation(-loc) @ obj.matrix_world
    return obj


def copy(obj, name):
    _check_obj("copy", obj, "obj")
    _name("copy", name)
    ob = obj.copy()
    ob.data = obj.data.copy()
    ob.name = name
    bpy.context.scene.collection.objects.link(ob)
    return ob


def array_circle(obj, n, center=(0, 0)):
    _check_obj("array_circle", obj, "obj")
    if not isinstance(n, int) or n < 2:
        _err("array_circle", "n", n, "2 以上的整数")
    out = [obj]
    cx, cy = center
    for i in range(1, n):
        ob = copy(obj, "%s_%d" % (obj.name, i + 1))
        ang = 360.0 * i / n
        m = Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.radians(ang), 4, "Z") @ Matrix.Translation((-cx, -cy, 0))
        ob.matrix_world = m @ obj.matrix_world
        out.append(ob)
    return out


def mirror_copy(obj, name, axis="x"):
    ob = copy(obj, name)
    i = "xyz".index(axis.lower().strip("-"))
    s = [1, 1, 1]
    s[i] = -1
    ob.matrix_world = Matrix.Diagonal((*s, 1)) @ obj.matrix_world
    _bake_transform(ob)
    return ob


def _bake_transform(ob):
    """把负缩放固化进网格并翻正法线，否则检查和布尔会出错。"""
    mw = ob.matrix_world.copy()
    ob.data.transform(mw)
    if mw.determinant() < 0:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(ob.data)
        bm.free()
    ob.matrix_world = Matrix.Identity(4)


def color(obj, c):
    _check_obj("color", obj, "obj")
    if isinstance(c, str):
        if c.lower() not in COLORS:
            _err("color", "c", c, "(r, g, b) 或者 %s 之一" % "、".join(COLORS))
        c = COLORS[c.lower()]
    if len(c) != 3:
        _err("color", "c", c, "(r, g, b)，每个 0~1")
    rgba = (float(c[0]), float(c[1]), float(c[2]), 1.0)
    obj.color = rgba
    mat = bpy.data.materials.new(obj.name + "_mat")
    mat.diffuse_color = rgba
    try:
        if not mat.node_tree:
            mat.use_nodes = True
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Metallic"].default_value = 0.8 if c in (COLORS["steel"], COLORS["aluminum"], COLORS["brass"], COLORS["copper"]) else 0.0
    except Exception:  # noqa  不同版本的材质节点接口不一样，上不了也不影响检查
        pass
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def info(obj):
    _check_obj("info", obj, "obj")
    bpy.context.view_layer.update()
    lo, hi = _world_bbox(obj)
    r = lambda v: [round(x, 3) for x in v]  # noqa
    return {"size": r(hi - lo), "min": r(lo), "max": r(hi), "center": r((lo + hi) / 2)}

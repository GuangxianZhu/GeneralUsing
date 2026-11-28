# -*- coding: utf-8 -*-
"""在 Blender 里面运行（由 _blender.py 调起）。最后打印一行 QS_RESULT {json}。

  build <model.py> <输出文件夹> [--no-render] [--view 方位角,仰角] [--focus 零件名]
  api <关键词>                     查本机 Blender 里的 bpy.ops / bmesh.ops 名字和参数
"""
import json
import math
import os
import random
import sys
import traceback

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
HERE = os.path.dirname(os.path.abspath(__file__))
TOL = 0.05     # 毫米：扎进去不到这么多不算干涉
FIT = 0.25     # 毫米：间隙不超过这么多算接触


def emit(d):
    print("QS_RESULT " + json.dumps(d, ensure_ascii=False))
    sys.stdout.flush()


try:
    import bpy  # 先 import bpy：用 bpy 模块（不是 blender.exe）跑的时候 bmesh 要在它之后才能导入
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
except ImportError as e:
    emit({"ok": False, "error": "不在 Blender 里：%s" % e})
    sys.exit(0)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)


def run_model(path):
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    for k in [k for k in sys.modules if k == "qsbl"]:
        del sys.modules[k]
    src = open(path, encoding="utf-8-sig").read()
    g = {"__name__": "__main__", "__file__": path}
    printed = []

    class Tee:                                     # model.py 和 qsbl 打印的东西都记下来（qsbl 的「提醒」很重要）
        def __init__(self, raw):
            self.raw = raw

        def write(self, t):
            if t.strip():
                printed.append(t.rstrip("\n"))
            return self.raw.write(t)

        def flush(self):
            self.raw.flush()
    old_out = sys.stdout
    sys.stdout = Tee(old_out)
    try:
        exec(compile(src, path, "exec"), g)
    except SyntaxError as e:
        return {"type": "SyntaxError", "line": e.lineno, "msg": str(e.msg), "code": (e.text or "").strip()}, printed
    except Exception as e:  # noqa
        tb = traceback.extract_tb(sys.exc_info()[2])
        mine = [f for f in tb if os.path.abspath(f.filename) == os.path.abspath(path)]
        lib = [f for f in tb if f.filename.endswith("qsbl.py")]
        f = mine[-1] if mine else (tb[-1] if tb else None)
        lines = src.split("\n")
        return {"type": type(e).__name__, "msg": str(e), "line": f.lineno if f and mine else None,
                "code": lines[f.lineno - 1].strip() if f and mine and f.lineno <= len(lines) else "",
                "in_qsbl": bool(lib)}, printed
    finally:
        sys.stdout = old_out
    return None, printed


def parts():
    return [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.name.startswith("_") and not o.hide_render]


class Geo:
    _DIRS = [Vector(v).normalized() for v in ((0.5377, 0.2713, 0.7982), (-0.3111, 0.8263, 0.4696), (0.7193, -0.6191, -0.3157))]

    def __init__(self, ob, dg):
        self.name = ob.name
        bm = bmesh.new()
        bm.from_object(ob, dg)
        bm.transform(ob.matrix_world)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        self.nverts, self.nfaces = len(bm.verts), len(bm.faces)
        self.open_edges = sum(1 for e in bm.edges if not e.is_manifold)
        self.volume = abs(bm.calc_volume(signed=True)) if self.nfaces else 0.0
        co = [v.co.copy() for v in bm.verts]
        if co:
            self.lo = Vector((min(p.x for p in co), min(p.y for p in co), min(p.z for p in co)))
            self.hi = Vector((max(p.x for p in co), max(p.y for p in co), max(p.z for p in co)))
        else:
            self.lo = self.hi = Vector((0, 0, 0))
        rnd = random.Random(7)
        pts = co if len(co) <= 600 else rnd.sample(co, 600)
        area = [f.calc_area() for f in bm.faces]
        tot = sum(area) or 1.0
        for f, a in zip(bm.faces, area):
            k = int(round(1400 * a / tot))
            vs = [v.co for v in f.verts]
            for _ in range(k):
                r1, r2 = rnd.random(), rnd.random()
                if r1 + r2 > 1:
                    r1, r2 = 1 - r1, 1 - r2
                pts.append(vs[0] + (vs[1] - vs[0]) * r1 + (vs[2] - vs[0]) * r2)
        self.pts = pts
        self.bvh = BVHTree.FromBMesh(bm)
        bm.free()

    @property
    def closed(self):
        return self.open_edges == 0 and self.nfaces > 0

    def inside(self, p):
        votes = 0
        for d in self._DIRS:
            o, n = Vector(p), 0
            for _ in range(200):
                hit = self.bvh.ray_cast(o, d)
                if hit[0] is None:
                    break
                n += 1
                o = hit[0] + d * 1e-4
            votes += n % 2
        return votes >= 2


def bbox_gap(a, b):
    d = [max(0.0, a.lo[i] - b.hi[i], b.lo[i] - a.hi[i]) for i in range(3)]
    return math.sqrt(sum(x * x for x in d))


def relation(a, b):
    """(最小间隙, 最大扎入深度, 最深点)。"""
    gap, pen, where = float("inf"), 0.0, None
    for src, q in ((a, b), (b, a)):
        lo, hi = q.lo - Vector((FIT,) * 3), q.hi + Vector((FIT,) * 3)
        for p in src.pts:
            near = q.bvh.find_nearest(p)
            if near[0] is None:
                continue
            dist = near[3]
            gap = min(gap, dist)
            if dist > TOL and dist > pen and q.closed and all(lo[i] <= p[i] <= hi[i] for i in range(3)) and q.inside(p):
                pen, where = dist, p
    return gap, pen, where


def r3(v, nd=2):
    return [round(float(x), nd) for x in v]


def check(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    geos = [Geo(o, dg) for o in objs]
    info, issues, warns = [], [], []
    for g in geos:
        size = g.hi - g.lo
        info.append({"name": g.name, "size": r3(size), "min": r3(g.lo), "max": r3(g.hi), "center": r3((g.lo + g.hi) / 2),
                     "volume": round(g.volume, 1), "closed": g.closed, "faces": g.nfaces})
        if g.nfaces == 0:
            issues.append("空物体：%s 没有任何面" % g.name)
        elif not g.closed:
            issues.append("破面：%s 的网格不封闭（%d 条开口边），体积和干涉检查不可靠。常见原因：布尔的两个面正好重合——让刀具多伸出去 1 mm" % (g.name, g.open_edges))
    touch = {g.name: [] for g in geos}
    nearest = {g.name: (None, float("inf")) for g in geos}
    pairs = []
    for i in range(len(geos)):
        for j in range(i + 1, len(geos)):
            a, b = geos[i], geos[j]
            bg = bbox_gap(a, b)
            if bg > FIT:
                gap, pen, where = bg, 0.0, None
            else:
                gap, pen, where = relation(a, b)
            for x, y in ((a, b), (b, a)):
                if gap < nearest[x.name][1]:
                    nearest[x.name] = (y.name, gap)
            if pen > TOL:
                touch[a.name].append(b.name)
                touch[b.name].append(a.name)
                pairs.append({"a": a.name, "b": b.name, "depth": round(pen, 2)})
                issues.append("干涉：%s 和 %s 互相扎进去了，最深约 %.2f mm，在 (%s) 附近。一个零件穿过另一个（轴穿板、螺杆穿孔）就给被穿的零件打孔（hole），"
                              "否则挪开位置" % (a.name, b.name, pen, ", ".join("%.1f" % c for c in where)))
            elif gap <= FIT:
                touch[a.name].append(b.name)
                touch[b.name].append(a.name)
    if len(geos) > 1:
        for g in geos:
            if not touch[g.name]:
                nb, gap = nearest[g.name]
                warns.append("悬空：%s 不接触任何零件（离它最近的是 %s，间隙约 %.2f mm）" % (g.name, nb, gap))
    for d in info:
        d["touches"] = sorted(touch[d["name"]])
    return info, issues, warns, pairs


# ---------- 渲染 ----------

def scene_bounds(objs):
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    for o in objs:
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            lo = Vector((min(lo[i], p[i]) for i in range(3)))
            hi = Vector((max(hi[i], p[i]) for i in range(3)))
    return lo, hi


def setup_render(res):
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")
    sc.world.color = (0.93, 0.93, 0.95)
    try:
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light = "STUDIO"
        sh.color_type = "OBJECT"
        sh.show_cavity = True
        sh.show_object_outline = True
        sh.background_type = "WORLD"
        return "workbench"
    except Exception:  # noqa
        return "?"


def camera_for(lo, hi, az, el, ortho=True):
    c = (lo + hi) / 2
    size = max((hi - lo).length, 1.0)
    d = Vector((math.cos(math.radians(el)) * math.sin(math.radians(az)),
                -math.cos(math.radians(el)) * math.cos(math.radians(az)),
                math.sin(math.radians(el))))
    cam_data = bpy.data.cameras.get("_cam") or bpy.data.cameras.new("_cam")
    cam = bpy.data.objects.get("_cam") or bpy.data.objects.new("_cam", cam_data)
    if cam.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(cam)
    cam_data.type = "ORTHO" if ortho else "PERSP"
    cam_data.ortho_scale = size * 1.15
    cam_data.lens = 50
    cam_data.clip_start = size * 0.001
    cam_data.clip_end = size * 20
    cam.location = c + d * size * (2.5 if ortho else 2.6)
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam


def render_views(objs, out, views, res=420):
    import numpy as np
    eng = setup_render(res)
    lo, hi = scene_bounds(objs)
    files = []
    for k, (label, az, el, ortho) in enumerate(views):
        camera_for(lo, hi, az, el, ortho)
        f = os.path.join(out, "_view%d.png" % k)
        bpy.context.scene.render.filepath = f
        bpy.ops.render.render(write_still=True)
        files.append(f)
    if len(files) == 1:
        dst = os.path.join(out, "view.png")
        os.replace(files[0], dst)
        return dst, eng
    tiles = []
    for f in files:
        im = bpy.data.images.load(f)
        a = np.array(im.pixels[:], dtype=np.float32).reshape(res, res, 4)
        tiles.append(a)
        bpy.data.images.remove(im)
        os.remove(f)
    gap = 6
    sheet = np.ones((res * 2 + gap, res * 2 + gap, 4), dtype=np.float32)
    sheet[..., :3] = 0.55
    pos = [(1, 0), (1, 1), (0, 0), (0, 1)]          # 像素原点在左下：上排 = 第 1、2 张
    for t, (r, c) in zip(tiles, pos):
        y, x = r * (res + gap), c * (res + gap)
        sheet[y:y + res, x:x + res] = t
    img = bpy.data.images.new("_sheet", res * 2 + gap, res * 2 + gap, alpha=True)
    img.pixels = sheet.ravel()
    dst = os.path.join(out, "views.png")
    img.filepath_raw = dst
    img.file_format = "PNG"
    img.save()
    return dst, eng


def mode_build(model, out, a):
    os.makedirs(out, exist_ok=True)
    reset()
    err, printed = run_model(model)
    res = {"ok": err is None, "error": err, "printed": printed[-20:], "blender": bpy.app.version_string}
    if err:
        return res
    objs = parts()
    res["parts"], res["issues"], res["warnings"], res["pairs"] = check(objs) if objs else ([], ["场景里没有零件：model.py 没有建出任何网格物体"], [], [])
    if not objs:
        return res
    try:
        bpy.ops.export_scene.gltf(filepath=os.path.join(out, "model.glb"), export_format="GLB")
        res["glb"] = "model.glb"
    except Exception as e:  # noqa
        res["warnings"].append("导出 glb 失败：%s" % e)
    try:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "model.blend"), check_existing=False)
        res["blend"] = "model.blend"
    except Exception as e:  # noqa
        res["warnings"].append("保存 .blend 失败：%s" % e)
    if "--no-render" not in a:
        if "--view" in a:
            az, el = [float(x) for x in a[a.index("--view") + 1].split(",")]
            target = objs
            if "--focus" in a:
                nm = a[a.index("--focus") + 1]
                target = [o for o in objs if o.name == nm] or objs
            views = [("自定义", az, el, False)]
            objs_for = target
        else:
            views = [("正面（从 -Y 看）", 0, 0, True), ("右面（从 +X 看）", 90, 0, True), ("顶面（从上往下）", 0, 90, True), ("斜 45°", 35, 28, False)]
            objs_for = objs
        try:
            png, eng = render_views(objs_for, out, views)
            res["image"] = os.path.basename(png)
            res["views"] = [v[0] for v in views]
            res["render_engine"] = eng
        except Exception as e:  # noqa
            res["warnings"].append("渲染失败（不影响检查结果）：%s" % str(e).strip().splitlines()[-1][:200])
    return res


def mode_api(q):
    q = q.lower()
    out = []
    for mod_name in dir(bpy.ops):
        if mod_name.startswith("_"):
            continue
        mod = getattr(bpy.ops, mod_name)
        for op_name in dir(mod):
            full = "bpy.ops.%s.%s" % (mod_name, op_name)
            if q in full.lower():
                try:
                    rna = getattr(mod, op_name).get_rna_type()
                    props = ["%s=%s" % (p.identifier, getattr(p, "default", "") if p.type not in ("POINTER", "COLLECTION") else p.type)
                             for p in rna.properties if p.identifier != "rna_type"][:14]
                except Exception:  # noqa
                    props = []
                out.append("%s(%s)" % (full, ", ".join(props)))
    for name in dir(bmesh.ops):
        if q in ("bmesh.ops." + name).lower():
            doc = (getattr(bmesh.ops, name).__doc__ or "").strip().split("\n")[0]
            out.append("bmesh.ops.%s  %s" % (name, doc[:100]))
    for tname in dir(bpy.types):
        if q in tname.lower() and len(out) < 80:
            t = getattr(bpy.types, tname)
            try:
                props = [p.identifier for p in t.bl_rna.properties if p.identifier != "rna_type"][:20]
            except Exception:  # noqa
                props = []
            out.append("bpy.types.%s  属性：%s" % (tname, ", ".join(props)))
    return {"ok": True, "blender": bpy.app.version_string, "hits": out[:80], "total": len(out)}


def main():
    if not argv:
        emit({"ok": False, "error": "缺参数"})
        return
    try:
        if argv[0] == "build":
            emit(mode_build(os.path.abspath(argv[1]), os.path.abspath(argv[2]), argv[3:]))
        elif argv[0] == "api":
            emit(mode_api(argv[1] if len(argv) > 1 else ""))
        else:
            emit({"ok": False, "error": "不认识的模式 %s" % argv[0]})
    except Exception as e:  # noqa
        emit({"ok": False, "error": "检查程序本身出错了：%s\n%s" % (e, traceback.format_exc()[-800:])})


main()

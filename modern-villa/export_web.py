"""把生成好的场景导出给网页：villa.glb（模型）+ villa_data.json（房间、门、软装位、看房路线）。"""
import json
import os

import bpy

import villa_plan as vp
import villa_estate
import villa_soft


def export(out_dir, mats, B, sun_dir):
    os.makedirs(out_dir, exist_ok=True)
    for key, m in mats.items():          # 网页按材质键名换成自己的材质
        m.name = key
    glb = os.path.join(out_dir, "villa.glb")
    # 软装独立输出，不把家具重复烘进硬装文件。
    for obj in bpy.context.scene.objects:
        obj.select_set(obj.type == 'MESH' and not obj.name.startswith(villa_estate.PREFIX) and not obj.name.startswith(tuple(a[0]+'_' for a in vp.SOFT_ANCHORS)))
    bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_format="GLB", export_apply=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_texcoords=True,
                              export_normals=True, export_materials="EXPORT")

    rooms = []
    for level, rs in vp.ROOMS.items():
        for r in rs:
            if r[0] in vp.VOIDS:
                continue
            rooms.append({"level": level, "name": r[0], "rect": list(r[1:]), "area": round(vp.area(r), 1),
                          "floor": vp.floor_material(r[0]), "nested": r[0] in vp.NESTED,
                          "note": vp.ROOM_NOTES.get((level, r[0]), "")})
    soft = []
    for a in vp.SOFT_ANCHORS:
        aid, level, kind, x0, y0, x1, y1, facing, room = a
        cn, h = vp.SOFT_KINDS[kind][:2]
        soft.append({"id": aid, "level": level, "kind": kind, "label": cn, "rect": [x0, y0, x1, y1],
                     "z": villa_soft.mount_z(a), "h": h, "facing": facing, "room": room})
    doors = []
    for d in B.doors:
        b = d["parts"][0][1]
        doors.append({"name": d["name"], "kind": d["kind"], "level": d["level"], "hinge": list(d["hinge"]),
                      "center": [(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2],
                      "size": [abs(b[3] - b[0]), abs(b[4] - b[1]), abs(b[5] - b[2])]})
    data = {
        "levels": {k: {"z": vp.FLOOR_Z[k], "h": vp.FLOOR_HEIGHT[k]} for k in vp.FLOOR_Z},
        "outlines": vp.OUTLINES,
        "rooms": rooms,
        "partitions": {lv: vp.partitions(lv) for lv in vp.ROOMS},
        "glazing": [list(g) for g in vp.GLAZING],
        "stair_hole": list(vp.STAIR_HOLE),
        "site": list(vp.SITE), "pool": list(vp.POOL), "terrace": list(vp.TERRACE), "ramp": list(vp.RAMP),
        "soft": soft,
        "doors": doors,
        "nav": {
            "nodes": [{"id": k, "level": v[0], "pos": [v[1], v[2]], "name": v[3], "look": list(v[4]) if v[4] else None}
                      for k, v in vp.NAV_NODES.items()],
            "edges": [list(e) for e in vp.NAV_EDGES],
        },
        "tour": [{"node": n, "title": vp.NAV_NODES[n][3], "text": t} for n, t in vp.TOUR],
        "sun_dir": list(sun_dir),
        "total_area": round(sum(vp.floor_area(l) for l in vp.ROOMS)),
    }
    if villa_estate.STATE:
        data["estate"] = villa_estate.export_web(out_dir)
    with open(os.path.join(out_dir, "villa_data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print("已导出", glb, f"{os.path.getsize(glb) / 1e6:.1f} MB")

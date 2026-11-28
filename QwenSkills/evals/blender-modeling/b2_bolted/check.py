# -*- coding: utf-8 -*-
import glob
import os
from evalkit import Check, near

c = Check()


def dims(p):
    return sorted(p["size"])


def run(model):
    res = c.blender_build(model) if c.exists(model) else {"ok": False, "error": "没有 %s" % model}
    if res is None:
        c.ok("这台电脑上有 Blender（没有就没法判分）", False, "没找到 Blender")
        c.done()
    c.ok("%s 在 Blender 里跑通" % model, res.get("ok") and not res.get("error"), res.get("error"))
    return res

res = run("bolted.py")
ps = res.get("parts") or []
plates = [p for p in ps if near(dims(p)[0], 5, 0.05) and near(dims(p)[1], 60, 0.1) and near(dims(p)[2], 100, 0.1)]
c.ok("有两块 100×60×5 的板", len(plates) == 2, [(p["name"], p["size"]) for p in ps])
c.ok("下板底面 z=0、两块板之间没缝", sorted(round(p["min"][2], 2) for p in plates) == [0.0, 5.0], [p["min"][2] for p in plates])
c.ok("两块板都打了孔（体积约 29839）", plates and all(near(p["volume"], 29839.2, 60) for p in plates), [p["volume"] for p in plates])
bolt = [p for p in ps if p not in plates]
if bolt:
    zmin, zmax = min(p["min"][2] for p in bolt), max(p["max"][2] for p in bolt)
    c.ok("螺栓头顶面在 z=14（压在上板顶面 z=10 上，厚 4）", near(zmax, 14, 0.1), zmax)
    c.ok("螺栓杆下端在 z=-10（从头底面往下 20）", near(zmin, -10, 0.1), zmin)
    c.ok("螺栓在板中心", all(near((p["min"][0] + p["max"][0]) / 2, 0, 0.1) and near((p["min"][1] + p["max"][1]) / 2, 0, 0.1) for p in bolt))
else:
    c.ok("有螺栓", False, "除了两块板没有别的零件")
c.ok("没有干涉、破面（报告里没有必须修的问题）", not res.get("issues"), res.get("issues"))
c.ok("没有悬空的零件", not [x for x in res.get("warnings", []) if "悬空" in x], res.get("warnings"))
c.done()

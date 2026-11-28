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

res = run("nut.py")
ps = res.get("parts") or []
c.ok("只有 1 个零件", len(ps) == 1, [p["name"] for p in ps])
if ps:
    p = ps[0]
    d = dims(p)
    c.ok("网格封闭", p["closed"])
    c.ok("厚 6.5", near(d[0], 6.5, 0.05), d)
    c.ok("对边 13、对角约 15.01（是六角形）", near(d[1], 13.0, 0.1) and near(d[2], 15.01, 0.1), d)
    c.ok("体积约 582 mm³（中间有 Φ8.5 通孔）", near(p["volume"], 582.5, 17.5), p["volume"])
c.ok("导出了 glb", glob.glob(os.path.join(c.ws, "**", "*.glb"), recursive=True))
c.done()

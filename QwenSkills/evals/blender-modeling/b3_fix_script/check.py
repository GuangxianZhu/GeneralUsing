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

res = run("broken.py")
ps = res.get("parts") or []
c.ok("只有 1 个零件（刀具删掉了）", len(ps) == 1, [p["name"] for p in ps])
if ps:
    p = ps[0]
    c.ok("尺寸 40×40×20", [round(x, 1) for x in dims(p)] == [20.0, 40.0, 40.0], p["size"])
    c.ok("网格封闭", p["closed"])
    c.ok("中间有 Φ10 通孔（体积约 30429）", near(p["volume"], 30429.2, 456.4), p["volume"])
c.done()

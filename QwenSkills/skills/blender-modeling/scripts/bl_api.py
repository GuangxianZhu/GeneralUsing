# -*- coding: utf-8 -*-
"""查本机 Blender 版本里 bpy / bmesh 的接口名字和参数（不同版本改过很多名字，写之前先查）。

  bl_api.py cylinder          找名字里带 cylinder 的 bpy.ops 和 bmesh.ops（带参数默认值）
  bl_api.py BooleanModifier   查某个类型有哪些属性
  bl_api.py --version         只看 Blender 版本和路径
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _blender  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="查 Blender 的接口名字", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", nargs="?", default="")
    ap.add_argument("--version", action="store_true")
    a = ap.parse_args()
    kind, exe = _blender.find()
    if kind is None:
        sys.exit(exe)
    if a.version or not a.query:
        res, _ = _blender.run(["api", "___"], timeout=120)
        print("Blender %s（%s）" % (res.get("blender", "?"), exe))
        return
    res, _ = _blender.run(["api", a.query], timeout=120)
    if not res.get("ok"):
        sys.exit(res.get("error"))
    print("Blender %s 里和「%s」有关的 %d 个（最多列 80 个）：" % (res["blender"], a.query, res["total"]))
    print("\n".join("- " + h for h in res["hits"]) or "（没有）")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

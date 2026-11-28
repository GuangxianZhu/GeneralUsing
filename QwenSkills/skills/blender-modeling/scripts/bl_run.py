# -*- coding: utf-8 -*-
"""在 Blender 后台运行 model.py，检查建出来的模型，渲染四视图，导出 model.glb 和 model.blend。

  bl_run.py model.py                         检查 + 四视图（结果在 out/ 文件夹）
  bl_run.py model.py --view 30,20            只渲染一张：方位角 30°（0 = 正面，90 = 右面）、仰角 20°
  bl_run.py model.py --view 0,0 --focus Nut  只看某个零件
  bl_run.py model.py --no-render             只检查不渲染（快）
  bl_run.py model.py --out 别的文件夹

报告：每个零件的尺寸（毫米）、位置、体积、是否封闭、接触了谁；必须修的问题（报错、破面、干涉）；警告（悬空）。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _blender  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="在 Blender 里运行并检查 model.py", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model")
    ap.add_argument("--out", default="out")
    ap.add_argument("--view", help="方位角,仰角（度），只渲染这一张")
    ap.add_argument("--focus", help="--view 时只看这个零件")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--timeout", type=int, default=300)
    a = ap.parse_args()
    if not os.path.isfile(a.model):
        sys.exit("没有文件 %s。先用 write_file 写好 model.py。" % a.model)
    extra = []
    if a.no_render:
        extra.append("--no-render")
    if a.view:
        extra += ["--view", a.view]
    if a.focus:
        extra += ["--focus", a.focus]
    res, raw = _blender.run(["build", os.path.abspath(a.model), os.path.abspath(a.out)] + extra, timeout=a.timeout)
    if res.get("no_blender"):
        sys.exit(res["error"])
    err = res.get("error")
    if err and isinstance(err, str):
        print("运行失败：" + err)
        sys.exit(1)
    if err:
        where = "第 %s 行：%s" % (err.get("line"), err.get("code")) if err.get("line") else "（出错位置不在 model.py 里）"
        print("model.py 运行出错 → %s: %s\n  位置：%s" % (err["type"], err["msg"], where))
        if err.get("in_qsbl"):
            print("  这是 qsbl 函数检查参数时报的错：照提示改参数。用法看 read_skill_file(\"blender-modeling\", \"scripts/qsbl.py\")。")
        elif err["type"] in ("AttributeError", "TypeError", "KeyError"):
            print("  多半是 bpy 的接口名字或参数在这个版本（Blender %s）里不一样：能用 qsbl 的函数就用 qsbl；"
                  "非要直接写 bpy，先用 bl_api.py 查一下名字。" % res.get("blender", "?"))
        if res.get("printed"):
            print("  model.py 出错前打印的：\n    " + "\n    ".join(res["printed"][-8:]))
        sys.exit(1)
    issues, warns, parts = res.get("issues", []), res.get("warnings", []), res.get("parts", [])
    head = "结论：%s。%d 个零件（Blender %s）。" % ("有 %d 个必须修的问题" % len(issues) if issues else "检查通过",
                                                len(parts), res.get("blender", "?"))
    print(head)
    for x in issues:
        print("  ✗ " + x)
    for x in warns:
        print("  △ " + x)
    if res.get("printed"):
        print("\nmodel.py 打印的：\n  " + "\n  ".join(res["printed"][-10:]))
    print("\n## 零件（单位毫米）")
    print("| 名字 | 尺寸 x×y×z | 范围 min → max | 体积 mm³ | 封闭 | 接触 |")
    print("|---|---|---|---|---|---|")
    for p in parts:
        print("| %s | %s | %s → %s | %s | %s | %s |" % (
            p["name"], "×".join("%g" % v for v in p["size"]), tuple(p["min"]), tuple(p["max"]), p["volume"],
            "是" if p["closed"] else "否", "、".join(p["touches"]) or "-"))
    out = os.path.relpath(os.path.abspath(a.out))
    files = [x for x in (res.get("glb"), res.get("blend")) if x]
    if files:
        print("\n输出：" + "、".join(os.path.join(out, x).replace("\\", "/") for x in files))
    if res.get("image"):
        if len(res.get("views", [])) == 4:
            print("四视图（左上 正面 / 右上 右面 / 左下 顶面 / 右下 斜 45°）：")
        else:
            print("视图：%s" % "、".join(res.get("views", [])))
        print("QS_IMAGE: " + os.path.join(os.path.abspath(a.out), res["image"]))
    print("\n下一步：" + ("先修 ✗ 的问题，改完再跑 bl_run.py。" if issues else
                       "对照要求核对尺寸；看图确认形状。想换角度看用 --view，例如 --view 30,20。"))
    sys.exit(1 if issues else 0)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

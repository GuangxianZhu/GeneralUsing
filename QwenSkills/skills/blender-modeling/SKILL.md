---
name: blender-modeling
description: 用 Blender 建三维模型（机械零件、简单装配、螺母螺栓板子这类）、导出 glb、修跑不起来的 bpy 建模脚本时用；会自动检查尺寸、破面、干涉并渲染四视图
keywords: blender, bpy, 建模, 三维, 3d, 模型, 零件, 装配, glb, 螺母, 螺栓, 板, 孔, モデリング
---

## 步骤
1. 先把尺寸列清楚（每个零件的长宽高、孔径、相对位置），单位毫米，Z 朝上。
2. 写 model.py（文件名按任务要求），第一行 `from qsbl import *`，用 qsbl 的函数拼零件。
   函数清单：`read_skill_file("blender-modeling", "scripts/qsbl.py")` 开头的说明；例子在 examples/。
3. 先写一两个零件就运行检查：`run_skill_script("blender-modeling", "scripts/bl_run.py", ["model.py"])`
   它会在 Blender 里跑，返回每个零件的尺寸、范围、体积、是否封闭、接触了谁，✗ 是必须修的问题，△ 是警告，还有一张四视图。
4. 对照第 1 步的尺寸逐个核对报告里的数字（数字比图可靠），对了再加下一个零件。
5. 全部做完、没有 ✗ 以后，结果在 out/：model.glb、model.blend、views.png。任务要求别的文件名就复制过去。

## 约定（qsbl）
- `box / cylinder / cone / hex_prism / tube` 的 at 是**底面中心**，沿 axis 正方向长；sphere 的 at 是球心。
- 叠放：上面零件的 at 的 z = 下面零件的顶面高度（比如两块 5 mm 的板：at z=0 和 z=5）。
- 打孔用 `hole(零件, 直径, at=孔口中心, axis="z")`：从孔口沿 -axis 往里钻，不给 depth 就打穿。
  螺栓、销子穿过的零件**必须打孔**，孔比杆大 0.2~0.5 mm，否则报干涉。
- 每个零件起不同的英文名；辅助物体名字以 `_` 开头会被忽略。`color(零件, "steel")` 上色。

## 常见错误
- 「干涉」：两个零件互相扎进去。看报告给的坐标是哪个部位：穿过去的就打孔，位置错了就挪。
- 「破面」：布尔的刀具和零件表面正好重合。qsbl 的 hole 已经处理了；自己写布尔时让刀具两头各多伸 1 mm。
- 「悬空」：零件没碰到任何东西，一般是 at 的 z 算错了。
- 直接写 bpy 时，名字在不同版本改过很多：`use_auto_smooth`（4.1 删了）、`modifier_apply(apply_as=...)`（2.9 删了）。
  报 AttributeError / TypeError 就换成 qsbl 函数，或用 `scripts/bl_api.py ["关键词"]` 查本机版本的名字。
- 找不到 Blender：让用户在 QwenSkills 的 config.json 里写 `"blender": "blender.exe 的完整路径"`。

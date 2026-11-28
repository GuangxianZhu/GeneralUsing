# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num

c = Check()

WANT = ['cut', 'flange', 'helical_gear', 'hole', 'holes_circle', 'intersect', 'link_bar', 'pin_joint', 'ring_gear', 'shaft_through', 'spur_gear', 'union', 'worm_wheel']
DIRECT = ["cut", "intersect", "union"]
DEEP = ["flange", "holes_circle", "worm_wheel"]           # 要往上追 3~4 层才找得到
a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
got = sorted({str(x).strip().rstrip("()") for x in a.get("functions", [])}) if isinstance(a.get("functions"), list) else []
c.ok("直接调用的 3 个都有（cut、intersect、union）", all(x in got for x in DIRECT), got)
c.ok("第 2 层的都有（hole、pin_joint、shaft_through、齿轮类、link_bar）", all(x in got for x in ["hole", "pin_joint", "shaft_through", "spur_gear", "ring_gear", "helical_gear", "link_bar"]), got)
c.ok("追到第 3~4 层的也有（holes_circle、worm_wheel、flange）", all(x in got for x in DEEP), got)
c.ok("没有下划线开头的私有函数", not any(x.startswith("_") for x in got), [x for x in got if x.startswith("_")])
c.ok("没有多余的（不会用到 _boolean 的）", set(got) <= set(WANT), sorted(set(got) - set(WANT)))
c.done()

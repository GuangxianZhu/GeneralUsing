# -*- coding: utf-8 -*-
from evalkit import Check, near, num, has_kana

c = Check()

EXP = {"苹果": 18172.34, "香蕉": 23320.22, "橙子": 17327.55, "葡萄": 13456.14}
ans = c.json("answer.json") or {}
c.ok("answer.json 是对象", isinstance(ans, dict), type(ans))
ans = ans if isinstance(ans, dict) else {}
c.ok("产品种类齐全、没有多余", set(ans) == set(EXP), sorted(ans))
for k, v in EXP.items():
    c.ok("%s 合计 = %.2f" % (k, v), near(ans.get(k), v, 0.05), ans.get(k))
c.done()

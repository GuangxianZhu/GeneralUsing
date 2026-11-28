# -*- coding: utf-8 -*-
from evalkit import Check, near, num, has_kana

c = Check()

EXP = {"洗浄": 0.0334, "乾燥": 0.022, "検査": 0.0288, "搬送": 0.0277}
ans = c.json("answer.json") or {}
ans = ans if isinstance(ans, dict) else {}
c.ok("工程名和原文一致（没有乱码、没有翻译）", set(ans) == set(EXP), sorted(ans))
for k, v in EXP.items():
    c.ok("%s 不良率 = %.4f" % (k, v), near(ans.get(k), v, 0.0006), ans.get(k))
c.done()

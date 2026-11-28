# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num

c = Check()

EXP = {"A100": 45360.0, "D400": 24860.0, "B200": 34042.5, "C300": 135775.0}
NAIVE = {"A100": 47655.0, "D400": 24860.0, "B200": 34042.5, "C300": 130390.0}     # 全按最新价算的错误答案
a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
c.ok("4 个品番都有", set(a) == set(EXP), sorted(a))
for k, v in EXP.items():
    c.ok("%s = %.2f%s" % (k, v, "（11 月中途调过价）" if k in ("A100", "C300") else ""), near(a.get(k), v, 0.05), a.get(k))
c.done()

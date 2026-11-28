# -*- coding: utf-8 -*-
import csv
import io
from evalkit import Check, near, num

c = Check()

EXP = {"L1": 22431, "L4": 22003, "L2": 22517, "L3": 22693}
a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
c.ok("4 条线都有", set(a) == set(EXP), sorted(a))
for k, v in EXP.items():
    c.ok("%s = %d" % (k, v), num(a.get(k)) == v, a.get(k))
c.done()

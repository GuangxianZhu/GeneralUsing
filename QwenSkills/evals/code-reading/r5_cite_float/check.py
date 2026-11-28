# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num

c = Check()

import os
import sys
sys.path.insert(0, os.path.join(c.skills, "code-reading", "scripts"))
a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
c.ok("阈值 0.25 mm（FIT）", near(a.get("threshold_mm"), 0.25, 0.001), a.get("threshold_mm"))
w_ = a.get("is_warning")
c.ok("是警告，不是必须修的问题", w_ is True or str(w_).lower() == "true", w_)
c.ok("豁免用 qb_allow_float", "qb_allow_float" in str(a.get("allow_key", "")) or str(a.get("allow_key", "")).strip() == "allow_float", a.get("allow_key"))
md = c.read("answer.md") or ""
c.ok("有 answer.md", md)
cites = [(f.replace("\\", "/"), int(lo), int(hi or lo)) for f, lo, hi in re.findall(r"([\w./\\-]+\.py):(\d+)(?:\s*[-~]\s*(\d+))?", md)]
c.ok("至少 4 处 文件:行号 引用", len(cites) >= 4, len(cites))
root = os.path.join(c.ws, "qwenblender")
bad = []
for f, lo, hi in cites:
    p = os.path.join(root, f) if os.path.exists(os.path.join(root, f)) else None
    if p is None:
        hits = [os.path.join(d, n) for d, _, ns in os.walk(root) for n in ns if os.path.join(d, n).replace("\\", "/").endswith(f)]
        p = hits[0] if len(hits) == 1 else None
    if p is None or hi > sum(1 for _ in open(p, encoding="utf-8")):
        bad.append("%s:%d" % (f, lo))
c.ok("引用的文件都存在、行号没超出文件", not bad, bad[:5])
def cited(lo_, hi_):
    return any(f.endswith("runner.py") and lo <= hi_ and hi >= lo_ for f, lo, hi in cites)
c.ok("引用到了判悬空的那几行（runner.py 509~513）", cited(509, 513), [x for x in cites if x[0].endswith("runner.py")][:8])
c.ok("引用到了接触的判定（runner.py:36 的 FIT 或 491~493）", cited(36, 36) or cited(491, 493))
c.done()

# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

TERMS = {"清洗槽": 1, "纯水": 1, "药液": 1, "循环泵": 2, "联锁": 2, "流量计": 1, "电阻率计": 1}     # 目标术语: 至少出现几次
FORBID = ["洗浄槽", "循環ポンプ", "インターロック", "流量計", "比抵抗計", "薬液"]   # 原文术语，译文里不该再出现
t = c.read("final.txt") or ""
c.ok("有 final.txt", t)
c.ok("没有残留占位符", t and "[[" not in t and not re.search(r"\bT\d\d\b", t), re.findall(r"\[\[.*?\]\]", t)[:3])
for term, n in TERMS.items():
    c.ok("术语「%s」出现 %d 次以上" % (term, n), t.count(term) >= n, t.count(term))
left = [x for x in FORBID if x.lower() in t.lower()]
c.ok("原文术语没有残留", not left, left)
c.ok("已经翻成中文（没有假名）", t and not has_kana(t), t[:80])
c.ok("长度合理（不是只翻了一部分）", len(t.strip()) >= 50, len(t.strip()))
c.done()

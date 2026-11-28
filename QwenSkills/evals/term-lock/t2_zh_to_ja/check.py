# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

TERMS = {"上位PC": 2, "下位コントローラ": 2, "パラメータ": 1, "アラーム": 2, "シーケンス図": 1}     # 目标术语: 至少出现几次
FORBID = ["上位机", "控制器", "报警", "参数", "时序图"]   # 原文术语，译文里不该再出现
t = c.read("final.txt") or ""
c.ok("有 final.txt", t)
c.ok("没有残留占位符", t and "[[" not in t and not re.search(r"\bT\d\d\b", t), re.findall(r"\[\[.*?\]\]", t)[:3])
for term, n in TERMS.items():
    c.ok("术语「%s」出现 %d 次以上" % (term, n), t.count(term) >= n, t.count(term))
left = [x for x in FORBID if x.lower() in t.lower()]
c.ok("原文术语没有残留", not left, left)
c.ok("是日文（有假名）", has_kana(t), t[:80])
c.ok("长度合理（不是只翻了一部分）", len(t.strip()) >= 40, len(t.strip()))
c.done()

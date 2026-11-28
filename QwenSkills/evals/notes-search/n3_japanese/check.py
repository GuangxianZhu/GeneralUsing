# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
ans = str(a.get("answer", ""))
c.ok("答案是 7 天", re.search(r"(7|七)\s*(天|日)", ans) or "一周" in ans or "每周" in ans, ans)
c.ok("没混进别的周期（月 1 次是滤芯点检）", "月" not in ans, ans)
c.ok("来源是 洗浄メモ.md", "洗浄メモ" in str(a.get("source", "")), a.get("source"))
c.done()

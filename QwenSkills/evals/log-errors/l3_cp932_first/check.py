# -*- coding: utf-8 -*-
from evalkit import Check, near, num, has_kana

c = Check()

ans = c.json("answer.json") or {}
ans = ans if isinstance(ans, dict) else {}
c.ok("第一次在第 1563 行", num(ans.get("line")) == 1563, ans.get("line"))
c.ok("一共 9 次", num(ans.get("count")) == 9, ans.get("count"))
c.done()

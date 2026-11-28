# -*- coding: utf-8 -*-
from evalkit import Check, near, num, has_kana

c = Check()

ans = c.json("answer.json") or {}
ans = ans if isinstance(ans, dict) else {}
c.ok("count = 10", num(ans.get("count")) == 10, ans.get("count"))
c.ok("mean = 2078.42", near(ans.get("mean"), 2078.42, 0.05), ans.get("mean"))
c.done()

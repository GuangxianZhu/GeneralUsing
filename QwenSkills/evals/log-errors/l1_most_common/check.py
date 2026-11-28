# -*- coding: utf-8 -*-
from evalkit import Check, near, num, has_kana

c = Check()

ans = c.json("answer.json") or {}
ans = ans if isinstance(ans, dict) else {}
c.ok("最多的是 PumpTimeout", "pumptimeout" in str(ans.get("error", "")).lower().replace(" ", ""), ans.get("error"))
c.ok("次数 = 135", num(ans.get("count")) == 135, ans.get("count"))
c.done()

# -*- coding: utf-8 -*-
from evalkit import Check, near, num, has_kana

c = Check()

ans = c.json("answer.json") or {}
ans = ans if isinstance(ans, dict) else {}
c.ok("行号 = 7946", num(ans.get("line")) == 7946, ans.get("line"))
c.ok("报错是 PumpTimeout", "pumptimeout" in str(ans.get("error", "")).lower(), ans.get("error"))
c.done()

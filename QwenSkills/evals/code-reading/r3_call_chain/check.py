# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
ch = [str(x).strip().rstrip("()") for x in a.get("chain", [])] if isinstance(a.get("chain"), list) else []
want = ["main", "system_init", "tank_init", "pump_prepare", "pump_start"]
c.ok("调用链完全正确", ch == want, ch)
c.ok("没走 tests/ 里的 test_pump", "test_pump" not in ch, ch)
c.ok("首尾是 main 和 pump_start", ch[:1] == ["main"] and ch[-1:] == ["pump_start"], ch)
pid = str(a.get("pump_id", "")).strip()
c.ok("参数是 PUMP_MAIN（= 1）", pid in ("PUMP_MAIN", "1"), pid)
c.done()

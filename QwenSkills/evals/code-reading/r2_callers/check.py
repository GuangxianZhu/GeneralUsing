# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
got = a.get("callers") if isinstance(a.get("callers"), list) else []
norm = {str(x).strip().rstrip("()").split("::")[-1] for x in got}
for f in ("tank_fill", "tank_drain", "valve_open_all"):
    c.ok("有 %s" % f, f in norm, got)
c.ok("有 Maintenance::flush（C++ 成员函数）", "flush" in norm, got)
c.ok("没把只在日志字符串里提到它的 comm_report 算进来", "comm_report" not in norm, got)
c.ok("没有多余的（valve_open 自己、valve_close 等）", norm <= {"tank_fill", "tank_drain", "valve_open_all", "flush"}, got)
c.done()

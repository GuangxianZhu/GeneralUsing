# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
v = str(a.get("value", "")).lower().replace(" ", "")
c.ok("值是 0x2103（不是 legacy 里的 0x0103，也不是 _WARN 的 0x2102）", v in ("0x2103", "2103h", "8451"), a.get("value"))
c.ok("文件是 src/alarm/alarm_def.h", str(a.get("file", "")).replace("\\", "/").endswith("src/alarm/alarm_def.h"), a.get("file"))
c.ok("行号 7", num(a.get("line")) == 7, a.get("line"))
c.ok("发出报警的是 tank_fill", str(a.get("raised_in", "")).strip().rstrip("()") == "tank_fill", a.get("raised_in"))
c.done()

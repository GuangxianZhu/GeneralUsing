# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num

c = Check()

a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
c.ok("PumpTimeout 一共 46 次", num(a.get("timeouts")) == 46, a.get("timeouts"))
c.ok("最常见的是 START_FILL（时区换算对了才找得到）", str(a.get("command", "")).strip().upper() == "START_FILL", a.get("command"))
c.ok("START_FILL 有 33 次", num(a.get("command_count")) == 33, a.get("command_count"))
c.ok("前面没有指令的 4 次", num(a.get("no_command")) == 4, a.get("no_command"))
c.done()

# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num

c = Check()

a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
f = re.sub(r"0x", "", str(a.get("frame", "")), flags=re.I).upper().split()
c.ok("一共 6 个字节", len(f) == 6, a.get("frame"))
c.ok("第 1 字节站号 03（冷却器，不是温水器的 01）", f[:1] == ["03"], f[:1])
c.ok("第 2 字节功能码 03（读保持寄存器）", f[1:2] == ["03"], f[1:2])
c.ok("寄存器地址 01 02（当前温度，不是设定温度 01 01）", f[2:4] == ["01", "02"], f[2:4])
c.ok("数量 00 01", f[4:6] == ["00", "01"], f[4:6])
src = " ".join(str(x) for x in a.get("sources", [])) if isinstance(a.get("sources"), list) else str(a.get("sources", ""))
c.ok("来源包括设备一览、冷却器手册、modbus 三份笔记", all(k in src for k in ("设备一览", "冷却器", "modbus")), src)
c.done()

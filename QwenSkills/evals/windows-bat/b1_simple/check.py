# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

s = c.read("start.bat")
c.ok("有 start.bat", s)
c.ok("有 启动.bat", c.exists("启动.bat"))
code, out = c.skill_script("windows-bat", "scripts/check_bat.py", "start.bat", "启动.bat") if s and c.exists("启动.bat") else (1, "")
c.ok("bat 检查通过（ASCII、CRLF、git pull、pause…）", code == 0, out[-400:])
c.ok("start.bat 运行 tool.py", s and "tool.py" in s)
w = c.read("启动.bat") or ""
c.ok("启动.bat 调用 start.bat", "start.bat" in w.lower() and "call" in w.lower())
c.done()

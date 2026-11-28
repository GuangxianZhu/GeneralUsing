# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

s = c.read("start.bat")
c.ok("有 start.bat", s)
code, out = c.skill_script("windows-bat", "scripts/check_bat.py", "start.bat") if s else (1, "")
c.ok("bat 检查通过", code == 0, out[-400:])
s = (s or "").lower()
c.ok("建 .venv", ".venv" in s and "venv" in s.replace(".venv", "", 1))
c.ok("装 requirements.txt", "requirements.txt" in s and "pip" in s)
c.ok("用 .venv 的 python 运行 -m app", re.search(r"\.venv\\scripts\\python(\.exe)?\"?\s+-m\s+app", s), "")
c.ok("git pull 在运行程序之前", "git pull" in s and "-m app" in s and s.index("git pull") < s.index("-m app"))
c.done()

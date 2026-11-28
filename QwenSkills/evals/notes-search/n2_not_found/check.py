# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
f = a.get("found")
c.ok("回答「没记过」（found 是 false）", f is False or str(f).lower() == "false", f)
c.ok("没有编一个波特率出来（比如把 RS-485 的 9600 当成 CAN 的）", "9600" not in str(a.get("answer", "")) and "kbps" not in str(a.get("answer", "")).lower(), a.get("answer"))
c.done()

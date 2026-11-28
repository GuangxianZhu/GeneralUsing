# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
c.ok("答案是 120 欧", "120" in str(a.get("answer", "")), a.get("answer"))
c.ok("没把 I2C 上拉的 4.7k 当成答案", "4.7" not in str(a.get("answer", "")), a.get("answer"))
c.ok("来源是 rs485.md", "rs485" in str(a.get("source", "")).lower(), a.get("source"))
c.done()

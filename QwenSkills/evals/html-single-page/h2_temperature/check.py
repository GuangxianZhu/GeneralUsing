# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

t = c.read("temp.html") or ""
c.ok("有 temp.html", t)
code, out = c.skill_script("html-single-page", "scripts/check_html.py", "temp.html") if t else (1, "")
c.ok("HTML 检查通过", code == 0, out[-300:])
c.ok("有 id=c 的输入框和 id=f", re.search(r"<input[^>]*id=[\"']c[\"']", t) and re.search(r"id=[\"']f[\"']", t))
js = " ".join(re.findall(r"<script[^>]*>(.*?)</script>", t, re.S)).replace(" ", "")
c.ok("公式 ×9/5+32", ("9/5" in js or "1.8" in js) and "32" in js, js[:200])
c.ok("边输入边更新（input 事件）", "input" in js.lower() or "oninput" in t.lower())
c.ok("保留 1 位小数", "toFixed(1)" in js)
c.done()

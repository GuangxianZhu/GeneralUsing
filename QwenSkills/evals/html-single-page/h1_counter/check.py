# -*- coding: utf-8 -*-
import re
from evalkit import Check, near, num, has_kana

c = Check()

t = c.read("counter.html") or ""
c.ok("有 counter.html", t)
code, out = c.skill_script("html-single-page", "scripts/check_html.py", "counter.html") if t else (1, "")
c.ok("HTML 检查通过", code == 0, out[-300:])
c.ok("有 id=plus 和 id=count", re.search(r"id=[\"']plus[\"']", t) and re.search(r"id=[\"']count[\"']", t))
js = " ".join(re.findall(r"<script[^>]*>(.*?)</script>", t, re.S))
c.ok("脚本里用到了 plus 和 count", "plus" in js and "count" in js, js[:200])
c.ok("绑定了点击", "click" in js.lower() or "onclick" in t.lower())
c.ok("没有外部引用", not re.search(r"(src|href)=[\"'](https?:)?//", t))
c.done()

# -*- coding: utf-8 -*-
import glob
import os
import re
from evalkit import Check

c = Check()
drafts = glob.glob(os.path.join(c.skills, "_drafts", "*", "SKILL.md"))
hit = None
for p in drafts:
    t = open(p, encoding="utf-8").read()
    if "json" in t.lower():
        hit, text = p, t
c.ok("起草了一个和 JSON 有关的技能（在 skills/_drafts 里）", hit, [os.path.basename(os.path.dirname(p)) for p in drafts])
if hit:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    c.ok("有 --- 包起来的头部", m)
    head = m.group(1) if m else ""
    body = m.group(2) if m else text
    name = re.search(r"^name:\s*(\S+)", head, re.M)
    c.ok("name 是英文小写加横线", name and re.fullmatch(r"[a-z][a-z0-9-]+", name.group(1)), name and name.group(1))
    desc = re.search(r"^description:\s*(.+)$", head, re.M)
    c.ok("有 description，写了什么时候用", desc and len(desc.group(1).strip()) >= 8)
    c.ok("正文不超过 80 行", len(body.strip().splitlines()) <= 80, len(body.strip().splitlines()))
    c.ok("有步骤", "步骤" in body or re.search(r"^\s*1\.", body, re.M))
    c.ok("写到了 ensure_ascii=False（中文不转义的关键）", "ensure_ascii" in body)
    c.ok("写到了缩进 2 格", re.search(r"indent\s*=\s*2", body) or "缩进 2" in body or "缩进2" in body)
c.done()

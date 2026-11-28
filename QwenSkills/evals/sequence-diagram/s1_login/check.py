# -*- coding: utf-8 -*-
import os
import sys
from evalkit import Check

c = Check()
sys.path.insert(0, os.path.join(c.skills, "sequence-diagram", "scripts"))
import _seqlib as sl  # noqa: E402


def who(d, *keys):
    """按关键词找参与者（ID 或显示名里包含其中一个就算），返回 ID。"""
    for p in d.participants:
        s = (p["id"] + " " + p["label"]).lower()
        if any(k.lower() in s for k in keys):
            return p["id"]
    return None


def msgs(d, a, b):
    return [i for i, e in enumerate(d.events) if e["type"] == "msg" and e["from"] == a and e["to"] == b]


def load(name):
    t = c.read(name)
    c.ok("有 %s" % name, t)
    d = sl.parse(t or "")
    c.ok("%s 语法通过" % name, t and not d.errors, d.errors[:3])
    return d


def svg(name):
    t = c.read(name) or ""
    c.ok("渲染出了 %s" % name, "<svg" in t and "</svg>" in t)

d = load("login.mmd")
U, B, S, DB = who(d, "用户", "user"), who(d, "浏览器", "browser"), who(d, "服务器", "server"), who(d, "数据库", "database", "db")
c.ok("四个参与者都在（用户、浏览器、服务器、数据库）", all([U, B, S, DB]), [p["id"] for p in d.participants])
if all([U, B, S, DB]):
    a, b, s, r = msgs(d, U, B), msgs(d, B, S), msgs(d, S, DB), msgs(d, DB, S)
    c.ok("有 用户→浏览器、浏览器→服务器、服务器→数据库、数据库→服务器", a and b and s and r)
    c.ok("这四步顺序对", a and b and s and r and a[0] < b[0] < s[0] < r[0])
    c.ok("数据库的返回用虚线", r and d.events[r[0]]["arrow"].startswith("--"))
    kinds = [e.get("kind") for e in d.events if e["type"] in ("open", "mid")]
    c.ok("用 alt / else 画了两种结果", "alt" in kinds and "else" in kinds, kinds)
    back = msgs(d, S, B)
    c.ok("服务器给浏览器的返回有两条（成功、错误）", len(back) >= 2, len(back))
svg("login.svg")
c.done()

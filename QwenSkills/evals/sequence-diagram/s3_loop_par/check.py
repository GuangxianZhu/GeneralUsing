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

d = load("polling.mmd")
UI, C, T, P = who(d, "上位"), who(d, "控制器", "ctrl", "controller"), who(d, "温度", "temp"), who(d, "压力", "press")
c.ok("四个参与者都在", all([UI, C, T, P]), [p["label"] for p in d.participants])
ev = d.events
opens = [(i, e["kind"]) for i, e in enumerate(ev) if e["type"] == "open"]
loop_i = next((i for i, k in opens if k == "loop"), None)
par_i = next((i for i, k in opens if k == "par"), None)
c.ok("用了 loop", loop_i is not None)
c.ok("用了 par，而且在 loop 里面", loop_i is not None and par_i is not None and par_i > loop_i)
c.ok("par 有 and 分出第二条线", any(e["type"] == "mid" and e["kind"] == "and" for e in ev))
if all([UI, C, T, P]) and par_i is not None:
    depth, close_par = 0, None
    for i in range(par_i, len(ev)):
        if ev[i]["type"] == "open":
            depth += 1
        elif ev[i]["type"] == "close":
            depth -= 1
            if depth == 0:
                close_par = i
                break
    and_i = next((i for i in range(par_i, close_par or len(ev)) if ev[i]["type"] == "mid"), None)
    inside = lambda a, b, lo, hi: any(lo < i < hi for i in msgs(d, a, b))  # noqa
    c.ok("控制器读温度、读压力分在 par 的两条线里", close_par and and_i and (
        (inside(C, T, par_i, and_i) and inside(C, P, and_i, close_par)) or (inside(C, P, par_i, and_i) and inside(C, T, and_i, close_par))))
    c.ok("两个传感器都把数值返回给控制器", msgs(d, T, C) and msgs(d, P, C))
    q, r = msgs(d, UI, C), msgs(d, C, UI)
    c.ok("上位机查询在 par 之前、控制器返回在 par 之后", q and r and q[0] < par_i and close_par and r[-1] > close_par)
svg("polling.svg")
c.done()

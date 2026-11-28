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

d = load("broken.mmd")
ids = sorted(p["id"] for p in d.participants)
c.ok("参与者只有 PC、Ctrl、Pump（拼错的 Pmup 改掉了）", ids == ["Ctrl", "PC", "Pump"], ids)
texts = " ".join(e["text"] for e in d.messages())
need = ["启动请求", "启动泵", "启动完成", "转速正常", "启动成功", "启动失败", "记录日志"]
c.ok("原来的 6 条消息都还在", len(d.messages()) == 6 and all(x in texts for x in need), [e["text"] for e in d.messages()])
c.ok("文字里没有英文分号", ";" not in texts)
kinds = [e.get("kind") for e in d.events if e["type"] in ("open", "mid")]
c.ok("alt / else 结构保留", "alt" in kinds and "else" in kinds, kinds)
c.ok("Ctrl->>Pump 启动泵", any(e["from"] == "Ctrl" and e["to"] == "Pump" for e in d.messages()))
svg("broken.svg")
c.done()

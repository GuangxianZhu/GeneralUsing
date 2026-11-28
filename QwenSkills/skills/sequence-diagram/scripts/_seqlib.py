# -*- coding: utf-8 -*-
"""Mermaid sequenceDiagram 常用子集的解析器（seq_check.py 和 seq_render.py 共用）。只用标准库。

支持：participant / actor（可带 as 别名）、autonumber、消息箭头 ->> -->> -> --> -x --x -) --)（可带 +/- 激活）、
activate / deactivate、Note left of / right of / over、loop / alt / else / opt / par / and / critical / option / break / rect / end、
%% 注释、文字里的 <br>。
"""
import difflib
import re

ARROWS = ["-->>", "->>", "--x", "-x", "--)", "-)", "-->", "->"]
ID = r"[^\s:;,+\-<>()]+"
MSG_RE = re.compile(r"^(%s)\s*(%s)\s*([+-]?)\s*(%s)\s*:\s*(.*)$" % (ID, "|".join(re.escape(a) for a in ARROWS), ID))
PART_RE = re.compile(r"^(participant|actor)\s+(%s)(?:\s+as\s+(.+))?$" % ID, re.I)
NOTE_RE = re.compile(r"^note\s+(left of|right of|over)\s+(%s)(?:\s*,\s*(%s))?\s*:\s*(.*)$" % (ID, ID), re.I)
BLOCK_OPEN = ("loop", "alt", "opt", "par", "critical", "break", "rect")
BLOCK_MID = {"else": "alt", "and": "par", "option": "critical"}


class Diagram:
    def __init__(self):
        self.participants = []        # [{"id", "label", "kind", "line", "declared"}]
        self.events = []              # 按顺序：msg / note / open / mid / close / act / deact
        self.autonumber = False
        self.errors = []              # [(行号, 说明)]
        self.warnings = []

    def part(self, pid):
        for p in self.participants:
            if p["id"] == pid:
                return p
        return None

    def ensure(self, pid, line, kind="participant", label=None, declared=False):
        p = self.part(pid)
        if p is None:
            p = {"id": pid, "label": label or pid, "kind": kind, "line": line, "declared": declared, "uses": 0}
            self.participants.append(p)
        return p

    def messages(self):
        return [e for e in self.events if e["type"] == "msg"]


def split_text(t):
    return [x.strip() for x in re.split(r"<br\s*/?>", t or "", flags=re.I)]


def parse(text):
    d = Diagram()
    lines = text.replace("\r\n", "\n").split("\n")
    stack, active, header = [], {}, False
    fence = False
    for no, raw in enumerate(lines, 1):
        s = raw.strip()
        if s.startswith("```"):
            fence = True
            continue
        if not s or s.startswith("%%"):
            continue
        if not header:
            if s.lower() == "sequencediagram":
                header = True
                continue
            d.errors.append((no, "第一行要是 sequenceDiagram，现在是：%s" % s))
            header = True
            continue
        low = s.lower()
        if low == "autonumber":
            d.autonumber = True
            continue
        m = PART_RE.match(s)
        if m:
            kind, pid, label = m.group(1).lower(), m.group(2), (m.group(3) or "").strip()
            if d.part(pid) and d.part(pid)["declared"]:
                d.warnings.append((no, "参与者 %s 重复声明了" % pid))
            elif d.part(pid):
                d.warnings.append((no, "参与者 %s 在第 %d 行已经被消息用到，声明要写在用到之前（不然顺序会乱）" % (pid, d.part(pid)["line"])))
                d.part(pid).update(declared=True, kind=kind, label=label or pid)
            else:
                d.ensure(pid, no, kind, label or pid, True)
            continue
        m = MSG_RE.match(s)
        if m:
            a, arrow, act, b, txt = m.groups()
            for pid in (a, b):
                d.ensure(pid, no)["uses"] += 1
            ev = {"type": "msg", "line": no, "from": a, "to": b, "arrow": arrow, "text": txt.strip(), "act": act}
            d.events.append(ev)
            if not txt.strip():
                d.warnings.append((no, "消息 %s%s%s 没有文字" % (a, arrow, b)))
            if ";" in txt:
                d.warnings.append((no, "文字里有分号 ;，Mermaid 会把它当成换行，换成全角；或者逗号"))
            if act == "+":
                active.setdefault(b, []).append(no)
                d.events.append({"type": "act", "line": no, "who": b})
            elif act == "-":
                if not active.get(a):
                    d.errors.append((no, "-%s 要结束 %s 的激活，但 %s 现在没有激活" % (b, a, a)))
                else:
                    active[a].pop()
                    d.events.append({"type": "deact", "line": no, "who": a})
            continue
        if any(s.startswith(x) for x in ("->", "-->")) or re.search(r"(->>|-->>|->|-->)\s*:", s):
            d.errors.append((no, "箭头两边都要有参与者：%s" % s))
            continue
        m = NOTE_RE.match(s)
        if m:
            pos, p1, p2, txt = m.groups()
            for pid in filter(None, (p1, p2)):
                d.ensure(pid, no)["uses"] += 1
            if p2 and pos.lower() != "over":
                d.errors.append((no, "只有 Note over 可以跨两个参与者"))
            d.events.append({"type": "note", "line": no, "pos": pos.lower(), "who": [p for p in (p1, p2) if p], "text": txt.strip()})
            continue
        m = re.match(r"^(activate|deactivate)\s+(%s)$" % ID, s, re.I)
        if m:
            kw, pid = m.group(1).lower(), m.group(2)
            d.ensure(pid, no)
            if kw == "activate":
                active.setdefault(pid, []).append(no)
                d.events.append({"type": "act", "line": no, "who": pid})
            elif not active.get(pid):
                d.errors.append((no, "deactivate %s：%s 现在没有激活" % (pid, pid)))
            else:
                active[pid].pop()
                d.events.append({"type": "deact", "line": no, "who": pid})
            continue
        word = low.split()[0]
        if word in BLOCK_OPEN:
            label = s[len(word):].strip()
            stack.append((word, no))
            d.events.append({"type": "open", "line": no, "kind": word, "text": label})
            continue
        if word in BLOCK_MID:
            need = BLOCK_MID[word]
            if not stack or stack[-1][0] != need:
                d.errors.append((no, "%s 只能写在 %s … end 里面" % (word, need)))
            else:
                d.events.append({"type": "mid", "line": no, "kind": word, "text": s[len(word):].strip()})
            continue
        if low == "end":
            if not stack:
                d.errors.append((no, "多了一个 end，前面没有对应的 loop/alt/opt/par"))
            else:
                stack.pop()
                d.events.append({"type": "close", "line": no})
            continue
        if re.match(r"^(%s)\s*(=>|==>|<-|<<-|>>)" % ID, s) or "=>" in s:
            d.errors.append((no, "箭头写法不对：%s。只能用 ->> -->> -> --> -x --x -) --)" % s))
            continue
        if ":" not in s and re.search(r"-{1,2}>{1,2}", s):
            d.errors.append((no, "消息要有冒号和文字：A->>B: 文字。现在是：%s" % s))
            continue
        d.errors.append((no, "看不懂这一行：%s" % s))
    if not header:
        d.errors.append((1, "是空的，至少要有 sequenceDiagram 和一条消息"))
    for kind, no in stack:
        d.errors.append((no, "第 %d 行的 %s 没有 end" % (no, kind)))
    for pid, opened in active.items():
        for no in opened:
            d.warnings.append((no, "%s 在第 %d 行激活后一直没有结束（deactivate 或 -）" % (pid, no)))
    if fence:
        d.warnings.append((1, "去掉了 ``` 代码块标记（.mmd 文件里不需要）"))
    # 拼写检查：只出现一次、又和别的参与者很像
    ids = [p["id"] for p in d.participants]
    for p in d.participants:
        if p["uses"] == 0 and p["declared"]:
            d.warnings.append((p["line"], "参与者 %s 声明了但没用到" % p["id"]))
        if p["uses"] <= 1 and not p["declared"]:
            near = [x for x in difflib.get_close_matches(p["id"], [i for i in ids if i != p["id"]], 1, 0.75)]
            if near or p["id"].lower() in [i.lower() for i in ids if i != p["id"]]:
                d.warnings.append((p["line"], "参与者 %s 只出现了一次，和 %s 很像，是不是拼错了" % (p["id"], (near or ["?"])[0])))
    if header and not d.messages():
        d.errors.append((1, "一条消息都没有"))
    return d


def read(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "cp932", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")

# -*- coding: utf-8 -*-
"""检查单文件 HTML：基本头部、标签是否配对、外部引用、JS 里用到的 id 是否存在、脚本位置。只用标准库。"""
import argparse
import re
import sys
from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.problems, self.ids, self.external, self.scripts = [], [], set(), [], []
        self.in_head = False
        self.meta_charset = self.meta_viewport = False
        self._script = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        line = self.getpos()[0]
        if "id" in a:
            if a["id"] in self.ids:
                self.problems.append("第 %d 行：id=%r 重复了" % (line, a["id"]))
            self.ids.add(a["id"])
        if tag == "head":
            self.in_head = True
        if tag == "meta":
            if "charset" in a:
                self.meta_charset = True
            if a.get("name") == "viewport":
                self.meta_viewport = True
        for k in ("src", "href"):
            v = a.get(k) or ""
            if re.match(r"^(https?:)?//", v) and not (tag == "a" and k == "href"):
                self.external.append("第 %d 行 <%s %s=%s>" % (line, tag, k, v))
        if tag == "script":
            self._script = {"line": line, "head": self.in_head, "text": "", "defer": "defer" in a or a.get("type") == "module"}
        if tag not in VOID:
            self.stack.append((tag, line))

    def handle_endtag(self, tag):
        line = self.getpos()[0]
        if tag == "head":
            self.in_head = False
        if tag == "script" and self._script is not None:
            self.scripts.append(self._script)
            self._script = None
        if tag in VOID:
            return
        if not self.stack:
            self.problems.append("第 %d 行：</%s> 多余，前面没有对应的开始标签" % (line, tag))
            return
        if self.stack[-1][0] == tag:
            self.stack.pop()
            return
        names = [t for t, _ in self.stack]
        if tag in names:
            while self.stack and self.stack[-1][0] != tag:
                t, l = self.stack.pop()
                if t not in ("p", "li", "td", "tr", "th", "option"):
                    self.problems.append("第 %d 行的 <%s> 没有关闭（在第 %d 行遇到 </%s>）" % (l, t, line, tag))
            self.stack.pop()
        else:
            self.problems.append("第 %d 行：</%s> 多余" % (line, tag))

    def handle_data(self, data):
        if self._script is not None:
            self._script["text"] += data


def main():
    ap = argparse.ArgumentParser(description="检查单文件 HTML 页面的常见问题")
    ap.add_argument("file")
    ap.add_argument("--allow-external", action="store_true", help="允许引用外部资源")
    a = ap.parse_args()
    raw = open(a.file, "rb").read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        print("文件不是 UTF-8 编码，先改成 UTF-8 保存。")
        sys.exit(1)
    p = P()
    p.feed(text)
    p.close()
    problems = list(p.problems)
    if not text.lstrip().lower().startswith("<!doctype html>"):
        problems.append("开头缺 <!DOCTYPE html>")
    if not p.meta_charset:
        problems.append('缺 <meta charset="utf-8">，中文可能乱码')
    if not p.meta_viewport:
        problems.append("缺 viewport meta，手机上会缩成一小块")
    for t, l in p.stack:
        if t not in ("html", "body", "head", "p", "li"):
            problems.append("第 %d 行的 <%s> 一直没有关闭" % (l, t))
    if p.external and not a.allow_external:
        problems.append("引用了外部资源（离线打不开）：" + "；".join(p.external[:5]))
    js = "\n".join(s["text"] for s in p.scripts)
    used = set(re.findall(r"getElementById\(\s*['\"]([^'\"]+)['\"]\s*\)", js))
    used |= set(re.findall(r"querySelector(?:All)?\(\s*['\"]#([\w\-]+)['\"]\s*\)", js))
    missing = sorted(i for i in used if i not in p.ids and "${" not in i)
    if missing:
        problems.append("JS 里用到的 id 在 HTML 里不存在：" + "、".join(missing))
    for s in p.scripts:
        if s["head"] and not s["defer"] and s["text"].strip() and "DOMContentLoaded" not in s["text"] and re.search(r"getElementById|querySelector", s["text"]):
            problems.append("第 %d 行：head 里的脚本直接取元素，这时元素还没生成。把脚本挪到 body 最后" % s["line"])
    for s in p.scripts:
        t = s["text"]
        for o, c, name in (("(", ")", "圆括号"), ("{", "}", "花括号"), ("[", "]", "方括号")):
            if t.count(o) != t.count(c):
                problems.append("第 %d 行开始的脚本里%s数量不配对（%d 个 %s，%d 个 %s），可能漏写了" % (s["line"], name, t.count(o), o, t.count(c), c))
    print("%s：%s" % (a.file, "通过" if not problems else "%d 个问题" % len(problems)))
    for x in problems:
        print("  - " + x)
    print("  · 标签 id %d 个，脚本 %d 段，%d 行" % (len(p.ids), len(p.scripts), text.count("\n") + 1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

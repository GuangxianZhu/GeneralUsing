# -*- coding: utf-8 -*-
"""在项目里搜关键词（正则），按文件分组给出行号和上下文；能跳过注释和字符串里的命中。

  code_search.py 项目文件夹 "pump_start"
  code_search.py 项目文件夹 "ALM_\\w+OVER" --glob "*.h,*.c" --context 1
  code_search.py 项目文件夹 "valve_open" --code-only --word     只要代码里的、整词匹配
  code_search.py 项目文件夹 "流量" --files-only                  只列哪些文件有
  code_search.py 项目文件夹 "穿模" --all                         连 .md .txt .json 也搜（默认只搜代码文件）
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _codelib as cl  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="在项目里搜关键词", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    ap.add_argument("pattern", help="正则表达式；搜普通文字时 . ( [ 要加反斜杠")
    ap.add_argument("--glob", help="只搜这些文件，逗号隔开，比如 *.c,*.h")
    ap.add_argument("--context", type=int, default=0, help="命中行前后各带几行")
    ap.add_argument("--max", type=int, default=40, help="最多显示多少处命中（默认 40）")
    ap.add_argument("--code-only", action="store_true", help="不要注释和字符串里的命中")
    ap.add_argument("--word", action="store_true", help="整词匹配")
    ap.add_argument("--ignore-case", "-i", action="store_true")
    ap.add_argument("--files-only", action="store_true", help="只列出有命中的文件和次数")
    ap.add_argument("--all", action="store_true", help="连 .md .txt .json 这些文本文件也搜（默认只搜代码）")
    a = ap.parse_args()
    pat = a.pattern if not a.word else r"(?<![\w])(?:%s)(?![\w])" % a.pattern
    try:
        rx = re.compile(pat, re.I if a.ignore_case else 0)
    except re.error as e:
        sys.exit("正则写错了：%s。搜普通文字时 . ( [ * 前面要加反斜杠" % e)
    globs = [g.strip() for g in a.glob.split(",")] if a.glob else None
    root = os.path.abspath(a.dir)
    hits, per_file, shown = 0, [], []
    for p in cl.walk(root, cl.SOURCE if a.all else cl.CODE, globs=globs):
        text, _ = cl.read(p)
        if text is None:
            continue
        lines = text.split("\n")
        look = cl.strip(p, text).split("\n") if a.code_only else lines
        found = [i for i, l in enumerate(look) if rx.search(l)]
        if not found:
            continue
        hits += len(found)
        per_file.append((cl.rel(p, root), len(found)))
        if a.files_only:
            continue
        defs = None
        for i in found:
            if len(shown) >= a.max:
                break
            if defs is None:
                defs = cl.definitions(p, text)
            fn = cl.enclosing(defs, i + 1)
            lo, hi = max(0, i - a.context), min(len(lines), i + a.context + 1)
            block = "\n".join("%s%6d| %s" % (">" if k == i else " ", k + 1, lines[k].rstrip()[:200]) for k in range(lo, hi))
            shown.append("%s:%d%s\n%s" % (cl.rel(p, root), i + 1, "  （在函数 %s 里）" % fn["name"] if fn else "", block))
    if not hits:
        print("没搜到「%s」。试试：去掉 --word / --code-only、加 -i 忽略大小写、换个说法或只搜词的一部分。" % a.pattern)
        return
    print("「%s」命中 %d 处，在 %d 个文件里。" % (a.pattern, hits, len(per_file)))
    if a.files_only or hits > a.max:
        print("\n## 每个文件的命中数（多的在前）")
        for r, n in sorted(per_file, key=lambda x: -x[1])[:40]:
            print("- %s：%d" % (r, n))
    if not a.files_only:
        print("\n## 命中%s" % ("（只显示前 %d 处，用 --glob 缩小范围或 --max 调大）" % a.max if hits > a.max else ""))
        print("\n\n".join(shown))


if __name__ == "__main__":
    import signal
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

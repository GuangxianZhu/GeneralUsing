# -*- coding: utf-8 -*-
"""核对答案里引用的 文件:行号 对不对：把每处引用指向的那一行（或那几行）原文打出来，
如果引用旁边写的函数名/变量名在那几行里找不到，就标出来。写完答案、finish 之前跑一遍。

  cite_check.py answer.md --root C:\\work\\项目
  cite_check.py answer.md --root 项目文件夹 --only-bad      只列可疑的

认得的写法：qb/tools.py:382、blender/runner.py:244-262、（:427）这种省略了文件名的（沿用前面最近提到的文件）。
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _codelib as cl  # noqa: E402

FULL = re.compile(r"([A-Za-z0-9_\-./\\]+\.[A-Za-z0-9]{1,5}):(\d+)(?:\s*[-~]\s*(\d+))?")
BARE = re.compile(r"(?<![\w./\\])[:：](\d+)(?:\s*[-~]\s*(\d+))?")
IDENT = re.compile(r"`([^`]{2,80})`")


def find_file(root, ref, cache={}):
    ref = ref.replace("\\", "/").lstrip("./")
    p = os.path.join(root, ref)
    if os.path.isfile(p):
        return p
    if ref not in cache:                     # 只写了文件名或路径的后半段：在项目里找唯一匹配
        hits = [x for x in cl.walk(root, cl.SOURCE) if cl.rel(x, root).endswith(ref)]
        cache[ref] = hits[0] if len(hits) == 1 else None
    return cache[ref]


STOP = {"self", "cls", "this", "return", "true", "false", "none", "null", "def", "void", "int"}
CODE_EXT = r"(?:py|pyw|c|h|cpp|cc|cxx|hpp|hh|cs|java|js|ts|go|rs|bas|vb|vbs|sql|ino)"
MENTION = re.compile(r"[A-Za-z0-9_\-./\\]+\." + CODE_EXT + r"\b")


def names_near(line, pos):
    """引用前面紧挨着的反引号里的名字（同一行、30 字以内），用来核对。文件名、路径不算。"""
    best = None
    for m in IDENT.finditer(line[:pos]):
        raw = m.group(1)
        if re.search(r"[/\\]|:\d", raw) or re.fullmatch(r"[\w\-.]+\." + CODE_EXT, raw):   # 路径、文件名、引用本身
            continue
        if pos - m.end() <= 30:
            best = raw
    if not best:
        return []
    out = []
    for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", best):
        last = tok.split(".")[-1]
        if len(last) >= 3 and last.lower() not in STOP and last not in out:
            out.append(last)
    return out[:4]


def main():
    ap = argparse.ArgumentParser(description="核对答案里的 文件:行号 引用", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("answer")
    ap.add_argument("--root", required=True, help="项目文件夹")
    ap.add_argument("--only-bad", action="store_true")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    text, _ = cl.read(a.answer)
    if text is None:
        sys.exit("读不了 %s" % a.answer)
    files, defs_cache = {}, {}
    last_file = None
    n = bad = missing = 0
    out = []
    for ln, line in enumerate(text.split("\n"), 1):
        spans = []
        for m in FULL.finditer(line):
            spans.append((m.start(), m.end(), m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))))
        for m in BARE.finditer(line):
            if any(s <= m.start() < e for s, e, *_ in spans):
                continue
            spans.append((m.start(), m.end(), None, int(m.group(1)), int(m.group(2) or m.group(1))))
        for m in MENTION.finditer(line):               # 只提到文件名、没带行号：给后面的 （:123） 当默认文件
            if any(s <= m.start() < e for s, e, *_ in spans):
                continue
            spans.append((m.start(), m.end(), m.group(0), None, None))
        for s, e, ref, lo, hi in sorted(spans, key=lambda t: t[0]):
            if lo is None:
                p = find_file(root, ref)
                if p:
                    last_file = p
                continue
            if ref:
                p = find_file(root, ref)
                if p is None:
                    out.append("✗ 答案第 %d 行：%s 在项目里找不到（或者有多个同名文件，写全路径）" % (ln, ref))
                    missing += 1
                    continue
                last_file = p
            elif last_file is None:
                continue
            p = last_file
            if p not in files:
                t, _ = cl.read(p)
                files[p] = (t or "").split("\n")
            src = files[p]
            n += 1
            if hi < lo or lo < 1 or hi > len(src):
                out.append("✗ 答案第 %d 行：%s:%d-%d 超出文件范围（文件只有 %d 行）" % (ln, cl.rel(p, root), lo, hi, len(src)))
                bad += 1
                continue
            names = names_near(line, s)
            body = "\n".join(src[max(0, lo - 2):hi + 1])      # 前后各放宽一行
            lost = names if names and not any(w in body for w in names) else []   # 一个都对不上才算可疑
            if lost:                                   # 名字是这段代码所在的函数（「在 X 里，第 a-b 行」）也算对
                if p not in defs_cache:
                    defs_cache[p] = cl.definitions(p, "\n".join(src))
                fn = cl.enclosing(defs_cache[p], lo)
                if fn and fn["name"].split("::")[-1] in names:
                    lost = []
            mark = "⚠" if lost else "✓"
            if lost:
                bad += 1
            if a.only_bad and not lost:
                continue
            shown = src[lo - 1].strip()[:110]
            more = "（共 %d 行）" % (hi - lo + 1) if hi > lo else ""
            out.append("%s 答案第 %d 行 → %s:%s%s  %s%s" % (
                mark, ln, cl.rel(p, root), lo if lo == hi else "%d-%d" % (lo, hi), more, shown,
                "\n    这几行里没有：%s。行号可能写错了，用 show.py 或 code_search.py 重新确认" % "、".join(lost) if lost else ""))
    print("核对了 %d 处引用：%d 处可疑，%d 处文件找不到。" % (n, bad, missing))
    print("\n".join(out[:120]))
    if bad or missing:
        print("\n下一步：把可疑的那几处重新查一遍（show.py --func 名字 能直接看到定义在第几行），改好 answer.md 再跑一次。")
    sys.exit(1 if bad or missing else 0)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

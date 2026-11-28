# -*- coding: utf-8 -*-
"""读代码的一小段，带行号。不要整个大文件读进来。

  show.py src/tank.c --lines 120-180          读第 120 到 180 行
  show.py src/tank.c --func tank_fill          读整个函数（自动找起止行）
  show.py 项目文件夹 --func tank_fill          在整个项目里找这个函数的定义再读
  show.py src/tank.c --around 152 --context 15 读第 152 行前后各 15 行
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _codelib as cl  # noqa: E402


BUDGET = 3500   # 一次最多输出这么多字：再多会被工具循环从中间截掉，模型就看不全了


def dump(p, text, lo, hi, cap, root):
    lines = text.split("\n")
    lo, hi = max(1, lo), min(len(lines), hi)
    want_hi = hi
    if hi - lo + 1 > cap:
        hi = lo + cap - 1
    out, used, last = [], 0, lo - 1
    for k in range(lo, hi + 1):
        row = "%6d| %s" % (k, lines[k - 1].rstrip())
        if used + len(row) > BUDGET and out:
            break
        out.append(row)
        used += len(row) + 1
        last = k
    print("## %s 第 %d-%d 行（共 %d 行）" % (cl.rel(p, root), lo, last, len(lines)))
    print("\n".join(out))
    if last < want_hi:
        print("…（一次只显示到第 %d 行。接着读：--lines %d-%d）" % (last, last + 1, want_hi))


def main():
    ap = argparse.ArgumentParser(description="读代码的一小段", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--lines", help="起-止，比如 120-180")
    ap.add_argument("--func", help="函数名（类方法可以写 Class::method 或只写 method）")
    ap.add_argument("--around", type=int, help="以这一行为中心")
    ap.add_argument("--context", type=int, default=15)
    ap.add_argument("--max", type=int, default=200, help="一次最多显示多少行（默认 200）")
    a = ap.parse_args()
    root = os.path.abspath(a.path)
    if not os.path.exists(root):
        sys.exit("路径不存在：%s" % a.path)
    if a.func:
        want = a.func.split("::")[-1]
        found = []
        for p in cl.walk(root, cl.CODE):
            text, _ = cl.read(p)
            if text is None:
                continue
            for d in cl.definitions(p, text):
                if d["kind"] in ("function", "method", "class", "struct") and (d["name"] == a.func or d["name"].split("::")[-1] == want):
                    found.append((p, text, d))
        if not found:
            sys.exit("没找到函数 %s 的定义。用 code_search.py 搜一下名字，可能是宏或者在别的目录。" % a.func)
        if len(found) > 1:
            print("找到 %d 处定义：%s\n" % (len(found), "、".join("%s:%d" % (cl.rel(p, root), d["start"]) for p, _, d in found)))
        for p, text, d in found[:3]:
            dump(p, text, d["start"] - 3, d["end"], a.max, root)
            print()
        return
    if os.path.isdir(root):
        sys.exit("--lines / --around 要给一个文件，不是文件夹")
    text, enc = cl.read(root)
    if text is None:
        sys.exit("这是二进制文件，读不了。")
    if a.around:
        dump(root, text, a.around - a.context, a.around + a.context, a.max, root)
    elif a.lines:
        try:
            lo, hi = [int(x) for x in a.lines.replace(" ", "").split("-")]
        except ValueError:
            sys.exit("--lines 写成 起-止，比如 120-180")
        dump(root, text, lo, hi, a.max, root)
    else:
        n = text.count("\n") + 1
        if n > a.max:
            print("这个文件有 %d 行，太长了，不整个显示。先用 outline.py 看它定义了什么，再用 --func 或 --lines 读需要的部分。" % n)
            dump(root, text, 1, 40, 40, root)
        else:
            dump(root, text, 1, n, a.max, root)


if __name__ == "__main__":
    import signal
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

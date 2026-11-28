# -*- coding: utf-8 -*-
"""列出文件里定义了什么：函数、类/结构体、宏（#define），带行号范围和签名。给文件夹就逐个文件列（简略）。

  outline.py src/tank.c
  outline.py src/ --kind function        只看函数
  outline.py src/ --kind macro --filter ALM_    只看名字里带 ALM_ 的宏
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _codelib as cl  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="列出定义了什么", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--kind", choices=["function", "macro", "class", "struct", "enum", "all"], default="all")
    ap.add_argument("--filter", help="名字里包含这段文字的才列")
    ap.add_argument("--max", type=int, default=150, help="最多列多少项")
    a = ap.parse_args()
    root = os.path.abspath(a.path)
    if not os.path.exists(root):
        sys.exit("路径不存在：%s" % a.path)
    single = os.path.isfile(root)
    count = 0
    for p in cl.walk(root, cl.CODE):
        text, enc = cl.read(p)
        if text is None:
            continue
        ds = cl.definitions(p, text)
        if a.kind != "all":
            ds = [d for d in ds if d["kind"] == a.kind or (a.kind == "function" and d["kind"] == "method")]
        if a.filter:
            ds = [d for d in ds if a.filter.lower() in d["name"].lower()]
        if not ds:
            continue
        print("\n## %s（%d 行，%s）" % (cl.rel(p, root) if not single else os.path.basename(p), text.count("\n") + 1, enc))
        hidden = 0
        if not single and len(ds) > 12:                 # 文件夹模式下一个文件定义太多就只列前几个
            hidden, ds = len(ds) - 8, ds[:8]
        for d in ds:
            if count >= a.max:
                print("…（到了 --max %d 的上限，用 --kind / --filter 缩小范围）" % a.max)
                return
            count += 1
            rng = "%d" % d["start"] if d["start"] == d["end"] else "%d-%d" % (d["start"], d["end"])
            if single or d["kind"] == "macro":
                print("- [%s] %s  行 %s  %s" % (d["kind"], d["name"], rng, d["sig"] if d["sig"] != d["name"] else ""))
            else:
                print("- [%s] %s  行 %s" % (d["kind"], d["name"], rng))
        if hidden:
            print("- …还有 %d 个，看全部用 outline.py %s" % (hidden, cl.rel(p, root)))
    if not count:
        print("没找到定义。这个文件可能不是代码，或者语言不支持（支持 C/C++/C#/Java/JS/TS/Go/Python 等）。")
    else:
        print("\n下一步：show.py 文件 --func 函数名 读某个函数；refs.py 查谁调用了它。")


if __name__ == "__main__":
    import signal
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

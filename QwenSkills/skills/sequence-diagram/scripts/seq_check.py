# -*- coding: utf-8 -*-
"""检查 Mermaid 时序图（.mmd）的语法，并列出参与者和消息顺序，方便核对内容。

  seq_check.py diagram.mmd
  seq_check.py diagram.mmd --list      另外按顺序列出每条消息（核对流程用）

有错误时退出码 1，并给出行号和改法。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _seqlib as sl  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="检查 Mermaid 时序图的语法", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--list", action="store_true", help="按顺序列出每条消息")
    a = ap.parse_args()
    d = sl.parse(sl.read(a.file))
    if d.errors:
        print("%s：%d 个错误" % (a.file, len(d.errors)))
        for no, msg in d.errors:
            print("  - 第 %d 行：%s" % (no, msg))
    else:
        print("%s：语法通过。%d 个参与者，%d 条消息。" % (a.file, len(d.participants), len(d.messages())))
    for no, msg in d.warnings:
        print("  · 提醒（第 %d 行）：%s" % (no, msg))
    print("参与者（从左到右）：" + "、".join("%s(%s)" % (p["id"], p["label"]) if p["label"] != p["id"] else p["id"] for p in d.participants))
    if a.list:
        depth = 0
        for e in d.events:
            if e["type"] == "msg":
                print("  %s%s %s %s：%s" % ("  " * depth, e["from"], e["arrow"], e["to"], e["text"]))
            elif e["type"] == "note":
                print("  %s[Note %s %s] %s" % ("  " * depth, e["pos"], ",".join(e["who"]), e["text"]))
            elif e["type"] == "open":
                print("  %s%s %s" % ("  " * depth, e["kind"], e["text"]))
                depth += 1
            elif e["type"] == "mid":
                print("  %s%s %s" % ("  " * (depth - 1), e["kind"], e["text"]))
            elif e["type"] == "close":
                depth -= 1
                print("  %send" % ("  " * depth))
    if not d.errors:
        print("下一步：seq_render.py %s --html 画出来。" % a.file)
    sys.exit(1 if d.errors else 0)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

# -*- coding: utf-8 -*-
"""在一个或多个 Excel 文件的所有工作表里搜值，告诉你在哪个文件、哪张表、哪个格子，以及那一行的内容。

  xlsx_find.py 文件.xlsx "ALM_2103"
  xlsx_find.py 文件夹 "流量計" --max 30            搜文件夹里所有 xlsx
  xlsx_find.py a.xlsx b.xlsx "^P-\\d+$" --regex      正则
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _xlsxlib as xl  # noqa: E402


def files_of(paths):
    for p in paths:
        if os.path.isdir(p):
            for d, _, names in os.walk(p):
                for n in sorted(names):
                    if n.lower().endswith((".xlsx", ".xlsm")) and not n.startswith("~$"):
                        yield os.path.join(d, n)
        else:
            yield p


def main():
    ap = argparse.ArgumentParser(description="在 Excel 里搜值", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="文件或文件夹……，最后一个是要搜的内容")
    ap.add_argument("--regex", action="store_true")
    ap.add_argument("--exact", action="store_true", help="整格完全相等才算")
    ap.add_argument("-i", "--ignore-case", action="store_true")
    ap.add_argument("--max", type=int, default=30)
    a = ap.parse_args()
    if len(a.paths) < 2:
        sys.exit("要给文件（或文件夹）和要搜的内容")
    *paths, query = a.paths
    flags = re.I if a.ignore_case else 0
    if a.regex:
        try:
            rx = re.compile(query, flags)
        except re.error as e:
            sys.exit("正则写错了：%s" % e)
        hit = lambda s: rx.search(s)  # noqa
    elif a.exact:
        hit = lambda s: (s.lower() == query.lower()) if a.ignore_case else s == query  # noqa
    else:
        q = query.lower() if a.ignore_case else query
        hit = lambda s: q in (s.lower() if a.ignore_case else s)  # noqa
    shown, total, per = [], 0, {}
    for f in files_of(paths):
        try:
            book = xl.Book(f)
        except xl.XlsxError as e:
            print("跳过：%s" % e)
            continue
        for name, _, _ in book.sheets:
            for r, vals in book.rows(name):
                for c, v in vals.items():
                    if hit(xl.fmt(v)):
                        total += 1
                        per[(f, name)] = per.get((f, name), 0) + 1
                        if len(shown) < a.max:
                            row = "  ".join("%s=%s" % (xl.col_letter(k), xl.fmt(vals[k])[:20]) for k in sorted(vals)[:10])
                            shown.append("- %s ·「%s」!%s%d：%s\n    整行：%s" % (os.path.basename(f), name, xl.col_letter(c), r, xl.fmt(v)[:60], row))
    if not total:
        print("没搜到「%s」。试试 -i 忽略大小写、只搜一部分文字，或者 --regex。" % query)
        return
    print("「%s」找到 %d 处：" % (query, total))
    for (f, n), k in sorted(per.items(), key=lambda x: -x[1])[:20]:
        print("  %s「%s」：%d 处" % (os.path.basename(f), n, k))
    print("\n" + "\n".join(shown))
    if total > a.max:
        print("…（只显示前 %d 处）" % a.max)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

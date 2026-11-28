# -*- coding: utf-8 -*-
"""从 Excel 的一张表里取数据：筛选、选列、分组汇总、排序，输出 Markdown 表格或 CSV。流式读，大文件也行。

  xlsx_query.py 文件.xlsx --sheet 报警一览 --where "等级=重故障" --cols 代码,名称,对策
  xlsx_query.py 文件.xlsx --sheet 2 --header 3 --group 工程 --count --sum 不良数
  xlsx_query.py 文件.xlsx --where "日期>=2026-11-01" --where "名称~流量" --out 结果.csv
  xlsx_query.py 文件.xlsx --columns          只列出表头（列名），不取数据
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _xlsxlib as xl  # noqa: E402


def md(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        out.append("| " + " | ".join(xl.fmt(x).replace("|", "/").replace("\n", " ")[:60] for x in r) + " |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="从 Excel 表里取数据", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--sheet", help="表名或序号（从 1 开始），默认第一张")
    ap.add_argument("--header", type=int, help="表头在第几行（默认自动猜）")
    ap.add_argument("--columns", action="store_true", help="只列出列名")
    ap.add_argument("--where", action="append", default=[], help="筛选，可以写多个（都要满足）")
    ap.add_argument("--cols", help="只要这些列，逗号隔开")
    ap.add_argument("--group", help="按这些列分组，逗号隔开")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--sum", help="分组后求和的列")
    ap.add_argument("--mean", help="分组后求平均的列")
    ap.add_argument("--sort", help="排序列，前面加 - 是从大到小")
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--out", help="结果写进文件：.csv（Excel 能直接开）或 .md")
    a = ap.parse_args()
    try:
        book = xl.Book(a.file)
        sheet = book.sheet(a.sheet)[0]
        header, cols, recs = xl.records(book, sheet, a.header)
        if not cols:
            sys.exit("「%s」第 %s 行不像表头（是空的）。用 --header 指定，或先用 xlsx_info.py 看一下。" % (sheet, header))
        if a.columns:
            print("「%s」表头在第 %d 行，共 %d 列：" % (sheet, header, len(cols)))
            print("\n".join("- %s" % c for c in cols))
            return
        sp = lambda s: [x.strip() for x in s.split(",") if x.strip()] if s else []  # noqa
        for c in sp(a.cols) + sp(a.group) + sp(a.sum) + sp(a.mean):
            if c not in cols:
                near = [x for x in cols if c.lower() in x.lower()]
                sys.exit("列名「%s」不存在。%s用 --columns 看全部列名。" % (c, "你是不是想要：%s。" % "、".join(near[:3]) if near else ""))
        filters = [xl.make_filter(w, cols) for w in a.where]
        total = matched = 0
        if a.group:
            keys = sp(a.group)
            agg = {}
            for r, rec in recs:
                total += 1
                if not all(f(rec) for f in filters):
                    continue
                matched += 1
                g = agg.setdefault(tuple(xl.fmt(rec.get(k, "")) for k in keys), {"n": 0, "s": {}, "m": {}})
                g["n"] += 1
                for c in sp(a.sum):
                    g["s"][c] = g["s"].get(c, 0.0) + (xl.num(rec.get(c)) or 0.0)
                for c in sp(a.mean):
                    v = xl.num(rec.get(c))
                    if v is not None:
                        s, n = g["m"].get(c, (0.0, 0))
                        g["m"][c] = (s + v, n + 1)
            head = keys + (["行数"] if a.count else []) + ["%s 合计" % c for c in sp(a.sum)] + ["%s 平均" % c for c in sp(a.mean)]
            table = []
            for k, g in agg.items():
                row = list(k) + ([g["n"]] if a.count else [])
                row += [round(g["s"].get(c, 0.0), 6) for c in sp(a.sum)]
                row += [round(g["m"][c][0] / g["m"][c][1], 6) if c in g["m"] else "-" for c in sp(a.mean)]
                table.append(row)
        else:
            head = sp(a.cols) or cols
            table = []
            for r, rec in recs:
                total += 1
                if not all(f(rec) for f in filters):
                    continue
                matched += 1
                if a.out or a.sort or len(table) < a.limit:
                    table.append([r] + [rec.get(c, "") for c in head])
            head = ["行号"] + head
        if a.sort:
            name = a.sort.lstrip("-")
            if name not in head:
                sys.exit("--sort 的列「%s」不在结果里。结果的列：%s" % (name, "、".join(head)))
            i = head.index(name)
            table.sort(key=lambda r: (xl.num(r[i]) is None, xl.num(r[i]) if xl.num(r[i]) is not None else xl.fmt(r[i])),
                       reverse=a.sort.startswith("-"))
        print("「%s」表头第 %d 行，数据 %d 行，符合条件 %d 行，结果 %d 行%s" % (
            sheet, header, total, matched, len(table) if a.group else matched,
            "（下面只显示前 %d 行）" % a.limit if len(table) > a.limit or (not a.group and matched > a.limit) else ""))
        print(md(head, table[:a.limit]))
        if a.out:
            if a.out.lower().endswith(".md"):
                open(a.out, "w", encoding="utf-8").write(md(head, table) + "\n")
            else:
                with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(head)
                    w.writerows([[xl.fmt(x) for x in r] for r in table])
            print("\n已写入 %s（%d 行）" % (a.out, len(table)))
    except xl.XlsxError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

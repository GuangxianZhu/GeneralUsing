# -*- coding: utf-8 -*-
"""CSV 筛选 + 分组汇总，输出 Markdown 表格。只用标准库。

例子：
  csv_query.py sales.csv --where "region=东" --group product --sum amount
  csv_query.py sales.csv --where "amount>1000" --cols date,product,amount --limit 20
  csv_query.py sales.csv --group region --count --mean amount --out result.md
"""
import argparse
import csv
import io
import re
import sys

ENCODINGS = ("utf-8-sig", "utf-8", "cp932", "gbk")


def read_rows(path, force=None):
    raw = open(path, "rb").read()
    for enc in ([force] if force else ENCODINGS):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", "replace")
    try:
        delim = csv.Sniffer().sniff(text[:4096], delimiters=",\t;|").delimiter
    except csv.Error:
        delim = ","
    return list(csv.DictReader(io.StringIO(text), delimiter=delim))


def num(s):
    try:
        return float(str(s).strip().replace(",", ""))
    except ValueError:
        return None


def make_filter(expr, cols):
    m = re.match(r"^\s*(.+?)\s*(>=|<=|!=|=|>|<|~)\s*(.*)$", expr)
    if not m:
        sys.exit("--where 写法不对：%r。要写成 列名=值、列名>数字、列名~包含的文字" % expr)
    col, op, val = m.groups()
    if col not in cols:
        sys.exit("--where 里的列名 %r 不存在。有：%s" % (col, "、".join(cols)))

    def f(r):
        v = r.get(col, "")
        if op == "~":
            return val in v
        if op in ("=", "!="):
            same = v.strip() == val or (num(v) is not None and num(v) == num(val))
            return same if op == "=" else not same
        a, b = num(v), num(val)
        if a is None or b is None:
            return False
        return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
    return f


def md_table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        out.append("| " + " | ".join("%.2f" % x if isinstance(x, float) else str(x) for x in r) + " |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="CSV 筛选 + 分组汇总，输出 Markdown 表格", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--where", action="append", default=[], help="筛选条件，可以写多个：列名=值 / 列名>数字 / 列名~文字")
    ap.add_argument("--group", help="按哪一列分组（多列用逗号隔开）")
    ap.add_argument("--sum", help="分组后求和的列（逗号隔开）")
    ap.add_argument("--mean", help="分组后求平均的列（逗号隔开）")
    ap.add_argument("--count", action="store_true", help="分组后计数")
    ap.add_argument("--cols", help="不分组时只显示这些列（逗号隔开）")
    ap.add_argument("--sort", help="按哪一列排序，前面加 - 表示从大到小")
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--out", help="把结果表格写进这个文件")
    ap.add_argument("--encoding", help="指定编码（自动判断出来是乱码时用，比如 gbk / cp932）")
    a = ap.parse_args()

    rows = read_rows(a.file, a.encoding)
    cols = list(rows[0].keys()) if rows else []
    for w in a.where:
        rows = [r for r in rows if make_filter(w, cols)(r)]
    split = lambda s: [x.strip() for x in s.split(",") if x.strip()] if s else []  # noqa
    for c in split(a.group) + split(a.sum) + split(a.mean) + split(a.cols):
        if c not in cols:
            sys.exit("列名 %r 不存在。有：%s" % (c, "、".join(cols)))

    if a.group:
        keys = split(a.group)
        groups = {}
        for r in rows:
            groups.setdefault(tuple(r[k] for k in keys), []).append(r)
        head = keys + (["行数"] if a.count else []) + ["%s 合计" % c for c in split(a.sum)] + ["%s 平均" % c for c in split(a.mean)]
        table = []
        for k, rs in groups.items():
            line = list(k) + ([len(rs)] if a.count else [])
            for c in split(a.sum):
                line.append(float(sum(num(r[c]) or 0 for r in rs)))
            for c in split(a.mean):
                vs = [num(r[c]) for r in rs if num(r[c]) is not None]
                line.append(float(sum(vs) / len(vs)) if vs else "-")
            table.append(line)
    else:
        head = split(a.cols) or cols
        table = [[r[c] for c in head] for r in rows]

    if a.sort:
        desc = a.sort.startswith("-")
        name = a.sort.lstrip("-")
        if name not in head:
            sys.exit("--sort 的列 %r 不在结果里。结果的列：%s" % (name, "、".join(head)))
        i = head.index(name)
        table.sort(key=lambda r: (num(r[i]) is None, num(r[i]) if num(r[i]) is not None else str(r[i])), reverse=desc)
    text = "筛选后 %d 行，结果 %d 行%s\n\n%s" % (len(rows), len(table), "（只显示前 %d 行）" % a.limit if len(table) > a.limit else "",
                                          md_table(head, table[:a.limit]))
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(md_table(head, table) + "\n")
        print("\n已写入 " + a.out)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

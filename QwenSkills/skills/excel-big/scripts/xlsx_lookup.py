# -*- coding: utf-8 -*-
"""跨表 / 跨文件对照（像 VLOOKUP）：拿左表每一行的键，到右表里找同一个键，把右表的列拼过来。
还会报告：左表里哪些键在右表找不到、右表里哪些键重复。

  xlsx_lookup.py --left 报警.xlsx:报警一览 --right 参数.xlsx:参数表 --on 信号名 --take 地址,单位
  xlsx_lookup.py --left a.xlsx --right b.xlsx:2 --left-key 代码 --right-key コード --take 名称 --out 对照.csv
  （文件:表名 的表名可以省略，默认第一张；表头行用 --left-header / --right-header 指定）
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _xlsxlib as xl  # noqa: E402


def split_spec(s):
    if ":" in s and not os.path.exists(s):
        i = s.rindex(":")
        if os.path.exists(s[:i]):
            return s[:i], s[i + 1:]
    return s, None


def load(spec, header, need):
    path, sheet = split_spec(spec)
    book = xl.Book(path)
    name = book.sheet(sheet)[0]
    h, cols, recs = xl.records(book, name, header)
    for c in need:
        if c and c not in cols:
            near = [x for x in cols if c.lower() in x.lower()]
            raise xl.XlsxError("%s「%s」里没有列「%s」。%s有：%s" % (os.path.basename(path), name, c,
                               "你是不是想要：%s。" % "、".join(near[:3]) if near else "", "、".join(cols[:30])))
    return "%s「%s」" % (os.path.basename(path), name), cols, recs


def norm_key(v, loose):
    s = xl.fmt(v).strip()
    return s.upper().replace(" ", "").replace("　", "") if loose else s


def main():
    ap = argparse.ArgumentParser(description="跨表 / 跨文件对照", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--left", required=True, help="文件.xlsx 或 文件.xlsx:表名")
    ap.add_argument("--right", required=True)
    ap.add_argument("--on", help="两边列名一样时用这个")
    ap.add_argument("--left-key")
    ap.add_argument("--right-key")
    ap.add_argument("--take", help="从右表拿哪些列，逗号隔开（默认全部）")
    ap.add_argument("--keep", help="左表保留哪些列，逗号隔开（默认只保留键）")
    ap.add_argument("--left-header", type=int)
    ap.add_argument("--right-header", type=int)
    ap.add_argument("--loose", action="store_true", help="键比较时忽略大小写和空格")
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--out", help="结果写进 .csv")
    a = ap.parse_args()
    lk, rk = a.left_key or a.on, a.right_key or a.on
    if not lk or not rk:
        sys.exit("要给 --on（两边列名一样），或者 --left-key 和 --right-key")
    sp = lambda s: [x.strip() for x in s.split(",") if x.strip()] if s else []  # noqa
    try:
        rname, rcols, rrecs = load(a.right, a.right_header, [rk] + sp(a.take))
        index, dup = {}, {}
        for r, rec in rrecs:
            k = norm_key(rec.get(rk, ""), a.loose)
            if not k:
                continue
            if k in index:
                dup[k] = dup.get(k, 1) + 1
            else:
                index[k] = (r, rec)
        take = sp(a.take) or [c for c in rcols if c != rk]
        lname, lcols, lrecs = load(a.left, a.left_header, [lk] + sp(a.keep))
        keep = sp(a.keep) or [lk]
        head = keep + ["右表行号"] + take
        out, miss, n = [], [], 0
        for r, rec in lrecs:
            k = norm_key(rec.get(lk, ""), a.loose)
            if not k:
                continue
            n += 1
            hit = index.get(k)
            if not hit:
                miss.append(xl.fmt(rec.get(lk)))
                out.append([rec.get(c, "") for c in keep] + ["（没找到）"] + [""] * len(take))
            else:
                out.append([rec.get(c, "") for c in keep] + [hit[0]] + [hit[1].get(c, "") for c in take])
    except xl.XlsxError as e:
        sys.exit(str(e))
    print("左：%s %d 行，右：%s %d 个键。对上 %d 行，没对上 %d 行。" % (lname, n, rname, len(index), n - len(miss), len(miss)))
    if miss:
        uniq = list(dict.fromkeys(miss))
        print("没对上的键 %d 个（前 15 个）：" % len(uniq) + "、".join(uniq[:15]) + ("" if a.loose else "。如果只是大小写、空格不同，加 --loose 再试"))
    if dup:
        print("注意：右表里有 %d 个键重复出现，只用了第一次出现的那行：%s" % (len(dup), "、".join("%s(%d次)" % kv for kv in list(dup.items())[:8])))
    print()
    print("| " + " | ".join(head) + " |\n|" + "---|" * len(head))
    for row in out[:a.limit]:
        print("| " + " | ".join(xl.fmt(x)[:40].replace("|", "/") for x in row) + " |")
    if len(out) > a.limit:
        print("…（只显示前 %d 行，全部结果用 --out 写进文件）" % a.limit)
    if a.out:
        with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(head)
            w.writerows([[xl.fmt(x) for x in r] for r in out])
        print("\n已写入 %s（%d 行）" % (a.out, len(out)))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

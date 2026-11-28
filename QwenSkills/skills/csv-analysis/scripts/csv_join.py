# -*- coding: utf-8 -*-
"""两个 CSV 按键关联（像 VLOOKUP），可以按日期取「当时有效」的那一行（价格表、参数版本表常用）。

  csv_join.py orders.csv prices.csv --on 品番 --take 单价 --out joined.csv
  csv_join.py orders.csv price_history.csv --on 品番 --asof 订单日期 生效日 --take 单价 --out joined.csv
      ↑ 每个订单取「生效日 <= 订单日期」里最新的那一行价格
  csv_join.py a.csv b.csv --left-key 代码 --right-key コード --take 名称

结果写成 CSV（--out），之后可以接着用 csv_query.py 汇总；加 --calc "金额=数量*单价" 可以顺便算一列。
"""
import argparse
import bisect
import csv
import io
import os
import re
import sys

ENCODINGS = ("utf-8-sig", "utf-8", "cp932", "gbk")


def read_rows(path, enc=None):
    raw = open(path, "rb").read()
    for e in ([enc] if enc else ENCODINGS):
        try:
            text = raw.decode(e)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", "replace")
    try:
        delim = csv.Sniffer().sniff(text[:4096], delimiters=",\t;|").delimiter
    except csv.Error:
        delim = ","
    rows = list(csv.DictReader(io.StringIO(text), delimiter=delim))
    return rows, list(rows[0].keys()) if rows else []


def norm_date(s):
    """2026/11/5、2026-11-05、2026.11.5 → 2026-11-05（能比较大小）。其他原样返回。"""
    m = re.match(r"^\s*(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(.*)$", s or "")
    return "%s-%02d-%02d%s" % (m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)) if m else (s or "").strip()


def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser(description="两个 CSV 按键关联，可按日期取当时有效的行", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("left")
    ap.add_argument("right")
    ap.add_argument("--on")
    ap.add_argument("--left-key")
    ap.add_argument("--right-key")
    ap.add_argument("--asof", nargs=2, metavar=("左表日期列", "右表生效日列"))
    ap.add_argument("--take", help="从右表拿哪些列，逗号隔开（默认全部）")
    ap.add_argument("--calc", action="append", default=[], help="新列=表达式，比如 金额=数量*单价（只支持 + - * / 和列名）")
    ap.add_argument("--encoding")
    ap.add_argument("--out")
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    lk, rk = a.left_key or a.on, a.right_key or a.on
    if not lk or not rk:
        sys.exit("要给 --on，或者 --left-key 和 --right-key")
    L, lcols = read_rows(a.left, a.encoding)
    R, rcols = read_rows(a.right, a.encoding)
    for c, cols, side in ((lk, lcols, "左表"), (rk, rcols, "右表")):
        if c not in cols:
            sys.exit("%s里没有列「%s」。有：%s" % (side, c, "、".join(cols)))
    if a.asof:
        for c, cols, side in ((a.asof[0], lcols, "左表"), (a.asof[1], rcols, "右表")):
            if c not in cols:
                sys.exit("--asof 的%s列「%s」不存在。有：%s" % (side, c, "、".join(cols)))
    take = [x.strip() for x in a.take.split(",")] if a.take else [c for c in rcols if c != rk]
    for c in take:
        if c not in rcols:
            sys.exit("右表里没有列「%s」。有：%s" % (c, "、".join(rcols)))
    index = {}
    for r in R:
        index.setdefault(r[rk].strip(), []).append(r)
    if a.asof:
        for k in index:
            index[k].sort(key=lambda r: norm_date(r[a.asof[1]]))
    out, miss, early = [], [], []
    for r in L:
        k = r[lk].strip()
        cand = index.get(k)
        hit = None
        if cand:
            if a.asof:
                dates = [norm_date(x[a.asof[1]]) for x in cand]
                i = bisect.bisect_right(dates, norm_date(r[a.asof[0]]))
                hit = cand[i - 1] if i > 0 else None
                if hit is None:
                    early.append("%s(%s)" % (k, r[a.asof[0]]))
            else:
                hit = cand[0]
        elif k:
            miss.append(k)
        row = dict(r)
        for c in take:
            row[c] = hit[c] if hit else ""
        for expr in a.calc:
            name, _, formula = expr.partition("=")
            py = formula
            for c in sorted(set(lcols) | set(take), key=len, reverse=True):
                if c in py:
                    v = num(row.get(c, ""))
                    py = py.replace(c, repr(v if v is not None else float("nan")))
            if not re.fullmatch(r"[\d\s.+\-*/()eainf']+", py.replace("nan", "")):
                sys.exit("--calc 只支持列名和 + - * / ( )：%s" % expr)
            try:
                v = eval(py, {"__builtins__": {}}, {"nan": float("nan")})
                row[name.strip()] = "" if v != v else round(v, 6)
            except ZeroDivisionError:
                row[name.strip()] = ""
        out.append(row)
    head = lcols + [c for c in take if c not in lcols] + [e.partition("=")[0].strip() for e in a.calc]
    ok = sum(1 for r in out if all(r.get(c, "") != "" for c in take))
    print("左表 %d 行，对上 %d 行。" % (len(L), ok))
    if miss:
        print("右表里没有的键 %d 个：%s" % (len(set(miss)), "、".join(list(dict.fromkeys(miss))[:10])))
    if early:
        print("日期早于所有生效日、取不到值的 %d 行：%s" % (len(early), "、".join(early[:10])))
    if a.out:
        with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=head, extrasaction="ignore")
            w.writeheader()
            w.writerows(out)
        print("已写入 %s（%d 行）。下一步可以用 csv_query.py %s 汇总。" % (a.out, len(out), a.out))
    print("\n| " + " | ".join(head) + " |\n|" + "---|" * len(head))
    for r in out[:a.limit]:
        print("| " + " | ".join(str(r.get(c, "")) for c in head) + " |")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

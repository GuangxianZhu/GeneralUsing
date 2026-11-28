# -*- coding: utf-8 -*-
"""看清一个 CSV：编码、分隔符、行数、每列类型、空值、数值范围、常见值。只用标准库。"""
import argparse
import collections
import csv
import io
import sys

ENCODINGS = ("utf-8-sig", "utf-8", "cp932", "gbk")


def read_text(path, force=None):
    raw = open(path, "rb").read()
    for enc in ([force] if force else ENCODINGS):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace"), "utf-8（有乱码）"


def to_num(s):
    s = s.strip().replace(",", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser(description="看清一个 CSV 文件的结构")
    ap.add_argument("file")
    ap.add_argument("--top", type=int, default=3, help="每列列出出现最多的几个值，默认 3")
    ap.add_argument("--encoding", help="指定编码（自动判断出来是乱码时用，比如 gbk / cp932）")
    a = ap.parse_args()
    text, enc = read_text(a.file, a.encoding)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",\t;|")
        delim = dialect.delimiter
    except csv.Error:
        delim = ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        print("文件是空的。")
        return
    head, data = rows[0], rows[1:]
    print("编码：%s    分隔符：%r    列数：%d    数据行数：%d（不含表头）" % (enc, delim, len(head), len(data)))
    bad = [i + 2 for i, r in enumerate(data) if len(r) != len(head)]
    if bad:
        print("注意：%d 行的列数和表头不一样，比如第 %s 行" % (len(bad), "、".join(map(str, bad[:5]))))
    for j, name in enumerate(head):
        col = [r[j] if j < len(r) else "" for r in data]
        empty = sum(1 for v in col if not v.strip())
        nums = [x for x in (to_num(v) for v in col) if x is not None]
        filled = len(col) - empty
        if filled and len(nums) >= 0.9 * filled:
            kind = "数值"
            info = "最小 %g，最大 %g，平均 %.4g" % (min(nums), max(nums), sum(nums) / len(nums)) if nums else ""
            if len(nums) < filled:
                info += "；有 %d 个值转不成数字" % (filled - len(nums))
        else:
            kind = "文字"
            top = collections.Counter(v.strip() for v in col if v.strip()).most_common(a.top)
            info = "不同值 %d 个；最多：%s" % (len(set(v.strip() for v in col if v.strip())),
                                         "、".join("%s(%d)" % t for t in top))
        print("- [%d] %s：%s，空值 %d。%s" % (j, name, kind, empty, info))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

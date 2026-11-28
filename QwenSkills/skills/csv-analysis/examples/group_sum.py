# -*- coding: utf-8 -*-
"""例子：按某一列分组求和，处理编码、千分位和空值。照着改列名就能用。"""
import csv
import io

FILE, KEY, VALUE = "sales.csv", "product", "amount"

raw = open(FILE, "rb").read()
for enc in ("utf-8-sig", "utf-8", "cp932", "gbk"):
    try:
        text = raw.decode(enc)
        break
    except UnicodeDecodeError:
        continue

totals, skipped = {}, 0
for row in csv.DictReader(io.StringIO(text)):
    v = row[VALUE].strip().replace(",", "")
    if not v:
        skipped += 1
        continue
    totals[row[KEY]] = totals.get(row[KEY], 0.0) + float(v)

print("| %s | %s 合计 |\n|---|---|" % (KEY, VALUE))
for k, v in sorted(totals.items(), key=lambda kv: -kv[1]):
    print("| %s | %.2f |" % (k, v))
print("\n跳过空值 %d 行" % skipped)

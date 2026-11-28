# -*- coding: utf-8 -*-
"""先看清一个 Excel 文件：有哪些工作表、每张多大、合并单元格、表头在第几行、前几行长什么样。

  xlsx_info.py 文件.xlsx                  所有工作表的概况
  xlsx_info.py 文件.xlsx --sheet 报警一览 --rows 8     看某张表的前 8 行
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _xlsxlib as xl  # noqa: E402


def preview(book, key, nrows):
    head = list(book.rows(key, limit=max(nrows, 25)))
    if not head:
        print("（空表）")
        return
    h = xl.guess_header(head)
    cols = sorted({c for _, v in head[:nrows] for c in v})
    print("表头猜测：第 %s 行" % h if h else "表头猜测：没找到明显的表头（封面、说明页常见）；要取数据就用 --header 指定")
    print("| 行 | " + " | ".join(xl.col_letter(c) for c in cols[:15]) + " |")
    print("|---|" + "---|" * len(cols[:15]))
    for r, v in head[:nrows]:
        cells = [xl.fmt(v.get(c, ""))[:18].replace("|", "/").replace("\n", " ") for c in cols[:15]]
        print("| %d | %s |" % (r, " | ".join(cells)))
    if len(cols) > 15:
        print("（还有 %d 列没显示）" % (len(cols) - 15))


def main():
    ap = argparse.ArgumentParser(description="看清一个 Excel 文件", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--sheet", help="只看这张表（名字或序号）")
    ap.add_argument("--rows", type=int, default=5, help="每张表预览几行（默认 5）")
    a = ap.parse_args()
    try:
        book = xl.Book(a.file)
        size = os.path.getsize(a.file) / 1e6
        print("文件：%s（%.1f MB）  工作表 %d 张%s" % (a.file, size, len(book.sheets), "  日期从 1904 年算" if book.date1904 else ""))
        targets = [book.sheet(a.sheet)[0]] if a.sheet else [n for n, _, _ in book.sheets]
        for n, p, state in book.sheets:
            if n not in targets:
                continue
            t0 = time.time()
            dim, merges = book.dimension_and_merges(n)
            print("\n## 工作表「%s」%s  范围 %s  合并单元格 %d 处%s" % (
                n, "（隐藏）" if state != "visible" else "", dim or "?", len(merges),
                "：" + "、".join(merges[:6]) + ("…" if len(merges) > 6 else "") if merges else ""))
            preview(book, n, a.rows)
        print("\n下一步：xlsx_query.py 文件 --sheet 表名 --header 表头行 加 --where / --cols / --group 取数据；"
              "不知道东西在哪张表就用 xlsx_find.py 搜。")
    except xl.XlsxError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

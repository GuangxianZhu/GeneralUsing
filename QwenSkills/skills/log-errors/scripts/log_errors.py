# -*- coding: utf-8 -*-
"""从大日志里切出报错：按关键词找命中行，带前后几行；同一种报错（去掉时间、数字、地址后一样的）合并计数；
只给最新的几段，总长度有上限，不会把上下文撑爆。

  log_errors.py app.log
  log_errors.py app.log --keyword "ERROR|Exception|Traceback" --context 5 --latest 3
  log_errors.py app.log --keyword timeout --ignore-case --summary
"""
import argparse
import collections
import re
import sys

NORM = [(re.compile(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}[ T]\d{1,2}:\d{2}(:\d{2})?([.,]\d+)?"), "<时间>"),
        (re.compile(r"\b\d{1,2}:\d{2}:\d{2}([.,]\d+)?\b"), "<时间>"),
        (re.compile(r"0x[0-9a-fA-F]+"), "<地址>"),
        (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<ID>"),
        (re.compile(r"\d+"), "<n>")]


NEW_RECORD = re.compile(r"^\s*\[?\d{4}[-/]\d{1,2}[-/]\d{1,2}|^\s*\[?\d{1,2}:\d{2}:\d{2}")


def read_lines(path, enc=None):
    raw = open(path, "rb").read()
    for e in ([enc] if enc else ("utf-8-sig", "utf-8", "cp932", "gbk")):
        try:
            return raw.decode(e).splitlines(), e
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace").splitlines(), "utf-8（有乱码）"


def norm(line):
    for pat, rep in NORM:
        line = pat.sub(rep, line)
    return " ".join(line.split())


def main():
    ap = argparse.ArgumentParser(description="从日志里切出报错段落，同类合并计数", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--keyword", default=r"ERROR|Error|Exception|Traceback|FATAL|Fatal|異常|エラー|错误|失败",
                    help="正则表达式，默认匹配常见报错词")
    ap.add_argument("--ignore-case", action="store_true")
    ap.add_argument("--context", type=int, default=5, help="命中行前后各带几行，默认 5")
    ap.add_argument("--latest", type=int, default=3, help="给最新的几种报错，默认 3")
    ap.add_argument("--max-chars", type=int, default=3000, help="输出总长度上限，默认 3000 字")
    ap.add_argument("--summary", action="store_true", help="只列每种报错的次数（前 15 种），不给上下文")
    ap.add_argument("--encoding")
    a = ap.parse_args()

    try:
        pat = re.compile(a.keyword, re.I if a.ignore_case else 0)
    except re.error as e:
        sys.exit("--keyword 不是合法的正则：%s" % e)
    lines, enc = read_lines(a.file, a.encoding)
    hits = [i for i, l in enumerate(lines) if pat.search(l)]
    print("文件：%s（%s，%d 行）  关键词：%s  命中 %d 行" % (a.file, enc, len(lines), a.keyword, len(hits)))
    if not hits:
        print("没有命中。换个关键词试试，比如 --keyword \"fail|timeout\" --ignore-case")
        return

    # 一整段 Traceback 算一次报错：紧跟在上一条命中后面、又不是以时间开头的新记录，就并进上一段
    groups, prev = [], -10
    for i in hits:
        if groups and i - prev <= 2 and not NEW_RECORD.match(lines[i]):
            groups[-1].append(i)
        else:
            groups.append([i])
        prev = i
    kinds = collections.OrderedDict()
    for g in groups:
        key = norm(" | ".join(lines[i] for i in g[-3:]))[:300]
        k = kinds.setdefault(key, {"count": 0, "first": g[0], "last": g, "sample": g})
        k["count"] += 1
        k["last"] = g
    ranked = sorted(kinds.values(), key=lambda k: -k["last"][0])

    if a.summary:
        print("\n共 %d 种报错（按次数）：" % len(kinds))
        for k in sorted(kinds.values(), key=lambda k: -k["count"])[:15]:
            print("- %d 次，第 %d～%d 行：%s" % (k["count"], k["first"] + 1, k["last"][0] + 1, lines[k["last"][0]].strip()[:160]))
        return

    out, used = [], 0
    print("共 %d 种报错，下面是最新的 %d 种：" % (len(kinds), min(a.latest, len(kinds))))
    for n, k in enumerate(ranked[:a.latest], 1):
        g = k["last"]
        lo, hi = max(0, g[0] - a.context), min(len(lines), g[-1] + a.context + 1)
        head = "\n[%d] 出现 %d 次（第一次在第 %d 行，最近一次在第 %d 行）" % (n, k["count"], k["first"] + 1, g[0] + 1)
        body = "\n".join("%s%6d| %s" % (">" if i in g else " ", i + 1, lines[i][:240]) for i in range(lo, hi))
        block = head + "\n" + body
        if used + len(block) > a.max_chars:
            out.append("\n…（后面的省略了，到了 --max-chars %d 的上限；可以用 --latest 少要几段）" % a.max_chars)
            break
        out.append(block)
        used += len(block)
    print("".join(out))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

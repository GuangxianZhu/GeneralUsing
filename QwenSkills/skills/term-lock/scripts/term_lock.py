# -*- coding: utf-8 -*-
"""术语锁定：翻译前把术语换成占位符 [[T01]]，翻译后再换回目标语言的术语，保证专有名词一个字都不变。

  term_lock.py lock   原文.txt  --glossary 术语表.csv  [--out locked.txt] [--map map.json]
  term_lock.py unlock 译文.txt  [--map map.json] [--out final.txt]
  term_lock.py check  译文.txt  [--map map.json]          只检查占位符有没有丢、有没有被改

术语表 CSV 两列：source,target（第一行是表头）。比如 洗浄槽,清洗槽。
"""
import argparse
import csv
import io
import json
import re
import sys

PH = re.compile(r"\[\[\s*T\s*(\d+)\s*\]\]")


def read_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "cp932", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def load_glossary(path):
    rows = list(csv.reader(io.StringIO(read_text(path))))
    if not rows:
        sys.exit("术语表是空的：%s" % path)
    head = [h.strip().lower() for h in rows[0]]
    body = rows[1:] if head[:2] == ["source", "target"] else rows
    terms = [(r[0].strip(), r[1].strip()) for r in body if len(r) >= 2 and r[0].strip()]
    terms.sort(key=lambda t: -len(t[0]))       # 长词先换，防止短词把长词截断
    return terms


def term_pattern(src):
    esc = re.escape(src)
    if re.fullmatch(r"[A-Za-z0-9_\- .]+", src):  # 英文术语按整词匹配，不在单词中间截断
        return re.compile(r"(?<![A-Za-z0-9_])" + esc + r"(?![A-Za-z0-9_])", re.I)
    return re.compile(esc)


def lock(text, terms):
    """先换成临时记号（长词优先），再按在原文里第一次出现的顺序编号 T01、T02……"""
    tmp, out = {}, text
    for src, dst in terms:
        pat = term_pattern(src)
        if pat.search(out):
            key = "\x00%d\x00" % len(tmp)
            tmp[key] = (src, dst)
            out = pat.sub(key, out)
    order = []
    for m in re.finditer(r"\x00\d+\x00", out):
        if m.group(0) not in order:
            order.append(m.group(0))
    mapping = {}
    for i, key in enumerate(order, 1):
        name = "T%02d" % i
        mapping[name] = {"source": tmp[key][0], "target": tmp[key][1]}
        out = out.replace(key, "[[%s]]" % name)
    return out, mapping


def check(text, mapping, original_counts=None):
    found = [("T%02d" % int(n)) for n in PH.findall(text)]
    problems = []
    for k in mapping:
        if k not in found:
            problems.append("占位符 [[%s]]（%s）不见了" % (k, mapping[k]["source"]))
        elif original_counts and found.count(k) != original_counts.get(k, 0):
            problems.append("[[%s]] 原文出现 %d 次，译文出现 %d 次" % (k, original_counts[k], found.count(k)))
    for k in set(found) - set(mapping):
        problems.append("多出来一个对照表里没有的占位符 [[%s]]" % k)
    broken = re.findall(r"(?<!\[)\[T\d+\](?!\])|【T\d+】|\(\(T\d+\)\)|\[\[T\d+\](?!\])|(?<!\[)\[T\d+\]\]", text)
    if broken:
        problems.append("有写坏的占位符：%s（必须是 [[T01]] 这种两层方括号）" % "、".join(broken[:5]))
    return problems


def main():
    ap = argparse.ArgumentParser(description="术语锁定翻译：lock → 翻译 → unlock", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["lock", "unlock", "check"])
    ap.add_argument("file")
    ap.add_argument("--glossary", help="术语表 CSV（lock 时必须）")
    ap.add_argument("--map", default="term_map.json", help="对照表文件，默认 term_map.json")
    ap.add_argument("--out", help="输出文件；lock 默认 locked.txt，unlock 默认 final.txt")
    a = ap.parse_args()
    text = read_text(a.file)

    if a.mode == "lock":
        if not a.glossary:
            sys.exit("lock 要给 --glossary 术语表.csv")
        out, mapping = lock(text, load_glossary(a.glossary))
        counts = {k: len(re.findall(r"\[\[%s\]\]" % k, out)) for k in mapping}
        json.dump({"terms": mapping, "counts": counts}, open(a.map, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        dst = a.out or "locked.txt"
        open(dst, "w", encoding="utf-8").write(out)
        print("锁定了 %d 个术语，写入 %s，对照表 %s" % (len(mapping), dst, a.map))
        for k, v in mapping.items():
            print("  [[%s]] = %s → %s（%d 处）" % (k, v["source"], v["target"], counts[k]))
        print("下一步：翻译 %s，[[Txx]] 原样保留、不要翻译、不要删；译文存成文件后运行 unlock。" % dst)
        return

    data = json.load(open(a.map, encoding="utf-8"))
    mapping, counts = data["terms"], data.get("counts")
    problems = check(text, mapping, counts)
    if a.mode == "check":
        print("通过：占位符完整。" if not problems else "有 %d 个问题：\n  - %s" % (len(problems), "\n  - ".join(problems)))
        sys.exit(1 if problems else 0)
    out = PH.sub(lambda m: mapping.get("T%02d" % int(m.group(1)), {}).get("target", m.group(0)), text)
    dst = a.out or "final.txt"
    open(dst, "w", encoding="utf-8").write(out)
    print("还原完成，写入 %s。" % dst)
    if problems:
        print("但有 %d 个问题，回去修译文再 unlock：\n  - %s" % (len(problems), "\n  - ".join(problems)))
        sys.exit(1)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

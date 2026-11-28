# -*- coding: utf-8 -*-
"""看一个项目的全貌：多少文件、什么语言、目录结构（每个目录多少文件多少行）、最大的文件、入口、构建文件、说明文档、编码。

  proj_map.py 项目文件夹
  proj_map.py 项目文件夹 --depth 3      目录树展开到第 3 层（默认 2）
"""
import argparse
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _codelib as cl  # noqa: E402

BUILD = re.compile(r"^(makefile|gnumakefile|cmakelists\.txt|.*\.sln|.*\.vcxproj|.*\.csproj|package\.json|pyproject\.toml|"
                   r"setup\.py|requirements\.txt|build\.gradle|pom\.xml|cargo\.toml|go\.mod|.*\.mak|.*\.mk|sconstruct|meson\.build)$", re.I)
ENTRY = re.compile(r"\b(int|void)\s+(w?main|WinMain|_tmain|wmain)\s*\(|if\s+__name__\s*==\s*['\"]__main__['\"]|\bstatic\s+void\s+Main\s*\(")


def main():
    ap = argparse.ArgumentParser(description="看项目全貌", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    ap.add_argument("--depth", type=int, default=2)
    a = ap.parse_args()
    root = os.path.abspath(a.dir)
    if not os.path.isdir(root):
        sys.exit("不是文件夹：%s" % a.dir)
    by_ext = collections.Counter()
    lines_ext = collections.Counter()
    dir_stat = collections.defaultdict(lambda: [0, 0])
    sizes, entries, builds, docs = [], [], [], []
    encs = collections.Counter()
    nfile = 0
    for p in cl.walk(root, cl.SOURCE):
        r = cl.rel(p, root)
        name = os.path.basename(p)
        ext = os.path.splitext(name)[1].lower() or name
        try:
            text, enc = cl.read(p)
        except OSError:
            continue
        if text is None:
            continue
        n = text.count("\n") + 1
        nfile += 1
        by_ext[ext] += 1
        lines_ext[ext] += n
        if p.lower().endswith(cl.CODE):
            encs[enc] += 1
        parts = r.split("/")[:-1]
        for k in range(0, min(len(parts), a.depth) + 1):
            dir_stat["/".join(parts[:k]) or "."][0] += 1
            dir_stat["/".join(parts[:k]) or "."][1] += n
        sizes.append((n, r))
        if p.lower().endswith(cl.CODE) and ENTRY.search(text):
            entries.append(r)
        if name.lower().startswith("readme") or (ext == ".md" and len(parts) == 0):
            docs.append(r)
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in cl.SKIP_DIRS and not x.startswith(".")]
        for n in names:
            if BUILD.match(n):
                builds.append(cl.rel(os.path.join(d, n), root))
    print("项目：%s\n源文件 %d 个，共 %d 行" % (root, nfile, sum(lines_ext.values())))
    print("\n## 语言（按行数）")
    for ext, ln in lines_ext.most_common(10):
        print("- %s：%d 个文件，%d 行" % (ext, by_ext[ext], ln))
    if encs:
        print("\n## 代码文件编码：" + "、".join("%s %d 个" % kv for kv in encs.most_common()))
        if encs.get("cp932"):
            print("  （有 Shift-JIS 文件，本技能的脚本都能自动识别）")
    print("\n## 目录（文件数 / 行数），展开到第 %d 层" % a.depth)
    for d in sorted(dir_stat):
        depth = 0 if d == "." else d.count("/") + 1
        if depth <= a.depth:
            f, n = dir_stat[d]
            print("%s%s/  %d 个，%d 行" % ("  " * depth, d.split("/")[-1] if d != "." else ".", f, n))
    print("\n## 最大的 10 个文件（行数）")
    for n, r in sorted(sizes, reverse=True)[:10]:
        print("- %s：%d 行" % (r, n))
    print("\n## 入口（有 main 的文件）")
    print("\n".join("- " + e for e in entries[:20]) or "（没找到）")
    print("\n## 构建 / 依赖文件")
    print("\n".join("- " + b for b in builds[:20]) or "（没找到）")
    print("\n## 说明文档")
    print("\n".join("- " + x for x in docs[:10]) or "（没找到）")
    print("\n下一步：用 code_search.py 搜关键词，或 outline.py 看某个目录/文件里定义了什么。")


if __name__ == "__main__":
    import signal
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

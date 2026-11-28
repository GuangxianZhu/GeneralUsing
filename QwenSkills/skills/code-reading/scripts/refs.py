# -*- coding: utf-8 -*-
"""查一个名字：在哪定义、在哪被用、被哪些函数调用；或者一个函数调用了谁；或者从 A 到 B 的调用链。

  refs.py 项目文件夹 valve_open                    定义 + 所有引用（只算代码，不算注释和字符串），按所在函数分组
  refs.py 项目文件夹 valve_open --callers          只列调用它的函数
  refs.py 项目文件夹 tank_fill --callees           它调用了项目里的哪些函数
  refs.py 项目文件夹 _boolean --callers-deep       直接或间接（一层层往上）用到它的所有函数，改它会影响谁
  refs.py 项目文件夹 --chain main pump_start       从 main 到 pump_start 的调用链（最短的几条）
"""
import argparse
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _codelib as cl  # noqa: E402


def chains(defs, calls, src, dst, limit=3, max_depth=12):
    """广度优先找从 src 到 dst 的调用链。节点是函数名。"""
    graph = collections.defaultdict(set)
    where = {}
    for (p, name, start), lst in calls.items():
        for callee, line in lst:
            graph[name].add(callee)
            where.setdefault((name, callee), (p, line))
    out, q = [], collections.deque([[src]])
    seen_len = {src: 1}
    while q and len(out) < limit:
        path = q.popleft()
        if len(path) > max_depth:
            break
        for nxt in sorted(graph.get(path[-1], ())):
            if nxt in path:
                continue
            np = path + [nxt]
            if nxt == dst:
                out.append(np)
                if len(out) >= limit:
                    break
                continue
            if seen_len.get(nxt, 99) >= len(np):
                seen_len[nxt] = len(np)
                q.append(np)
    return out, where


def main():
    ap = argparse.ArgumentParser(description="查定义、引用、调用关系", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    ap.add_argument("name", nargs="?")
    ap.add_argument("--callers", action="store_true")
    ap.add_argument("--callees", action="store_true")
    ap.add_argument("--callers-deep", action="store_true", help="直接和间接调用者（往上追到底）")
    ap.add_argument("--chain", nargs=2, metavar=("FROM", "TO"))
    ap.add_argument("--glob", help="只看这些文件，逗号隔开")
    ap.add_argument("--max", type=int, default=60)
    a = ap.parse_args()
    root = os.path.abspath(a.dir)
    globs = [g.strip() for g in a.glob.split(",")] if a.glob else None

    if a.callers_deep:
        defs, calls = cl.build_graph(root, globs)
        if a.name not in defs:
            sys.exit("项目里没找到函数 %s 的定义（只算项目里自己定义的函数）。" % a.name)
        rev = collections.defaultdict(set)
        for (p, name, start), lst in calls.items():
            for callee, line in lst:
                if callee != name:
                    rev[callee].add(name)
        level, seen, frontier, k = {}, set(), {a.name}, 0
        while frontier:
            k += 1
            nxt = set()
            for f in frontier:
                for c in rev.get(f, ()):
                    if c not in seen and c != a.name:
                        seen.add(c)
                        level[c] = k
                        nxt.add(c)
            frontier = nxt
        if not seen:
            print("没有函数调用 %s（可能是通过函数指针、回调或者在别的项目里调用）。" % a.name)
            return
        print("直接或间接用到 %s 的函数共 %d 个（第 1 层 = 直接调用）：" % (a.name, len(seen)))
        for n in sorted(seen, key=lambda x: (level[x], x)):
            p, d = defs[n][0]
            via = sorted(x for x in seen | {a.name} if n in rev.get(x, ()) and (x == a.name or level.get(x) == level[n] - 1))
            print("- 第 %d 层  %s（%s:%d）%s" % (level[n], n, cl.rel(p, root), d["start"], "  经由 " + "、".join(via[:4]) if level[n] > 1 else ""))
        pub = sorted(n for n in seen if not n.split("::")[-1].startswith("_"))
        print("\n其中公开的（名字不以下划线开头）%d 个：%s" % (len(pub), "、".join(pub)))
        return

    if a.chain or a.callees:
        defs, calls = cl.build_graph(root, globs)
        if a.chain:
            src, dst = a.chain
            for n in (src, dst):
                if n not in defs:
                    sys.exit("项目里没找到函数 %s 的定义（调用链只算项目里自己定义的函数）。" % n)
            for n in (src, dst):
                if len(defs[n]) > 1:
                    print("注意：%s 有 %d 处定义（%s），不同程序的同名函数会混在一起。只看某一个程序，就把文件夹参数换成它所在的目录（比如 src）。\n" % (
                        n, len(defs[n]), "、".join("%s:%d" % (cl.rel(p, root), d["start"]) for p, d in defs[n])))
            found, where = chains(defs, calls, src, dst)
            if not found:
                print("没找到从 %s 到 %s 的调用链。可能是通过函数指针、回调、消息或者别的进程调用的，用 code_search.py 搜 %s 看看它被怎么用。" % (src, dst, dst))
                return
            print("从 %s 到 %s 的调用链（最短的 %d 条）：" % (src, dst, len(found)))
            for k, ch in enumerate(found, 1):
                print("\n[%d] %s" % (k, " → ".join(ch)))
                for x, y in zip(ch, ch[1:]):
                    p, line = where[(x, y)]
                    print("    %s 调用 %s：%s:%d" % (x, y, cl.rel(p, root), line))
            return
        if a.name not in defs:
            sys.exit("项目里没找到函数 %s 的定义。" % a.name)
        for p, d in defs[a.name]:
            lst = calls.get((p, a.name, d["start"]), [])
            print("## %s（%s:%d-%d）调用了项目里的 %d 个函数：" % (a.name, cl.rel(p, root), d["start"], d["end"], len({x for x, _ in lst})))
            seen = set()
            for callee, line in lst:
                if callee in seen:
                    continue
                seen.add(callee)
                dp, dd = defs[callee][0]
                print("- %s  （第 %d 行调用；定义在 %s:%d）" % (callee, line, cl.rel(dp, root), dd["start"]))
        return

    if not a.name:
        sys.exit("要给一个名字。")
    rx = re.compile(r"(?<![\w])%s(?![\w])" % re.escape(a.name.split("::")[-1]))
    defs_found, uses = [], collections.OrderedDict()
    nuse = 0
    for p in cl.walk(root, cl.CODE, globs=globs):
        text, _ = cl.read(p)
        if text is None:
            continue
        s = cl.strip(p, text)
        if not rx.search(s):
            continue
        ds = cl.definitions(p, text)
        def_lines = {d["start"] for d in ds if d["name"].split("::")[-1] == a.name.split("::")[-1]}
        for d in ds:
            if d["name"].split("::")[-1] == a.name.split("::")[-1]:
                defs_found.append((p, d))
        lines, orig = s.split("\n"), text.split("\n")
        for i, l in enumerate(lines):
            if not rx.search(l) or (i + 1) in def_lines:
                continue
            fn = cl.enclosing(ds, i + 1)
            if fn and fn["name"].split("::")[-1] == a.name.split("::")[-1]:
                fn_name = fn["name"] + "（自己调用自己）"
            else:
                fn_name = fn["name"] if fn else "（不在函数里：全局、宏、声明）"
            is_decl = fn is None and re.search(r"\)\s*;\s*$", l) and not re.search(r"=", l)
            uses.setdefault((cl.rel(p, root), fn_name, bool(is_decl)), []).append(i + 1)
            nuse += 1
    print("# %s" % a.name)
    if defs_found:
        print("\n## 定义（%d 处）" % len(defs_found))
        for p, d in defs_found:
            print("- [%s] %s:%d  %s" % (d["kind"], cl.rel(p, root), d["start"], d["sig"]))
    else:
        print("\n## 定义：没找到（可能是外部库、系统函数，或者是用宏拼出来的名字）")
    callers = [k for k in uses if not k[2] and not k[1].startswith("（")]
    if a.callers:
        print("\n## 调用 / 使用它的函数（%d 个）" % len({k[1] for k in callers}))
        for f, fn, _ in callers:
            print("- %s  在 %s 第 %s 行" % (fn, f, "、".join(map(str, uses[(f, fn, False)]))))
        return
    print("\n## 引用（只算代码，共 %d 处），按所在函数分组" % nuse)
    k = 0
    for (f, fn, decl), ls in uses.items():
        k += 1
        if k > a.max:
            print("…（还有，用 --glob 缩小范围）")
            break
        print("- %s · %s%s：第 %s 行" % (f, fn, "（声明）" if decl else "", "、".join(map(str, ls[:12])) + ("…" if len(ls) > 12 else "")))
    print("\n下一步：show.py 文件 --func 调用者 看调用的上下文。")


if __name__ == "__main__":
    import signal
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

"""用法:
    python -m pid_analyzer 图纸.pdf
    python -m pid_analyzer 图纸.pdf --table 对象表.pdf --out 结果目录
    python -m pid_analyzer 图纸.pdf --pages 1-3 --config my.json --fix 修正.json

输出（默认放在图纸旁边的 <图纸名>_pid/ 目录）:
    index.html     网页：搜索、追踪、关阀影响、对表、识别检查
    tiles/         放大用的高清底图小块（和 index.html 放在一起，拷走时带上）
    graph.json     管网图（节点和边）
    devices.csv    设备清单
    netlist.md     文字版管网，给 Copilot 之类不能看图的 AI 读
    issues.txt     待确认清单
"""
import argparse
import json
import os
import sys
import time

from .config import load_config
from .recognize import recognize
from .report import apply_fixes, write_devices_csv, write_html, write_netlist_md
from .tablejoin import diff, load_table


def _pages(s):
    out = set()
    for part in s.split(","):
        a, _, b = part.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pid_analyzer", description="配管计装图 PDF 分析")
    ap.add_argument("pdf")
    ap.add_argument("--table", help="控制对象表（PDF / CSV / XLSX）")
    ap.add_argument("--out", help="输出目录")
    ap.add_argument("--pages", help="只分析这些页，例如 1-3,5")
    ap.add_argument("--config", help="配置文件（JSON）")
    ap.add_argument("--fix", help="修正文件（JSON，网页里可以导出）")
    ap.add_argument("--sharp", type=float, default=24.0,
                    help="网页放到最大时一行字有多少像素高（默认 24；越大越清楚、输出越大；0 = 不出高清小块）")
    a = ap.parse_args(argv)

    t0 = time.time()
    cfg = load_config(a.config)
    table = load_table(a.table, cfg["tag_patterns"]) if a.table else None
    dictionary = sorted(table["rows"]) if table else None
    doc, res = recognize(a.pdf, cfg, dictionary, _pages(a.pages) if a.pages else None)
    fix = a.fix or os.path.splitext(a.pdf)[0] + ".fix.json"
    nfix = 0
    if os.path.exists(fix):
        nfix = apply_fixes(res, json.load(open(fix, encoding="utf-8")))
    dif = diff(res, table, cfg) if table else None

    out = a.out or os.path.splitext(a.pdf)[0] + "_pid"
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "graph.json"), "w", encoding="utf-8") as f:
        json.dump({k: res[k] for k in ("file", "pages", "nodes", "edges", "regions", "issues", "fonts")}, f, ensure_ascii=False, indent=1)
    write_devices_csv(res, table, os.path.join(out, "devices.csv"))
    write_netlist_md(res, table, dif, os.path.join(out, "netlist.md"))
    with open(os.path.join(out, "issues.txt"), "w", encoding="utf-8") as f:
        for i in res["issues"]:
            f.write(f"第 {i['page'] + 1} 页 ({i['bbox'][0]:.0f},{i['bbox'][1]:.0f})  {i['msg']}\n")
    ntiles = write_html(doc, res, table, dif, cfg, os.path.join(out, "index.html"), a.sharp)

    devs = [n for n in res["nodes"] if n["type"] in ("device", "equipment")]
    tagged = [n for n in devs if n.get("tag")]
    src = {p["text_source"] for p in res["pages"]}
    print(f"页数 {len(res['pages'])}，设备 {len(devs)}（有位号 {len(tagged)}），管段 {len(res['edges'])}，"
          f"虚线框 {len(res['regions'])}，待确认 {len(res['issues'])}，高清小块 {ntiles}，用时 {time.time() - t0:.1f} 秒")
    print(f"文字来源: {'、'.join(sorted(src))}" + (f"；用到的字体模板: {', '.join(res['fonts'])}" if res["fonts"] else ""))
    if nfix:
        print(f"套用了 {nfix} 条人工修正（{fix}）")
    if dif:
        print(f"对表: 图上有表里没有 {len(dif['only_drawing'])}，表里有图上没有 {len(dif['only_table'])}")
    print(f"结果在 {out}{os.sep}index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())

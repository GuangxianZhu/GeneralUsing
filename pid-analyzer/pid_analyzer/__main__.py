"""用法:
    python -m pid_analyzer 图纸.tif                               # TIF、PNG 等图片直接给，按图片认
    python -m pid_analyzer 图纸.pdf
    python -m pid_analyzer 图纸.pdf --table 对象表.pdf --out 结果目录
    python -m pid_analyzer 图纸.pdf --pages 1-3 --config my.json --fix 修正.json
    python -m pid_analyzer 图纸.pdf --mode image --font 字体.json     # 文字选不中的图：按图片认

识别方式（--mode）:
    vector   直接读 PDF 里的线和文字（文字能用鼠标选中的图）
    image    把页面渲染成图片再认（CAD 线字体、扫描件、TIF 转的 PDF 都走这条路）
    auto     默认。文字能选中用 vector，否则用 image。
             按 vector 认出来断头多得不正常时（比如管线交叉处画成断开的），自动再按 image 认一遍，哪个断头少用哪个

输出（默认放在图纸旁边的 <图纸名>_pid/ 目录）:
    index.html     网页：搜索、追踪、关阀影响、对表、识别检查
    tiles/         放大用的高清底图小块（和 index.html 放在一起，拷走时带上）
    graph.json     管网图（节点和边）
    devices.csv    设备清单
    netlist.md     文字版管网，给 Copilot 之类不能看图的 AI 读
    issues.txt     待确认清单
    glyphs.html    （image 方式）字形标注页：改正认错的字，导出字体文件，下次用 --font 带上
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


def five_numbers(res, extra, labels):
    """五个能背下来的数，只说明认得好不好，不含图纸内容：字高像素、线粗像素、位号读出率 %、字形相似度 %、断头率 %。"""
    big = max(range(len(res["stats"])), key=lambda i: res["stats"][i]["pipes"], default=None)     # 多页的看管线最多的那一页
    if big is None:
        return None
    devs = [n for n in res["nodes"] if n["type"] in ("device", "equipment")]
    tagged = sum(1 for n in devs if n.get("tag"))
    opens = sum(1 for n in res["nodes"] if n["type"] == "open")
    glyphs = labels["glyphs"] if labels else []
    weight = sum(min(g["n"], 5) for g in glyphs)
    alike = sum(min(g["n"], 5) * g["sim"] for g in glyphs) / weight if weight else 0.0
    return [round(extra[big][1]), round(res["stats"][big]["line"]), round(100 * tagged / max(len(devs), 1)),
            round(100 * alike), min(round(100 * opens / max(len(res["edges"]), 1)), 999)]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pid_analyzer", description="配管计装图 PDF 分析")
    ap.add_argument("pdf", help="图纸：PDF，或 TIF / PNG / JPG / BMP 图片")
    ap.add_argument("--table", help="控制对象表（PDF / CSV / XLSX）")
    ap.add_argument("--out", help="输出目录")
    ap.add_argument("--pages", help="只分析这些页，例如 1-3,5")
    ap.add_argument("--config", help="配置文件（JSON）")
    ap.add_argument("--fix", help="修正文件（JSON，网页里可以导出）")
    ap.add_argument("--sharp", type=float, default=24.0,
                    help="网页放到最大时一行字有多少像素高（默认 24；越大越清楚、输出越大；0 = 不出高清小块）")
    ap.add_argument("--mode", choices=("auto", "vector", "image"), default="auto", help="识别方式，见上面的说明")
    ap.add_argument("--font", help="（image 方式）字体文件。不给的话找图纸旁边的 <图纸名>.font.json，再没有就用本机字体猜")
    ap.add_argument("--zoom", type=float, help="（image 方式）渲染倍率。默认：整页是图片的按图片原始分辨率，其它 4 倍")
    a = ap.parse_args(argv)

    t0 = time.time()
    cfg = load_config(a.config)
    table = load_table(a.table, cfg["tag_patterns"]) if a.table else None
    dictionary = sorted(table["rows"]) if table else None
    pages = _pages(a.pages) if a.pages else None
    mode = a.mode
    if mode == "auto":
        import pymupdf
        with pymupdf.open(a.pdf) as probe:
            nwords = max((len(pg.get_text("words")) for i, pg in enumerate(probe) if not pages or (i + 1) in pages), default=0)
            mode = "vector" if nwords >= 5 else "image"
            if mode == "image":
                # 文字选不中，但页面上有一大堆小的填充图形（印刷字体转成的轮廓）、又没有整页图片：还是矢量方式更准
                pg = next(pg for i, pg in enumerate(probe) if not pages or (i + 1) in pages)
                big_img = any((i_["bbox"][2] - i_["bbox"][0]) * (i_["bbox"][3] - i_["bbox"][1]) >= 0.6 * pg.rect.width * pg.rect.height
                              for i_ in pg.get_image_info())
                if not big_img:
                    small_fill = sum(1 for d in pg.get_drawings() if d["type"] == "f" and 0.5 <= d["rect"].height <= 20)
                    if small_fill >= 50:
                        mode = "vector"
    label_data = None

    def by_image():
        from . import rimage, rtext
        fpath = a.font or os.path.splitext(a.pdf)[0] + ".font.json"
        base = rtext.Font.load(fpath) if os.path.exists(fpath) else None
        doc, res, extra = rimage.recognize_images(a.pdf, cfg, base, pages, a.zoom)       # 第一遍：找出字形
        font, labels = rtext.build_font([e[0] for e in extra], extra[0][1] if extra else 10, base)
        if base is None and font is not None:                 # 有标好的字体时第一遍已经是照着它认的，不用再来一遍
            doc, res, extra = rimage.recognize_images(a.pdf, cfg, font, pages, a.zoom)   # 第二遍：带着字体认
        res["five"] = five_numbers(res, extra, labels)
        res["fonts"] = [os.path.basename(fpath) if base else "本机字体（自动猜的，请看 glyphs.html）"]
        return doc, res, labels

    def loose_ends(r):
        """(断头数, 设备数)。正常的图断头只是零星几个；断头比设备还多，说明这种认法没把管线接起来。"""
        return (sum(1 for n in r["nodes"] if n["type"] == "open"),
                sum(1 for n in r["nodes"] if n["type"] in ("device", "equipment")))

    note = ""
    if mode == "image":
        doc, res, label_data = by_image()
    else:
        doc, res = recognize(a.pdf, cfg, dictionary, pages)
        o1, d1 = loose_ends(res)
        if a.mode == "auto" and o1 >= 20 and o1 >= d1:
            doc2, res2, labels2 = by_image()
            o2, d2 = loose_ends(res2)
            if d2 >= 0.5 * d1 and o2 * max(d1, 1) < 0.5 * o1 * max(d2, 1):
                note = f"（按 vector 认断头 {o1} 个、设备 {d1} 个，不正常；改按 image 认：断头 {o2} 个、设备 {d2} 个）"
                doc.close()
                doc, res, label_data, mode = doc2, res2, labels2, "image"
            else:
                note = f"（按 vector 认断头 {o1} 个，偏多；按 image 再认了一遍也没有更好——断头 {o2} 个、设备 {d2} 个——仍用 vector 的结果）"
                doc2.close()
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
    if label_data:
        from . import rtext
        rtext.write_label_page(label_data, os.path.join(out, "glyphs.html"), os.path.basename(os.path.splitext(a.pdf)[0]) + ".font.json")

    devs = [n for n in res["nodes"] if n["type"] in ("device", "equipment")]
    tagged = [n for n in devs if n.get("tag")]
    src = {p["text_source"] for p in res["pages"]}
    print(f"页数 {len(res['pages'])}，设备 {len(devs)}（有位号 {len(tagged)}），管段 {len(res['edges'])}，"
          f"虚线框 {len(res['regions'])}，待确认 {len(res['issues'])}，高清小块 {ntiles}，用时 {time.time() - t0:.1f} 秒")
    print(f"识别方式: {mode}{note}")
    print(f"文字来源: {'、'.join(sorted(src))}" + (f"；用到的字体模板: {', '.join(res['fonts'])}" if res["fonts"] else ""))
    if nfix:
        print(f"套用了 {nfix} 条人工修正（{fix}）")
    if dif:
        print(f"对表: 图上有表里没有 {len(dif['only_drawing'])}，表里有图上没有 {len(dif['only_table'])}")
    print(f"结果在 {out}{os.sep}index.html")
    if mode == "image" and res.get("five"):
        print("五个数: " + " ".join(str(v) for v in res["five"]) + "   （字高 线粗 位号% 字形% 断头%）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

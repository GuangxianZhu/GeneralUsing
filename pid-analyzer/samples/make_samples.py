"""生成样图。用法：python make_samples.py [输出目录]

每张图出四个版本，管线完全一样，只有文字的形式不同：
  sample_X.pdf          文字是印刷字体的轮廓（鼠标选不中）
  sample_X_serif.pdf    同上，换成衬线字体
  sample_X_stroke.pdf   文字是单线笔画（CAD 线字体那种，鼠标选不中）
  sample_X_seltext.pdf  文字可选中
  sample_X_explode.pdf  文字是轮廓，而且每条线段单独成一条路径（图块被打散的导出方式）
D 是压力测试用的大图（图幅大、字小、管线很密、到处拐弯交叉、带点划线框），只出两个版本：
  sample_D_dense.pdf          点划线是一小段一小段单独画出来的
  sample_D_dense_dashpat.pdf  点划线用的是 PDF 的虚线属性
E 和 D 是同一套走线，换了一种画法（线一样细、符号小、接头画粗圆环、交叉处横线断开、手动阀涂黑、管头是带代号的圆圈）：
  sample_E_fine.pdf
  sample_E_fine_300dpi.tif    同一张图存成纯黑白的 TIF（需要 pillow）
F 是 E 的画法、另一套走线，位号用单线笔画字体，只出 TIF：
  sample_F_stroke_300dpi.tif
另外：
  sample_X.truth.json            标准答案（节点、连接、交叉点、跨页连接）
  sample_C_control_table.pdf/csv 配套的控制对象表（文字可选中）
"""
import collections
import csv
import json
import os
import sys

import pymupdf

from pidgen.scenes import SCENES, scene_d

VARIANTS = (("outline", ""), ("outline-serif", "_serif"), ("geom", "_stroke"), ("text", "_seltext"), ("outline", "_explode"))

NAMES = {"av": ("エアオペレートバルブ", "DO"), "fs": ("流量センサー", "AI"), "pump": ("ポンプ", "DO"),
         "heater": ("インラインヒーター", "AO"), "inst": ("計器", "AI")}


def control_table(truth, out_pdf, out_csv):
    """按标准答案造一份控制对象表，故意留几处和图纸不一致。"""
    rows = []
    for n in truth["nodes"]:
        if n["kind"] in NAMES and n.get("tag") and not n["tag"].startswith("PG-"):
            name, sig = NAMES[n["kind"]]
            rows.append([n["tag"], name, sig, f"PID-00{n['page'] + 1}"])
    rows = [r for r in rows if r[0] != "AV-207"]                       # 图上有、表里没有
    rows += [["AV-299", "エアオペレートバルブ", "DO", "PID-002"],        # 表里有、图上没有
             ["LS-202", "計器", "AI", "PID-002"]]
    rows.sort()
    addr = collections.Counter()
    table = []
    for i, (tag, name, sig, dwg) in enumerate(rows, 1):
        addr[sig] += 1
        prefix = {"DO": "Y", "DI": "X", "AI": "AD", "AO": "DA"}[sig]
        table.append([str(i), tag, name, sig, f"{prefix}{addr[sig] + 0x40:03X}", dwg])
    head = ["No.", "位号", "名称", "信号", "アドレス", "図面"]
    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([head] + table)

    doc = pymupdf.open()
    xs = [40, 75, 150, 330, 380, 450, 555]
    per_page, fj, fl = 34, pymupdf.Font("japan"), pymupdf.Font("helv")
    for p0 in range(0, len(table), per_page):
        page = doc.new_page(width=595, height=842)
        tw = pymupdf.TextWriter(page.rect)
        tw.append((40, 50), "制御対象表 (サンプル)", font=fj, fontsize=14)
        chunk = [head] + table[p0:p0 + per_page]
        sh = page.new_shape()
        y0 = 70
        for r, row in enumerate(chunk):
            y = y0 + r * 21
            for c, val in enumerate(row):
                f = fl if all(ord(ch) < 128 for ch in val) else fj
                tw.append((xs[c] + 4, y + 14), val, font=f, fontsize=9)
            sh.draw_line((xs[0], y), (xs[-1], y))
        yb = y0 + len(chunk) * 21
        sh.draw_line((xs[0], yb), (xs[-1], yb))
        for x in xs:
            sh.draw_line((x, y0), (x, yb))
        sh.finish(color=(0, 0, 0), width=0.6, closePath=False)
        sh.commit()
        tw.write_text(page)
    doc.subset_fonts()
    doc.save(out_pdf, deflate=True, garbage=3)


def save_tif(pdf, tif, dpi):
    """第一页画成纯黑白图片，存成 CCITT G4 压缩的 TIF（CAD 导出的 TIF 常见的样子）。"""
    import numpy as np
    from PIL import Image
    pg = pymupdf.open(pdf)[0]
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72), colorspace=pymupdf.csGRAY, alpha=False)
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
    Image.fromarray((a > 128).astype(np.uint8) * 255).convert("1").save(tif, compression="group4", dpi=(dpi, dpi))


def main(out="out"):
    os.makedirs(out, exist_ok=True)
    for key, fn in SCENES.items():
        variants = {"D_dense": (("outline", ""), ("outline", "_dashpat")), "E_fine": (("outline", ""),)}.get(key, VARIANTS)
        for mode, suffix in variants:
            if suffix == "_dashpat":
                doc = fn(mode, dash="pattern")
            else:
                doc = fn(mode, explode=(suffix == "_explode"))
            pdf = os.path.join(out, f"sample_{key}{suffix}.pdf")
            doc.save(pdf)
            if suffix == "":
                truth_path = os.path.join(out, f"sample_{key}.truth.json")
                doc.save_truth(truth_path)
                kinds = collections.Counter(c.kind for sh in doc.sheets for c in sh.comps)
                npipe = sum(len(sh.pipes) for sh in doc.sheets)
                ncross = sum(sh.ncross for sh in doc.sheets)
                print(f"== {key}: 页数 {len(doc.sheets)}, 管段 {npipe}, 不相连的交叉 {ncross}")
                print("   元件:", dict(kinds))
                for sh in doc.sheets:
                    for w in sh.check():
                        print("   [警告]", sh.name, w)
                if key == "C_pid":
                    control_table(json.load(open(truth_path, encoding="utf-8")),
                                  os.path.join(out, "sample_C_control_table.pdf"),
                                  os.path.join(out, "sample_C_control_table.csv"))
            if key == "E_fine":
                save_tif(pdf, os.path.join(out, "sample_E_fine_300dpi.tif"), 300)
            p = pymupdf.open(pdf)
            stats = [(len(pg.get_drawings()), len(pg.get_text("words"))) for pg in p]
            print(f"   {os.path.basename(pdf)}: 每页 (矢量路径数, 可选中的词数) = {stats}")
            p.close()
    stroke_tif(out)


def stroke_tif(out):
    """F：CAD 线字体的 TIF 图纸。"""
    doc = scene_d("geom", rows=24, cols=5, tees=6, seed=22, look="fine")
    pdf = os.path.join(out, "sample_F_stroke.pdf")
    doc.save(pdf)
    doc.save_truth(os.path.join(out, "sample_F_stroke.truth.json"))
    save_tif(pdf, os.path.join(out, "sample_F_stroke_300dpi.tif"), 300)
    os.remove(pdf)


if __name__ == "__main__":
    main(*sys.argv[1:])

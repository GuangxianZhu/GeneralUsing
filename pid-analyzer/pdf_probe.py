"""pdf_probe.py — 看一份 PDF 图纸里装的是什么。

只输出统计数字（数量、线宽、尺寸分布、图层名、生成软件名），不输出图纸上的文字和坐标。

用法:
    pip install pymupdf
    python pdf_probe.py 图纸.pdf            # 默认看前 3 页
    python pdf_probe.py 图纸.pdf 1-10       # 指定页码范围
结果同时写到 probe_result.txt。
"""
import collections
import math
import sys

import pymupdf

OUT = []


def P(s=""):
    print(s)
    OUT.append(s)


def hist(values, edges, unit=""):
    names = [f"<{edges[0]}"] + [f"{edges[i]}-{edges[i + 1]}" for i in range(len(edges) - 1)] + [f">{edges[-1]}"]
    cnt = [0] * (len(edges) + 1)
    for v in values:
        i = 0
        while i < len(edges) and v >= edges[i]:
            i += 1
        cnt[i] += 1
    return "  ".join(f"{n}{unit}:{c}" for n, c in zip(names, cnt) if c)


def subpaths(items):
    """按起点是否接上一段的终点，把一条路径拆成子路径。返回 [(点列表, 是否含曲线)]。"""
    out, cur, curve, last = [], [], False, None
    for it in items:
        k = it[0]
        if k == "l":
            a, b = it[1], it[2]
        elif k == "c":
            a, b = it[1], it[4]
        elif k == "re":
            r = it[1]
            if cur:
                out.append((cur, curve))
            out.append(([r.tl, r.tr, r.br, r.bl, r.tl], False))
            cur, curve, last = [], False, None
            continue
        elif k == "qu":
            q = it[1]
            if cur:
                out.append((cur, curve))
            out.append(([q.ul, q.ur, q.lr, q.ll, q.ul], False))
            cur, curve, last = [], False, None
            continue
        else:
            continue
        if last is None or abs(a.x - last.x) > 0.05 or abs(a.y - last.y) > 0.05:
            if cur:
                out.append((cur, curve))
            cur, curve = [a], False
        cur.append(b)
        curve = curve or k == "c"
        last = b
    if cur:
        out.append((cur, curve))
    return out


def probe_page(page, no):
    r = page.rect
    P(f"---- 第 {no} 页 ----")
    P(f"尺寸 {r.width:.0f} x {r.height:.0f} pt ({r.width / 72 * 25.4:.0f} x {r.height / 72 * 25.4:.0f} mm), 旋转 {page.rotation}")
    words = page.get_text("words")
    fonts = sorted({f[3] for f in page.get_fonts()})
    P(f"可选中的词: {len(words)}   字体: {', '.join(fonts) if fonts else '无'}")
    imgs = page.get_image_info()
    cover = sum(abs(pymupdf.Rect(i["bbox"])) for i in imgs) / abs(r) if imgs else 0
    P(f"图片: {len(imgs)} 张, 覆盖页面 {cover * 100:.0f}%")
    annots = list(page.annots() or [])
    if annots:
        kinds = collections.Counter(a.type[1] for a in annots)
        with_text = sum(1 for a in annots if (a.info.get("content") or "").strip())
        P(f"注释: {dict(kinds)}, 其中带文字内容的 {with_text} 个")
    else:
        P("注释: 0")

    dr = page.get_drawings()
    types = collections.Counter(d["type"] for d in dr)
    P(f"矢量路径: {len(dr)}  (只描线 {types.get('s', 0)}, 只填充 {types.get('f', 0)}, 描线+填充 {types.get('fs', 0)})")
    if not dr:
        return

    layers = collections.Counter((d.get("layer") or "(无图层)", d["type"]) for d in dr)
    names = sorted({k[0] for k in layers})
    if names != ["(无图层)"]:
        P("图层 (名称: 只描线/只填充/描线+填充):")
        for n in names[:25]:
            P(f"   {n}: {layers.get((n, 's'), 0)}/{layers.get((n, 'f'), 0)}/{layers.get((n, 'fs'), 0)}")
    else:
        P("图层: 无")

    w_cnt, w_len, w_hv = collections.Counter(), collections.Counter(), collections.Counter()
    dash, colors = collections.Counter(), collections.Counter()
    n_h = n_v = n_diag = n_curve = n_rect = n_short = 0
    seg_len = []
    items_per_path, closed_stroke = [], 0
    fill_h, fill_sub, fill_curve = [], [], 0
    for d in dr:
        subs = subpaths(d["items"])
        nseg = sum(len(pts) - 1 for pts, _ in subs)
        if d["type"] in ("s", "fs"):
            w = round(d.get("width") or 0, 2)
            w_cnt[w] += 1
            items_per_path.append(nseg)
            ds = d.get("dashes") or ""
            if ds and not ds.replace(" ", "").startswith("[]"):
                dash[ds] += 1
            c = d.get("color")
            colors[tuple(round(x, 2) for x in c) if c else None] += 1
            n_rect += sum(1 for it in d["items"] if it[0] in ("re", "qu"))
            n_curve += sum(1 for it in d["items"] if it[0] == "c")
            for pts, has_curve in subs:
                if len(pts) > 2 and abs(pts[0].x - pts[-1].x) < 0.05 and abs(pts[0].y - pts[-1].y) < 0.05:
                    closed_stroke += 1
                if has_curve:
                    continue
                for a, b in zip(pts, pts[1:]):
                    L = math.hypot(b.x - a.x, b.y - a.y)
                    if L < 0.01:
                        continue
                    seg_len.append(L)
                    w_len[w] += L
                    if abs(a.y - b.y) < 0.05:
                        n_h += 1
                        w_hv[w] += L
                    elif abs(a.x - b.x) < 0.05:
                        n_v += 1
                        w_hv[w] += L
                    else:
                        n_diag += 1
                    if L < 3:
                        n_short += 1
        if d["type"] == "f":
            fill_h.append(d["rect"].height)
            fill_sub.append(len(subs))
            fill_curve += any(c for _, c in subs)

    P("描线线宽 (线宽pt: 路径数, 直线总长pt, 横竖线占比):")
    for w, c in sorted(w_cnt.items(), key=lambda kv: -w_len[kv[0]])[:10]:
        hv = w_hv[w] / w_len[w] * 100 if w_len[w] else 0
        P(f"   {w}: {c}, {w_len[w]:.0f}, {hv:.0f}%")
    P(f"直线段: 横 {n_h}, 竖 {n_v}, 斜 {n_diag};  曲线 {n_curve};  矩形 {n_rect};  封闭的描线子路径 {closed_stroke}")
    P(f"直线段长度: {hist(seg_len, [1, 3, 6, 12, 25, 50, 100, 300], 'pt')}")
    P(f"每条描线路径的线段数: {hist(items_per_path, [2, 3, 5, 9, 21])}")
    P(f"虚线路径: {sum(dash.values())} 条, 样式 {len(dash)} 种 {list(dash.items())[:4]}")
    P(f"描线颜色 (前 5): {colors.most_common(5)}")
    if fill_h:
        P(f"只填充路径: {len(fill_h)} 个, 含曲线的 {fill_curve} 个")
        P(f"   高度: {hist(fill_h, [2, 4, 6, 8, 12, 20, 40], 'pt')}")
        P(f"   每个路径的子路径数: {hist(fill_sub, [2, 3, 5, 10, 30])}")
    small_fill = sum(1 for h in fill_h if 2 <= h <= 20)
    if len(words) > 20:
        verdict = "文字可以直接读取"
    elif cover > 0.5 and len(dr) < 50:
        verdict = "整页是图片，需要图像识别"
    elif small_fill > 50 and small_fill > n_short / 4:
        verdict = "文字是轮廓填充（印刷字体转成的图形）"
    elif n_short > 300:
        verdict = "文字是单线笔画（CAD 线字体）"
    else:
        verdict = "看不出文字的形式，把上面的数字发回来"
    P(f"判断: {verdict}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    path = sys.argv[1]
    doc = pymupdf.open(path)
    first, last = 1, min(3, doc.page_count)
    if len(sys.argv) > 2:
        a, _, b = sys.argv[2].partition("-")
        first, last = int(a), int(b or a)
    meta = doc.metadata or {}
    P(f"PyMuPDF {pymupdf.__version__}, Python {sys.version.split()[0]}")
    P(f"页数 {doc.page_count}, 加密 {doc.is_encrypted}, 权限码 {doc.permissions}")
    P(f"生成软件 creator: {meta.get('creator') or '-'}  producer: {meta.get('producer') or '-'}  格式: {meta.get('format') or '-'}")
    try:
        cfg = doc.layer_ui_configs()
        P(f"PDF 图层开关: {len(cfg)} 个")
    except Exception:
        pass
    for no in range(first, min(last, doc.page_count) + 1):
        page = doc[no - 1]
        try:
            page.remove_rotation()
        except Exception:
            pass
        probe_page(page, no)
    with open("probe_result.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(OUT) + "\n")
    print("\n已写入 probe_result.txt")


if __name__ == "__main__":
    main()

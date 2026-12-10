"""pdf_probe.py — 看一份图纸文件（PDF，或 TIF 等图片）里装的是什么。

只输出统计数字，不输出图纸上的文字和坐标。

用法:
    pip install pymupdf
    python pdf_probe.py 图纸.tif            # 图片：屏幕上每张图只出一行（字高、线粗、黑白还是灰度）和一句结论
    python pdf_probe.py 文件夹              # 文件夹里的图片全看一遍，最后给一行汇总
    python pdf_probe.py 图纸.tif -v         # 细节也打到屏幕上
    python pdf_probe.py 图纸.pdf            # PDF：默认看前 3 页
    python pdf_probe.py 图纸.pdf 1-10       # 指定页码范围
图片量字高和线粗另外需要 numpy 和 opencv。细节都写在 probe_result.txt 里。
"""
import collections
import math
import sys

import pymupdf

import glob
import os
import re

OUT = []
VERBOSE = False


def P(s=""):
    print(s)
    OUT.append(s)


def D(s=""):
    """细节：只写进 probe_result.txt，加 -v 才打到屏幕上。"""
    if VERBOSE:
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
    hv_segs, n_zero, thin_fill = [], 0, 0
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
                        n_zero += 1
                        continue
                    seg_len.append(L)
                    w_len[w] += L
                    if abs(a.y - b.y) < 0.05:
                        n_h += 1
                        w_hv[w] += L
                        if not ds or ds.replace(" ", "").startswith("[]"):
                            hv_segs.append(("h", a.y, min(a.x, b.x), max(a.x, b.x), w))
                    elif abs(a.x - b.x) < 0.05:
                        n_v += 1
                        w_hv[w] += L
                        if not ds or ds.replace(" ", "").startswith("[]"):
                            hv_segs.append(("v", a.x, min(a.y, b.y), max(a.y, b.y), w))
                    else:
                        n_diag += 1
                    if L < 3:
                        n_short += 1
        if d["type"] == "f":
            fill_h.append(d["rect"].height)
            fill_sub.append(len(subs))
            r = d["rect"]
            if len(subs) == 1 and nseg <= 4 and min(r.width, r.height) <= max(r.width, r.height) / 6:
                thin_fill += 1
            fill_curve += any(c for _, c in subs)

    P("描线线宽 (线宽pt: 路径数, 直线总长pt, 横竖线占比):")
    for w, c in sorted(w_cnt.items(), key=lambda kv: -w_len[kv[0]])[:10]:
        hv = w_hv[w] / w_len[w] * 100 if w_len[w] else 0
        P(f"   {w}: {c}, {w_len[w]:.0f}, {hv:.0f}%")
    P(f"直线段: 横 {n_h}, 竖 {n_v}, 斜 {n_diag};  曲线 {n_curve};  矩形 {n_rect};  封闭的描线子路径 {closed_stroke}")
    P(f"直线段长度: {hist(seg_len, [1, 3, 6, 12, 25, 50, 100, 300], 'pt')}")
    P(f"每条描线路径的线段数: {hist(items_per_path, [2, 3, 5, 9, 21])}")
    P(f"虚线路径: {sum(dash.values())} 条, 样式 {len(dash)} 种 {list(dash.items())[:4]}")
    # 共线、等间隔的短线段串：虚线或点划线被打散成一小段一小段时会这样；另外数一数“线在交叉处断开”的地方
    med_h = sorted(fill_h)[len(fill_h) // 2] if fill_h else 5.0
    gmax = max(1.5, 1.2 * med_h)
    groups = collections.defaultdict(list)
    for o, c, lo, hi, w in hv_segs:
        groups[(o, round(c, 1), w)].append((lo, hi))
    long_lines = collections.defaultdict(list)
    for (o, c, w), g in groups.items():
        for lo, hi in g:
            if hi - lo > 4 * gmax:
                long_lines[o].append((c, lo, hi))
    n_runs = n_run_segs = n_break = 0
    run_len, run_gap = [], []
    for (o, c, w), g in groups.items():
        g = sorted(set(g))
        run = [g[0]]
        for seg in g[1:] + [None]:
            gap = seg[0] - run[-1][1] if seg else None
            if seg and 0.05 < gap <= gmax:
                other = long_lines["v" if o == "h" else "h"]
                if any(run[-1][1] < c2 < seg[0] and lo2 < c < hi2 for c2, lo2, hi2 in other[:20000]):
                    n_break += 1
                run.append(seg)
                continue
            if len(run) >= 4:
                n_runs += 1
                n_run_segs += len(run)
                run_len += [b - a for a, b in run]
                run_gap += [run[k + 1][0] - run[k][1] for k in range(len(run) - 1)]
            run = [seg] if seg else []
    P(f"共线的短线段串（4 段以上）: {n_runs} 串, 共 {n_run_segs} 段")
    if run_len:
        P(f"   段长: {hist(run_len, [0.5, 1, 2, 4, 8, 16, 32], 'pt')}")
        P(f"   间隙: {hist(run_gap, [0.25, 0.5, 1, 2, 4], 'pt')}")
    P(f"缺口里穿过一根垂直长线的地方: {n_break} 处;  零长度线段: {n_zero};  细长的填充矩形: {thin_fill}")
    P(f"描线颜色 (前 5): {colors.most_common(5)}")
    if fill_h:
        P(f"只填充路径: {len(fill_h)} 个, 含曲线的 {fill_curve} 个")
        P(f"   高度: {hist(fill_h, [0.5, 1, 2, 4, 6, 8, 12, 20, 40], 'pt')}")
        P(f"   每个路径的子路径数: {hist(fill_sub, [2, 3, 5, 10, 30])}")
    small_fill = sum(1 for h in fill_h if 0.5 <= h <= 20)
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


def probe_image(page, no, path):
    """整页是一张图片（TIF、扫描件）。返回 (字高像素, 线粗像素, "黑白"/"灰度"/"彩色")，量不了时返回 None。"""
    info = max(page.get_image_info(), key=lambda i: i["width"] * i["height"], default=None)
    if info is None:
        D(f"--- 第 {no} 页: 没有图片")
        return None
    w, h = info["width"], info["height"]
    dpi = w / max(page.rect.width, 1) * 72
    D(f"--- 第 {no} 页: {w} x {h} 像素（{w * h / 1e6:.0f} 百万像素），约 {dpi:.0f} dpi，"
      f"纸面 {page.rect.width / 72 * 25.4:.0f} x {page.rect.height / 72 * 25.4:.0f} mm，颜色 {info.get('cs-name', '-')}，文件 {os.path.getsize(path) / 1e6:.1f} MB")
    try:
        import cv2
        import numpy as np
    except ImportError:
        P("没装 numpy / opencv，字高和线粗量不了（pip install numpy opencv-python-headless）")
        return None
    k = 1 if w * h <= 60e6 else 2 if w * h <= 240e6 else 3         # 图太大时先缩小再量，省内存
    z = w / max(page.rect.width, 1) / k
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
    rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)
    colour = pix.n >= 3 and int(np.abs(rgb[::7, ::7, 0].astype(int) - rgb[::7, ::7, 2]).max()) > 40
    gray = rgb[:, :, 0] if pix.n < 3 else rgb[:, :, :3].min(axis=2)  # 彩色的线取最深的那个通道
    gh = np.bincount(gray.ravel(), minlength=256)
    dark = gh[:100].sum() > gh[156:].sum()
    if k > 1:                                                       # 缩小会插出灰色来：是不是纯黑白要在原尺寸上看，取中间一块
        r = page.rect
        c = pymupdf.Rect(r.width * 0.4, r.height * 0.4, r.width * 0.6, r.height * 0.6)
        px = page.get_pixmap(matrix=pymupdf.Matrix(z * k, z * k), clip=c, colorspace=pymupdf.csGRAY, alpha=False)
        gh = np.bincount(np.frombuffer(px.samples, np.uint8), minlength=256)
    levels = int((gh > 0.001 * gh.sum()).sum())
    if dark:
        gray = 255 - gray
    ink = (gray < 128).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    ch, cw = st[1:, cv2.CC_STAT_HEIGHT], st[1:, cv2.CC_STAT_WIDTH]
    sel = (ch >= 5) & (ch <= 90) & (cw >= 2) & (cw <= 90)
    hh = np.bincount(ch[sel], minlength=92).astype(float)
    sm = hh + np.roll(hh, 1) + np.roll(hh, -1)
    u = (int(sm[6:].argmax()) + 6) * k
    runs = []                                                       # 线粗：长横线、长竖线的粗细
    L = max(int(4 * u / k), 20)
    for o in ("h", "v"):
        ker = cv2.getStructuringElement(cv2.MORPH_RECT, (L, 1) if o == "h" else (1, L))
        m = cv2.morphologyEx(ink, cv2.MORPH_OPEN, ker)
        n2, _, st2, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        t = st2[1:, cv2.CC_STAT_HEIGHT if o == "h" else cv2.CC_STAT_WIDTH]
        ln = st2[1:, cv2.CC_STAT_WIDTH if o == "h" else cv2.CC_STAT_HEIGHT]
        runs += [int(v) * k for v, l_ in zip(t, ln) if l_ >= L and v <= u / k]
    tline = collections.Counter(runs).most_common(1)[0][0] if runs else 0
    kind = "彩色" if colour else "黑白" if levels <= 2 else "灰度"
    D(f"底色 {'深' if dark else '浅'}，灰度级数 {levels}（2 = 纯黑白），墨迹占 {ink.mean() * 100:.1f}%，连通块 {n - 1} 个")
    D(f"字高（小连通块高度的众数）约 {u} 像素 = {u / dpi * 25.4:.1f} mm" + ("（缩小后量的，有 ±%d 像素的误差）" % k if k > 1 else ""))
    if runs:
        D("长线的粗细（像素）: " + hist_px(runs) + f"  共 {len(runs)} 条")
    D("小连通块高度分布（像素）: " + hist([int(v) * k for v in ch[sel]], [8, 12, 16, 20, 24, 32, 48, 64]))
    return u, tline, kind


def verdict(u, t, kind):
    """一句结论。合适的范围是样图上试过的范围：字高 13 到 60 像素，线粗是字高的 6% 到 30%，纯黑白。"""
    if u < 13:
        return "字太小，位号会读错一批；找更高分辨率的图"
    if kind != "黑白" or u > 60 or not (0.06 * u <= t <= 0.3 * u):
        return "能跑，但这个档位没试过"
    return "合适，直接跑"


def probe_images(files, first, last):
    got = []
    for path in files:
        try:
            doc = pymupdf.open(path)
        except Exception as e:
            P(f"{os.path.basename(path)}: 打不开（{type(e).__name__}）")
            continue
        D(f"=== {os.path.basename(path)}: 页数 {doc.page_count}, 格式 {(doc.metadata or {}).get('format') or '-'}")
        for no in range(first, min(last, doc.page_count) + 1):
            r = probe_image(doc[no - 1], no, path)
            if r:
                got.append(r)
                name = os.path.basename(path) + (f" 第{no}页" if doc.page_count > 1 else "")
                P(f"{name}: 字 {r[0]}  线 {r[1]}  {r[2]}   {verdict(*r)}")
        doc.close()
    if len(got) > 1:
        us, ts = sorted(r[0] for r in got), sorted(r[1] for r in got)
        rng = lambda v: str(v[0]) if v[0] == v[-1] else f"{v[0]}~{v[-1]}"
        kinds = "/".join(sorted({r[2] for r in got}))
        worst = min(got, key=lambda r: (verdict(*r) == "合适，直接跑", r[0]))
        P(f"汇总 {len(got)} 张: 字 {rng(us)}  线 {rng(ts)}  {kinds}   {verdict(*worst)}")
    if got and all(verdict(*r) == "合适，直接跑" for r in got):
        P("都合适，不用带数字回来。")
    elif got:
        P("带回上面" + ("“汇总”那一行" if len(got) > 1 else "那一行") + "就够了（字、线、黑白/灰度）。")


def hist_px(values):
    c = collections.Counter(values)
    return "  ".join(f"{k}:{v}" for k, v in sorted(c.items())[:12])


IMG_EXT = (".tif", ".tiff", ".png", ".jpg", ".jpeg", ".bmp")


def main():
    global VERBOSE
    try:
        sys.stdout.reconfigure(errors="replace")             # 终端的编码显示不了某个字时不报错
    except Exception:
        pass
    args = [a for a in sys.argv[1:] if a != "-v"]
    VERBOSE = "-v" in sys.argv[1:]
    if not args:
        print(__doc__)
        return
    first, last = 1, 3
    if len(args) > 1 and re.fullmatch(r"\d+(-\d+)?", args[-1]):
        a, _, b = args.pop().partition("-")
        first, last = int(a), int(b or a)
    files = []
    for a in args:
        if os.path.isdir(a):
            files += sorted(f for f in glob.glob(os.path.join(a, "*")) if f.lower().endswith(IMG_EXT + (".pdf",)))
        else:
            files += sorted(glob.glob(a)) or [a]
    D(f"PyMuPDF {pymupdf.__version__}, Python {sys.version.split()[0]}")
    images = [f for f in files if f.lower().endswith(IMG_EXT)]
    if images:
        probe_images(images, first, last)
    for path in [f for f in files if f not in images]:
        probe_pdf(path, first, last)
    with open("probe_result.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(OUT) + "\n")
    print("\n细节在 probe_result.txt")


def probe_pdf(path, first, last):
    doc = pymupdf.open(path)
    if not doc.is_pdf:
        probe_images([path], first, last)
        return
    last = min(last, doc.page_count)
    meta = doc.metadata or {}
    P(f"=== {os.path.basename(path)}")
    P(f"页数 {doc.page_count}, 加密 {doc.is_encrypted}, 权限码 {doc.permissions}")
    P(f"生成软件 creator: {meta.get('creator') or '-'}  producer: {meta.get('producer') or '-'}  格式: {meta.get('format') or '-'}")
    try:
        cfg = doc.layer_ui_configs()
        P(f"PDF 图层开关: {len(cfg)} 个")
    except Exception:
        pass
    for no in range(first, last + 1):
        page = doc[no - 1]
        try:
            page.remove_rotation()
        except Exception:
            pass
        probe_page(page, no)


if __name__ == "__main__":
    main()

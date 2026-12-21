"""图片上的字：把字形归类，对着字体模板认字。

SHX 这类 CAD 字体在 PDF 里是一堆线，没有“文字”可读，只能看形状。等宽 CAD 字体里同一个字每次长得一样，
所以先把所有字形按形状归类，再给每一类定一个字。
"""
from __future__ import annotations

import json
import os

import cv2
import numpy as np

from . import cadfont

GW, GH = 20, 28


def string_glyphs(o, blobs, u=None):
    """一串字 → [(blob, 归一化位图)]，顺序是阅读顺序。竖排（逆时针转了 90°）先转正。"""
    if o == "h":
        bl = sorted(blobs, key=lambda b: b.bbox[0])
        lohi = lambda b: (b.bbox[1], b.bbox[3])
        gap = lambda a, b: b.bbox[0] - a.bbox[2]
    else:
        bl = sorted(blobs, key=lambda b: -b.bbox[3])           # 从下往上读
        lohi = lambda b: (b.bbox[0], b.bbox[2])                # 转正以后的“上、下”= 原图的左、右
        gap = lambda a, b: a.bbox[1] - b.bbox[3]
    line = (min(lohi(b)[0] for b in bl), max(lohi(b)[1] for b in bl))
    lh_line = line[1] - line[0] + 1
    # 上下沿按一段一段的字来定：同一行里夹着汉字（比字母高一截）时，字母不会被压扁
    runs = [[bl[0]]]
    for a, b in zip(bl, bl[1:]):
        if gap(a, b) > 0.5 * lh_line:
            runs.append([])
        runs[-1].append(b)
    span = []
    for r in runs:
        t_, b_ = min(lohi(b)[0] for b in r), max(lohi(b)[1] for b in r)
        tall = max(lohi(b)[1] - lohi(b)[0] + 1 for b in r)
        span += [(t_, b_) if tall >= 0.78 * lh_line or (u and tall >= 0.9 * u) else line] * len(r)      # 只有小写字、横杠的段量不出字高，用整行的
    out = []
    for b, (top, bot) in zip(bl, span):
        lh0 = max(bot - top + 1, 4)
        f = getattr(b, "hi_f", 1)                              # 有高清版的字形就用高清的（矢量页面认字时多画一遍放大的）
        m = (b.mask_hi if f > 1 else b.mask).astype(np.uint8)
        lh = lh0 * f
        if o == "h":
            off = (b.bbox[1] - top) * f
        else:
            m = cv2.rotate(m, cv2.ROTATE_90_CLOCKWISE)
            off = (b.bbox[0] - top) * f
        canvas = np.zeros((lh, max(m.shape[1], 1)), np.uint8)
        canvas[off:off + m.shape[0], :m.shape[1]] = m[:lh - off]
        s = GH / lh
        w = max(1, min(GW, int(round(canvas.shape[1] * s))))
        img = cv2.resize(canvas * 255, (w, GH), interpolation=cv2.INTER_AREA)
        cell = np.zeros((GH, GW), np.uint8)
        x0 = (GW - w) // 2
        cell[:, x0:x0 + w] = img
        out.append((b, cell))
    return out


def _vec(cell):
    v = cv2.GaussianBlur(cell, (3, 3), 0).astype(np.float32).ravel()
    n = np.linalg.norm(v)
    return v / n if n else v


def cluster(cells, thr=0.86):
    """按形状归类（先到先得的领头法）。返回 (每个字形的类号, 每一类的平均图)。"""
    centers, sums, counts, ids = [], [], [], []
    for c in cells:
        v = _vec(c)
        if centers:
            sims = np.dot(np.array(centers), v)
            k = int(sims.argmax())
            if sims[k] >= thr:
                sums[k] += c.astype(np.float32)
                counts[k] += 1
                m = sums[k] / counts[k]
                centers[k] = _vec(m.astype(np.uint8))
                ids.append(k)
                continue
        centers.append(v)
        sums.append(c.astype(np.float32))
        counts.append(1)
        ids.append(len(centers) - 1)
    return ids, [(s / n).astype(np.uint8) for s, n in zip(sums, counts)], counts


class Font:
    """字体模板：每个字若干张平均图。"""

    def __init__(self, items=None, alts=None):
        self.labels, self.vecs, self.alts, self.pairs = [], None, [], {}
        if items:
            self.set(items, alts)

    def set(self, items, alts=None):
        """alts: 和 items 一一对应，每个字形“当成字母最像哪几个、当成数字最像哪几个” → {"A": [(字, 相似度), ...], "0": [...]}。"""
        self.labels = [l for l, _ in items]
        self.vecs = np.array([_vec(c) for _, c in items])
        self.alts = list(alts) if alts else [None] * len(items)

    @classmethod
    def load(cls, path):
        d = json.load(open(path, encoding="utf-8"))
        return cls([(it["ch"], np.array(it["img"], np.uint8).reshape(GH, GW)) for it in d["glyphs"]])

    def save(self, path, items):
        json.dump({"size": [GW, GH], "glyphs": [{"ch": l, "img": c.ravel().tolist()} for l, c in items]}, open(path, "w", encoding="utf-8"))

    def read(self, cell):
        sims = np.dot(self.vecs, _vec(cell))
        k = int(sims.argmax())
        return self.labels[k], float(sims[k])

    def read_alts(self, cell):
        """除了最像的那个字，再给出“如果这一位是字母 / 是数字，各是什么字”和各自的相似度。"""
        sims = np.dot(self.vecs, _vec(cell))
        k = int(sims.argmax())
        out = {}
        for kind in ("A", "0"):
            best = dict(self.alts[k].get(kind, ())) if self.alts[k] else {}
            for i, ch in enumerate(self.labels):
                if kind_of(ch) == kind and sims[i] > best.get(ch, -1.0):
                    best[ch] = float(sims[i])
            out[kind] = sorted(best.items(), key=lambda t: -t[1])[:3]
        lab, sim = self.labels[k], float(sims[k])
        if lab in self.pairs:                                  # B 和 8、S 和 5 这几对：归类时常常混进同一类，拿这个字自己和标准字形再比一次
            other, own_v, oth_v = self.pairs[lab]
            v = _vec(cell)
            if float(np.dot(oth_v, v).max()) > float(np.dot(own_v, v).max()) + 0.015:
                kind = kind_of(other)
                out[kind] = [(other, sim)] + [t for t in out[kind] if t[0] != other][:2]
                lab = other
        return lab, sim, out


def kind_of(ch):
    """字的种类：大写字母 "A"、数字 "0"、其它 None。"""
    return "A" if len(ch) == 1 and "A" <= ch <= "Z" else "0" if len(ch) == 1 and ch in "0123456789" else None


def read_strings(strings, font, u, min_score=0.72):
    """认字、按空隙分词。返回 [{"text","bbox","o","conf","words":[{"text","bbox","conf"}]}]。"""
    out = []
    for o, blobs in strings:
        gl = string_glyphs(o, blobs, u)
        chars = []
        for b, cell in gl:
            ch, sc, alt = font.read_alts(cell)
            chars.append((b, ch if sc >= min_score else "?", sc, alt))
        gaps = []
        for (a, *_), (b, *_) in zip(chars, chars[1:]):
            gaps.append(b.bbox[0] - a.bbox[2] if o == "h" else a.bbox[1] - b.bbox[3])
        med = sorted(gaps)[len(gaps) // 2] if gaps else 0
        # 字排得紧的字体（印刷体、比例字体）空格本身就窄；字距本来就大的等宽 CAD 字，空格要更宽才算
        cut = max(1.75 * med, (0.3 if med < 0.15 * u else 0.75) * u)
        words, cur = [], [chars[0]]
        for g, c in zip(gaps, chars[1:]):
            if g > cut:
                words.append(cur)
                cur = []
            cur.append(c)
        words.append(cur)
        ws = []
        for w in words:
            bb = [min(c[0].bbox[0] for c in w), min(c[0].bbox[1] for c in w), max(c[0].bbox[2] for c in w), max(c[0].bbox[3] for c in w)]
            ws.append({"text": "".join(c[1] for c in w), "bbox": bb, "conf": float(np.mean([c[2] for c in w])),
                       "chars": [(ch, list(b.bbox), sc, alt) for b, ch, sc, alt in w]})
        bb = [min(w["bbox"][0] for w in ws), min(w["bbox"][1] for w in ws), max(w["bbox"][2] for w in ws), max(w["bbox"][3] for w in ws)]
        out.append({"text": " ".join(w["text"] for w in ws), "bbox": bb, "o": o, "conf": float(np.mean([w["conf"] for w in ws])), "words": ws})
    return out


# ------------------------------------------------------------------ 用本机字体给字形定名
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789abcdefghijklmnopqrstuvwxyz-/().#+%"
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msmincho.ttc", r"C:\Windows\Fonts\msgothic.ttc", r"C:\Windows\Fonts\cour.ttf", r"C:\Windows\Fonts\courbd.ttf",
    r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\meiryo.ttc",
    r"C:\Windows\Fonts\YuGothM.ttc", r"C:\Windows\Fonts\consola.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    # 自带的 CAD 线字体，@ 后面是横向压缩的倍数
    "cad-simplex@1.0", "cad-simplex@0.8", "cad-simplex@0.65", "cad-txt@1.0", "cad-txt@0.8",
]


def _to_cell(rows):
    """上下正好是一个大写字高的 0/1 小图 → 和图上字形同一格式的小图。"""
    xs = np.where(rows.max(axis=0))[0]
    if len(xs) == 0:
        return None
    sub = rows[:, xs.min():xs.max() + 1]
    w = max(1, min(GW, int(round(sub.shape[1] * GH / sub.shape[0]))))
    img = cv2.resize(sub * 255, (w, GH), interpolation=cv2.INTER_AREA)
    cell = np.zeros((GH, GW), np.uint8)
    cell[:, (GW - w) // 2:(GW - w) // 2 + w] = img
    return cell


def reference_cells(paths, u, chars=CHARS):
    """把字体里的字按图上的字高画出来（糊的程度和图上差不多），做成和图上字形同一格式的小图。"""
    from PIL import Image, ImageDraw, ImageFont
    out = []
    for path in paths:
        if path.startswith("cad-"):
            style, _, width = path.partition("@")
            t0 = max(1, int(round(u / 10.0)))
            for t in (t0, t0 + 1):
                for ch in chars:
                    m = cadfont.render(style, ch, int(round(u)), float(width or 1), t)
                    cell = _to_cell(m) if m is not None else None
                    if cell is not None:
                        out.append((ch, cell, path))
            continue
        if not os.path.exists(path):
            continue
        for weight in (0, 1):
            size = 10
            f = ImageFont.truetype(path, size)
            capb = f.getbbox("H")
            size = max(6, int(round(size * u / max(capb[3] - capb[1], 1))))
            f = ImageFont.truetype(path, size)
            capb = f.getbbox("H")
            top, bot = capb[1], capb[3]
            for ch in chars:
                im = Image.new("L", (size * 3, size * 3), 0)
                d = ImageDraw.Draw(im)
                d.text((size, size // 2), ch, 255, font=f, stroke_width=weight)
                a = np.asarray(im)
                m = (a > 90).astype(np.uint8)
                rows = m[size // 2 + top - weight:size // 2 + bot + weight]
                cell = _to_cell(rows)
                if cell is not None:
                    out.append((ch, cell, os.path.basename(path)))
    return out


def name_clusters(means, counts, refs, min_sim=0.70):
    """每一类字形和本机字体比，取最像的字。返回 [(字, 相似度, 第二像的字, 相似度)]。"""
    R = np.array([_vec(c) for _, c, _ in refs])
    labs = [l for l, _, _ in refs]
    out = []
    for m in means:
        sims = np.dot(R, _vec(m))
        best = {}
        for l, sv in zip(labs, sims):
            if sv > best.get(l, -1):
                best[l] = float(sv)
        top = sorted(best.items(), key=lambda kv: -kv[1])[:2]
        need = min_sim if kind_of(top[0][0]) or top[0][0] == "-" else max(min_sim, 0.82)      # 小写字和符号要更像才算：汉字的零件最爱冒充它们
        out.append((top[0][0] if top[0][1] >= need else "?", top[0][1], top[1][0], top[1][1]))
    return out


# ------------------------------------------------------------------ 字形标注页
LABEL_PAGE = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>字形标注</title>
<style>body{font:14px/1.5 system-ui,"Microsoft YaHei",sans-serif;margin:16px;color:#1c2430}
.g{display:inline-block;width:74px;margin:4px;text-align:center;border:1px solid #d5dbe3;border-radius:6px;padding:4px;background:#fff}
.g.low{border-color:#e07b00;background:#fff7ec}.g canvas{image-rendering:pixelated;width:60px;height:84px;background:#fff}
.g input{width:44px;text-align:center;font:600 16px monospace;border:1px solid #b9c2cf;border-radius:4px}
.g small{display:block;color:#687487}button{font:inherit;padding:6px 14px;margin-right:8px}#bar{position:sticky;top:0;background:#f4f6f9;padding:8px;border-bottom:1px solid #d5dbe3}</style></head>
<body><div id="bar"><b>字形标注</b>　每个格子是图上出现的一种字形，下面是工具猜的字。猜错的改掉，不是字的（符号碎片、汉字、假名）留空或填 ? 。
橙色的是没把握的。改完点 <button id="exp">导出字体文件</button><span id="info"></span></div><div id="box"></div>
<script>
const D = /*DATA*/null;
const box = document.getElementById('box');
D.glyphs.forEach((g, i) => { const d = document.createElement('div'); d.className = 'g' + (g.sim < D.sure ? ' low' : '');
  const c = document.createElement('canvas'); c.width = D.size[0]; c.height = D.size[1]; const x = c.getContext('2d'); const im = x.createImageData(D.size[0], D.size[1]);
  g.img.forEach((v, k) => { im.data[4 * k] = im.data[4 * k + 1] = im.data[4 * k + 2] = 255 - v; im.data[4 * k + 3] = 255; }); x.putImageData(im, 0, 0);
  const inp = document.createElement('input'); inp.value = g.ch === '?' ? '' : g.ch; inp.maxLength = 1; inp.dataset.i = i;
  const s = document.createElement('small'); s.textContent = g.n + ' 次';
  d.append(c, inp, s); box.append(d); });
document.getElementById('info').textContent = `共 ${D.glyphs.length} 种字形`;
document.getElementById('exp').onclick = () => { const out = {size: D.size, glyphs: []};
  document.querySelectorAll('input').forEach(inp => { const ch = inp.value.trim(); out.glyphs.push({ch: ch || '?', img: D.glyphs[+inp.dataset.i].img}); });
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], {type: 'application/json'})); a.download = D.name; a.click(); };
</script></body></html>"""


def glyph_cells(strings, u=None):
    cells = []
    for o, bl in strings:
        cells += [c for _, c in string_glyphs(o, bl, u)]
    return cells


def build_font(strings_per_page, u, base=None, thr=0.93, min_count=3):
    """把图上的字形归类并定名。base: 已有的字体模板（没有就用本机字体猜）。
    返回 (Font, 标注页用的数据)。"""
    cells = []
    for strings in strings_per_page:
        cells += glyph_cells(strings, u)
    if not cells:
        return None, None
    ids, means, counts = cluster(cells, thr=thr)
    rows, extra, refs = [], [], []
    if base is not None:
        for k in range(len(means)):
            if counts[k] >= min_count:
                ch, sc = base.read(means[k])
                rows.append((ch, sc, counts[k], means[k]))
    else:
        refs = reference_cells(FONT_CANDIDATES, u)
        if refs:
            # 先看图上的字最像本机哪一种字体，只拿那一种来定名（混着几种字体比，I l 1 这类会互相串）
            V = np.array([_vec(m) for m in means])
            wgt = np.minimum(np.array(counts, float), 5.0)
            fonts = sorted({f for _, _, f in refs})
            score = {}
            for f in fonts:
                Rf = np.array([_vec(c) for _, c, ff in refs if ff == f])
                score[f] = float((np.dot(V, Rf.T).max(axis=1) * wgt).sum() / wgt.sum())
            best_f = max(score, key=score.get)
            near = {f for f in fonts if score[f] >= score[best_f] - 0.015}      # 分不出高下的几种一起用：差别往往只在 0 1 I 这几个字上
            refs = [r for r in refs if r[2] in near]
            build_font.picked = (sorted(near), round(score[best_f], 3))
            for k in range(len(means)):
                ch, sc = name_clusters([means[k]], [counts[k]], refs)[0][:2]
                if counts[k] >= min_count or sc >= 0.86:       # 只出现一两次的字形，够像才收
                    rows.append((ch, sc, counts[k], means[k]))
            if score[best_f] >= 0.86:                          # 图上的字和这种字体基本一样：字体本身也当模板，图上没出现过的字也能认
                extra = [(ch, c) for ch, c, _ in refs]
        else:
            rows = [("?", 0.0, counts[k], means[k]) for k in range(len(means)) if counts[k] >= min_count]
    rows.sort(key=lambda r: (r[0], -r[2]))
    items = [(ch, m) for ch, sc, n, m in rows] + extra
    alts = None
    if base is None and refs:                                  # 每一类字形：当字母看像谁、当数字看像谁（0 和 O 这种单看形状分不开的，留给位号的格式去定）
        lab = np.array([ch for ch, _, _ in refs])
        R = np.array([_vec(c) for _, c, _ in refs])
        cls = {kind: np.array([kind_of(ch) == kind for ch in lab]) for kind in ("A", "0")}
        alts = []
        for _, m in items[:len(rows)]:
            sims = np.dot(R, _vec(m))
            d = {}
            for kind, sel in cls.items():
                top = {}
                for i in np.nonzero(sel)[0]:
                    top[str(lab[i])] = max(top.get(str(lab[i]), -1.0), float(sims[i]))
                d[kind] = sorted(top.items(), key=lambda t: -t[1])[:3]
            alts.append(d)
        alts += [None] * len(extra)
    data = {"size": [GW, GH], "sure": 0.9, "glyphs": [{"ch": ch, "sim": round(float(sc), 3), "n": int(n), "img": m.ravel().tolist()} for ch, sc, n, m in rows]}
    font = Font(items, alts)
    if base is None and extra:
        by = {}
        for ch, c in extra:
            by.setdefault(ch, []).append(_vec(c))
        for a, b in ("B8", "S5", "Z2", "G6"):
            if a in by and b in by:
                va, vb = np.array(by[a]), np.array(by[b])
                font.pairs[a], font.pairs[b] = (b, va, vb), (a, vb, va)
    return font, data


def write_label_page(data, path, font_name):
    data = dict(data, name=font_name)
    html = LABEL_PAGE.replace("/*DATA*/null", json.dumps(data))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)

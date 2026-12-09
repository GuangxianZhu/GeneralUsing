"""第 2 步：把“转成轮廓的文字”读回字符串。

做法：每个字的轮廓画成 40x40 的小位图，和本机字体渲染出来的模板逐个比对（重叠面积 / 合并面积）。
只依赖 PyMuPDF；模板来自 PyMuPDF 自带字体和本机装的常见字体。
"""
from __future__ import annotations

import heapq
import os
import statistics
from dataclasses import dataclass, field

import pymupdf

from .geom import Grid, UF, bbox_of, bbox_union

CELL, LINE, TOP, LEFT, PITCH = 40, 24, 8, 4, 56
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-/.:()+%#abcdefghijklmnopqrstuvwxyz"
_TBL = bytes(49 if i < 128 else 48 for i in range(256))          # 深色 -> '1'
_FULL = (1 << (CELL * CELL)) - 1
_COL0 = sum(1 << (r * CELL + CELL - 1) for r in range(CELL))      # 每行最左一位
_COLN = sum(1 << (r * CELL) for r in range(CELL))                 # 每行最右一位
popcount = int.bit_count if hasattr(int, "bit_count") else (lambda v: bin(v).count("1"))

BUILTIN = [("helvetica", "helv"), ("times", "tiro"), ("courier", "cour"), ("droid-sans", "japan")]
FONT_FILES = [
    "msgothic.ttc", "msmincho.ttc", "meiryo.ttc", "yugothr.ttc", "yugothm.ttc", "yumin.ttf",
    "biz-udgothicr.ttc", "biz-udminchom.ttc", "arial.ttf", "times.ttf", "tahoma.ttf", "verdana.ttf",
    "calibri.ttf", "consola.ttf", "cour.ttf", "segoeui.ttf", "micross.ttf", "century.ttf",
    "isocpeur.ttf", "isocteur.ttf", "romans__.ttf", "simplex_.ttf", "txt_____.ttf", "monotxt_.ttf",
    "liberationsans-regular.ttf", "liberationserif-regular.ttf", "liberationmono-regular.ttf",
    "dejavusans.ttf", "notosanscjk-regular.ttc", "notoserifcjk-regular.ttc",
]


def _font_dirs():
    dirs = []
    win = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
    if win:
        dirs.append(os.path.join(win, "Fonts"))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        dirs.append(os.path.join(local, "Microsoft", "Windows", "Fonts"))
    dirs += ["/usr/share/fonts", "/usr/local/share/fonts", "/Library/Fonts", "/System/Library/Fonts",
             os.path.expanduser("~/.fonts"), os.path.expanduser("~/Library/Fonts")]
    return [d for d in dirs if os.path.isdir(d)]


def find_fonts(extra=(), exclude=()):
    """返回 [(名称, pymupdf.Font)]。"""
    want = set(FONT_FILES)
    found = {}
    for d in _font_dirs():
        for root, _, files in os.walk(d):
            for f in files:
                if f.lower() in want and f.lower() not in found:
                    found[f.lower()] = os.path.join(root, f)
    specs = [(n, ("builtin", b)) for n, b in BUILTIN]
    specs += [(os.path.splitext(k)[0], ("file", v)) for k, v in sorted(found.items())]
    specs += [(os.path.splitext(os.path.basename(p))[0].lower(), ("file", p)) for p in extra]
    out = []
    for name, (kind, val) in specs:
        if name in exclude:
            continue
        try:
            out.append((name, pymupdf.Font(val) if kind == "builtin" else pymupdf.Font(fontfile=val)))
        except Exception:
            pass
    return out


def _cell_bits(samples, stride, ox, oy):
    v = 0
    for r in range(CELL):
        off = (oy + r) * stride + ox
        v = (v << CELL) | int(samples[off:off + CELL].translate(_TBL), 2)
    return v


def _shifts(v):
    return (v, ((v & ~_COL0) << 1) & _FULL, (v & ~_COLN) >> 1, (v << CELL) & _FULL, v >> CELL)


class Templates:
    def __init__(self, extra=(), exclude=(), alphabet=ALPHABET):
        self.items = []          # (字体, 字符, 位图, 黑点数)
        self.fonts = []
        self.alphabet = alphabet
        for name, font in find_fonts(extra, exclude):
            try:
                n = self._build(name, font)
                if n:
                    self.fonts.append(name)
            except Exception:
                continue
        self._cache = {}
        self.active = None       # 只用这些字体（第二轮收窄后）

    def _build(self, name, font):
        chars = [ch for ch in self.alphabet if font.has_glyph(ord(ch))]
        if "H" not in chars:
            return 0
        # 第一遍：量出大写字高和每个字的左边距
        big, per = 200, 10
        doc = pymupdf.open()
        page = doc.new_page(width=per * big, height=((len(chars) + per - 1) // per) * big)
        tw = pymupdf.TextWriter(page.rect)
        for i, ch in enumerate(chars):
            tw.append(((i % per) * big + 50, (i // per) * big + 150), ch, font=font, fontsize=100)
        tw.write_text(page)
        pix = page.get_pixmap(colorspace=pymupdf.csGRAY, alpha=False)
        sm, st = pix.samples, pix.stride
        lsb, cap = {}, None
        for i, ch in enumerate(chars):
            ox, oy = (i % per) * big, (i // per) * big
            minx, top = None, None
            for r in range(big):
                row = sm[(oy + r) * st + ox:(oy + r) * st + ox + big].translate(_TBL)
                k = row.find(b"1")
                if k >= 0:
                    minx = k if minx is None else min(minx, k)
                    if top is None:
                        top = r
            if minx is None:
                continue
            lsb[ch] = (minx - 50) / 100.0
            if ch == "H":
                cap = (150 - top) / 100.0
        doc.close()
        if not cap or cap < 0.3:
            return 0
        # 第二遍：按统一的字高画进小格子
        fs = LINE / cap
        chars = [ch for ch in chars if ch in lsb]
        per = 30
        doc = pymupdf.open()
        page = doc.new_page(width=per * PITCH, height=((len(chars) + per - 1) // per) * PITCH)
        tw = pymupdf.TextWriter(page.rect)
        for i, ch in enumerate(chars):
            ox, oy = (i % per) * PITCH, (i // per) * PITCH
            tw.append((ox + LEFT - lsb[ch] * fs, oy + TOP + LINE), ch, font=font, fontsize=fs)
        tw.write_text(page)
        pix = page.get_pixmap(colorspace=pymupdf.csGRAY, alpha=False)
        sm, st = pix.samples, pix.stride
        n = 0
        for i, ch in enumerate(chars):
            bits = _cell_bits(sm, st, (i % per) * PITCH, (i // per) * PITCH)
            pc = popcount(bits)
            if pc:
                self.items.append((name, ch, bits, pc))
                n += 1
        doc.close()
        return n

    def classify(self, bits):
        """返回 [(字符, 得分, 字体)]，按得分从高到低，每个字符只留最好的一个。"""
        key = bits
        if key in self._cache:
            return self._cache[key]
        pc = popcount(bits)
        cands = []
        if pc:
            for font, ch, tb, tp in self.items:
                if self.active and font not in self.active:
                    continue
                if tp > 2.4 * pc or pc > 2.4 * tp:
                    continue
                inter = popcount(bits & tb)
                if inter * 3 < min(pc, tp):
                    continue
                cands.append((inter / (pc + tp - inter), ch, font, tb, tp))
        best = {}
        for iou, ch, font, tb, tp in heapq.nlargest(10, cands, key=lambda c: c[0]):
            for sv in _shifts(bits)[1:]:
                inter = popcount(sv & tb)
                iou = max(iou, inter / (pc + tp - inter))
            if ch not in best or iou > best[ch][0]:
                best[ch] = (iou, font)
        out = sorted(((ch, s, f) for ch, (s, f) in best.items()), key=lambda t: -t[1])
        self._cache[key] = out
        return out

    def narrow(self, votes, keep=3):
        fonts = [f for f, _ in sorted(votes.items(), key=lambda kv: -kv[1])[:keep]]
        if fonts:
            self.active = set(fonts)
            self._cache = {}
        return fonts


# ---------------------------------------------------------------- 字形和行
@dataclass
class Glyph:
    bbox: tuple
    subs: list
    fid: int = -1


@dataclass
class Line:
    bbox: tuple
    text: str = ""
    conf: float = 0.0
    rot: int = 0
    chars: list = field(default_factory=list)     # {"bbox", "alts": [(字符, 得分)], "space": 后面是否有空格}
    words: list = field(default_factory=list)     # {"text", "bbox", "i0", "i1"}
    source: str = "glyph"
    h: float = 0.0                                # 行高（大写字母的高度）


def _sub_bbox(sub):
    pts = []
    for it in sub:
        pts += it[1:]
    return bbox_of(pts)


def to_glyphs(fills):
    """填充路径 -> 字形。一条路径通常就是一个字；很宽的路径按子路径在水平方向的重叠拆开。"""
    out = []
    for f in fills:
        w, h = f.bbox[2] - f.bbox[0], f.bbox[3] - f.bbox[1]
        if len(f.subs) == 1 or w <= 1.4 * max(h, 0.1):
            out.append(Glyph(tuple(f.bbox), f.subs, f.i))
            continue
        boxes = sorted(((_sub_bbox(s), s) for s in f.subs), key=lambda t: t[0][0])
        cur_box, cur = boxes[0][0], [boxes[0][1]]
        for b, s in boxes[1:]:
            ov = min(cur_box[2], b[2]) - max(cur_box[0], b[0])
            if ov >= 0.3 * min(cur_box[2] - cur_box[0], b[2] - b[0]):
                cur.append(s)
                cur_box = bbox_union(cur_box, b)
            else:
                out.append(Glyph(cur_box, cur, f.i))
                cur_box, cur = b, [s]
        out.append(Glyph(cur_box, cur, f.i))
    return out


def _group(glyphs, max_h):
    """把同一行、挨得近的字形并成组（按水平方向）。"""
    uf = UF()
    grid = Grid(30.0)
    for i, g in enumerate(glyphs):
        grid.add(i, g.bbox)
        uf.find(i)
    for i, g in enumerate(glyphs):
        x0, y0, x1, y1 = g.bbox
        hi, wi = y1 - y0, x1 - x0
        if hi > max_h or wi > 2.5 * max_h:
            continue
        for j in grid.query((x1 - max_h * 0.4, y0 - 1, x1 + max_h, y1 + 1)):
            if j == i:
                continue
            a0, b0, a1, b1 = glyphs[j].bbox
            hj = b1 - b0
            if hj > max_h or a0 < x0:
                continue
            hm = max(hi, hj)
            gap = a0 - x1
            if not (-0.35 * hm <= gap <= 0.9 * hm):
                continue
            ov = min(y1, b1) - max(y0, b0)
            small = min(hi, hj)
            if ov >= 0.4 * small and (small >= 0.3 * hm or ov >= 0.8 * small):
                uf.union(i, j)
    groups = {}
    for i in range(len(glyphs)):
        groups.setdefault(uf.find(i), []).append(glyphs[i])
    return list(groups.values())


def _complex(g):
    """笔画很多的字形（汉字）。模板里没有汉字，它们单独成词，不影响旁边字母的字高基准。"""
    return len(g.subs) >= 5 or sum(len(sub) for sub in g.subs) >= 40


def _rot(g, mode):
    f = (lambda p: (-p[1], p[0])) if mode == 90 else (lambda p: (p[1], -p[0]))
    subs = [[(it[0],) + tuple(f(p) for p in it[1:]) for it in sub] for sub in g.subs]
    x0, y0, x1, y1 = g.bbox
    return Glyph(bbox_of([f((x0, y0)), f((x1, y1)), f((x0, y1)), f((x1, y0))]), subs, g.fid), g


class Reader:
    def __init__(self, cfg):
        t = cfg["text"]
        self.min_h, self.max_h = t["min_h"], t["max_h"]
        self.tpl = Templates(cfg.get("fonts", ()), cfg.get("fonts_exclude", ()))
        self.fonts_used = []

    # -- 位图
    def _bitmaps(self, jobs):
        """jobs: [归一化后的子路径列表] -> [位图]。相同的轮廓只画一次。"""
        keys, uniq = [], {}
        for subs in jobs:
            k = tuple(tuple(round(c * 2) for it in sub for p in it[1:] for c in p) for sub in subs)
            keys.append(k)
            uniq.setdefault(k, subs)
        order = list(uniq)
        bits = {}
        per = 36
        for p0 in range(0, len(order), per * per):
            chunk = order[p0:p0 + per * per]
            doc = pymupdf.open()
            page = doc.new_page(width=per * PITCH, height=((len(chunk) + per - 1) // per) * PITCH)
            sh = page.new_shape()
            for i, k in enumerate(chunk):
                ox, oy = (i % per) * PITCH, (i // per) * PITCH
                for sub in uniq[k]:
                    last = None
                    for it in sub:
                        pts = [pymupdf.Point(ox + min(max(p[0], -6), CELL + 6), oy + min(max(p[1], -6), CELL + 6))
                               for p in it[1:]]
                        if it[0] == "l":
                            sh.draw_line(pts[0], pts[1])
                        else:
                            sh.draw_bezier(pts[0], pts[1], pts[2], pts[3])
                        last = pts[-1]
                sh.finish(fill=(0, 0, 0), color=None, even_odd=True)
            sh.commit()
            pix = page.get_pixmap(colorspace=pymupdf.csGRAY, alpha=False)
            for i, k in enumerate(chunk):
                bits[k] = _cell_bits(pix.samples, pix.stride, (i % per) * PITCH, (i // per) * PITCH)
            doc.close()
        return [bits[k] for k in keys]

    def _prepare(self, group):
        """一组字形 -> (排好序的字形, 顶, 底)；不像文字就返回 None。"""
        gs = sorted(group, key=lambda g: g.bbox[0])
        hs = [g.bbox[3] - g.bbox[1] for g in gs]
        mh = max(hs)
        if mh < self.min_h or mh > self.max_h:
            return None
        tall = [g for g, h in zip(gs, hs) if h >= 0.8 * mh]
        top = statistics.median(g.bbox[1] for g in tall)
        bot = statistics.median(g.bbox[3] for g in tall)
        if bot - top < self.min_h:
            return None
        return gs, top, bot

    def _norm(self, g, top, H):
        s = LINE / H
        x0 = g.bbox[0]
        return [[(it[0],) + tuple(((p[0] - x0) * s + LEFT, (p[1] - top) * s + TOP) for p in it[1:]) for it in sub]
                for sub in g.subs]

    def _special(self, g, top, bot):
        H = bot - top
        w, h = g.bbox[2] - g.bbox[0], g.bbox[3] - g.bbox[1]
        cy = (g.bbox[1] + g.bbox[3]) / 2
        if h <= 0.24 * H:
            if w >= 1.5 * h and top + 0.28 * H <= cy <= top + 0.78 * H:
                return [("-", 0.93)]
            if w <= 1.7 * h and g.bbox[3] >= bot - 0.14 * H:
                return [(".", 0.9)]
        return None

    def read(self, glyphs):
        """字形列表 -> 文本行列表。"""
        groups = _group(glyphs, self.max_h)
        multi = [g for g in groups if len(g) > 1]
        single = [g[0] for g in groups if len(g) == 1]
        # 剩下的单个字形再按竖排试一次（转 90 度后重新分组）
        vertical = []
        if len(single) > 1:
            rot = [_rot(g, 90) for g in single]
            back = {id(r): o for r, o in rot}
            used = set()
            for grp in _group([r for r, _ in rot], self.max_h):
                if len(grp) > 1:
                    orig = [back[id(r)] for r in grp]
                    vertical.append(orig)
                    used.update(id(o) for o in orig)
            single = [g for g in single if id(g) not in used]
        cand = [(grp, 0) for grp in multi] + [([g], 0) for g in single]
        for grp in vertical:
            cand.append(([_rot(g, 90)[0] for g in grp], 90))
            cand.append(([_rot(g, 270)[0] for g in grp], 270))

        # 每个词按两种基准各读一遍：整行的字高，和这个词自己的字高（一行里混着汉字和字母时两者不同）
        prepared, jobs = [], []
        for grp, rot in cand:
            pr = self._prepare(grp)
            if pr is None:
                continue
            gs, top, bot = pr
            H = bot - top
            words, cur = [], [gs[0]]
            for g0, g1 in zip(gs, gs[1:]):
                if g1.bbox[0] - g0.bbox[2] > 0.33 * H or _complex(g0) != _complex(g1):
                    words.append(cur)
                    cur = []
                cur.append(g1)
            words.append(cur)
            gaps = [w2[0].bbox[0] - w1[-1].bbox[2] > 0.33 * H for w1, w2 in zip(words, words[1:])] + [False]
            wvars = []
            for wd in words:
                variants = [(top, bot)]
                hs = [g.bbox[3] - g.bbox[1] for g in wd]
                tall = [g for g, h in zip(wd, hs) if h >= 0.8 * max(hs)]
                wt = statistics.median(g.bbox[1] for g in tall)
                wb = statistics.median(g.bbox[3] for g in tall)
                if wb - wt >= self.min_h and abs(wt - top) + abs(wb - bot) > 0.08 * H:
                    variants.append((wt, wb))
                vv = []
                for (t, b) in variants:
                    idx = []
                    for g in wd:
                        if self._special(g, t, b) is None:
                            idx.append(len(jobs))
                            jobs.append(self._norm(g, t, b - t))
                        else:
                            idx.append(-1)
                    vv.append((t, b, idx))
                wvars.append((wd, vv))
            prepared.append((wvars, rot, H, gaps))
        bitmaps = self._bitmaps(jobs) if jobs else []

        # 第一轮：全部字体一起比，统计哪几种字体最像；第二轮只用前几名
        if self.tpl.active is None and bitmaps:
            votes = {}
            for bm in set(bitmaps):
                alts = self.tpl.classify(bm)
                if alts and alts[0][1] >= 0.7:
                    votes[alts[0][2]] = votes.get(alts[0][2], 0) + alts[0][1]
            self.fonts_used = self.tpl.narrow(votes)

        lines = []
        for wvars, rot, H, gaps in prepared:
            chars = []
            for wi, (wd, vv) in enumerate(wvars):
                best = None
                for (t, b, idx) in vv:
                    cs = []
                    for k, g in enumerate(wd):
                        sp = self._special(g, t, b)
                        alts = sp if sp else [(c, sc) for c, sc, _ in self.tpl.classify(bitmaps[idx[k]])[:5]]
                        cs.append({"g": g, "alts": alts, "space": False, "bits": None if sp else bitmaps[idx[k]]})
                    score = sum(c["alts"][0][1] if c["alts"] else 0.0 for c in cs) / len(cs)
                    if best is None or score > best[0] + 0.02:
                        best = (score, cs)
                best[1][-1]["space"] = gaps[wi]
                best[1][-1]["brk"] = wi < len(wvars) - 1
                chars += best[1]
            lines.append((chars, rot, H))

        # 竖排的两个方向只留得分高的那个
        out, pend = [], {}
        for chars, rot, H in lines:
            ln = self._finish(chars, rot)
            ln.h = H
            if rot == 0:
                out.append(ln)
            else:
                key = tuple(round(v, 1) for v in ln.bbox)
                if key not in pend or ln.conf > pend[key].conf:
                    pend[key] = ln
        return out + list(pend.values())

    def _finish(self, chars, rot):
        def unrot(b):
            if rot == 0:
                return b
            f = (lambda p: (p[1], -p[0])) if rot == 90 else (lambda p: (-p[1], p[0]))
            return bbox_of([f((b[0], b[1])), f((b[2], b[3]))])

        text, scores, cl, words, w0 = "", [], [], [], 0
        for k, c in enumerate(chars):
            best = c["alts"][0] if c["alts"] and c["alts"][0][1] >= 0.5 else ("?", c["alts"][0][1] if c["alts"] else 0.0)
            text += best[0]
            scores.append(best[1])
            cl.append({"bbox": unrot(c["g"].bbox), "alts": c["alts"], "space": c["space"],
                       "fid": c["g"].fid, "bits": c["bits"], "ch": best[0]})
            if c["space"] or c.get("brk") or k == len(chars) - 1:
                wb = cl[w0][("bbox")]
                for q in cl[w0 + 1:k + 1]:
                    wb = bbox_union(wb, q["bbox"])
                words.append({"i0": w0, "i1": k + 1, "bbox": wb})
                w0 = k + 1
                if c["space"]:
                    text += " "
        bb = cl[0]["bbox"]
        for q in cl[1:]:
            bb = bbox_union(bb, q["bbox"])
        raw = text.replace(" ", "")
        pos = 0
        for w in words:
            w["text"] = raw[w["i0"]:w["i1"]]
        return Line(bb, text.strip(), sum(scores) / len(scores), rot, cl, words)


def lines_from_words(words):
    """文字可选中时，直接用 PDF 里的词。"""
    rows = {}
    for w in words:
        rows.setdefault((w[5], w[6]) if len(w) > 6 else (id(w), 0), []).append(w)
    out = []
    for ws in rows.values():
        ws.sort(key=lambda w: w[0])
        bb = (min(w[0] for w in ws), min(w[1] for w in ws), max(w[2] for w in ws), max(w[3] for w in ws))
        ln = Line(bb, " ".join(w[4] for w in ws), 1.0, 0, [], [], "pdf", 0.72 * (bb[3] - bb[1]))
        ln.words = [{"text": w[4], "bbox": (w[0], w[1], w[2], w[3]), "i0": 0, "i1": 0} for w in ws]
        out.append(ln)
    return out

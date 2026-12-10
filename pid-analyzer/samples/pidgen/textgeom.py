"""pidgen.textgeom — 把文字变成几何图形（鼠标选不中的那种）。

半角文字用单线笔画字体（和 CAD 的 SHX 字体同一类），其余用字形轮廓填充。
返回的坐标是局部坐标：x 向右，y 向下，原点在基线左端。
"""
from __future__ import annotations

import io

import pymupdf
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from HersheyFonts import HersheyFonts

_hf = None
_tt = None
_cache: dict = {}


class _Pen(BasePen):
    def __init__(self, gs):
        super().__init__(gs)
        self.items = []

    def _moveTo(self, p):
        self.items.append(("m", p))

    def _lineTo(self, p):
        self.items.append(("l", p))

    def _curveToOne(self, a, b, c):
        self.items.append(("c", a, b, c))

    def _closePath(self):
        pass


def _hershey():
    global _hf
    if _hf is None:
        _hf = HersheyFonts()
        _hf.load_default_font("rowmans")
    return _hf


_LIB = "/usr/share/fonts/truetype/liberation/"
_NOTO = "/usr/share/fonts/opentype/noto/"
FONT_SETS = {
    # 名称: 依次尝试的字体（文件路径，或 "builtin:japan" 表示 PyMuPDF 自带的日文字体）
    "sans": [_LIB + "LiberationSans-Regular.ttf", _NOTO + "NotoSansCJK-Regular.ttc", "builtin:japan"],
    "mono": [_LIB + "LiberationMono-Regular.ttf", _NOTO + "NotoSansCJK-Regular.ttc", "builtin:japan"],
    "serif": [_LIB + "LiberationSerif-Regular.ttf", _NOTO + "NotoSerifCJK-Regular.ttc", _NOTO + "NotoSerifCJK-Bold.ttc",
              "builtin:japan"],
    "builtin": ["builtin:japan"],
}
_loaded: dict = {}


def _load(spec):
    if spec not in _loaded:
        try:
            if spec.startswith("builtin:"):
                font = TTFont(io.BytesIO(pymupdf.Font(spec[8:]).buffer), fontNumber=0)
            else:
                font = TTFont(spec, fontNumber=0)
            _loaded[spec] = (font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm, font["hmtx"], {})
        except Exception:
            _loaded[spec] = None
    return _loaded[spec]


def _ttfont():
    return _load("builtin:japan")


def _stroke_text(s, size):
    hf = _hershey()
    cap = size * 0.70
    f = cap / 0.75
    hf.normalize_rendering(f)
    base = 0.25 * f
    paths, width = [], 0.0
    for st in hf.strokes_for_text(s):
        pts = [(x, -(y - base)) for x, y in st]
        if len(pts) >= 2:
            paths.append(("stroke", [("m", pts[0])] + [("l", p) for p in pts[1:]]))
            width = max(width, max(p[0] for p in pts))
    # 末尾是空格或窄字符时宽度按字数兜底
    width = max(width, 0.0)
    return width, paths


def _outline_text(s, size, fontset="builtin"):
    fonts = [f for f in (_load(sp) for sp in FONT_SETS[fontset]) if f]
    x, paths = 0.0, []
    for ch in s:
        hit = next((f for f in fonts if ord(ch) in f[1]), None)
        if hit is None:
            x += size * 0.5
            continue
        gs, cmap, upm, hmtx, cache = hit
        gname = cmap[ord(ch)]
        k = size / upm
        if gname not in cache:
            pen = _Pen(gs)
            gs[gname].draw(pen)
            cache[gname] = pen.items
        items = [(it[0],) + tuple((x + p[0] * k, -p[1] * k) for p in it[1:]) for it in cache[gname]]
        if items:
            paths.append(("fill", items))
        x += hmtx[gname][0] * k
    return x, paths


def text_paths(s: str, size: float, mode: str = "geom"):
    """返回 (宽度, [(类型, 路径项)])，类型是 stroke（描线）或 fill（填充）。

    mode: geom = 半角用单线笔画字体、其余用轮廓; outline / outline-serif = 全部用印刷字体的轮廓。
    """
    if mode == "outline":
        return _outline_text(s, size, "sans")
    if mode == "outline-serif":
        return _outline_text(s, size, "serif")
    if mode == "outline-mono":
        return _outline_text(s, size, "mono")
    if all(32 <= ord(ch) < 127 for ch in s):
        return _stroke_text(s, size)
    return _outline_text(s, size)

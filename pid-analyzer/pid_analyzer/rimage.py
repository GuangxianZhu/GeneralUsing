"""图片方式识别：PDF 页面先渲染成图片，再认线、符号、字，输出和矢量方式同样格式的结果。"""
from __future__ import annotations

import math
import re
from types import SimpleNamespace

import cv2
import numpy as np
import pymupdf

from . import raster as R
from . import rtext as T
from .recognize import pair_offpage
from .regions import build_regions, join_split, name_regions

# 位号里容易看错的字：开头两位一定是字母
TO_LETTER = {"1": "I", "0": "O", "5": "S", "8": "B", "2": "Z", "6": "G", "l": "I", "|": "I"}


def page_zoom(page, want=None):
    """渲染倍率。整页是一张图片的（扫描件、TIF 转的）按图片原始分辨率；其它按指定值。"""
    if want:
        return float(want)
    best = 0.0
    for info in page.get_image_info():
        b = info["bbox"]
        if (b[2] - b[0]) * (b[3] - b[1]) >= 0.6 * page.rect.width * page.rect.height:
            best = max(best, info["width"] / max(b[2] - b[0], 1))
    return min(max(best, 1.0), 12.0) if best else 4.0


def page_gray(page, zoom):
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY, alpha=False, annots=False)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()


TO_DIGIT = {"O": "0", "Q": "0", "D": "0", "o": "0", "I": "1", "l": "1", "|": "1", "Z": "2", "S": "5", "G": "6", "B": "8"}


def fix_tag(text, cfg):
    """把读出来的词修成位号。读出来的本身就是位号的不动；不是的，按“前面字母、后面数字”试几种改法，
    改完是个位号就采用（0/O/Q、1/I/l、5/S 这类字形很像，小字上常常互相认错）。"""
    t = text
    if is_tag(t, cfg):
        return t
    let = lambda x: "".join(TO_LETTER.get(ch, ch) for ch in x).upper()
    dig = lambda x: "".join(TO_DIGIT.get(ch, ch) for ch in x)
    cands = []
    k = next((i for i, ch in enumerate(t) if ch.isdigit()), None)
    if k:                                                      # 第一个数字之前算字母，之后算数字
        cands.append(let(t[:k]) + dig(t[k:]))
    if "-" in t[1:]:                                           # 有横杠：横杠前字母、后数字
        a, b = t.split("-", 1)
        cands.append(let(a) + "-" + dig(b))
        cands.append(let(a) + "-" + dig(b[:-1]) + b[-1:])     # 末尾带一个字母后缀的
    cands.append(let(t[:2]) + t[2:])                           # 只是开头两个字母认成了数字
    m = re.match(r"^([A-Za-z|]{1,4})(-?)(.+)$", t)
    if m:
        cands.append(let(m.group(1)) + m.group(2) + dig(m.group(3)))
    for c in cands:
        if is_tag(c, cfg):
            return c
    return let(t[:2]) + t[2:]


SUFFIX_RARE = set("OQIZS")                                      # 编号后缀很少用这几个字母：多半是 0 1 2 5 认错了


def decode_tag(chars, cfg, ndig=None):
    """按位号的格式读一串字：前面 1～4 位只能是字母，中间可以有一个横杠，后面 1～4 位只能是数字，末尾可以带一个字母。
    每一位在“当字母”“当数字”两种读法里取该取的那种，挑总代价最小的格式。哪一位换读法差得太远，就不是位号，返回 None。
    chars: [(字, 外框, 相似度, {"A": (字, 相似度), "0": (字, 相似度)})]。ndig: 这张图上位号一般是几位数字。"""
    n = len(chars)
    if n < 2 or n > 10 or any(len(c) < 4 for c in chars):
        return None
    prefixes = {p for ps in cfg["classes"].values() for p in ps} | set(cfg["sources"]) | set(cfg["sinks"])
    best = None

    def options(c, kind):
        """这一位按 kind 能读成哪些字：{字: 代价}。"""
        ch, _, sc, alt = c
        own = (kind == "A" and ch.isalpha() and ch.isupper()) or (kind == "0" and ch.isdigit())
        out = {c2: max(sc - s2, 0.0) + (0.02 if own else 0.0) for c2, s2 in alt.get(kind, ()) if s2 >= 0.7 and sc - s2 <= 0.13}
        if own:
            out[ch] = 0.0
        return out

    dash = [i for i in range(1, n - 1) if chars[i][0] == "-"]
    if len(dash) > 1:
        return None
    if not any(c[0].isdigit() for c in chars) and not (dash and all(options(c, "0") for c in chars[dash[0] + 1:])):
        return None                                            # 一个数字也没读出来，也不是“横杠后面全都能当数字”：是普通的词
    body = [c for i, c in enumerate(chars) if i not in dash]
    m = len(body)
    for nl in ([dash[0]] if dash else range(1, min(4, m - 1) + 1)):
        for suf in (0, 1):
            nd = m - nl - suf
            if not (1 <= nl <= 4 and 1 <= nd <= 4):
                continue
            opts = [options(c, k) for c, k in zip(body, "A" * nl + "0" * nd + "A" * suf)]
            if not all(opts):
                continue
            got = [min(o.items(), key=lambda t: t[1]) for o in opts]
            t = "".join(g[0] for g in got)
            pen = sum(g[1] for g in got)
            if suf:
                pen += 0.3 if t[-1] in SUFFIX_RARE else 0.12 if t[-1] == "D" else 0.03
            if t[:nl] not in prefixes:                         # 换成长得像的字母就是图上常见的前缀：用那个
                head, extra = sum(g[1] for g in got[:nl]), 0.05
                for p in prefixes:
                    if len(p) == nl and all(ch in o for ch, o in zip(p, opts)):
                        c_ = sum(o[ch] for ch, o in zip(p, opts))
                        if c_ < head + extra:
                            t, extra = p + t[nl:], c_ - head
                pen += extra
            if t[:nl] not in prefixes:
                if any(c[0] in "BGT" for c in body[nl:nl + nd]):    # 没见过的前缀，后面的字母还得硬当数字：是普通的词
                    continue
                if nl > 1 and t[nl - 1] in "OQI":              # 前缀末尾的 O、I 多半是编号开头的 0、1
                    pen += 0.1
            if ndig and nd != ndig:
                pen += 0.12
            text = t[:nl] + ("-" if dash else "") + t[nl:]
            if is_tag(text, cfg) and (best is None or pen < best[0]):
                best = (pen, text)
    return best[1] if best else None


def read_tag(w, cfg, ndig=None):
    """一个词 → 位号的写法。先按格式读，读不成再用老办法替换容易混的字。"""
    chars = list(w.get("chars") or ())
    junk = lambda c: c[0] in "-.'`" or (c[0] == "?" and c[2] < 0.6)    # 词两头沾上的小短线、没认出来的碎片不算
    while chars and junk(chars[0]):
        chars.pop(0)
    while chars and junk(chars[-1]):
        chars.pop()
    t = "".join(c[0] for c in chars) if chars else w["text"].strip("-.?'`")
    if t and all(ch in "Il1|-/.,:;'`()" for ch in t):           # 全是竖线、短线：是断开的管线碎片，不是字
        return ""
    if t.isdigit() or not (any(ch.isdigit() for ch in t) or "-" in t):      # 一个数字也没读出来（PI、No），或者全是数字：不往位号上凑
        return t
    got = decode_tag(chars, cfg, ndig)
    if got:
        return got
    alt = fix_tag(t, cfg)                                      # 格式特殊的位号（配置里自己写的正则）：前缀认识才改
    return alt if cls_of(alt, cfg) and is_tag(alt, cfg) else t


def usual_digits(words, cfg):
    """这张图上位号一般是几位数字；看不出来返回 None。"""
    cnt = {}
    for w in words:
        m = re.match(r"^([A-Z]{1,4})-?([0-9]{1,4})$", read_tag(w, cfg))
        if m and any(m.group(1) in ps for ps in cfg["classes"].values()):
            cnt[len(m.group(2))] = cnt.get(len(m.group(2)), 0) + 1
    if not cnt:
        return None
    k = max(cnt, key=cnt.get)
    return k if cnt[k] >= 5 and cnt[k] >= 0.7 * sum(cnt.values()) else None


def _split_colon(w, ink, o, u):
    """「C: N2」空格很窄时会读成一个词：开头一两个字后面有冒号的，在冒号处拆开。"""
    chars = w.get("chars") or []
    for k in (1, 2):
        if len(chars) > k:
            a, b = chars[k - 1][1], chars[k][1]
            room = b[0] - a[2] if o == "h" else a[1] - b[3]
            if room >= 0.2 * u and chars[k][0] != "-" and colon_after(ink, {"bbox": a}, o, u, room):
                return [_sub_word(w, chars[:k]), _sub_word(w, chars[k:])]
    return [w]


def _sub_word(w, part):
    bb = [min(c[1][0] for c in part), min(c[1][1] for c in part), max(c[1][2] for c in part), max(c[1][3] for c in part)]
    return {"text": "".join(c[0] for c in part), "bbox": bb, "conf": w["conf"], "chars": part}


def colon_after(ink, w, o, u, room=None):
    """词的末尾紧跟着一个冒号吗：两个小点，一上一下，间隔不到一个字高。room: 到下一个字还有多少像素。"""
    x0, y0, x1, y1 = (int(v) for v in w["bbox"])
    k = int(round(min(0.75 * u, room - 2 if room else 1e9)))
    if k < 2 or (y1 - y0 if o == "h" else x1 - x0) < 0.6 * u:  # 前面得是一个正常高度的字，横杠后面不会跟冒号
        return False
    if o == "h":
        sub = ink[max(y0 - 1, 0):y1 + 2, x1 + 2:x1 + 2 + k]
    else:                                                      # 竖排从下往上读，“后面”在上方
        sub = np.rot90(ink[max(y0 - 1 - k, 0):max(y0 - 1, 0), max(x0 - 1, 0):x1 + 2], -1)
    if sub.size == 0:
        return False
    n, _, st, ctr = cv2.connectedComponentsWithStats(np.ascontiguousarray(sub), connectivity=8)
    dots = [(ctr[i][0], ctr[i][1]) for i in range(1, n) if max(st[i][2], st[i][3]) <= 0.3 * u and min(st[i][2], st[i][3]) >= 1 and st[i][4] >= 1]
    dots.sort()
    return (len(dots) >= 2 and abs(dots[0][0] - dots[1][0]) <= 0.12 * u + 1 and 0.25 * u <= abs(dots[0][1] - dots[1][1]) <= 0.9 * u)


def _pointed(ink, bbox, port):
    """一头尖的框（接续符号 ▷）：管接在尖的一头 = 从这里来，接在平的一头 = 到那里去。看不出尖头返回 None。"""
    x0, y0, x1, y1 = (int(v) for v in bbox)
    sub = ink[y0:y1 + 1, x0:x1 + 1]
    if min(sub.shape) < 8:
        return None
    k = max(3, int(0.03 * max(sub.shape)))
    cov = {"w": sub[:, :k].any(axis=1).mean(), "e": sub[:, -k:].any(axis=1).mean(), "n": sub[:k].any(axis=0).mean(), "s": sub[-k:].any(axis=0).mean()}
    side = min((("w", abs(port[0] - x0)), ("e", abs(port[0] - x1)), ("n", abs(port[1] - y0)), ("s", abs(port[1] - y1))), key=lambda t: t[1])[0]
    back = {"w": "e", "e": "w", "n": "s", "s": "n"}[side]
    if cov[side] <= 0.5 and cov[back] >= 0.85:
        return "source"
    if cov[back] <= 0.5 and cov[side] >= 0.85:
        return "sink"
    return None


def _diamond(lab, gid, bbox):
    """菱形的外框（流股号常画在菱形里，串在管上）：外形占外接方框的一半左右，而且差不多一样高一样宽。"""
    x0, y0, x1, y1 = (int(v) for v in bbox)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    if gid is None or abs(w - h) > 0.15 * max(w, h):
        return False
    pts = cv2.findNonZero((lab[y0:y1 + 1, x0:x1 + 1] == gid).astype(np.uint8))
    return pts is not None and 0.4 <= cv2.contourArea(cv2.convexHull(pts)) / float(w * h) <= 0.62


def _digit_inside(ink, bbox, font, u):
    """框正中间单独写着的一个数字；不是数字返回空串。"""
    x0, y0, x1, y1 = (int(v) for v in bbox)
    qx, qy = (x1 - x0) // 5, (y1 - y0) // 5
    sub = ink[y0 + qy:y1 - qy + 1, x0 + qx:x1 - qx + 1]
    if min(sub.shape) < 4:
        return ""
    n, lab, st, _ = cv2.connectedComponentsWithStats(np.ascontiguousarray(sub), connectivity=8)
    big = [i for i in range(1, n) if st[i][3] >= 0.7 * u and st[i][0] > 0 and st[i][1] > 0
           and st[i][0] + st[i][2] < sub.shape[1] and st[i][1] + st[i][3] < sub.shape[0]]
    if len(big) != 1:
        return ""
    x, y, w, h, a = (int(v) for v in st[big[0]])
    b = R.Blob(0, (x, y, x + w - 1, y + h - 1), a)
    b.mask = lab[y:y + h, x:x + w] == big[0]
    _, _, alt = font.read_alts(T.string_glyphs("h", [b])[0][1])
    best = (alt.get("0") or [("", 0.0)])[0]
    return best[0] if best[1] >= 0.75 else ""


def is_tag(text, cfg):
    return any(re.match(p, text) for p in cfg["tag_patterns"])


def cls_of(tag, cfg):
    best = None
    for cls, prefixes in cfg["classes"].items():
        for p in prefixes:
            if tag.startswith(p) and (best is None or len(p) > best[0]):
                best = (len(p), cls)
    return best[1] if best else None


def _split_glued(w, cfg):
    """两个位号首尾排在一条线上、中间空隙小，会被读成一个词：能拆成两个都像位号的就拆开。"""
    t, chars = w["text"], w.get("chars")
    if is_tag(fix_tag(t, cfg), cfg) or len(t) < 8 or not chars or len(chars) != len(t):
        return [w]
    best = None
    for i in range(4, len(t) - 3):
        a, b = t[:i], t[i:]
        if not (b[0].isalpha() and b[1].isalpha()):
            continue
        if is_tag(fix_tag(a, cfg), cfg) and is_tag(fix_tag(b, cfg), cfg):
            score = (a[-1].isdigit() + b[-1].isdigit(), -abs(len(a) - len(b)))
            if best is None or score > best[0]:
                best = (score, i)
    if best is None:
        return [w]
    out = []
    for part in (chars[:best[1]], chars[best[1]:]):
        out.append(_sub_word(w, part))
    return out


def _split_by_boxes(w, box_at):
    """一串字横跨几个紧挨着的符号（一排带字的圆圈）：按每个字落在哪个符号里拆开。"""
    chars = w.get("chars")
    if not chars or len(chars) < 2:
        return [w]
    own = [box_at((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for (_, b, *_) in chars]
    if len({o for o in own if o is not None}) < 2:
        return [w]
    parts, cur, cur_o = [], [], None
    for c, o in zip(chars, own):
        if cur and o is not None and cur_o is not None and o != cur_o:
            parts.append(cur)
            cur, cur_o = [], None
        cur.append(c)
        if o is not None:
            cur_o = o
    parts.append(cur)
    out = []
    for part in parts:
        out.append(_sub_word(w, part))
    return out


def _arrow_role(lab, ink, gid, bbox, labs, u):
    """带字的圆圈旁边连着一个三角箭头：箭头尖朝外 = 从这里流出来（来源），尖朝着圆圈 = 流进去（去向）。"""
    x0, y0, x1, y1 = (int(v) for v in bbox)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    if gid is None or not labs or max(w, h) < 1.3 * min(w, h):
        return None
    m = (lab[y0:y1 + 1, x0:x1 + 1] == gid) & (ink[y0:y1 + 1, x0:x1 + 1] > 0)
    lx = np.mean([(b[0] + b[2]) / 2 for b in labs]) - x0
    ly = np.mean([(b[1] + b[3]) / 2 for b in labs]) - y0
    vertical = h > w
    prof = m.sum(axis=1) if vertical else m.sum(axis=0)        # 沿长轴每一行（列）有多少墨迹
    n = len(prof)
    side = min(w, h)                                           # 圆圈大约占这么长
    pos = ly if vertical else lx
    if pos > n / 2:                                            # 圆圈在后半段，箭头在前半段
        tri = prof[:max(n - side, 3)]
        tri = tri[::-1]                                        # 统一成“从圆圈往外”的顺序
    else:
        tri = prof[min(side, n - 3):]
    tri = tri[tri > 0]
    if len(tri) < 0.6 * u:
        return None
    k = max(len(tri) // 3, 1)
    near, far = float(tri[:k].mean()), float(tri[-k:].mean())
    if near >= 1.6 * far:
        return "source"                                        # 靠圆圈的一头宽、远的一头尖：箭头指向外
    if far >= 1.6 * near:
        return "sink"
    return None


def _is_scan(page):
    return any((i_["bbox"][2] - i_["bbox"][0]) * (i_["bbox"][3] - i_["bbox"][1]) >= 0.6 * page.rect.width * page.rect.height
               for i_ in page.get_image_info())


def _merge_actuators(nodes, edges, early=False):
    """阀头上的执行机构、手柄：一个没字没位号、只连着旁边那个设备的小符号，或者设备上伸出去的一小截悬空线——并进那个设备。
    early: 位号还没分配的时候先并一次（位号写在执行机构那一侧时，免得被执行机构抢走）；这时只并连杆很短、设备自己另有两个以上接口的。"""
    byid = {d["id"]: d for d in nodes}
    inc = {}
    for e in edges:
        inc.setdefault(e["a"], []).append(e)
        inc.setdefault(e["b"], []).append(e)
    gone_n, gone_e = set(), set()
    for d in nodes:
        if d["id"] in gone_n or len(inc.get(d["id"], [])) != 1:
            continue
        if d["type"] == "device" and (d.get("tag") or d.get("labels")):
            continue
        if d["type"] not in ("device", "open"):
            continue
        e = inc[d["id"]][0]
        o = byid.get(e["b"] if e["a"] == d["id"] else e["a"])
        if o is None or o is d or o["type"] != "device" or o["id"] in gone_n:
            continue
        ob = o["bbox"]
        osize = max(ob[2] - ob[0], ob[3] - ob[1])
        plen = sum(abs(q[0] - p_[0]) + abs(q[1] - p_[1]) for p_, q in zip(e["points"], e["points"][1:]))
        db = d["bbox"]
        if early and (d["type"] != "device" or o["ports"] < 3 or plen > 0.6 * osize or d.get("_round")):
            continue
        if plen > 0.9 * osize or max(db[2] - db[0], db[3] - db[1]) > 1.2 * osize:
            continue
        gone_n.add(d["id"])
        gone_e.add(e["id"])
        o["ports"] = max(o["ports"] - 1, 0)
        if d["type"] == "device":
            o["bbox"] = [min(ob[0], db[0]), min(ob[1], db[1]), max(ob[2], db[2]), max(ob[3], db[3])]
            if "_px" in o:
                p1, p2 = o["_px"], d["_px"]
                o["_px"] = [min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[2], p2[2]), max(p1[3], p2[3])]
    if gone_n:
        nodes[:] = [d for d in nodes if d["id"] not in gone_n]
        edges[:] = [e for e in edges if e["id"] not in gone_e]


def _path_len(e):
    return sum(math.dist(a, b) for a, b in zip(e["points"], e["points"][1:]))


def _drop_specks(nodes, edges, u):
    """几个符号、短线连成一小团，整团还没有几个字大，又没有位号、没有字：是大号汉字的笔画，不是管网。"""
    near, longest = {}, {}
    for e in edges:
        near.setdefault(e["a"], []).append(e["b"])
        near.setdefault(e["b"], []).append(e["a"])
        for k in (e["a"], e["b"]):
            longest[k] = max(longest.get(k, 0.0), _path_len(e))
    byid = {d["id"]: d for d in nodes}
    seen, gone = set(), set()
    for d in nodes:
        if d["id"] in seen:
            continue
        seen.add(d["id"])
        comp, stack = [], [d["id"]]
        while stack:
            n = stack.pop()
            comp.append(byid[n])
            for m in near.get(n, ()):
                if m not in seen:
                    seen.add(m)
                    stack.append(m)
        if any(c.get("tag") or c.get("labels") or c["type"] in ("terminal", "label") for c in comp):
            continue
        w = max(c["bbox"][2] for c in comp) - min(c["bbox"][0] for c in comp)
        h = max(c["bbox"][3] for c in comp) - min(c["bbox"][1] for c in comp)
        # 大标题的字更大：八个字高以内，里面全是短线、还有两处以上断头的，也是笔画
        strokes = sum(c["type"] == "open" for c in comp) >= 2 and max(longest.get(c["id"], 0.0) for c in comp) <= 4 * u
        if max(w, h) <= (8 if strokes else 4) * u:
            gone |= {c["id"] for c in comp}
    nodes[:] = [d for d in nodes if d["id"] not in gone]
    edges[:] = [e for e in edges if e["a"] not in gone and e["b"] not in gone]


def _absorb(nodes, edges, host, inner, drop):
    """inner 这些交点、断头并进 host：drop 里的线去掉，其余接在 inner 上的线改接到 host。"""
    edges[:] = [e for e in edges if e["id"] not in drop]
    for e in edges:
        for k in ("a", "b"):
            if e[k] in inner:
                e[k] = host["id"]
    nodes[:] = [d for d in nodes if d["id"] not in inner]
    host["ports"] = sum((e["a"] == host["id"]) + (e["b"] == host["id"]) for e in edges)


def _merge_bases(nodes, edges, u):
    """泵的底座：从符号上出来、紧贴着符号就断掉的几段短线，是符号自己的一部分。"""
    byid = {d["id"]: d for d in nodes}
    at = {}
    for e in edges:
        at.setdefault(e["a"], []).append(e)
        at.setdefault(e["b"], []).append(e)
    seen, todo = set(), []
    for d in nodes:
        if d["type"] != "open" or d["id"] in seen:
            continue
        comp, stack, links, hosts = {d["id"]}, [d["id"]], {}, set()
        while stack:
            for e in at.get(stack.pop(), ()):
                links[e["id"]] = e
                for m in (e["a"], e["b"]):
                    if byid[m]["type"] not in ("open", "junction"):
                        hosts.add(m)
                    elif m not in comp:
                        comp.add(m)
                        stack.append(m)
        seen |= comp
        if len(hosts) != 1:
            continue
        host = byid[next(iter(hosts))]
        x0, y0, x1, y1 = host["bbox"]
        if host["type"] == "device" and all(x0 - 0.8 * u <= x <= x1 + 0.8 * u and y0 - 0.8 * u <= y <= y1 + 0.8 * u
                                            for e in links.values() for x, y in e["points"]):
            todo.append((host, comp, set(links)))
    for host, comp, links in todo:
        _absorb(nodes, edges, host, comp, links)


def _merge_weirs(nodes, edges, u):
    """槽外面的溢流槽：从槽的侧壁横着出来、拐弯朝上、和侧壁平行、顶上敞口。这道壁上接的管都算接在槽上。"""
    byid = {d["id"]: d for d in nodes}
    at = {}
    for e in edges:
        at.setdefault(e["a"], []).append(e)
        at.setdefault(e["b"], []).append(e)

    def walk(node, pts, links, inner):
        """沿“竖直往下、再水平”的路走到槽为止。"""
        for e in at.get(node, ()):
            if e["id"] in links:
                continue
            fwd = e["a"] == node
            m, new = (e["b"] if fwd else e["a"]), (e["points"] if fwd else e["points"][::-1])
            path = pts + [p for p in new if not pts or math.dist(p, pts[-1]) > 0.3 * u]
            if not shape(path):
                continue
            if byid[m]["type"] == "equipment":
                return byid[m], path, links | {e["id"]}, inner
            if byid[m]["type"] == "junction" and len(links) < 6:
                got = walk(m, path, links | {e["id"]}, inner | {m})
                if got:
                    return got
        return None

    def shape(path):
        turned = False
        for (ax, ay), (bx, by) in zip(path, path[1:]):
            if abs(ax - bx) <= 0.3 * u and by > ay and not turned:
                continue
            if abs(ay - by) > 0.3 * u:
                return False
            turned = True
        return True

    for d in [d for d in nodes if d["type"] == "open"]:
        if d["id"] not in byid or len(at.get(d["id"], ())) != 1:
            continue
        got = walk(d["id"], [], frozenset(), frozenset({d["id"]}))
        if not got:
            continue
        host, path, links, inner = got
        x0, y0, x1, y1 = host["bbox"]
        out, tall = abs(path[-1][0] - path[0][0]), path[-1][1] - path[0][1]
        side = path[0][0] < x0 or path[0][0] > x1
        if side and tall >= max(6 * u, 1.5 * out) and out <= 0.5 * (x1 - x0) and path[0][1] >= y0 - 0.5 * u and path[-1][1] <= y1 + 0.5 * u:
            _absorb(nodes, edges, host, inner, links)
            host["bbox"] = [min(x0, path[0][0]), y0, max(x1, path[0][0]), y1]
            byid = {k["id"]: k for k in nodes}
            at.clear()
            for e in edges:
                at.setdefault(e["a"], []).append(e)
                at.setdefault(e["b"], []).append(e)


TEXT_PX = 16.0                                                 # 画成图片时把图上的字调到这么高（像素）：规则是在这个大小附近调出来的


def recognize_page_image(page, index, cfg, font, zoom=None):
    want = zoom or cfg.get("zoom")
    z = page_zoom(page, want)
    if not want and _is_scan(page):
        # 整页图片（TIF、扫描件）不放大，只在分辨率太高时缩小：字超过 44 像素高就缩到 32（缩小总会损失一点，能不缩就不缩）。
        # 图很大时先在缩小的图上量字高，省内存；字特别大（原尺寸下超出量程）时缩小了才量得出来
        npx = page.rect.width * page.rect.height * z * z
        k = 1 if npx <= 60e6 else 2 if npx <= 240e6 else 3
        u0 = R.text_height(R.binarize(page_gray(page, z / k))[0]) * k
        if k == 1:
            u3 = R.text_height(R.binarize(page_gray(page, z / 3))[0]) * 3
            if u3 >= 30 and u3 > 1.5 * u0:
                u0 = u3
        if u0 > 44:
            z = z * 32.0 / u0
    gray = page_gray(page, z)
    if not want and not _is_scan(page):
        # 矢量页面可以任意放大：先画一遍量出字高，再按字高定倍率重画，这样图幅大小、字号大小都不影响结果
        u0 = R.text_height(R.binarize(gray)[0])
        if u0 and abs(u0 - TEXT_PX) > 1.0:
            z2 = min(max(z * TEXT_PX / u0, 1.0), 16.0, (160e6 / max(page.rect.width * page.rect.height, 1.0)) ** 0.5)
            if abs(z2 - z) > 0.05 * z:
                z = z2
                gray = page_gray(page, z)
    res = R.analyze(gray, cfg.get("raster", {}), font=font)
    u = res["u"]
    if not _is_scan(page) and res["strings"]:
        # 认字用放大一倍的画面：管线、符号在小图上认得稳，字要大一点才分得清 5 6 8、0 O Q
        f = 2
        hi = R.binarize(page_gray(page, z * f))[0]
        k3 = np.ones((3, 3), np.uint8)
        for _, blobs in res["strings"]:
            for b in blobs:
                x0, y0, x1, y1 = b.bbox
                sub = hi[y0 * f:(y1 + 1) * f, x0 * f:(x1 + 1) * f]
                near = cv2.resize(cv2.dilate(b.mask.astype(np.uint8), k3), (sub.shape[1], sub.shape[0]), interpolation=cv2.INTER_NEAREST)
                if sub.shape[0] == (y1 - y0 + 1) * f and sub.shape[1] == (x1 - x0 + 1) * f and (sub & near).any():
                    b.mask_hi = (sub & near).astype(bool)
                    b.hi_f = f
    s = 1.0 / z
    pfx = f"p{index + 1}"
    texts = T.read_strings(res["strings"], font, u) if font is not None else []
    nodes, name = [], {}
    for n in res["nodes"]:
        d = {"id": f"{pfx}{n['id']}", "page": index, "type": n["type"], "x": round(n["x"] * s, 2), "y": round(n["y"] * s, 2),
             "bbox": [round(v * s, 2) for v in n["bbox"]], "ports": n["ports"]}
        if n["type"] == "device":
            d.update(cls=None, tag=None, labels=[], shape="other", _px=n["bbox"], _gid=n.get("gid"), _lab=[],
                     _round=bool(res["groups"].get(n.get("gid"), {}).get("round")))
        elif n["type"] == "open":
            d.update(label=None, role=None)
        name[n["id"]] = d["id"]
        nodes.append(d)
    edges = [{"id": f"{pfx}{e['id']}", "a": name[e["a"]], "b": name[e["b"]], "page": index, "kind": "pipe",
              "points": [[round(x * s, 2), round(y * s, 2)] for x, y in e["points"]]} for e in res["edges"]]
    _merge_actuators(nodes, edges, early=True)
    devs = [d for d in nodes if d["type"] == "device"]
    # 框里面的字归这个符号；旁边像位号的词，就近配给还没有位号的符号
    used = set()
    cell = max(int(6 * u), 32)
    grid = {}
    lim, slack = cfg.get("tag_gap_u", 2.2) * u, 0.5 * u
    lim_big = max(cfg["tag_dist_u"] * u, lim)                  # 罐、塔这类大件，位号可以离得远一些
    is_big = [max(d["_px"][2] - d["_px"][0], d["_px"][3] - d["_px"][1]) > 9 * u for d in devs]
    for i, d in enumerate(devs):
        x0, y0, x1, y1 = d["_px"]
        ext = (lim_big if is_big[i] else lim) + u
        ext += 3 * u                                           # 格子按词的中心查，词本身有几个字长
        for gx in range(int((x0 - ext) // cell), int((x1 + ext) // cell) + 1):
            for gy in range(int((y0 - ext) // cell), int((y1 + ext) // cell) + 1):
                grid.setdefault((gx, gy), []).append(i)
    def box_at(x, y):
        for i in grid.get((int(x // cell), int(y // cell)), ()):
            x0, y0, x1, y1 = devs[i]["_px"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                return i
        return None

    words = []
    ndig = usual_digits([w for t in texts for w in t["words"]], cfg)
    for ti, t in enumerate(texts):
        split = []
        for w in t["words"]:
            for w2 in _split_by_boxes(w, box_at):
                for w3 in _split_colon(w2, res["ink"], t["o"], u):
                    split += _split_glued(w3, cfg)
        t["words"] = split
        for wi, w in enumerate(t["words"]):
            w["fixed"] = read_tag(w, cfg, ndig)
            w["colon"] = len(w["text"]) <= 3 and colon_after(res["ink"], w, t["o"], u)
            words.append((ti, wi, w))
    pairs = []
    for ti, wi, w in words:
        b = w["bbox"]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        cand = []
        for i in grid.get((int(cx // cell), int(cy // cell)), ()):
            x0, y0, x1, y1 = devs[i]["_px"]
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                pairs.append((-1.0, ti, wi, i))
                continue
            gap = max(x0 - b[2], b[0] - x1, 0) + max(y0 - b[3], b[1] - y1, 0)
            if gap > lim and is_big[i] and gap <= lim_big and is_tag(w["fixed"], cfg) and cls_of(w["fixed"], cfg):
                pairs.append((gap + 2 * lim, ti, wi, i))       # 排在后面：附近有小符号要这个位号的先给它
            elif gap <= lim and is_tag(w["fixed"], cfg):
                # 符号在这个词的哪一头：起笔那头（横排在左、竖排从下往上读所以在下）、收笔那头，还是并排在旁边
                mx, my = (x0 + x1) / 2, (y0 + y1) / 2
                if texts[ti]["o"] == "h":
                    inline = y0 <= b[3] + slack and y1 >= b[1] - slack
                    pos = "lead" if inline and mx <= b[0] + slack else "tail" if inline and mx >= b[2] - slack else "side"
                else:
                    inline = x0 <= b[2] + slack and x1 >= b[0] - slack
                    pos = "lead" if inline and my >= b[3] - slack else "tail" if inline and my <= b[1] + slack else "side"
                cand.append((gap, i, pos))
        # 一个位号夹在前后两个符号中间时，它属于起笔那头的符号
        squeezed = any(pos == "lead" for (_, _, pos) in cand)
        for gap, i, pos in cand:
            pairs.append((gap + (lim if squeezed and pos == "tail" else 0.0), ti, wi, i))
    pairs.sort()
    for gap, ti, wi, i in pairs:
        w = texts[ti]["words"][wi]
        d = devs[i]
        if gap < 0:
            txt = w["fixed"] if is_tag(w["fixed"], cfg) else w["text"].strip("-.?'`") or w["text"]
            d["labels"].append(txt + (":" if w["colon"] else ""))
            d["_lab"].append(w["bbox"])
            d.setdefault("_labc", []).append(w.get("chars") or [])
            d.setdefault("_labw", []).append((w["fixed"], round(w["conf"], 2)))
            used.add((ti, wi))
        elif (ti, wi) not in used and d["tag"] is None:
            d["tag"], d["tag_conf"] = w["fixed"], round(w["conf"], 2)
            used.add((ti, wi))
    code_re = re.compile(cfg.get("terminal_code", r"^[A-Z]{1,2}[0-9]{1,3}$"))
    page_code = re.compile(cfg["offpage_code"])
    port_at = {}
    for e in res["edges"]:
        port_at.setdefault(name[e["a"]], e["points"][0])
        port_at.setdefault(name[e["b"]], e["points"][-1])
    words_in = lambda text: set(re.findall(r"[A-Z0-9]+", text.upper()))
    big = cfg["symbol_max_u"] * u
    for d in devs:
        x0, y0, x1, y1 = d.pop("_px")
        gid, labs = d.pop("_gid"), d.pop("_lab")
        d.pop("_round")
        if d["tag"]:
            d["cls"] = cls_of(d["tag"], cfg)
        labw, labc = d.pop("_labw", []), d.pop("_labc", [])
        rows = []
        if labs:                                               # 符号里面的字：按从上到下、从左到右排好
            mid = lambda k: (labs[k][1] + labs[k][3]) / 2
            order, lines_ = [], []
            for k in sorted(range(len(labs)), key=mid):        # 先按高低分行，行内再从左到右（汉字比字母高一点，不能直接比上沿）
                if lines_ and mid(k) - mid(lines_[-1][-1]) <= 0.35 * u:
                    lines_[-1].append(k)
                else:
                    lines_.append([k])
            for ln_ in lines_:
                order += sorted(ln_, key=lambda k: labs[k][0])
            d["labels"] = [d["labels"][k] for k in order]
            labw = [labw[k] for k in order]
            labc = [labc[k] for k in order]
            pos = {i_: k for k, i_ in enumerate(order)}
            rows = [" ".join(d["labels"][pos[i_]] for i_ in sorted(ln_, key=lambda k: labs[k][0])) for ln_ in lines_]
        off = next((m_.group(1) for m_ in (page_code.match(r) for r in rows) if m_), None)
        if d["ports"] >= 2 and d["labels"] and len("".join(d["labels"])) <= 3 and _diamond(res["lab"], gid, (x0, y0, x1, y1)):
            num = "".join(c[0] if c[0].isdigit() else (dict(c[3]).get("0") or [("", 0)])[0][0] for cs in labc for c in cs)
            if num.isdigit():                                  # 流股号：只是贴在管上的标注，管从中间过去
                d["type"], d["tag"], d["cls"], d["labels"], d["label"] = "label", None, None, [num], num
                continue
        elif d["ports"] >= 2 and not d["labels"] and not d["tag"] and font is not None and _diamond(res["lab"], gid, (x0, y0, x1, y1)):
            num = _digit_inside(res["ink"], (x0, y0, x1, y1), font, u)       # 只有一个数字的（一个字排不成一串，前面没读）
            if num:
                d["type"], d["labels"], d["label"] = "label", [num], num
                continue
        coded = bool(d["labels"]) and all(code_re.match(l) for l in d["labels"])
        inner = None
        if not coded and 2 <= len(d["labels"]) <= 3:
            # 圆圈、方框里分两行写的位号（上面字母、下面编号）
            allc = [c for cs in labc for c in cs]
            t_ = decode_tag(allc, cfg, ndig) if "-" not in "".join(d["labels"]) else None
            if t_ and labc[0] and labc[0][0][0].isalpha():
                k_ = next(i for i, ch in enumerate(t_) if ch.isdigit())
                inner = (t_[:k_].rstrip("-") + "-" + t_[k_:], 0.9)
                if not is_tag(inner[0], cfg):
                    inner = (t_, 0.9)
            for joined in () if inner else ("-".join(d["labels"]), "".join(d["labels"])):
                if is_tag(fix_tag(joined, cfg), cfg):
                    inner = (fix_tag(joined, cfg), 0.9)
                    break
        if inner is None:
            inner = next(((f, c) for f, c in labw if is_tag(f, cfg)), None)
        if inner is not None:                                  # 写在符号里面的位号比旁边的字优先
            d["tag"], d["tag_conf"] = inner
            d["cls"] = cls_of(d["tag"], cfg)
        if d["ports"] == 0 and (not d["tag"] or (d["cls"] is None and not re.match(r"^[A-Z]{1,4}-[0-9]{2,4}[A-Z]?$", d["tag"]))):
            d["_drop"] = True                                  # 没接管也没位号的零碎
            continue
        arrow = _pointed(res["ink"], (x0, y0, x1, y1), port_at[d["id"]]) if d["ports"] == 1 and d["labels"] and d["id"] in port_at else None
        if off or (arrow and not coded and (d["cls"] is None or len(rows) >= 2)):    # 接续符号：带配对编号的，或者一头尖、里面写着字的框
            d["type"], d["tag"], d["cls"] = "terminal", None, None
            d["label"] = " / ".join(rows)
            toks = words_in(d["label"])
            d["role"] = "sink" if toks & set(cfg["sinks"]) else "source" if toks & set(cfg["sources"]) else arrow
            if off:
                d["code"] = off
        elif d["ports"] <= 1 and d["labels"] and (not d["tag"] or coded):
            d["type"] = "terminal"
            d["tag"] = None
            d["cls"] = None
            d["label"] = " ".join(d["labels"])
            toks = {t_ for l_ in d["labels"] for t_ in re.findall(r"^[A-Z]+", l_.upper())}
            d["role"] = (_arrow_role(res["lab"], res["ink"], gid, (x0, y0, x1, y1), labs, u) or arrow
                         or ("sink" if toks & set(cfg["sinks"]) else "source" if toks & set(cfg["sources"]) else None))
            if any(code_re.match(l) for l in d["labels"]):
                d["code_text"] = d["label"]
        elif max(x1 - x0, y1 - y0) > big:
            d["type"] = "equipment"
            d["cls"] = d["cls"] or "tank"
    piped = {d["tag"] for d in devs if d["ports"] and d.get("tag")}
    for d in devs:                                             # 没接管的“符号”，位号和接了管的那个一样：是说明文字里的字被当成了符号
        if d["ports"] == 0 and d.get("tag") and (d["tag"] in piped or any(t[:-1] == d["tag"] for t in piped)):
            d["_drop"] = True
    nodes[:] = [d for d in nodes if not d.pop("_drop", False)]
    _merge_actuators(nodes, edges)
    _drop_specks(nodes, edges, u * s)
    _merge_bases(nodes, edges, u * s)
    _merge_weirs(nodes, edges, u * s)
    # 虚线框 → 区域
    pd_like = SimpleNamespace(index=index)
    # 先按正常的尺度围框；围不出几个（糊的图上虚线常常认不全）再放宽重围，取围出来多的那一次
    icfg = dict(cfg, region_corner_u=max(cfg.get("region_corner_u", 0.0), 3.0))
    regions = build_regions(pd_like, res["dash_runs"], u, res["tol"], icfg, pfx)
    if res["dash_runs"]:
        rcfg = dict(icfg, dash_gap_u=12.0, region_bridge_u=60.0, region_comb=True)
        loose = build_regions(pd_like, res["dash_runs"], u, res["tol"], rcfg, pfx)
        if len(loose.items) > 1.5 * len(regions.items) + 2:
            regions = loose
    lines = [SimpleNamespace(text=" ".join(w["text"] for w in t["words"]) or t["text"], bbox=t["bbox"]) for t in texts]
    for li in name_regions(regions, lines, lambda li: not any((li, k) in used for k in range(len(texts[li]["words"]))), u, lambda t: is_tag(t, cfg) and cls_of(t, cfg)):
        used.update((li, k) for k in range(len(texts[li]["words"])))
    legs = []
    for e in edges:
        for (ax, ay), (bx, by) in zip(e["points"], e["points"][1:]):
            if abs(ax - bx) < abs(ay - by):
                legs.append(("v", (ax + bx) / 2 * z, min(ay, by) * z, max(ay, by) * z))
            else:
                legs.append(("h", (ay + by) / 2 * z, min(ax, bx) * z, max(ax, bx) * z))
    join_split(regions, legs, u)
    for d in nodes:
        if d["type"] in ("device", "equipment", "terminal"):
            d["region"] = regions.locate(d["x"] * z, d["y"] * z)
    for r in regions.items:
        r["bbox"] = [round(v * s, 2) for v in r["bbox"]]
    issues = []
    for d in nodes:
        if d["type"] == "device" and not d["tag"]:
            issues.append({"type": "untagged", "page": index, "node": d["id"], "bbox": d["bbox"], "msg": f"符号没有位号（{d['ports']} 个接口）"})
        elif d["type"] == "open":
            issues.append({"type": "open_end", "page": index, "node": d["id"], "bbox": d["bbox"], "msg": "管线悬空"})
    for ti, wi, w in words:
        if (ti, wi) not in used and is_tag(w["fixed"], cfg) and cls_of(w["fixed"], cfg):
            issues.append({"type": "orphan_tag", "page": index, "bbox": [round(v * s, 2) for v in w["bbox"]], "tag": w["fixed"],
                           "msg": f"位号 {w['fixed']} 旁边没找到符号"})
    out_texts = [{"page": index, "bbox": [round(v * s, 2) for v in t["bbox"]], "text": " ".join(w["text"] for w in t["words"]) or t["text"],
                  "conf": round(t["conf"], 2), "rot": 90 if t["o"] == "v" else 0} for t in texts]
    if cfg.get("_keep_words"):                                 # 调试用：每个词单独留一份
        for t, ot in zip(texts, out_texts):
            ot["words"] = [{"text": w["text"], "fixed": w.get("fixed"), "bbox": [round(v * s, 2) for v in w["bbox"]], "conf": w.get("conf", 0)} for w in t["words"]]
    return {"page": {"index": index, "width": page.rect.width, "height": page.rect.height, "unit": round(u * s, 2),
                     "text_source": "image", "zoom": round(z, 2)},
            "nodes": nodes, "edges": edges, "issues": issues, "regions": regions.items, "texts": out_texts,
            "stats": res["stats"], "_strings": res["strings"], "_u": u}


def recognize_images(path, cfg, font=None, pages=None, zoom=None):
    doc = pymupdf.open(path)
    res = {"file": str(path), "pages": [], "nodes": [], "edges": [], "texts": [], "issues": [], "regions": [], "fonts": [], "stats": []}
    extra = []
    for i, page in enumerate(doc):
        if pages and (i + 1) not in pages:
            continue
        r = recognize_page_image(page, i, cfg, font, zoom)
        res["pages"].append(r["page"])
        res["stats"].append(r["stats"])
        extra.append((r["_strings"], r["_u"]))
        for k in ("nodes", "edges", "texts", "issues", "regions"):
            res[k] += r[k]
    pair_offpage(res)
    known = {n.get("tag") for n in res["nodes"] if n.get("tag")}      # 图上别处已经有这个符号了：只是说明文字里又提了一次
    res["issues"] = [i for i in res["issues"] if not (i["type"] == "orphan_tag" and i["tag"] in known)]
    for r in res["regions"]:
        if r.get("unnamed"):
            res["issues"].append({"type": "region", "page": r["page"], "region": r["id"], "bbox": r["bbox"],
                                  "msg": f"虚线框没读出名字，暂时叫「{r['name']}」"})
    return doc, res, extra

"""图片方式识别：PDF 页面先渲染成图片，再认线、符号、字，输出和矢量方式同样格式的结果。"""
from __future__ import annotations

import re
from types import SimpleNamespace

import cv2
import numpy as np
import pymupdf

from . import raster as R
from . import rtext as T
from .regions import build_regions, name_regions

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
        bb = [min(c[1][0] for c in part), min(c[1][1] for c in part), max(c[1][2] for c in part), max(c[1][3] for c in part)]
        out.append({"text": "".join(c[0] for c in part), "bbox": bb, "conf": w["conf"], "chars": part})
    return out


def _split_by_boxes(w, box_at):
    """一串字横跨几个紧挨着的符号（一排带字的圆圈）：按每个字落在哪个符号里拆开。"""
    chars = w.get("chars")
    if not chars or len(chars) < 2:
        return [w]
    own = [box_at((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for (_, b) in chars]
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
        bb = [min(c[1][0] for c in part), min(c[1][1] for c in part), max(c[1][2] for c in part), max(c[1][3] for c in part)]
        out.append({"text": "".join(c[0] for c in part), "bbox": bb, "conf": w["conf"], "chars": part})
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
            d.update(cls=None, tag=None, labels=[], shape="other", _px=n["bbox"], _gid=n.get("gid"), _lab=[])
        elif n["type"] == "open":
            d.update(label=None, role=None)
        name[n["id"]] = d["id"]
        nodes.append(d)
    edges = [{"id": f"{pfx}{e['id']}", "a": name[e["a"]], "b": name[e["b"]], "page": index, "kind": "pipe",
              "points": [[round(x * s, 2), round(y * s, 2)] for x, y in e["points"]]} for e in res["edges"]]
    devs = [d for d in nodes if d["type"] == "device"]
    # 框里面的字归这个符号；旁边像位号的词，就近配给还没有位号的符号
    used = set()
    cell = max(int(6 * u), 32)
    grid = {}
    for i, d in enumerate(devs):
        x0, y0, x1, y1 = d["_px"]
        for gx in range(int((x0 - 3 * u) // cell), int((x1 + 3 * u) // cell) + 1):
            for gy in range(int((y0 - 3 * u) // cell), int((y1 + 3 * u) // cell) + 1):
                grid.setdefault((gx, gy), []).append(i)
    def box_at(x, y):
        for i in grid.get((int(x // cell), int(y // cell)), ()):
            x0, y0, x1, y1 = devs[i]["_px"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                return i
        return None

    words = []
    for ti, t in enumerate(texts):
        split = []
        for w in t["words"]:
            for w2 in _split_by_boxes(w, box_at):
                split += _split_glued(w2, cfg)
        t["words"] = split
        for wi, w in enumerate(t["words"]):
            w["fixed"] = fix_tag(w["text"].strip("-.?'`"), cfg)      # 词两头沾上的小短线、没认出来的碎片不算
            words.append((ti, wi, w))
    pairs = []
    lim, slack = cfg.get("tag_gap_u", 2.2) * u, 0.5 * u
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
            if gap <= lim and is_tag(w["fixed"], cfg):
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
            d["labels"].append(w["text"].strip("-.?'`") or w["text"])
            d["_lab"].append(w["bbox"])
            d.setdefault("_labw", []).append((w["fixed"], round(w["conf"], 2)))
            used.add((ti, wi))
        elif (ti, wi) not in used and d["tag"] is None:
            d["tag"], d["tag_conf"] = w["fixed"], round(w["conf"], 2)
            used.add((ti, wi))
    code_re = re.compile(cfg.get("terminal_code", r"^[A-Z]{1,2}[0-9]{1,3}$"))
    big = cfg["symbol_max_u"] * u
    for d in devs:
        x0, y0, x1, y1 = d.pop("_px")
        gid, labs = d.pop("_gid"), d.pop("_lab")
        if d["tag"]:
            d["cls"] = cls_of(d["tag"], cfg)
        labw = d.pop("_labw", [])
        if labs:                                               # 符号里面的字：按从上到下、从左到右排好
            order = sorted(range(len(labs)), key=lambda k: (round(labs[k][1] / (0.6 * u)), labs[k][0]))
            d["labels"] = [d["labels"][k] for k in order]
            labw = [labw[k] for k in order]
        coded = bool(d["labels"]) and all(code_re.match(l) for l in d["labels"])
        inner = None
        if not coded and 2 <= len(d["labels"]) <= 3:
            # 圆圈、方框里分两行写的位号（上面字母、下面编号）
            for joined in ("-".join(d["labels"]), "".join(d["labels"])):
                if is_tag(fix_tag(joined, cfg), cfg):
                    inner = (fix_tag(joined, cfg), 0.9)
                    break
        if inner is None:
            inner = next(((f, c) for f, c in labw if is_tag(f, cfg)), None)
        if inner is not None:                                  # 写在符号里面的位号比旁边的字优先
            d["tag"], d["tag_conf"] = inner
            d["cls"] = cls_of(d["tag"], cfg)
        if d["ports"] == 0 and not d["tag"]:
            d["_drop"] = True                                  # 没接管也没位号的零碎
            continue
        if d["ports"] <= 1 and d["labels"] and (not d["tag"] or coded):
            d["type"] = "terminal"
            d["tag"] = None
            d["cls"] = None
            d["label"] = " ".join(d["labels"])
            d["role"] = _arrow_role(res["lab"], res["ink"], gid, (x0, y0, x1, y1), labs, u)
            if any(code_re.match(l) for l in d["labels"]):
                d["code_text"] = d["label"]
        elif max(x1 - x0, y1 - y0) > big:
            d["type"] = "equipment"
            d["cls"] = d["cls"] or "tank"
    nodes[:] = [d for d in nodes if not d.pop("_drop", False)]
    # 阀头上的执行机构、手柄：一个没字没位号、只连着旁边那个设备的小符号，或者设备上伸出去的一小截悬空线——并进那个设备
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
        if plen > 0.9 * osize or max(db[2] - db[0], db[3] - db[1]) > 1.2 * osize:
            continue
        gone_n.add(d["id"])
        gone_e.add(e["id"])
        o["ports"] = max(o["ports"] - 1, 0)
        if d["type"] == "device":
            o["bbox"] = [min(ob[0], db[0]), min(ob[1], db[1]), max(ob[2], db[2]), max(ob[3], db[3])]
    if gone_n:
        nodes[:] = [d for d in nodes if d["id"] not in gone_n]
        edges[:] = [e for e in edges if e["id"] not in gone_e]
    # 虚线框 → 区域
    pd_like = SimpleNamespace(index=index)
    # 先按正常的尺度围框；围不出几个（糊的图上虚线常常认不全）再放宽重围，取围出来多的那一次
    regions = build_regions(pd_like, res["dash_runs"], u, res["tol"], cfg, pfx)
    if res["dash_runs"]:
        rcfg = dict(cfg, dash_gap_u=12.0, region_bridge_u=60.0, region_comb=True)
        loose = build_regions(pd_like, res["dash_runs"], u, res["tol"], rcfg, pfx)
        if len(loose.items) > 1.5 * len(regions.items) + 2:
            regions = loose
    lines = [SimpleNamespace(text=" ".join(w["text"] for w in t["words"]) or t["text"], bbox=t["bbox"]) for t in texts]
    name_regions(regions, lines, lambda li: not any((li, k) in used for k in range(len(texts[li]["words"]))), u, lambda t: is_tag(t, cfg))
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
        if (ti, wi) not in used and is_tag(w["fixed"], cfg):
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
    for r in res["regions"]:
        if r.get("unnamed"):
            res["issues"].append({"type": "region", "page": r["page"], "region": r["id"], "bbox": r["bbox"],
                                  "msg": f"虚线框没读出名字，暂时叫「{r['name']}」"})
    return doc, res, extra

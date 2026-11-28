# -*- coding: utf-8 -*-
"""把 Mermaid 时序图（.mmd）画成 SVG，纯 Python，不用装 Node / 浏览器。

  seq_render.py diagram.mmd                    → diagram.svg
  seq_render.py diagram.mmd --html             → 另外生成 diagram.html（双击用浏览器看）
  seq_render.py diagram.mmd --out 图.svg

有语法错误时不画，先列出错误（和 seq_check.py 一样）。
"""
import argparse
import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _seqlib as sl  # noqa: E402

FONT = "'Microsoft YaHei','Meiryo','Yu Gothic','PingFang SC','Noto Sans CJK SC',sans-serif"
FS = 14          # 字号
LH = 19          # 行高
GAP = 40         # 参与者之间的最小间距
BOX_H = 40
TOP = 20

C = {"line": "#333", "box": "#eaeaf7", "box_s": "#6b6bb5", "actor": "#555", "note": "#fff8c4", "note_s": "#c9b23c",
     "act": "#f4f4f4", "frame": "#7a7a7a", "frame_bg": "#7a7a7a", "text": "#222", "label": "#fff"}


def tw(text, fs=FS):
    """估算文字宽度（像素）：中日文按一个字号宽，其余按 0.58 个字号宽。"""
    w = 0.0
    for ch in text:
        w += fs if ord(ch) > 0x2E7F else fs * (0.33 if ch in "il.,:;'|!" else 0.58)
    return w


def lines_w(t):
    return max([tw(x) for x in sl.split_text(t)] or [0])


def esc(s):
    return html.escape(s, quote=True)


def text_svg(x, y, t, anchor="middle", fs=FS, color=None, weight=None):
    parts = sl.split_text(t)
    out = []
    for i, p in enumerate(parts):
        out.append('<text x="%.1f" y="%.1f" text-anchor="%s" font-size="%d"%s%s>%s</text>' % (
            x, y + i * LH, anchor, fs, ' fill="%s"' % color if color else "", ' font-weight="%s"' % weight if weight else "", esc(p)))
    return "\n".join(out)


def layout_x(d):
    """每个参与者的中心 x：盒子宽度取名字宽度；相邻两个之间的距离要放得下它们之间最长的消息文字。"""
    ps = d.participants
    idx = {p["id"]: i for i, p in enumerate(ps)}
    widths = [max(110, tw(p["label"]) + 30) for p in ps]
    need = [0.0] * max(1, len(ps) - 1)                  # need[i]：第 i 和 i+1 个中心之间至少多宽
    for i in range(len(ps) - 1):
        need[i] = widths[i] / 2 + widths[i + 1] / 2 + GAP
    num = 0
    for e in d.events:
        if e["type"] == "msg":
            num += 1
            a, b = idx[e["from"]], idx[e["to"]]
            label_w = lines_w(e["text"]) + (28 if d.autonumber else 0) + 24
            if a == b:
                if a < len(ps) - 1:
                    need[a] = max(need[a], label_w + 50)
                continue
            lo, hi = min(a, b), max(a, b)
            span = sum(need[lo:hi])
            if span < label_w:
                extra = (label_w - span) / (hi - lo)
                for k in range(lo, hi):
                    need[k] += extra
        elif e["type"] == "note":
            ids = [idx[w] for w in e["who"]]
            nw = lines_w(e["text"]) + 24
            if e["pos"] == "over" and len(ids) == 2:
                lo, hi = min(ids), max(ids)
                span = sum(need[lo:hi])
                if span + 40 < nw:
                    extra = (nw - span - 40) / (hi - lo)
                    for k in range(lo, hi):
                        need[k] += extra
            elif e["pos"] == "right of" and ids[0] < len(ps) - 1:
                need[ids[0]] = max(need[ids[0]], nw + 30)
            elif e["pos"] == "left of" and ids[0] > 0:
                need[ids[0] - 1] = max(need[ids[0] - 1], nw + 30)
    left = max(widths[0] / 2, 20) + 20
    for e in d.events:                                   # 最左边的参与者左侧有 Note 时留出地方
        if e["type"] == "note" and e["pos"] == "left of" and idx[e["who"][0]] == 0:
            left = max(left, lines_w(e["text"]) + 50)
    xs = [left]
    for i in range(len(ps) - 1):
        xs.append(xs[-1] + need[i])
    return xs, widths, idx


def render(d):
    xs, widths, idx = layout_x(d)
    body, acts, frames = [], [], []
    y = TOP + BOX_H + 30
    num = 0
    act_open = {}            # who -> [(开始 y, 层级)]
    stack = []

    def touch(*ids):
        for f in stack:
            for i in ids:
                f["lo"] = min(f["lo"], xs[idx[i]])
                f["hi"] = max(f["hi"], xs[idx[i]])

    def act_x(who, at_y):
        lv = len(act_open.get(who, []))
        return lv * 5

    for e in d.events:
        t = e["type"]
        if t == "msg":
            num += 1
            a, b = e["from"], e["to"]
            label = ("%d. " % num if d.autonumber else "") + e["text"]
            nlines = len(sl.split_text(label))
            y += (nlines - 1) * LH
            dashed = e["arrow"].startswith("--")
            head = e["arrow"].lstrip("-")
            xa, xb = xs[idx[a]], xs[idx[b]]
            dash = ' stroke-dasharray="6,4"' if dashed else ""
            mk = {">>": "url(#arr)", ">": "url(#open)", "x": "url(#cross)", ")": "url(#async)"}[head]
            touch(a, b)
            if a == b:
                off = act_x(a, y) + 5
                path = "M %.1f %.1f h 40 v 26 h -%.1f" % (xa + off, y, 40 - 3)
                body.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.4"%s marker-end="%s"/>' % (path, C["line"], dash, mk))
                body.append(text_svg(xa + off + 46, y - 4 - (nlines - 1) * LH, label, "start"))
                for f in stack:
                    f["hi"] = max(f["hi"], xa + 50 + lines_w(label))
                y += 26
            else:
                sgn = 1 if xb > xa else -1
                sa = act_x(a, y) * sgn + (5 * sgn if act_open.get(a) else 0)
                sb = act_x(b, y) * -sgn + (-5 * sgn if act_open.get(b) else 0)
                if e["act"] == "+":
                    sb = -5 * sgn - (len(act_open.get(b, [])) * 5 * sgn)
                body.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.4"%s marker-end="%s"/>' % (
                    xa + sa, y, xb + sb - 2 * sgn, y, C["line"], dash, mk))
                body.append(text_svg((xa + xb) / 2, y - 7 - (nlines - 1) * LH, label))
            y += 34
        elif t == "act":
            act_open.setdefault(e["who"], []).append(y - 22)
        elif t == "deact":
            st = act_open[e["who"]].pop()
            lv = len(act_open[e["who"]])
            acts.append((xs[idx[e["who"]]] - 5 + lv * 5, st, y - 22 - st + 8))
        elif t == "note":
            ids = [idx[w] for w in e["who"]]
            nl = len(sl.split_text(e["text"]))
            h = nl * LH + 12
            w = lines_w(e["text"]) + 24
            if e["pos"] == "over":
                lo, hi = xs[min(ids)], xs[max(ids)]
                w = max(w, hi - lo + 40)
                x0 = (lo + hi) / 2 - w / 2
            elif e["pos"] == "right of":
                x0 = xs[ids[0]] + 12
            else:
                x0 = xs[ids[0]] - 12 - w
            body.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="%s"/>' % (x0, y - 16, w, h, C["note"], C["note_s"]))
            body.append(text_svg(x0 + w / 2, y + 2, e["text"]))
            for f in stack:
                f["lo"], f["hi"] = min(f["lo"], x0 + 10), max(f["hi"], x0 + w - 10)
            y += h + 14
        elif t == "open":
            stack.append({"kind": e["kind"], "text": e["text"], "y": y - 18, "lo": 1e9, "hi": -1e9, "mids": [], "depth": len(stack)})
            y += 22 if e["kind"] != "rect" else 6
        elif t == "mid":
            stack[-1]["mids"].append((y - 14, e["text"]))
            y += 22
        elif t == "close":
            f = stack.pop()
            f["y2"] = y - 12
            frames.append(f)
            for g in stack:
                g["lo"], g["hi"] = min(g["lo"], f["lo"]), max(g["hi"], f["hi"])
            y += 12
    for who, lst in act_open.items():
        for st in lst:
            acts.append((xs[idx[who]] - 5, st, y - st - 10))
    bottom = y + 10
    width = max(xs[-1] + widths[-1] / 2 + 20, max([f["hi"] for f in frames] or [0]) + 60)
    for e in d.events:
        if e["type"] == "note" and e["pos"] == "right of":
            width = max(width, xs[idx[e["who"][0]]] + lines_w(e["text"]) + 60)
        if e["type"] == "msg" and e["from"] == e["to"]:
            width = max(width, xs[idx[e["from"]]] + 70 + lines_w(e["text"]) + (28 if d.autonumber else 0))
    height = bottom + BOX_H + 20

    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="%s">' % (
        width, height, width, height, FONT)]
    out.append('<defs>'
               '<marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
               '<path d="M0,0 L10,5 L0,10 z" fill="%s"/></marker>'
               '<marker id="open" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
               '<path d="M0,0 L10,5 L0,10" fill="none" stroke="%s" stroke-width="1.5"/></marker>'
               '<marker id="async" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
               '<path d="M0,0 L10,5" fill="none" stroke="%s" stroke-width="1.5"/></marker>'
               '<marker id="cross" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="9" markerHeight="9" orient="auto">'
               '<path d="M1,1 L9,9 M9,1 L1,9" stroke="%s" stroke-width="2"/></marker>'
               '</defs>' % (C["line"], C["line"], C["line"], C["line"]))
    out.append('<rect width="100%%" height="100%%" fill="#ffffff"/>')
    for i, p in enumerate(d.participants):            # 生命线
        out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%.1f" stroke="#999" stroke-width="1" stroke-dasharray="4,4"/>' % (
            xs[i], TOP + BOX_H, xs[i], bottom))
    for x, y0, h in acts:                               # 激活条
        out.append('<rect x="%.1f" y="%.1f" width="10" height="%.1f" fill="%s" stroke="#666"/>' % (x, y0, max(h, 10), C["act"]))
    for f in sorted(frames, key=lambda f: f["depth"]):  # 框（loop/alt…），画在激活条上面，标签不被挡
        pad = 16 + 6 * (3 - min(f["depth"], 3))
        lo = (f["lo"] if f["lo"] < 1e8 else xs[0]) - pad
        hi = (f["hi"] if f["hi"] > -1e8 else xs[-1]) + pad
        if f["kind"] == "rect":
            color = f["text"] or "rgba(200,220,255,0.4)"
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="none"/>' % (lo, f["y"], hi - lo, f["y2"] - f["y"], esc(color)))
            continue
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="%s" stroke-width="1.2"/>' % (lo, f["y"], hi - lo, f["y2"] - f["y"], C["frame"]))
        tag_w = tw(f["kind"], 12) + 14
        out.append('<path d="M %.1f %.1f h %.1f v 12 l -6 6 h -%.1f z" fill="%s"/>' % (lo, f["y"], tag_w, tag_w - 6, C["frame_bg"]))
        out.append('<text x="%.1f" y="%.1f" font-size="12" fill="%s" font-weight="bold">%s</text>' % (lo + 6, f["y"] + 13, C["label"], f["kind"]))
        if f["text"]:
            out.append(text_svg(lo + tag_w + 8, f["y"] + 14, "[%s]" % f["text"], "start", 12, "#444"))
        for my, mt in f["mids"]:
            out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-dasharray="5,4"/>' % (lo, my, hi, my, C["frame"]))
            if mt:
                out.append(text_svg(lo + 8, my + 14, "[%s]" % mt, "start", 12, "#444"))
    out += body
    for yy in (TOP, bottom):                            # 参与者盒子（上下各一个）
        for i, p in enumerate(d.participants):
            w = widths[i]
            if p["kind"] == "actor" and yy == TOP:
                cx = xs[i]
                out.append('<g stroke="%s" stroke-width="1.5" fill="none"><circle cx="%.1f" cy="%d" r="6"/>'
                           '<line x1="%.1f" y1="%d" x2="%.1f" y2="%d"/><line x1="%.1f" y1="%d" x2="%.1f" y2="%d"/>'
                           '<line x1="%.1f" y1="%d" x2="%.1f" y2="%d"/><line x1="%.1f" y1="%d" x2="%.1f" y2="%d"/></g>' % (
                               C["actor"], cx, yy + 6, cx, yy + 12, cx, yy + 24, cx - 9, yy + 16, cx + 9, yy + 16,
                               cx, yy + 24, cx - 8, yy + 32, cx, yy + 24, cx + 8, yy + 32))
                out.append(text_svg(cx, yy + BOX_H + 6, p["label"], fs=13))
                continue
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%d" rx="4" fill="%s" stroke="%s" stroke-width="1.2"/>' % (
                xs[i] - w / 2, yy, w, BOX_H, C["box"], C["box_s"]))
            nl = len(sl.split_text(p["label"]))
            out.append(text_svg(xs[i], yy + BOX_H / 2 + 5 - (nl - 1) * LH / 2, p["label"]))
    out.append("</svg>")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="把 Mermaid 时序图画成 SVG（纯 Python）", epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--out", help="输出的 .svg，默认和输入同名")
    ap.add_argument("--html", action="store_true", help="另外生成一个 .html，双击就能在浏览器里看")
    a = ap.parse_args()
    d = sl.parse(sl.read(a.file))
    if d.errors:
        print("有 %d 个语法错误，没画：" % len(d.errors))
        for no, msg in d.errors:
            print("  - 第 %d 行：%s" % (no, msg))
        sys.exit(1)
    svg = render(d)
    out = a.out or os.path.splitext(a.file)[0] + ".svg"
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print("画好了：%s（%d 个参与者，%d 条消息）" % (out, len(d.participants), len(d.messages())))
    if a.html:
        h = os.path.splitext(out)[0] + ".html"
        with open(h, "w", encoding="utf-8") as f:
            f.write('<!DOCTYPE html>\n<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                    '<title>%s</title><style>body{margin:0;padding:16px;background:#f3f3f3}div{overflow:auto;background:#fff;padding:8px}</style>'
                    '</head><body><div>\n%s\n</div></body></html>\n' % (esc(os.path.basename(a.file)), svg))
        print("网页：%s" % h)
    for no, msg in d.warnings:
        print("  · 提醒（第 %d 行）：%s" % (no, msg))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

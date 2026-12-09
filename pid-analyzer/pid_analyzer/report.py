"""输出：修正文件的套用、设备清单 CSV、给 Copilot 读的文字版管网、网页。"""
from __future__ import annotations

import base64
import collections
import csv
import json
import math
import os

import pymupdf

CLS_NAME = {"valve": "阀", "check_valve": "单向阀", "pump": "泵", "sensor": "传感器/仪表", "filter": "过滤器",
            "heater": "加热器", "tank": "槽/容器", None: "未分类"}


def apply_fixes(res, fixes):
    """套用人工修正。fixes: [{"at": [页, x, y], "tag"/"cls"/"role"/"label"/"ignore": ...}]，页从 1 开始。"""
    done = 0
    for fx in fixes:
        pg, x, y = fx["at"]
        best = None
        for n in res["nodes"]:
            if n["page"] == pg - 1 and n["type"] != "junction":
                d = math.dist((x, y), (n["x"], n["y"]))
                if d <= 10 and (best is None or d < best[0]):
                    best = (d, n)
        if not best:
            res["issues"].append({"type": "fix", "page": pg - 1, "bbox": [x - 4, y - 4, x + 4, y + 4],
                                  "msg": f"修正文件里的 {fx} 没找到对应的节点"})
            continue
        n = best[1]
        for k in ("tag", "cls", "role", "label"):
            if k in fx:
                n[k] = fx[k]
        if fx.get("ignore"):
            n["ignore"] = True
        n["fixed"] = True
        done += 1
    res["issues"] = [i for i in res["issues"]
                     if not any(n.get("fixed") and n["id"] == i.get("node") for n in res["nodes"])]
    return done


def neighbors(res):
    """每个设备隔着管线直接相邻的设备（接头当作导线）。"""
    by = {n["id"]: n for n in res["nodes"]}
    adj = collections.defaultdict(set)
    for e in res["edges"]:
        adj[e["a"]].add(e["b"])
        adj[e["b"]].add(e["a"])

    def is_wire(n):
        return n["type"] in ("junction", "label") or n.get("role") == "offpage"

    out = {}
    for n in res["nodes"]:
        if is_wire(n):
            continue
        seen, stack, found = {n["id"]}, list(adj[n["id"]]), set()
        while stack:
            k = stack.pop()
            if k in seen:
                continue
            seen.add(k)
            if is_wire(by[k]):
                stack += list(adj[k])
            else:
                found.add(k)
        out[n["id"]] = sorted(found)
    return out


def node_name(n):
    if n.get("tag"):
        return n["tag"]
    if n["type"] in ("terminal", "open"):
        role = {"source": "来源", "sink": "去向", "offpage": "跨页"}.get(n.get("role"), "管头")
        return f"{role}:{n.get('label') or '无名'}@p{n['page'] + 1}({n['x']:.0f},{n['y']:.0f})"
    return f"未命名{CLS_NAME.get(n.get('cls'), '符号')}@p{n['page'] + 1}({n['x']:.0f},{n['y']:.0f})"


def write_devices_csv(res, table, path):
    nb = neighbors(res)
    by = {n["id"]: n for n in res["nodes"]}
    head = ["位号", "类别", "类型", "页", "x", "y", "接口数", "相邻设备"]
    if table:
        head += ["对象表"]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(head)
        for n in sorted((n for n in res["nodes"] if n["type"] in ("device", "equipment")),
                        key=lambda n: (n.get("tag") is None, n.get("tag") or "", n["page"], n["y"], n["x"])):
            row = [n.get("tag") or "", CLS_NAME.get(n.get("cls"), n.get("cls")), n["type"], n["page"] + 1,
                   n["x"], n["y"], n.get("ports", ""), " ".join(node_name(by[k]) for k in nb.get(n["id"], []))]
            if table:
                r = table["rows"].get(n.get("tag") or "")
                row.append(" | ".join(r["cells"]) if r else "")
            w.writerow(row)


def write_netlist_md(res, table, dif, path):
    """文字版管网：一行一个设备，写清它和谁相邻。给不能看图的 AI（比如 Copilot）读。"""
    nb = neighbors(res)
    by = {n["id"]: n for n in res["nodes"]}
    L = ["# 管网连接表", "",
         "每行是一个设备，以及隔着管线和它直接相邻的设备（中间不经过别的设备）。阀关闭时，流体不能通过这个阀。", ""]
    groups = collections.defaultdict(list)
    for n in res["nodes"]:
        if n["type"] in ("device", "equipment") and not n.get("ignore"):
            groups[CLS_NAME.get(n.get("cls"), "未分类")].append(n)
    for g in sorted(groups):
        L.append(f"## {g}")
        for n in sorted(groups[g], key=lambda n: (n.get("tag") or "~", n["page"], n["y"])):
            near = "、".join(node_name(by[k]) for k in nb.get(n["id"], [])) or "无"
            extra = ""
            if table and n.get("tag") in table["rows"]:
                extra = "；对象表: " + " | ".join(table["rows"][n["tag"]]["cells"])
            L.append(f"- {node_name(n)}（第 {n['page'] + 1} 页）相邻: {near}{extra}")
        L.append("")
    L.append("## 来源和去向")
    for n in res["nodes"]:
        if n["type"] in ("terminal", "open") and n.get("role") != "offpage":
            near = "、".join(node_name(by[k]) for k in nb.get(n["id"], [])) or "无"
            L.append(f"- {node_name(n)} 相邻: {near}")
    if dif:
        L += ["", "## 图纸和对象表不一致", f"- 图上有、表里没有: {'、'.join(dif['only_drawing']) or '无'}",
              f"- 表里有、图上没有: {'、'.join(dif['only_table']) or '无'}"]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def write_html(doc, res, table, dif, cfg, path, zoom=2.0):
    here = os.path.dirname(__file__)
    tpl = open(os.path.join(here, "viewer.html"), encoding="utf-8").read()
    images = []
    for p in res["pages"]:
        pix = doc[p["index"]].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        images.append("data:image/png;base64," + base64.b64encode(pix.tobytes("png")).decode())
    data = {"file": os.path.basename(res["file"]), "pages": res["pages"], "nodes": res["nodes"], "edges": res["edges"],
            "issues": res["issues"], "texts": res["texts"], "fonts": res.get("fonts", []),
            "table": table, "diff": dif, "closable": cfg["closable"], "cls_name": {str(k): v for k, v in CLS_NAME.items()}}
    html = tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    html = html.replace("/*IMAGES*/[]", json.dumps(images))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)

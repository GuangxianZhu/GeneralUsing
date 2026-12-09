"""输出：修正文件的套用、设备清单 CSV、给 Copilot 读的文字版管网、网页。"""
from __future__ import annotations

import base64
import collections
import csv
import json
import math
import os
import shutil

import pymupdf

CLS_NAME = {"valve": "阀", "check_valve": "单向阀", "pump": "泵", "sensor": "传感器/仪表", "filter": "过滤器",
            "heater": "加热器", "tank": "槽/容器", None: "未分类"}


def apply_fixes(res, fixes):
    """套用人工修正。fixes: [{"at": [页, x, y], "tag"/"cls"/"role"/"label"/"ignore": ...}]，页从 1 开始。"""
    done = 0
    unit = {p["index"]: p.get("unit") or 4.5 for p in res["pages"]}
    for fx in fixes:
        if "region" in fx:                             # {"region": [页, x0, y0, x1, y1], "name": "名字"}
            pg, *b = fx["region"]
            lim = 1.0 * unit.get(pg - 1, 4.5)
            for r in res.get("regions", []):
                if r["page"] == pg - 1 and all(abs(r["bbox"][k] - b[k]) <= lim for k in range(4)):
                    r["name"] = fx["name"]
                    r.pop("unnamed", None)
                    r["fixed"] = True
                    done += 1
            continue
        pg, x, y = fx["at"]
        best = None
        for n in res["nodes"]:
            if n["page"] == pg - 1 and n["type"] != "junction":
                d = math.dist((x, y), (n["x"], n["y"]))
                if d <= 2.4 * unit.get(pg - 1, 4.5) and (best is None or d < best[0]):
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
    fixed = {n["id"] for n in res["nodes"] if n.get("fixed")} | {r["id"] for r in res.get("regions", []) if r.get("fixed")}
    res["issues"] = [i for i in res["issues"] if i.get("node") not in fixed and i.get("region") not in fixed]
    return done


def region_paths(res):
    """区域号 -> 从外到里的名字，例如 "SYSTEM 1 / UNIT B1"。"""
    by = {r["id"]: r for r in res.get("regions", [])}
    out = {}
    for rid in by:
        names, cur = [], rid
        while cur:
            names.append(by[cur]["name"])
            cur = by[cur]["parent"]
        out[rid] = " / ".join(reversed(names))
    return out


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
    rp = region_paths(res)
    head = ["位号", "类别", "类型", "页", "区域", "x", "y", "接口数", "相邻设备"]
    if table:
        head += ["对象表"]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(head)
        for n in sorted((n for n in res["nodes"] if n["type"] in ("device", "equipment")),
                        key=lambda n: (n.get("tag") is None, n.get("tag") or "", n["page"], n["y"], n["x"])):
            row = [n.get("tag") or "", CLS_NAME.get(n.get("cls"), n.get("cls")), n["type"], n["page"] + 1,
                   rp.get(n.get("region"), ""), n["x"], n["y"], n.get("ports", ""), " ".join(node_name(by[k]) for k in nb.get(n["id"], []))]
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
    rp = region_paths(res)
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
            where = f"，区域 {rp[n['region']]}" if n.get("region") in rp else ""
            L.append(f"- {node_name(n)}（第 {n['page'] + 1} 页{where}）相邻: {near}{extra}")
        L.append("")
    if rp:
        L += ["## 区域（图上用虚线或点划线框出来的范围）"]
        inside = collections.defaultdict(list)
        for n in res["nodes"]:
            if n["type"] in ("device", "equipment") and n.get("region") in rp:
                inside[n["region"]].append(node_name(n))
        for rid, rname in sorted(rp.items(), key=lambda kv: kv[1]):
            L.append(f"- {rname}: {'、'.join(sorted(inside[rid])) or '（设备都在更里面的框里）'}")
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


TILE = 1024


def _render(doc, res, out_dir, sharp):
    """底图。整页先出一张概览图嵌进网页；再按几档倍率切成小块存到 tiles/，网页放大到哪儿才读哪儿的小块。

    sharp: 放到最大时一行字的高度要有多少像素。图幅大、字小的图靠这个保证放大后不糊。0 = 不切小块。
    """
    images, ntiles = [], 0
    tdir = os.path.join(out_dir, "tiles")
    if os.path.isdir(tdir):
        shutil.rmtree(tdir)
    for p in res["pages"]:
        page = doc[p["index"]]
        w, h, u = p["width"], p["height"], p.get("unit") or 4.5
        dl = page.get_displaylist()
        z0 = max(0.2, min(2.0, 3600.0 / max(w, h)))
        pix = dl.get_pixmap(matrix=pymupdf.Matrix(z0, z0), alpha=False)
        images.append("data:image/png;base64," + base64.b64encode(pix.tobytes("png")).decode())
        ztop = min(sharp / u, 32.0, math.sqrt(6e8 / (w * h))) if sharp else 0
        if p.get("text_source") == "image" and p.get("zoom"):
            ztop = min(ztop, p["zoom"])                        # 图片页放大到原始分辨率就到头了
        if ztop < z0 * 1.3:
            continue
        nlev = max(1, math.ceil(math.log2(ztop / z0) - 1e-9))
        levels = []
        os.makedirs(tdir, exist_ok=True)
        for k in range(nlev):
            z = ztop / 2 ** (nlev - 1 - k)
            t = TILE / z
            nx, ny = math.ceil(w / t - 1e-9), math.ceil(h / t - 1e-9)
            skip = []
            for i in range(nx):
                for j in range(ny):
                    clip = pymupdf.Rect(i * t, j * t, min(w, (i + 1) * t), min(h, (j + 1) * t))
                    pm = dl.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip, alpha=False)
                    if pm.is_unicolor:
                        skip.append(f"{i}_{j}")
                        continue
                    pm.save(os.path.join(tdir, f"p{p['index'] + 1}_{k}_{i}_{j}.png"))
                    ntiles += 1
            levels.append({"z": round(z, 4), "nx": nx, "ny": ny, "skip": skip})
        p["tiles"] = {"dir": "tiles", "size": TILE, "z0": round(z0, 4), "levels": levels}
    return images, ntiles


def write_html(doc, res, table, dif, cfg, path, sharp=24.0):
    here = os.path.dirname(__file__)
    tpl = open(os.path.join(here, "viewer.html"), encoding="utf-8").read()
    images, ntiles = _render(doc, res, os.path.dirname(os.path.abspath(path)), sharp)
    data = {"file": os.path.basename(res["file"]), "pages": res["pages"], "nodes": res["nodes"], "edges": res["edges"],
            "issues": res["issues"], "texts": res["texts"], "fonts": res.get("fonts", []), "regions": res.get("regions", []),
            "table": table, "diff": dif, "closable": cfg["closable"], "cls_name": {str(k): v for k, v in CLS_NAME.items()}}
    html = tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    html = html.replace("/*IMAGES*/[]", json.dumps(images))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return ntiles

"""控制对象表：读进来（PDF / CSV / XLSX），按位号和图纸对上，列出两边不一致的地方。"""
from __future__ import annotations

import csv
import os
import re

import pymupdf


def _rows_from_pdf(path):
    doc = pymupdf.open(path)
    rows, header = [], None
    for pno, page in enumerate(doc):
        words = page.get_text("words")
        lines = {}
        for w in words:
            cy = (w[1] + w[3]) / 2
            key = next((k for k in lines if abs(k - cy) <= 3.0), cy)
            lines.setdefault(key, []).append(w)
        for cy in sorted(lines):
            ws = sorted(lines[cy], key=lambda w: w[0])
            cells, cur, last = [], [ws[0][4]], ws[0][2]
            for w in ws[1:]:
                if w[0] - last > 6.0:
                    cells.append(" ".join(cur))
                    cur = []
                cur.append(w[4])
                last = w[2]
            cells.append(" ".join(cur))
            rows.append((pno, cells))
    return rows


def _rows_from_csv(path):
    for enc in ("utf-8-sig", "cp932", "gbk"):
        try:
            with open(path, newline="", encoding=enc) as f:
                return [(0, [c.strip() for c in r]) for r in csv.reader(f) if any(c.strip() for c in r)]
        except UnicodeDecodeError:
            continue
    raise ValueError(f"读不了这个 CSV 的编码: {path}")


def _rows_from_xlsx(path):
    try:
        import openpyxl
    except ImportError:
        raise SystemExit("读 Excel 需要 openpyxl：pip install openpyxl")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = []
    for si, ws in enumerate(wb.worksheets):
        for r in ws.iter_rows(values_only=True):
            cells = ["" if c is None else str(c).strip() for c in r]
            if any(cells):
                rows.append((si, cells))
    return rows


def load_table(path, tag_patterns):
    """返回 {"header": [...], "rows": {位号: {"cells": [...], "page": n}}, "dup": [重复的位号]}。"""
    ext = os.path.splitext(path)[1].lower()
    rows = _rows_from_pdf(path) if ext == ".pdf" else _rows_from_csv(path) if ext == ".csv" else _rows_from_xlsx(path)
    pats = [re.compile(p) for p in tag_patterns]
    out, dup, header = {}, [], None
    for pno, cells in rows:
        tag = next((c for c in cells if any(p.match(c) for p in pats)), None)
        if tag is None:
            if header is None and len(cells) >= 3 and not out:
                header = cells
            continue
        if tag in out:
            dup.append(tag)
            continue
        out[tag] = {"cells": cells, "page": pno}
    return {"header": header or [], "rows": out, "dup": dup, "file": os.path.basename(path)}


def diff(res, table, cfg):
    """图纸和对象表互相对。返回 {"only_drawing": [...], "only_table": [...], "dup_table": [...], "dup_drawing": [...]}。"""
    ignore = tuple(cfg.get("diff_ignore", ()))
    seen, dup = {}, []
    for n in res["nodes"]:
        t = n.get("tag")
        if t:
            if t in seen:
                dup.append(t)
            seen[t] = n
    rows = table["rows"]
    only_d = sorted(t for t in seen if t not in rows and not t.startswith(ignore))
    only_t = sorted(t for t in rows if t not in seen)
    return {"only_drawing": only_d, "only_table": only_t, "dup_table": sorted(set(table["dup"])),
            "dup_drawing": sorted(set(dup))}

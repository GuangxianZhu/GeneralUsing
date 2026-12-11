# -*- coding: utf-8 -*-
"""生成教程的全部产物：材料、存档、步进页 index.html、彩图、分关文档。
用法：python build.py        （需要 openpyxl、LibreOffice、playwright + Chrome）
环境变量 RECALC 指向一个「python recalc.py 文件.xlsx 秒数」形式的重算脚本。"""
import os, sys, re, json, glob, shutil, subprocess, tempfile, pathlib, html, hashlib, pickle

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import unit
from workbook import build as build_wb, read_back, IO_KEYS, IO_HEAD, IO_CALC
from steps import STEPS, STATES, LESSONS
from specs import SPECS

GH = "https://github.com/GuangxianZhu/GeneralUsing/blob/main/design-doc-tables/"
RECALC = os.environ.get("RECALC") or (glob.glob("/root/.claude/skills/synced/*/xlsx/scripts/recalc.py") or [None])[0]
NG_LABELS = {"必填空格", "对账NG", "位号重复", "缺默认或负责人", "写法不对", "拒绝码未登记", "报警号重复", "缺④的状态", "没报警也没批准", "未引用", "④未测格", "⑪未测格", "⑨未测", "⑭未测"}
TMP = pathlib.Path(tempfile.mkdtemp(prefix="tut_"))


CACHE = pathlib.Path(os.environ.get("TUT_CACHE", "/tmp/tut_cache")); CACHE.mkdir(exist_ok=True)
_SRC = hashlib.md5(b"".join((HERE / n).read_bytes() for n in ("workbook.py", "specs.py"))).hexdigest()


def state_file(key):
    """某个状态重算好的工作簿（按内容缓存）。返回 (路径, 重算结果)。"""
    h = hashlib.md5((_SRC + json.dumps(STATES[key], ensure_ascii=False, sort_keys=True, default=str)).encode()).hexdigest()
    p, pj = CACHE / f"{h}.xlsx", CACHE / f"{h}.json"
    if not (p.exists() and pj.exists()):
        build_wb(STATES[key], p)
        pj.write_text(json.dumps(recalc(p)))
    return p, json.loads(pj.read_text())


def recalc(path):
    r = subprocess.run([sys.executable, RECALC, str(path), "150"], capture_output=True, text=True, cwd=str(pathlib.Path(RECALC).parent.parent))
    j = json.loads(r.stdout)
    assert j.get("status") == "success", (path, r.stdout[:400])
    return j


# ------------------------------------------------------------ 1. 各状态重算
CHK, RECON, CALC = {}, {}, {}
keys = []
for s in STEPS:
    if s["state"] not in keys:
        keys.append(s["state"])
for k in keys:
    p, _ = state_file(k)
    CHK[k], RECON[k], CALC[k] = read_back(p, len(STATES[k]["io"]))
    print("state", k, CHK[k].get("①IO表"), CHK[k].get("⑰未决事项"), flush=True)


# ------------------------------------------------------------ 2. 文字 → HTML / Markdown
def inline(t, mode):
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    t = re.sub(r"\[(.+?)\]\((.+?)\)", lambda m: f'<a href="{m.group(2).replace("GUIDE/", GH)}" target="_blank" rel="noopener">{m.group(1)}</a>', t)
    return t


def to_html(text):
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1; continue
        if ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")]); i += 1
            h = "<table><tr>" + "".join(f"<th>{inline(c, 'h')}</th>" for c in rows[0]) + "</tr>"
            for r in rows[2:]:
                h += "<tr>" + "".join(f"<td>{inline(c, 'h')}</td>" for c in r) + "</tr>"
            out.append(h + "</table>"); continue
        m = re.match(r"^(\d+\.|-) ", ln)
        if m:
            tag = "ol" if m.group(1) != "-" else "ul"
            items = []
            while i < len(lines) and re.match(r"^(\d+\.|-) ", lines[i]):
                items.append(re.sub(r"^(\d+\.|-) ", "", lines[i])); i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x, 'h')}</li>" for x in items) + f"</{tag}>"); continue
        out.append(f"<p>{inline(ln, 'h')}</p>"); i += 1
    return "".join(out)


def fill(text, key):
    def rep(m):
        v = CHK[key][m.group(1)][m.group(2)]
        return str(v)
    return re.sub(r"\{([^{}.\n]+)\.([^{}\n]+)\}", rep, text)


# ------------------------------------------------------------ 3. 图的数据
def io_table(spec, key, prev):
    st, pst = STATES[key], STATES[prev] if prev else None
    tags = [r["tag"] for r in st["io"]]
    def prev_row(r):
        if not pst or not pst["io"]:
            return None
        hits = [x for x in pst["io"] if x["tag"] == r["tag"]]
        if len(hits) == 1:
            return hits[0]
        hits = [x for x in pst["io"] if x["name"] == r["name"]]
        return hits[0] if len(hits) == 1 else None
    head = [IO_HEAD[IO_KEYS.index(c)] for c in spec["cols"]]
    calc = None
    if spec.get("recon"):
        calc = len(head); head += IO_CALC
    rows = []
    for t in spec["rows"]:
        if t == "…":
            rows.append({"gap": 1}); continue
        idx = tags.index(t)
        r = st["io"][idx]
        pr = prev_row(r)
        cells = []
        for c in spec["cols"]:
            v = r[c] or ""
            cls = []
            if c in ("typ", "own", "opt"):
                cls.append("c")
                if not v: cls.append("req")
            if c in ("air", "pwr", "emo", "fb") and r["typ"] == "DO" and not v:
                cls.append("req")
            if v.startswith("?"):
                cls.append("q")
            if c == "tag" and tags.count(t) > 1:
                cls.append("dup")
            if pst is not None and pst["io"] and (pr is None or (pr[c] or "") != v) and v:
                cls.append("chg")
            if c == "note":
                cls.append("wrap")
            cells.append({"v": v, "c": " ".join(cls)})
        if spec.get("recon"):
            for v in RECON[key][idx]:
                cells.append({"v": v, "c": {"NG": "ng", "OK": "ok"}.get(v, "calc")})
        rows.append({"rn": 6 + idx, "cells": cells})
    return {"head": head, "rows": rows, "rn": True, "calc": calc}


def list_table(head, rows, prev_rows, center=(), req=(), need=lambda r: True, key=lambda r: r[0]):
    out = []
    pmap = {key(r): r for r in prev_rows} if prev_rows is not None else None
    for i, r in enumerate(rows):
        pr = pmap.get(key(r)) if pmap is not None else None
        cells = []
        for j, v in enumerate(r):
            v = v or ""
            cls = ["c"] if j in center else []
            if len(v) > 14:
                cls.append("wrap")
            if j in req and not v and need(r):
                cls.append("req")
            if v.startswith("?"):
                cls.append("q")
            if prev_rows is not None and (pr is None or (pr[j] or "") != v) and v:
                cls.append("chg")
            cells.append({"v": v, "c": " ".join(cls)})
        out.append({"rn": 6 + i, "cells": cells})
    return {"head": head, "rows": out, "rn": True}


def match_table(st, pst, mode):
    d, io = st["match_draw"], st["match_io"]
    pd = pst["match_draw"] if pst else None
    n = max(len(d), len(io))
    def row(i, full):
        a = d[i] if i < len(d) else ""
        x = io[i] if i < len(io) else ""
        ca = "chg" if (pd is not None and pd and a and (i >= len(pd) or pd[i] != a)) else ""
        cells = [{"v": a, "c": ca}]
        if full:
            b = "" if not a else ("有" if a in io else "没有")
            e = "" if not x else ("有" if x in d else "没有")
            f = "重复" if x and io.count(x) > 1 else ""
            cells += [{"v": b, "c": "ng" if b == "没有" else "calc"}, {"v": x, "c": ""},
                      {"v": e, "c": "ng" if e == "没有" else "calc"}, {"v": f, "c": "ng" if f else "calc"}]
        return {"rn": 6 + i, "cells": cells}
    full = mode == "bad"
    if mode == "bad":
        idx = [i for i in range(n) if (i < len(d) and d[i] not in io) or (i < len(io) and (io[i] not in d or io.count(io[i]) > 1))]
    else:
        k = next(i for i, t in enumerate(d) if t in ("VSB", "V5B"))
        idx = ([0, 1, 2] if mode == "draw" else []) + [k - 1, k, k + 1] + list(range(len(d) - 3, len(d)))
    rows, last = [], None
    for i in idx:
        if last is not None and i != last + 1:
            rows.append({"gap": 1})
        rows.append(row(i, full)); last = i
    head = ["图上的位号", "在 IO 表里？", "IO 表的位号", "在图上？", "重复？"] if full else ["图上的位号"]
    return {"head": head, "rows": rows, "rn": True, "calc": 99}


def fig_data(f, key, prev):
    st, pst = STATES[key], (STATES[prev] if prev else None)
    k = f["kind"]
    if k == "flow":
        return f
    if k == "io":
        return {"kind": "table", "cap": "① IO表：" + f["cap"], "table": io_table(f, key, prev), "legend": True}
    if k == "checks":
        return {"kind": "checks", "sets": [{"sheet": sh, "items": [{"label": l, "value": v, "kind": "ng" if l in NG_LABELS else "todo"} for l, v in CHK[key][sh].items()]} for sh in f["sheets"]]}
    if k == "raw":
        rows = [{"cells": [{"v": str(i + 1), "c": "c"}] + [{"v": v, "c": ""} for v in r]} for i, r in enumerate(unit.raw_io())]
        return {"kind": "table", "cap": "S02 原始 IO 表（32 行）", "table": {"head": ["No", "位号", "名称", "信号", "型式", "通道"], "rows": rows}}
    if k == "req":
        items = []
        for t in unit.REQUIREMENTS:
            t = html.escape(t)
            for w in unit.VAGUE:
                t = t.replace(w, f"<mark>{w}</mark>")
            items.append(t)
        return {"kind": "req", "items": items}
    if k == "book":
        return {"kind": "book", "pages": [
            {"name": "总览", "desc": "所有检查点汇总在这里。每天先看这一页"},
            {"name": "资料清单", "desc": "拿到的每份资料登记一行"},
            {"name": "停车场", "desc": "冒出来的、属于别的表的想法，先记这里"},
            {"name": "对号", "desc": "草稿页。第 1 关用：图纸和 IO 表对号"},
            {"name": "路径表", "desc": "草稿页。第 2 关用：水能走的每一条路"},
            {"name": "危险清单", "desc": "草稿页。第 3 关用：会出事的地方"},
            {"name": "① IO表", "desc": "第 4 关做"},
            {"name": "② 传感器判定、② 液位组合", "desc": "第 5 关做"},
            {"name": "③ 参数表", "desc": "从第 5 关起边做边攒"},
            {"name": "④ 状态定义、④ 状态迁移", "desc": "第 9 关做"},
            {"name": "⑤ 积木定义", "desc": "第 6 关做"},
            {"name": "⑥ 步骤表", "desc": "第 8 关做"},
            {"name": "⑦ 输出矩阵", "desc": "第 7 关做"},
            {"name": "⑧ 联锁CE", "desc": "第 11 关做"},
            {"name": "⑨ 报警表", "desc": "第 12 关做"},
            {"name": "⑩ 上位接口", "desc": "第 10 关做"},
            {"name": "⑪ 资源使用、⑪ 两路组合、⑫ 公用资源", "desc": "第 13 关做"},
            {"name": "⑬ 恢复表", "desc": "第 14 关做"},
            {"name": "⑭ 故障对策", "desc": "第 15 关做"},
            {"name": "⑮ 手动维护", "desc": "第 16 关做"},
            {"name": "⑯ 测试追溯", "desc": "第 17 关做"},
            {"name": "⑰ 未决事项", "desc": "没定的事，每条带负责人和默认值"},
        ]}
    plain = f.get("plain")
    def prev_of(name):
        return None if (plain or pst is None) else pst[name]
    if k == "src":
        return {"kind": "table", "cap": "资料清单", "legend": bool(pst and pst["sources"]),
                "table": list_table(["编号", "文件名", "版本/日期", "类型", "里面有什么", "用来做哪张表", "抄了吗", "核对了吗"], st["sources"], pst["sources"] if pst and pst["sources"] else None, (0, 3, 6, 7))}
    if k == "open":
        return {"kind": "table", "cap": "⑰ 未决事项", "legend": True,
                "table": list_table(["No", "内容", "影响的表", "负责人", "期限", "默认（定之前按此）", "状态", "决定内容"], st["open"], prev_of("open"), (0, 2, 3, 6),
                                    req=(3, 5), need=lambda r: r[6] == "未决")}
    if k == "park":
        return {"kind": "table", "cap": "停车场", "legend": True,
                "table": list_table(["内容", "去哪张表", "处理了吗"], st["parking"], prev_of("parking"), (1, 2))}
    if k == "paths":
        return {"kind": "table", "cap": "路径表", "legend": True,
                "table": list_table(["路径名", "源", "汇", "要开的阀", "必须关的阀", "靠什么推动", "靠什么知道通了"], st["paths"], prev_of("paths"), req=(1, 2, 3, 4, 5, 6))}
    if k == "hazards":
        t = list_table(["词", "哪里", "会怎样", "靠什么发现", "去哪张表"], st["hazards"], prev_of("hazards"), (0, 4), req=(1, 2, 3, 4),
                       key=lambda r: (r[0], r[1], r[2]))
        return {"kind": "table", "cap": "危险清单", "legend": True, "table": t}
    if k == "overview":
        rows, zero = [], 0
        for sh_, d in CHK[key].items():
            for lab, v in d.items():
                if not v:
                    zero += 1
                    continue
                ng = lab in NG_LABELS
                rows.append({"cells": [{"v": sh_, "c": ""}, {"v": lab, "c": ""}, {"v": str(v), "c": "c"}, {"v": "NG" if ng else "待确认", "c": "c " + ("ng" if ng else "q")}]})
        return {"kind": "table", "cap": f"总览：不是 0 的检查点（另外 {zero} 项都是 0）", "table": {"head": ["页", "检查点", "数", "判定"], "rows": rows}}
    if k == "sheet":
        sp = dict(SPECS[f["key"]])
        if sp.get("dyn"):
            sp["head"] = sp["head"] + list(st.get(sp["dyn"], []))
            sp["req"] = list(range(1, len(sp["head"])))
        if f.get("names"):
            f = dict(f, cols=[(sp["head"] + [c[0] for c in sp.get("calc", [])]).index(n) for n in f["names"]])
        rows = st.get(f["key"], [])
        kf = (lambda r: tuple(r[:f["keyn"]])) if f.get("keyn") else (lambda r: r[0])
        t = list_table(sp["head"], [[("" if v is None else str(v)) for v in r] + [""] * (len(sp["head"]) - len(r)) for r in rows],
                       [[("" if v is None else str(v)) for v in r] + [""] * (len(sp["head"]) - len(r)) for r in (prev_of(f["key"]) or [])] if prev_of(f["key"]) is not None else None,
                       sp.get("center", ()), req=sp["req"], key=kf)
        calc = sp.get("calc", [])
        if calc:
            t["calc"] = len(sp["head"])
            t["head"] = t["head"] + [c[0] for c in calc]
            for i, row in enumerate(t["rows"]):
                for v in CALC[key][f["key"]][i]:
                    v = "" if v is None else str(v)
                    row["cells"].append({"v": v, "c": {"NG": "ng", "矛盾": "ng", "OK": "ok", "正常": "ok"}.get(v, "ng" if (f["key"] == "params" and v == "0") else "calc")})
        if f.get("only") is not None:
            keep = f["only"]
            t["rows"] = [r for r in t["rows"] if r["cells"][0]["v"] in keep]
        if f.get("cols"):
            cols = f["cols"]
            t["head"] = [t["head"][c] for c in cols]
            if calc:
                t["calc"] = sum(1 for c in cols if c < len(sp["head"]))
            for r in t["rows"]:
                r["cells"] = [r["cells"][c] for c in cols]
        return {"kind": "table", "cap": sp["sheet"] + ("：" + f["cap"] if f.get("cap") else ""), "legend": True, "table": t}
    if k == "match":
        return {"kind": "table", "cap": "对号：" + f["cap"], "legend": True, "table": match_table(st, None if plain else pst, f["rows"])}
    raise ValueError(k)


# ------------------------------------------------------------ 4. 组装步骤
data_steps, md_steps = [], []
count = {l: sum(1 for s in STEPS if s["lesson"] == l) for l in LESSONS}
no = {l: 0 for l in LESSONS}
prev_key = None
for s in STEPS:
    key = s["state"]
    no[s["lesson"]] += 1
    blocks = []
    for b in s["blocks"]:
        t, body = b
        if t == "fig":
            blocks.append({"t": "fig", "f": fig_data(body, key, prev_key if prev_key != key else None)})
        elif t == "ai":
            blocks.append({"t": "ai", "where": body["where"], "model": body["model"], "prompt": body["prompt"],
                           "reply": to_html(body["reply"]), "judge": to_html(body["judge"]) if body["judge"] else None,
                           "_md": body})
        else:
            txt = fill(body, key)
            blocks.append({"t": t, "h": to_html(txt), "_md": txt})
    data_steps.append({"id": s["id"], "lesson": s["lesson"], "title": s["title"], "no": no[s["lesson"]], "of": count[s["lesson"]], "blocks": blocks})
    if key != "blank":
        prev_key = key

page_steps = json.loads(json.dumps(data_steps))
for s in page_steps:
    for b in s["blocks"]:
        b.pop("_md", None)
DATA = {"lessons": {str(k): v for k, v in LESSONS.items()}, "steps": page_steps}
page = (HERE / "page.html").read_text(encoding="utf-8")
page = page.replace("/*FLOW_MONO*/", unit.flowsheet_svg(False)).replace("/*FLOW_COLOR*/", unit.flowsheet_svg(True))
page = page.replace("/*DATA*/", json.dumps(DATA, ensure_ascii=False).replace("</", "<\\/"))
(ROOT / "index.html").write_text(page, encoding="utf-8")
print("index.html", len(page) // 1024, "KB")

# ------------------------------------------------------------ 5. 材料和存档
MAT = ROOT / "材料"; SAVE = ROOT / "存档"; IMG = ROOT / "img"
for d in (MAT, SAVE, IMG):
    d.mkdir(exist_ok=True)
(MAT / "配管图.svg").write_text(unit.flowsheet_svg(False), encoding="utf-8")
(MAT / "配管图-涂色.svg").write_text(unit.flowsheet_svg(True), encoding="utf-8")
(MAT / "要求书.md").write_text("# 两路温水供给单元 要求书（教程用，虚构）\n\n" + "\n".join(f"{i + 1}. {t}" for i, t in enumerate(unit.REQUIREMENTS)) + "\n", encoding="utf-8")
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "IO表"
thin = Side(style="thin", color="A6A6A6")
for j, (h, w) in enumerate(zip(["No", "位号", "名称", "信号", "型式", "通道"], [6, 9, 24, 7, 14, 10])):
    c = ws.cell(1, j + 1, h); c.font = Font(name="Microsoft YaHei", bold=True); c.fill = PatternFill("solid", fgColor="D9E1F2")
    c.border = Border(left=thin, right=thin, top=thin, bottom=thin); c.alignment = Alignment(horizontal="center")
    ws.column_dimensions[chr(65 + j)].width = w
for i, r in enumerate(unit.raw_io()):
    for j, v in enumerate([i + 1] + r):
        c = ws.cell(2 + i, j + 1, v); c.font = Font(name="Microsoft YaHei"); c.border = Border(left=thin, right=thin, top=thin, bottom=thin)
ws.freeze_panes = "A2"
wb.save(MAT / "IO表.xlsx")
for f in SAVE.glob("*.xlsx"):
    f.unlink()
for name, key in (("00-空白工作簿", "blank"), ("00-完成", "0"), ("01-完成", "1-7"), ("02-完成", "2-7"), ("03-完成", "3-5"), ("04-完成", "4-11"), ("05-完成", "5-7"), ("06-完成", "6-6"), ("07-完成", "7-6"), ("08-完成", "8-6"),
                  ("09-完成", "9-8"), ("10-完成", "10-6"), ("11-完成", "11-6"), ("12-完成", "12-6"),
                  ("13-完成", "13-6"), ("14-完成", "14-6"), ("15-完成", "15-6"), ("16-完成", "16-6"),
                  ("17-完成", "17-5"), ("18-完成", "18-2"), ("19-完成", "19-2"), ("20-完成", "20-4"), ("21-完成", "21-4")):
    p = SAVE / f"{name}.xlsx"
    src, j = state_file(key)
    shutil.copy(src, p)
    print("存档", name, j["total_formulas"], "formulas, errors:", j.get("total_errors", 0))

# ------------------------------------------------------------ 6. 截图
from playwright.sync_api import sync_playwright
for f in IMG.glob("*.png"):
    f.unlink()
shots, cache = {}, {}
PAGE_H = hashlib.md5((HERE / "page.html").read_bytes() + unit.flowsheet_svg(True).encode()).hexdigest()
with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--disable-gpu", "--disable-background-networking", "--no-first-run"])
    pg = br.new_page(viewport={"width": 1400, "height": 900}, device_scale_factor=1.3)
    for i, s in enumerate(data_steps):
        loaded = False
        k = 0
        for b in s["blocks"]:
            if b["t"] != "fig":
                continue
            f = b["f"]
            js = json.dumps(f, ensure_ascii=False, sort_keys=True)
            ck = js if f["kind"] == "flow" else None
            if ck and ck in cache:
                shots[(i, k)] = cache[ck]
            else:
                name = f"{s['id']}-{k + 1}.png"
                pc = CACHE / (hashlib.md5((PAGE_H + js).encode()).hexdigest() + ".png")
                if not pc.exists():
                    if not loaded:
                        pg.goto(f"file://{ROOT / 'index.html'}?shot=1#{s['id']}", wait_until="load")
                        pg.evaluate("window.scrollTo(0,0)")
                        loaded = True
                    pg.locator(f"#f-{i}-{k}").screenshot(path=str(pc), timeout=30000)
                shutil.copy(pc, IMG / name)
                shots[(i, k)] = name
                if ck:
                    cache[ck] = name
            k += 1
    # 手机宽度整页截图，给自己检查用
    ph = br.new_page(viewport={"width": 390, "height": 800}, device_scale_factor=2)
    for sid in os.environ.get("PHONE", "17-2,18-3,19-4,20-0,21-3").split(","):
        ph.goto(f"file://{ROOT / 'index.html'}#{sid}", wait_until="load")
        ph.screenshot(path=str(TMP / f"phone_{sid}.png"), full_page=True, timeout=30000)
    errs = []
    ph.on("pageerror", lambda e: errs.append(str(e)))
    ph.goto(f"file://{ROOT / 'index.html'}", wait_until="load")
    for _ in range(len(data_steps) + 2):
        ph.click("#next", force=True) if not ph.is_disabled("#next") else None
    print("page errors:", errs, "| last step:", ph.inner_text("#n"))
    br.close()
shutil.copy(IMG / shots[(1, 0)], MAT / "配管图.png")
shutil.copy(IMG / shots[(2, 0)], MAT / "配管图-涂色.png")
print("images:", len(list(IMG.glob('*.png'))), "total KB:", sum(f.stat().st_size for f in IMG.glob('*.png')) // 1024, "| tmp:", TMP)

# ------------------------------------------------------------ 7. 分关文档
LAB = {"goal": "目标", "have": "手里有什么", "ask": "问自己", "do": "动手", "found": "发现", "fix": "改", "note": "记一笔", "tip": "提示"}
FILES = {0: "00-起点材料.md", 1: "01-对号涂色.md", 2: "02-描路径.md", 3: "03-找危险.md", 4: "04-IO表.md", 5: "05-传感器.md", 6: "06-积木.md", 7: "07-输出矩阵.md", 8: "08-步骤表.md",
         9: "09-状态表.md", 10: "10-上位接口.md", 11: "11-联锁.md", 12: "12-报警.md",
         13: "13-两路组合.md", 14: "14-恢复.md", 15: "15-故障对策.md", 16: "16-手动维护.md",
         17: "17-测试追溯.md", 18: "18-未决事项.md", 19: "19-总览清零.md", 20: "20-练习-加功能.md", 21: "21-练习-改需求.md"}
CAP = {"flow": "配管图", "checks": "检查点", "req": "要求书", "book": "工作簿里的页"}
for L, fn in FILES.items():
    out = [f"# {LESSONS[L]}", "", f"[教程目录](README.md)　·　想一步一步点着看：下载仓库后打开 `tutorial/index.html`", ""]
    for i, s in enumerate(data_steps):
        if s["lesson"] != L:
            continue
        out += [f"## 第 {s['no']} 步　{s['title']}", ""]
        k = 0
        for b in s["blocks"]:
            if b["t"] == "fig":
                f = b["f"]
                cap = f.get("cap") or CAP.get(f["kind"], "图")
                out += [f"![{cap}](img/{shots[(i, k)]})", ""]
                k += 1
            elif b["t"] == "ai":
                m = b["_md"]
                out += [f"**Copilot**（{m['where']} · {m['model']}）", "", "提示词：", "", "```", m["prompt"], "```", "", "它的回答（示意，不是实录）：", "", m["reply"], ""]
                if m["judge"]:
                    out += ["**你的判断**", "", m["judge"], ""]
            else:
                txt = b["_md"].replace("GUIDE/", "../")
                if b["t"] == "ask":
                    out += [f"> **问自己**　{txt}", ""]
                else:
                    out += [f"**{LAB[b['t']]}**", "", txt, ""]
        out += ["---", ""]
    (ROOT / fn).write_text("\n".join(out), encoding="utf-8")
    print(fn, len(out), "lines")

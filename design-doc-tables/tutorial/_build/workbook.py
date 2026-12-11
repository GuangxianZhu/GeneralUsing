# -*- coding: utf-8 -*-
"""按一个状态（各页的行数据）生成教程用的工作簿。"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter as CL

FN = "Microsoft YaHei"
F_BASE = Font(name=FN, size=10)
F_BOLD = Font(name=FN, size=10, bold=True)
F_TITLE = Font(name=FN, size=14, bold=True)
F_NOTE = Font(name=FN, size=9, color="595959")
F_CALC = Font(name=FN, size=10, color="404040")
FILL_HDR = PatternFill("solid", fgColor="D9E1F2")
FILL_HDRC = PatternFill("solid", fgColor="D0CECE")
FILL_CHK = PatternFill("solid", fgColor="EDEDED")
FILL_CALC = PatternFill("solid", fgColor="F2F2F2")
RED = PatternFill("solid", fgColor="FFC7CE"); RED_F = Font(name=FN, color="9C0006")
YEL = PatternFill("solid", fgColor="FFEB9C"); YEL_F = Font(name=FN, color="7F6000")
GRN = PatternFill("solid", fgColor="C6EFCE"); GRN_F = Font(name=FN, color="006100")
thin = Side(style="thin", color="A6A6A6")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)

IO_KEYS = ["tag", "name", "typ", "own", "opt", "kind", "sol", "share", "air", "pwr", "emo", "fb", "note"]
IO_HEAD = ["位号", "名称", "种类", "所属", "适用", "品名(型式)", "电磁阀/通道", "同SOL / 同阀体", "断气位置", "断电位置", "EMO位置", "开关反馈", "来源备注"]
IO_CALC = ["②有判定", "⑦有列", "⑧有列", "⑨有报警", "⑮有行"]
END = 300


def Q(x):
    return f'SUBSTITUTE(SUBSTITUTE({x},"?",""),"？","")'


def QCOUNT(rng):
    return f'SUMPRODUCT((LEFT({rng},1)="?")+(LEFT({rng},1)="？"))'


class Book:
    def __init__(self):
        self.wb = openpyxl.Workbook()
        self.checks = []
        self.first = True

    def sheet(self, name, title, note):
        ws = self.wb.active if self.first else self.wb.create_sheet(name)
        self.first = False
        ws.title = name
        ws["A1"] = title; ws["A1"].font = F_TITLE
        ws["A2"] = "检查点"; ws["A2"].font = F_BOLD; ws["A2"].fill = FILL_CHK
        ws["A3"] = "（自动）"; ws["A3"].font = F_NOTE; ws["A3"].fill = FILL_CHK
        if note:
            ws["A4"] = note; ws["A4"].font = F_NOTE
        ws.sheet_view.zoomScale = 100
        return ws

    def add_checks(self, ws, items):
        for i, (label, formula, kind) in enumerate(items):
            c = 2 + i
            h = ws.cell(row=2, column=c, value=label); h.font = F_BOLD; h.fill = FILL_CHK; h.alignment = CENTER; h.border = BOX
            v = ws.cell(row=3, column=c, value="=" + formula); v.font = F_BOLD; v.alignment = CENTER; v.border = BOX
            v.number_format = "0"
            ref = f"{CL(c)}3"
            bad_fill, bad_font = (RED, RED_F) if kind == "ng" else (YEL, YEL_F)
            ws.conditional_formatting.add(ref, FormulaRule(formula=[f"{ref}>0"], fill=bad_fill, font=bad_font))
            ws.conditional_formatting.add(ref, FormulaRule(formula=[f"{ref}=0"], fill=GRN, font=GRN_F))
            self.checks.append((ws.title, label, f"'{ws.title}'!{ref}", kind))
        ws.row_dimensions[2].height = 30


def header(ws, row, heads, widths, calc_from=None):
    for i, h in enumerate(heads):
        c = ws.cell(row=row, column=i + 1, value=h)
        c.font = F_BOLD; c.alignment = CENTER; c.border = BOX
        c.fill = FILL_HDRC if (calc_from and i + 1 >= calc_from) else FILL_HDR
    for i, w in enumerate(widths):
        ws.column_dimensions[CL(i + 1)].width = w
    ws.row_dimensions[row].height = 32


def put(ws, r, c, val, calc=False, center=False):
    cell = ws.cell(row=r, column=c, value=val)
    cell.font = F_CALC if calc else F_BASE
    cell.alignment = CENTER if center else WRAP
    cell.border = BOX
    if calc:
        cell.fill = FILL_CALC
    return cell


def cf_q(ws, rng, tl):
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'OR(LEFT({tl},1)="?",LEFT({tl},1)="？")'], fill=YEL, font=YEL_F))


def cf_flags(ws, rng, tl):
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{tl}="NG"'], fill=RED, font=RED_F))
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{tl}="OK"'], fill=GRN, font=GRN_F))


def build(state, path):
    B = Book()
    R = lambda c: f"${c}$6:${c}${END}"

    ov = B.sheet("总览", "两路温水供给单元  设计表（教程用）", None)

    # ---- 资料清单
    ws = B.sheet("资料清单", "资料清单", "拿到的每份资料登记一行。抄出来的内容都带上资料编号。")
    header(ws, 5, ["编号", "文件名", "版本 / 日期", "类型", "里面有什么", "用来做哪张表", "抄了吗", "核对了吗"], [7, 22, 12, 8, 30, 14, 8, 8])
    rows = state.get("sources", [])
    for i in range(max(len(rows), 0) + 15):
        row = rows[i] if i < len(rows) else [None] * 8
        for j, v in enumerate(row):
            put(ws, 6 + i, j + 1, v, center=(j in (0, 3, 6, 7)))
    B.add_checks(ws, [("未核对", 'SUMPRODUCT(($A$6:$A$60<>"")*($H$6:$H$60<>"是")*($H$6:$H$60<>"不用"))', "todo")])
    ws.freeze_panes = "A6"

    # ---- 停车场
    ws = B.sheet("停车场", "停车场", "做着一张表时冒出来的、属于别的表的想法，先记在这里，做完手上的再处理。")
    header(ws, 5, ["内容", "去哪张表", "处理了吗"], [70, 12, 10])
    rows = state.get("parking", [])
    for i in range(len(rows) + 30):
        row = rows[i] if i < len(rows) else [None] * 3
        for j, v in enumerate(row):
            put(ws, 6 + i, j + 1, v, center=(j > 0))
    B.add_checks(ws, [("未处理", 'SUMPRODUCT(($A$6:$A$200<>"")*($C$6:$C$200<>"是"))', "todo")])
    ws.freeze_panes = "A6"

    # ---- ① IO表
    ws = B.sheet("①IO表", "① IO表",
                 "DO 行必须填 断气 / 断电 / EMO 位置和开关反馈（没有反馈写「无」）。第2路的位号 = 第1路位号把末尾 A 换成 B，灰底的对账列按第1路去查。")
    header(ws, 5, IO_HEAD + IO_CALC, [9, 22, 7, 8, 7, 14, 12, 16, 16, 12, 12, 16, 34, 9, 8, 8, 9, 8], calc_from=14)
    io = state.get("io", [])
    for i in range(len(io) + 40):
        r = 6 + i
        row = io[i] if i < len(io) else {}
        for j, k in enumerate(IO_KEYS):
            put(ws, r, j + 1, row.get(k) or None, center=(j in (2, 3, 4)))
        base = f'IF(RIGHT($A{r},1)="B",LEFT($A{r},LEN($A{r})-1)&"A",$A{r})'
        typ = Q(f"$C{r}")
        io_like = f'OR({typ}="DI",{typ}="AI")'
        put(ws, r, 14, f'=IF($A{r}="","",IF({io_like},IF(COUNTIF(\'②传感器判定\'!$A$6:$A$300,{base})>0,"OK","NG"),"—"))', calc=True, center=True)
        put(ws, r, 15, f'=IF($A{r}="","",IF({typ}="DO",IF(COUNTIF(\'⑦输出矩阵\'!$C$5:$Z$5,"*"&{base}&"*")>0,"OK","NG"),"—"))', calc=True, center=True)
        put(ws, r, 16, f'=IF($A{r}="","",IF({typ}="DO",IF(COUNTIF(\'⑧联锁CE\'!$C$5:$Z$5,"*"&{base}&"*")>0,"OK","NG"),"—"))', calc=True, center=True)
        put(ws, r, 17, f'=IF($A{r}="","",IF({io_like},IF(COUNTIF(\'⑨报警表\'!$D$6:$D$300,"*"&{base}&"*")>0,"OK","NG"),"—"))', calc=True, center=True)
        put(ws, r, 18, f'=IF($A{r}="","",IF({typ}="DO",IF(COUNTIF(\'⑮手动维护\'!$A$6:$A$100,"*"&{base}&"*")>0,"OK","NG"),"—"))', calc=True, center=True)
    B.add_checks(ws, [
        ("必填空格", f'SUMPRODUCT(({R("A")}<>"")*(({R("C")}="")+({R("D")}="")+({R("E")}="")))+SUMPRODUCT(({Q(R("C"))}="DO")*(({R("I")}="")+({R("J")}="")+({R("K")}="")+({R("L")}="")))', "ng"),
        ("待确认(?)", QCOUNT(f"$B$6:$M${END}"), "todo"),
        ("对账NG", f'COUNTIF($N$6:$R${END},"NG")', "ng"),
        ("位号重复", f'SUMPRODUCT(({R("A")}<>"")*(COUNTIF({R("A")},{R("A")})>1))', "ng"),
    ])
    ws.conditional_formatting.add(f"C6:E{END}", FormulaRule(formula=['AND($A6<>"",LEN(TRIM(C6))=0)'], fill=RED, font=RED_F))
    ws.conditional_formatting.add(f"I6:L{END}", FormulaRule(formula=[f'AND({Q("$C6")}="DO",LEN(TRIM(I6))=0)'], fill=RED, font=RED_F))
    ws.conditional_formatting.add(f"A6:A{END}", FormulaRule(formula=[f'AND($A6<>"",COUNTIF($A$6:$A${END},$A6)>1)'], fill=RED, font=RED_F))
    cf_q(ws, f"B6:M{END}", "B6")
    cf_flags(ws, f"N6:R{END}", "N6")
    ws.freeze_panes = "C6"

    # ---- 还没做的页：只有表头
    def skeleton(name, title, lesson, heads, widths):
        s = B.sheet(name, title, f"这一页在第 {lesson} 关做。现在是空的，所以 ① 里对应的对账列显示 NG。")
        header(s, 5, heads, widths)
        s.freeze_panes = "A6"
        return s
    skeleton("②传感器判定", "② 传感器判定表", 5,
             ["位号", "名称", "信号", "滤波/判定延时", "ON条件/上限", "OFF条件/下限", "回差", "断线判定方法", "断线时视为", "合理性检查", "主报警号"],
             [9, 24, 7, 16, 14, 14, 8, 16, 12, 20, 10])
    skeleton("⑦输出矩阵", "⑦ 输出矩阵", 7, ["功能-步号", "积木"], [16, 10])
    skeleton("⑧联锁CE", "⑧ 联锁因果矩阵", 11, ["原因", "相关位号"], [20, 16])
    skeleton("⑨报警表", "⑨ 报警表", 12,
             ["报警号", "名称", "检测条件", "相关位号", "判定延时", "等级", "影响范围", "复位方式"], [8, 18, 26, 16, 16, 6, 8, 10])
    skeleton("⑮手动维护", "⑮ 手动/维护表", 16,
             ["输出", "维护时可手动", "手动时仍有效的联锁(不可绕过)", "另一路自动运行中可否操作", "备注"], [14, 14, 32, 26, 24])

    # ---- ⑰ 未决事项
    ws = B.sheet("⑰未决事项", "⑰ 未决事项表",
                 "每条都要有负责人和「定之前按什么做」的默认值。定了就把状态改成「已决」，决定内容写在 H 列。")
    header(ws, 5, ["No", "内容", "影响的表", "负责人", "期限", "默认（定之前按此）", "状态", "决定内容"], [6, 44, 9, 9, 11, 40, 7, 30])
    rows = state.get("open", [])
    for i in range(len(rows) + 30):
        row = rows[i] if i < len(rows) else [None] * 8
        for j, v in enumerate(row):
            put(ws, 6 + i, j + 1, v, center=(j in (0, 2, 3, 4, 6)))
    B.add_checks(ws, [
        ("缺默认或负责人", 'SUMPRODUCT(($G$6:$G$200="未决")*(($F$6:$F$200="")+($D$6:$D$200="")))', "ng"),
        ("未决条数", 'COUNTIF($G$6:$G$200,"未决")', "todo"),
    ])
    ws.conditional_formatting.add("D6:D200", FormulaRule(formula=['AND($G6="未决",LEN(TRIM(D6))=0)'], fill=RED, font=RED_F))
    ws.conditional_formatting.add("F6:F200", FormulaRule(formula=['AND($G6="未决",LEN(TRIM(F6))=0)'], fill=RED, font=RED_F))
    ws.conditional_formatting.add("G6:G200", FormulaRule(formula=['G6="已决"'], fill=GRN, font=GRN_F))
    ws.freeze_panes = "B6"

    # ---- 总览
    ws = ov
    for a in ("A2", "A3"):
        ws[a] = None; ws[a].fill = PatternFill()
    ws["A3"] = "每一页第 3 行的检查点都汇总在这里。先看这一页，再决定今天做哪张表。"; ws["A3"].font = F_NOTE
    legend = [("红底", "必填但还空着；或者位号重复", RED, RED_F),
              ("黄底", "「?」开头：还没确认的值。确认后删掉「?」", YEL, YEL_F),
              ("NG", "和别的表对不上（灰底列是公式，不用填）", RED, RED_F),
              ("灰底", "自动计算的列", FILL_CALC, F_CALC)]
    ws["A5"] = "颜色"; ws["A5"].font = F_BOLD
    for i, (k, d, fl, fo) in enumerate(legend):
        c = ws.cell(row=6 + i, column=1, value=k); c.fill = fl; c.font = fo; c.alignment = CENTER; c.border = BOX
        ws.cell(row=6 + i, column=2, value=d).font = F_BASE
    hr = 6 + len(legend) + 1
    header(ws, hr, ["页", "检查点", "数", "判定"], [14, 46, 8, 10])
    r = hr + 1
    first = r
    for (sh, label, ref, kind) in B.checks:
        c = put(ws, r, 1, sh); c.hyperlink = f"#'{sh}'!A1"; c.font = Font(name=FN, size=10, color="0563C1", underline="single")
        put(ws, r, 2, label)
        put(ws, r, 3, "=" + ref, calc=True, center=True)
        put(ws, r, 4, f'=IF(C{r}=0,"OK","{"NG" if kind == "ng" else "待确认"}")', calc=True, center=True)
        r += 1
    last = r - 1
    D = f"D{first}:D{last}"
    ws.conditional_formatting.add(D, FormulaRule(formula=[f'D{first}="NG"'], fill=RED, font=RED_F))
    ws.conditional_formatting.add(D, FormulaRule(formula=[f'D{first}="待确认"'], fill=YEL, font=YEL_F))
    ws.conditional_formatting.add(D, FormulaRule(formula=[f'D{first}="OK"'], fill=GRN, font=GRN_F))
    r += 1
    DA = f"$D${first}:$D${last}"
    for lab, f in [("NG 项", f'=COUNTIF({DA},"NG")'), ("待确认项", f'=COUNTIF({DA},"待确认")')]:
        put(ws, r, 2, lab).font = F_BOLD
        put(ws, r, 3, f, calc=True, center=True)
        r += 1
    ws.freeze_panes = f"A{hr + 1}"
    B.wb.save(path)
    return [(sh, label) for (sh, label, _, _) in B.checks]


def read_back(path, n_io):
    """读重算后的检查点数值和 ① 的对账列。"""
    wb = openpyxl.load_workbook(path, data_only=True)
    out = {}
    for ws in wb.worksheets:
        d = {}
        c = 2
        while ws.cell(2, c).value:
            d[ws.cell(2, c).value] = ws.cell(3, c).value
            c += 1
        if d:
            out[ws.title] = d
    ws = wb["①IO表"]
    recon = [[ws.cell(6 + i, c).value for c in range(14, 19)] for i in range(n_io)]
    return out, recon

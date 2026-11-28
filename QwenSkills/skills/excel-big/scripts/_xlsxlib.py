# -*- coding: utf-8 -*-
"""不装任何库、不开 Excel，直接读 .xlsx / .xlsm（本质是 zip 里的 XML）。逐行流式读取，大文件也不会把内存撑爆。

读得到：工作表名、共享字符串、行内字符串、数字、布尔、公式的缓存结果、日期（按单元格格式判断）、合并单元格。
读不到：.xls（老的二进制格式）、.xlsb；公式本身不重算（用 Excel 最后一次保存时的结果）。
"""
import datetime
import os
import re
import zipfile
import xml.etree.ElementTree as ET

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PNS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
DATE_IDS = set(range(14, 23)) | {45, 46, 47}


class XlsxError(Exception):
    pass


def col_index(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n                                   # A=1


def col_letter(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def split_ref(ref):
    m = re.match(r"([A-Za-z]+)(\d+)", ref)
    return col_index(m.group(1)), int(m.group(2))


class Book:
    def __init__(self, path):
        low = path.lower()
        if low.endswith(".xls"):
            raise XlsxError("%s 是老的 .xls 格式，读不了。用 Excel 打开后「另存为」.xlsx 再试。" % path)
        if low.endswith(".xlsb"):
            raise XlsxError("%s 是 .xlsb（二进制工作簿），读不了。用 Excel 另存为 .xlsx 再试。" % path)
        if not os.path.isfile(path):
            raise XlsxError("文件不存在：%s" % path)
        try:
            self.z = zipfile.ZipFile(path)
        except zipfile.BadZipFile:
            raise XlsxError("%s 不是有效的 xlsx（可能是 .xls 改了扩展名，或者文件损坏 / 加了密码）" % path)
        self.path = path
        self._strings = None
        self._load_workbook()
        self._load_styles()

    def _xml(self, name):
        try:
            return ET.fromstring(self.z.read(name))
        except KeyError:
            return None

    def _load_workbook(self):
        wb = self._xml("xl/workbook.xml")
        if wb is None:
            raise XlsxError("%s 里没有 xl/workbook.xml，不是 Excel 文件" % self.path)
        pr = wb.find(NS + "workbookPr")
        self.date1904 = pr is not None and pr.get("date1904") in ("1", "true")
        rels = {}
        rx = self._xml("xl/_rels/workbook.xml.rels")
        for r in (rx if rx is not None else []):
            t = r.get("Target", "")
            t = t.lstrip("/") if t.startswith("/") else "xl/" + t
            rels[r.get("Id")] = os.path.normpath(t).replace("\\", "/")
        self.sheets = []                       # [(名字, zip 内路径, 状态)]
        for s in wb.iter(NS + "sheet"):
            rid = s.get(RNS + "id")
            self.sheets.append((s.get("name"), rels.get(rid), s.get("state") or "visible"))

    def _load_styles(self):
        st = self._xml("xl/styles.xml")
        self.date_styles = set()
        if st is None:
            return
        custom = {}
        nf = st.find(NS + "numFmts")
        for f in (nf if nf is not None else []):
            code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", f.get("formatCode", "")).lower()
            custom[int(f.get("numFmtId"))] = bool(re.search(r"[ymdhs]", code)) and "general" not in code
        xfs = st.find(NS + "cellXfs")
        for i, xf in enumerate(xfs if xfs is not None else []):
            fid = int(xf.get("numFmtId", "0"))
            if fid in DATE_IDS or custom.get(fid):
                self.date_styles.add(i)

    @property
    def strings(self):
        if self._strings is None:
            self._strings = []
            try:
                f = self.z.open("xl/sharedStrings.xml")
            except KeyError:
                return self._strings
            for ev, el in ET.iterparse(f):
                if el.tag == NS + "si":
                    self._strings.append("".join(t.text or "" for t in el.iter(NS + "t")))
                    el.clear()
        return self._strings

    def sheet(self, key=None):
        """按名字或序号（从 1 开始）找工作表，返回 (名字, 路径)。"""
        if not self.sheets:
            raise XlsxError("这个文件里没有工作表")
        if key in (None, ""):
            return self.sheets[0][:2]
        if str(key).isdigit() and not any(n == str(key) for n, _, _ in self.sheets):
            i = int(key)
            if 1 <= i <= len(self.sheets):
                return self.sheets[i - 1][:2]
        for n, p, _ in self.sheets:
            if n == key:
                return n, p
        for n, p, _ in self.sheets:
            if n.strip().lower() == str(key).strip().lower():
                return n, p
        raise XlsxError("没有叫「%s」的工作表。有：%s" % (key, "、".join(n for n, _, _ in self.sheets)))

    def to_date(self, x):
        base = datetime.datetime(1904, 1, 1) if self.date1904 else datetime.datetime(1899, 12, 30)
        d = base + datetime.timedelta(days=x)
        if d.hour == d.minute == d.second == 0 and abs(x - round(x)) < 1e-9:
            return d.strftime("%Y-%m-%d")
        if x < 1:
            return d.strftime("%H:%M:%S")
        return d.strftime("%Y-%m-%d %H:%M:%S")

    def rows(self, key=None, limit=None):
        """逐行产出 (行号, {列号: 值})。值是 str / int / float / bool；日期转成 'YYYY-MM-DD' 文字；空单元格不出现。"""
        name, path = self.sheet(key)
        try:
            f = self.z.open(path)
        except KeyError:
            raise XlsxError("工作表「%s」的数据找不到（%s）" % (name, path))
        n = 0
        rnum = 0
        for ev, el in ET.iterparse(f):
            if el.tag != NS + "row":
                continue
            rnum = int(el.get("r") or rnum + 1)
            vals = {}
            ci = 0
            for c in el.iter(NS + "c"):
                ref = c.get("r")
                ci = split_ref(ref)[0] if ref else ci + 1
                t = c.get("t", "n")
                v = c.find(NS + "v")
                if t == "inlineStr":
                    is_ = c.find(NS + "is")
                    val = "".join(x.text or "" for x in is_.iter(NS + "t")) if is_ is not None else ""
                elif v is None or v.text is None:
                    continue
                elif t == "s":
                    i = int(v.text)
                    val = self.strings[i] if i < len(self.strings) else ""
                elif t == "b":
                    val = v.text == "1"
                elif t in ("str", "e"):
                    val = v.text
                else:
                    try:
                        x = float(v.text)
                    except ValueError:
                        val = v.text
                    else:
                        if int(c.get("s", "0")) in self.date_styles:
                            val = self.to_date(x)
                        else:
                            val = int(x) if x.is_integer() and abs(x) < 1e15 else x
                if val != "":
                    vals[ci] = val
            el.clear()
            yield rnum, vals
            n += 1
            if limit and n >= limit:
                return

    def dimension_and_merges(self, key=None):
        """扫一遍工作表 XML：dimension 写的范围、合并单元格列表（不解析单元格，比 rows 快）。"""
        name, path = self.sheet(key)
        dim, merges = None, []
        for ev, el in ET.iterparse(self.z.open(path)):
            if el.tag == NS + "dimension":
                dim = el.get("ref")
            elif el.tag == NS + "mergeCell":
                merges.append(el.get("ref"))
            elif el.tag == NS + "row":
                el.clear()
        return dim, merges


def fmt(v):
    if isinstance(v, float):
        return ("%.6f" % v).rstrip("0").rstrip(".")
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    return str(v)


def guess_header(rows):
    """在前几行里找表头：文字格最多、而且下面一行有数据的那一行。rows 是 [(行号, {列: 值})]。"""
    best, score = None, 0
    for i, (r, vals) in enumerate(rows[:20]):
        texts = sum(1 for v in vals.values() if isinstance(v, str) and not re.fullmatch(r"[\d.\-/: ]+", v))
        nxt = rows[i + 1][1] if i + 1 < len(rows) else {}
        s = texts * 2 + (1 if nxt else 0) - (1 if len(vals) <= 1 else 0)
        if texts >= 2 and s > score:
            best, score = r, s
    return best


def header_map(vals, fill_blank=True):
    """{列号: 列名}。空表头用列字母代替，重名的加 _2。"""
    names, seen = {}, {}
    for ci in sorted(vals):
        n = " ".join(fmt(vals[ci]).split())
        seen[n] = seen.get(n, 0) + 1
        names[ci] = n if seen[n] == 1 else "%s_%d" % (n, seen[n])
    return names


def num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def records(book, key=None, header=None):
    """逐条产出 (行号, {列名: 值})。header：表头行号；不给就自动猜。返回值第一项是列名列表。"""
    it = book.rows(key)
    buf = []
    if header is None:
        for _ in range(25):
            try:
                buf.append(next(it))
            except StopIteration:
                break
        header = guess_header(buf) or (buf[0][0] if buf else 1)
    names = None
    head_vals = None

    def gen():
        nonlocal names, head_vals
        import itertools
        for r, vals in itertools.chain(buf, it):
            if r < header:
                continue
            if r == header:
                head_vals = vals
                names = header_map(vals)
                continue
            if names is None or not vals:
                continue
            yield r, {names.get(c, col_letter(c)): v for c, v in vals.items()}
    g = gen()
    first = next(g, None)                                  # 先走到表头，拿到列名
    cols = list(names.values()) if names else []

    def all_rows():
        if first is not None:
            yield first
        yield from g
    return header, cols, all_rows()


def make_filter(expr, cols):
    """列名=值、列名!=值、列名>数字、列名>=数字、列名~包含、列名^开头。"""
    m = re.match(r"^\s*(.+?)\s*(>=|<=|!=|=|>|<|~|\^)\s*(.*)$", expr)
    if not m:
        raise XlsxError("--where 写法不对：%r。写成 列名=值、列名>数字、列名~包含的文字、列名^开头的文字" % expr)
    col, op, val = m.groups()
    if col not in cols:
        near = [c for c in cols if col.lower() in c.lower()]
        raise XlsxError("--where 里的列名「%s」不存在。%s有：%s" % (col, "你是不是想要：%s。" % "、".join(near[:3]) if near else "", "、".join(cols[:40])))

    def f(rec):
        v = rec.get(col, "")
        s = fmt(v)
        if op == "~":
            return val.lower() in s.lower()
        if op == "^":
            return s.lower().startswith(val.lower())
        if op in ("=", "!="):
            same = s.strip() == val.strip() or (num(v) is not None and num(val) is not None and num(v) == num(val))
            return same if op == "=" else not same
        a, b = num(v), num(val)
        if a is None or b is None:
            if re.fullmatch(r"\d{4}-\d\d-\d\d.*", s) and re.fullmatch(r"\d{4}-\d\d-\d\d.*", val):
                a, b = s, val                      # 日期按文字比较
            else:
                return False
        return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
    return f

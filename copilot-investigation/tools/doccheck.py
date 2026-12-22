# -*- coding: utf-8 -*-
"""设计书和参数表 / IO 表的对照检查。

只用 Python 标准库(3.8 以上),不需要 pip install。输入文件只读。

    python tools/doccheck.py 资料文件夹 -o work/任务名
    python tools/doccheck.py 资料文件夹 -o work/任务名 --diff 旧版.docx 新版.docx

输出:
    00_概要.md        读了哪些文件、跳过了哪些、识别出多少对象
    01_text/          每个文件的纯文本,每行带位置
    02_对象.csv       从表里识别出的位号、名称、地址、数值
    03_变更候选.md    变更点,以及表里对应的行
    04_数值候选.md    同一个对象在不同地方数值对不上的
    05_表里没有.md    设计书里出现、表里没有的位号
"""
import argparse
import csv
import datetime
import difflib
import json
import os
import re
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from collections import OrderedDict, defaultdict

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
S = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
MC = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'
XDR = '{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}'

# 表头的写法跟这里对不上时,在任务文件夹放一个 doccheck.json 补充,不用改脚本
DEFAULT_CONFIG = {
    'id_headers': ['記号', '位号', '符号', 'タグ', 'tag', 'シンボル', 'symbol', '信号名', '変数名',
                   '機器番号', '機器no', 'パラメータid', 'パラメータ名', 'パラメータno', '编号', '編号', '参数名', '参数编号'],
    'name_headers': ['名称', '項目', '品名', '信号名称', '機器名', '機能', '日本語名', 'name', '名前', '参数名称', '说明', '説明'],
    'addr_headers': ['アドレス', '番地', 'address', '地址', 'io番号', '入出力番号', '接点番号', 'チャンネル'],
    'unit_headers': ['単位', '单位', 'unit'],
    'value_headers': ['初期値', '設定値', '標準値', '既定値', 'デフォルト', 'default', '初始值', '设定值', '默认值', '現在値',
                      '上限', '下限', '最大', '最小', 'max', 'min', '範囲', '范围', '値', '值'],
    'alias': {},
    'ignore_names': ['予備', '备用', '空き', 'なし', '共通', 'その他'],
}

UNITS = {}


def _unit(dim, factor, *names):
    for n in names:
        UNITS[n.lower()] = (dim, factor)


_unit('温度', 1, '°C', '度', 'degC')
_unit('时间', 0.001, 'ms', 'msec', 'ミリ秒', '毫秒')
_unit('时间', 1, 's', 'sec', 'secs', '秒', '秒間', 'second', 'seconds')
_unit('时间', 60, 'min', '分', '分間', '分钟', 'minute', 'minutes')
_unit('时间', 3600, 'h', 'hr', 'hour', 'hours', '時間', '小时')
_unit('流量', 1, 'L/min', 'LPM', 'l/分', 'L/m')
_unit('流量', 0.001, 'mL/min', 'cc/min', 'ml/分')
_unit('流量', 1000 / 60.0, 'm^3/h', 'm3/h')
_unit('压力', 1, 'kPa')
_unit('压力', 1000, 'MPa')
_unit('压力', 0.001, 'Pa')
_unit('压力', 100, 'bar')
_unit('长度', 1, 'mm')
_unit('长度', 10, 'cm')
_unit('长度', 0.001, 'μm', 'um')
_unit('容积', 1, 'L', 'リットル')
_unit('容积', 0.001, 'mL', 'cc')
_unit('浓度', 1, 'wt%', 'vol%', 'mass%')
_unit('比例', 1, '%')
_unit('ppm', 1, 'ppm')
_unit('电阻率', 1, 'MΩ·cm', 'MΩ・cm', 'MΩcm', 'MΩ.cm')
_unit('转速', 1, 'rpm', 'r/min', 'min^-1')
_unit('频率', 1, 'Hz')
_unit('频率', 1000, 'kHz')
_unit('电压', 1, 'V')
_unit('电流', 1, 'A')
_unit('电流', 0.001, 'mA')
_unit('功率', 1, 'W')
_unit('功率', 1000, 'kW')
_unit('次数', 1, '回', '次')
_unit('片数', 1, '枚')

NUM = r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?'
UNIT_RE = '|'.join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
RANGE_RE = re.compile(r'(?<![A-Za-z0-9_.])(%s)\s*(?:%s)?\s*(?:~|から|-)\s*(%s)\s*(%s)(?![A-Za-z])' % (NUM, UNIT_RE, NUM, UNIT_RE), re.I)
MINSEC_RE = re.compile(r'(?<![A-Za-z0-9_.])(\d+)\s*(?:分|min)\s*(\d+)\s*(?:秒|sec|s)(?![A-Za-z])', re.I)
VALUE_RE = re.compile(r'(±?)(?<![A-Za-z0-9_.])(%s)\s*(%s)(?![A-Za-z])' % (NUM, UNIT_RE), re.I)
ID_RE = re.compile(r'(?<![A-Za-z0-9_])([A-Za-z]{1,8})[-_]?\d{1,6}[A-Za-z]?(?![A-Za-z0-9_])')
TOKEN_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_\-./]*')
ARROW_RE = re.compile(r'(?:→|⇒|->|=>|➡)')

REV_BODY = re.compile(r'変更内容|改訂内容|改定内容|修正内容|変更点|改訂事項|変更箇所|修订内容|修改内容|变更内容|内容|記事|description', re.I)
REV_META = re.compile(r'改訂|改定|版数|^版$|^版番|rev|ver|修订|版本|日付|年月日|date|日期|変更日', re.I)

CIRCLED = {c: '(%d)' % (i + 1) for i, c in enumerate('①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳')}
PRE_MAP = dict(CIRCLED)
PRE_MAP.update({'²': '^2', '³': '^3', '¹': '^1', '⁻': '^-', '〜': '~', '‐': '-', '‑': '-', '–': '-', '—': '-',
                '−': '-', 'ℓ': 'L', '\u3000': ' ', '\xa0': ' '})
PRE_TABLE = str.maketrans(PRE_MAP)


def norm(s):
    s = unicodedata.normalize('NFKC', (s or '').translate(PRE_TABLE))
    return re.sub(r'\s+', ' ', s.replace('°c', '°C')).strip()


def key(s):
    """比较用:去空格、统一大小写"""
    return re.sub(r'\s+', '', norm(s)).lower()


class Line(object):
    __slots__ = ('loc', 'text', 'struck', 'red', 'ins', 'dele', 'is_row')

    def __init__(self, loc, text, struck='', red='', ins='', dele='', is_row=False):
        self.loc, self.text, self.struck, self.red = loc, text, struck, red
        self.ins, self.dele, self.is_row = ins, dele, is_row


class Doc(object):
    def __init__(self, name, path):
        self.name, self.path = name, path
        self.lines, self.tables, self.notes = [], [], []
        self.kind = os.path.splitext(path)[1].lower().lstrip('.')


class Table(object):
    """rows: [(位置, [单元格文字])]"""

    def __init__(self, name):
        self.name, self.rows = name, []


# ---------------------------------------------------------------- docx

def _on(el):
    return el is not None and el.get(W + 'val', 'true').lower() not in ('0', 'false', 'none', 'off')


def _is_red(hexv):
    if not hexv or len(hexv) < 6:
        return False
    try:
        r, g, b = (int(hexv[-6:][i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return False
    return r >= 0xC0 and g <= 0x50 and b <= 0x50


def _para(p, boxes):
    """一个段落 -> (正文, 取消线, 红字, 插入, 删除)。文本框里的段落放进 boxes"""
    out = {'t': [], 's': [], 'r': [], 'i': [], 'd': []}

    def walk(el, ins, dele, flags):
        tag = el.tag
        if tag == MC + 'Fallback' or tag in (W + 'pPr', W + 'moveFrom'):
            return
        if tag == W + 'txbxContent':
            boxes.append(el)
            return
        if tag == W + 'ins' or tag == W + 'moveTo':
            ins = True
        elif tag == W + 'del':
            dele = True
        elif tag == W + 'r':
            pr = el.find(W + 'rPr')
            st = red = False
            if pr is not None:
                if _on(pr.find(W + 'vanish')):
                    return
                st = _on(pr.find(W + 'strike')) or _on(pr.find(W + 'dstrike'))
                c = pr.find(W + 'color')
                red = c is not None and _is_red(c.get(W + 'val'))
            flags = (st, red)
        text = None
        if tag in (W + 't', W + 'delText'):
            text = el.text or ''
        elif tag == W + 'tab':
            text = ' '
        elif tag in (W + 'br', W + 'cr'):
            text = ' '
        elif tag == W + 'noBreakHyphen':
            text = '-'
        elif tag == W + 'sym':
            text = '□'
        if text is not None:
            if dele or tag == W + 'delText':
                out['d'].append(text)
            elif flags[0]:
                out['s'].append(text)
            else:
                out['t'].append(text)
                if flags[1]:
                    out['r'].append(text)
                if ins:
                    out['i'].append(text)
            return
        for ch in el:
            walk(ch, ins, dele, flags)

    walk(p, False, False, (False, False))
    return [norm(''.join(out[k])) for k in 'tsrid']


def read_docx(path, name):
    doc = Doc(name, path)
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        styles = {}
        if 'word/styles.xml' in names:
            for st in ET.fromstring(z.read('word/styles.xml')).iter(W + 'style'):
                n = st.find(W + 'name')
                if n is not None:
                    styles[st.get(W + 'styleId')] = n.get(W + 'val', '')
        state = {'p': 0, 't': 0, 'head': ''}

        def loc(extra=''):
            h = state['head']
            return (('「%s」 ' % h[:30]) if h else '') + extra

        def emit(p, where):
            boxes = []
            t, s, r, i, d = _para(p, boxes)
            if t or s or i or d:
                ps = p.find(W + 'pPr/' + W + 'pStyle')
                sname = styles.get(ps.get(W + 'val'), '') if ps is not None else ''
                if t and re.match(r'(heading|見出し|标题)\s*\d', sname, re.I):
                    state['head'] = t
                doc.lines.append(Line(where, t, s, r, i, d))
            for b in boxes:
                block(b, '文本框 ')

        def table(tbl):
            state['t'] += 1
            tno = state['t']
            tb = Table('表%d' % tno)
            above = {}
            rows = [x for x in tbl if x.tag == W + 'tr'] or list(tbl.iter(W + 'tr'))
            for ri, tr in enumerate(rows, 1):
                if tr.find(W + 'trPr/' + W + 'del') is not None:
                    dt = norm(' | '.join(''.join(x.text or '' for x in tc.iter() if x.tag in (W + 't', W + 'delText'))
                                         for tc in tr.iter(W + 'tc')))
                    doc.lines.append(Line(loc('表%d 行%d' % (tno, ri)), '', dele=dt, is_row=True))
                    continue
                cells, col, acc = [], 0, [[], [], [], []]
                tcs = []
                for ch in tr:
                    if ch.tag == W + 'tc':
                        tcs.append(ch)
                    elif ch.tag == W + 'sdt':
                        tcs.extend(ch.iter(W + 'tc'))
                for tc in tcs:
                    span = tc.find(W + 'tcPr/' + W + 'gridSpan')
                    span = int(span.get(W + 'val', '1')) if span is not None else 1
                    vm = tc.find(W + 'tcPr/' + W + 'vMerge')
                    parts = []
                    for sub in tc:
                        if sub.tag == W + 'p':
                            boxes = []
                            vals = _para(sub, boxes)
                            if vals[0]:
                                parts.append(vals[0])
                            for k in range(4):
                                if vals[k + 1]:
                                    acc[k].append(vals[k + 1])
                            for b in boxes:
                                block(b, '文本框 ')
                        elif sub.tag == W + 'tbl':
                            table(sub)
                        elif sub.tag == W + 'sdt':
                            parts.append(norm(''.join(x.text or '' for x in sub.iter(W + 't'))))
                    text = ' '.join(parts)
                    if vm is not None and vm.get(W + 'val') != 'restart' and not text:
                        text = above.get(col, '')
                    for k in range(span):
                        cells.append(text if k == 0 else '')
                        above[col + k] = text if k == 0 else ''
                    col += span
                where = loc('表%d 行%d' % (tno, ri))
                if any(cells) or any(acc):
                    tb.rows.append((where, cells))
                    doc.lines.append(Line(where, ' | '.join(cells), *[' '.join(a) for a in acc], is_row=True))
            doc.tables.append(tb)

        def block(parent, prefix=''):
            for el in parent:
                if el.tag == W + 'p':
                    state['p'] += 1
                    emit(el, loc('%s段%d' % (prefix, state['p'])))
                elif el.tag == W + 'tbl':
                    table(el)
                elif el.tag == W + 'sdt':
                    c = el.find(W + 'sdtContent')
                    if c is not None:
                        block(c, prefix)
                elif el.tag in (W + 'ins', W + 'customXml', W + 'moveTo'):
                    block(el, prefix)

        block(ET.fromstring(z.read('word/document.xml')).find(W + 'body'))
        for part, label in (('header', '页眉'), ('footer', '页脚'), ('footnotes', '脚注'), ('endnotes', '尾注'), ('comments', '批注')):
            seen = set()
            for n in sorted(names):
                if re.match(r'word/%s\d*\.xml$' % part, n):
                    for p in ET.fromstring(z.read(n)).iter(W + 'p'):
                        t = _para(p, [])[0]
                        if t and t not in seen:
                            seen.add(t)
                            doc.lines.append(Line(label, t))
    return doc


# ---------------------------------------------------------------- xlsx

def _col(ref):
    n = 0
    for ch in ref:
        if ch.isalpha():
            n = n * 26 + ord(ch.upper()) - 64
        else:
            break
    return n


def _colname(n):
    s = ''
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _rich(el):
    """共享字符串 -> (正文, 取消线, 红字)"""
    t, s, r = [], [], []
    runs = el.findall(S + 'r')
    if not runs:
        return norm(''.join(x.text or '' for x in el.findall(S + 't'))), '', ''
    for run in runs:
        txt = ''.join(x.text or '' for x in run.findall(S + 't'))
        pr = run.find(S + 'rPr')
        st = red = False
        if pr is not None:
            k = pr.find(S + 'strike')
            st = k is not None and k.get('val', '1') not in ('0', 'false')
            c = pr.find(S + 'color')
            red = c is not None and _is_red(c.get('rgb'))
        (s if st else t).append(txt)
        if red and not st:
            r.append(txt)
    return norm(''.join(t)), norm(''.join(s)), norm(''.join(r))


def _date(v, date1904):
    base = datetime.datetime(1904, 1, 1) if date1904 else datetime.datetime(1899, 12, 30)
    try:
        d = base + datetime.timedelta(days=float(v))
    except (ValueError, OverflowError):
        return v
    return d.strftime('%Y/%m/%d') if float(v) == int(float(v)) else d.strftime('%Y/%m/%d %H:%M')


def _num(v):
    try:
        f = float(v)
    except ValueError:
        return v
    return '%d' % f if f == int(f) and abs(f) < 1e15 else '%.10g' % f


def _resolve(base, target):
    if target.startswith('/'):
        return target.lstrip('/')
    parts = base.split('/')[:-1]
    for seg in target.split('/'):
        if seg == '..':
            parts.pop()
        elif seg != '.':
            parts.append(seg)
    return '/'.join(parts)


def _rels(z, part):
    d, f = part.rsplit('/', 1)
    rp = '%s/_rels/%s.rels' % (d, f)
    if rp not in z.namelist():
        return {}
    return {r.get('Id'): (r.get('Type', '').rsplit('/', 1)[-1], _resolve(part, r.get('Target', '')))
            for r in ET.fromstring(z.read(rp)) if r.get('TargetMode') != 'External'}


def read_xlsx(path, name):
    doc = Doc(name, path)
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        wb = ET.fromstring(z.read('xl/workbook.xml'))
        pr = wb.find(S + 'workbookPr')
        d1904 = pr is not None and pr.get('date1904') in ('1', 'true')
        shared = []
        if 'xl/sharedStrings.xml' in names:
            shared = [_rich(si) for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall(S + 'si')]
        fonts, xfs, fmts = [], [], {}
        if 'xl/styles.xml' in names:
            st = ET.fromstring(z.read('xl/styles.xml'))
            for f in st.iter(S + 'numFmt'):
                fmts[f.get('numFmtId')] = f.get('formatCode', '')
            for f in st.findall(S + 'fonts/' + S + 'font'):
                k, c = f.find(S + 'strike'), f.find(S + 'color')
                fonts.append((k is not None and k.get('val', '1') not in ('0', 'false'),
                              c is not None and _is_red(c.get('rgb'))))
            for x in st.findall(S + 'cellXfs/' + S + 'xf'):
                nid = x.get('numFmtId', '0')
                code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', '', fmts.get(nid, ''))
                isd = nid in ('14', '15', '16', '17', '22', '27', '30', '31', '36', '50', '55', '56', '57', '58') or \
                    bool(re.search(r'[yd]|(?<![hs:])m(?!:)', code, re.I) and re.search(r'[yd]', code, re.I))
                fi = int(x.get('fontId', '0'))
                xfs.append((fonts[fi] if fi < len(fonts) else (False, False), isd, '%' in code or nid in ('9', '10')))
        rels = _rels(z, 'xl/workbook.xml')
        for sh in wb.iter(S + 'sheet'):
            typ, part = rels.get(sh.get(R + 'id'), ('', ''))
            if typ != 'worksheet' or part not in names:
                continue
            sname = sh.get('name')
            label = sname + ('(隐藏)' if sh.get('state', 'visible') != 'visible' else '')
            root = ET.fromstring(z.read(part))
            tb, grid, extra, nocache = Table(label), {}, {}, 0
            for row in root.iter(S + 'row'):
                rn = int(row.get('r', len(grid) + 1))
                cn = 0
                for c in row.findall(S + 'c'):
                    cn = _col(c.get('r')) if c.get('r') else cn + 1
                    v, t = c.find(S + 'v'), c.get('t', 'n')
                    si = int(c.get('s', '0'))
                    (st_f, red_f), isd, pct = xfs[si] if si < len(xfs) else ((False, False), False, False)
                    text = struck = red = ''
                    if t == 's' and v is not None and v.text:
                        text, struck, red = shared[int(v.text)]
                    elif t == 'inlineStr':
                        k = c.find(S + 'is')
                        text, struck, red = _rich(k) if k is not None else ('', '', '')
                    elif v is not None and v.text is not None:
                        if t == 'b':
                            text = 'TRUE' if v.text == '1' else 'FALSE'
                        elif t == 'n' and isd:
                            text = _date(v.text, d1904)
                        elif t == 'n' and pct:
                            text = _num(repr(round(float(v.text) * 100, 8))) + '%'
                        elif t == 'n':
                            text = _num(v.text)
                        else:
                            text = norm(v.text)
                    elif c.find(S + 'f') is not None:
                        nocache += 1
                        text = '(公式无结果)'
                    if st_f:
                        text, struck = '', (text + ' ' + struck).strip()
                    if red_f and text:
                        red = text
                    if text or struck:
                        grid.setdefault(rn, {})[cn] = text
                        e = extra.setdefault(rn, [[], []])
                        if struck:
                            e[0].append(struck)
                        if red:
                            e[1].append(red)
            for m in root.iter(S + 'mergeCell'):
                a, _, b = m.get('ref', '').partition(':')
                if not b:
                    continue
                r1, r2 = (int(re.sub(r'\D', '', x)) for x in (a, b))
                v = grid.get(r1, {}).get(_col(a), '')
                if v and r2 - r1 < 2000:
                    for rr in range(r1 + 1, r2 + 1):
                        if rr in grid:
                            grid[rr].setdefault(_col(a), v)
            for rn in sorted(grid):
                w = max(grid[rn])
                cells = [grid[rn].get(i, '') for i in range(1, w + 1)]
                where = '%s!%d行' % (label, rn)
                tb.rows.append((where, cells))
                e = extra.get(rn, [[], []])
                doc.lines.append(Line(where, ' | '.join(cells), ' '.join(e[0]), ' '.join(e[1]), is_row=True))
            doc.tables.append(tb)
            if nocache:
                doc.notes.append('%s:%d 个公式没有保存结果,用 Excel 打开再保存一次即可' % (label, nocache))
            for typ2, dpart in _rels(z, part).values():
                if typ2 == 'drawing' and dpart in names:
                    for anc in ET.fromstring(z.read(dpart)):
                        fr = anc.find(XDR + 'from')
                        pos = ''
                        if fr is not None:
                            pos = '%s%d' % (_colname(int(fr.findtext(XDR + 'col', '0')) + 1), int(fr.findtext(XDR + 'row', '0')) + 1)
                        for p in anc.iter(A + 'p'):
                            t = norm(''.join(x.text or '' for x in p.iter(A + 't')))
                            if t:
                                doc.lines.append(Line('%s!图形 %s' % (label, pos), t))
    return doc


# ---------------------------------------------------------------- 从表里认出对象

def _match(label, words):
    k = key(re.sub(r'[((\[].*', '', norm(label)))
    if re.match(r'相关|関連|関係|对应|対応|参照', k):
        return False
    return bool(k) and any(k == w or (len(w) > 1 and (k.endswith(w) or k.startswith(w))) for w in words)


def attr_of(text):
    t = text.lower()
    if re.search(r'上限|最大|max|以下|未満|超え|超過|不超过', t):
        return '上限'
    if re.search(r'下限|最小|min(?!ute)|以上|不低于', t):
        return '下限'
    return '设定'


def parse_values(text):
    """[(类别, 换算值, 原文, 属性提示, 起点)]"""
    out, used = [], []

    def free(m):
        return all(m.end() <= a or m.start() >= b for a, b in used)

    for m in MINSEC_RE.finditer(text):
        out.append(('时间', int(m.group(1)) * 60 + int(m.group(2)), m.group(0), None, m.start()))
        used.append(m.span())
    for m in RANGE_RE.finditer(text):
        if not free(m):
            continue
        dim, f = UNITS[m.group(3).lower()]
        for g, at in ((1, '下限'), (2, '上限')):
            out.append((dim, float(m.group(g).replace(',', '')) * f, m.group(0), at, m.start()))
        used.append(m.span())
    for m in VALUE_RE.finditer(text):
        if not free(m):
            continue
        dim, f = UNITS[m.group(3).lower()]
        v = float(m.group(2).replace(',', '')) * f
        at = '公差' if m.group(1) or text[max(0, m.start(2) - 1):m.start(2)] == '±' else None
        out.append((dim, v, m.group(0).strip(), at, m.start(2)))
    return out


class Item(object):
    def __init__(self, k):
        self.key, self.label, self.names = k, k, []
        self.table, self.prose, self.rows, self.mentions = [], [], [], []


class Fact(object):
    __slots__ = ('dim', 'val', 'raw', 'attr', 'doc', 'loc', 'text')

    def __init__(self, dim, val, raw, attr, doc, loc, text):
        self.dim, self.val, self.raw, self.attr = dim, val, raw, attr
        self.doc, self.loc, self.text = doc, loc, text


def scan_tables(docs, cfg):
    H = {k: [key(x) for x in cfg[k]] for k in cfg if k.endswith('_headers')}
    ignore = set(key(x) for x in cfg['ignore_names'])
    items, name_owner, changes, item_rows = OrderedDict(), defaultdict(set), [], set()
    for doc in docs:
        for tb in doc.tables:
            hdr, mode, last_hdr = None, None, -9
            for i, (where, cells) in enumerate(tb.rows):
                role = {}
                for c, t in enumerate(cells):
                    if not t or len(t) > 25:
                        continue
                    for r in ('unit', 'addr', 'value', 'id', 'name'):
                        if _match(t, H[r + '_headers']):
                            role.setdefault(c, r)
                has_num = any(re.match(r'^%s$' % NUM, t) for t in cells if t)
                revb = [c for c, t in enumerate(cells) if t and len(t) <= 15 and REV_BODY.search(t)]
                revm = [c for c, t in enumerate(cells) if t and len(t) <= 15 and REV_META.search(t)]
                if revb and len(set(revm) - set(revb)) >= 1 and not has_num and 'value' not in role.values():
                    hdr, mode, last_hdr = {c: norm(t) for c, t in enumerate(cells)}, 'rev', i
                    continue
                kinds = set(role.values())
                if len(role) >= 2 and not has_num and (kinds >= {'id', 'name'} or (kinds & {'id', 'name'} and kinds & {'value', 'addr', 'unit'})):
                    hdr, mode, last_hdr = {c: (role.get(c), norm(t)) for c, t in enumerate(cells)}, 'item', i
                    continue
                if mode == 'item' and last_hdr == i - 1 and role and not has_num and kinds <= {'value', 'unit'} \
                        and all(c in role or t in tb.rows[i - 1][1] for c, t in enumerate(cells) if t):
                    for c, r in role.items():
                        up = hdr.get(c, (None, ''))[1]
                        hdr[c] = (r, (up + ' ' + norm(cells[c])).strip())
                    continue
                if mode == 'rev':
                    text = ' | '.join(t for t in cells if t)
                    body = [t for c, t in enumerate(cells) if t and REV_BODY.search(hdr.get(c, ''))]
                    if body and not re.match(r'^(初版|新規作成|新規|初稿|新建)(発行|作成)?$', ''.join(body)):
                        changes.append(('修订记录', doc, where, text, None))
                        item_rows.add((doc.name, where))
                    continue
                if mode != 'item':
                    continue
                ids, nms, unit, addr = [], [], '', []
                for c, t in enumerate(cells):
                    r = hdr.get(c, (None, ''))[0]
                    if not t:
                        continue
                    if r == 'id':
                        if re.match(r'^[A-Za-z0-9_\-./]+$', t) and re.search(r'[A-Za-z]', t):
                            ids.append(t)
                        else:
                            nms.append(t)
                    elif r == 'name':
                        nms.append(t)
                    elif r == 'unit':
                        unit = t
                    elif r == 'addr':
                        addr.append(t)
                nms = [n for n in nms if key(n) not in ignore and 2 <= len(n) <= 40]
                if not ids and not nms:
                    continue
                k = key(ids[0]) if ids else key(nms[0])
                it = items.setdefault(k, Item(k))
                it.label = ids[0] if ids else nms[0]
                for n in ids[1:] + nms:
                    if n not in it.names and n != it.label:
                        it.names.append(n)
                    name_owner[key(n)].add(k)
                row = ' | '.join(cells)
                it.rows.append((doc.name, where, row))
                item_rows.add((doc.name, where))
                for c, t in enumerate(cells):
                    if ids and t in nms and hdr.get(c, (None, ''))[0] == 'name':
                        it.table.append(Fact('名称', key(t), t, hdr[c][1], doc.name, where, row))
                m = re.match(r'^[A-Za-z]{1,3}:(.{2,})$', it.label)
                if m:
                    name_owner[key(m.group(1))].add(k)
                for a in addr:
                    it.table.append(Fact('地址', key(a), a, '地址', doc.name, where, row))
                for c, t in enumerate(cells):
                    r, lab = hdr.get(c, (None, ''))
                    t = re.sub(r'^\?\s*|\s*\?$', '', t)   # 「?5」这类待确认的数值也拿来比
                    if r != 'value' or not t:
                        continue
                    um = re.search(r'[((\[]\s*(%s)\s*[))\]]' % UNIT_RE, lab, re.I)
                    u = (um.group(1) if um else unit).strip()
                    vals = parse_values(t)
                    if not vals:
                        rg = re.match(r'^(%s)\s*(?:~|-)\s*(%s)$' % (NUM, NUM), t)
                        if rg:
                            pairs = [(rg.group(1), '下限'), (rg.group(2), '上限')]
                        elif re.match(r'^%s$' % NUM, t):
                            pairs = [(t, None)]
                        else:
                            continue
                        dim, f = UNITS.get(norm(u).lower(), ('无单位', 1))
                        vals = [(dim, float(n.replace(',', '')) * f, (n + (u or '')), at, 0) for n, at in pairs]
                    for dim, v, raw, at, _ in vals:
                        it.table.append(Fact(dim, v, raw, at or attr_of(lab), doc.name, where, row))
    for a, target in cfg['alias'].items():
        name_owner[key(a)].add(key(target))
        if key(a) in items and key(target) in items and key(a) != key(target):
            name_owner[key(a)].discard(key(a))
    # 只写名称的行,名称正好对应一个有编号的对象时,合并到那个对象
    for k in list(items):
        own = [o for o in name_owner.get(k, ()) if o != k and o in items]
        if len(own) == 1:
            a, b = items.pop(k), items[own[0]]
            b.table += a.table
            b.rows += a.rows
            b.names += [n for n in [a.label] + a.names if n not in b.names and n != b.label]
            for v in name_owner.values():
                if k in v:
                    v.discard(k)
                    v.add(own[0])
    return items, name_owner, changes, item_rows


# ---------------------------------------------------------------- 在正文里找对象

class Finder(object):
    def __init__(self, items, name_owner):
        self.items = items
        self.ascii, self.index, self.dropped = {}, defaultdict(list), []
        for k in items:
            if re.match(r'^[a-z0-9_\-./]+$', k):
                self.ascii[k] = [k]
            else:
                self.index[k[:2]].append((k, [k]))
        for n, own in name_owner.items():
            own = [o for o in own if o in items]
            if not own or n in items:
                continue
            if len(own) > 3:
                self.dropped.append((n, len(own)))
            elif re.match(r'^[a-z0-9_\-./]+$', n):
                self.ascii[n] = own
            elif len(n) >= 3:
                self.index[n[:2]].append((n, own))
        for v in self.index.values():
            v.sort(key=lambda x: -len(x[0]))

    def find(self, text):
        """[(起点, 终点, [对象])],同一位置取最长的"""
        low = text.lower()
        hits = []
        for m in TOKEN_RE.finditer(low):
            tok = m.group(0).rstrip('.-/')
            cand = [tok] + ([p for p in re.split(r'[/.]', tok)] if re.search(r'[/.]', tok) else [])
            for t in cand:
                if t in self.ascii:
                    p = low.find(t, m.start())
                    hits.append((p, p + len(t), self.ascii[t]))
        # 名称里可能夹空格,用去空格后的文字查,再换算回原位置
        pos = [i for i, ch in enumerate(low) if not ch.isspace()]
        comp = ''.join(low[i] for i in pos)
        i = 0
        while i < len(comp) - 1:
            for n, own in self.index.get(comp[i:i + 2], ()):
                if comp.startswith(n, i):
                    hits.append((pos[i], pos[i + len(n) - 1] + 1, own))
                    i += len(n) - 1
                    break
            i += 1
        hits.sort(key=lambda x: (x[0], -(x[1] - x[0])))
        out, end = [], -1
        for h in hits:
            if h[0] >= end:
                out.append(h)
                end = h[1]
        return out


def scan_prose(docs, items, finder, item_rows):
    addr_known = set(f.val for it in items.values() for f in it.table if f.dim == '地址')
    addr_shape = set(re.sub(r'[0-9a-f]', '9', a[1:]) + a[:1] for a in addr_known if re.match(r'^[a-z]\d', a))
    for doc in docs:
        for ln in doc.lines:
            if (doc.name, ln.loc) in item_rows or not ln.text:
                continue
            for sent in re.split(r'(?<=[。;;])', ln.text):
                hits = finder.find(sent)
                if not hits:
                    continue
                for _, _, own in hits:
                    for k in own:
                        items[k].mentions.append((doc.name, ln.loc, ln.text))
                vals = [(d, v, raw, at, p) for d, v, raw, at, p in parse_values(sent)]
                for m in TOKEN_RE.finditer(sent.lower()):
                    t = m.group(0).rstrip('.-/')
                    if t in finder.ascii:
                        continue
                    if t in addr_known or (re.match(r'^[a-z]\d', t) and re.sub(r'[0-9a-f]', '9', t[1:]) + t[:1] in addr_shape):
                        vals.append(('地址', t, sent[m.start():m.start() + len(t)], '地址', m.start()))
                for d, v, raw, at, p in vals:
                    before = [h for h in hits if h[1] <= p]
                    h = before[-1] if before else hits[0]
                    around = sent[p:p + len(raw) + 5] + ' ' + sent[max(0, p - 6):p]
                    for k in h[2]:
                        items[k].prose.append(Fact(d, v, raw, at or attr_of(around), doc.name, ln.loc, ln.text))


def same(a, b):
    return a == b if isinstance(a, str) or isinstance(b, str) else abs(a - b) <= 1e-6 * max(1, abs(a), abs(b))


def judge(it):
    """返回对不上的理由"""
    why = []
    dims = OrderedDict((f.dim, 1) for f in it.table + it.prose)
    for d in dims:
        T = [f for f in it.table if f.dim == d]
        P = [f for f in it.prose if f.dim == d and f.attr != '公差']
        for at in OrderedDict((f.attr, 1) for f in T):
            by = OrderedDict()
            for f in T:
                if f.attr == at:
                    by.setdefault(f.doc + ' / ' + f.loc.split('!')[0], []).append(f)
            if d in ('名称', '地址'):
                for x in by.values():
                    bad = [f for f in x if f.val != x[0].val and f.loc != x[0].loc]
                    if bad:
                        why.append(('表和表', '同一张表里出现多次,%s不同:%s' % (d, ' / '.join(OrderedDict((f.raw, 1) for f in x))), [x[0]] + bad))
            fs = [x[0] for x in by.values()]
            if len(set(f.doc for f in T)) > 1 or len(by) > 1:
                bad = [f for f in fs[1:] if not same(f.val, fs[0].val)]
                if bad:
                    why.append(('表和表', '%s不同:%s' % (d if d in ('名称', '地址') else d + '的' + at, ' / '.join(OrderedDict((f.raw, 1) for f in fs))), fs))
        nounit = [] if T else [f for f in it.table if f.dim == '无单位']
        for f in P:
            if T:
                if d == '地址':
                    ok = any(same(f.val, t.val) for t in T)
                else:
                    st = [t for t in T if t.attr == '设定']
                    if f.attr == '设定' and st:
                        ok = any(same(f.val, t.val) for t in st)
                    elif st or f.attr != '设定':
                        ok = any(same(f.val, t.val) for t in T)
                    else:
                        lo = [t.val for t in T if t.attr == '下限']
                        hi = [t.val for t in T if t.attr == '上限']
                        ok = (not lo or f.val >= min(lo) - 1e-9) and (not hi or f.val <= max(hi) + 1e-9)
                if not ok:
                    why.append(('正文和表', '正文写 %s,表里是 %s' % (f.raw, ' / '.join(OrderedDict(('%s(%s)' % (t.raw, t.attr), 1) for t in T))), [f] + T[:4]))
            elif nounit and d != '地址':
                n = re.search(NUM, f.raw)
                if n and not any(same(float(n.group(0).replace(',', '')), t.val) for t in nounit):
                    why.append(('正文和表', '正文写 %s,表里是 %s(没写单位)' % (f.raw, ' / '.join(t.raw for t in nounit)), [f] + nounit[:4]))
        if not T and not nounit and P:
            by = OrderedDict()
            for f in P:
                by.setdefault(f.doc, []).append(f)
            docs = list(by)
            for i in range(1, len(docs)):
                a, b = by[docs[0]], by[docs[i]]
                if not any(same(x.val, y.val) for x in a for y in b):
                    why.append(('正文和正文', '%s:%s,%s:%s(表里没有这个数值)' % (docs[0], a[0].raw, docs[i], b[0].raw), [a[0], b[0]]))
    out, seen = [], set()
    for w in why:
        sig = (w[0], w[1], w[2][0].doc, w[2][0].loc)
        if sig not in seen:
            seen.add(sig)
            out.append(w)
    return out


# ---------------------------------------------------------------- 变更点

def old_new(text):
    """「90秒→60秒」「90秒から60秒に変更」-> (旧值列表, 新值列表)"""
    m = ARROW_RE.search(text)
    if m:
        a, b = text[:m.start()], text[m.end():]
        return parse_values(a)[-1:], parse_values(b)[:1]
    m = re.search(r'(.*?)(?:から|より|由|从)(.*?)(?:に|へ|改为|改成|变更为|変更|修正)', text)
    if m:
        a, b = parse_values(m.group(1))[-1:], parse_values(m.group(2))[:1]
        if a and b:
            return a, b
    return [], []


def collect_changes(docs, changes, diffs):
    red = []
    for doc in docs:
        for ln in doc.lines:
            if ln.ins or ln.dele:
                changes.append(('修订痕迹', doc, ln.loc, ln.text or '(整行删除)', (ln.dele, ln.ins)))
            elif ln.struck:
                changes.append(('取消线', doc, ln.loc, ln.text or '(整行取消)', (ln.struck, '')))
            elif ln.red and len(ln.red) >= 2:
                red.append(('红字', doc, ln.loc, ln.text, None))
    for doc, loc, a, b in diffs:
        changes.append(('新旧版对比', doc, loc, b or '(已删除)', (a, b)))
    return changes, red


def table_state(it, old, new):
    """把旧值新值跟表对一下"""
    if not (old and new):
        return ''
    d = new[0][0]
    T = [f for f in it.table if f.dim == d]
    if not T and any(f.dim == '无单位' for f in it.table):
        n = [float(re.search(NUM, x[0][2]).group(0).replace(',', '')) for x in (old, new)]
        T, ov, nv = [f for f in it.table if f.dim == '无单位'], n[0], n[1]
    else:
        ov, nv = old[0][1], new[0][1]
    if not T:
        return '表里没有这类数值'
    has_new = any(same(f.val, nv) for f in T)
    has_old = any(same(f.val, ov) for f in T)
    if has_old and not has_new:
        return '**表里还是旧值**'
    if has_old and has_new:
        return '表里新旧值都有'
    return '表里已是新值' if has_new else '**表里既不是旧值也不是新值**'


def diff_docs(old, new):
    a, b = [l for l in old.lines if l.text], [l for l in new.lines if l.text]
    out = []
    sm = difflib.SequenceMatcher(None, [l.text for l in a], [l.text for l in b], autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'equal':
            continue
        olds, news = a[i1:i2], b[j1:j2]
        rest = list(olds)
        for n in news:
            best = max(rest, key=lambda o: difflib.SequenceMatcher(None, o.text, n.text).ratio()) if rest else None
            if best is not None and difflib.SequenceMatcher(None, best.text, n.text).ratio() >= 0.5:
                rest.remove(best)
                out.append((new, n.loc, best.text, n.text))
            else:
                out.append((new, n.loc, '', n.text))
        for o in rest:
            out.append((new, '旧版 ' + o.loc, o.text, ''))
    return out


# ---------------------------------------------------------------- 输出

def clip(s, n=220):
    return s if len(s) <= n else s[:n] + '…'


def write(path, text):
    with open(path, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write(text)


def load(path, name):
    return read_docx(path, name) if path.lower().endswith(('.docx', '.docm')) else read_xlsx(path, name)


def main():
    for st in (sys.stdout, sys.stderr):
        if hasattr(st, 'reconfigure'):
            st.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description='设计书和参数表 / IO 表的对照检查')
    ap.add_argument('src', help='放资料的文件夹')
    ap.add_argument('-o', '--out', required=True, help='输出文件夹,例如 work/任务名')
    ap.add_argument('--diff', nargs=2, action='append', default=[], metavar=('旧版', '新版'), help='同一份文件的新旧两版,可以写多次')
    a = ap.parse_args()
    if not os.path.isdir(a.src):
        ap.error('找不到文件夹:%s' % a.src)
    os.makedirs(os.path.join(a.out, '01_text'), exist_ok=True)
    cfg = {k: (dict(v) if isinstance(v, dict) else list(v)) for k, v in DEFAULT_CONFIG.items()}
    cpath = os.path.join(a.out, 'doccheck.json')
    if os.path.exists(cpath):
        with open(cpath, encoding='utf-8-sig') as f:
            for k, v in json.load(f).items():
                if k not in cfg:
                    ap.error('doccheck.json 里有不认识的项目:%s' % k)
                cfg[k].update(v) if isinstance(v, dict) else cfg[k].extend(v)

    docs, skipped = [], []
    outabs = os.path.abspath(a.out)
    for root, dirs, files in os.walk(a.src):
        dirs[:] = sorted(d for d in dirs if os.path.abspath(os.path.join(root, d)) != outabs)
        for fn in sorted(files):
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, a.src).replace('\\', '/')
            ext = os.path.splitext(fn)[1].lower()
            if fn.startswith('~$'):
                continue
            if ext in ('.docx', '.docm', '.xlsx', '.xlsm'):
                try:
                    docs.append(load(p, rel))
                except zipfile.BadZipFile:
                    skipped.append((rel, '打不开:可能加了密码,或者其实是旧格式'))
                except Exception as e:
                    skipped.append((rel, '读取失败:%s: %s' % (type(e).__name__, e)))
            elif ext in ('.doc', '.xls'):
                skipped.append((rel, '旧格式:用 Office 另存为 %sx 后再放进来' % ext))
            else:
                skipped.append((rel, '不支持的格式'))
    if not docs:
        print('没有能读取的 docx / xlsx。跳过的文件:')
        for r, w in skipped:
            print('  %s  %s' % (r, w))
        return 1

    diffs = []
    for o, n in a.diff:
        for p in (o, n):
            if not os.path.isfile(p) or not p.lower().endswith(('.docx', '.docm', '.xlsx', '.xlsm')):
                ap.error('--diff 只能用存在的 docx / xlsx:%s' % p)
        known = [d for d in docs if os.path.abspath(d.path) == os.path.abspath(n)]
        diffs += diff_docs(load(o, os.path.basename(o)), known[0] if known else load(n, os.path.basename(n)))

    items, owner, changes, item_rows = scan_tables(docs, cfg)
    finder = Finder(items, owner)
    scan_prose(docs, items, finder, item_rows)

    used = set()
    for d in docs:
        base = re.sub(r'[\\/:*?"<>|]', '_', d.name)
        used.add(base)
        body = ['# %s' % d.name, '']
        for l in d.lines:
            s = '[%s] %s' % (l.loc, l.text)
            if l.struck:
                s += '  〔取消线:%s〕' % l.struck
            if l.dele:
                s += '  〔已删除:%s〕' % l.dele
            body.append(s)
        write(os.path.join(a.out, '01_text', base + '.md'), '\n'.join(body) + '\n')

    with open(os.path.join(a.out, '02_对象.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['对象', '别的叫法', '类别', '属性', '数值', '文件', '位置'])
        for it in items.values():
            for x in it.table or [None]:
                if x is None:
                    w.writerow([it.label, ' / '.join(it.names), '', '', '', it.rows[0][0], it.rows[0][1]])
                else:
                    w.writerow([it.label, ' / '.join(it.names), x.dim, x.attr, x.raw, x.doc, x.loc])

    # 设计书里有、表里没有的位号
    prefixes = set(m.group(1).lower() for it in items.values() for m in [ID_RE.match(it.label)] if m)
    known = set(finder.ascii) | set(f.val for it in items.values() for f in it.table if f.dim == '地址')
    missing = OrderedDict()
    for d in docs:
        if d.kind not in ('docx', 'docm'):
            continue
        for l in d.lines:
            for m in ID_RE.finditer(l.text):
                if m.group(1).lower() in prefixes and key(m.group(0)) not in known:
                    missing.setdefault(m.group(0), []).append((d.name, l.loc, l.text))

    # 03 变更候选
    changes, red = collect_changes(docs, changes, diffs)
    groups = OrderedDict((g, []) for g in ('A', 'B', 'C', 'D'))
    for n, (kind, doc, loc, text, pair) in enumerate(changes, 1):
        probe = text if not pair else ' '.join([text] + [x for x in pair if x])
        ks = list(OrderedDict((k, 1) for _, _, own in finder.find(probe) for k in own))
        if pair and pair[0] and pair[1]:
            old, new = parse_values(pair[0]), parse_values(pair[1])
            left = [x for x in old if not any(x[0] == y[0] and same(x[1], y[1]) for y in new)]
            right = [x for x in new if not any(x[0] == y[0] and same(x[1], y[1]) for y in old)]
            old, new = left[:1], right[:1]
        elif pair and pair[0] and kind != '新旧版对比':
            old, new = parse_values(pair[0])[:1], parse_values(text)[:1]
        else:
            old, new = old_new(text)
        block = ['### %d. [%s] %s — %s' % (n, kind, doc.name, loc), '', '- 内容:%s' % clip(text, 400)]
        if pair and (pair[0] or pair[1]):
            block.append('- 旧:%s' % clip(pair[0] or '(无)'))
            if pair[1]:
                block.append('- 新:%s' % clip(pair[1]))
        level = 'D'
        for k in ks[:8]:
            it = items[k]
            st = table_state(it, old, new)
            block.append('- 对象 **%s**%s%s' % (it.label, ('(%s)' % ' / '.join(it.names)) if it.names else '', (':' + st) if st else ''))
            for r in it.rows[:4]:
                block.append('  - 表:%s — %s:%s' % (r[0], r[1], clip(r[2])))
            level = min(level, 'A' if '**' in st else 'B' if not st or '都有' in st or '没有' in st else 'C')
        lost = [x for x in OrderedDict((m.group(0), 1) for m in ID_RE.finditer(probe)) if x in missing]
        for x in lost:
            block.append('- 位号 **%s**:**表里没有**' % x)
            level = 'A'
        if not ks and not lost:
            block.append('- 表里没认出对应的对象')
        groups[level].append('\n'.join(block))
    title = {'A': 'A 表和变更对不上(先看)', 'B': 'B 找到了对象,需要人来判断', 'C': 'C 表里已经是新值', 'D': 'D 没认出对象,要自己去表里搜'}
    md = ['# 变更候选', '', '脚本挑出来的线索,还不是结论。', '']
    for g, bl in groups.items():
        md += ['## %s:%d 条' % (title[g], len(bl)), ''] + [b + '\n' for b in bl]
    if red:
        md += ['## E 红字:%d 处' % len(red), '', '红字可能是改动标记,也可能只是强调。', '']
        md += ['- %s — %s:%s' % (d.name, l, clip(t)) for _, d, l, t, _ in red[:200]]
        if len(red) > 200:
            md.append('- (只列前 200 处)')
    write(os.path.join(a.out, '03_变更候选.md'), '\n'.join(md) + '\n')

    # 04 数值候选
    res = [(it, judge(it)) for it in items.values()]
    res = [(it, w) for it, w in res if w]
    order = {'正文和表': 0, '表和表': 1, '正文和正文': 2}
    res.sort(key=lambda x: min(order[w[0]] for w in x[1]))
    md = ['# 数值候选', '', '脚本挑出来的线索,还不是结论。单位已经换算过再比较。', '', '共 %d 个对象。' % len(res), '']
    for n, (it, ws) in enumerate(res, 1):
        md += ['### %d. %s%s' % (n, it.label, ('(%s)' % ' / '.join(it.names)) if it.names else ''), '']
        for kind, msg, facts in ws[:8]:
            md.append('- [%s] %s' % (kind, msg))
            for f in list(OrderedDict(((x.doc, x.loc), x) for x in facts).values())[:5]:
                md.append('  - %s — %s:%s' % (f.doc, f.loc, clip(f.text)))
        md.append('')
    write(os.path.join(a.out, '04_数值候选.md'), '\n'.join(md) + '\n')

    md = ['# 设计书里有、表里没有的位号', '', '只列跟表里已有位号同类(字母部分相同)的。', '', '共 %d 个。' % len(missing), '']
    for k, v in missing.items():
        md.append('- **%s**(%d 处)' % (k, len(v)))
        md += ['  - %s — %s:%s' % (x[0], x[1], clip(x[2])) for x in v[:3]]
    write(os.path.join(a.out, '05_表里没有.md'), '\n'.join(md) + '\n')

    s = ['# 概要', '', '## 读取的文件', '', '| 文件 | 行数 | 认出的对象行 |', '|---|---|---|']
    cnt = defaultdict(int)
    for it in items.values():
        for r in it.rows:
            cnt[r[0]] += 1
    s += ['| %s | %d | %d |' % (d.name, len(d.lines), cnt[d.name]) for d in docs]
    s += ['', '## 结果', '', '- 认出的对象:%d 个' % len(items)]
    s += ['- 变更候选:' + '、'.join('%s 类 %d 条' % (g, len(b)) for g, b in groups.items()) + '、红字 %d 处' % len(red)]
    s += ['- 数值候选:%d 个对象' % len(res), '- 表里没有的位号:%d 个' % len(missing), '']
    if skipped:
        s += ['## 没读的文件', ''] + ['- %s:%s' % x for x in skipped] + ['']
    zero = [d.name for d in docs if d.kind.startswith('xls') and not cnt[d.name]]
    if zero:
        s += ['## 没认出对象的 Excel', '', '表头写法可能不在词表里,在 `doccheck.json` 里补充。', ''] + ['- ' + z for z in zero] + ['']
    if finder.dropped:
        s += ['## 太常见、没有拿去正文里搜的名称', ''] + ['- %s(%d 个对象共用)' % x for x in finder.dropped[:50]] + ['']
    notes = ['- %s:%s' % (d.name, n) for d in docs for n in d.notes]
    if notes:
        s += ['## 注意', ''] + notes + ['']
    write(os.path.join(a.out, '00_概要.md'), '\n'.join(s))
    print('\n'.join(x for x in s if x))
    print('\n输出:%s' % os.path.abspath(a.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())

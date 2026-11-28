# -*- coding: utf-8 -*-
"""读代码用的公共函数：找源文件、猜编码、去掉注释和字符串、找函数定义和函数体范围、建调用关系。只用标准库。"""
import os
import re

SKIP_DIRS = {".git", ".svn", ".hg", "node_modules", "__pycache__", ".venv", "venv", "env", "build", "out", "bin", "obj",
             "dist", ".idea", ".vs", ".vscode", "Debug", "Release", "x64", "ipch", ".cache", "target"}
C_LIKE = (".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx", ".inl", ".ino", ".cs", ".java", ".js", ".ts", ".jsx",
          ".tsx", ".go", ".rs", ".swift", ".kt", ".m", ".mm", ".php")
PY = (".py", ".pyw")
OTHER_TEXT = (".bas", ".vb", ".vbs", ".sql", ".sh", ".bat", ".cmd", ".ps1", ".lua", ".rb", ".pl", ".asm", ".s", ".mak",
              ".cmake", ".txt", ".md", ".ini", ".cfg", ".conf", ".json", ".xml", ".yaml", ".yml", ".toml", ".csv")
SOURCE = C_LIKE + PY + OTHER_TEXT
CODE = C_LIKE + PY + (".bas", ".vb", ".vbs", ".sql", ".sh", ".lua", ".rb", ".pl", ".asm", ".s")
KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "else", "do", "case", "catch", "new", "delete", "throw",
            "defined", "typeof", "alignof", "decltype", "static_assert", "function", "elif", "and", "or", "not", "in",
            "print", "assert", "with", "lambda", "yield", "await", "using", "namespace", "template", "operator"}
_ENC_CACHE = {}


def read(path):
    """返回 (文字, 编码)。依次试 utf-8、cp932（Shift-JIS）、gbk。"""
    raw = open(path, "rb").read()
    if b"\x00" in raw[:4096]:
        return None, "binary"
    for enc in ("utf-8-sig", "cp932", "gbk"):
        try:
            t = raw.decode(enc)
            _ENC_CACHE[path] = enc
            return t, "utf-8" if enc == "utf-8-sig" else enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace"), "utf-8?"


def walk(root, exts=SOURCE, include_all=False, globs=None):
    """遍历源文件，跳过 .git、build、node_modules 这类目录。globs：['*.c', '*.h'] 这种。"""
    import fnmatch
    if os.path.isfile(root):
        yield root
        return
    for d, dirs, names in os.walk(root):
        if not include_all:
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
        else:
            dirs.sort()
        for n in sorted(names):
            if globs:
                if not any(fnmatch.fnmatch(n.lower(), g.lower()) for g in globs):
                    continue
            elif not n.lower().endswith(exts):
                continue
            yield os.path.join(d, n)


def rel(path, root):
    r = os.path.relpath(path, root if os.path.isdir(root) else os.path.dirname(root))
    return r.replace("\\", "/")


def strip_c(text):
    """去掉 C 风格的注释和字符串内容（换成空格），换行保留，这样行号不变。"""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", text[i:j]))
            i = j
        elif c in "\"'" or (c == "`" and False):
            q, j = c, i + 1
            while j < n and text[j] != q and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(q + " " * max(0, j - i - 2) + (q if j - i >= 2 else ""))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def strip_py(text):
    """去掉 Python 的注释和字符串内容，行号不变。"""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "#":
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif c in "\"'":
            q3 = text[i:i + 3]
            if q3 in ('"""', "'''"):
                j = text.find(q3, i + 3)
                j = n if j < 0 else j + 3
                out.append(q3[0] + re.sub(r"[^\n]", " ", text[i + 1:j - 1]) + q3[0])
            else:
                j = i + 1
                while j < n and text[j] != c and text[j] != "\n":
                    j += 2 if text[j] == "\\" else 1
                j = min(j + 1, n)
                out.append(c + " " * max(0, j - i - 2) + c)
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def strip(path, text):
    low = path.lower()
    if low.endswith(PY):
        return strip_py(text)
    if low.endswith(C_LIKE):
        return strip_c(text)
    return text


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


C_FUNC = re.compile(r'(?:^|[;}\n])\s*((?:[A-Za-z_][\w:<>,\s\*&~\[\]"]*?[\s\*&]+)?(~?[A-Za-z_][\w]*(?:::~?[A-Za-z_]\w*)*)\s*\(([^;{}()]*(?:\([^;{}()]*\)[^;{}()]*)*)\)\s*(?:const\s*)?(?:noexcept\s*)?(?:override\s*)?(?::[^;{]*)?)\{', re.S)
C_TYPE = re.compile(r"\b(struct|class|union|enum)\s+([A-Za-z_]\w*)[^;{()]*\{")
C_DEFINE = re.compile(r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_]\w*)(\([^)]*\))?[ \t]*(.*)$", re.M)
PY_DEF = re.compile(r"^([ \t]*)(async\s+def|def|class)\s+([A-Za-z_]\w*)", re.M)


def match_brace(s, open_pos):
    depth = 0
    for i in range(open_pos, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(s) - 1


def definitions(path, text=None):
    """返回 [{'kind', 'name', 'start', 'end', 'sig'}]，start/end 是行号。"""
    if text is None:
        text, _ = read(path)
        if text is None:
            return []
    s = strip(path, text)
    low = path.lower()
    out = []
    if low.endswith(PY):
        lines = s.split("\n")
        for m in PY_DEF.finditer(s):
            ind = len(m.group(1).expandtabs())
            start = line_of(s, m.start())
            end = start
            for k in range(start, len(lines)):
                t = lines[k]
                if t.strip() and len(t.expandtabs()) - len(t.expandtabs().lstrip()) <= ind:
                    break
                end = k + 1
            kind = "class" if m.group(2) == "class" else ("method" if ind else "function")
            sig = text.split("\n")[start - 1].strip()
            out.append({"kind": kind, "name": m.group(3), "start": start, "end": end, "sig": sig[:160]})
        return out
    if low.endswith(C_LIKE):
        for m in C_DEFINE.finditer(text):
            out.append({"kind": "macro", "name": m.group(1), "start": line_of(text, m.start()), "end": line_of(text, m.start()),
                        "sig": ("#define %s%s %s" % (m.group(1), m.group(2) or "", m.group(3).strip()))[:160]})
        for m in C_TYPE.finditer(s):
            ob = s.find("{", m.start())
            out.append({"kind": m.group(1), "name": m.group(2), "start": line_of(s, m.start()),
                        "end": line_of(s, match_brace(s, ob)), "sig": "%s %s" % (m.group(1), m.group(2))})
        for m in C_FUNC.finditer(s):
            name = m.group(2)
            short = name.split("::")[-1]
            if short in KEYWORDS or short.upper() == short and len(short) > 3 and "_" in short and not m.group(1):
                continue
            before = (m.group(1) or "").strip()
            if re.search(r"\b(return|else|new|throw)\s*$", before) or before.endswith("="):
                continue
            ob = m.end() - 1
            start = line_of(s, m.start(2))
            sig = " ".join(text.split("\n")[start - 1].split())
            out.append({"kind": "function", "name": name, "start": start, "end": line_of(s, match_brace(s, ob)), "sig": sig[:160]})
        out.sort(key=lambda d: d["start"])
        # 去掉嵌在别的函数体里的「函数」（多半是宏调用后面跟着大括号之类的误判），类/命名空间里的方法保留
        funcs = [d for d in out if d["kind"] == "function"]
        keep = []
        for d in out:
            if d["kind"] == "function" and any(f is not d and f["start"] < d["start"] and f["end"] >= d["end"] for f in funcs):
                continue
            keep.append(d)
        return keep
    return out


def enclosing(defs, line):
    best = None
    for d in defs:
        if d["kind"] in ("function", "method") and d["start"] <= line <= d["end"]:
            if best is None or d["start"] >= best["start"]:
                best = d
    return best


CALL_RE = re.compile(r"(?<![\w.>:])(?:[A-Za-z_]\w*::)*([A-Za-z_]\w*)\s*\(")
CALL_ANY = re.compile(r"\b([A-Za-z_]\w*)\s*\(")


def build_graph(root, globs=None):
    """返回 (defs_by_name {名字: [(文件, def)]}, calls {(文件, 函数名): [(被调用名, 行号)]})。只算项目里自己定义的函数。"""
    files = {}
    defs_by_name = {}
    for p in walk(root, CODE, globs=globs):
        text, enc = read(p)
        if text is None:
            continue
        ds = definitions(p, text)
        files[p] = (text, strip(p, text), ds)
        for d in ds:
            if d["kind"] in ("function", "method"):
                defs_by_name.setdefault(d["name"].split("::")[-1], []).append((p, d))
    calls = {}
    for p, (text, s, ds) in files.items():
        lines = s.split("\n")
        for d in ds:
            if d["kind"] not in ("function", "method"):
                continue
            body = "\n".join(lines[d["start"] - 1:d["end"]])
            first = True
            lst = []
            for m in CALL_ANY.finditer(body):
                nm = m.group(1)
                if first and nm == d["name"].split("::")[-1]:
                    first = False
                    continue
                if nm in defs_by_name and nm not in KEYWORDS:
                    lst.append((nm, d["start"] + body.count("\n", 0, m.start())))
            calls[(p, d["name"].split("::")[-1], d["start"])] = lst
    return defs_by_name, calls

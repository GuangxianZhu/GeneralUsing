# -*- coding: utf-8 -*-
"""本地笔记检索：把 Markdown / txt 笔记按标题切成段落，存进 SQLite 全文索引（标准库自带），按关键词搜。

  notes_search.py build  --dir D:\\notes [--dir 另一个文件夹]   第一次建索引（记住这些文件夹）
  notes_search.py update                                       按记住的文件夹重建（笔记改了以后跑）
  notes_search.py search 关键词 [关键词2 ...] [--top 3]
  notes_search.py stats                                        看索引里有什么

索引默认存在 QwenSkills/data/notes.db，可以用 --db 换位置。
"""
import argparse
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.normpath(os.path.join(HERE, "..", "..", "..", "data", "notes.db"))
EXTS = (".md", ".markdown", ".txt")


def read_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "cp932", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def split_sections(text, max_len=1500):
    """按 # / ## / ### 标题切；没有标题就按空行攒到 max_len 字一段。返回 [(标题, 正文, 起始行)]。"""
    out, title, buf, start = [], "", [], 1
    for i, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^\s{0,3}(#{1,3})\s+(.+?)\s*#*\s*$", line)
        if m:
            if "".join(buf).strip():
                out.append((title, "\n".join(buf).strip(), start))
            title, buf, start = m.group(2), [], i
        else:
            buf.append(line)
            if sum(len(x) for x in buf) > max_len and not line.strip():
                out.append((title, "\n".join(buf).strip(), start))
                buf, start = [], i + 1
    if "".join(buf).strip():
        out.append((title, "\n".join(buf).strip(), start))
    return out


def has_trigram(con):
    try:
        con.execute("CREATE VIRTUAL TABLE temp.t USING fts5(x, tokenize='trigram')")
        con.execute("DROP TABLE temp.t")
        return True
    except sqlite3.OperationalError:
        return False


def build(db, dirs):
    dirs = [os.path.abspath(d) for d in dirs]
    for d in dirs:
        if not os.path.isdir(d):
            sys.exit("文件夹不存在：%s" % d)
    os.makedirs(os.path.dirname(db), exist_ok=True)
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    tok = "trigram" if has_trigram(con) else "unicode61"
    con.execute("CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT)")
    con.execute("CREATE VIRTUAL TABLE sec USING fts5(path UNINDEXED, line UNINDEXED, title, body, tokenize='%s')" % tok)
    con.executemany("INSERT INTO meta VALUES(?,?)", [("dirs", "\n".join(os.path.abspath(d) for d in dirs)), ("tokenizer", tok)])
    nfile = nsec = 0
    for d in dirs:
        for root, subdirs, names in os.walk(d):
            subdirs[:] = [x for x in subdirs if not x.startswith(".")]
            for n in names:
                if not n.lower().endswith(EXTS):
                    continue
                p = os.path.join(root, n)
                try:
                    secs = split_sections(read_text(p))
                except OSError:
                    continue
                nfile += 1
                for title, body, line in secs:
                    con.execute("INSERT INTO sec VALUES(?,?,?,?)", (p, line, title, body))
                    nsec += 1
    con.commit()
    print("索引建好了：%d 个文件，%d 个段落 → %s（分词：%s）" % (nfile, nsec, db, tok))


def search(db, terms, top, width):
    if not os.path.exists(db):
        sys.exit("还没建索引。先运行：notes_search.py build --dir 笔记文件夹")
    con = sqlite3.connect(db)
    tok = dict(con.execute("SELECT k, v FROM meta")).get("tokenizer")
    terms = [t for t in terms if t.strip()]
    long_terms = [t for t in terms if len(t) >= 3 or tok != "trigram"]
    rows = []
    if long_terms and len(long_terms) == len(terms):
        q = " AND ".join('"%s"' % t.replace('"', '""') for t in terms)
        try:
            rows = con.execute("SELECT path, line, title, body, bm25(sec, 0, 0, 5.0, 1.0) FROM sec WHERE sec MATCH ? "
                               "ORDER BY 5 LIMIT ?", (q, top)).fetchall()
        except sqlite3.OperationalError:
            rows = []
    if not rows:   # 有两个字以下的词（三字分词搜不了），或者全文检索没结果：退回逐段包含匹配，按命中次数排
        cond = " OR ".join("(title LIKE ? OR body LIKE ?)" for _ in terms)
        args = [x for t in terms for x in ("%" + t + "%",) * 2]
        cand = con.execute("SELECT path, line, title, body FROM sec WHERE " + cond, args).fetchall()
        scored = []
        for p, line, title, body in cand:
            s = sum(3 * title.count(t) + body.count(t) for t in terms) + 10 * sum(1 for t in terms if t in title + body)
            scored.append((p, line, title, body, -s))
        rows = sorted(scored, key=lambda r: r[4])[:top]
    if not rows:
        print("没搜到「%s」。换个说法，或者少给几个词。" % " ".join(terms))
        return
    print("「%s」找到 %d 段：" % (" ".join(terms), len(rows)))
    for n, (p, line, title, body, _) in enumerate(rows, 1):
        pos = min([body.find(t) for t in terms if t in body] or [0])
        lo = max(0, pos - width // 3)
        snippet = body[lo:lo + width].replace("\n", " ")
        print("\n[%d] %s（第 %s 行）  ## %s\n%s%s%s" % (n, p, line, title or "（无标题）", "…" if lo else "", snippet,
                                                  "…" if lo + width < len(body) else ""))


def main():
    ap = argparse.ArgumentParser(description="本地笔记全文检索", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["build", "update", "search", "stats"])
    ap.add_argument("terms", nargs="*", help="search 的关键词")
    ap.add_argument("--dir", action="append", default=[], help="笔记文件夹（build 用，可以写多个）")
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--width", type=int, default=400, help="每段最多显示多少字，默认 400")
    a = ap.parse_args()
    a.db = os.path.abspath(a.db)
    if a.mode == "build":
        if not a.dir:
            sys.exit("build 要给 --dir 笔记文件夹")
        build(a.db, a.dir)
    elif a.mode == "update":
        if not os.path.exists(a.db):
            sys.exit("还没建过索引，先 build --dir 笔记文件夹")
        dirs = dict(sqlite3.connect(a.db).execute("SELECT k, v FROM meta")).get("dirs", "").split("\n")
        build(a.db, [d for d in dirs if d])
    elif a.mode == "stats":
        if not os.path.exists(a.db):
            sys.exit("还没建索引。")
        con = sqlite3.connect(a.db)
        meta = dict(con.execute("SELECT k, v FROM meta"))
        nf, ns = con.execute("SELECT COUNT(DISTINCT path), COUNT(*) FROM sec").fetchone()
        print("索引：%s\n文件夹：%s\n%d 个文件，%d 个段落，分词：%s" % (a.db, meta.get("dirs", "").replace("\n", "；"), nf, ns, meta.get("tokenizer")))
    else:
        if not a.terms:
            sys.exit("search 要给关键词")
        search(a.db, a.terms, a.top, a.width)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

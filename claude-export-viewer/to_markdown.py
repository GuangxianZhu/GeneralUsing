"""把 Claude 导出的 zip / conversations.json 转成一堆 Markdown 文件。

用法: python to_markdown.py 导出文件夹或zip [更多...] [-o 输出文件夹]
只用标准库。
"""
import argparse
import json
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path


DATA_EXT = (".json", ".jsonl", ".ndjson")


def parse_text(text: str):
    text = text.lstrip("\ufeff")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        out = []
        for line in text.splitlines():
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        if not out:
            raise ValueError("不是 JSON")
        return out


def expand(paths):
    """文件夹 → 里面的 zip/json 文件"""
    out = []
    for p in paths:
        if p.is_dir():
            out += sorted(x for x in p.iterdir() if x.suffix.lower() in (".zip",) + DATA_EXT)
        else:
            out.append(p)
    return out


def load_items(path: Path):
    """返回 (显示名, 值) 列表，zip 里的每个 json/jsonl 各一项"""
    out = []
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                low = name.lower()
                if low.endswith(DATA_EXT) and not low.startswith("__macosx/") and not low.split("/")[-1].startswith("."):
                    try:
                        out.append((f"{path.name} › {name}", parse_text(z.read(name).decode("utf-8", "replace"))))
                    except ValueError:
                        out.append((f"{path.name} › {name}", None))
    else:
        try:
            out.append((path.name, parse_text(path.read_text(encoding="utf-8", errors="replace"))))
        except ValueError:
            out.append((path.name, None))
    return out


def is_code_line(o):
    return isinstance(o, dict) and isinstance(o.get("message"), dict) and o["message"].get("role") in ("user", "assistant")


def first_text(content):
    if isinstance(content, str):
        return content
    for b in content or []:
        if isinstance(b, dict) and b.get("type") == "text" and b.get("text"):
            return b["text"]
    return ""


def code_session(lines, fallback):
    """Claude Code 会话记录 → 和普通对话一样的结构"""
    msgs, title, times = [], "", []
    for i, o in enumerate(lines):
        if isinstance(o, dict) and o.get("type") == "summary" and o.get("summary") and not title:
            title = o["summary"]
        if not is_code_line(o):
            continue
        m = o["message"]
        content = [{"type": "text", "text": m["content"]}] if isinstance(m.get("content"), str) else (m.get("content") or [])
        only_results = content and all(isinstance(b, dict) and b.get("type") == "tool_result" for b in content)
        sender = "human" if m["role"] == "user" and not only_results else "assistant"
        t = o.get("timestamp") or ""
        if t:
            times.append(t)
        if sender == "human" and not title:
            tx = " ".join(first_text(content).split())
            if tx and not tx.startswith("<"):
                title = tx[:60]
        msgs.append({"uuid": str(o.get("uuid", i)), "sender": sender, "created_at": t, "content": content})
    if not msgs:
        return None
    sid = next((o.get("sessionId") for o in lines if isinstance(o, dict) and o.get("sessionId")), fallback)
    return {"uuid": f"code:{sid}", "name": "[Code] " + (title or fallback),
            "created_at": min(times) if times else "", "updated_at": max(times) if times else "", "chat_messages": msgs}


SKIP_KEY = re.compile(r"(^|_)(id|uuid|type|kind|status|created_at|updated_at|timestamp|date|time)$", re.I)


def loose_texts(v, out, key=""):
    if isinstance(v, str):
        if v.strip() and not SKIP_KEY.search(key):
            out.append(v)
    elif isinstance(v, list):
        for x in v:
            loose_texts(x, out, key)
    elif isinstance(v, dict):
        for k, x in v.items():
            loose_texts(x, out, k)
    return out


class Store:
    def __init__(self):
        self.convs, self.projects, self.memories, self.unknown = {}, [], [], []

    def add_conv(self, c):
        cid = c.get("uuid") or str(id(c))
        old = self.convs.get(cid)
        nt, ot = c.get("updated_at") or "", (old or {}).get("updated_at") or ""
        if not old or nt > ot or (nt == ot and len(c.get("chat_messages") or []) > len(old.get("chat_messages") or [])):
            self.convs[cid] = c

    def absorb(self, v, hint, base):
        n = 0
        if isinstance(v, list):
            if any(is_code_line(o) for o in v):
                groups = {}
                default = next((o.get("sessionId") for o in v if isinstance(o, dict) and o.get("sessionId")), "_")
                for o in v:
                    groups.setdefault((o.get("sessionId") if isinstance(o, dict) else None) or default, []).append(o)
                for ls in groups.values():
                    c = code_session(ls, base)
                    if c:
                        self.add_conv(c)
                        n += 1
                return n
            for x in v:
                n += self.absorb(x, hint, base)
        elif isinstance(v, dict):
            if isinstance(v.get("chat_messages"), list):
                self.add_conv(v)
                return 1
            if (isinstance(v.get("docs"), list) or "prompt_template" in v) and "chat_messages" not in v:
                self.projects.append(v)
                return 1
            if "conversations_memory" in v or "project_memories" in v:
                if v.get("conversations_memory"):
                    self.memories.append(("全局记忆", v["conversations_memory"]))
                for k, x in (v.get("project_memories") or {}).items():
                    self.memories.append((f"项目记忆 {k}", str(x)))
                return 1
            for k in ("conversations", "projects", "memories", "items", "data"):
                if isinstance(v.get(k), list):
                    n += self.absorb(v[k], hint, base)
        if not n and hint == "memories" and v is not None:
            for t in loose_texts(v, []):
                self.memories.append(("记忆", t))
                n += 1
        return n


def fmt_time(iso: str) -> str:
    if not iso:
        return ""
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return iso


def result_text(content) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return "" if content is None else json.dumps(content, ensure_ascii=False, indent=2)
    parts = []
    for c in content:
        if isinstance(c, str):
            parts.append(c)
        elif isinstance(c, dict):
            if c.get("type") == "text":
                parts.append(c.get("text") or "")
            elif c.get("title") or c.get("url"):
                parts.append("\n".join(str(x) for x in (c.get("title"), c.get("url"), c.get("text")) if x))
            else:
                parts.append(json.dumps(c, ensure_ascii=False, indent=2))
    return "\n\n".join(p for p in parts if p)


def fence(text: str, lang: str = "") -> str:
    """代码块：内容里有 ``` 时自动加长围栏"""
    n = 3
    while "`" * n in text:
        n += 1
    return "`" * n + lang + "\n" + text + "\n" + "`" * n


def message_md(m: dict) -> str:
    role = "我" if m.get("sender") == "human" else "Claude"
    lines = [f"## {role} · {fmt_time(m.get('created_at', ''))}", ""]
    blocks = m.get("content") if isinstance(m.get("content"), list) else []
    wrote = False
    for b in blocks:
        if not isinstance(b, dict):
            continue
        t = b.get("type")
        if t == "text" and (b.get("text") or "").strip():
            lines += [b["text"], ""]
            wrote = True
        elif t == "thinking":
            lines += ["<details><summary>思考过程</summary>", "", fence(b.get("thinking") or ""), "", "</details>", ""]
        elif t == "tool_use":
            inp = json.dumps(b.get("input") or {}, ensure_ascii=False, indent=2)
            lines += [f"<details><summary>🔧 调用工具 {b.get('name', '')}</summary>", "", fence(inp, "json"), "", "</details>", ""]
        elif t == "tool_result":
            lines += [f"<details><summary>📎 工具结果 {b.get('name', '')}</summary>", "", fence(result_text(b.get("content"))), "", "</details>", ""]
    if not wrote and (m.get("text") or "").strip() and not any(isinstance(b, dict) and b.get("type") == "text" for b in blocks):
        lines += [m["text"], ""]
    for a in m.get("attachments") or []:
        name = a.get("file_name", "")
        content = a.get("extracted_content") or ""
        if content:
            lines += [f"<details><summary>📄 附件 {name}</summary>", "", fence(content), "", "</details>", ""]
        else:
            lines += [f"> 📄 附件 {name}（导出不含内容）", ""]
    files = [f.get("file_name", "") for f in (m.get("files") or []) if isinstance(f, dict)]
    if files:
        lines += ["> 🖼 文件：" + "、".join(files) + "（导出不含原文件）", ""]
    return "\n".join(lines)


BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(s: str, limit: int = 60) -> str:
    s = BAD.sub("_", s).strip().strip(".")
    return (s[:limit].rstrip() or "untitled")


def main():
    ap = argparse.ArgumentParser(description="Claude 导出数据 → Markdown")
    ap.add_argument("files", nargs="+", type=Path, help="导出的 zip / json，或放着它们的文件夹")
    ap.add_argument("-o", "--out", type=Path, default=None, help="输出文件夹（默认：导出文件旁边的 claude-markdown）")
    args = ap.parse_args()

    files = expand(args.files)
    first = args.files[0].resolve()
    out = args.out or (first if first.is_dir() else first.parent) / "claude-markdown"
    st = Store()
    for p in files:
        if not p.exists():
            sys.exit(f"找不到文件: {p}")
        print("读取", p.name)
        for name, data in load_items(p):
            low = name.lower()
            hint = "memories" if "memor" in low else "projects" if "project" in low else ""
            base = re.sub(r"\.(json|jsonl|ndjson)$", "", name.split("/")[-1].split(" › ")[-1], flags=re.I)
            if data is None or not st.absorb(data, hint, base):
                st.unknown.append(name)
    convs, projects, memories = st.convs, st.projects, st.memories
    if st.unknown:
        print("没认出来、已跳过：")
        for u in st.unknown:
            print("  ", u)
    if not convs:
        sys.exit("没找到对话数据")

    out.mkdir(parents=True, exist_ok=True)
    used = set()
    index = ["# Claude 对话目录", "", f"共 {len(convs)} 个对话", ""]
    last_month = None
    for c in sorted(convs.values(), key=lambda x: x.get("updated_at") or "", reverse=True):
        title = (c.get("name") or "").strip() or "(无标题)"
        created = fmt_time(c.get("created_at", ""))
        updated = fmt_time(c.get("updated_at", ""))
        month = (updated or "未知")[:7]
        day = (updated or "0000-00-00")[:10]
        base = f"{month}/{day}_{safe_name(title)}"
        rel, n = base + ".md", 2
        while rel.lower() in used:
            rel, n = f"{base}_{n}.md", n + 1
        used.add(rel.lower())

        msgs = c.get("chat_messages") or []
        body = [f"# {title}", "", f"创建 {created} · 更新 {updated} · {len(msgs)} 条消息", ""]
        if c.get("summary"):
            body += ["> " + c["summary"].replace("\n", "\n> "), ""]
        body += [message_md(m) for m in msgs]
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(body), encoding="utf-8")

        if month != last_month:
            index += ["", f"## {month}", ""]
            last_month = month
        index.append(f"- [{title}]({rel.replace(' ', '%20')}) · {updated}")

    for p in projects:
        name = safe_name((p.get("name") or "").strip() or "project")
        pdir = out / "_projects" / name
        pdir.mkdir(parents=True, exist_ok=True)
        info = [f"# {p.get('name', '')}", "", p.get("description") or "", ""]
        if p.get("prompt_template"):
            info += ["## 项目指令", "", fence(p["prompt_template"]), ""]
        (pdir / "_项目说明.md").write_text("\n".join(info), encoding="utf-8")
        for d in p.get("docs") or []:
            (pdir / safe_name(d.get("filename") or "doc.txt", 100)).write_text(d.get("content") or "", encoding="utf-8")

    if memories:
        mem = ["# 记忆", ""]
        for title, text in memories:
            mem += [f"## {title}", "", text, ""]
        (out / "_记忆.md").write_text("\n".join(mem), encoding="utf-8")

    (out / "_目录.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"完成：{len(convs)} 个对话、{len(projects)} 个项目 → {out}")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""审核：模型记下的经验、存的例子、起草的技能，都先进待审区，人（或 Claude）看过才生效。"""
import datetime
import os
import shutil

from . import skills as sk


def pending(cfg):
    """返回 (待审经验 [(skill, 行)], 待审例子 [(skill, 文件路径)], 草稿 [目录])。"""
    found, _ = sk.scan(cfg["skills_dir"])
    lessons, examples = [], []
    for s in found.values():
        for x in s.lessons()[1]:
            lessons.append((s, x))
        d = os.path.join(s.path, "examples", "_pending")
        if os.path.isdir(d):
            for n in sorted(os.listdir(d)):
                if not n.endswith(".title.txt"):
                    examples.append((s, os.path.join(d, n)))
    dd = os.path.join(cfg["skills_dir"], "_drafts")
    drafts = [os.path.join(dd, n) for n in sorted(os.listdir(dd))] if os.path.isdir(dd) else []
    drafts = [d for d in drafts if os.path.exists(os.path.join(d, "SKILL.md"))]
    return lessons, examples, drafts


def _title(path):
    t = path + ".title.txt"
    return open(t, encoding="utf-8").read().strip() if os.path.exists(t) else ""


def _ask(prompt, choices):
    while True:
        a = input(prompt).strip().lower()
        if a in choices:
            return a
        print("  输入 %s 之一" % " / ".join(choices))


def interactive(cfg):
    lessons, examples, drafts = pending(cfg)
    if not (lessons or examples or drafts):
        print("没有待审的东西。")
        return
    print("待审：经验 %d 条，例子 %d 个，技能草稿 %d 个。\n" % (len(lessons), len(examples), len(drafts)))
    for s, line in lessons:
        print("[经验 · %s] %s" % (s.name, line))
        a = _ask("  y 确认 / n 删掉 / e 改写后确认 / s 跳过 / q 退出：", ("y", "n", "e", "s", "q"))
        if a == "q":
            return
        if a == "s":
            continue
        conf, pend = s.lessons()
        if line in pend:
            pend.remove(line)
        if a in ("y", "e"):
            text = line.split("] ", 1)[-1] if line.startswith("[") else line
            if a == "e":
                text = input("  新写法：").strip() or text
            conf.append(text)
        sk.write_lessons(s.lessons_path, conf, pend)
    for s, path in examples:
        print("[例子 · %s] %s  %s" % (s.name, os.path.basename(path), _title(path)))
        a = _ask("  y 收进 examples / n 删掉 / s 跳过 / q 退出：", ("y", "n", "s", "q"))
        if a == "q":
            return
        if a == "y":
            shutil.move(path, os.path.join(s.path, "examples", os.path.basename(path)))
        if a in ("y", "n"):
            if os.path.exists(path + ".title.txt"):
                os.remove(path + ".title.txt")
            if a == "n" and os.path.exists(path):
                os.remove(path)
    for d in drafts:
        meta, body = sk.parse_skill_md(os.path.join(d, "SKILL.md"))
        print("[技能草稿] %s：%s\n%s\n" % (meta.get("name", os.path.basename(d)), meta.get("description", ""), body[:600]))
        a = _ask("  y 收进技能库 / n 删掉 / s 跳过 / q 退出：", ("y", "n", "s", "q"))
        if a == "q":
            return
        dst = os.path.join(cfg["skills_dir"], os.path.basename(d))
        if a == "y":
            if os.path.exists(dst):
                print("  技能库里已经有 %s 了，跳过。" % os.path.basename(d))
            else:
                shutil.move(d, dst)
        elif a == "n":
            shutil.rmtree(d)
    print("审核完了。")


def export(cfg):
    """把待审的东西汇总成一个 Markdown，推到 GitHub 以后可以让 Claude 帮忙审。"""
    lessons, examples, drafts = pending(cfg)
    out = ["# 待审汇总（%s）\n" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M")]
    out.append("## 经验（%d 条）\n" % len(lessons))
    out += ["- `%s` %s" % (s.name, x) for s, x in lessons]
    out.append("\n## 例子（%d 个）\n" % len(examples))
    for s, p in examples:
        out.append("### `%s` / %s  %s\n" % (s.name, os.path.basename(p), _title(p)))
        try:
            out.append("```\n%s\n```\n" % open(p, encoding="utf-8").read()[:4000])
        except UnicodeDecodeError:
            out.append("（二进制文件）\n")
    out.append("\n## 技能草稿（%d 个）\n" % len(drafts))
    for d in drafts:
        out.append("### %s\n\n```markdown\n%s\n```\n" % (os.path.basename(d), open(os.path.join(d, "SKILL.md"), encoding="utf-8").read()))
    path = os.path.join(os.path.dirname(cfg["skills_dir"]), "review", "待审汇总.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    return path

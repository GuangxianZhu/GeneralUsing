# -*- coding: utf-8 -*-
"""技能库：扫描 skills/ 下的每个文件夹，读 SKILL.md 的头部，按需加载正文、脚本、例子和经验。

一个技能的目录：
    skills/<名字>/
        SKILL.md      头部 name / description / keywords，正文写步骤和坑
        scripts/      现成脚本，模型用 run_skill_script 直接运行，不用读
        examples/     验证过的例子，模型照着改
        LESSONS.md    已确认的经验（提交到仓库）
        LESSONS.pending.md  待审的经验，record_lesson 自动追加，只在本机（.gitignore 里）
以下划线开头的文件夹（比如 _drafts）不算技能。
"""
import datetime
import os
import re

LESSON_HEAD = "# 经验\n\n## 已确认\n\n## 待审\n"


class Skill:
    def __init__(self, path):
        self.path = path
        self.dirname = os.path.basename(path)
        self.meta, self.body = parse_skill_md(os.path.join(path, "SKILL.md"))
        self.name = self.meta.get("name") or self.dirname
        self.description = self.meta.get("description", "")
        kw = self.meta.get("keywords", "")
        self.keywords = [k.strip() for k in re.split(r"[,，、\[\]]", kw) if k.strip()]

    def files(self, sub):
        d = os.path.join(self.path, sub)
        if not os.path.isdir(d):
            return []
        out = []
        for root, dirs, names in os.walk(d):
            dirs[:] = [x for x in dirs if not x.startswith(("_", "."))]   # _pending 待审区、__pycache__ 不列
            for n in sorted(names):
                if n.endswith((".pyc",)) or n.startswith((".", "_")):   # _seqlib.py 这类内部模块不列
                    continue
                out.append(os.path.relpath(os.path.join(root, n), self.path).replace("\\", "/"))
        return sorted(out)

    @property
    def lessons_path(self):
        return os.path.join(self.path, "LESSONS.md")          # 已确认的经验，跟着仓库走

    @property
    def pending_path(self):
        return os.path.join(self.path, "LESSONS.pending.md")  # 待审的经验，只在本机（不提交，git pull 不会被它挡住）

    def lessons(self):
        conf, old_pend = parse_lessons(self.lessons_path)    # 旧版把待审也写在 LESSONS.md 里，照样读出来
        _, pend = parse_lessons(self.pending_path)
        return conf, old_pend + [x for x in pend if x not in old_pend]

    def write_lessons(self, conf, pend):
        _, old_pend = parse_lessons(self.lessons_path)
        cur_conf = parse_lessons(self.lessons_path)[0]
        if conf != cur_conf or old_pend:                     # 只在已确认的变了（或要搬走旧的待审）时才动 LESSONS.md
            with open(self.lessons_path, "w", encoding="utf-8", newline="\n") as f:
                f.write("# 经验\n\n## 已确认\n\n")
                f.writelines("- %s\n" % x for x in conf)
        if pend:
            with open(self.pending_path, "w", encoding="utf-8", newline="\n") as f:
                f.write("# 待审经验（只在本机，审核后搬进 LESSONS.md）\n\n## 待审\n\n")
                f.writelines("- %s\n" % x for x in pend)
        elif os.path.exists(self.pending_path):
            os.remove(self.pending_path)


def parse_skill_md(path):
    """返回 (头部字典, 正文)。头部是 --- 包起来的 key: value，不依赖 yaml。"""
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    meta, body = {}, text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if m:
        body = text[m.end():]
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip().strip('"')
    return meta, body.strip()


def scan(skills_dir):
    """返回 {名字: Skill}。SKILL.md 坏了的跳过并记下原因。"""
    out, bad = {}, []
    if not os.path.isdir(skills_dir):
        return out, bad
    for d in sorted(os.listdir(skills_dir)):
        p = os.path.join(skills_dir, d)
        if d.startswith((".", "_")) or not os.path.isdir(p):
            continue
        if not os.path.exists(os.path.join(p, "SKILL.md")):
            bad.append("%s：没有 SKILL.md" % d)
            continue
        try:
            s = Skill(p)
        except Exception as e:  # noqa
            bad.append("%s：SKILL.md 读不了（%s）" % (d, e))
            continue
        if not s.description:
            bad.append("%s：SKILL.md 头部缺 description" % d)
        out[s.name] = s
    return out, bad


# ---------- 路由：技能多的时候只把相关的放进提示 ----------

def _grams(text):
    text = (text or "").lower()
    words = set(re.findall(r"[a-z0-9_\-\.]{2,}", text))
    han = re.findall(r"[一-鿿぀-ヿ]+", text)
    for seg in han:
        if len(seg) == 1:
            words.add(seg)
        words.update(seg[i:i + 2] for i in range(len(seg) - 1))
    return words


def score(skill, query):
    q = _grams(query)
    if not q:
        return 0
    s = len(q & _grams(skill.name + " " + skill.description))
    s += 3 * sum(1 for k in skill.keywords if k.lower() in (query or "").lower())
    return s


def rank(skills, query, k=None):
    items = sorted(skills.values(), key=lambda s: (-score(s, query), s.name))
    return items[:k] if k else items


def catalog_text(skills, query="", limit=25):
    """系统提示里的技能清单：每个技能一行。"""
    if not skills:
        return "（技能库是空的）"
    items = rank(skills, query, limit) if len(skills) > limit else sorted(skills.values(), key=lambda s: s.name)
    lines = ["- %s：%s" % (s.name, s.description) for s in items]
    if len(skills) > limit:
        lines.append("（一共 %d 个技能，上面只列了和任务最相关的 %d 个；用 list_skills 加关键词搜其余的）" % (len(skills), limit))
    return "\n".join(lines)


# ---------- 经验 ----------

def parse_lessons(path):
    """返回 (已确认列表, 待审列表)，每项是一行文字（去掉开头的「- 」）。"""
    if not os.path.exists(path):
        return [], []
    sec, conf, pend = None, [], []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            t = line.strip()
            if t.startswith("## "):
                sec = "conf" if "已确认" in t else "pend" if "待审" in t else None
            elif t.startswith("- ") and sec:
                (conf if sec == "conf" else pend).append(t[2:].strip())
    return conf, pend


def write_lessons(path, conf, pend):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("# 经验\n\n## 已确认\n\n")
        f.writelines("- %s\n" % x for x in conf)
        f.write("\n## 待审\n\n")
        f.writelines("- %s\n" % x for x in pend)


def add_lesson(skill, problem, fix, source=""):
    conf, pend = skill.lessons()
    line = "问题：%s → 改法：%s" % (" ".join(problem.split()), " ".join(fix.split()))
    if any(line in x for x in conf + pend):
        return False
    tag = datetime.date.today().isoformat() + ("，" + source if source else "")
    pend.append("[%s] %s" % (tag, line))
    skill.write_lessons(conf, pend)
    return True


def load_text(skill, cfg):
    """load_skill 返回给模型的文字：正文 + 文件清单 + 经验。"""
    body = skill.body
    limit = int(cfg["skill_max_chars"])
    note = ""
    if len(body) > limit:
        body = body[:limit]
        note = "\n…（SKILL.md 太长，后面截掉了。用 read_skill_file 读 SKILL.md 看全文）"
    parts = ["# 技能：%s\n%s%s" % (skill.name, body, note)]
    scripts, examples = skill.files("scripts"), skill.files("examples")
    refs = [f for f in skill.files("reference")]
    if scripts:
        parts.append("## 现成脚本（用 run_skill_script 运行，加 --help 看参数）\n" + "\n".join("- " + s for s in scripts))
    if examples or refs:
        parts.append("## 例子和参考（用 read_skill_file 读）\n" + "\n".join("- " + s for s in examples + refs))
    conf, pend = skill.lessons()
    if conf:
        parts.append("## 踩过的坑（已确认）\n" + "\n".join("- " + x for x in conf))
    if pend and cfg.get("use_pending_lessons", True):
        parts.append("## 踩过的坑（未审核，可能不准，仅供参考）\n" + "\n".join("- " + x for x in pend[-10:]))
    return "\n\n".join(parts)

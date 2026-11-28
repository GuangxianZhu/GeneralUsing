# -*- coding: utf-8 -*-
"""给模型用的工具：定义（schema）+ 实现。每个工具返回一段文字。"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

from . import skills as sk


def _fn(name, desc, props=None, required=None):
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props or {}, "required": required or []}}}


S = {"type": "string"}
ARGS = {"type": "array", "items": {"type": "string"}, "description": "命令行参数，每个参数一项，比如 [\"data.csv\", \"--top\", \"5\"]"}

SKILL_SPECS = [
    _fn("list_skills", "列出技能库里的技能（名字和一句话说明）。带关键词时按相关程度排序。",
        {"query": dict(S, description="可选：关键词，中英文都行")}),
    _fn("load_skill", "加载一个技能：返回它的步骤、注意事项、现成脚本清单、例子清单和踩过的坑。动手之前先加载相关技能。",
        {"name": dict(S, description="技能名，和清单里一字不差")}, ["name"]),
    _fn("read_skill_file", "读技能目录里的文件（例子、参考资料、脚本源码），带行号。",
        {"skill": S, "path": dict(S, description="相对技能目录的路径，比如 examples/basic.py")}, ["skill", "path"]),
    _fn("run_skill_script", "运行技能自带的脚本（工作目录是本次任务的工作区）。不知道参数就先传 [\"--help\"]。",
        {"skill": S, "script": dict(S, description="比如 scripts/csv_profile.py"), "args": ARGS}, ["skill", "script"]),
    _fn("record_lesson", "记一条经验：遇到一个报错或坑、并且已经修好之后调用。写清楚现象和改法，以后做同类任务会自动看到。没修好的不要记。",
        {"skill": dict(S, description="这条经验属于哪个技能"),
         "problem": dict(S, description="现象：报了什么错 / 出了什么问题，一句话"),
         "fix": dict(S, description="改法：怎么改好的，一句话")}, ["skill", "problem", "fix"]),
    _fn("save_example", "把工作区里一个已经验证能用的文件存成某个技能的例子（进待审区，审核后生效）。",
        {"skill": S, "file": dict(S, description="工作区里的文件名"), "title": dict(S, description="这个例子做什么，一句话")},
        ["skill", "file", "title"]),
    _fn("draft_skill", "技能库里没有合适的技能、而这次的做法以后还用得上时，起草一个新技能（进 skills/_drafts，审核后生效）。写法先 load_skill(\"skill-writer\")。",
        {"name": dict(S, description="英文小写，单词用 - 连接"), "description": dict(S, description="一句话：什么时候用"),
         "keywords": dict(S, description="关键词，逗号隔开"), "body": dict(S, description="SKILL.md 正文（Markdown）")},
        ["name", "description", "body"]),
]

WORK_SPECS = [
    _fn("list_files", "列出本次任务工作区里的文件。"),
    _fn("read_file", "读工作区里的文件，带行号。", {"name": S}, ["name"]),
    _fn("write_file", "写整个文件（覆盖）。", {"name": S, "content": S}, ["name", "content"]),
    _fn("edit_file", "改文件里的一小段：把 old 换成 new。old 必须和原文一字不差，而且只出现一次。",
        {"name": S, "old": S, "new": S}, ["name", "old", "new"]),
    _fn("run_python", "运行工作区里的一个 .py 文件，返回输出和报错。", {"file": S, "args": ARGS}, ["file"]),
    _fn("finish", "全部做完后调用。", {"summary": dict(S, description="做了什么、结果在哪个文件，几句话"),
                                   "unresolved": dict(S, description="没解决的问题，没有就留空")}, ["summary"]),
]


def specs(use_skills=True):
    return (SKILL_SPECS if use_skills else []) + WORK_SPECS


class Job:
    def __init__(self, path, cfg, use_skills=True):
        self.path = os.path.abspath(path)
        self.work = os.path.join(self.path, "work")
        os.makedirs(self.work, exist_ok=True)
        self.cfg = cfg
        self.use_skills = use_skills
        self.skills, self.bad_skills = sk.scan(cfg["skills_dir"]) if use_skills else ({}, [])
        self.state = {"loaded": [], "lessons": 0, "errors": 0, "finished": False, "summary": "", "unresolved": ""}
        self.images = []          # 这一轮工具产出的图片，工具循环取走后清空

    def file(self, name):
        return os.path.join(self.path, name)

    def save(self):
        with open(self.file("state.json"), "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=1)


def new_job(cfg, task, use_skills=True, tag=""):
    slug = re.sub(r"[^\w一-鿿]+", "_", task)[:20].strip("_") or "task"
    name = datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + (tag + "_" if tag else "") + slug
    return Job(os.path.join(cfg["jobs_dir"], name), cfg, use_skills)


# ---------- 小工具 ----------

def _inside(base, rel):
    """rel 必须落在 base 里面，返回绝对路径；否则 None。"""
    if not rel or os.path.isabs(rel):
        return None
    p = os.path.realpath(os.path.join(base, rel))
    b = os.path.realpath(base)
    return p if p == b or p.startswith(b + os.sep) else None


def _numbered(text, limit=8000):
    lines = text.splitlines()
    out = "\n".join("%4d| %s" % (i + 1, l) for i, l in enumerate(lines))
    if len(out) > limit:
        out = out[:limit] + "\n…（太长，后面省略。共 %d 行）" % len(lines)
    return out or "（空文件）"


def _cut(text, limit=4000):
    text = text or ""
    if len(text) <= limit:
        return text
    return text[:limit // 2] + "\n…（中间省略 %d 字）…\n" % (len(text) - limit) + text[-limit // 2:]


def _take_images(job, out):
    """脚本输出里的「QS_IMAGE: 路径」行：把图片记下来（工具循环会附给模型看），这一行换成一句说明。"""
    lines = []
    for line in out.splitlines():
        if line.startswith("QS_IMAGE:"):
            path = line[9:].strip()
            if not os.path.isabs(path):
                path = os.path.join(job.work, path)
            if os.path.isfile(path):
                job.images.append(path)
                lines.append("（附图：%s）" % os.path.relpath(path, job.work).replace("\\", "/"))
            continue
        lines.append(line)
    return "\n".join(lines)


def _run(job, script, args):
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    try:
        p = subprocess.run([sys.executable, script] + [str(a) for a in (args or [])], cwd=job.work,
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=int(job.cfg["script_timeout"]), env=env)
    except subprocess.TimeoutExpired:
        return False, "超时：运行超过 %s 秒被停掉了。" % job.cfg["script_timeout"]
    ok = p.returncode == 0
    p.stdout = _take_images(job, p.stdout or "")
    head = "运行成功（退出码 0）。" if ok else "运行失败（退出码 %d）。先看最后几行报错。" % p.returncode
    body = ""
    if p.stdout.strip():
        body += "\n[输出]\n" + _cut(p.stdout, 5000)
        if len(p.stdout) > 5000:
            body += ("\n（输出太长，中间一段被省略了，省略的部分你没看到。要用到那部分就缩小范围重跑："
                     "show.py 用 --lines 分段读，code_search.py 加 --glob 或 --max）")
    if p.stderr.strip():
        body += "\n[报错]\n" + _cut(p.stderr, 3000)
    return ok, head + (body or "\n（没有输出）")


def _skill(job, name):
    s = job.skills.get(name)
    if s:
        return s, None
    near = [x.name for x in sk.rank(job.skills, name, 3)]
    return None, "没有叫「%s」的技能。可能是：%s。用 list_skills 看全部。" % (name, "、".join(near) or "（技能库是空的）")


def _args(args):
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = args.split()
    return args if isinstance(args, list) else []


# ---------- 工具实现 ----------

def t_list_skills(job, query=""):
    if not job.skills:
        return "技能库是空的。"
    items = sk.rank(job.skills, query) if query else sorted(job.skills.values(), key=lambda s: s.name)
    lines = []
    for s in items[:40]:
        mark = "（已加载）" if s.name in job.state["loaded"] else ""
        lines.append("- %s%s：%s" % (s.name, mark, s.description))
    return "共 %d 个技能：\n%s\n下一步：用 load_skill 加载要用的那个。" % (len(job.skills), "\n".join(lines))


def t_load_skill(job, name):
    s, err = _skill(job, name)
    if err:
        return err
    if s.name in job.state["loaded"]:
        return "技能「%s」已经加载过了，内容在前面的对话里。需要原文就用 read_skill_file 读 SKILL.md。" % s.name
    job.state["loaded"].append(s.name)
    return sk.load_text(s, job.cfg)


def t_read_skill_file(job, skill, path):
    s, err = _skill(job, skill)
    if err:
        return err
    p = _inside(s.path, path)
    if not p or not os.path.isfile(p):
        files = s.files("scripts") + s.files("examples") + s.files("reference")
        return "技能「%s」里没有文件 %s。有：%s" % (s.name, path, "、".join(["SKILL.md"] + files))
    with open(p, encoding="utf-8", errors="replace") as f:
        return _numbered(f.read())


def t_run_skill_script(job, skill, script, args=None):
    s, err = _skill(job, skill)
    if err:
        return err
    p = _inside(s.path, script)
    if not p or not os.path.isfile(p) or not p.endswith(".py"):
        return "技能「%s」里没有脚本 %s。有：%s" % (s.name, script, "、".join(s.files("scripts")) or "（没有脚本）")
    ok, text = _run(job, p, _args(args))
    if not ok:
        job.state["errors"] += 1
    return text


def t_record_lesson(job, skill, problem, fix):
    s, err = _skill(job, skill)
    if err:
        return err
    if len(problem.strip()) < 4 or len(fix.strip()) < 4:
        return "没记：problem 和 fix 都要写清楚，各一句话。"
    if sk.add_lesson(s, problem, fix, source=os.path.basename(job.path)[16:]):
        job.state["lessons"] += 1
        return "记下了（进待审区，审核后转为已确认）。继续干活。"
    return "这条经验已经有了，没重复记。继续干活。"


def t_save_example(job, skill, file, title):
    s, err = _skill(job, skill)
    if err:
        return err
    src = _inside(job.work, file)
    if not src or not os.path.isfile(src):
        return "工作区里没有文件 %s。" % file
    dst_dir = os.path.join(s.path, "examples", "_pending")
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, os.path.basename(file))
    shutil.copyfile(src, dst)
    with open(dst + ".title.txt", "w", encoding="utf-8") as f:
        f.write(title.strip())
    return "存好了：%s/examples/_pending/%s（审核后生效）。" % (s.name, os.path.basename(file))


def t_draft_skill(job, name, description, body, keywords=""):
    if not re.fullmatch(r"[a-z][a-z0-9\-]{1,40}", name or ""):
        return "name 要用英文小写字母开头，只含小写字母、数字和 -，比如 excel-report。现在是：%r" % name
    if name in job.skills:
        return "已经有叫「%s」的技能了。要补充它就用 record_lesson，或者换个名字。" % name
    d = os.path.join(job.cfg["skills_dir"], "_drafts", name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("---\nname: %s\ndescription: %s\nkeywords: %s\n---\n\n%s\n" % (name, " ".join(description.split()), keywords, body.strip()))
    return "草稿写好了：skills/_drafts/%s/SKILL.md（审核后才会出现在技能库里）。" % name


def t_list_files(job):
    out = []
    for root, _, names in os.walk(job.work):
        for n in sorted(names):
            p = os.path.join(root, n)
            out.append("- %s（%d 字节）" % (os.path.relpath(p, job.work).replace("\\", "/"), os.path.getsize(p)))
    return "\n".join(out) if out else "工作区是空的。"


def t_read_file(job, name):
    p = _inside(job.work, name)
    if not p or not os.path.isfile(p):
        return "工作区里没有文件 %s。\n%s" % (name, t_list_files(job))
    with open(p, encoding="utf-8", errors="replace") as f:
        return _numbered(f.read())


def t_write_file(job, name, content):
    p = _inside(job.work, name)
    if not p:
        return "文件名不对：只能写在工作区里，用相对路径，比如 report.md 或 src/main.py。"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    msg = "写好了 %s（%d 行）。" % (name, content.count("\n") + 1)
    if name.endswith(".py"):
        try:
            compile(content, name, "exec")
        except SyntaxError as e:
            msg += "\n但有语法错误：第 %s 行：%s。先修好。" % (e.lineno, e.msg)
    elif name.endswith(".json"):
        try:
            json.loads(content)
        except ValueError as e:
            msg += "\n但 JSON 格式不对：%s。先修好。" % e
    return msg


def t_edit_file(job, name, old, new):
    p = _inside(job.work, name)
    if not p or not os.path.isfile(p):
        return "工作区里没有文件 %s。" % name
    with open(p, encoding="utf-8", newline="") as f:
        text = f.read()
    n = text.count(old)
    if n == 0:
        return "没找到 old 这段原文（要一字不差，包括空格和缩进）。先 read_file 看一下现在的内容。"
    if n > 1:
        return "old 在文件里出现了 %d 次，多带几行上下文让它只出现一次。" % n
    return t_write_file(job, name, text.replace(old, new, 1)).replace("写好了", "改好了")


def t_run_python(job, file, args=None):
    p = _inside(job.work, file)
    if not p or not os.path.isfile(p):
        return "工作区里没有文件 %s。" % file
    ok, text = _run(job, p, _args(args))
    if not ok:
        job.state["errors"] += 1
    return text


def t_finish(job, summary, unresolved=""):
    job.state.update(finished=True, summary=summary, unresolved=unresolved or "")
    return "已完成。"


IMPL = {"list_skills": t_list_skills, "load_skill": t_load_skill, "read_skill_file": t_read_skill_file,
        "run_skill_script": t_run_skill_script, "record_lesson": t_record_lesson, "save_example": t_save_example,
        "draft_skill": t_draft_skill, "list_files": t_list_files, "read_file": t_read_file,
        "write_file": t_write_file, "edit_file": t_edit_file, "run_python": t_run_python, "finish": t_finish}

SKILL_TOOLS = {f["function"]["name"] for f in SKILL_SPECS}


def call(job, name, args):
    if isinstance(args, str):
        try:
            args = json.loads(args) if args.strip() else {}
        except ValueError:
            return "参数不是合法的 JSON：%s" % args[:200]
    fn = IMPL.get(name)
    if not fn or (name in SKILL_TOOLS and not job.use_skills):
        return "没有这个工具：%s。能用的：%s" % (name, "、".join(f["function"]["name"] for f in specs(job.use_skills)))
    try:
        return fn(job, **(args or {}))
    except TypeError as e:
        return "参数不对：%s。看一下这个工具的说明。" % e
    except Exception as e:  # noqa
        job.state["errors"] += 1
        return "工具 %s 出错了：%s: %s" % (name, type(e).__name__, e)

# -*- coding: utf-8 -*-
"""自检（不需要 Qwen）：技能能不能读、脚本能不能跑、工具循环通不通。"""
import os
import shutil
import tempfile

from . import agent, evals, skills as sk, tools


def fake_chat(script):
    """按顺序返回预先写好的工具调用，假装是模型。"""
    it = iter(script)

    def chat(messages, spec, think=None):
        try:
            name, args = next(it)
        except StopIteration:
            name, args = "finish", {"summary": "（假模型）结束"}
        return {"content": "", "thinking": "", "tool_calls": [{"function": {"name": name, "arguments": args}}],
                "prompt_tokens": 100, "output_tokens": 10, "looped": False, "cut": False}
    return chat


def run(cfg, verbose=True):
    say = print if verbose else (lambda *a, **k: None)
    problems = []
    found, bad = sk.scan(cfg["skills_dir"])
    say("[1/4] 技能库：%d 个技能" % len(found))
    for b in bad:
        problems.append("技能：" + b)
    for s in found.values():
        say("      - %s（脚本 %d，例子 %d，经验 %d+%d 待审）" % (
            s.name, len(s.files("scripts")), len(s.files("examples")), *map(len, s.lessons())))

    tmp = tempfile.mkdtemp(prefix="qs_selftest_")
    try:
        c = dict(cfg, skills_dir=os.path.join(tmp, "skills"), jobs_dir=os.path.join(tmp, "jobs"))
        shutil.copytree(cfg["skills_dir"], c["skills_dir"])          # 拷一份，自检记的经验不污染真的技能库
        say("[2/4] 每个技能脚本跑一次 --help")
        job = tools.new_job(c, "selftest")
        for s in job.skills.values():
            for sc in s.files("scripts"):
                if not sc.endswith(".py"):
                    continue
                r = tools.t_run_skill_script(job, s.name, sc, ["--help"])
                ok = r.startswith("运行成功")
                say("      %s %s/%s" % ("通过" if ok else "失败", s.name, sc))
                if not ok:
                    problems.append("%s/%s --help 跑不起来：%s" % (s.name, sc, r[:300]))

        say("[3/4] 用假模型走一遍工具循环")
        job = tools.new_job(c, "selftest_loop")
        first = sorted(job.skills)[0] if job.skills else None
        script = [("list_skills", {"query": "csv"})]
        if first:
            script.append(("load_skill", {"name": first}))
        script += [
            ("write_file", {"name": "hello.py", "content": "print('你好', 1 + 1)\n"}),
            ("run_python", {"file": "hello.py"}),
            ("write_file", {"name": "bad.py", "content": "print(1/0)\n"}),
            ("run_python", {"file": "bad.py"}),
            ("edit_file", {"name": "bad.py", "old": "1/0", "new": "1/1"}),
            ("run_python", {"file": "bad.py"}),
        ]
        if first:
            script.append(("record_lesson", {"skill": first, "problem": "自检：除以零报 ZeroDivisionError", "fix": "自检：分母改成非零"}))
        script.append(("finish", {"summary": "自检完成"}))
        state = agent.run(job, "自检", chat=fake_chat(script), console=agent.Console(quiet=True), model="fake")
        log = open(job.file("messages.json"), encoding="utf-8").read()
        checks = [("finish 被调用", state["finished"]),
                  ("run_python 能看到输出", "你好 2" in log),
                  ("报错能传回模型", "ZeroDivisionError" in log),
                  ("edit_file 修好后能跑", log.count("运行成功") >= 2)]
        if first:
            checks += [("load_skill 返回技能正文", "# 技能：%s" % first in log),
                       ("record_lesson 写进待审区", len(sk.Skill(job.skills[first].path).lessons()[1]) >= 1)]
        for name, ok in checks:
            say("      %s %s" % ("通过" if ok else "失败", name))
            if not ok:
                problems.append("工具循环：" + name)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    say("[4/4] 评测题的判分脚本：参考答案满分、什么都不做不及格")
    bad_evals = evals.verify(verbose=False)
    n = len(evals.discover())
    say("      %d 道题，%s" % (n, "全部判得对" if not bad_evals else "有问题：" + "、".join(bad_evals)))
    problems += ["评测题判分不对：" + x for x in bad_evals]
    say("")
    if problems:
        say("自检发现 %d 个问题：" % len(problems))
        for p in problems:
            say("  - " + p)
    else:
        say("自检全部通过。")
    return problems

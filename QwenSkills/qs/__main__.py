# -*- coding: utf-8 -*-
"""入口。python -m qs            → 菜单
        python -m qs run "任务"   → 直接跑（加 --no-skills 关掉技能库）
        python -m qs compare "任务" → 同一个任务：关技能跑一遍，开技能跑一遍，出对比表
        python -m qs eval [题目关键词] [--no-skills | --both]   → 用 Qwen 跑评测题库，出报告
        python -m qs evalcheck   → 不用 Qwen：确认每道题的判分脚本判得对
        python -m qs review | export | skills | selftest"""
import argparse
import datetime
import os
import sys

from . import agent, config, evals, ollama, review, selftest, skills as sk, tools


def do_run(cfg, task, use_skills=True, tag=""):
    job = tools.new_job(cfg, task, use_skills, tag)
    try:
        state = agent.run(job, task)
    except ollama.OllamaError as e:
        print("\n" + str(e))
        return None, None
    except KeyboardInterrupt:
        print("\n手动停止。")
        job.save()
        return job, job.state
    print("\n\n==== 结果 ====")
    print("完成：%s    轮数：%s    用时：%s 秒    出错：%s 次    加载的技能：%s    新经验：%s 条" % (
        "是" if state["finished"] else "否", state.get("rounds"), state.get("seconds"), state["errors"],
        "、".join(state["loaded"]) or "无", state["lessons"]))
    if state["summary"]:
        print("总结：" + state["summary"])
    if state["unresolved"]:
        print("没解决：" + state["unresolved"])
    print("文件在：" + job.work)
    return job, state


def do_compare(cfg, task):
    rows = []
    for use, tag in ((False, "A_no_skills"), (True, "B_skills")):
        print("\n\n######## %s ########" % ("不用技能" if not use else "用技能"))
        job, st = do_run(cfg, task, use, tag)
        if st is None:
            return
        rows.append((tag, job, st))
    path = os.path.join(cfg["jobs_dir"], "compare_%s.md" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
    lines = ["# 对比：%s\n" % task, "| | 完成 | 轮数 | 用时(秒) | 出错次数 | 加载技能 | 新经验 |", "|---|---|---|---|---|---|---|"]
    for tag, job, st in rows:
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (tag, "是" if st["finished"] else "否", st.get("rounds"),
                     st.get("seconds"), st["errors"], "、".join(st["loaded"]) or "-", st["lessons"]))
    for tag, job, st in rows:
        lines += ["", "## %s" % tag, "目录：`%s`" % job.path, "", "总结：" + (st["summary"] or "-"), "",
                  "没解决：" + (st["unresolved"] or "-")]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n对比结果：" + path)


def show_skills(cfg):
    found, bad = sk.scan(cfg["skills_dir"])
    print("技能库（%s）：%d 个" % (cfg["skills_dir"], len(found)))
    for s in found.values():
        conf, pend = s.lessons()
        print("  - %-18s %s  [脚本 %d / 例子 %d / 经验 %d，待审 %d]" % (
            s.name, s.description, len(s.files("scripts")), len(s.files("examples")), len(conf), len(pend)))
    for b in bad:
        print("  ！" + b)
    lessons, examples, drafts = review.pending(cfg)
    if lessons or examples or drafts:
        print("待审：经验 %d 条，例子 %d 个，技能草稿 %d 个（菜单里选「审核」）" % (len(lessons), len(examples), len(drafts)))


def eval_menu(cfg):
    evs = evals.discover()
    skills_with = sorted({e["skill"] for e in evs})
    print("题库：%d 道题，覆盖 %s" % (len(evs), "、".join(skills_with)))
    sel = input("只跑某个技能的题就输入关键词（比如 csv），直接回车跑全部：").strip()
    hard = [e for e in evs if e["meta"].get("hard")]
    if hard:
        print("难题 %d 道：%s（只跑难题就输入关键词 hard）" % (len(hard), "、".join(e["id"] for e in hard)))
    print("1. 用技能跑    2. 不用技能跑    3. 两种都跑（对比，时间翻倍）")
    m = input("选：").strip()
    modes = {"1": (True,), "2": (False,), "3": (False, True)}.get(m)
    if not modes:
        return
    n = len(evals.discover(sel)) * len(modes)
    print("一共要跑 %d 次任务，每次几分钟到十几分钟，中途按 Ctrl+C 跳过当前这题。" % n)
    try:
        evals.run(cfg, sel, modes)
    except ollama.OllamaError as e:
        print(e)


def menu(cfg):
    while True:
        print("\n===== QwenSkills =====")
        print("1. 新任务")
        print("2. 新任务（不用技能库）")
        print("3. 对比测试：同一个任务，不用技能 vs 用技能")
        print("4. 看技能库")
        print("5. 审核待审的经验 / 例子 / 技能草稿")
        print("6. 导出待审汇总（推到 GitHub 给 Claude 审）")
        print("7. 自检（不需要 Qwen）")
        print("8. 评测：用题库给 Qwen 打分")
        print("0. 退出")
        c = input("选：").strip()
        if c in ("1", "2", "3"):
            task = input("任务（一句话）：").strip()
            if not task:
                continue
            if c == "3":
                do_compare(cfg, task)
            else:
                do_run(cfg, task, use_skills=(c == "1"))
        elif c == "4":
            show_skills(cfg)
        elif c == "5":
            review.interactive(cfg)
        elif c == "6":
            print("写好了：" + review.export(cfg))
        elif c == "7":
            selftest.run(cfg)
        elif c == "8":
            eval_menu(cfg)
        elif c in ("0", "q"):
            return


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:  # noqa
            pass
    p = argparse.ArgumentParser(prog="python -m qs")
    p.add_argument("cmd", nargs="?", default="menu", choices=["menu", "run", "compare", "eval", "evalcheck", "review", "export", "skills", "selftest"])
    p.add_argument("task", nargs="?", default="")
    p.add_argument("--no-skills", action="store_true")
    p.add_argument("--both", action="store_true", help="eval：不用技能、用技能各跑一遍")
    a = p.parse_args(argv)
    cfg = config.load()
    if a.cmd in ("run", "compare") and not a.task:
        p.error("要给任务描述，比如：python -m qs run \"分析 data.csv\"")
    if a.cmd == "run":
        do_run(cfg, a.task, not a.no_skills)
    elif a.cmd == "compare":
        do_compare(cfg, a.task)
    elif a.cmd == "eval":
        try:
            evals.run(cfg, a.task, (False, True) if a.both else ((False,) if a.no_skills else (True,)))
        except ollama.OllamaError as e:
            print(e)
    elif a.cmd == "evalcheck":
        sys.exit(1 if evals.verify(a.task) else 0)
    elif a.cmd == "review":
        review.interactive(cfg)
    elif a.cmd == "export":
        print(review.export(cfg))
    elif a.cmd == "skills":
        show_skills(cfg)
    elif a.cmd == "selftest":
        sys.exit(1 if selftest.run(cfg) else 0)
    else:
        try:
            menu(cfg)
        except (KeyboardInterrupt, EOFError):
            print()


if __name__ == "__main__":
    main()

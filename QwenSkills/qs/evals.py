# -*- coding: utf-8 -*-
"""评测：evals/<技能>/<题目>/ 下每道题有
    task.txt     给模型的任务（不提技能名，顺便考它会不会自己选对技能）
    fixtures/    开始前拷进工作区的文件
    solution/    参考答案（只用来验证判分脚本本身判得对）；solution/_skills/ 拷进技能目录
    check.py     判分：python check.py <工作区>，最后一行 SCORE {"passed", "total", "score"}
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile

from . import agent, config, ollama, skills as sk, tools

EVALS = os.path.join(config.ROOT, "evals")


def discover(select=""):
    """select：题目 ID 里包含的关键词；"hard" 表示只要 meta.json 里标了 hard 的难题。"""
    out = []
    if not os.path.isdir(EVALS):
        return out
    for skill in sorted(os.listdir(EVALS)):
        d = os.path.join(EVALS, skill)
        if not os.path.isdir(d) or skill.startswith(("_", ".")):
            continue
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name)
            if not os.path.isfile(os.path.join(p, "task.txt")):
                continue
            eid = "%s/%s" % (skill, name)
            meta = {}
            mp = os.path.join(p, "meta.json")
            if os.path.exists(mp):
                try:
                    meta = json.load(open(mp, encoding="utf-8"))
                except ValueError:
                    pass
            if select == "hard" and not meta.get("hard"):
                continue
            if select and select != "hard" and select not in eid:
                continue
            out.append({"id": eid, "skill": skill, "path": p, "meta": meta,
                        "task": open(os.path.join(p, "task.txt"), encoding="utf-8").read().strip()})
    return out


def _copy_tree(src, dst):
    if not os.path.isdir(src):
        return
    for root, dirs, names in os.walk(src):
        rel = os.path.relpath(root, src)
        for n in names:
            os.makedirs(os.path.join(dst, rel), exist_ok=True)
            shutil.copyfile(os.path.join(root, n), os.path.join(dst, rel, n))


def prepare(ev, ws, skills_dir, with_solution=False):
    os.makedirs(ws, exist_ok=True)
    _copy_tree(os.path.join(ev["path"], "fixtures"), ws)
    if with_solution:
        sol = os.path.join(ev["path"], "solution")
        for n in os.listdir(sol) if os.path.isdir(sol) else []:
            s = os.path.join(sol, n)
            if n == "_skills":
                _copy_tree(s, skills_dir)
            elif os.path.isdir(s):
                _copy_tree(s, os.path.join(ws, n))
            else:
                shutil.copyfile(s, os.path.join(ws, n))


def check(ev, ws, skills_dir):
    env = dict(os.environ, QS_SKILLS_DIR=skills_dir, PYTHONUTF8="1", PYTHONIOENCODING="utf-8",
               PYTHONPATH=EVALS + os.pathsep + os.environ.get("PYTHONPATH", ""))
    try:
        r = subprocess.run([sys.executable, os.path.join(ev["path"], "check.py"), ws], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120, env=env)
        out = (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        out = "判分超时"
    res = {"passed": 0, "total": 0, "score": 0.0}
    for line in out.splitlines():
        if line.startswith("SCORE "):
            try:
                res = json.loads(line[6:])
            except ValueError:
                pass
    res["detail"] = [l for l in out.splitlines() if not l.startswith("SCORE ")]
    return res


def verify(select="", verbose=True):
    """不用 Qwen：参考答案应该满分，空工作区（只有 fixtures）应该不及格。返回问题列表。"""
    say = print if verbose else (lambda *a, **k: None)
    problems = []
    real_skills = config.load()["skills_dir"]
    for ev in discover(select):
        if ev["meta"].get("needs") == "blender" and not _has_blender(real_skills):
            say("跳过 %-34s 这台电脑上没找到 Blender" % ev["id"])
            continue
        tmp = tempfile.mkdtemp(prefix="qs_eval_")
        try:
            sd = os.path.join(tmp, "skills")
            shutil.copytree(real_skills, sd)
            good = check(ev, _ws(tmp, "good", ev, sd, True), sd)
            sd2 = os.path.join(tmp, "skills2")
            shutil.copytree(real_skills, sd2)
            bad = check(ev, _ws(tmp, "bad", ev, sd2, False), sd2)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        ok = good["score"] == 1 and good["total"] > 0 and bad["score"] < 0.5
        say("%s %-34s 参考答案 %d/%d    什么都不做 %d/%d" % ("通过" if ok else "失败", ev["id"], good["passed"], good["total"],
                                                    bad["passed"], bad["total"]))
        if not ok:
            problems.append(ev["id"])
            for l in good["detail"]:
                if l.startswith("FAIL") or "Error" in l:
                    say("      参考答案：" + l)
    return problems


def _has_blender(skills_dir):
    sys.path.insert(0, os.path.join(skills_dir, "blender-modeling", "scripts"))
    try:
        import _blender
        return _blender.find()[0] is not None
    except ImportError:
        return False


def _ws(tmp, tag, ev, sd, sol):
    ws = os.path.join(tmp, tag)
    prepare(ev, ws, sd, sol)
    return ws


def run(cfg, select="", modes=(True,), console=None):
    """用真的 Qwen 跑评测。modes：(False, True) = 不用技能、用技能各跑一遍。返回报告路径。"""
    evs = discover(select)
    if not evs:
        print("没有找到评测题：%s" % (select or "（全部）"))
        return None
    model = ollama.pick_model(cfg)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    root = os.path.join(cfg["jobs_dir"], "eval_" + stamp)
    tmp_skills = os.path.join(root, "_skills")
    shutil.copytree(cfg["skills_dir"], tmp_skills)            # 评测用一份副本：草稿、例子不进真技能库
    c2 = dict(cfg, skills_dir=tmp_skills)
    rows = []
    for use in modes:
        for i, ev in enumerate(evs, 1):
            tag = "skills" if use else "plain"
            if ev["meta"].get("needs") == "blender" and not _has_blender(cfg["skills_dir"]):
                print("\n跳过 %s（这台电脑上没找到 Blender）" % ev["id"])
                continue
            if not use and ev["meta"].get("plain") is False:
                print("\n跳过 %s（不用技能时不考：%s）" % (ev["id"], ev["meta"].get("why", "")))
                continue
            print("\n\n######## [%s %d/%d] %s ########\n%s" % ("用技能" if use else "不用技能", i, len(evs), ev["id"], ev["task"]))
            job = tools.Job(os.path.join(root, tag, ev["id"].replace("/", "__")), c2, use)
            prepare(ev, job.work, tmp_skills)
            try:
                st = agent.run(job, ev["task"], console=console, chat=_chat(c2, model, console), model=model)
            except ollama.OllamaError as e:
                print("\n" + str(e))
                return None
            except KeyboardInterrupt:
                print("\n跳过这一题。")
                st = job.state
            res = check(ev, job.work, tmp_skills)
            want = ev["skill"] if ev["skill"] in job.skills else None
            rows.append({"id": ev["id"], "mode": tag, "score": res["score"], "passed": res["passed"], "total": res["total"],
                         "rounds": st.get("rounds"), "seconds": st.get("seconds"), "errors": st.get("errors"),
                         "loaded": st.get("loaded", []), "right_skill": (want in st.get("loaded", [])) if (use and want) else None,
                         "finished": st.get("finished"), "detail": res["detail"]})
            print("\n得分：%d/%d" % (res["passed"], res["total"]))
    merged = _merge_lessons(tmp_skills, cfg["skills_dir"])
    path = os.path.join(cfg["jobs_dir"], "eval_%s.md" % stamp)
    _report(path, rows, model, modes, merged)
    json.dump(rows, open(path[:-3] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n评测报告：" + path)
    return path


def _chat(cfg, model, console):
    con = console or agent.Console()
    return lambda msgs, spec, think=None: ollama.chat(cfg, model, msgs, spec, on_delta=con.delta, think=think)  # noqa


def _merge_lessons(tmp_skills, real_skills):
    """评测里 Qwen 记的经验，合并回真技能库的待审区（审核后才生效）。"""
    tmp, _ = sk.scan(tmp_skills)
    real, _ = sk.scan(real_skills)
    n = 0
    for name, s in tmp.items():
        if name not in real:
            continue
        for line in s.lessons()[1]:
            body = line.split("] ", 1)[-1] if line.startswith("[") else line
            m = body.split(" → 改法：", 1)
            if len(m) == 2 and sk.add_lesson(real[name], m[0].replace("问题：", "", 1), m[1], "评测"):
                n += 1
    return n


def _report(path, rows, model, modes, merged):
    L = ["# 评测报告（%s）" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "", "模型：%s" % model, ""]
    for use in modes:
        tag = "skills" if use else "plain"
        rs = [r for r in rows if r["mode"] == tag]
        if not rs:
            continue
        avg = sum(r["score"] for r in rs) / len(rs)
        L.append("## %s：平均 %.0f 分（%d 题），总用时 %d 秒，总轮数 %d，满分 %d 题" % (
            "用技能" if use else "不用技能", avg * 100, len(rs), sum(r["seconds"] or 0 for r in rs),
            sum(r["rounds"] or 0 for r in rs), sum(1 for r in rs if r["score"] == 1)))
        L.append("")
        L.append("| 题目 | 得分 | 轮数 | 用时(秒) | 出错 | 加载的技能 | 选对技能 |")
        L.append("|---|---|---|---|---|---|---|")
        for r in rs:
            L.append("| %s | %d/%d | %s | %s | %s | %s | %s |" % (
                r["id"], r["passed"], r["total"], r["rounds"], r["seconds"], r["errors"], "、".join(r["loaded"]) or "-",
                {True: "是", False: "否", None: "-"}[r["right_skill"]]))
        L.append("")
    if len(modes) == 2:
        L.append("## 逐题对比（不用技能 → 用技能）")
        L.append("")
        L.append("只算两边都考了的题。")
        L.append("")
        L.append("| 题目 | 得分 | 用时(秒) | 轮数 |")
        L.append("|---|---|---|---|")
        by = {}
        for r in rows:
            by.setdefault(r["id"], {})[r["mode"]] = r
        both = [(d["plain"], d["skills"]) for d in by.values() if "plain" in d and "skills" in d]
        for a, b in both:
            L.append("| %s | %.0f → %.0f | %s → %s | %s → %s |" % (a["id"], a["score"] * 100, b["score"] * 100,
                     a["seconds"], b["seconds"], a["rounds"], b["rounds"]))
        if both:
            L.append("| **合计** | %.0f → %.0f | %d → %d | %d → %d |" % (
                sum(a["score"] for a, _ in both) / len(both) * 100, sum(b["score"] for _, b in both) / len(both) * 100,
                sum(a["seconds"] or 0 for a, _ in both), sum(b["seconds"] or 0 for _, b in both),
                sum(a["rounds"] or 0 for a, _ in both), sum(b["rounds"] or 0 for _, b in both)))
        L.append("")
    L.append("## 扣分明细")
    L.append("")
    for r in rows:
        fails = [l for l in r["detail"] if l.startswith("FAIL")]
        if fails:
            L.append("- %s（%s）" % (r["id"], r["mode"]))
            L += ["  - " + f[5:] for f in fails]
    L += ["", "评测中新记的经验：%d 条，已放进真技能库的待审区。" % merged]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")

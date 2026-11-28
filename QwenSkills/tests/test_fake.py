# -*- coding: utf-8 -*-
"""不需要 Qwen 的测试：python tests/test_fake.py"""
import builtins
import io
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from qs import agent, config, evals, ollama, review, selftest, skills as sk, tools  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("通过 " if ok else "失败 ") + name + ("" if ok else "  " + str(detail)[:300]))
    if not ok:
        FAILS.append(name)


def main():
    base = config.load()
    tmp = tempfile.mkdtemp(prefix="qs_test_")
    try:
        cfg = dict(base, skills_dir=os.path.join(tmp, "skills"), jobs_dir=os.path.join(tmp, "jobs"),
                   ollama_host="http://127.0.0.1:9", request_timeout=2)
        shutil.copytree(base["skills_dir"], cfg["skills_dir"])
        job = tools.new_job(cfg, "测试")

        # 路径不能跑出工作区
        r = tools.call(job, "write_file", {"name": "../evil.txt", "content": "x"})
        check("write_file 拒绝 ../", "只能写在工作区里" in r, r)
        r = tools.call(job, "read_skill_file", {"skill": "csv-analysis", "path": "../windows-bat/SKILL.md"})
        check("read_skill_file 拒绝跑出技能目录", "没有文件" in r, r)
        r = tools.call(job, "load_skill", {"name": "csv"})
        check("技能名写错时给出候选", "csv-analysis" in r, r)
        r = tools.call(job, "write_file", {"name": "x.py", "content": "def f(:\n"})
        check("write_file 当场报语法错", "语法错误" in r, r)
        r = tools.call(job, "run_skill_script", {"skill": "csv-analysis", "script": "scripts/csv_profile.py", "args": '["nope.csv"]'})
        check("脚本出错时返回报错", "运行失败" in r and "nope.csv" in r, r)

        # 经验、例子、草稿 → 审核
        r = tools.call(job, "record_lesson", {"skill": "csv-analysis", "problem": "读 GBK 文件报 UnicodeDecodeError", "fix": "加 --encoding gbk"})
        r2 = tools.call(job, "record_lesson", {"skill": "csv-analysis", "problem": "读 GBK 文件报 UnicodeDecodeError", "fix": "加 --encoding gbk"})
        check("record_lesson 记录并去重", "记下了" in r and "已经有了" in r2, (r, r2))
        csvdir = os.path.join(cfg["skills_dir"], "csv-analysis")
        check("待审经验写进 LESSONS.pending.md，不动 LESSONS.md（git pull 不会被挡住）",
              os.path.exists(os.path.join(csvdir, "LESSONS.pending.md")) and
              open(os.path.join(base["skills_dir"], "csv-analysis", "LESSONS.md"), encoding="utf-8").read() ==
              open(os.path.join(csvdir, "LESSONS.md"), encoding="utf-8").read())
        tools.call(job, "write_file", {"name": "ok.py", "content": "print(1)\n"})
        r = tools.call(job, "save_example", {"skill": "csv-analysis", "file": "ok.py", "title": "打印 1"})
        check("save_example 进待审区", "_pending" in r, r)
        r = tools.call(job, "draft_skill", {"name": "excel-report", "description": "做 Excel 报表时用", "body": "## 步骤\n1. x"})
        check("draft_skill 写草稿", "_drafts/excel-report" in r, r)
        r = tools.call(job, "draft_skill", {"name": "Bad Name", "description": "x", "body": "x"})
        check("draft_skill 校验名字", "英文小写" in r, r)
        s = sk.scan(cfg["skills_dir"])[0]["csv-analysis"]
        check("load_text 带上未审核经验", "未审核" in sk.load_text(s, cfg))
        check("待审例子不出现在例子清单", not any("_pending" in f for f in s.files("examples")))
        path = review.export(dict(cfg, skills_dir=cfg["skills_dir"]))
        txt = open(path, encoding="utf-8").read()
        check("导出待审汇总", "excel-report" in txt and "GBK" in txt and "ok.py" in txt, txt[:200])

        answers = iter(["y", "y", "y"])
        old = builtins.input
        builtins.input = lambda *a: next(answers)
        try:
            with redirect_stdout(io.StringIO()):
                review.interactive(cfg)
        finally:
            builtins.input = old
        found = sk.scan(cfg["skills_dir"])[0]
        conf, pend = found["csv-analysis"].lessons()
        check("审核：经验转为已确认", len(conf) == 1 and not pend and conf[0].startswith("问题："), (conf, pend))
        check("审核后待审文件清掉了", not os.path.exists(os.path.join(csvdir, "LESSONS.pending.md")))
        # 旧格式：待审写在 LESSONS.md 里，也要读得出来，下次写的时候搬走
        legacy = os.path.join(cfg["skills_dir"], "log-errors", "LESSONS.md")
        open(legacy, "w", encoding="utf-8").write("# 经验\n\n## 已确认\n\n- 旧的已确认\n\n## 待审\n\n- 旧的待审\n")
        ls = sk.scan(cfg["skills_dir"])[0]["log-errors"]
        check("旧格式的待审能读出来", ls.lessons() == (["旧的已确认"], ["旧的待审"]), ls.lessons())
        sk.add_lesson(ls, "新问题一句话", "新改法一句话")
        check("旧格式下次写的时候搬进 pending 文件", "待审" not in open(legacy, encoding="utf-8").read() and len(ls.lessons()[1]) == 2, ls.lessons())
        check("审核：例子收进 examples", "examples/ok.py" in found["csv-analysis"].files("examples"))
        check("审核：草稿收进技能库", "excel-report" in found)

        # 路由：技能太多时只列相关的
        many = dict(found)
        for i in range(30):
            d = os.path.join(tmp, "fake%d" % i)
            os.makedirs(d)
            open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8").write("---\nname: fake-%d\ndescription: 无关技能 %d\n---\nx" % (i, i))
            many["fake-%d" % i] = sk.Skill(d)
        cat = sk.catalog_text(many, "帮我统计这个 csv 表格", 5)
        check("技能多时清单只列相关的", cat.splitlines()[0].startswith("- csv-analysis") and "list_skills" in cat, cat)

        # 关掉技能库时不能用技能工具
        job2 = tools.new_job(cfg, "无技能", use_skills=False)
        check("关技能时 load_skill 不可用", "没有这个工具" in tools.call(job2, "load_skill", {"name": "csv-analysis"}))
        check("关技能时系统提示里没有清单", "技能库" not in agent.system_prompt(job2))

        # 模型把工具调用写成文字
        calls = agent.parse_text_calls('好的 <tool_call>{"name": "list_files", "arguments": {}}</tool_call>', {"list_files"})
        check("解析文字形式的工具调用", calls and calls[0]["function"]["name"] == "list_files", calls)

        # 打转 → 提醒；不调工具 → 催
        seq = iter([{"looped": True}, {"content": "我打算……"}, {"tool_calls": [{"function": {"name": "finish", "arguments": {"summary": "好"}}}]}])

        def chat(messages, spec, think=None):
            d = {"content": "", "thinking": "", "tool_calls": [], "prompt_tokens": 10, "output_tokens": 1, "looped": False, "cut": False}
            d.update(next(seq))
            return d
        job3 = tools.new_job(cfg, "打转")
        st = agent.run(job3, "打转", chat=chat, console=agent.Console(quiet=True))
        check("打转和不调工具都能恢复并完成", st["finished"] and st["rounds"] == 3, st)

        # Ollama 连不上时给出明白的提示
        from qs import __main__ as m
        buf = io.StringIO()
        with redirect_stdout(buf):
            m.do_run(cfg, "连不上")
        check("连不上 Ollama 有提示", "连不上 Ollama" in buf.getvalue(), buf.getvalue())

        # 三个新技能的脚本真跑一遍
        job4 = tools.new_job(cfg, "技能脚本")
        w = lambda n, c, enc="utf-8": open(os.path.join(job4.work, n), "w", encoding=enc).write(c)  # noqa
        w("g.csv", "source,target\n洗浄槽,清洗槽\n純水,纯水\n")
        w("src.txt", "洗浄槽の純水を止める。洗浄槽は停止。")
        run = lambda sk_, sc, args: tools.call(job4, "run_skill_script", {"skill": sk_, "script": sc, "args": args})  # noqa
        r = run("term-lock", "scripts/term_lock.py", ["lock", "src.txt", "--glossary", "g.csv"])
        locked = open(os.path.join(job4.work, "locked.txt"), encoding="utf-8").read()
        check("term-lock 锁定", locked == "[[T01]]の[[T02]]を止める。[[T01]]は停止。", (r, locked))
        w("tr.txt", "停止[[T01]]的[[T02]]。[[T01]]停止。")
        r = run("term-lock", "scripts/term_lock.py", ["unlock", "tr.txt"])
        final = open(os.path.join(job4.work, "final.txt"), encoding="utf-8").read()
        check("term-lock 还原", final == "停止清洗槽的纯水。清洗槽停止。" and "运行成功" in r, (r, final))
        w("bad.txt", "停止【T01】的[[T02]]。")
        check("term-lock 查出写坏的占位符", "运行失败" in run("term-lock", "scripts/term_lock.py", ["check", "bad.txt"]))
        w("a.log", "\n".join(["2026-01-01 10:00:%02d INFO ok" % i for i in range(50)] +
                              ["2026-01-01 10:01:%02d ERROR pump %d timeout" % (i, i) for i in range(5)] +
                              ["2026-01-01 10:02:00 ERROR 流量計 異常"]), "cp932")
        r = run("log-errors", "scripts/log_errors.py", ["a.log", "--summary"])
        check("log-errors 同类合并计数", "5 次" in r and "異常" in r, r)
        os.makedirs(os.path.join(job4.work, "notes"))
        w("notes/n.md", "# 笔记\n## 通信\nRS-485 需要终端电阻 120 欧。\n## 其他\n无关内容。\n")
        run("notes-search", "scripts/notes_search.py", ["build", "--dir", "notes", "--db", "n.db"])
        r = run("notes-search", "scripts/notes_search.py", ["search", "终端电阻", "--db", "n.db"])
        r2 = run("notes-search", "scripts/notes_search.py", ["search", "电阻", "--db", "n.db"])
        check("notes-search 全文检索和短词退回", "120" in r and "120" in r2 and "无关" not in r, (r, r2))

        # 读大项目：用评测题里的 demo_ctrl 项目
        proj = os.path.join(evals.EVALS, "code-reading", "r3_call_chain", "fixtures", "demo_ctrl")
        shutil.copytree(proj, os.path.join(job4.work, "demo_ctrl"))
        r = run("code-reading", "scripts/refs.py", ["demo_ctrl", "valve_open", "--callers"])
        check("refs --callers 找到 4 个调用者、不含字符串里的", all(x in r for x in ("tank_fill", "tank_drain", "valve_open_all", "Maintenance::flush")) and "comm_report" not in r, r)
        r = run("code-reading", "scripts/refs.py", ["demo_ctrl", "--chain", "main", "pump_start"])
        check("refs --chain 找到调用链并提醒 main 有两处", "main → system_init → tank_init → pump_prepare → pump_start" in r and "2 处定义" in r, r)
        r = run("code-reading", "scripts/outline.py", ["demo_ctrl/src/alarm/alarm_def.h"])
        check("outline 读 Shift-JIS 头文件的宏", "0x2103" in r and "cp932" in r, r)
        w("cite.md", "入口 `system_init`（src/system.c:7），然后 `tank_init`（src/tank/tank.c:12）。\n"
                     "`pump_prepare`（src/tank/tank.c:18）调 `pump_start`（src/tank/tank.c:40）。\n"
                     "`valve_open` 定义在 valve.c（:4）。\n")
        r = run("code-reading", "scripts/cite_check.py", ["cite.md", "--root", "demo_ctrl", "--only-bad"])
        check("cite_check 只抓出写错的那一处行号", "5 处引用：1 处可疑" in r and "tank.c:40" in r and "运行失败" in r, r)
        r = run("code-reading", "scripts/code_search.py", ["demo_ctrl", "valve_open", "--word", "--code-only"])
        check("code_search --code-only 跳过注释和字符串", "命中 6 处" in r and "comm.c" not in r, r)

        # Excel：用评测题里的 xlsx
        for f in ("alarms.xlsx", "signals.xlsx"):
            shutil.copyfile(os.path.join(evals.EVALS, "excel-big", "x2_lookup", "fixtures", f), os.path.join(job4.work, f))
        r = run("excel-big", "scripts/xlsx_info.py", ["alarms.xlsx"])
        check("xlsx_info 认出隐藏表、合并单元格、表头在第 3 行", "隐藏" in r and "A1:E1" in r and "表头猜测：第 3 行" in r, r)
        r = run("excel-big", "scripts/xlsx_query.py", ["alarms.xlsx", "--sheet", "警報一覧", "--group", "等級", "--count"])
        check("xlsx_query 分组计数", "| 重故障 | 51 |" in r, r)
        r = run("excel-big", "scripts/xlsx_lookup.py", ["--left", "alarms.xlsx:警報一覧", "--right", "signals.xlsx", "--left-key", "関連信号",
                                                         "--right-key", "信号名", "--take", "号機B", "--loose"])
        check("xlsx_lookup --loose 全部对上", "对上 300 行，没对上 0 行" in r, r)
        w("bad.xls", "x")
        r = run("excel-big", "scripts/xlsx_info.py", ["bad.xls"])
        check(".xls 给出明白的提示", "另存为" in r, r)

        # csv_join --asof 和 log_merge 时区
        for f in ("orders.csv", "price_history.csv"):
            shutil.copyfile(os.path.join(evals.EVALS, "csv-analysis", "c4_join_price", "fixtures", f), os.path.join(job4.work, f))
        run("csv-analysis", "scripts/csv_join.py", ["orders.csv", "price_history.csv", "--on", "品番", "--asof", "订单日期", "生效日",
                                                    "--take", "单价", "--calc", "金额=数量*单价", "--out", "j.csv"])
        r = run("csv-analysis", "scripts/csv_query.py", ["j.csv", "--where", "订单日期~2026-11", "--group", "品番", "--sum", "金额"])
        check("csv_join --asof 按生效日取价", "| C300 | 135775.00 |" in r and "| A100 | 45360.00 |" in r, r)
        for f in ("controller.log", "pc.log"):
            shutil.copyfile(os.path.join(evals.EVALS, "log-errors", "l4_two_logs_tz", "fixtures", f), os.path.join(job4.work, f))
        r = run("log-errors", "scripts/log_merge.py", ["controller.log", "pc.log", "--around", "PumpTimeout", "--before", "10", "--max", "1"])
        check("log_merge 自动换算时区并统计", "33 次  pc.log：CMD START_FILL" in r and "4 次  （之前" in r, r)

        # 图片回传：脚本输出 QS_IMAGE 行 → 附给模型（能看图时），否则给一句说明
        w("img.py", "import sys\nopen('pic.png', 'wb').write(b'PNG')\nprint('画好了')\nprint('QS_IMAGE: pic.png')\n")
        seen = []
        script_iter = iter([("run_python", {"file": "img.py"}), ("finish", {"summary": "完成"})])

        def chat_img(messages, spec, think=None):
            seen.append([m for m in messages if m.get("images")])
            n, a_ = next(script_iter)
            return {"content": "", "thinking": "", "tool_calls": [{"function": {"name": n, "arguments": a_}}],
                    "prompt_tokens": 10, "output_tokens": 1, "looped": False, "cut": False}
        agent.run(job4, "图", chat=chat_img, console=agent.Console(quiet=True), vision=True)
        check("脚本里的 QS_IMAGE 会把图附给模型", seen[-1] and seen[-1][0]["images"], seen[-1:])
        log = open(job4.file("messages.json"), encoding="utf-8").read()
        check("工具结果里那一行换成「附图」说明、日志里不存图片原文", "（附图：pic.png）" in log and "UE5H" not in log, log[-400:])

        # Blender（这台电脑有 Blender 或者装了 bpy 的 python 才测）
        sys.path.insert(0, os.path.join(base["skills_dir"], "blender-modeling", "scripts"))
        import _blender
        if _blender.find()[0]:
            shutil.copyfile(os.path.join(base["skills_dir"], "blender-modeling", "examples", "bolted_plates.py"), os.path.join(job4.work, "bp.py"))
            job4.images = []
            r = run("blender-modeling", "scripts/bl_run.py", ["bp.py"])
            check("Blender：螺栓穿板装配检查通过、有四视图", "检查通过" in r and "（附图：out/views.png）" in r and job4.images, r[:600])
            w("bad_bl.py", "from qsbl import *\na = box('A', 10, 10, 10)\nb = box('B', 10, 10, 10, at=(5, 0, 0))\n")
            r = run("blender-modeling", "scripts/bl_run.py", ["bad_bl.py", "--no-render"])
            check("Blender：两个方块重叠报干涉", "干涉：A 和 B" in r, r[:400])
        else:
            print("（跳过 Blender 测试：这台电脑上没找到 Blender）")

        # 评测运行器：假模型照参考答案作答，应该满分、报告和经验合并都正常
        import json as _j
        ev = evals.discover("c2_filter_count")[0]
        sol = open(os.path.join(ev["path"], "solution", "answer.json"), encoding="utf-8").read()
        script = iter([("load_skill", {"name": "csv-analysis"}),
                       ("record_lesson", {"skill": "csv-analysis", "problem": "评测测试：金额带千分位", "fix": "评测测试：去掉逗号再转数字"}),
                       ("write_file", {"name": "answer.json", "content": sol}), ("finish", {"summary": "完成"})])
        def fake(cfg_, model, msgs, spec, on_delta=None, think=None):
            try:
                n, a = next(script)
            except StopIteration:
                n, a = "finish", {"summary": "完成"}
            return {"content": "", "thinking": "", "tool_calls": [{"function": {"name": n, "arguments": a}}],
                    "prompt_tokens": 10, "output_tokens": 1, "looped": False, "cut": False}
        old = (ollama.pick_model, ollama.chat)
        ollama.pick_model, ollama.chat = (lambda c_: "fake"), fake
        try:
            with redirect_stdout(io.StringIO()):
                rep = evals.run(dict(cfg, jobs_dir=os.path.join(tmp, "evaljobs")), "c2_filter_count", (True,),
                                console=agent.Console(quiet=True))
        finally:
            ollama.pick_model, ollama.chat = old
        rows = _j.load(open(rep[:-3] + ".json", encoding="utf-8"))
        md = open(rep, encoding="utf-8").read()
        check("评测运行器：照参考答案作答得满分", rows and rows[0]["score"] == 1 and rows[0]["right_skill"] is True, rows)
        check("评测报告写出平均分", "平均 100 分" in md, md[:300])
        real = sk.scan(cfg["skills_dir"])[0]["csv-analysis"]
        check("评测里记的经验合并回待审区", any("评测测试" in x for x in real.lessons()[1]), real.lessons())

        with redirect_stdout(io.StringIO()):
            probs = selftest.run(base)
        check("自检通过", not probs, probs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%s" % ("全部通过" if not FAILS else "失败 %d 项：%s" % (len(FAILS), "、".join(FAILS))))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()

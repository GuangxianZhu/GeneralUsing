# -*- coding: utf-8 -*-
"""工具循环：模型 → 调工具 → 结果喂回去 → …… 直到 finish。"""
import json
import os
import re
import sys
import time

from . import ollama, skills as sk, tools

SYSTEM = """你是在用户电脑上干活的助手。你看不到屏幕，全靠工具：写文件 → 运行 → 看输出 → 修改。
所有文件都在本次任务的工作区里，用相对路径。
用户给了工作区外的绝对路径（比如 C:\\work\\项目）时，可以把绝对路径直接传给技能脚本，或者写 Python 脚本用 run_python 去读。只读，不要改用户的文件。

# 技能库
下面是技能清单。技能是前人整理好的做法：步骤、现成脚本、验证过的例子和踩过的坑。
{catalog}

# 工作流程
1. 先看清单：和任务相关的技能，用 load_skill 加载（可以加载几个）。没有相关的就直接做。
2. 技能里有现成脚本的，优先用 run_skill_script 运行，不要自己重写一遍。
3. 照技能里的步骤做。小步走：写一点就运行一次，看结果再继续。
4. 遇到报错，修好以后马上用 record_lesson 记下来（现象 + 改法）。没修好的不记。
5. 做出来、验证过、以后还用得上的文件，用 save_example 存成例子。
   这次的做法技能库里完全没有、以后还会用到的，用 draft_skill 起草新技能。
6. finish。

# 规矩
- 每次回复都要调用工具，直到 finish。不要只用文字说你打算做什么。
- 一次只改一处，改完就运行验证。同一个错误连续两次没修好，换一种做法，或者回去看技能里的坑。
- 不要编造工具没有返回的结果。解决不了的问题在 finish 的 unresolved 里如实写。
"""

SYSTEM_PLAIN = """你是在用户电脑上干活的助手。你看不到屏幕，全靠工具：写文件 → 运行 → 看输出 → 修改。
所有文件都在本次任务的工作区里，用相对路径。
用户给了工作区外的绝对路径（比如 C:\\work\\项目）时，写 Python 脚本用 run_python 去读。只读，不要改用户的文件。

# 规矩
- 每次回复都要调用工具，直到 finish。不要只用文字说你打算做什么。
- 小步走：写一点就运行一次。一次只改一处，改完就验证。
- 不要编造工具没有返回的结果。解决不了的问题在 finish 的 unresolved 里如实写。
"""


def system_prompt(job, task=""):
    if not job.use_skills:
        return SYSTEM_PLAIN
    return SYSTEM.replace("{catalog}", sk.catalog_text(job.skills, task, int(job.cfg["catalog_max"])))


class Console:
    def __init__(self, quiet=False):
        self.quiet = quiet
        self._kind = None

    def delta(self, kind, text):
        if self.quiet:
            return
        if kind != self._kind:
            sys.stdout.write("\n[思考] " if kind == "thinking" else "\n[回答] ")
            self._kind = kind
        sys.stdout.write(text)
        sys.stdout.flush()

    def line(self, text=""):
        self._kind = None
        if not self.quiet:
            print(text)
            sys.stdout.flush()


def parse_text_calls(content, names):
    """模型偶尔把工具调用写成文字：<tool_call>{…}</tool_call> 或 ```json {…} ```。"""
    calls = []
    for m in re.finditer(r"<tool_call>\s*(\{.*?\})\s*</tool_call>|```(?:json)?\s*(\{.*?\})\s*```", content or "", re.S):
        try:
            d = json.loads(m.group(1) or m.group(2))
        except ValueError:
            continue
        name = d.get("name") or (d.get("function") or {}).get("name")
        args = d.get("arguments", d.get("parameters", (d.get("function") or {}).get("arguments", {})))
        if isinstance(name, str) and name in names:
            calls.append({"function": {"name": name, "arguments": args if args is not None else {}}})
    return calls


def _compact(messages, keep_tail=8):
    """上下文快满时，把早先的长工具结果截短。加载的技能不动，那是做事的依据。"""
    n = 0
    for m in messages[1:-keep_tail]:
        if m.get("role") == "tool" and m.get("tool_name") != "load_skill" and len(m.get("content", "")) > 500:
            m["content"] = m["content"][:300] + "\n…（较早的结果，上下文不够被压缩了，后面的原文你已经看不到。要引用里面的行号或细节，就重新读一遍）"
            n += 1
        if m.get("role") == "assistant" and len(m.get("content", "")) > 800:
            m["content"] = m["content"][:400] + "…"
    return n


def _strip_old_images(messages):
    """只保留最后一组图（图很占上下文），旧的换成一句话。"""
    idx = [i for i, m in enumerate(messages) if m.get("images")]
    for i in idx[:-1]:
        messages[i].pop("images", None)
        messages[i]["content"] += "（图已经看过，移除了）"


def run(job, task, chat=None, console=None, model="?", vision=False):
    """跑一个任务。chat(messages, tools) -> ollama.chat 的返回格式；不给就用真的 Ollama。"""
    con = console or Console()
    cfg = job.cfg
    if chat is None:
        model = ollama.pick_model(cfg)
        vision = "vision" in ollama.capabilities(cfg, model)
        chat = lambda msgs, spec, think=None: ollama.chat(cfg, model, msgs, spec, on_delta=con.delta, think=think)  # noqa
    spec = tools.specs(job.use_skills)
    names = {f["function"]["name"] for f in spec}
    messages = [{"role": "system", "content": system_prompt(job, task)}, {"role": "user", "content": "任务：%s" % task}]
    with open(job.file("task.txt"), "w", encoding="utf-8") as f:
        f.write(task)
    con.line("模型：%s    技能：%s    任务目录：%s" % (model, "%d 个" % len(job.skills) if job.use_skills else "关闭", job.path))
    for b in job.bad_skills:
        con.line("（技能有问题，已跳过）" + b)
    nudges, loops, t0, step, no_think = 0, 0, time.time(), 0, False
    for step in range(1, int(cfg["max_steps"]) + 1):
        con.line("\n──── 第 %d 轮 ────" % step)
        resp = chat(messages, spec, think=False if no_think else None)
        no_think = False
        if resp.get("looped") or (resp.get("cut") and not resp["tool_calls"]):
            why = "你刚才在重复同一段话，已经被打断" if resp.get("looped") else "你刚才写得太长，被截断了"
            con.line("\n（%s）" % why)
            loops += 1
            if loops > 5:
                con.line("\n模型反复打转，停止。")
                break
            messages.append({"role": "assistant", "content": "（这一轮的输出被打断了）"})
            messages.append({"role": "user", "content": "（系统）%s。不要反复想同一件事，直接调用一个工具。" % why})
            no_think = True
            continue
        calls = resp["tool_calls"] or parse_text_calls(resp["content"], names)
        amsg = {"role": "assistant", "content": resp["content"]}
        if calls:
            amsg["tool_calls"] = calls
        messages.append(amsg)
        compacted = resp.get("prompt_tokens", 0) > 0.75 * int(cfg["num_ctx"]) and _compact(messages)
        if compacted:
            con.line("\n（上下文用了 %d / %d，已压缩较早的工具结果）" % (resp["prompt_tokens"], cfg["num_ctx"]))
        if not calls:
            nudges += 1
            if nudges > 3:
                con.line("\n模型连续几轮没有调用工具，停止。")
                break
            messages.append({"role": "user", "content": "（系统）请调用工具继续；都做完了就调用 finish。"})
            continue
        nudges = 0
        for tc in calls:
            fn = tc.get("function", {})
            name, args = fn.get("name", ""), fn.get("arguments", {})
            shown = args if isinstance(args, str) else json.dumps(args, ensure_ascii=False)
            con.line("\n[工具] %s %s" % (name, shown if len(shown) < 160 else shown[:160] + "…"))
            text = tools.call(job, name, args)
            con.line("[结果] " + (text if len(text) < 1200 else text[:1200] + "\n…"))
            messages.append({"role": "tool", "tool_name": name, "content": text})
        if job.images:
            names = "、".join(os.path.basename(p) for p in job.images)
            if vision:
                messages.append({"role": "user", "content": "（系统）上面工具产出的图：%s。看图核对形状和位置。" % names,
                                 "images": [ollama.image_b64(p) for p in job.images[-4:]]})
            else:
                messages.append({"role": "user", "content": "（系统）工具产出了图 %s，但这个模型不能看图，只能根据文字报告判断。" % names})
            job.images = []
        _strip_old_images(messages)
        if compacted:
            messages.append({"role": "user", "content": "（系统）上下文快满了，较早的工具结果已经被压缩，原文看不到了。"
                             "已经查到的结论，现在就写进工作区的 notes.md（带 文件:行号）；以后写答案只用 notes.md 里记下的，"
                             "或者重新读过的内容，不要凭记忆写行号。"})
        with open(job.file("messages.json"), "w", encoding="utf-8") as f:
            json.dump([dict(m, images=["…"] * len(m["images"])) if m.get("images") else m for m in messages],
                      f, ensure_ascii=False, indent=1)
        if job.state["finished"]:
            break
    else:
        con.line("\n到了最多 %d 轮的上限，停止。" % cfg["max_steps"])
    job.state["rounds"] = step
    job.state["seconds"] = round(time.time() - t0)
    job.save()
    return job.state

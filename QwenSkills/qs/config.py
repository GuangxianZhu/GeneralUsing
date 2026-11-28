# -*- coding: utf-8 -*-
"""配置：默认值 ← config.json（仓库根目录，可没有）← 环境变量。"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULTS = {
    "ollama_host": "http://127.0.0.1:11434",
    "model": "auto",             # auto = 在 Ollama 里找 qwen，优先 q8
    "num_ctx": 32768,            # Ollama 默认上下文很小，技能一加载就会被截掉，这里一定要给够
    "think": True,
    "temperature": 0.4,
    "request_timeout": 1800,
    "max_steps": 60,
    "max_output": 12000,
    "skills_dir": "skills",
    "jobs_dir": "jobs",
    "catalog_max": 25,           # 技能超过这个数，系统提示里只放和任务最相关的这么多个，其余用 list_skills 搜
    "skill_max_chars": 6000,     # SKILL.md 超过这个长度，load_skill 会截断并提醒（27B 读长文后半段容易忘）
    "use_pending_lessons": True, # 待审的经验也给模型看（标明未审核）
    "script_timeout": 120,       # 技能脚本、run_python 最长运行秒数
}

ENV = {"OLLAMA_HOST": "ollama_host", "QS_MODEL": "model", "QS_NUM_CTX": "num_ctx",
       "QS_SKILLS_DIR": "skills_dir", "QS_JOBS_DIR": "jobs_dir"}


def load():
    cfg = dict(DEFAULTS)
    path = os.path.join(ROOT, "config.json")
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8-sig") as f:
                user = json.load(f)
            cfg.update({k: v for k, v in user.items() if k in DEFAULTS})
        except Exception as e:  # noqa
            print("config.json 读不了，先用默认配置：%s" % e)
    for env, key in ENV.items():
        v = os.environ.get(env)
        if v:
            d = DEFAULTS[key]
            cfg[key] = (v not in ("0", "false")) if isinstance(d, bool) else type(d)(v)
    host = cfg["ollama_host"]
    if not host.startswith("http"):
        host = "http://" + host
    cfg["ollama_host"] = host.rstrip("/").replace("0.0.0.0", "127.0.0.1")
    for k in ("skills_dir", "jobs_dir"):
        if not os.path.isabs(cfg[k]):
            cfg[k] = os.path.join(ROOT, cfg[k])
    return cfg

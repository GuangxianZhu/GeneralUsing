# QwenSkills 工作规则

- 说明文档、注释、给模型看的提示和报错一律用中文。
- 只用 Python 标准库，兼容 Python 3.10。只走 Ollama 原生接口 `/api/chat`。
- 工具返回给模型的文字：先给结论，再给细节，最后给下一步。
- 新技能：SKILL.md 正文 80 行以内；脚本放 scripts/，必须支持 --help，只用标准库。
- 改了 `qs/` 或任何技能脚本后运行 `python tests/test_fake.py`。
- 评测题：task.txt 不提技能名，结果写成固定文件名；必须带 solution/；加题或改判分后运行 `python -m qs evalcheck`。
- 所有 `.bat` 只用 ASCII 字符，换行用 CRLF。实际逻辑在 `start.bat`，第一步是 `git pull`；`启动.bat` 和 `自检.bat` 只负责调用它。
- `jobs/`、`review/`、`data/`、`config.json` 不提交。

---
name: windows-bat
description: 给 Python 程序写 Windows 一键启动 .bat（先 git pull 更新 main，再准备环境、运行）时用
keywords: bat, 批处理, 一键启动, 启动脚本, windows, git pull, 双击
---

## 步骤
1. 照 `examples/start.bat` 写 `start.bat`：所有逻辑放在这一个文件里，顺序固定：
   切到 bat 所在目录 → `git pull --ff-only origin main` → 找 uv / python 建 .venv → 装 requirements.txt → 运行 → pause。
2. 需要中文文件名的入口（比如 `启动.bat`），里面只写两行：`@echo off` 和 `call "%~dp0start.bat" %*`。
3. 写完运行 `run_skill_script("windows-bat", "scripts/check_bat.py", ["start.bat"])` 检查，有问题改到通过为止。

## 规矩
- .bat 内容只用 ASCII 字符（提示文字用英文），换行用 CRLF。中文会因为代码页变成乱码甚至让命令断掉。
- 第一行 `@echo off`，紧接着 `cd /d "%~dp0"`：双击时当前目录不一定是 bat 所在目录。
- git pull 失败（没装 git、有本地修改、没网）只提示一句，继续用当前版本运行，不要退出。
- 判断是不是 git 仓库用 `git rev-parse --is-inside-work-tree`，不要用 `if exist ".git"`：程序放在大仓库的子文件夹里时没有 .git。
- 结尾一定要 `pause`，不然报错一闪就没了。
- 路径一律加双引号，用户目录里可能有空格。

## 常见错误
- `if errorlevel 1` 的意思是「≥1」，判断要紧跟在命令后面，中间插了 echo 就不准了。
- 括号块 `( ... )` 里用 `%变量%` 取到的是进块之前的值；尽量用 goto 标签代替大括号块。

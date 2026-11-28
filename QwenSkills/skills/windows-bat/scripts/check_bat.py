# -*- coding: utf-8 -*-
"""检查 Windows .bat：只用 ASCII、CRLF 换行、@echo off、cd /d "%~dp0"、git pull、pause。"""
import argparse
import re
import sys


def check(path, need_pull=True):
    raw = open(path, "rb").read()
    problems, notes = [], []
    bad = [(i + 1, l) for i, l in enumerate(raw.split(b"\n")) if any(b > 127 for b in l)]
    if bad:
        problems.append("有非 ASCII 字符（中文等），第 %s 行。提示文字改成英文。" % "、".join(str(i) for i, _ in bad[:8]))
    lf = raw.count(b"\n")
    crlf = raw.count(b"\r\n")
    if lf and crlf != lf:
        problems.append("换行不是 CRLF（%d 处只有 LF）。写文件时把 \\n 换成 \\r\\n。" % (lf - crlf))
    text = raw.decode("ascii", "replace")
    lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().lower().startswith(("rem", "::"))]
    low = [l.lower() for l in lines]
    if not low or low[0] != "@echo off":
        problems.append("第一行要是 @echo off。")
    is_wrapper = any(l.startswith("call ") and "start.bat" in l for l in low) and len(low) <= 3
    if is_wrapper:
        notes.append("这是只负责调用 start.bat 的入口文件。")
        return problems, notes
    if not any(re.match(r'cd\s+/d\s+"?%~dp0"?', l) for l in low):
        problems.append('缺 cd /d "%~dp0"：双击时当前目录不一定是 bat 所在目录。')
    if need_pull:
        pull = [i for i, l in enumerate(low) if l.startswith("git pull")]
        if not pull:
            problems.append("缺 git pull（先更新 main 再运行）。")
        else:
            run_idx = [i for i, l in enumerate(low) if re.search(r"python(\.exe)?\"?\s|uv run", l) and "venv" not in l and "pip" not in l]
            if run_idx and run_idx[0] < pull[0]:
                problems.append("git pull 要放在运行程序之前。")
            if not any("errorlevel" in l for l in low[pull[0] + 1:pull[0] + 3]):
                notes.append("建议：git pull 后面判断 errorlevel，失败时提示一句继续运行。")
    if "pause" not in low:
        problems.append("结尾缺 pause，报错会一闪而过。")
    return problems, notes


def main():
    ap = argparse.ArgumentParser(description="检查 Windows .bat 文件的常见问题")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--no-pull", action="store_true", help="不要求 git pull")
    a = ap.parse_args()
    total = 0
    for f in a.files:
        try:
            problems, notes = check(f, not a.no_pull)
        except OSError as e:
            print("%s：读不了（%s）" % (f, e))
            total += 1
            continue
        print("%s：%s" % (f, "通过" if not problems else "%d 个问题" % len(problems)))
        for p in problems:
            print("  - " + p)
        for n in notes:
            print("  · " + n)
        total += len(problems)
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa
        pass
    main()

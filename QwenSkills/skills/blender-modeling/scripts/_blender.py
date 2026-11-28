# -*- coding: utf-8 -*-
"""找 Blender、在后台跑 _bl_runner.py，把结果（QS_RESULT 那一行 JSON）拿回来。在 Blender 外面运行。

找 Blender 的顺序：
  1. 环境变量 QS_BLENDER（blender.exe 的路径，或者一个装了 bpy 模块的 python）
  2. QwenSkills 根目录 config.json 里的 "blender"
  3. PATH 里的 blender
  4. Windows 常见安装位置（Program Files\\Blender Foundation\\Blender *、Steam）挑版本最新的
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.join(HERE, "_bl_runner.py")
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))


def _ver(path):
    m = re.search(r"(\d+)\.(\d+)", path)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def find():
    """返回 (类型, 路径)：类型是 "blender" 或 "python"（装了 bpy 的 python）；找不到返回 (None, 说明)。"""
    cands = []
    env = os.environ.get("QS_BLENDER")
    if env:
        cands.append(env)
    cfgp = os.path.join(ROOT, "config.json")
    if os.path.exists(cfgp):
        try:
            v = json.load(open(cfgp, encoding="utf-8-sig")).get("blender")
            if v:
                cands.append(v)
        except ValueError:
            pass
    w = shutil.which("blender")
    if w:
        cands.append(w)
    if os.name == "nt":
        pats = [r"C:\Program Files\Blender Foundation\Blender*\blender.exe",
                r"C:\Program Files\Blender Foundation\*\blender.exe",
                r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
                r"D:\SteamLibrary\steamapps\common\Blender\blender.exe",
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Blender Foundation\Blender*\blender.exe")]
        found = []
        for p in pats:
            found += glob.glob(p)
        cands += sorted(set(found), key=_ver, reverse=True)
    for c in cands:
        if not os.path.isfile(c):
            continue
        base = os.path.basename(c).lower()
        if base.startswith("python"):
            return "python", c
        return "blender", c
    return None, ("没找到 Blender。装了的话，在 QwenSkills 文件夹的 config.json 里写 "
                  "{\"blender\": \"C:\\\\Program Files\\\\Blender Foundation\\\\Blender 4.2\\\\blender.exe\"}，"
                  "或者设置环境变量 QS_BLENDER。")


def run(args, timeout=300):
    """在 Blender 里跑 _bl_runner.py args…，返回 (结果字典 或 None, 原始输出)。"""
    kind, exe = find()
    if kind is None:
        return {"ok": False, "error": exe, "no_blender": True}, ""
    if kind == "blender":
        cmd = [exe, "--background", "--factory-startup", "--python", RUNNER, "--"] + list(args)
    else:
        cmd = [exe, RUNNER, "--"] + list(args)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Blender 运行超过 %d 秒被停掉了。模型是不是太复杂（细分、阵列数量太多）？" % timeout}, ""
    out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    for line in reversed(out.splitlines()):
        if line.startswith("QS_RESULT "):
            try:
                return json.loads(line[10:]), out
            except ValueError:
                break
    tail = "\n".join(l for l in out.splitlines()[-25:] if l.strip())
    return {"ok": False, "error": "Blender 没有正常返回结果（退出码 %s）。最后的输出：\n%s" % (p.returncode, tail)}, out


def version():
    kind, exe = find()
    return kind, exe

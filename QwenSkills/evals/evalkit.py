# -*- coding: utf-8 -*-
"""评测题的判分工具。每道题的 check.py 这样写：

    from evalkit import Check
    c = Check()                          # 工作区路径从命令行第一个参数来
    ans = c.json("answer.json")
    c.ok("合计对", ans and abs(ans["苹果"] - 123.4) < 0.01, ans)
    c.done()                             # 打印每一项，最后一行是 SCORE {...}

技能目录从环境变量 QS_SKILLS_DIR 来（评测运行器会设好），判分时可以借用技能里的检查脚本。
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


class Check:
    def __init__(self, ws=None):
        self.ws = os.path.abspath(ws or (sys.argv[1] if len(sys.argv) > 1 else "."))
        self.skills = os.environ.get("QS_SKILLS_DIR") or os.path.join(os.path.dirname(HERE), "skills")
        self.items = []

    def path(self, name):
        return os.path.join(self.ws, name)

    def exists(self, name):
        return os.path.isfile(self.path(name))

    def read(self, name):
        p = self.path(name)
        if not os.path.isfile(p):
            return None
        raw = open(p, "rb").read()
        for enc in ("utf-8-sig", "utf-8", "cp932", "gbk"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", "replace")

    def json(self, name):
        t = self.read(name)
        if t is None:
            self.ok("有 %s" % name, False, "文件不存在")
            return None
        try:
            return json.loads(t)
        except ValueError as e:
            self.ok("%s 是合法 JSON" % name, False, e)
            return None

    def ok(self, name, cond, detail=""):
        self.items.append((name, bool(cond), "" if cond else str(detail)[:200]))
        return bool(cond)

    def skill_script(self, skill, script, *args):
        """借用技能里的脚本，返回 (退出码, 输出)。"""
        p = os.path.join(self.skills, skill, script)
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, p] + list(args), cwd=self.ws, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60, env=env)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    def blender_build(self, model):
        """在 Blender 里跑工作区里的 model（不渲染），返回检查结果字典；没有 Blender 时返回 None。"""
        sys.path.insert(0, os.path.join(self.skills, "blender-modeling", "scripts"))
        import _blender
        if _blender.find()[0] is None:
            return None
        import tempfile
        out = tempfile.mkdtemp(prefix="qs_bl_")
        res, _ = _blender.run(["build", os.path.join(self.ws, model), out, "--no-render"], timeout=300)
        return res

    def done(self):
        passed = sum(1 for _, c, _ in self.items if c)
        for name, c, detail in self.items:
            print(("PASS " if c else "FAIL ") + name + ("" if c else "  ← " + detail))
        total = len(self.items) or 1
        print("SCORE " + json.dumps({"passed": passed, "total": len(self.items), "score": round(passed / total, 3)}))
        sys.exit(0)


def num(x):
    try:
        return float(str(x).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def near(a, b, tol=0.01):
    a = num(a)
    return a is not None and abs(a - b) <= tol


def has_kana(text):
    return bool(re.search(r"[぀-ゟ]", text or ""))

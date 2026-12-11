# -*- coding: utf-8 -*-
"""第 17～21 关的状态。由 steps.py 调用。"""
from states_912 import SAME

HAPPY = [("上电初始化", "完成"), ("停止", "准备"), ("准备中", "完成"), ("保温中", "供出"), ("供出中", "停止供出"), ("保温中", "中止"), ("中止处理中", "完成")]
HOW = {"完成": "让每个功能正常走到最后一步", "超时": "每个会等传感器的步骤，各让那个传感器一直不变",
       "重故障": "每个状态下各做出一次等级为「重」的报警（用 A05 槽液位矛盾）", "EMO": "每个状态下各按一次急停",
       "通信断": "每个状态下各断一次上位通信"}


def q(s):
    return s.replace("?", "").replace("？", "")


def use_map(S):
    return {r[0]: set(x for x in r[1].split("、") if x and x != "无") for r in S["use"]}


def pair_cell(a, b, use):
    if "上电初始化" in (a, b):
        return "并行:两路一起上电" if a == b else "不可能:同一个控制器，两路一起上电"
    ra, rb = use.get(a, set()), use.get(b, set())
    drain = "排水罐" in ra and "排水罐" in rb
    water = "给水" in ra and "给水" in rb
    if drain and water:
        return "并行:抢排水罐，先到的先排，另一路等；给水可以同时用"
    if drain:
        return "并行:抢排水罐，先到的先排，另一路等"
    if water:
        return "并行:同时用给水，允许"
    return "并行:互不影响"


def refill_pair(S):
    use = use_map(S)
    names = S["pair_head"]
    S["pair"] = [[a] + [("（对称）" if j < i else pair_cell(a, b, use)) for j, b in enumerate(names)] for i, a in enumerate(names)]


def gen_tests(S, stage=5):
    T = []
    T.append(["T④-00", "正常流程走一遍", "上电 → 准备 → 供出 → 停止供出 → 中止", "每一步去的状态和 ④ 写的一样；最后回到停止",
              "、".join(f"④:{s}×{e}" for s, e in HAPPY), "模拟器", "未做"])
    if stage >= 2:
        imp = []
        for j, ev in enumerate(S["events"]):
            ok = [r[0] for r in S["stm"] if not q(r[1 + j]).startswith("不可能")]
            imp += [(r[0], ev) for r in S["stm"] if q(r[1 + j]).startswith("不可能")]
            how = HOW.get(ev, f"用模拟器把这一路依次放到下面每个状态，各发一次「{ev}」")
            T.append([f"T④-{j + 1:02d}", f"每个状态下来一次「{ev}」", how, "每一格都和 ④ 这一列写的一样：去的状态、应答码、报警",
                      "、".join(f"④:{s}×{ev}" for s in ok), "实机" if ev == "EMO" else "模拟器", "未做"])
        T.append(["T④-评审", "④ 里写「不可能」的格子", "两个人一起逐格读理由。理由说不通的，改掉", "每一格的理由都成立",
                  "、".join(f"④:{s}×{e}" for s, e in imp), "桌面评审", "未做"])
    if stage >= 3:
        names, rest, n = S["pair_head"], [], 0
        for i, a in enumerate(names):
            for j, b in enumerate(names):
                if j < i:
                    continue
                t = S["pair"][i][1 + j]
                if "抢排水罐" in t or "同时用给水" in t:
                    n += 1
                    what = "排水罐" if "抢排水罐" in t else "给水"
                    T.append([f"T⑪-{n:02d}", f"第1路 {a}，第2路 {b}", f"两路用模拟器分别放到这两个状态，让它们同时走到用{what}的那一步",
                              t.split(":", 1)[1], f"⑪:{a}×{b}", "模拟器", "未做"])
                else:
                    rest.append((a, b))
        chunks, cur = [], []
        for a, b in rest:
            item = f"⑪:{a}×{b}"
            if cur and len("、".join(cur + [item])) > 230:
                chunks.append(cur); cur = []
            cur.append(item)
        chunks.append(cur)
        for k, c in enumerate(chunks):
            T.append([f"T⑪-评审{k + 1}", "⑪ 里「互不影响」「不可能」的格子", "对照「⑪资源使用」页逐格看：两个状态确实没有共用的东西", "每一格都说得通",
                      "、".join(c), "桌面评审", "未做"])
    covered = set()
    if stage >= 4:
        for r in S["fm"]:
            if r[5] and not r[5].startswith("—"):
                first = r[5].split("、")[0]
                covered.add(first)
                T.append([f"T⑭-{r[0]}", f"{r[1]} {r[2]}", "在模拟器里做出这个故障，然后跑一遍会用到它的功能", f"出 {first}；{r[6]}",
                          f"⑭:{r[0]}、⑨:{first}", "实机" if "停不住" in r[6] else "模拟器", "未做"])
    if stage >= 5:
        for a in S["alarm"]:
            if a[0] not in covered:
                T.append([f"T⑨-{a[0]}", a[1], f"做出检测条件：{q(a[2])}", f"出 {a[0]}；等级{q(a[5])}，影响{q(a[6])}", f"⑨:{a[0]}", "模拟器", "未做"])
    return T


def build_states(S, snap):
    def stm(state):
        return [x for x in S["stm"] if x[0] == state][0]

    def cell(state, ev, val):
        r = stm(state)
        j = 1 + S["events"].index(ev)
        while len(r) <= j:
            r.append("")
        r[j] = val

    def opn(no):
        return [r for r in S["open"] if r[0] == no][0]

    # ============================================================ 第 17 关
    for k in range(1, 6):
        S["test"] = gen_tests(S, k)
        snap(f"17-{k}")

    # ============================================================ 第 18 关
    for r in S["open"]:
        r[4] = "评审前 2 周"
    snap("18-1")
    for no, dec in (("Q01", "按默认：补一行 V5B，通道 SOL-8"), ("Q03", "按默认：第2路是 F1B"), ("Q07", "按默认：三个都是正常时 ON；T1A 量程 0～100 ℃")):
        opn(no)[6], opn(no)[7] = "已决", dec
    opn("Q07")[2] = "② ⑧ ⑨"
    v5b = [r for r in S["io"] if r["tag"] == "V5B"][0]
    for k in v5b:
        if isinstance(v5b[k], str):
            v5b[k] = v5b[k].lstrip("?")
    for r in S["sens"]:
        if r[0] in ("K1A", "T1A", "EMO", "LK9"):
            r[3] = r[3].lstrip("?")
    for r in S["ce"]:
        if r[0] in ("急停", "过温", "漏液"):
            r[2] = r[2].lstrip("?")
    for r in S["alarm"]:
        if r[0] in ("A04", "A90", "A91"):
            r[2] = r[2].lstrip("?")
    snap("18-2")

    # ============================================================ 第 19 关
    S["sources"][2][6] = S["sources"][2][7] = "是"
    snap("19-1")
    S["open"].append(["Q19", "T1A 断线的时候读到的是什么数（超出量程上限，还是下限）。报警 A11 靠它判断", "② ⑨ ⑭", "电气担当", "评审前 2 周", "超出量程上限", "未决", ""])
    snap("19-2")

    # ============================================================ 第 20 关：加一个功能「槽排空」
    NEW = "槽排空中"
    S["seq"].append(["槽排空", 1, "排液", "L3A 变 OFF", "完成", "停（见④）", ""])
    S["stdef"].append([NEW, "动作", "从 ⑥「槽排空」的第 1 步开始", "槽排空"])
    snap("20-1")
    S["events"].append("槽排空")
    for r in S["stm"]:
        r.append("")
    S["stm"].append([NEW] + [""] * len(S["events"]))
    colv = {"上电初始化": "拒绝:NG1", "停止": "→槽排空中", "中止处理中": "拒绝:NG1", "异常停止": "拒绝:NG3", NEW: SAME}
    for r in S["stm"]:
        cell(r[0], "槽排空", colv.get(r[0], "拒绝:NG2"))
    rowv = {"准备": "拒绝:NG2", "供出": "拒绝:NG2", "停止供出": "拒绝:NG2", "槽洗净": "拒绝:NG2", "管路排放": "拒绝:NG2", "中止": "→中止处理中",
            "完成": "→停止", "超时": "报警:排液超时→异常停止", "重故障": "→异常停止", "EMO": "→异常停止", "报警复位": SAME,
            "设定温度变更": "→本状态(记下新值)", "通信断": "报警:通信断→本状态(做完为止)", "切换维护": "拒绝:NG2", "解除维护": SAME}
    for ev, v in rowv.items():
        cell(NEW, ev, v)
    k = [i for i, r in enumerate(S["hif"]) if r[0] == "管路排放"][0]
    S["hif"].insert(k + 1, ["槽排空", "上→下", "每路", "脉冲", "槽排空", "长期停机前用"])
    sc = [r for r in S["hif"] if r[0] == "状态码"][0]
    sc[5] = sc[5].replace("10 个值", "11 个值")
    snap("20-2")
    S["use"].append([NEW, "排水罐", "⑥ 槽排空 → ⑤ 排液"])
    S["pair_head"].append(NEW)
    refill_pair(S)
    S["rec"].append([NEW, "→停止", "→停止", "→本状态(接着做)", "水排了一半", "可以直接发任何指令"])
    snap("20-3")
    S["test"] = gen_tests(S, 5)
    snap("20-4")

    # ============================================================ 第 21 关：改一条需求（Q09 定了：先排掉旧水）
    opn("Q09")[6], opn("Q09")[7] = "已决", "和默认不同：先把旧水排掉，再给水"
    snap("21-1")
    prep = [r for r in S["seq"] if r[0] == "准备"]
    i0 = S["seq"].index(prep[0])
    for r in prep:
        r[1] += 1
        r[4] = r[4].replace("→ 3", "→ 4").replace("→ 2", "→ 3")
    prep[0][6] = ""
    S["seq"].insert(i0, ["准备", 1, "排液", "L3A 变 OFF", "→ 2", "停（见④）", "槽本来就是空的：马上满足，直接到第 2 步"])
    cell("准备中", "超时", "报警:排液超时 / 给水超时 / 升温超时→异常停止")
    snap("21-2")
    u = [r for r in S["use"] if r[0] == "准备中"][0]
    u[1], u[2] = "给水、排水罐", "⑥ 准备第 1、2 步 → ⑤ 排液、给水"
    refill_pair(S)
    r = [x for x in S["rec"] if x[0] == "准备中"][0]
    r[4], r[5] = "可能正在排旧水，也可能在给水、升温。水位和温度都不定", "可以直接再发「准备」（会先排掉）"
    snap("21-3")
    S["test"] = gen_tests(S, 5)
    snap("21-4")

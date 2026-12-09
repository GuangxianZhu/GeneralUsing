"""把识别结果和样图的标准答案对分。用法：python tests/score.py [样图目录]"""
import collections
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pid_analyzer.config import load_config          # noqa: E402
from pid_analyzer.recognize import recognize         # noqa: E402
from pid_analyzer.geom import UF                     # noqa: E402


def nets(nodes, edges, boundary):
    """把不算设备的节点当导线，求出每个管网连着哪些设备。boundary: 节点号 -> 设备名。"""
    uf = UF()
    inc = collections.defaultdict(list)
    for i, e in enumerate(edges):
        uf.find(("e", i))
        for end in (e["a"], e["b"]):
            inc[end].append(i)
    for n, es in inc.items():
        if n not in boundary:
            for i in es[1:]:
                uf.union(("e", es[0]), ("e", i))
    out = collections.defaultdict(collections.Counter)
    for i, e in enumerate(edges):
        for end in (e["a"], e["b"]):
            if end in boundary:
                out[uf.find(("e", i))][boundary[end]] += 1
    return collections.Counter(frozenset(c.items()) for c in out.values() if c)


def score(pdf, truth_path, cfg, dictionary=None, verbose=True):
    if not os.path.exists(pdf):
        return None
    truth = json.load(open(truth_path, encoding="utf-8"))
    doc, res = recognize(pdf, cfg, dictionary)
    tn = [n for n in truth["nodes"] if n["kind"] != "junction"]
    rn = [n for n in res["nodes"] if n["type"] not in ("junction", "label")]
    # 位置配对
    cand = []
    for t in tn:
        b = t["bbox"]
        tc = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        for r in rn:
            if r["page"] != t["page"]:
                continue
            d = math.dist(tc, (r["x"], r["y"]))
            inside = b[0] - 3 <= r["x"] <= b[2] + 3 and b[1] - 3 <= r["y"] <= b[3] + 3
            if inside or d <= 16:
                cand.append((0 if inside else 1, d, t["id"], r["id"]))
    cand.sort()
    t2r, r2t = {}, {}
    for _, d, tid, rid in cand:
        if tid not in t2r and rid not in r2t:
            t2r[tid], r2t[rid] = rid, tid
    # 管网
    t_edges = [e for e in truth["edges"] if e["kind"] != "signal"]
    for l in truth["offpage_links"]:
        if len(l["nodes"]) == 2:
            t_edges.append({"a": l["nodes"][0], "b": l["nodes"][1]})
    tb = {n["id"]: n["id"] for n in tn if n["kind"] not in ("source", "sink") or not n.get("link")}
    tnets = nets(truth["nodes"], t_edges, tb)
    rb = {rid: tid for rid, tid in r2t.items() if tid in tb}
    rnets = nets(res["nodes"], res["edges"], rb)
    ok = sum((tnets & rnets).values())
    total = sum(tnets.values())
    # 位号
    rmap = {n["id"]: n for n in res["nodes"]}
    tagged = [t for t in tn if t.get("tag")]
    tag_ok = [t for t in tagged if t["id"] in t2r and rmap[t2r[t["id"]]].get("tag") == t["tag"]]
    missing = [t["id"] for t in tn if t["id"] not in t2r]
    extra = [r for r in rn if r["id"] not in r2t]
    name = os.path.basename(pdf)
    print(f"{name}: 管网 {ok}/{total}  位号 {len(tag_ok)}/{len(tagged)}  设备配上 {len(t2r)}/{len(tn)}  "
          f"多出来的节点 {len(extra)}  待确认 {len(res['issues'])}  字体 {res['fonts']}")
    if verbose:
        if missing:
            print("   没认出来的设备:", missing[:20])
        bad = [(t["tag"], rmap[t2r[t["id"]]].get("tag") if t["id"] in t2r else None) for t in tagged if t not in tag_ok]
        if bad:
            print("   位号不对 (应为, 读成):", bad[:20])
        for sig, n in list((tnets - rnets).items())[:8]:
            print("   缺的管网:", sorted(dict(sig)))
        for sig, n in list((rnets - tnets).items())[:8]:
            print("   错的管网:", sorted(dict(sig)))
        if extra:
            print("   多出来:", [(r["type"], r.get("shape"), r["x"], r["y"]) for r in extra[:12]])
    return ok, total, len(tag_ok), len(tagged), res


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "samples", "out")
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    for key in ("C_pid", "B_pfd", "A_hmi"):
        for suffix in ("", "_serif", "_seltext", "_explode"):
            if only and only not in key + suffix:
                continue
            cfg = load_config()
            if key == "A_hmi":
                cfg["tag_patterns"] = ["^[0-9]{2}$", "^[A-Z]{1,4}-?[0-9]{1,4}[A-Z]?$"]
            score(os.path.join(d, f"sample_{key}{suffix}.pdf"), os.path.join(d, f"sample_{key}.truth.json"), cfg)
    # 带上对象表当位号词典再跑一遍；另外故意不给本机没有的那套字体，看换字体后还能读对多少
    from pid_analyzer.tablejoin import load_table
    cfg = load_config()
    tb = load_table(os.path.join(d, "sample_C_control_table.pdf"), cfg["tag_patterns"])
    for suffix, excl in (("", []), ("", ["liberationsans-regular"]), ("_serif", ["liberationserif-regular"])):
        if only and only not in "C_pid" + suffix:
            continue
        for dic in (None, sorted(tb["rows"])):
            cfg = load_config(overrides={"fonts_exclude": excl})
            print("词典" if dic else "无词典", "排除字体", excl, end="  ")
            score(os.path.join(d, f"sample_C_pid{suffix}.pdf"), os.path.join(d, "sample_C_pid.truth.json"), cfg, dic)

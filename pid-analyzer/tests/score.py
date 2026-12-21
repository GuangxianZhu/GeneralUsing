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


def scaled_copy(pdf, k, out):
    """把图纸整体缩放 k 倍另存（模拟“整张很大、细节很小”或反过来的图）。"""
    import pymupdf
    src = pymupdf.open(pdf)
    dst = pymupdf.open()
    for pg in src:
        page = dst.new_page(width=pg.rect.width * k, height=pg.rect.height * k)
        page.show_pdf_page(page.rect, src, pg.number)
    dst.save(out, deflate=True)
    return out


def recognize_as_image(pdf, cfg):
    """按图片认（不用 PDF 里的线和字）：两遍，第一遍找出字形并归类定名，第二遍带着字体认。"""
    from pid_analyzer import rimage, rtext
    doc, res, extra = rimage.recognize_images(pdf, cfg, None)
    font, _ = rtext.build_font([e[0] for e in extra], extra[0][1] if extra else 10, None)
    if font is not None:
        doc, res, extra = rimage.recognize_images(pdf, cfg, font)
    return doc, res


def score(pdf, truth_path, cfg, dictionary=None, verbose=True, scale=1.0, image=False):
    if not os.path.exists(pdf):
        return None
    truth = json.load(open(truth_path, encoding="utf-8"))
    for n in truth["nodes"]:
        n["bbox"] = [v * scale for v in n["bbox"]]
    doc, res = recognize_as_image(pdf, cfg) if image else recognize(pdf, cfg, dictionary)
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
            m = 3 * scale
            inside = b[0] - m <= r["x"] <= b[2] + m and b[1] - m <= r["y"] <= b[3] + m
            if inside or d <= 16 * scale:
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
    # 虚线框：名字对、框里的设备也对，才算对
    reg = ""
    if truth.get("regions"):
        rname = {r["id"]: r for r in res.get("regions", [])}

        def chain(rid):
            out = set()
            while rid:
                out.add(rname[rid]["name"])
                rid = rname[rid]["parent"]
            return out

        got = collections.defaultdict(set)
        for r in rn:
            if r["id"] in r2t:
                for nm in chain(r.get("region")):
                    got[nm].add(r2t[r["id"]])
        if image:                                              # 按图片认时，框名里的空格不一定分得出来
            got = {k.replace(" ", ""): v for k, v in got.items()}
            rok = sum(1 for r in truth["regions"] if got.get(r["name"].replace(" ", "")) == set(r["members"]))
        else:
            rok = sum(1 for r in truth["regions"] if got.get(r["name"]) == set(r["members"]))
        reg = f"  虚线框 {rok}/{len(truth['regions'])}"
        if verbose and rok < len(truth["regions"]):
            print("   框没对上:", [r["name"] for r in truth["regions"] if got.get(r["name"]) != set(r["members"])][:10],
                  "认出来的框名:", sorted({r["name"] for r in res.get("regions", [])})[:20])
    print(f"{name}: 管网 {ok}/{total}  位号 {len(tag_ok)}/{len(tagged)}  设备配上 {len(t2r)}/{len(tn)}{reg}  "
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


def special_cases():
    """几种容易认错的画法，现场造一张小图来验。"""
    import collections as C
    import tempfile
    import pymupdf
    from pid_analyzer.extract import load

    doc = pymupdf.open()
    pg = doc.new_page(width=600, height=400)
    sh = pg.new_shape()
    xs = [100 + 6 * i for i in range(12)]
    for x in xs:                                   # 12 根竖管
        sh.draw_line((x, 50), (x, 300))
        sh.finish(width=0.9, color=(0, 0, 0), closePath=False)
    cuts = [80] + [v for x in xs for v in (x - 1.5, x + 1.5)] + [300]
    for a, b in zip(cuts[0::2], cuts[1::2]):       # 一根横管，在每根竖管处断开（断开式交叉）
        sh.draw_line((a, 150), (b, 150))
        sh.finish(width=0.9, color=(0, 0, 0), closePath=False)
    x = 60
    while x < 400:                                 # 一条打散的虚线，每一小段还画了两遍
        sh.draw_line((x, 220), (min(x + 5, 400), 220))
        sh.finish(width=0.35, color=(0, 0, 0))
        x += 7.5
    sh.commit()
    tw = pymupdf.TextWriter(pg.rect)
    tw.append((300, 350), "AV-101 TEST LINE", fontsize=6)
    tw.write_text(pg)
    path = os.path.join(tempfile.gettempdir(), "pid_special.pdf")
    doc.save(path)
    _, res = recognize(path, load_config())
    kinds = C.Counter(n["type"] for n in res["nodes"])
    ok = kinds == {"open": 26} and len(res["edges"]) == 13
    print(f"断开式交叉 + 打散的虚线: {'对' if ok else '不对'}（管头 {kinds.get('open', 0)}/26，管段 {len(res['edges'])}/13）")
    return ok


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
    if not only or only in "special":
        special_cases()
    # 压力测试：大图幅、密集管线、点划线框
    for suffix in ("", "_dashpat"):
        if only and only not in "D_dense" + suffix:
            continue
        score(os.path.join(d, f"sample_D_dense{suffix}.pdf"), os.path.join(d, "sample_D_dense.truth.json"), load_config())
    # 同一批样图当成图片来认（不用 PDF 里的线和字）。
    # E_fine 是另一种画法（细线、小符号、圆环连接点、交叉处断开、涂黑的阀）：这种图要按图片认
    if not only or only in "image":
        for key in ("C_pid", "D_dense", "E_fine", "B_pfd"):
            print("按图片认", end="  ")
            score(os.path.join(d, f"sample_{key}.pdf"), os.path.join(d, f"sample_{key}.truth.json"), load_config(), verbose=False, image=True)
        for key in ("E_fine", "F_stroke"):                     # 纯黑白 TIF：直接把图片文件给它。F_stroke 的位号是 CAD 线字体
            print("TIF", end="  ")
            score(os.path.join(d, f"sample_{key}_300dpi.tif"), os.path.join(d, f"sample_{key}.truth.json"), load_config(), verbose=False, image=True)
    # 按图片认时换几种渲染大小：管网不该跟着变（位号会受影响：字太小认不准）
    if only == "imagescale":
        from pid_analyzer import rimage
        keep = rimage.TEXT_PX
        for px in (11, 13, 20, 24):
            rimage.TEXT_PX = px
            for key in ("D_dense", "E_fine"):
                print(f"按图片认，字高 {px} 像素", end="  ")
                score(os.path.join(d, f"sample_{key}.pdf"), os.path.join(d, f"sample_{key}.truth.json"), load_config(), verbose=False, image=True)
        rimage.TEXT_PX = keep
    # 整张图缩放后再认：阈值都应该跟着文字大小走，结果不该变
    import tempfile
    for key in ("C_pid", "B_pfd", "D_dense"):
        for k in (0.2, 0.4, 3.0):
            if only and only not in "scale":
                continue
            src = os.path.join(d, f"sample_{key}.pdf")
            tmp = os.path.join(tempfile.gettempdir(), f"sample_{key}_x{k}.pdf")
            print(f"缩放 {k} 倍", end="  ")
            score(scaled_copy(src, k, tmp), os.path.join(d, f"sample_{key}.truth.json"), load_config(), scale=k)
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

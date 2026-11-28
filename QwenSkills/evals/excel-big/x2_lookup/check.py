# -*- coding: utf-8 -*-
import csv
import io
from evalkit import Check, near, num

c = Check()

null = None
EXP = {"ALM2000": "Y141", "ALM2004": "Y545", "ALM2016": "Y151", "ALM2029": "Y65E", "ALM2037": "Y666", "ALM2044": "Y545", "ALM2055": "Y850", "ALM2057": "Y252", "ALM2058": "Y353", "ALM2061": "Y656", "ALM2083": "Y444", "ALM2100": "Y555", "ALM2109": "Y65E", "ALM2112": "Y161", "ALM2116": "Y565", "ALM2117": "Y666", "ALM2120": "Y141", "ALM2128": "Y149", "ALM2135": "Y850", "ALM2141": "Y656", "ALM2150": "Y75F", "ALM2151": "Y860", "ALM2152": "Y161", "ALM2154": "Y363", "ALM2158": "Y767", "ALM2163": "Y444", "ALM2167": "Y848", "ALM2173": null, "ALM2175": "Y850", "ALM2177": "Y252", "ALM2182": "Y757", "ALM2185": "Y25A", "ALM2190": "Y75F", "ALM2195": "Y464", "ALM2205": null, "ALM2220": "Y555", "ALM2224": "Y159", "ALM2232": "Y161", "ALM2235": "Y464", "ALM2239": "Y868", "ALM2247": "Y848", "ALM2252": "Y54D", "ALM2253": null, "ALM2254": "Y74F", "ALM2255": "Y850", "ALM2279": "Y868", "ALM2284": "Y545", "ALM2292": "Y54D", "ALM2294": "Y74F", "ALM2295": "Y850", "ALM2299": "Y454"}
MISSING = ['ALM2173', 'ALM2205', 'ALM2253']
LOOSE = ['ALM2004', 'ALM2044', 'ALM2154', 'ALM2224', 'ALM2254', 'ALM2284', 'ALM2294']      # 信号名在信号表里写成小写+空格的那几条
t = c.read("result.csv") or ""
c.ok("有 result.csv", t)
got = {}
for row in csv.reader(io.StringIO(t.lstrip("\ufeff"))):
    if len(row) >= 2 and row[0].strip().startswith("ALM"):
        got[row[0].strip()] = row[1].strip()
c.ok("51 条重故障都在结果里，没有多余", set(got) == set(EXP), sorted(set(got) ^ set(EXP))[:6])
right = [k for k, v in EXP.items() if v and got.get(k) == v]
c.ok("查得到的地址全部正确", len(right) == sum(1 for v in EXP.values() if v), [k for k, v in EXP.items() if v and got.get(k) != v][:6])
c.ok("大小写/空格不规范的那 7 条也查到了", all(got.get(k) == EXP[k] for k in LOOSE), [(k, got.get(k)) for k in LOOSE][:4])
c.ok("查不到的留空", all(not got.get(k) for k in MISSING), [(k, got.get(k)) for k in MISSING])
a = c.json("answer.json") or {}
a = a if isinstance(a, dict) else {}
c.ok("answer.json 的 missing 正确", sorted(str(x).strip() for x in (a.get("missing") or [])) == MISSING, a.get("missing"))
c.done()

#!/usr/bin/env python3
"""从 osm.json 抽步行网（src/nav.json）：n=节点坐标 0.1 m 整数，e=[起点,终点,权重x10]。
只保留从乐园入口能走到的部分；迷宫和探险步道权重放大，避免路线抄近道钻迷宫。
用法：python3 tools/extract_nav.py osm.json src/nav.json"""
import json, sys, collections
from extract_osm import xy

GATE = xy({'lat': 31.14375, 'lon': 121.65755})


def main(src, dst):
    els = json.load(open(src))['elements']; pos, adj = {}, collections.defaultdict(dict)
    for e in els:
        t = e.get('tags', {}); hw = t.get('highway')
        if e['type'] != 'way' or hw not in ('pedestrian', 'footway', 'path', 'steps') or t.get('area') == 'yes': continue
        g = [xy(p) for p in e['geometry']]
        if not all(-450 < x < 620 and -420 < y < 440 for x, y in g): continue
        w = 10 if hw == 'pedestrian' else 40
        for i, (n, p) in enumerate(zip(e['nodes'], g)):
            pos[n] = p
            if i: a = e['nodes'][i - 1]; adj[a][n] = adj[n][a] = min(w, adj[a].get(n, 99))
    d2 = lambda n: (pos[n][0] - GATE[0]) ** 2 + (pos[n][1] - GATE[1]) ** 2
    seen, comps = set(), []
    for s in pos:
        if s in seen: continue
        c, st = [], [s]; seen.add(s)
        while st:
            u = st.pop(); c.append(u)
            for v in adj[u]:
                if v not in seen: seen.add(v); st.append(v)
        comps.append(c)
    main_c = min(comps, key=lambda c: min(map(d2, c)))
    for c in sorted(comps, key=len, reverse=True)[:12]:
        print(len(c), '主网' if c is main_c else '丢弃', [round(v) for v in pos[c[0]]])
    ix = {n: i for i, n in enumerate(main_c)}
    json.dump({'n': [round(v * 10) for n in main_c for v in pos[n]],
               'e': [[ix[a], ix[b], w] for a in main_c for b, w in adj[a].items() if ix[a] < ix[b]]}, open(dst, 'w'), separators=(',', ':'))


if __name__ == '__main__': main(*sys.argv[1:3])

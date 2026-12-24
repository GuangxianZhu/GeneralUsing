#!/usr/bin/env python3
"""把 Overpass 导出的 osm.json 压成网页用的 src/park.json。
坐标：以城堡为原点的平面米制，x 向东、y 向北，存成 0.1 m 的整数。
用法：python3 tools/extract_osm.py osm.json src/park.json"""
import json, math, sys

LAT0, LON0 = 31.14574, 121.65533
KX = 111320 * math.cos(math.radians(LAT0)); KY = 110870
X0, X1, Y0, Y1 = -480, 960, -560, 470          # 截取范围（米）


def xy(p): return ((p['lon'] - LON0) * KX, (p['lat'] - LAT0) * KY)
def q(pts): return [round(v * 10) for p in pts for v in p]


def simplify(pts, eps):
    if len(pts) < 3: return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy)
    best, k = 0, 0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        d = abs(dx * (py - ay) - dy * (px - ax)) / L if L > 1e-6 else math.hypot(px - ax, py - ay)
        if d > best: best, k = d, i
    if best <= eps: return [pts[0], pts[-1]]
    return simplify(pts[:k + 1], eps)[:-1] + simplify(pts[k:], eps)


def join(ways):
    """把关系里的零散线段接成闭合环"""
    ways = [w[:] for w in ways]; rings = []
    near = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1]) < .05
    while ways:
        r = ways.pop()
        go = True
        while go and not near(r[0], r[-1]):
            go = False
            for i, w in enumerate(ways):
                if near(w[0], r[-1]): r += w[1:]
                elif near(w[-1], r[-1]): r += w[::-1][1:]
                else: continue
                ways.pop(i); go = True; break
        rings.append(r)
    return rings


def area(p): return sum(p[i][0] * p[i - 1][1] - p[i - 1][0] * p[i][1] for i in range(len(p))) / 2


def inside(p):
    cx = sum(a for a, _ in p) / len(p); cy = sum(b for _, b in p) / len(p)
    return X0 < cx < X1 and Y0 < cy < Y1


def kind(t):
    if t.get('building') and t.get('building') != 'no': return 'building'
    if t.get('natural') == 'water': return 'water'
    if t.get('natural') == 'sand': return 'sand'
    if t.get('natural') == 'bare_rock': return 'rock'
    if t.get('landuse') == 'forest' or t.get('natural') == 'wood': return 'forest'
    if t.get('leisure') == 'garden' or t.get('barrier') == 'hedge': return 'garden'
    if t.get('landuse') == 'grass' or t.get('leisure') == 'park': return 'grass'
    if t.get('amenity') == 'parking': return 'parking'
    if t.get('man_made') == 'pier': return 'pier'


def main(src, dst):
    out = {k: [] for k in ('building', 'water', 'sand', 'rock', 'forest', 'garden', 'grass', 'parking', 'pier', 'plaza', 'path', 'coaster', 'fence', 'rail')}
    for e in json.load(open(src))['elements']:
        t = e.get('tags', {})
        if e['type'] == 'node' or not t: continue
        if e['type'] == 'relation':
            k = kind(t)
            if not k: continue
            get = lambda role: join([[xy(p) for p in m['geometry']] for m in e['members'] if m.get('geometry') and m['type'] == 'way' and (m['role'] or 'outer') == role])
            inner = [q(simplify(r, .4)) for r in get('inner') if len(r) > 3]
            for r in get('outer'):
                if len(r) > 3 and inside(r):
                    out[k].append({'i': e['id'], 'p': q(simplify(r, .4)), 'h': inner, **({'n': t['name']} if 'name' in t else {})})
            continue
        g = [xy(p) for p in e['geometry']]
        if not inside(g): continue
        closed = len(g) > 3 and g[0] == g[-1]; k = kind(t); hw = t.get('highway')
        nm = {'n': t['name']} if 'name' in t else {}
        if t.get('level', '0').startswith('-') or t.get('tunnel') == 'yes' and t.get('railway') is None and hw is None: continue
        if k and closed:
            if abs(area(g)) < 6: continue
            o = {'i': e['id'], 'p': q(simplify(g, .25 if k == 'building' else .5)), **nm}
            if t.get('building') == 'roof': o['r'] = 1
            for a in ('height', 'building:levels'):
                try: o['t'] = float(t[a]) * (1 if a == 'height' else 4); break
                except (KeyError, ValueError): pass
            out[k].append(o)
        elif t.get('attraction') == 'roller_coaster' or t.get('roller_coaster') == 'track': out['coaster'].append({'i': e['id'], 'p': q(simplify(g, .2)), **nm})
        elif hw and closed and (t.get('area') == 'yes'): out['plaza'].append({'i': e['id'], 'p': q(simplify(g, .4)), **nm})
        elif hw in ('footway', 'pedestrian', 'path', 'steps', 'service', 'tertiary', 'trunk', 'corridor'):
            out['path'].append({'i': e['id'], 'k': hw, 'p': q(simplify(g, .3)), **nm, **({'a': t['access']} if 'access' in t else {}), **({'b': 1} if 'bridge' in t else {})})
        elif t.get('barrier') in ('fence', 'wall'): out['fence'].append({'p': q(simplify(g, .5))})
        elif t.get('railway') in ('light_rail', 'monorail', 'narrow_gauge'): out['rail'].append({'p': q(simplify(g, .4))})
    for k in out:
        if k in ('water', 'forest', 'garden', 'grass'): out[k].sort(key=lambda o: -abs(area(list(zip(o['p'][::2], o['p'][1::2])))))
    json.dump(out, open(dst, 'w'), ensure_ascii=False, separators=(',', ':'))
    print({k: len(v) for k, v in out.items()})


if __name__ == '__main__': main(*sys.argv[1:3])

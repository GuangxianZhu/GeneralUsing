"""山庄外部环境数据（单位：米）。坐标系和 villa_plan.py 一致：x 向东，y 向北，别墅一层地面 z = 0.02。

地形高度、湖岸、道路、步道、配套设施位置、树木散布都在这里算，Blender、总平面图和网页共用。
只依赖 numpy。
"""
import math

import numpy as np

import villa_plan as vp

LAKE_Z = -11.0                      # 湖面标高
LAKE = (40.0, -215.0, 190.0, 115.0)  # 湖心 x, y，长短半轴
PAD_Z = -0.10                       # 别墅用地外侧地面
SX0, SY0, SX1, SY1 = vp.SITE

# 配套设施：编号 -> (名称, 场地中心 x, y, 场地宽, 场地深, 场地标高, 说明)
FACILITIES = {
    "F01": ("山庄大门", 232.0, 81.5, 26.0, 20.0, 7.9, "门卫室、道闸和景墙，访客从这里进山庄"),
    "F02": ("湖畔会所", 146.0, -109.0, 46.0, 30.0, -8.8, "餐厅、茶吧和酒廊，挑台伸到湖面上"),
    "F03": ("会所停车场", 193.0, -94.0, 30.0, 34.0, -8.8, "16 个车位，8 个带充电桩"),
    "F04": ("湖心亭和码头", 15.0, -122.0, 0.0, 0.0, LAKE_Z, "栈道通到湖心亭，旁边停两条手划船"),
    "F05": ("温泉汤屋", -90.0, -114.0, 36.0, 30.0, -8.8, "两栋坡顶汤屋围着一个露天石砌汤池"),
    "F06": ("茶田和茶亭", -62.0, -28.0, 0.0, 0.0, 0.0, "顺坡种的茶垄，坡顶有一座茶亭"),
    "F07": ("网球场", 96.0, -12.0, 42.0, 42.0, -3.6, "两片标准硬地球场，带围网和灯杆"),
    "F08": ("观景台", 56.0, 152.0, 16.0, 14.0, 22.0, "北山坡上的挑台，能看到整个湖"),
    "F09": ("果蔬园和温室", -164.0, 14.0, 34.0, 28.0, 2.0, "一座玻璃温室和八个种植箱"),
    "F10": ("湖边篝火营地", -40.0, -90.0, 20.0, 18.0, -9.4, "火盆、环形坐凳和一片草坪"),
}
TEA_FIELD = (-98.0, -62.0, -28.0, 0.0)      # x0, y0, x1, y1
TEA_ROW = 1.7                               # 茶垄间距

# 邻居别墅：(中心 x, y, 场地标高, 朝向角度：正面转到的方向，0 = 朝南)
NEIGHBORS = [(-42.0, 82.0, 4.0, 0), (84.0, 84.0, 4.0, 0), (-190.0, 104.0, 8.0, 12), (232.0, 16.0, -2.0, -25)]

# 道路和步道：名称 -> (控制点 [(x, y, z 或 None)], 路宽, 材质)。z 为 None 时按地形自动取
ROADS = {
    "main": ([(-440, 150, 24.0), (-330, 112, 15.0), (-228, 80, 7.5), (-150, 62, 3.0), (-95, 50, 0.4), (-55, 45.9, PAD_Z + .06), (90, 45.9, PAD_Z + .06),
              (128, 40, -0.6), (165, 15, -2.6), (190, -25, -5.4), (197, -58, -7.6), (193, -80, -8.72)], 7.0, "asphalt"),
    "gate": ([(106, 45.5, -0.12), (150, 62, 2.6), (200, 77, 6.4), (232, 81.5, 7.98), (275, 88, 9.5), (350, 100, 14.0), (440, 92, 21.0)],
             7.0, "asphalt"),
    "onsen": ([(-95, 50, 0.40), (-118, 22, -0.6), (-124, -25, -4.0), (-114, -70, -7.4), (-100, -100, -8.74)], 4.5, "asphalt"),
    "garden": ([(-119, 20, -0.62), (-134, 16, 1.2), (-148, 14, 2.05)], 3.5, "gravel"),
    "nb1": ([(-42, 46, PAD_Z + .05), (-42, 58, 1.8), (-42, 72, 4.04)], 4.0, "asphalt"),
    "nb2": ([(84, 46, PAD_Z + .05), (84, 60, 1.8), (84, 74, 4.04)], 4.0, "asphalt"),
    "nb3": ([(-186, 69.4, 4.55), (-189, 82, 6.6), (-190, 95, 8.04)], 4.0, "asphalt"),
    "nb4": ([(179, -7, -4.35), (198, 6, -3.0), (221, 14, -1.96)], 4.0, "asphalt"),
}
TRAILS = {
    "down": ([(-8, 44, PAD_Z + .12), (-8, 0, PAD_Z + .12), (-6, -14, None), (10, -32, None), (-4, -52, None), (12, -72, None), (15, -87, None)],
             2.0, "path"),
    "hill": ([(20, 48, PAD_Z + .06), (0, 72, None), (-8, 90, None), (22, 98, None), (64, 112, None), (84, 122, None), (82, 142, None), (62.6, 150.4, 22.05)],
             1.8, "path"),
    "tennis": ([(142, 31.5, -1.3), (128, 14, -2.6), (117, 2, -3.56)], 2.4, "path"),
    "tea": ([(-119, 0, -2.2), (-108, 4, None), (-70, 9, None), (-40, 7, None), (-20, 2, None), (-8, 2, PAD_Z + .12)], 1.8, "path"),
}


# ----------------------------------------------------------------------------
# 噪声
# ----------------------------------------------------------------------------
def _hash(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 982451653) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / float(0xFFFFFF)


def noise(x, y, scale, seed=0):
    x, y = np.asarray(x, float) / scale, np.asarray(y, float) / scale
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx ** 3 * (fx * (fx * 6 - 15) + 10), fy ** 3 * (fy * (fy * 6 - 15) + 10)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed)
    c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def fbm(x, y, scale, octaves=5, seed=0, ridge=False):
    total, amp, norm = 0.0, 1.0, 0.0
    ca, sa = math.cos(.6), math.sin(.6)
    for i in range(octaves):
        n = noise(x, y, scale, seed + i * 17)
        if ridge:
            n = (1 - np.abs(2 * n - 1)) ** 1.6
        total = total + n * amp
        norm += amp
        amp *= 0.48
        scale /= 2.05
        x, y = x * ca - y * sa, x * sa + y * ca
    return total / norm


def ss(a, b, v):
    t = np.clip((np.asarray(v, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------
# 湖岸和天然地形
# ----------------------------------------------------------------------------
def shore_radius(theta):
    cx, cy, rx, ry = LAKE
    r = 1 / np.sqrt((np.cos(theta) / rx) ** 2 + (np.sin(theta) / ry) ** 2)
    return r * (1 + .055 * np.sin(2 * theta + 3.6) + .05 * np.sin(3 * theta + 1.9) + .028 * np.sin(5 * theta) + .012 * np.sin(11 * theta))


def shore_dist(x, y):
    """离岸距离：湖里为负，岸上为正（沿湖心射线量）。"""
    dx, dy = np.asarray(x, float) - LAKE[0], np.asarray(y, float) - LAKE[1]
    return np.hypot(dx, dy) - shore_radius(np.arctan2(dy, dx))


def natural(x, y):
    d = shore_dist(x, y)
    z = LAKE_Z + 0.35 + 10.6 * ss(-4, 105, d) - 4.5 * ss(3, -22, d)
    z = z + (fbm(x, y, 45, 4, 5) - .5) * 2.6 * ss(4, 40, d)
    south = ss(-260, -420, y)                                 # 南岸退远放缓，湖对面的山坡能照到太阳
    m = np.maximum(d - 145 - 60 * south, 0)
    ridge = fbm(x, y, 620, 6, 40, ridge=True)
    broad = fbm(x, y, 1100, 3, 90)
    z = z + 520 * (1 - .42 * south) * (1 - np.exp(-m / 900)) * (.18 + .75 * ridge ** 1.25 + .45 * broad) * ss(0, 160, m) ** .55
    return z


# ----------------------------------------------------------------------------
# 道路中线
# ----------------------------------------------------------------------------
def _spline(pts, step=1.5):
    """Catmull-Rom（向心参数）加密，返回 N×3；z 为 nan 表示要按地形取。"""
    P = np.array([(p[0], p[1], np.nan if p[2] is None else p[2]) for p in pts], float)
    ext = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = (ext[j][:2] for j in (i - 1, i, i + 1, i + 2))
        t1 = np.linalg.norm(p1 - p0) ** .5
        t2 = t1 + np.linalg.norm(p2 - p1) ** .5
        t3 = t2 + np.linalg.norm(p3 - p2) ** .5
        n = max(2, int(np.linalg.norm(p2 - p1) / step))
        for k in range(n):
            t = t1 + (t2 - t1) * k / n
            a1 = p0 * (t1 - t) / t1 + p1 * t / t1
            a2 = p1 * (t2 - t) / (t2 - t1) + p2 * (t - t1) / (t2 - t1)
            a3 = p2 * (t3 - t) / (t3 - t2) + p3 * (t - t2) / (t3 - t2)
            b1 = a1 * (t2 - t) / t2 + a2 * t / t2
            b2 = a2 * (t3 - t) / (t3 - t1) + a3 * (t - t1) / (t3 - t1)
            c = b1 * (t2 - t) / (t2 - t1) + b2 * (t - t1) / (t2 - t1)
            out.append((c[0], c[1], i - 1 + k / n))
    out.append((P[-1][0], P[-1][1], len(P) - 1.0))
    out = np.array(out)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(out[:, :2], axis=0).T))]
    return out[:, :2], out[:, 2], s, P[:, 2]


def _smooth(v, n):
    k = np.hanning(n + 2)[1:-1]
    k /= k.sum()
    pad = n // 2
    return np.convolve(np.r_[np.full(pad, v[0]), v, np.full(pad, v[-1])], k, "valid")[:len(v)]


def _path(pts):
    xy, u, s, zc = _spline(pts)
    known = [i for i, z in enumerate(zc) if not math.isnan(z)]
    sk = np.interp(range(len(zc)), u, s)
    if len(known) == len(zc):
        z = _smooth(np.interp(s, sk, zc), 13)
    else:
        z = _smooth(natural(xy[:, 0], xy[:, 1]), 25)
        z = np.maximum(z, LAKE_Z + 1.3)
        for i in known:                                   # 有给定标高的点附近收过去
            w = 1 - ss(0, 34, np.abs(s - sk[i]))
            z = z * (1 - w) + zc[i] * w
        # 连续两个给定标高之间直接连线
        for i, j in zip(known, known[1:]):
            if j == i + 1:
                m = (s >= sk[i]) & (s <= sk[j])
                z[m] = np.interp(s[m], [sk[i], sk[j]], [zc[i], zc[j]])
    return np.c_[xy, z]


def _loop(a0, a1):
    """环湖步道的一段，角度从 a0 到 a1（度）。"""
    th = np.radians(np.linspace(a0, a1, int(abs(a1 - a0) * 1.9)))
    r = shore_radius(th) + 8.0
    x, y = LAKE[0] + r * np.cos(th), LAKE[1] + r * np.sin(th)
    return np.c_[x, y, np.full(len(x), LAKE_Z + 1.45)]


def paths():
    """全部道路和步道：[(名称, N×3 中线, 路宽, 材质)]"""
    out = [(k, _path(v[0]), v[1], v[2]) for k, v in TRAILS.items()]
    c2, o5 = FACILITIES["F02"], FACILITIES["F05"]
    ang = lambda x, y: math.degrees(math.atan2(y - LAKE[1], x - LAKE[0]))
    a_club_w, a_club_e = ang(c2[1] - 24, c2[2] - 4), ang(FACILITIES["F03"][1] + 6, FACILITIES["F03"][2] - 20)
    a_ons_e, a_ons_w = ang(o5[1] + 27, o5[2] + 8), ang(o5[1] - 26, o5[2] - 16)
    out.append(("loop_n", _loop(a_club_w, a_ons_e), 2.2, "path"))
    out.append(("loop_s", _loop(a_ons_w, a_club_e + 360), 2.2, "path"))
    out += [(k, _path(v[0]), v[1], v[2]) for k, v in ROADS.items()]
    return out


# ----------------------------------------------------------------------------
# 地形网格
# ----------------------------------------------------------------------------
def _rect_dist(x, y, cx, cy, w, d, ang=0.0):
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    dx, dy = x - cx, y - cy
    u, v = dx * c + dy * s, -dx * s + dy * c
    return np.hypot(np.maximum(np.abs(u) - w / 2, 0), np.maximum(np.abs(v) - d / 2, 0))


def path_dist(x, y, line, reach):
    """点到折线的距离和对应标高，只算 reach 以内的，其余返回 inf。"""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d, z = np.full(x.shape, np.inf), np.zeros(x.shape)
    lo, hi = line[:, :2].min(0) - reach, line[:, :2].max(0) + reach
    idx = np.flatnonzero((x.ravel() > lo[0]) & (x.ravel() < hi[0]) & (y.ravel() > lo[1]) & (y.ravel() < hi[1]))
    px, py = x.ravel()[idx], y.ravel()[idx]
    bd, bz = np.full(len(idx), np.inf), np.zeros(len(idx))
    for a, b in zip(line[:-1], line[1:]):
        m = np.flatnonzero((np.abs(px - (a[0] + b[0]) / 2) < reach + 6) & (np.abs(py - (a[1] + b[1]) / 2) < reach + 6))
        if not len(m):
            continue
        v = b[:2] - a[:2]
        t = np.clip(((px[m] - a[0]) * v[0] + (py[m] - a[1]) * v[1]) / (v @ v), 0, 1)
        q = np.hypot(px[m] - a[0] - t * v[0], py[m] - a[1] - t * v[1])
        better = q < bd[m]
        k = m[better]
        bd[k] = q[better]
        bz[k] = a[2] + t[better] * (b[2] - a[2])
    d.ravel()[idx], z.ravel()[idx] = bd, bz
    return d, z


def pads():
    """平整场地：(中心 x, y, 宽, 深, 标高, 角度, 放坡宽度)"""
    out = [(f[1], f[2], f[3], f[4], f[5], 0, 13) for f in FACILITIES.values() if f[3]]
    out += [(x, y, 30, 24, z, a, 12) for x, y, z, a in NEIGHBORS]
    return out


def tea_height(x, y):
    """茶田基面：从南到北匀坡。"""
    x0, y0, x1, y1 = TEA_FIELD
    return -7.4 + 7.0 * (np.asarray(y, float) - y0) / (y1 - y0)


def height(x, y, P=None):
    """地面标高（含场地平整和路基）。"""
    x, y = np.asarray(x, float), np.asarray(y, float)
    P = paths() if P is None else P
    z = natural(x, y)
    x0, y0, x1, y1 = TEA_FIELD
    w = 1 - ss(0, 16, _rect_dist(x, y, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0))
    z = z * (1 - w) + tea_height(x, y) * w

    def apply_pads(z):
        for cx, cy, w_, d_, pz, a, fall in pads():
            w = 1 - ss(0, fall, _rect_dist(x, y, cx, cy, w_, d_, a))
            z = z * (1 - w) + pz * w
        return z

    z = apply_pads(z)
    for name, line, width, _ in P:
        fall = 9 if width > 3 else 4
        flat = width / 2 + 2.6
        d, pz = path_dist(x, y, line, flat + fall)
        w = np.where(np.isfinite(d), 1 - ss(flat, flat + fall, np.where(np.isfinite(d), d, 1e9)), 0)
        z = z * (1 - w) + (pz - .10) * w
    for cx, cy, w_, d_, pz, a, fall in pads():            # 场地内部以场地标高为准
        w = 1 - ss(-.1, 2.5, _rect_dist(x, y, cx, cy, w_, d_, a))
        z = z * (1 - w) + pz * w
    w = 1 - ss(0, 12, _rect_dist(x, y, (SX0 + SX1) / 2, (SY0 - 1.2 + 50) / 2, SX1 - SX0 + 10, 50 - SY0 + 1.2))
    return z * (1 - w) + PAD_Z * w


def _axis(lo, hi, step, far, fixed):
    """中间等距、外圈逐渐放大的网格线，并且正好落在 fixed 给的位置上。"""
    a = list(np.arange(lo, hi + .1, step))
    for f in fixed:
        i = int(np.argmin([abs(v - f) for v in a]))
        a[i] = f
    s, v = step, hi
    while v < far:
        s *= 1.075
        v += min(s, 60)
        a.append(v)
    s, v = step, lo
    left = []
    while v > -far:
        s *= 1.075
        v -= min(s, 60)
        left.append(v)
    return np.array(left[::-1] + a)


class Terrain:
    def __init__(self, step=2.5, far=2600.0):
        self.paths = paths()
        self.xs = _axis(-270, 300, step, far, (SX0, SX1))
        self.ys = _axis(-390, 210, step, far, (SY0, SY1))
        self.X, self.Y = np.meshgrid(self.xs, self.ys)
        self.Z = height(self.X, self.Y, self.paths)
        gy, gx = np.gradient(self.Z, self.ys, self.xs)
        self.slope = np.hypot(gx, gy)

    def at(self, x, y):
        """按网格双线性插值，和看到的地面一致。"""
        x, y = np.asarray(x, float), np.asarray(y, float)
        i = np.clip(np.searchsorted(self.xs, x) - 1, 0, len(self.xs) - 2)
        j = np.clip(np.searchsorted(self.ys, y) - 1, 0, len(self.ys) - 2)
        u = (x - self.xs[i]) / (self.xs[i + 1] - self.xs[i])
        v = (y - self.ys[j]) / (self.ys[j + 1] - self.ys[j])
        Z = self.Z
        return (Z[j, i] * (1 - u) + Z[j, i + 1] * u) * (1 - v) + (Z[j + 1, i] * (1 - u) + Z[j + 1, i + 1] * u) * v

    def colors(self):
        """每个顶点的地表颜色（线性 RGB）。"""
        X, Y = self.X, self.Y
        d = shore_dist(X, Y)
        n1, n2 = fbm(X, Y, 38, 4, 11), fbm(X, Y, 7, 3, 23)
        mix = lambda a, b, w: a * (1 - w[..., None]) + np.array(b) * w[..., None]
        c = np.zeros(X.shape + (3,)) + np.array((.066, .098, .026))                     # 草坡
        c = mix(c, (.115, .125, .040), ss(.45, .75, n1))
        f = forest(X, Y)
        c = mix(c, (.045, .043, .020), ss(.25, .7, f) * .85)                            # 林下落叶土
        far = ss(900, 1500, np.hypot(X - 40, Y + 60))
        c = mix(c, (.020, .036, .014), far * (.75 + .25 * n1))                          # 远处林冠
        c = mix(c, (.17, .16, .14), ss(.85, 1.25, self.slope + (n2 - .5) * .5))          # 陡坡露岩
        c = mix(c, (.21, .19, .15), (1 - ss(1.5, 4.5, np.abs(d + 1.0) + (n2 - .5) * 3)))  # 湖岸砾石
        c = mix(c, (.030, .040, .028), ss(-3, -12, d))                                  # 湖底
        x0, y0, x1, y1 = TEA_FIELD
        t = 1 - ss(0, 3, _rect_dist(X, Y, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0))
        c = mix(c, (.105, .072, .040), t * .85)                                         # 茶田土
        return c * (.86 + .28 * n2[..., None])


# ----------------------------------------------------------------------------
# 植被
# ----------------------------------------------------------------------------
def forest(x, y):
    """林木密度 0..1。"""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = shore_dist(x, y)
    f = ss(.30, .52, fbm(x, y, 95, 3, 61)) * ss(6, 22, d)
    f = np.maximum(f, ss(120, 190, d))                                   # 山坡上成片密林
    # 别墅到湖面的视线走廊留成草坡，只有零星几棵
    half = 30 + np.clip(-3 - y, 0, 120) * .42
    view = (1 - ss(half, half + 16, np.abs(x - 14))) * (y < 0) * (y > -135)
    f = f * (1 - .97 * view)
    near = 1 - ss(0, 7, _rect_dist(x, y, 13.5, 20, 60, 74))              # 别墅墙外留一圈空地
    return f * (1 - near)


def _clear(x, y, P, extra):
    """离道路、场地够远的才能种。extra 是树冠让出的距离。"""
    ok = np.ones(x.shape, bool)
    for cx, cy, w, d, pz, a, fall in pads():
        ok &= _rect_dist(x, y, cx, cy, w, d, a) > extra + .8
    for name, line, width, _ in P:
        q, _z = path_dist(x, y, line, width / 2 + extra + 1)
        ok &= q > width / 2 + extra
    x0, y0, x1, y1 = TEA_FIELD
    ok &= _rect_dist(x, y, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0) > extra + 1
    ok &= _rect_dist(x, y, (SX0 + SX1) / 2, (SY0 + 50) / 2, SX1 - SX0 + 4, 53) > extra + 1
    f1 = FACILITIES["F01"]                                               # 大门两侧让出阳光
    ok &= np.hypot(x - f1[1] - 10, (y - f1[2] + 12) * 1.2) > 24
    f8 = FACILITIES["F08"]                                               # 观景台前面不挡视线
    ok &= ~((np.abs(x - f8[1] + 4) < 15 + (f8[2] - y) * .22) & (y < f8[2]) & (y > f8[2] - 58))
    return ok


def trees(T, reach=1500.0):
    """返回结构：dict(kind, x, y, z, s, r)。kind 0–2 阔叶，3–5 针叶，6 红枫，7 灌木。"""
    rng = np.random.default_rng(20261222)
    parts = []

    def scatter(step, r0, r1, scale, extra, kinds_fn, dens):
        n = int(2 * r1 / step)
        gx, gy = np.meshgrid(np.arange(n), np.arange(n))
        x = 40 - r1 + (gx.ravel() + rng.uniform(.06, .94, n * n)) * step
        y = -90 - r1 + (gy.ravel() + rng.uniform(.06, .94, n * n)) * step
        r = np.hypot(x - 40, y + 90)
        m = (r >= r0) & (r < r1)
        x, y = x[m], y[m]
        m = rng.random(len(x)) < dens(x, y)
        x, y = x[m], y[m]
        m = (shore_dist(x, y) > 5) & _clear(x, y, T.paths, extra)
        x, y = x[m], y[m]
        s = scale * rng.uniform(.72, 1.22, len(x))
        parts.append(np.c_[kinds_fn(x, y), x, y, T.at(x, y) - .12, s, rng.uniform(0, 2 * math.pi, len(x))])

    def mixed(x, y):
        con = .72 * ss(.38, .72, fbm(x, y, 130, 3, 77) + np.clip(T.at(x, y) - 10, 0, 120) / 420)
        return np.where(rng.random(len(x)) < con, rng.integers(3, 6, len(x)), rng.integers(0, 3, len(x)))

    scatter(6.4, 0, 430, 1.0, 2.6, mixed, lambda x, y: forest(x, y) * .93)
    scatter(9.6, 430, 900, 1.22, 4, mixed, lambda x, y: np.full(x.shape, .95))
    scatter(13.5, 900, reach, 1.55, 5, mixed, lambda x, y: np.full(x.shape, .95))
    scatter(3.4, 0, 300, 1.0, 1.0, lambda x, y: np.full(x.shape, 7), lambda x, y: .05 + .30 * forest(x, y))
    # 点名种的树：路边行道树、红枫、草坡上的孤植树
    fixed = []
    main = next(p for p in T.paths if p[0] == "main")[1]
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(main[:, :2], axis=0).T))]
    for s in np.arange(6, seg[-1] - 4, 11.0):
        i = min(int(np.searchsorted(seg, s)), len(main) - 2)
        t = main[i + 1, :2] - main[i, :2]
        t = t / np.hypot(*t)
        for side in (1, -1):
            p = main[i, :2] + side * 5.6 * np.array((-t[1], t[0]))
            fixed.append((int(s / 11) % 3, *p, .72, 2.0))
    fx, fy = FACILITIES["F05"][1:3]
    fixed += [(6, fx - 5, fy + 17.5, 1.0, 0), (6, fx + 20.5, fy - 4, .85, 0), (6, fx - 20.5, fy + 6, 1.1, 0), (6, fx + 16.5, fy + 17, .9, 0),
              (6, 34.0, -30, 1.0, 0), (6, -21.5, -7, 1.0, 0), (6, 126, -104, .95, 0), (0, 46, -44, 1.05, 0), (1, -22, -60, .9, 0),
              (2, 52, -66, 1.0, 0), (0, -52, -84, .8, 0), (1, 38, 57, .9, 0), (6, 246, 93, 1.0, 0), (6, 218, 70, .9, 0)]
    gx, gy = FACILITIES["F09"][1:3]                                      # 果园 3 × 3
    fixed += [(2, gx + 5.6 + i * 4.1, gy + 3.2 + j * 4.0, .40, 0) for i in range(3) for j in range(3)]
    if fixed:
        F = np.array([(k, x, y, s, e) for k, x, y, s, e in fixed], float)
        ok = _clear(F[:, 1], F[:, 2], T.paths, .1) | (F[:, 4] == 0)
        F = F[ok]
        parts.append(np.c_[F[:, 0], F[:, 1], F[:, 2], T.at(F[:, 1], F[:, 2]) - .1, F[:, 3], rng.uniform(0, 6.28, len(F))])
    A = np.vstack(parts)
    return A


def grass(T, n=52000):
    """草坡上的草丛：x, y, z, s, r。只撒在别墅到湖边一带和各场地附近。"""
    rng = np.random.default_rng(77)
    x, y = rng.uniform(-150, 230, n * 6), rng.uniform(-150, 60, n * 6)
    f = forest(x, y)
    m = rng.random(len(x)) < (.25 + .75 * ss(.40, .62, fbm(x, y, 14, 3, 5))) * (1 - .7 * f)
    m &= shore_dist(x, y) > 1.5
    m &= ~((np.abs(x - 146) < 17.5) & (y < -121) & (y > -142))              # 会所挑台下面
    x, y = x[m], y[m]
    m = _clear(x, y, paths_near(T), -.55)
    x, y = x[m][:n], y[m][:n]
    return np.c_[x, y, T.at(x, y) - .02, rng.uniform(.55, 1.35, len(x)), rng.uniform(0, 2 * math.pi, len(x))]


def paths_near(T):
    return [(n, l, w + 1.3, m) for n, l, w, m in T.paths]


# ----------------------------------------------------------------------------
# 网页看房路网：沿步道和道路每隔一段取一个路点，再接上每处设施的站点
# ----------------------------------------------------------------------------
# 设施站点：编号 -> (站立点 x, y, 看向 (x, y, z))
STANDS = {
    "F01": (247.0, 84.4, (229.0, 79.5, 10.4)), "F02": (146.0, -133.0, (141.0, -113.0, -5.8)), "F03": (193.0, -90.0, (200.0, -104.0, -8.0)),
    "F04": (15.0, -135.6, (12.0, 6.0, 4.0)), "F05": (-86.0, -114.4, (-93.0, -121.5, -8.8)), "F06": (-57.0, 3.0, (-72.0, -20.0, -2.6)),
    "F07": (96.0, -7.0, (87.0, -16.0, -3.2)), "F08": (56.0, 141.6, (40.0, -90.0, -8.0)), "F09": (-150.0, 11.5, (-168.0, 18.0, 3.2)),
    "F10": (-34.5, -85.0, (-41.0, -93.0, -9.2)),
}
# 站点怎么接到路网上：每条是一串点，第一个数接最近的路点
LINKS = [
    [(5.5, 43.7)], [(247.0, 84.4), "F01"], [(126.0, -121.0), (133.0, -121.2), (133.0, -125.6), "F02"],
    [(193.0, -84.0), "F03", (180.0, -87.2), (170.2, -87.2), (170.6, -110.0), (164.0, -121.4), (158.0, -121.2), (158.0, -126.0), "F02"],
    [(15.0, -92.6), "F04"], [(-69.8, -111.6), (-74.6, -112.3), "F05"], [(-109.4, -121.0), (-109.0, -112.2), (-104.0, -112.3), "F05"],
    [(-101.0, -101.5), (-107.7, -104.5), (-107.6, -112.1), (-104.0, -112.3)], ["F06"], [(116.8, -2.0), (113.0, -2.0), (96.0, -2.6), "F07"],
    [(56.0, 148.6), "F08"], ["F09"], ["F10"],
]
TOUR_ORDER = ["F06", "F09", "F05", "F10", "F04", "F02", "F07", "F01", "F08"]


def nav(T):
    """返回 (nodes, edges)。node = (id, x, y, z, 名称, 看向)。"""
    nodes, edges, line_ids = [], [], []
    for name, line, width, _ in T.paths:
        if name.startswith("nb"):
            continue
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(line[:, :2], axis=0).T))]
        keep = np.unique(np.searchsorted(s, np.linspace(0, s[-1] - 1e-6, max(2, int(s[-1] / 7) + 1))))
        keep = [i for i in keep if abs(line[i, 0] - 20) < 262]
        ids = []
        for k, i in enumerate(keep):
            ids.append(len(nodes))
            nodes.append([f"e_{name}{k}", *line[i], None, None])
        edges += [(nodes[a][0], nodes[b][0]) for a, b in zip(ids, ids[1:])]
        line_ids.append(ids)
    P = np.array([n[1:4] for n in nodes])

    def nearest(x, y, skip=()):
        d = np.hypot(P[:, 0] - x, P[:, 1] - y)
        d[list(skip)] = 1e9
        return int(np.argmin(d)), float(d.min())

    for ids in line_ids:                                               # 每条路的两头接到最近的别的路上
        for e in (ids[0], ids[-1]):
            j, d = nearest(P[e, 0], P[e, 1], ids)
            if d < 13:
                edges.append((nodes[e][0], nodes[j][0]))
    base = [n[0] for n in nodes]
    made = {}

    def node(p):
        if isinstance(p, str):
            x, y, look = STANDS[p]
            if p not in made:
                nodes.append([p, x, y, 0.0, FACILITIES[p][0], look]); made[p] = p
            return p, x, y
        if p not in made:
            made[p] = f"l{len(made)}"
            nodes.append([made[p], *p, 0.0, None, None])
        return made[p], *p

    for chain in LINKS:
        q = [node(p) for p in chain]
        j, d = nearest(q[0][1], q[0][2])
        if chain is not LINKS[7] or d < 13:
            edges.append((base[j], q[0][0]))
        edges += [(a[0], b[0]) for a, b in zip(q, q[1:])]
    edges.append(("st", made[(5.5, 43.7)]))
    ground = {"F02": -8.76, "F04": LAKE_Z + .78, "F05": -8.64, "F08": 22.10}
    low = {(133.0, -125.6): -8.76, (158.0, -126.0): -8.76, (15.0, -92.6): LAKE_Z + .75, (-74.6, -112.3): -8.64, (-104.0, -112.3): -8.64}
    ground.update({made[k]: v for k, v in low.items()})
    for n in nodes[len(base):]:
        n[3] = ground.get(n[0], float(T.at(n[1], n[2])) + .06)
    return nodes, edges


def walls():
    """看不见的挡板：栈道两边和湖心亭四周，免得走进水里。(x0, y0, x1, y1, z0, z1)"""
    x, z = FACILITIES["F04"][1], LAKE_Z + .75
    a = [(x - 1.2, -134.0, x - 1.1, -92.4), (x + 1.1, -110.0, x + 1.2, -92.4), (x + 1.1, -134.0, x + 1.2, -118.0),
         (x + 4.1, -118.0, x + 4.2, -110.0), (x + 1.1, -118.1, x + 4.2, -118.0), (x + 1.1, -110.0, x + 4.2, -109.9),
         (x - 3.5, -141.0, x - 3.4, -134.0), (x + 3.4, -141.0, x + 3.5, -134.0), (x - 3.5, -141.0, x + 3.5, -140.9),
         (x - 3.5, -134.1, x - 1.1, -134.0), (x + 1.1, -134.1, x + 3.5, -134.0)]
    return [(*r, z - .6, z + 1.8) for r in a]


def check():
    """数据自检，返回错误列表。"""
    errs = []
    for k, f in FACILITIES.items():
        if f[3] and k not in ("F02", "F05"):
            for sx in (-.5, .5):
                for sy in (-.5, .5):
                    if shore_dist(f[1] + sx * f[3], f[2] + sy * f[4]) < 1:
                        errs.append(f"{k} {f[0]} 的场地伸进了湖里")
                        break
    P = paths()
    limit = {"asphalt": .19, "gravel": .16, "path": .36}
    for name, line, width, mat in P:
        ds = np.hypot(*np.diff(line[:, :2], axis=0).T)
        g = np.abs(np.diff(line[:, 2])) / np.maximum(ds, 1e-6)
        if np.percentile(g, 98) > limit[mat]:
            errs.append(f"道路 {name} 坡度 {np.percentile(g, 98):.0%} 太陡")
        if (shore_dist(line[:, 0], line[:, 1]) < 1).any():
            errs.append(f"道路 {name} 伸进了湖里")
    return errs


if __name__ == "__main__":
    print("\n".join(check()) or "自检通过")
    T = Terrain()
    A = trees(T)
    print("地形网格", T.X.shape, "树木", len(A), "其中灌木", int((A[:, 0] == 7).sum()), "430 m 内", int((np.hypot(A[:, 1] - 40, A[:, 2] + 90) < 430).sum()))
    for k, f in FACILITIES.items():
        print(k, f[0], "离岸", round(float(shore_dist(f[1], f[2])), 1), "天然标高", round(float(natural(f[1], f[2])), 1), "场地", f[5])

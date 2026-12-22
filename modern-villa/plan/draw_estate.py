"""画山庄总平面图。用法：python draw_estate.py [输出.png]"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LightSource
from matplotlib.patches import Polygon, Rectangle
from matplotlib.transforms import Affine2D

import draw_plan  # noqa: F401  复用中文字体设置
import estate_plan as ep
import villa_plan as vp

VIEW = (-262, 300, -385, 205)


def main(out):
    T = ep.Terrain()
    xs, ys = np.linspace(VIEW[0], VIEW[1], 1124), np.linspace(VIEW[2], VIEW[3], 1180)
    X, Y = np.meshgrid(xs, ys)
    Z = T.at(X, Y)
    shade = LightSource(225, 48).hillshade(Z, vert_exag=1.6, dx=.5, dy=.5)
    f = ep.forest(X, Y)[..., None]
    rgb = np.array((.83, .86, .70)) * (1 - f) + np.array((.63, .74, .55)) * f
    rgb = np.clip(rgb * (.62 + .55 * shade[..., None]), 0, 1)
    fig, ax = plt.subplots(figsize=(14, 14.7), dpi=110)
    ax.imshow(rgb, extent=VIEW, origin="lower", interpolation="bilinear")
    levels = np.arange(-10, 200, 5)
    cs = ax.contour(X, Y, np.where(ep.shore_dist(X, Y) > 2, Z, np.nan), levels, colors="#6b6a4d", linewidths=.45, alpha=.55)
    ax.clabel(cs, levels[::4], fontsize=7, fmt="%d m")
    ax.contourf(X, Y, ep.shore_dist(X, Y), [-999, 0], colors=["#9cc7d8"])
    ax.contour(X, Y, ep.shore_dist(X, Y), [0], colors="#4d8599", linewidths=1.2)
    A = ep.trees(T, 600)
    m = A[:, 0] < 7
    col = np.where(A[m, 0] < 3, "#5d8a4a", np.where(A[m, 0] < 6, "#3f6b4c", "#c0562f"))
    ax.scatter(A[m, 1], A[m, 2], s=7 * A[m, 4], c=col, alpha=.55, lw=0)
    for name, line, w, mat in T.paths:
        c = {"asphalt": "#5b5b5e", "gravel": "#a59a86", "path": "#f4ecd9"}[mat]
        ax.plot(line[:, 0], line[:, 1], color=c, lw=w * 1.45 if w > 3 else 2.0, solid_capstyle="round", zorder=3)
    for cx, cy, w, d, z, a, _ in ep.pads():
        tr = Affine2D().rotate_deg_around(cx, cy, a) + ax.transData
        ax.add_patch(Rectangle((cx - w / 2, cy - d / 2), w, d, fc="#efe6d3", ec="#5a5346", lw=1, transform=tr, zorder=4))
    x0, y0, x1, y1 = ep.TEA_FIELD
    for y in np.arange(y0 + 1, y1, 3.4):
        ax.plot([x0, x1], [y, y], color="#4f7f3a", lw=1.6, zorder=3)
    ax.plot([15, 15], [-90, -134], color="#8a5a34", lw=3, zorder=4)
    ax.add_patch(Rectangle((11.5, -141), 7, 7, fc="#8a5a34", ec="k", lw=.6, zorder=4))
    s = vp.SITE
    ax.add_patch(Rectangle((s[0], s[1]), s[2] - s[0], s[3] - s[1], fc="#f6f0e2", ec="#b8452a", lw=2.2, zorder=5))
    ax.add_patch(Polygon(vp.OUTLINE, closed=True, fc="#c9b28d", ec="#333333", lw=1.2, zorder=6))
    p = vp.POOL
    ax.add_patch(Rectangle((p[0], p[1]), p[2] - p[0], p[3] - p[1], fc="#4fb0cc", zorder=6))
    box = dict(boxstyle="round,pad=.35", fc="#fffdf6", ec="#5a5346", lw=.8)
    off = {"F04": (52, -128), "F06": (-62, 17), "F01": (232, 104), "F03": (232, -116), "F08": (56, 172), "F09": (-172, 38), "F10": (-36, -72),
           "F05": (-116, -140), "F02": (146, -88), "F07": (96, -42)}
    for i, (k, f_) in enumerate(ep.FACILITIES.items(), 1):
        ax.text(*off[k], f"{i} {f_[0]}", ha="center", va="center", fontsize=12.5, bbox=box, zorder=9)
    ax.text(62, 27, "本别墅", ha="center", va="center", fontsize=14, color="#b8452a", bbox=box, zorder=9)
    ax.annotate("", (31, 24), (50, 27), arrowprops=dict(arrowstyle="-", color="#b8452a"), zorder=8)
    for x, y, z, a in ep.NEIGHBORS:
        ax.text(x, y, "邻居\n别墅", ha="center", va="center", fontsize=8.5, zorder=9)
    ax.text(40, -215, "湖", ha="center", va="center", fontsize=26, color="#2f6478", zorder=9)
    ax.text(-25, -322, "环湖步道", ha="center", fontsize=11, bbox=box, zorder=9)
    ax.plot([190, 290], [-372, -372], color="k", lw=3, zorder=9)
    ax.text(240, -367, "100 m", ha="center", fontsize=11, zorder=9)
    ax.annotate("北", (-243, 190), (-243, 160), ha="center", fontsize=15, arrowprops=dict(arrowstyle="-|>", lw=2), zorder=9)
    ax.set_xlim(VIEW[0], VIEW[1]); ax.set_ylim(VIEW[2], VIEW[3])
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title("山庄总平面图（湖畔度假型）", fontsize=19, pad=12)
    fig.savefig(out, bbox_inches="tight")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "estate_plan.png")

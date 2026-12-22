"""把 villa_plan.py 的数据画成平面图。用法：python draw_plan.py [输出.png]"""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle, Polygon

import villa_plan as vp

for name in ("WenQuanYi Zen Hei", "Noto Sans CJK SC", "Microsoft YaHei", "SimHei", "PingFang SC", "Yu Gothic"):
    if any(f.name == name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [name]
        break
plt.rcParams["axes.unicode_minus"] = False

COLORS = {
    "客厅": "#f3d9a4", "餐厅": "#f6e3b8", "厨房": "#f6e3b8", "卧": "#cfe0c3", "卫": "#c9dcec",
    "车库": "#d9d9d9", "楼梯": "#e8c7a0", "门厅": "#eee4d2", "玄关": "#eee4d2", "连廊": "#e8c7a0", "上空": "#ffffff", "影音": "#d8cbe6", "健身": "#d8cbe6",
}


# 房间里嵌了小房间时，把标签挪开
LABEL_AT = {("1F", "客卧"): (4.6, 3.8)}


def color(name):
    for k, c in COLORS.items():
        if k in name:
            return c
    return "#eeeae2"


def draw_floor(ax, level, title):
    ax.add_patch(Polygon(vp.OUTLINE, closed=True, fill=False, ec="#bbbbbb", lw=1, ls=":"))
    for r in vp.ROOMS[level]:
        name, x0, y0, x1, y1 = r
        void = name in vp.VOIDS
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=color(name), ec="#333333",
                               lw=1.6, ls="--" if void else "-", hatch="//" if void else None,
                               zorder=3 if name in vp.NESTED else 2))
        w, h = x1 - x0, y1 - y0
        small = min(w, h) < 2.6 or w * h < 12
        label = name if (void or small) else f"{name}\n{w * h:.0f} m²"
        cx, cy = LABEL_AT.get((level, name), ((x0 + x1) / 2, (y0 + y1) / 2))
        ax.text(cx, cy, label, ha="center", va="center",
                fontsize=6.5 if small else 8.5, rotation=90 if (w < 2.2 and h > w) else 0, zorder=5)
    st = vp.STAIR                                   # 楼梯：踏步线 + 上行箭头
    if level != "2F":
        for i in range(st["risers"]):
            y = st["y_bottom"] - i * st["going"]
            ax.plot([st["x0"], st["x1"]], [y, y], color="#8d6e63", lw=0.6, zorder=4)
        ax.add_patch(Rectangle((st["x0"], st["y_top"]), st["x1"] - st["x0"], st["y_bottom"] - st["y_top"],
                               fill=False, ec="#5d4037", lw=1.2, zorder=4))
        xm = (st["x0"] + st["x1"]) / 2
        ax.annotate("", xy=(xm, st["y_top"] + 0.2), xytext=(xm, st["y_bottom"] - 0.2),
                    arrowprops=dict(arrowstyle="-|>", color="#5d4037", lw=1), zorder=5)
        ax.text(xm, st["y_bottom"] + 0.25, "上", ha="center", va="bottom", fontsize=6.5, color="#5d4037", zorder=5)
    else:
        h = vp.STAIR_HOLE
        ax.add_patch(Rectangle((h[0], h[1]), h[2] - h[0], h[3] - h[1], fc="white", ec="#5d4037", lw=1.2,
                               hatch="--", zorder=4))
        ax.text((h[0] + h[2]) / 2, h[1] - 0.3, "下", ha="center", va="top", fontsize=6.5, color="#5d4037", zorder=5)
    for g in vp.GLAZING:
        if g[0] == level:
            ax.plot([g[1], g[3]], [g[2], g[4]], color="#1e88e5", lw=5, solid_capstyle="butt", zorder=6)
    for d in vp.DOORS:
        if d[0] == level:
            ax.plot(d[1], d[2], marker="v", color="#c62828", ms=10, zorder=7)
            ax.text(d[1], d[2] + 0.5, d[3], ha="center", va="bottom", fontsize=8, color="#c62828")
    ax.set_title(f"{title}  建筑面积 {vp.floor_area(level):.0f} m²", fontsize=12)
    ax.set_xlim(-1.5, 23.5)
    ax.set_ylim(-0.5, 20.5)
    ax.set_aspect("equal")
    ax.set_xticks(range(0, 23, 2))
    ax.set_yticks(range(0, 21, 2))
    ax.tick_params(labelsize=7)
    ax.grid(color="#eeeeee", lw=0.5, zorder=0)


def draw_site(ax):
    sx0, sy0, sx1, sy1 = vp.SITE
    ax.add_patch(Rectangle((sx0, sy0), sx1 - sx0, sy1 - sy0, fc="#cfe3b4", ec="#555555", lw=2.5))
    ax.add_patch(Rectangle((sx0 - 2, sy1), sx1 - sx0 + 4, 4, fc="#9e9e9e", ec="none"))
    ax.text((sx0 + sx1) / 2, sy1 + 2, "街道", ha="center", va="center", color="white", fontsize=10)
    for rect, fc, label in ((vp.TERRACE, "#c9a27a", "木平台"), (vp.POOL, "#6ec6e8", "泳池"),
                            (vp.RAMP, "#bdbdbd", "车库坡道\n向南下行 15%"), (vp.ENTRY_PATH, "#e0d6c3", "入户步道")):
        x0, y0, x1, y1 = rect
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=fc, ec="#666666", lw=1, zorder=2))
        ax.text((x0 + x1) / 2, (y0 + y1) / 2 if label != "木平台" else y0 + 0.7, label,
                ha="center", va="center", fontsize=8, rotation=90 if (y1 - y0) > 3 * (x1 - x0) else 0, zorder=4)
    ax.add_patch(Polygon(vp.OUTLINE, closed=True, fc="#f5f1ea", ec="#222222", lw=2.2, zorder=3))
    ax.text(11, 14, "别墅主体\n(地上两层 + 地下一层)", ha="center", va="center", fontsize=9, zorder=4)
    ax.text(3.5, 5.5, "西翼", ha="center", va="center", fontsize=9, zorder=4)
    ax.text(4, -1.5, "草坪 · 南向庭院", ha="center", va="center", fontsize=9)
    ax.annotate("北", xy=(24.5, 37), xytext=(24.5, 32), ha="center", fontsize=11,
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.5))
    ax.annotate("正午阳光", xy=(11.5, 10.3), xytext=(17, -2.2), ha="center", fontsize=9, color="#e65100",
                arrowprops=dict(arrowstyle="-|>", color="#e65100", lw=2), zorder=8)
    ax.set_title("总平面", fontsize=12)
    ax.set_xlim(sx0 - 2, sx1 + 2)
    ax.set_ylim(sy0 - 1, sy1 + 4.5)
    ax.set_aspect("equal")
    ax.tick_params(labelsize=7)


def main(out):
    errs = vp.check()
    if errs:
        sys.exit("\n".join(errs))
    fig = plt.figure(figsize=(22, 13), dpi=110)
    gs = fig.add_gridspec(2, 3, width_ratios=[1.25, 1.25, 0.9], hspace=0.16, wspace=0.1)
    draw_floor(fig.add_subplot(gs[0, 0]), "1F", "一层")
    draw_floor(fig.add_subplot(gs[0, 1]), "2F", "二层")
    draw_floor(fig.add_subplot(gs[1, 0]), "B1", "地下一层")
    draw_site(fig.add_subplot(gs[:, 2]))
    ax = fig.add_subplot(gs[1, 1])
    ax.axis("off")
    total = sum(vp.floor_area(l) for l in vp.ROOMS)
    ax.text(0.02, 0.95,
            f"暖现代别墅 平面方案 v3\n\n"
            f"总建筑面积  {total:.0f} m²\n"
            f"层高  地下 {vp.FLOOR_HEIGHT['B1']} m / 一层 {vp.FLOOR_HEIGHT['1F']} m / 二层 {vp.FLOOR_HEIGHT['2F']} m\n"
            f"客厅  8 × 8 m，通高 6.5 m\n\n"
            "图例\n"
            "  蓝色粗线  落地玻璃\n"
            "  红色三角  入户门 / 车库门\n"
            "  斜线虚框  客厅上空（二层挑空）\n"
            "  坐标单位  米，上北下南",
            va="top", fontsize=13, linespacing=1.6)
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    print("已输出", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "villa_plan.png")

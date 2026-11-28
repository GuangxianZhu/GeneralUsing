# 例子：两块板叠放，中心用简化螺栓穿过（杆 Φ6×20，头 Φ10×4）
from qsbl import *

L, W, T = 100.0, 60.0, 5.0        # 板
D_SHANK, L_SHANK = 6.0, 20.0      # 螺栓杆
D_HEAD, T_HEAD = 10.0, 4.0        # 螺栓头
D_HOLE = 6.4                      # 孔比杆大 0.4

low = box("PlateLow", L, W, T, at=(0, 0, 0))
up = box("PlateUp", L, W, T, at=(0, 0, T))          # 叠放：at 的 z = 下板顶面
top = 2 * T                                          # 上板顶面高度
for p in (low, up):
    hole(p, D_HOLE, at=(0, 0, top))                  # 从上板顶面往下打穿（两块都要打）

head = cylinder("BoltHead", D_HEAD, T_HEAD, at=(0, 0, top))            # 头压在上板顶面
shank = cylinder("BoltShank", D_SHANK, L_SHANK, at=(0, 0, top - L_SHANK))  # 杆从头底面往下
union(head, shank)                                   # 合成一个零件（名字是 BoltHead）
color(low, "aluminum"); color(up, "aluminum"); color(head, "steel")

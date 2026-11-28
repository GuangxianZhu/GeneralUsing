# 例子：M8 六角螺母（对边 13，厚 6.5，Φ8.5 通孔）
from qsbl import *

S, H, D = 13.0, 6.5, 8.5          # 尺寸写成变量，后面都用变量算

nut = hex_prism("Nut", S, H)                 # 底面中心在原点，往 +Z 长 H
hole(nut, D, at=(0, 0, H))                   # 孔口在顶面中心，不给 depth 就打穿
color(nut, "steel")
print(info(nut))                             # 调试：打印尺寸范围

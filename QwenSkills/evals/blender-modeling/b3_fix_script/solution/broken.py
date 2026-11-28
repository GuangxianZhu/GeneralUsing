# 带孔方块：40×40×20，中间 Φ10 通孔
from qsbl import *

block = box("Block", 40, 40, 20)
hole(block, 10, at=(0, 0, 20))

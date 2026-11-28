# 「悬空」是怎么判断的

- 判断在 `measure_all`（blender/runner.py:427）里做。
- 两个零件之间的间隙不超过 `FIT`（blender/runner.py:36，0.25 mm）就记为接触（blender/runner.py:491-493）；互相扎进去（pen > TOL）也记为接触（blender/runner.py:480-481）。
- 一个零件跟谁都不接触、而且没被豁免，就判为悬空（blender/runner.py:511），报告里写出离它最近的零件和间隙（blender/runner.py:512-513）。
- 豁免：场景属性 `qb_allow_float` 里列出的零件不报（blender/runner.py:430）。
- 它是 warning，进的是 `warns`（blender/runner.py:513），不是必须修的 `issues`。
- 另外，装配体分成几组互不接触的零件时也会给警告（blender/runner.py:514-517）。

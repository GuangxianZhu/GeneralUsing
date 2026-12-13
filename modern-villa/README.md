# modern-villa

暖现代风格别墅的 Blender 脚本化建模工程。

## 当前进度

- [x] 平面方案 v1（`plan/`）
- [ ] 建筑外壳和庭院
- [ ] 客厅
- [ ] 其余房间和车库

## 平面图

![平面图](plan/villa_plan.png)

`plan/villa_plan.py` 是全部尺寸的唯一来源，平面图和后续 Blender 脚本都读它。

重新出图：

```bash
pip install matplotlib
cd plan
python villa_plan.py          # 检查房间重叠并打印各层面积
python draw_plan.py           # 输出 villa_plan.png
```

## 参考的开源做法

- [homemaker-addon](https://github.com/brunopostle/homemaker-addon)
- [proceduralBuildingGenerator](https://github.com/wojtryb/proceduralBuildingGenerator)
- [bcga](https://github.com/vvoovv/bcga)

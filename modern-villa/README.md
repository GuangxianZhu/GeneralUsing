# modern-villa

暖现代风格别墅的 Blender 脚本化建模工程。

## 当前进度

- [x] 平面方案 v1（`plan/`）
- [x] 建筑外壳和庭院（`build_villa.py`）
- [x] 客厅、全屋隔墙、楼梯（`villa_interior.py`）
- [x] 全屋硬装：各房间地面、固定柜体、卫浴、车库、影音室
- [ ] 软装（见 `HANDOVER.md`）

## 一键生成

需要 Blender 5.x（在 5.3 上验证过）。

```bash
blender -b -P build_villa.py -- --render --samples 256 --res 1920x1080
```

没装 Blender 也可以用 Python 3.13 直接跑：

```bash
pip install bpy
python build_villa.py --render --samples 256 --res 1920x1080
```

- 输出在 `out/`：`villa.blend` 和 15 个机位的渲染图。
- 有独立显卡时自动用 GPU，加 `--device cpu` 强制用 CPU。
- 不加 `--render` 只生成 `villa.blend`。
- `--only 客厅` 只渲染名字里含"客厅"的机位。
- `--placeholders` 摆上软装占位体块。

## 预览（云端 CPU 低采样）

![庭院主视角](preview/01_courtyard.jpg)
![鸟瞰](preview/02_aerial.jpg)
![客厅向外](preview/03_living.jpg)
![街道入口](preview/04_street.jpg)
![客厅全景](preview/05_living_wide.jpg)
![餐厨](preview/06_kitchen_dining.jpg)
![书房](preview/07_study.jpg)
![客卧](preview/08_guest_bedroom.jpg)
![主卧](preview/09_master_bedroom.jpg)
![主卫](preview/10_master_bath.jpg)
![衣帽间](preview/11_closet.jpg)
![茶室](preview/12_tea_room.jpg)
![次卧B卫](preview/13_bath_b.jpg)
![车库](preview/14_garage.jpg)
![影音室](preview/15_cinema.jpg)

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

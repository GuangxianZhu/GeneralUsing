# modern-villa

暖现代风格别墅的 Blender 脚本化建模工程。

## 当前进度

- [x] 平面方案 v3（`plan/`）
- [x] 建筑外壳和庭院（`build_villa.py`）
- [x] 客厅、全屋隔墙、楼梯（`villa_interior.py`）
- [x] 全屋硬装：各房间地面、固定柜体、卫浴、车库、影音室
- [x] 硬装深化：浅白橡木地板、暖白吊顶和阴影缝、石材卫生间、间接灯带、通顶嵌入柜、茶室和主卫重做
- [x] 网页看房（`web/`）：自由行走、引导看房、俯视剖切、软装占位
- [x] 全屋软装 95 个定位（`villa_soft.py`）：家具、窗帘、灯、挂画摆件、车、健身器材、庭院植被
- [x] 客厅北墙改为浮雕艺术墙，不设电视
- [x] 湖畔山庄外部环境和 10 处配套设施（`villa_estate.py`）

## 湖畔山庄

![总平面图](plan/estate_plan.png)
![配套设施](preview/estate/contact_sheet.jpg)

| 编号 | 设施 | 编号 | 设施 |
|---|---|---|---|
| 1 | 山庄大门 | 6 | 茶田和茶亭 |
| 2 | 湖畔会所 | 7 | 网球场（2 片） |
| 3 | 会所停车场（16 车位，8 个带充电桩） | 8 | 观景台 |
| 4 | 湖心亭和码头 | 9 | 果蔬园和温室 |
| 5 | 温泉汤屋 | 10 | 湖边篝火营地 |

另有环湖步道和 4 栋邻居别墅。单张图在 `preview/estate/`。

- 位置、道路、步道、地形都在 `plan/estate_plan.py`，改完运行 `python plan/estate_plan.py` 自检，再到 `plan/` 里运行 `python draw_estate.py` 重画总平面图。
- `python build_villa.py --no-estate` 只生成别墅，不带山庄。

## 全屋软装（低采样检查图）

![客厅全景](preview/soft/05_living_wide.jpg)
![客厅向外](preview/soft/03_living.jpg)
![餐厨](preview/soft/06_kitchen_dining.jpg)
![主卧](preview/soft/09_master_bedroom.jpg)
![庭院](preview/soft/01_courtyard.jpg)

其余机位见 `preview/soft/`。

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

- 输出在 `out/`：`villa.blend` 和 38 个机位的渲染图。
- 有独立显卡时自动用 GPU，加 `--device cpu` 强制用 CPU。
- 不加 `--render` 只生成 `villa.blend`。
- `--only 客厅` 只渲染名字里含"客厅"的机位。
- `--placeholders` 摆上软装占位体块。

## 网页看房

直接双击打开 `web/dist/villa.html`，单个文件，不需要服务器和网络。

- 自由行走：点一下画面后用鼠标转视角，`W` `A` `S` `D` 走动，`Shift` 加速，走近门自动打开。
- 引导看房：沿真实路线步行，走门、走楼梯。每到一处，地上的圆环和名字标出从这里能去的地方，点一下就走过去；也可以按"下一站"按顺序看 15 站，或自动播放。拖动画面转头，随时可以从当前位置接着自己走。
- Xbox 手柄（浏览器标准手柄布局）：左摇杆走，右摇杆转视角，按住 LT / RT 加速；`Y` 切换自由行走和引导看房，`X` 俯视剖切；看房时 `A` / `RB` 下一站，`LB` 上一站，`B` 从当前位置自己走。接上后按一下任意键让浏览器识别。
- 俯视剖切：掀开屋顶、只看一层、只看地下。
- 天气：面板里选晴、多云、阴、雨、雷雨、雪、雾，或打开"自动变天"。键盘 `T`、手柄十字键上换下一种。地面会慢慢淋湿、积水、积雪，放晴后变干或化掉；屋里和檐下淋不到。雨声、风声、雷声可以单独关。网址后面加 `#weather-rain` 这类后缀可以直接从某种天气开始。
- 山庄配套：右侧面板里点设施名字，沿步道走过去；也可以自由走到湖边、会所、茶田等处。
- 右侧面板：楼层小地图（点击前往）、房间列表、太阳时间、软装占位开关。

路线数据在 `plan/villa_plan.py` 的 `NAV_NODES`、`NAV_EDGES` 和 `TOUR`。

改了模型以后重新生成网页（需要 Node 18 以上）：

```bash
python build_villa.py --export-web web/assets
cd web
npm install
npm run build
```

天气参数（云量、雾、风、雨量等）在 `web/src/weather.js` 开头的 `PRESET`。新加进场景的模型要调用 `weather.attach(模型)`，会挡雨的还要再调用一次 `weather.bakeHeight(...)`。

软装模型放到 `web/assets/soft.glb` 后再 `npm run build`，页面会自动加载并隐藏对应的占位框。

## 原硬装预览（云端 CPU 低采样）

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

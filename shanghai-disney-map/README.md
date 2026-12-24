# 上海迪士尼 3D 游玩地图

手机和电脑都能用的 3D 园区地图：排路线、找附近、看时刻表。单个网页，约 1 MB。

[▶ 在线打开](https://guangxianzhu.github.io/GeneralUsing/shanghai-disney-map/)

![全景](preview/overview.jpg)

![夜景](preview/night.jpg)

## 能做什么

| 页签 | 用法 |
|---|---|
| 路线 | 三条现成路线，点一下切换。每站可以改排队时间、调顺序、删除，后面的时间自动顺延。「自动排序」会按走路和排队时间重排，演出按场次卡点 |
| 找附近 | 洗手间、餐饮、医务室、寄存柜等，按步行距离排，点一个就画出路线 |
| 时刻表 | 主要演出的参考场次。没有固定场次的，加进路线后自己填时间 |
| 项目 | 各园区项目的身高要求和排队估算，点 `+` 加进路线，自动插到最顺的位置 |

- **当天用**：点「定位」，再点「从现在重算」，剩下的行程按当前位置和时间重排。玩完一个点「玩过了」。
- **定位偏几百米**：在「找附近」里点「校正」，再重新定位。
- **断网**：在线版打开过一次后，没网也能再打开。行程存在自己的浏览器里，不上传。
- **右上角按钮**：切换白天、黄昏、夜晚；夜晚有烟花和灯光。

## 离线用

**手机**：不用下载文件。用 Safari 或 Chrome 打开一次上面的在线版，等 3D 画面出来，之后断网也能再打开。

**电脑**：下载 `index.html`，双击打开。

手机上点开下载的 `index.html`，看到的往往是文件预览，它不运行网页程序，会显示静态版：平面图、三条路线、设施位置和时刻表。安卓可以在「打开方式」里选 Chrome 进入 3D 版。本地文件一般用不了手机定位，点「定位」后在图上点一下自己的位置就行。

## 数据说明

- 地形、道路、建筑轮廓和设施位置来自 [OpenStreetMap](https://www.openstreetmap.org/copyright)（© OpenStreetMap 贡献者，ODbL）。建筑外观是程序生成的示意造型。
- 场次和停运信息是 2026 年圣诞季的参考值，排队时间是估算。当天以乐园官方 App 为准。
- 非官方作品，与迪士尼无关。

## 修改

需要 Node 18+：

```bash
npm install
npm test         # 检查每个地点都走得到、现成路线不会迟到
npm run build    # 生成 index.html
```

| 想改什么 | 改哪里 |
|---|---|
| 项目、演出场次、排队估算、现成路线 | `src/data.js` |
| 排程和步行导航 | `src/plan.js` |
| 3D 场景 | `src/scene.js` |
| 界面 | `src/main.js`、`src/template.html` |
| 静态版 | `src/static.js` |

地图数据要更新时，从 Overpass 导出园区范围的 `osm.json`（`out body geom`），再运行：

```bash
python3 tools/extract_osm.py osm.json src/park.json
python3 tools/extract_nav.py osm.json src/nav.json
```

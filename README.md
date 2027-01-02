# GeneralUsing

工具、教程和小作品的合集。一个文件夹一个项目，互不依赖，单独拿走一个也能用。

[![湖畔山庄](modern-villa/preview/estate/40_overview.jpg)](https://guangxianzhu.github.io/GeneralUsing/modern-villa/web/dist/villa.html)

## 点开就能玩

不用下载，浏览器直接打开：

| 打开 | 是什么 |
|---|---|
| [📦 原理演示（离线网页合集）](https://guangxianzhu.github.io/HTML-classroom/offline-html/) | 几十个机器原理互动网页，现已迁至 [HTML-classroom](https://github.com/GuangxianZhu/HTML-classroom/tree/main/offline-html) 仓库持续更新，一个项目一个文件，压小了方便手机下载，断网能看 |
| [📚 离线报告](https://guangxianzhu.github.io/GeneralUsing/offline-notes/) | 27 篇中文报告：半导体、AI、手机、智商、历史教育、冷冻食品、思维学习、中美国力、AI 怎么改变各行各业、实用攻略、家庭代际思维、航空机械科普。一篇一个文件，图在里面，断网能看 |
| [🏡 别墅网页看房](https://guangxianzhu.github.io/GeneralUsing/modern-villa/web/dist/villa.html) | 在湖畔别墅里自由走动，能换天气、掀屋顶看剖面，支持手柄。约 19 MB，第一次打开要等一会儿 |
| [🏰 上海迪士尼 3D 地图](https://guangxianzhu.github.io/GeneralUsing/shanghai-disney-map/) | 排游玩路线、找最近的洗手间和餐厅、看演出时间，手机上能定位，打开过一次后断网也能用 |
| [🧟 尸潮防线](https://guangxianzhu.github.io/GeneralUsing/zombie-defense/) | 竖屏小游戏，攻城加守城，可以挂机。手机添加到主屏幕后离线也能玩 |
| [📐 从图纸到 17 张表](https://guangxianzhu.github.io/GeneralUsing/design-doc-tables/tutorial/index.html) | 设备控制设计的分步教程，21 关，一步一步点着看 |
| [💬 Claude 对话查看器](https://guangxianzhu.github.io/GeneralUsing/claude-export-viewer/index.html) | 选本机的导出文件就能搜索浏览，数据只在自己的浏览器里读取 |

## 我想……

| 想做的事 | 去这里 | 需要 |
|---|---|---|
| 把 TIF 图纸批量转成 PDF | [tif2pdf](tif2pdf/) | Python 3.9+ |
| 从配管图里搜位号、追管线、看关阀影响 | [pid-analyzer](pid-analyzer/) | Python 3.9+ |
| 给设备控制设计书做配套表格，不漏不错 | [design-doc-tables](design-doc-tables/) | Excel |
| 用 Copilot 查资料、查故障、对照设计书和参数表 | [copilot-investigation](copilot-investigation/) | VS Code + GitHub Copilot，对照脚本要 Python 3.8+ |
| 一页 A4 写完一周的日报和周报 | [weekly-report-excel](weekly-report-excel/) | Excel + Copilot |
| 离线翻看、搜索导出的 Claude 对话 | [claude-export-viewer](claude-export-viewer/) | 浏览器，转 Markdown 要 Python 3 |
| 让本地 Qwen 按技能库干活，并给它打分 | [QwenSkills](QwenSkills/) | Ollama，Python 3.10+ |
| 用脚本生成一栋别墅，出渲染图和网页 | [modern-villa](modern-villa/) | Blender 5.x，重新打包网页要 Node 18+ |
| 把网页教程下载到手机离线看 | [HTML-classroom/offline-html](https://github.com/GuangxianZhu/HTML-classroom/tree/main/offline-html) | 浏览器，重新打包要 Python 3.9+（本仓库 [offline-html](offline-html/) 仅保留自动跳转） |
| 把报告下载到手机离线看，或者拿 md 原文 | [offline-notes](offline-notes/) | 浏览器，重新打包要 Node 22+ |
| 规划上海迪士尼一日路线 | [shanghai-disney-map](shanghai-disney-map/) | 浏览器，重新打包要 Node 18+ |
| 玩或者改一个网页塔防游戏 | [zombie-defense](zombie-defense/) | 浏览器，跑平衡测试要 Node |

每个文件夹里都有自己的 README，安装步骤和详细用法看那里。

## 看两眼

| 别墅庭院 | 教程里的配管图 |
|---|---|
| [![别墅庭院](modern-villa/preview/estate/01_courtyard.jpg)](modern-villa/) | [![配管图](design-doc-tables/tutorial/材料/配管图-涂色.png)](design-doc-tables/tutorial/) |

## 下载

全部拿走：

```bash
git clone https://github.com/GuangxianZhu/GeneralUsing.git
```

只要其中一个文件夹（以 `tif2pdf` 为例，需要 Git 2.25 以上）：

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/GuangxianZhu/GeneralUsing.git
cd GeneralUsing
git sparse-checkout set tif2pdf
```

Windows 上带 `.bat` 的项目，下载后双击就能启动。`tif2pdf` 第一次用要先双击 `install.bat`。

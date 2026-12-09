# pid-analyzer

配管计装图（P&ID / フローシート）PDF 的分析工具。把矢量 PDF 里的管线、符号、位号读成一张管网图，在本地网页里搜索、追踪、看关阀影响、和控制对象表互查。

全部在本机运行，不联网。

## 安装

```
pip install pymupdf numpy opencv-python-headless pillow
pip install openpyxl      # 只有对象表是 Excel 时才需要
```

Python 3.9 以上。

## 用法

### 1. 先看图纸里装的是什么

```
python pdf_probe.py 图纸.pdf
python pdf_probe.py 图纸.pdf 1-10
```

只输出统计数字（路径数量、线宽分布、尺寸分布、图层名、生成软件名），不输出图纸上的文字和坐标。结果同时写到 `probe_result.txt`。

### 2. 分析

```
python -m pid_analyzer 图纸.pdf
python -m pid_analyzer 图纸.pdf --table 对象表.pdf
python -m pid_analyzer 图纸.pdf --pages 1-3 --config my.json --out 结果目录
python -m pid_analyzer 图纸.pdf --sharp 40      # 网页放到最大时更清楚（默认 24），输出会变大
python -m pid_analyzer 图纸.pdf --mode image --font 字体.json
```

识别方式 `--mode`：

| 方式 | 做法 | 适用 |
|---|---|---|
| `vector` | 直接读 PDF 里的线和文字 | 文字能用鼠标选中；或文字是印刷字体转成的轮廓 |
| `image` | 把页面渲染成图片，再从图片里认线、符号、字 | CAD 线字体（文字选不中）、扫描件、TIF 转的 PDF |
| `auto`（默认） | 文字能选中用 `vector`，否则用 `image` | |

结果默认放在图纸旁边的 `图纸名_pid/`：

| 文件 | 内容 |
|---|---|
| `index.html` | 网页，双击打开 |
| `graph.json` | 管网图（节点和边） |
| `devices.csv` | 设备清单，带相邻设备和对象表那一行 |
| `netlist.md` | 文字版管网，可以直接交给 Copilot 提问 |
| `issues.txt` | 待确认清单 |
| `glyphs.html` | image 方式的字形标注页 |
| `tiles/` | 放大用的高清底图小块。网页放大到哪儿才读哪儿，拷走时和 `index.html` 一起带上 |

### image 方式的字体

图上的字先按形状归类，再给每一类定一个字。

1. 第一次跑不带 `--font`：工具用本机字体猜每一类是什么字，结果目录里多一个 `glyphs.html`。
2. 打开 `glyphs.html`，把猜错的改掉（橙色的是没把握的；符号碎片、汉字、假名留空），点「导出字体文件」。
3. 导出的文件放到图纸旁边，命名为 `图纸名.font.json`（或用 `--font` 指定），再跑一遍。
4. 同一种字体的图纸共用一个字体文件；带着字体文件跑时，`glyphs.html` 里的猜测以它为准，可以继续补。

image 方式能认：横竖管线、直接穿过的交叉、交叉处断开的管线、跨线小圆弧、实心点或粗圆环的连接点、
点划线、小方框单元（框里的东西算一个设备）、横排和竖排的位号、带代号的圆圈管头（箭头朝外算来源，朝里算去向）。
汉字和假名不认。斜的管线不认。`--zoom` 可以改渲染倍率（默认：整页是图片的按图片原始分辨率，其它 4 倍）。

### 3. 网页里的操作

- 点设备，或在左边列表里点一行。
- 「追到来源」「追到去向」：高亮通路，列出沿途设备。跨页自动接续。
- 选中一个设备后，按住 Shift 点另一个：两点之间的通路。
- 「关闭这个阀」：按来源分别列出断开的设备，图上变红。
- 「显示识别结果」：把认出来的管线、符号、管头叠在原图上，用来检查识别对不对。
- 「对表」页：图上有表里没有、表里有图上没有、重复的位号。
- 「区域」页：虚线 / 点划线框出来的范围。点一行（或点图上框的边）看框里的设备、和框外相连的地方。搜索框里输区域名也能筛设备。
- 滚轮放大。图幅大、字小的图放大后会自动换成高清底图。

### 4. 修正识别结果

网页右下「修正」里改位号、类别、角色，点「记下这条修正」，再「导出修正文件」。
把导出的文件放到图纸旁边，命名为 `图纸名.fix.json`，下次分析自动套用。也可以用 `--fix` 指定。

格式：

```json
[
  {"at": [1, 160.0, 169.0], "tag": "MV-101"},
  {"at": [1, 84.0, 260.0], "role": "source"},
  {"at": [2, 300.0, 360.0], "cls": "valve"},
  {"region": [1, 760.0, 83.0, 798.0, 601.7], "name": "UNIT B1"}
]
```

`at` 是 `[页码, x, y]`，页码从 1 开始，坐标是 PDF 点。`region` 是 `[页码, x0, y0, x1, y1]`，用来给虚线框改名（框名是汉字时读不出，会暂时叫「区域N」）。

## 配置

`--config` 指定一个 JSON，只写要改的项。默认值在 `pid_analyzer/config.py`。

| 项 | 含义 |
|---|---|
| `tag_patterns` | 位号的正则，可以写多条 |
| `classes` | 位号前缀 → 设备类别 |
| `closable` | 哪些类别能在关阀影响里被关掉 |
| `sources` / `sinks` | 管头文字里出现这些词就算来源 / 去向 |
| `offpage_code` | 跨页连接符里配对编号的正则 |
| `diff_ignore` | 对表时不报「表里没有」的位号前缀 |
| `fonts` | 额外的字体文件，用来认轮廓文字 |
| `dash_gap_u` / `dash_len_u` | 虚线、点划线：相邻小段之间的最大空隙 / 最长的一段 |
| `break_u` | 线在交叉处断开的缺口最大多少（0 = 不处理） |
| `tol_u` | 两个图元相距多近算碰到 |
| 带 `_u` 的项 | 长度阈值，单位是图上文字的行高。图纸整体放大缩小时结果不变 |

例：

```json
{
  "tag_patterns": ["^[A-Z]{1,4}-?[0-9]{1,4}[A-Z]?$", "^[0-9]{2}$"],
  "classes": {"valve": ["AV", "MV"], "pump": ["P", "EP"]},
  "sources": ["DIW", "N2"],
  "sinks": ["DRAIN", "EXH"]
}
```

## 能认什么

| 项目 | 情况 |
|---|---|
| 文字可选中的 PDF | 直接读 |
| 文字转成轮廓的 PDF（放大锐利、鼠标选不中、印刷字体） | 字母、数字、常用符号按字形和本机字体比对；有对象表时用表里的位号纠错 |
| 竖排位号 | 支持 |
| 汉字、假名（轮廓文字时） | 读不出，显示为 `?` |
| 单线笔画字体（CAD 线字体） | 不支持 |
| 扫描图、整页图片 | 不支持 |
| 管线交叉 | 直接交叉算不相连；交叉处有实心圆点算相连；跨线弧算跨过；一根线在交叉处断开一小段也算跨过 |
| 图幅大、字小、管线密 | 阈值都跟着文字行高走；网页用分块高清底图 |
| 图块打散成单条线段导出的 PDF | 支持 |
| 涂黑的阀 | 支持 |
| 图框、标题栏 | 自动排除 |
| 跨页连接符 | 按连接符里的编号配对 |
| 流向 | 不区分；管头的来源 / 去向靠文字关键词和箭头判断 |
| 三通阀 | 当直通处理 |
| 虚线、点划线（PDF 虚线属性，或打散成一小段一小段的横竖线） | 不进管网 |
| 虚线 / 点划线围成的框 | 当成区域，支持嵌套、共用边；每个设备记下所在区域。框边被文字打断时围不成区域 |
| 斜的虚线 | 不认 |
| 敞口槽、管子伸进槽里不碰到槽壁 | 管头会留在「待确认」里 |

## 样图

`samples/out/` 里有四套自己画的样图和标准答案，内容是通用的槽、泵、阀，不对应任何实际设备。
`sample_D_dense` 是压力测试：大图幅、180 个设备、6319 处不相连的交叉、15 个点划线框（含嵌套）。

```
python -m pid_analyzer samples/out/sample_C_pid.pdf --table samples/out/sample_C_control_table.pdf
python tests/score.py            # 把识别结果和标准答案对分
```

重新生成样图（需要 `pip install fonttools Hershey-Fonts`，以及 Liberation、Noto CJK 字体）：

```
cd samples && python make_samples.py out
```

## 目录

```
pdf_probe.py            图纸诊断（单文件，可单独拷走）
pid_analyzer/
  extract.py            PDF → 图元
  glyphs.py             轮廓文字 → 字符串
  recognize.py          图元 → 管网图
  regions.py            虚线、点划线、区域
  raster.py             image 方式：图片 → 线、连接点、符号块、管网
  rtext.py              image 方式：字形归类、字体模板、认字、标注页
  rimage.py             image 方式：PDF 页面 → 图片 → 和 vector 方式同样格式的结果
  tablejoin.py          对象表
  report.py             输出文件
  viewer.html           网页模板
  config.py             默认配置
samples/                样图生成器和样图
tests/score.py          对分
```

用到的开源库：PyMuPDF、NumPy、OpenCV、Pillow。样图生成另外用了 fontTools 和 Hershey-Fonts。

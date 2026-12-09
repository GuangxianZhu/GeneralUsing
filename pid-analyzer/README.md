# pid-analyzer

配管计装图（P&ID / フローシート）PDF 的分析工具。把矢量 PDF 里的管线、符号、位号读成一张管网图，在本地网页里搜索、追踪、看关阀影响、和控制对象表互查。

全部在本机运行，不联网。

## 安装

```
pip install pymupdf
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
```

结果默认放在图纸旁边的 `图纸名_pid/`：

| 文件 | 内容 |
|---|---|
| `index.html` | 网页，双击打开 |
| `graph.json` | 管网图（节点和边） |
| `devices.csv` | 设备清单，带相邻设备和对象表那一行 |
| `netlist.md` | 文字版管网，可以直接交给 Copilot 提问 |
| `issues.txt` | 待确认清单 |

### 3. 网页里的操作

- 点设备，或在左边列表里点一行。
- 「追到来源」「追到去向」：高亮通路，列出沿途设备。跨页自动接续。
- 选中一个设备后，按住 Shift 点另一个：两点之间的通路。
- 「关闭这个阀」：按来源分别列出断开的设备，图上变红。
- 「显示识别结果」：把认出来的管线、符号、管头叠在原图上，用来检查识别对不对。
- 「对表」页：图上有表里没有、表里有图上没有、重复的位号。

### 4. 修正识别结果

网页右下「修正」里改位号、类别、角色，点「记下这条修正」，再「导出修正文件」。
把导出的文件放到图纸旁边，命名为 `图纸名.fix.json`，下次分析自动套用。也可以用 `--fix` 指定。

格式：

```json
[
  {"at": [1, 160.0, 169.0], "tag": "MV-101"},
  {"at": [1, 84.0, 260.0], "role": "source"},
  {"at": [2, 300.0, 360.0], "cls": "valve"}
]
```

`at` 是 `[页码, x, y]`，页码从 1 开始，坐标是 PDF 点。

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
| `tol` | 两个图元相距多少 pt 以内算碰到 |
| 带 `_u` 的项 | 长度阈值，单位是文字行高 |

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
| 管线交叉 | 直接交叉算不相连；交叉处有实心圆点算相连；跨线弧算跨过 |
| 图块打散成单条线段导出的 PDF | 支持 |
| 涂黑的阀 | 支持 |
| 图框、标题栏 | 自动排除 |
| 跨页连接符 | 按连接符里的编号配对 |
| 流向 | 不区分；管头的来源 / 去向靠文字关键词和箭头判断 |
| 三通阀 | 当直通处理 |
| 虚线（信号线） | 不进管网 |
| 敞口槽、管子伸进槽里不碰到槽壁 | 管头会留在「待确认」里 |

## 样图

`samples/out/` 里有三套自己画的样图和标准答案，内容是通用的槽、泵、阀，不对应任何实际设备。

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
  tablejoin.py          对象表
  report.py             输出文件
  viewer.html           网页模板
  config.py             默认配置
samples/                样图生成器和样图
tests/score.py          对分
```

用到的开源库：PyMuPDF。样图生成另外用了 fontTools 和 Hershey-Fonts。

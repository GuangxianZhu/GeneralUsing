---
name: csv-analysis
description: 读取、统计、筛选、汇总 CSV 表格数据时用（只用 Python 标准库，不装 pandas）
keywords: csv, 表格, 统计, 汇总, 数据分析, 平均, 筛选, 分组
---

## 步骤
1. 先看清楚数据：`run_skill_script("csv-analysis", "scripts/csv_profile.py", ["文件.csv"])`
   它会告诉你编码、分隔符、行数、每列的类型、空值数、最小最大平均、出现最多的值。
   不要跳过这一步直接写代码，列名和类型以它的输出为准。
2. 简单的筛选和分组汇总直接用 `scripts/csv_query.py`，`--help` 看参数。
   例子：`["sales.csv", "--where", "region=东", "--group", "product", "--sum", "amount"]`
3. 脚本做不到的再自己写 .py，照 `examples/group_sum.py` 的写法改。
4. 结果写成 Markdown 表格存到 result.md，数字保留两位小数。

## 常见错误
- 中文 CSV 用 Excel 存的通常是 utf-8-sig 或 cp932/gbk：打开时用 profile 报告里的编码，别写死 utf-8。
  profile 输出里中文是乱码，说明编码猜错了：两个脚本都加 `--encoding gbk`（或 cp932）再跑。
- 数字列里混着空字符串和「1,234」这种带千分位的：转换前先去掉逗号，空值跳过并计数。
- csv 模块读出来全是字符串，比较大小前要先转 float。

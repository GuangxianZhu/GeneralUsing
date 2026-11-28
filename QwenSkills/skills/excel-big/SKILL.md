---
name: excel-big
description: 读 Excel（.xlsx/.xlsm）时用，特别是大文件、多张表、跨表跨文件对照（像 VLOOKUP）、按条件筛选汇总；不装库、不开 Excel
keywords: excel, xlsx, xlsm, 表格, 工作表, sheet, vlookup, 对照, 一览, 一覧, エクセル, 筛选, 汇总
---

## 步骤
1. 先看清文件：`run_skill_script("excel-big", "scripts/xlsx_info.py", ["文件.xlsx"])`
   列出每张表（含隐藏的）、范围、合并单元格、表头猜在第几行、前几行内容。
   表头不在第 1 行很常见（上面有标题、空行）：以 info 里猜的行号为准，猜不出来就看预览自己定。
2. 不知道要的东西在哪张表：`scripts/xlsx_find.py ["文件或文件夹", "要找的值"]`，会给出 表!格子 和整行内容。
3. 取数据：`scripts/xlsx_query.py ["文件.xlsx", "--sheet", "表名", "--header", "3", ...]`
   - `--columns` 先列出列名，后面写列名要一字不差（日文、全角、空格都算）
   - 筛选 `--where "等級=重故障"`（可写多个，都要满足）：`=` `!=` `>` `>=` `<` `<=`，`~` 包含，`^` 开头
   - 日期按 YYYY-MM-DD 比：`--where "日付>=2026-11-01" --where "日付<2026-12-01"`
   - 汇总 `--group 列 --count --sum 列 --mean 列`；结果多就 `--out 结果.csv`
4. 跨表 / 跨文件对照：`scripts/xlsx_lookup.py ["--left", "a.xlsx:表名", "--right", "b.xlsx:表名", "--left-key", "列", "--right-key", "列", "--take", "要拿的列"]`
   它会报告对不上的键和右表重复的键。对不上的多是大小写、空格不同：加 `--loose` 再跑一次。
5. 数字要写进答案的，以脚本算出来的为准，不要心算。

## 常见错误
- 隐藏的表（info 里标「隐藏」）、「旧版」「old」之类的表一般不是现行数据，任务没说就别算进去。
- 表头上面的标题行是合并单元格，别把它当表头。
- 数字可能存成文字（"1,234"），脚本会自动转；自己写代码时记得去掉逗号。
- `.xls`（老格式）读不了：让用户用 Excel 另存为 .xlsx。公式取的是最后一次保存时的结果。
- 自己写代码读 xlsx 时不要用 openpyxl / pandas（没装），用脚本或照 `scripts/_xlsxlib.py` 的写法。

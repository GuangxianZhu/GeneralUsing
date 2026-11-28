---
name: term-lock
description: 翻译（日语↔中文↔英文）时要求专有名词、术语一个字都不能改时用：先锁定术语成占位符，翻完再还原
keywords: 翻译, 术语, 日译中, 中译日, 术语表, glossary, 专有名词, 和訳, 翻訳
---

## 步骤
1. 原文存成工作区里的 source.txt。术语表用用户给的；没给就用 `reference/sample_glossary.csv` 的格式新建一个（两列 source,target）。
2. 锁定：`run_skill_script("term-lock", "scripts/term_lock.py", ["lock", "source.txt", "--glossary", "术语表.csv"])`
   得到 locked.txt 和对照表 term_map.json。
3. read_file 读 locked.txt，翻译成目标语言，写进 translated.txt。
   [[T01]] 这类占位符原样照抄：不翻译、不加空格、不改括号、不删。占位符前后的语法要通顺
   （比如日语的助词、中文的量词照常写在占位符外面）。
4. 检查：`["check", "translated.txt"]`。报「不见了 / 次数不对」就回到第 3 步补上。
5. 还原：`["unlock", "translated.txt"]` 得到 final.txt。把 final.txt 的内容作为最终结果。

## 常见错误
- 把 [[T01]] 写成 【T01】、[T01]、[[ T01 ]]：check 会报出来，改回 [[T01]]。
- 术语表里有「洗浄」也有「洗浄槽」：脚本会先换长的，不用管顺序。
- 英文术语按整词匹配：PLC 不会匹配到 PLCs 里面；需要复数就在术语表里单独加一行。

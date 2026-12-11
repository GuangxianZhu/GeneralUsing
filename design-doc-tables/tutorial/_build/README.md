# 教程的生成脚本

`index.html`、各关的 `.md`、`img/`、`材料/`、`存档/` 都是 `build.py` 生成的，不要手改。

- `unit.py`：虚构设备（位号、原始 IO 表、要求书、配管图）
- `workbook.py`：按状态生成工作簿
- `specs.py`：普通列表型的页（表头、必填列、灰底公式列、检查点）
- `steps.py`：第 0、4 关的文字和状态，并把后面各关接起来
- `steps_123.py`、`steps_58.py`：第 1～3、5～8 关
- `states_912.py`、`steps_912.py`：第 9～12 关（状态和文字分开）
- `states_1316.py`、`steps_1316.py`：第 13～16 关
- `states_1721.py`、`steps_1721.py`：第 17～21 关（⑯ 的测试行由 `gen_tests` 按各表现状生成）
- `page.html`：步进页模板
- `build.py`：生成全部产物；文中的检查点数字取自重算后的工作簿

改内容只改上面的 `steps*.py` / `states*.py`，然后重跑：

```
python build.py
```

需要 Python、openpyxl、playwright + Chrome、LibreOffice；环境变量 `RECALC` 指向重算脚本。

重算结果和截图按内容缓存在 `TUT_CACHE`（默认 `/tmp/tut_cache`），只改文字时几十秒跑完。

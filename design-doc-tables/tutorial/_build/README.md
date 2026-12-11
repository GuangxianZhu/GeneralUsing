# 教程的生成脚本

`index.html`、各关的 `.md`、`img/`、`材料/`、`存档/` 都是 `build.py` 生成的，不要手改。

- `unit.py`：虚构设备（位号、原始 IO 表、要求书、配管图）
- `workbook.py`：按状态生成工作簿
- `steps.py`：每一步的文字、图、做完后的工作簿状态
- `page.html`：步进页模板
- `build.py`：生成全部产物；文中的检查点数字取自重算后的工作簿

改内容只改 `steps.py`，然后重跑：

```
python build.py
```

需要 Python、openpyxl、playwright + Chrome、LibreOffice；环境变量 `RECALC` 指向重算脚本。

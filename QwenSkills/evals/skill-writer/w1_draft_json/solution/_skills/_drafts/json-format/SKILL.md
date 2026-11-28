---
name: json-format
description: 把 JSON 文件整理成统一格式（缩进 2 格、中文原样显示）时用
keywords: json, 格式化, 缩进, 整理, pretty
---

## 步骤
1. 用 utf-8-sig 读文件（带 BOM 的也能读），json.loads 解析；解析失败就报出行号和列号，不要猜着改。
2. json.dumps(data, ensure_ascii=False, indent=2) 生成文本，结尾加一个换行。
3. 用 utf-8（不带 BOM）写回，换行用 \n。
4. 再读一遍确认能解析、内容和原来相等（比较解析后的对象）。

## 常见错误
- 忘了 ensure_ascii=False：中文会变成 \u4e2d 这种转义。
- 文件里有注释或结尾多余的逗号：标准 JSON 不允许，先告诉用户在哪一行。

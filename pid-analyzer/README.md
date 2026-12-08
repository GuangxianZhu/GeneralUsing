# pid-analyzer

配管计装图（P&ID / フローシート）PDF 的分析工具。

## 第一步：先看图纸里装的是什么

```
pip install pymupdf
python pdf_probe.py 图纸.pdf          # 默认看前 3 页
python pdf_probe.py 图纸.pdf 1-10     # 指定页码范围
```

输出只有统计数字：路径数量、线宽分布、尺寸分布、图层名、生成软件名。不输出图纸上的文字和坐标。
结果同时写到 `probe_result.txt`。

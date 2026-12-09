# tif2pdf — TIF 转 PDF

把 TIF / TIFF（包括多页 TIF）批量转成 PDF。无损：黑白图纸保持 CCITT G4 压缩原样嵌入，彩色/灰度用无损 Flate 压缩，像素和原图完全一致。

## 安装（第一次）

需要 Python 3.9 以上。双击 `install.bat`，或：

```
python -m pip install -r requirements.txt
```

## 使用

- **双击 `tif2pdf.bat`**：打开窗口，添加文件或文件夹（含子文件夹），点「开始转换」。
- **把 TIF 文件或文件夹拖到 `tif2pdf.bat` 上**：直接转换，PDF 放在原文件旁边。
- 命令行：

```
python tif2pdf.py 图纸文件夹                    # PDF 放在原文件旁边
python tif2pdf.py a.tif b.tif -o 输出文件夹
python tif2pdf.py 图纸文件夹 --merge 全部.pdf   # 合并成一个 PDF
python tif2pdf.py 图纸文件夹 --dpi 400          # 没有 DPI 信息的文件按 400 dpi 算页面大小
```

## 规则

- 多页 TIF → 一个多页 PDF，页序不变。
- 页面大小 = 像素 ÷ TIF 里记录的 DPI，打印时比例和原图纸一致。横纵 DPI 不同（传真 204×98 等）也按实际比例。
- TIF 里没有 DPI 信息时，按设定值（默认 300 dpi）计算，日志里会提示。
- 页面边长超过 200 英寸（PDF 阅读器上限）时自动缩小页面，像素不变。
- 同名 PDF 已存在时不覆盖，新文件加 `_1`、`_2`。
- 文件夹按文件名自然排序（第2张 排在 第10张 前面），合并时也按这个顺序。
- 16 位灰度 TIF 转成 8 位灰度嵌入；其余格式无损。
- 一个文件失败不影响其他文件，失败原因写在日志里。
- 生成的 PDF 是图片型，文字和线条不能选中；pid-analyzer 需要矢量 PDF，不能直接分析这种 PDF。

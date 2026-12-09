"""TIF/TIFF -> PDF 转换工具（支持多页 TIF，无损）

用法:
  python tif2pdf.py                      打开图形界面
  python tif2pdf.py a.tif b.tif 文件夹    命令行批量转换（PDF 放在原文件旁边）
  python tif2pdf.py 文件夹 -o 输出文件夹
  python tif2pdf.py 文件夹 --merge 合并.pdf
"""
from __future__ import annotations

import argparse
import io
import logging
import os
import re
import sys
import threading
import time
import traceback

try:
    import img2pdf
    import pikepdf
    from PIL import Image, ImageSequence
except ImportError as _e:  # 依赖没装时给出明确提示
    print("缺少依赖：%s\n请先运行 install.bat，或执行：\n  python -m pip install -r requirements.txt" % _e)
    if len(sys.argv) <= 1:
        try:
            import tkinter.messagebox as _mb
            _mb.showerror("tif2pdf", "缺少依赖：%s\n\n请先双击 install.bat 安装依赖。" % _e)
        except Exception:
            pass
    sys.exit(1)

logging.getLogger("img2pdf").setLevel(logging.ERROR)  # 不输出 img2pdf 的提示信息
Image.MAX_IMAGE_PIXELS = None  # 大幅面图纸（A0 400dpi 等）像素数很大，关掉 Pillow 的炸弹保护

TIF_EXT = (".tif", ".tiff")
MAX_PAGE_PT = 14400  # PDF 页面边长上限 200 英寸（Acrobat 的限制）


# ---------------------------------------------------------------- 工具函数
def natural_key(path: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", path)]


def collect_tifs(paths, recursive=True):
    """把文件和文件夹展开成 TIF 文件列表（自然排序，去重）。"""
    out, seen = [], set()
    for p in paths:
        p = os.path.abspath(p.strip('"'))
        if os.path.isdir(p):
            found = []
            for root, dirs, files in os.walk(p):
                found += [os.path.join(root, f) for f in files if f.lower().endswith(TIF_EXT)]
                if not recursive:
                    break
            items = sorted(found, key=natural_key)
        elif os.path.isfile(p) and p.lower().endswith(TIF_EXT):
            items = [p]
        else:
            continue
        for f in items:
            k = os.path.normcase(f)
            if k not in seen:
                seen.add(k)
                out.append(f)
    return out


def unique_path(path: str) -> str:
    """目标文件已存在时加 _1、_2 …，不覆盖已有文件。"""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 1
    while os.path.exists("%s_%d%s" % (base, i, ext)):
        i += 1
    return "%s_%d%s" % (base, i, ext)


def read_dpi(im) -> tuple[float, float] | None:
    """读 TIFF 自带的分辨率；没有或单位为“无”时返回 None。"""
    tags = getattr(im, "tag_v2", {})
    unit = tags.get(296, 2)  # 1=无单位 2=英寸 3=厘米
    xr, yr = tags.get(282), tags.get(283)
    if unit == 1 or not xr:
        return None
    xr = float(xr)
    yr = float(yr) if yr else xr
    if unit == 3:
        xr, yr = xr * 2.54, yr * 2.54
    if xr < 10 or yr < 10:  # 1dpi 之类的假值
        return None
    return xr, yr


def page_dpi(path: str, default_dpi: float):
    """返回 (x_dpi, y_dpi, 文件自带的 dpi 或 None)。页面过大时自动提高 dpi，保证边长不超过 200 英寸。"""
    with Image.open(path) as im:
        real = read_dpi(im)
        w = h = 0
        for fr in ImageSequence.Iterator(im):  # 多页时取最大的一页判断尺寸上限（只读文件头，很快）
            w, h = max(w, fr.size[0]), max(h, fr.size[1])
    xd, yd = real or (default_dpi, default_dpi)
    if w * 72 / xd > MAX_PAGE_PT:
        xd = w * 72 / MAX_PAGE_PT
    if h * 72 / yd > MAX_PAGE_PT:
        yd = h * 72 / MAX_PAGE_PT
    return xd, yd, real


def _frame_to_png(frame) -> bytes:
    """img2pdf 不接受的模式（16 位、浮点等）先用 Pillow 转成它能无损嵌入的格式。"""
    m = frame.mode
    if m in ("I;16", "I;16B", "I;16L", "I;16N", "I", "F"):
        # 16 位灰度 → 8 位灰度（保持原来的明暗）；32 位整数/浮点按实际数值范围拉伸
        if m.startswith("I;16"):
            frame = frame.convert("I").point(lambda v: v / 257.0).convert("L")
        else:
            im = frame.convert("F")
            lo, hi = im.getextrema()
            scale = 255.0 / (hi - lo) if hi > lo else 0
            frame = im.point(lambda v: (v - lo) * scale).convert("L")
    elif m == "LA" or m == "PA":
        frame = frame.convert("RGBA")
    elif m not in ("1", "L", "P", "RGB", "RGBA", "CMYK"):
        frame = frame.convert("RGB")
    buf = io.BytesIO()
    if frame.mode == "CMYK":  # PNG 存不了 CMYK，用无损压缩的 TIFF 交给 img2pdf
        frame.save(buf, format="TIFF", compression="tiff_adobe_deflate")
    else:
        frame.save(buf, format="PNG")
    return buf.getvalue()


def tif_to_pdf_bytes(path: str, default_dpi: float = 300) -> tuple[bytes, int, list[str]]:
    """转换一个 TIF（可多页），返回 (pdf 字节, 页数, 提示信息列表)。"""
    notes = []
    xd, yd, real = page_dpi(path, default_dpi)
    layout = None
    if real is None:
        notes.append("文件里没有 DPI 信息，按 %g dpi 计算页面大小" % xd)
        layout = img2pdf.get_fixed_dpi_layout_fun((xd, yd))
    elif abs(real[0] - xd) > 0.01 or abs(real[1] - yd) > 0.01:
        notes.append("页面超过 200 英寸上限，已按 %.0f dpi 缩小页面" % max(xd, yd))
        layout = img2pdf.get_fixed_dpi_layout_fun((xd, yd))
    try:
        kw = {"layout_fun": layout} if layout else {}
        pdf = img2pdf.convert(path, rotation=img2pdf.Rotation.ifvalid, **kw)
    except Exception as e:  # img2pdf 不支持的格式 → Pillow 逐页解码再嵌入
        notes.append("改用逐页解码方式（%s）" % str(e).splitlines()[0][:60])
        pngs = []
        with Image.open(path) as im:
            for fr in ImageSequence.Iterator(im):
                pngs.append(_frame_to_png(fr.copy()))
        if layout is None:
            layout = img2pdf.get_fixed_dpi_layout_fun((xd, yd))
        pdf = img2pdf.convert(pngs, layout_fun=layout)
    with pikepdf.open(io.BytesIO(pdf)) as doc:
        n = len(doc.pages)
    return pdf, n, notes


def merge_pdfs(pdf_list: list[bytes], out_path: str):
    out = pikepdf.new()
    srcs = []
    for b in pdf_list:
        src = pikepdf.open(io.BytesIO(b))
        srcs.append(src)
        out.pages.extend(src.pages)
    out.save(out_path)
    for s in srcs:
        s.close()


# ---------------------------------------------------------------- 批量转换
def convert_batch(files, out_dir=None, merge_path=None, default_dpi=300, log=print, progress=None, stop=None):
    """files: TIF 路径列表；out_dir=None 表示放在原文件旁边；merge_path 给出时合并成一个 PDF。"""
    ok = fail = pages = 0
    merged = []
    t0 = time.time()
    for i, f in enumerate(files, 1):
        if stop is not None and stop.is_set():
            log("已停止")
            break
        name = os.path.basename(f)
        try:
            pdf, n, notes = tif_to_pdf_bytes(f, default_dpi)
            if merge_path:
                merged.append(pdf)
                log("[%d/%d] %s  %d 页" % (i, len(files), name, n))
            else:
                d = out_dir or os.path.dirname(f)
                os.makedirs(d, exist_ok=True)
                target = unique_path(os.path.join(d, os.path.splitext(name)[0] + ".pdf"))
                with open(target, "wb") as fh:
                    fh.write(pdf)
                log("[%d/%d] %s → %s  %d 页" % (i, len(files), name, os.path.basename(target), n))
            for note in notes:
                log("      注意：" + note)
            ok += 1
            pages += n
        except Exception as e:
            fail += 1
            log("[%d/%d] %s  失败：%s" % (i, len(files), name, e))
            if os.environ.get("TIF2PDF_DEBUG"):
                log(traceback.format_exc())
        if progress:
            progress(i, len(files))
    if merge_path and merged:
        merge_path = unique_path(merge_path)
        os.makedirs(os.path.dirname(os.path.abspath(merge_path)), exist_ok=True)
        merge_pdfs(merged, merge_path)
        log("已合并 → %s" % merge_path)
    log("完成：成功 %d 个，失败 %d 个，共 %d 页，用时 %.1f 秒" % (ok, fail, pages, time.time() - t0))
    return ok, fail


# ---------------------------------------------------------------- 图形界面
def run_gui(initial=()):
    import queue
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title("TIF → PDF 转换")
    root.geometry("760x560")
    q: queue.Queue = queue.Queue()
    files: list[str] = []
    stop = threading.Event()

    top = ttk.Frame(root, padding=8)
    top.pack(fill="x")
    lst_frame = ttk.Frame(root, padding=(8, 0))
    lst_frame.pack(fill="both", expand=True)
    lst = tk.Listbox(lst_frame, selectmode="extended")
    sb = ttk.Scrollbar(lst_frame, command=lst.yview)
    lst.config(yscrollcommand=sb.set)
    lst.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")

    count_var = tk.StringVar(value="0 个文件")

    def refresh():
        lst.delete(0, "end")
        for f in files:
            lst.insert("end", f)
        count_var.set("%d 个文件" % len(files))

    def add(paths):
        new = collect_tifs(paths)
        have = {os.path.normcase(f) for f in files}
        files.extend(f for f in new if os.path.normcase(f) not in have)
        refresh()

    def add_files():
        add(filedialog.askopenfilenames(title="选择 TIF 文件", filetypes=[("TIF 图像", "*.tif *.tiff"), ("所有文件", "*.*")]))

    def add_dir():
        d = filedialog.askdirectory(title="选择文件夹（含子文件夹）")
        if d:
            add([d])

    def remove_sel():
        for i in reversed(lst.curselection()):
            del files[i]
        refresh()

    def clear():
        files.clear()
        refresh()

    ttk.Button(top, text="添加文件", command=add_files).pack(side="left")
    ttk.Button(top, text="添加文件夹", command=add_dir).pack(side="left", padx=4)
    ttk.Button(top, text="移除选中", command=remove_sel).pack(side="left")
    ttk.Button(top, text="清空", command=clear).pack(side="left", padx=4)
    ttk.Label(top, textvariable=count_var).pack(side="right")

    opt = ttk.Frame(root, padding=8)
    opt.pack(fill="x")
    out_mode = tk.StringVar(value="same")
    out_dir = tk.StringVar(value="")
    merge = tk.BooleanVar(value=False)
    dpi = tk.StringVar(value="300")

    def pick_out():
        d = filedialog.askdirectory(title="选择输出文件夹")
        if d:
            out_dir.set(d)
            out_mode.set("dir")

    r1 = ttk.Frame(opt)
    r1.pack(fill="x")
    ttk.Radiobutton(r1, text="PDF 放在原文件旁边", variable=out_mode, value="same").pack(side="left")
    ttk.Radiobutton(r1, text="输出到：", variable=out_mode, value="dir").pack(side="left", padx=(12, 0))
    ttk.Entry(r1, textvariable=out_dir, width=40).pack(side="left", fill="x", expand=True)
    ttk.Button(r1, text="浏览…", command=pick_out).pack(side="left", padx=4)
    r2 = ttk.Frame(opt)
    r2.pack(fill="x", pady=(6, 0))
    ttk.Checkbutton(r2, text="全部合并成一个 PDF", variable=merge).pack(side="left")
    ttk.Label(r2, text="    文件没有 DPI 信息时按").pack(side="left")
    ttk.Combobox(r2, textvariable=dpi, values=["150", "200", "300", "400", "600"], width=6).pack(side="left")
    ttk.Label(r2, text="dpi 算页面大小").pack(side="left")

    bar = ttk.Frame(root, padding=8)
    bar.pack(fill="x")
    pb = ttk.Progressbar(bar, mode="determinate")
    pb.pack(side="left", fill="x", expand=True)
    go = ttk.Button(bar, text="开始转换")
    go.pack(side="left", padx=(8, 0))
    stop_btn = ttk.Button(bar, text="停止", command=stop.set, state="disabled")
    stop_btn.pack(side="left", padx=4)

    log_box = tk.Text(root, height=10, state="disabled")
    log_box.pack(fill="both", padx=8, pady=(0, 8))

    def log(msg):
        q.put(("log", msg))

    def poll():
        try:
            while True:
                kind, val = q.get_nowait()
                if kind == "log":
                    log_box.config(state="normal")
                    log_box.insert("end", val + "\n")
                    log_box.see("end")
                    log_box.config(state="disabled")
                elif kind == "prog":
                    pb.config(maximum=val[1], value=val[0])
                elif kind == "done":
                    go.config(state="normal")
                    stop_btn.config(state="disabled")
        except queue.Empty:
            pass
        root.after(100, poll)

    def start():
        if not files:
            messagebox.showinfo("tif2pdf", "请先添加 TIF 文件或文件夹。")
            return
        try:
            d = float(dpi.get())
            assert d > 0
        except Exception:
            messagebox.showerror("tif2pdf", "DPI 请填数字。")
            return
        od = out_dir.get().strip() if out_mode.get() == "dir" else None
        if out_mode.get() == "dir" and not od:
            messagebox.showerror("tif2pdf", "请选择输出文件夹。")
            return
        mp = None
        if merge.get():
            mp = filedialog.asksaveasfilename(
                title="合并后的 PDF 保存为", defaultextension=".pdf",
                initialdir=od or os.path.dirname(files[0]),
                initialfile="合并_%s.pdf" % time.strftime("%Y%m%d_%H%M%S"),
                filetypes=[("PDF", "*.pdf")])
            if not mp:
                return
        stop.clear()
        go.config(state="disabled")
        stop_btn.config(state="normal")
        job = list(files)

        def work():
            try:
                convert_batch(job, od, mp, d, log=log, progress=lambda i, n: q.put(("prog", (i, n))), stop=stop)
            except Exception as e:
                log("出错：%s" % e)
            q.put(("done", None))

        threading.Thread(target=work, daemon=True).start()

    go.config(command=start)
    if initial:
        add(initial)
    root.after(100, poll)
    root.mainloop()


# ---------------------------------------------------------------- 入口
def main(argv=None):
    ap = argparse.ArgumentParser(description="TIF/TIFF 转 PDF（支持多页，无损）。不带参数时打开图形界面。")
    ap.add_argument("paths", nargs="*", help="TIF 文件或文件夹（文件夹会包含子文件夹）")
    ap.add_argument("-o", "--out-dir", help="输出文件夹（默认放在原文件旁边）")
    ap.add_argument("--merge", metavar="PDF", help="把所有输入合并成这一个 PDF")
    ap.add_argument("--dpi", type=float, default=300, help="文件没有 DPI 信息时使用的 DPI（默认 300）")
    ap.add_argument("--no-recursive", action="store_true", help="文件夹不包含子文件夹")
    ap.add_argument("--gui", action="store_true", help="打开图形界面（可同时给出初始文件）")
    a = ap.parse_args(argv)
    if a.gui or not a.paths:
        run_gui(a.paths)
        return 0
    files = collect_tifs(a.paths, recursive=not a.no_recursive)
    if not files:
        print("没有找到 TIF 文件。")
        return 1
    ok, fail = convert_batch(files, a.out_dir, a.merge, a.dpi)
    return 0 if fail == 0 else 2


if __name__ == "__main__":
    sys.exit(main())

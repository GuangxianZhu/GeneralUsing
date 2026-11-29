"""贴图后处理：把挑中的生成原图按清单里的 post 规则处理成游戏用的 WebP。

用法：
  python tools/art_post.py <picks.json> <原图目录> <输出目录> [--only id1,id2]

picks.json：
  {"z_dog": ["z_dog__123.png"],
   "bg_plain": [{"file": "bg_plain__456.png", "crop": [180, 716]}],   # crop = 保留的 x 范围（原图像素）
   "hero_sniper": [{"file": "hero_sniper__789.png", "flip": true}],     # flip = 先左右镜像
   "ui_tex_steel": [{"file": "ui_tex_steel__1.png", "inset": 0.05}],   # inset = 四边各裁掉的比例（去掉生成图边框）
   "fx_fireball": ["a.png", "b.png", "c.png"]}
  原图在 <原图目录> 下按文件名递归查找。

输出：选 1 张的叫 <id>.webp，选多张的叫 <id>_1.webp、<id>_2.webp …，另出一张 _preview.jpg 总览。
依赖：pip install pillow numpy rembg onnxruntime
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / 'art' / 'manifest.json').read_text(encoding='utf-8'))
ITEMS = {it['id']: it for it in MANIFEST['items']}

_session = None


def rembg_cut(img):
    global _session
    from rembg import remove, new_session
    if _session is None:
        _session = new_session('isnet-general-use')
    return remove(img.convert('RGB'), session=_session)


# ---------------------------------------------------------------- 像素工具（float32, 0~1）
def to_f(img, mode):
    return np.asarray(img.convert(mode), dtype=np.float32) / 255.0


def from_f(a, mode):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), mode)


def levels(a, lo=0.03, hi=0.97):
    return np.clip((a - lo) / (hi - lo), 0, 1)


def defringe_white(rgba):
    """半透明边缘按白底反解颜色，去掉白边。"""
    a = rgba[..., 3:4]
    safe = np.maximum(a, 1e-3)
    rgb = (rgba[..., :3] - (1 - a)) / safe
    rgb = np.where(a > 0.98, rgba[..., :3], np.clip(rgb, 0, 1))
    return np.concatenate([rgb, a], axis=-1)


def unwhite(rgb):
    """白底图 → RGBA：alpha 取最小够用值，颜色按白底反解。"""
    rgb = levels(rgb, 0.0, 0.96)
    a = 1 - rgb.min(axis=-1, keepdims=True)
    safe = np.maximum(a, 1e-3)
    c = np.clip((rgb - (1 - a)) / safe, 0, 1)
    return np.concatenate([c, a], axis=-1)


def lumalpha(rgb):
    lum = rgb @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    a = levels(lum, 0.04, 0.9)[..., None]
    return np.concatenate([np.ones_like(rgb), a], axis=-1)


def seam(a, axis, frac=0.15):
    """首尾交叉淡化，输出沿 axis 首尾相接无缝（长度减少 ov）。"""
    n = a.shape[axis]
    ov = max(8, int(n * frac))
    a = np.moveaxis(a, axis, 0)
    head, tail = a[:ov], a[n - ov:]
    w = np.linspace(0, 1, ov, dtype=np.float32).reshape((ov,) + (1,) * (a.ndim - 1))
    blend = tail * (1 - w) + head * w
    out = np.concatenate([a[ov:n - ov], blend], axis=0)
    return np.moveaxis(out, 0, axis)


def bbox(mask, margin):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return 0, 0, mask.shape[1], mask.shape[0]
    h, w = mask.shape
    m = int(max(xs.max() - xs.min(), ys.max() - ys.min()) * margin) + 2
    return max(0, xs.min() - m), max(0, ys.min() - m), min(w, xs.max() + 1 + m), min(h, ys.max() + 1 + m)


def fit(img, px):
    """px 为数字：最长边缩放到 px；为 [w, h]：直接缩放到该尺寸。"""
    if isinstance(px, list):
        return img.resize(tuple(px), Image.LANCZOS)
    s = px / max(img.size)
    return img.resize((max(1, round(img.width * s)), max(1, round(img.height * s))), Image.LANCZOS)


# ---------------------------------------------------------------- 单张处理
def process(it, src, crop=None, flip=False, inset=0):
    post = it['post']
    px = it['px']
    img = Image.open(src)
    if flip:                            # 左右镜像（例如英雄枪口朝左的图）
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    if crop:
        img = img.crop((crop[0], 0, crop[1], img.height))
    if inset:
        dx, dy = round(img.width * inset), round(img.height * inset)
        img = img.crop((dx, dy, img.width - dx, img.height - dy))
    trim = not isinstance(px, list)

    if 'cutout' in post or 'keywhite' in post:
        if 'keywhite' in post:            # 白底按颜色抠：和纯白差得多的算不透明（rembg 把浅色主体抠掉时用）
            rgb = to_f(img, 'RGB')
            d = (1.0 - rgb).max(axis=-1)
            k0, kw = it.get('key', [0.06, 0.12])   # 清单里可写 key: [起点, 宽度]，起点调高能去掉白底上的浅灰地面阴影
            alpha = np.clip((d - k0) / kw, 0, 1)[..., None]
            a = defringe_white(np.concatenate([rgb, alpha], -1))
        else:
            a = defringe_white(to_f(rembg_cut(img), 'RGBA'))
        if 'solid' in post:               # 生成图里淡成白色的腿脚：半透明的地方压成不透明（颜色已按白底反解过）
            a[..., 3] = levels(a[..., 3], 0.08, 0.4)
        if 'tile_h' in post:          # 横条：上下裁到内容，左右做无缝
            rows = np.nonzero(a[..., 3].max(axis=1) > 0.04)[0]
            if len(rows):
                a = a[rows.min():rows.max() + 1]
            a = seam(a, 1)
            trim = False
        out, mode, mask = a, 'RGBA', a[..., 3] > 0.04
    elif 'additive' in post:
        a = levels(to_f(img, 'RGB'), 0.035, 1.0)
        mask = a.max(axis=-1) > 0.05
        out, mode = a, 'RGB'
    elif 'lumalpha' in post:
        out, mode = lumalpha(to_f(img, 'RGB')), 'RGBA'
        mask = out[..., 3] > 0.04
    elif 'unwhite' in post:
        out, mode = unwhite(to_f(img, 'RGB')), 'RGBA'
        mask = out[..., 3] > 0.04
    else:                               # 满幅纹理
        out, mode, mask = to_f(img, 'RGB'), 'RGB', None
        if 'flat' in post:              # 去掉大块明暗起伏，只留细节，细节对比 ×1.6
            r = max(img.size) / 12
            low = to_f(img.convert('RGB').filter(ImageFilter.GaussianBlur(r)), 'RGB')
            mean = low.reshape(-1, 3).mean(axis=0)
            out = np.clip(mean + (out - low) * 1.6, 0, 1)

    if 'tile_v' in post or 'tile_hv' in post:
        out = seam(out, 0)
    if 'tile_hv' in post:
        out = seam(out, 1)

    res = from_f(out, mode)
    if trim and mask is not None:
        res = res.crop(bbox(mask, 0.03))
    return fit(res, px)


# ---------------------------------------------------------------- 总览图
def checker(w, h, s=12):
    yy, xx = np.mgrid[0:h, 0:w]
    v = np.where(((xx // s) + (yy // s)) % 2, 70, 95).astype(np.uint8)
    return Image.fromarray(np.stack([v, v, v], -1), 'RGB')


def preview(results, path, cell=160):
    cols = 8
    rows = (len(results) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * cell, rows * (cell + 16)), (25, 25, 25))
    d = ImageDraw.Draw(sheet)
    for i, (name, im, it) in enumerate(results):
        x, y = (i % cols) * cell, (i // cols) * (cell + 16)
        t = im.copy()
        t.thumbnail((cell - 8, cell - 8))
        if 'additive' in it['post']:
            bg = Image.new('RGB', t.size, (0, 0, 0))
            bg.paste(t.convert('RGB'))
        else:
            bg = checker(*t.size)
            if t.mode == 'RGBA':
                if 'lumalpha' in it['post']:   # 白色 alpha 图：在深底上看
                    bg = Image.new('RGB', t.size, (40, 50, 70))
                bg.paste(t, (0, 0), t)
            else:
                bg.paste(t)
        sheet.paste(bg, (x + (cell - t.width) // 2, y + (cell - t.height) // 2))
        d.text((x + 3, y + cell + 2), name[:24], fill=(220, 220, 220))
    sheet.save(path, quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('picks')
    ap.add_argument('raw')
    ap.add_argument('out')
    ap.add_argument('--only')
    a = ap.parse_args()

    picks = json.loads(Path(a.picks).read_text(encoding='utf-8'))
    only = set(a.only.split(',')) if a.only else None
    raw = Path(a.raw)
    files = {p.name: p for p in raw.rglob('*.png')}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    results, errors = [], []
    for iid, lst in picks.items():
        if only and iid not in only:
            continue
        it = ITEMS.get(iid)
        if not it:
            errors.append(f'{iid}: 清单里没有')
            continue
        for k, p in enumerate(lst):
            p = p if isinstance(p, dict) else {'file': p}
            src = files.get(p['file'])
            if not src:
                errors.append(f"{iid}: 找不到 {p['file']}")
                continue
            name = iid if len(lst) == 1 else f'{iid}_{k + 1}'
            im = process(it, src, p.get('crop'), p.get('flip', False), p.get('inset', 0))
            im.save(out / f'{name}.webp', 'WEBP', quality=90, method=6)
            results.append((name, im, it))
            print(f'{name}.webp  {im.width}x{im.height}', flush=True)
    if results:
        preview(results, out / '_preview.jpg')
    print(f'完成 {len(results)} 张' + (f'，{len(errors)} 个错误：\n  ' + '\n  '.join(errors) if errors else ''))
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()

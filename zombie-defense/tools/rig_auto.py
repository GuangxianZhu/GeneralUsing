"""按角色贴图的透明通道自动估计切件线和关节点，生成 assets/rigs.js 的初始版本。

用法：
  python tools/rig_auto.py               生成 assets/rigs.js（已存在的条目保留不动）
  python tools/rig_auto.py --force       全部重新估计
  python tools/rig_auto.py --check out.jpg   另外画一张切线检查图
依赖：pip install pillow numpy
"""
import argparse, json, re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'assets'
OUT = ASSETS / 'rigs.js'
MANIFEST = json.loads((ROOT / 'art' / 'manifest.json').read_text(encoding='utf-8'))

# 角色 → 骨架类型
CHARS = {
    'z_walker_farmer': 'humanoid', 'z_walker_worker': 'humanoid', 'z_walker_woman': 'humanoid',
    'z_runner': 'humanoid', 'z_shield': 'humanoid', 'z_bloater': 'humanoid',
    'z_dog': 'quad', 'z_flyer': 'winged', 'hero': 'shooter',
    'z_rammer': 'humanoid', 'z_drowner': 'humanoid', 'z_toxic': 'humanoid', 'z_spitter': 'humanoid',
    'hero_shotgun': 'shooter', 'hero_sniper': 'shooter', 'hero_gatling': 'shooter', 'hero_flamer': 'shooter', 'hero_railgun': 'shooter',
    'boss_farm': 'humanoid', 'boss_highway': 'humanoid', 'boss_port': 'humanoid', 'boss_chem': 'humanoid', 'boss_city': 'humanoid',
}

# 动画参数默认值（编辑器里可调）
ANIM = {
    'humanoid': dict(freq=1.4, lift=0.035, stride=0.18, legRot=6, armSwing=9, bob=0.015, sway=3, headTilt=4, lunge=0.06, armRaise=55),
    'quad':     dict(freq=3.2, lift=0.06, stride=0.2, legRot=10, armSwing=0, bob=0.03, sway=2, headTilt=6, lunge=0.1, armRaise=0),
    'winged':   dict(freq=3.0, flap=24, bob=0.04, sway=4, lunge=0.08),
    'static':   dict(recoil=0.04),
    'shooter':  dict(recoil=0.05, kick=4),
}
OVERRIDE = {
    'z_runner': dict(freq=2.6, lift=0.05, armSwing=18, sway=5),
    'z_bloater': dict(freq=0.9, bob=0.02, sway=6, armSwing=6),
    'z_shield': dict(freq=1.1, armSwing=4),
    'z_rammer': dict(freq=1.5, armSwing=5, sway=4),
    'z_toxic': dict(freq=1.2, sway=4),
    'z_spitter': dict(freq=1.2, armSwing=6, lunge=0.03, armRaise=20),
    # BOSS：步子慢而沉，身体晃得大
    'boss_farm': dict(stride=0.14, freq=0.8, lift=0.03, legRot=7, armSwing=10, bob=0.022, sway=5, lunge=0.08, armRaise=70),
    'boss_highway': dict(stride=0.14, freq=0.85, lift=0.03, legRot=6, armSwing=6, bob=0.02, sway=6, lunge=0.1, armRaise=40),
    'boss_port': dict(stride=0.14, freq=0.75, lift=0.03, legRot=6, armSwing=12, bob=0.024, sway=7, lunge=0.07, armRaise=60),
    'boss_chem': dict(stride=0.14, freq=0.85, lift=0.03, legRot=7, armSwing=8, bob=0.02, sway=5, lunge=0.06, armRaise=50),
    'boss_city': dict(stride=0.14, freq=0.9, lift=0.035, legRot=8, armSwing=12, bob=0.02, sway=4, lunge=0.1, armRaise=75),
}


def runs(row, minlen):
    """一行里连续不透明的段 [(x0, x1)]。"""
    xs = np.nonzero(row)[0]
    if len(xs) == 0:
        return []
    parts = np.split(xs, np.nonzero(np.diff(xs) > 1)[0] + 1)
    return [(int(p[0]), int(p[-1])) for p in parts if len(p) >= minlen]


def estimate(name, kind):
    im = Image.open(ASSETS / f'{name}.webp').convert('RGBA')
    a = np.asarray(im)[..., 3] > 80
    H, W = a.shape
    draw = next((it.get('draw') for it in MANIFEST['items'] if it['id'] == name), None) or 90
    r = dict(type=kind, img=f'assets/{name}.webp', w=W, h=H, draw=draw, anim=dict(ANIM[kind], **OVERRIDE.get(name, {})))
    if kind == 'shooter':
        # 英雄：按人形估计出胯线，上半身（含枪）和腿两块；腰是转动中心
        h = estimate(name, 'humanoid')
        r['cut'] = dict(neck=0, hip=h['cut']['hip'], sh=0, armBot=0, tx0=0, tx1=1, split=h['cut']['split'])
        mz = estimate(name, 'static')['pivot']['muzzle']
        r['pivot'] = dict(waist=[h['cut']['split'], h['cut']['hip']], muzzle=mz)
        return r
    if kind == 'static':
        r['cut'] = dict(neck=0, hip=1, sh=0, armBot=0, tx0=0, tx1=1, split=0.5)
        # 枪口：最上面几行里最靠右的不透明像素（英雄举枪朝上），编辑器里拖「枪口」点微调
        ys = np.nonzero(a.any(axis=1))[0]
        y0 = int(ys.min()) if len(ys) else 0
        band = a[y0:y0 + max(2, int(H * 0.03))]
        xs = np.nonzero(band.any(axis=0))[0]
        r['pivot'] = dict(muzzle=[round(float(xs.max()) / W, 3) if len(xs) else 0.5, round(y0 / H, 3)])
        return r
    if kind == 'winged':
        # 身体 = 下半部分（爪子、躯干）占的列，翅膀在上半部分两侧
        low = a[int(H * 0.6):].any(axis=0)
        xs = np.nonzero(low[int(W * 0.25):int(W * 0.75)])[0] + int(W * 0.25)
        x0, x1 = (int(xs.min()), int(xs.max())) if len(xs) else (int(W * 0.4), int(W * 0.6))
        x0, x1 = max(0, x0 - int(W * 0.02)), min(W, x1 + int(W * 0.02))
        ys = np.nonzero(a[:, max(0, x0 - 2):x0 + 2].any(axis=1))[0]
        wy = float(ys.min() + (ys.max() - ys.min()) * 0.3) / H if len(ys) else 0.3
        r['cut'] = dict(neck=0, hip=1, sh=0, armBot=1, tx0=round(x0 / W, 3), tx1=round(x1 / W, 3), split=0.5)
        r['pivot'] = dict(armL=[round(x0 / W, 3), round(wy, 3)], armR=[round(x1 / W, 3), round(wy, 3)])
        return r

    minlen = max(2, int(W * 0.04))
    # 胯：从下往上找两腿分开的最高一行
    crotch = None
    gaps = []
    for y in range(int(H * 0.96), int(H * 0.4), -1):
        rr = runs(a[y], minlen)
        if len(rr) >= 2:
            # 取离中线最近的那个缝
            best = min(((rr[i][1] + rr[i + 1][0]) / 2 for i in range(len(rr) - 1)), key=lambda g: abs(g - W / 2))
            if abs(best - W / 2) < W * 0.2:
                crotch = y
                gaps.append(best)
                continue
        if crotch is not None and crotch - y > H * 0.03:
            break
    if crotch is None:
        crotch, split = int(H * 0.6), W / 2
    else:
        split = float(np.median(gaps))
    hip = crotch - H * (0.06 if kind == 'humanoid' else 0.05)

    # 躯干宽度：胯下一点两条腿的外侧
    yl = min(H - 1, int(crotch + H * 0.03))
    rr = runs(a[yl], minlen)
    left = [g for g in rr if g[1] < split]
    right = [g for g in rr if g[0] > split]
    tx0 = left[-1][0] if left else W * 0.3
    tx1 = right[0][1] if right else W * 0.7
    tx0, tx1 = max(0, tx0 - W * 0.03), min(W, tx1 + W * 0.03)

    # 脖子：头和肩之间行宽最小处
    widths = a.sum(axis=1).astype(float)
    k = max(1, H // 40)
    sm = np.convolve(widths, np.ones(k) / k, mode='same')
    lo, hi = (0.18, 0.3) if kind == 'humanoid' else (0.36, 0.5)
    seg = sm[int(H * lo):int(H * hi)]
    neck = int(H * lo) + int(np.argmin(seg)) if len(seg) else int(H * 0.2)
    xs = np.nonzero(a[neck])[0]
    ncx = float(xs.mean()) if len(xs) else W / 2

    sh = neck + H * 0.02
    armBot = min(H * 0.95, hip + H * 0.14)
    if kind == 'quad':
        tx0, tx1 = 0, W   # 狗没有手臂
    r['cut'] = dict(neck=round(neck / H, 3), hip=round(hip / H, 3), sh=round(sh / H, 3), armBot=round(armBot / H, 3),
                    tx0=round(tx0 / W, 3), tx1=round(tx1 / W, 3), split=round(split / W, 3))
    pv = dict(head=[round(ncx / W, 3), round(neck / H, 3)],
              legL=[round((tx0 + split) / 2 / W, 3), round(hip / H, 3)],
              legR=[round((split + tx1) / 2 / W, 3), round(hip / H, 3)])
    if kind == 'humanoid':
        pv['armL'] = [round((tx0 + W * 0.03) / W, 3), round((sh + H * 0.04) / H, 3)]
        pv['armR'] = [round((tx1 - W * 0.03) / W, 3), round((sh + H * 0.04) / H, 3)]
    r['pivot'] = pv
    return r


def load_existing():
    if not OUT.exists():
        return {}
    m = re.search(r'=\s*(\{.*\})\s*;?\s*$', OUT.read_text(encoding='utf-8'), re.S)
    return json.loads(m.group(1)) if m else {}


def write(rigs):
    OUT.write_text('// 角色切件和动画参数。用 rig-editor.html 调整后导出覆盖本文件。\n'
                   'window.ZD_RIGS = ' + json.dumps(rigs, ensure_ascii=False, indent=1) + ';\n', encoding='utf-8')


def check_image(rigs, path):
    tiles = []
    for name, r in rigs.items():
        im = Image.open(ROOT / r['img']).convert('RGBA')
        s = 2
        im = im.resize((im.width * s, im.height * s), Image.NEAREST)
        bg = Image.new('RGBA', im.size, (60, 64, 70, 255))
        bg.alpha_composite(im)
        d = ImageDraw.Draw(bg)
        W, H = im.size
        c = r['cut']
        for key, col in (('neck', (255, 220, 0)), ('hip', (0, 220, 255)), ('sh', (255, 120, 0)), ('armBot', (255, 120, 0))):
            if 0 < c[key] < 1:
                d.line([(0, c[key] * H), (W, c[key] * H)], fill=col, width=1)
        for key in ('tx0', 'tx1'):
            if 0 < c[key] < 1:
                d.line([(c[key] * W, c['sh'] * H), (c[key] * W, c['armBot'] * H)], fill=(255, 80, 200), width=1)
        if 0 < c['hip'] < 1:
            d.line([(c['split'] * W, c['hip'] * H), (c['split'] * W, H)], fill=(0, 255, 120), width=1)
        for p in r['pivot'].values():
            x, y = p[0] * W, p[1] * H
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 0, 0))
        tiles.append(bg)
    Wt = sum(t.width for t in tiles) + 8 * len(tiles)
    Ht = max(t.height for t in tiles)
    sheet = Image.new('RGB', (Wt, Ht), (30, 30, 30))
    x = 0
    for t in tiles:
        sheet.paste(t.convert('RGB'), (x, 0))
        x += t.width + 8
    sheet.save(path, quality=90)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--check')
    a = ap.parse_args()
    rigs = {} if a.force else load_existing()
    for name, kind in CHARS.items():
        if name not in rigs and (ASSETS / f'{name}.webp').exists():
            rigs[name] = estimate(name, kind)
            print('估计', name, rigs[name]['cut'])
    write(rigs)
    if a.check:
        check_image(rigs, a.check)
    print(f'写入 {OUT.relative_to(ROOT)}：{len(rigs)} 个角色')


if __name__ == '__main__':
    main()

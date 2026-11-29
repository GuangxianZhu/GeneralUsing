"""把得意黑按游戏里用到的字裁成小字体：fonts/dy.woff2
用法：python tools/font_subset.py <SmileySans-Oblique.ttf>
依赖：pip install fonttools brotli
字表：js/*.js、index.html 里出现的全部字符 + ASCII + 常用标点。加了新文字后重跑。
"""
import sys, glob
from pathlib import Path
from fontTools import subset

ROOT = Path(__file__).resolve().parent.parent
chars = set(chr(c) for c in range(0x20, 0x7f))
chars |= set('，。、：；！？（）《》「」“”‘’…—·★☆×％＋－／')
for f in list(glob.glob(str(ROOT / 'js' / '*.js'))) + [str(ROOT / 'index.html')]:
    chars |= set(Path(f).read_text(encoding='utf-8'))
chars = {c for c in chars if c.isprintable()}
opts = subset.Options()
opts.flavor = 'woff2'
opts.layout_features = ['*']
font = subset.load_font(sys.argv[1], opts)
sub = subset.Subsetter(opts)
sub.populate(text=''.join(sorted(chars)))
sub.subset(font)
out = ROOT / 'fonts' / 'dy.woff2'
subset.save_font(font, str(out), opts)
print(f'{out.relative_to(ROOT)}：{len(chars)} 个字符，{out.stat().st_size // 1024} KB')

# 量每个音效的响度，算音量倍率：python3 tools/audio_levels.py [--write]
# 响度 = 50ms 窗口最大 RMS（滤掉 150Hz 以下）× 倍率；新声音（倍率写 1 的）按同类老声音的中位数定倍率
# --write：把算好的倍率写回 js/audio.js（只改倍率为 1 的条目）
import sys, re, json, pathlib, statistics
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'js' / 'audio.js'
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    pg = b.new_page()
    pg.set_content('<html><body></body></html>')
    pg.add_script_tag(path=str(SRC))
    names = pg.evaluate('ZD_AUDIO._names()')
    res = {}
    for n in names:
        k = 4 if n == 'box_open' else 1
        r = pg.evaluate(f'ZD_AUDIO._measure({json.dumps(n)}, {k})')
        res[n] = r
    b.close()

old = {n: r['rms'] * r['mul'] for n, r in res.items() if r['mul'] != 1}
target = statistics.median(old.values())
print(f'老声音响度中位数 {target:.4f}')
new = {}
for n, r in sorted(res.items()):
    loud = r['rms'] * r['mul']
    flag = ''
    if r['mul'] == 1:
        m = target / max(r['rms'], 1e-6)
        new[n] = round(m, 1)
        flag = f'  → 倍率 {new[n]}'
    print(f'{n:14s} rms {r["rms"]:.4f} 峰 {r["peak"]:.3f} ×{r["mul"]:<5} = {loud:.4f}{flag}')
if '--write' in sys.argv and new:
    s = SRC.read_text(encoding='utf-8')
    for n, m in new.items():
        s, c = re.subn(r'(\n    %s: \[[\d.]+, )1(, )' % re.escape(n), r'\g<1>%s\2' % m, s)
        if not c: print('没改到', n)
    SRC.write_text(s, encoding='utf-8')
    print('已写回', len(new), '项')

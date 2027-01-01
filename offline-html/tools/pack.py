#!/usr/bin/env python3
"""把 HTML-classroom 和本仓库的网页打成一个项目一个文件的离线版。

用法：python3 tools/pack.py [HTML-classroom 的路径] [--only 01,13]
"""
import argparse, base64, glob, gzip, hashlib, html, json, os, pickle, re, sys, tempfile, zipfile
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codec

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
ONLINE = 'https://guangxianzhu.github.io/HTML-classroom/'
CACHE = os.path.join(tempfile.gettempdir(), 'offline-html-cache')
B64 = re.compile(r'[A-Za-z0-9+/]{8000,}={0,2}')
ZIP = '全部离线网页.zip'
SECRET = re.compile(rb'sk-ant-[a-z0-9]+-[\w-]{20,}|sk-(?:proj-)?[A-Za-z0-9]{40,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}'
                    rb'|AIza[\w-]{35}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----')


def check(data, where):
    """压缩后密钥扫描就看不见内容了，所以在压缩前查"""
    if SECRET.search(data):
        sys.exit('%s 里疑似有密钥，已停止打包' % where)


def rd(p):
    with open(p, encoding='utf8') as f:
        return f.read()


def pack(data):
    """带缓存的 codec.pack，改一个项目不用全部重压"""
    os.makedirs(CACHE, exist_ok=True)
    key = hashlib.sha1(rd(os.path.join(HERE, 'codec.py')).encode() + data).hexdigest()
    p = os.path.join(CACHE, key)
    if os.path.exists(p):
        with open(p, 'rb') as f:
            return pickle.load(f)
    r = codec.pack(data)
    with open(p + '.tmp%d' % os.getpid(), 'wb') as f:
        pickle.dump(r, f)
    os.replace(f.name, p)
    return r


class Payload:
    def __init__(self):
        self.items, self.seen = [], {}

    def add(self, data):
        k = hashlib.sha1(data).digest()
        if k not in self.seen:
            check(gzip.decompress(data) if data[:2] == b'\x1f\x8b' else data, '模型数据')
            self.seen[k] = len(self.items)
            self.items.append(pack(data))
        return self.seen[k]


def slim(s, pl):
    """大块 base64 换成 __blob64__(i)，去掉联网字体，重复图片只留一份"""
    s = re.sub(r'<link\b[^>]*https://fonts\.(?:googleapis|gstatic)\.com[^>]*>\s*', '', s)
    out, e = [], 0
    for m in B64.finditer(s):
        a, b = m.span()
        l, r = s[a - 1], s[b:b + 1]
        if not (l == r and l in '"\'`' or l == '>' and r == '<'):
            continue
        t = m[0].rstrip('=')
        d = base64.b64decode(t + '=' * (-len(t) % 4))
        if d[:4] not in (b'RIFF', b'\x89PNG', b'wOF2') and d[:2] != b'\xff\xd8':
            p = pl.add(d)
            if l == '>':
                c = s.index('>', b) + 1
                out += [s[e:a], s[b:c], '<script>__fill__(%d)</script>' % p]
                e = c
            else:
                out += [s[e:a - 1], '__blob64__(%d)' % p]
                e = b + 1
    s = ''.join(out) + s[e:]
    seen, dup = {}, 0

    def img(m):
        nonlocal dup
        if m[1] in seen:
            dup += 1
            return '<img data-c="%d"' % seen[m[1]]
        seen[m[1]] = len(seen)
        return '<img data-d="%d" src="%s"' % (seen[m[1]], m[1])
    t = re.sub(r'<img src="(data:image/[^"]{4000,})"', img, s)
    if dup:
        js = ("<script>document.querySelectorAll('[data-c]').forEach(function(e){"
              "e.src=document.querySelector('[data-d=\"'+e.dataset.c+'\"]').src})</script>")
        i = t.rfind('</body>')
        s = t[:i] + js + t[i:] if i >= 0 else t + js
    return s


def inject(s, js):
    i = s.index('<script')
    return s[:i] + '<script>' + js + '</script>' + s[i:]


def decoder(pl):
    # 几 MB 的 base64 里会碰巧出现密钥的开头字母，被扫描工具误报。中间加个空格，atob 会忽略它
    items = [[re.sub('AIza|AKIA', lambda m: m[0][:2] + ' ' + m[0][2:], p[0])] + list(p[1:]) for p in pl.items]
    return rd(os.path.join(HERE, 'decode.js')).replace('__PAYLOAD__', json.dumps(items, separators=(',', ':')))


def build(num, name, pats, src):
    root = OUT if pats[0].startswith('../') else os.path.join(src, name)
    files = []
    for p in pats:
        files += sorted(glob.glob(os.path.join(root, p)))
    assert files, name
    for f in files:
        check(B64.sub('', rd(f)).encode(), f)     # 长串 base64 在 Payload.add 里解码后再查
    pl, raw = Payload(), sum(os.path.getsize(f) for f in files)
    if len(files) == 1:
        t = rd(files[0])
        title = re.search(r'<title>(.*?)</title>', t, re.S)[1]
        t = slim(t, pl).replace('href="../"', 'href="%s"' % ONLINE)
        if pl.items:
            t = inject(t, decoder(pl))
    else:
        rel = [os.path.relpath(f, root).replace(os.sep, '/') for f in files]
        pl.items.append(None)
        frame = rd(os.path.join(HERE, 'frame.js'))
        pages = []
        for f in files:
            s = slim(rd(f), pl)
            s = s.replace('../../液体调压阀/index.html', '10-液体调压阀.html').replace('../液体调压阀/index.html', '10-液体调压阀.html')
            pages.append(inject(s, frame).encode())
        title = re.search(r'<title>(.*?)</title>', rd(files[0]), re.S)[1]
        pl.items[0] = pack(b''.join(pages))
        t = rd(os.path.join(HERE, 'shell.html'))
        for k, v in (('__TITLE__', title), ('__NAMES__', json.dumps(rel, ensure_ascii=False)),
                     ('__SIZES__', json.dumps([len(p) for p in pages])), ('__DECODE__', decoder(pl))):
            t = t.replace(k, v, 1)
    out = '%s-%s.html' % (num, name)
    with open(os.path.join(OUT, out), 'w', encoding='utf8', newline='\n') as f:
        f.write(t)
    return dict(num=num, name=name, file=out, title=html.unescape(title.strip()), pages=len(files), raw=raw, size=len(t.encode()))


def write_sw(files):
    """每个文件一个版本号，手机上只重存改过的"""
    vers = {}
    for f in files:
        with open(os.path.join(OUT, f), 'rb') as h:
            vers[f] = hashlib.sha256(h.read()).hexdigest()[:10]
    with open(os.path.join(OUT, 'sw.js'), 'w', encoding='utf8', newline='\n') as f:
        f.write(rd(os.path.join(HERE, 'sw.js')).replace('__FILES__', json.dumps(vers, ensure_ascii=False, indent=1)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src', nargs='?', default=os.path.join(OUT, '..', '..', 'HTML-classroom'))
    ap.add_argument('--only', default='')
    ap.add_argument('--catalog', action='store_true', help='只按已有网页重新生成 index.html 和 sw.js')
    a = ap.parse_args()
    groups = json.loads(rd(os.path.join(HERE, 'projects.json')))
    jobs = [(i[0], i[1], i[2] if len(i) > 2 else ['index.html']) for g in groups for i in g['items']]
    only = set(filter(None, a.only.split(',')))
    res = {}
    if a.catalog:
        for num, name, _ in jobs:
            f = '%s-%s.html' % (num, name)
            p = os.path.join(OUT, f)
            txt = rd(p)
            m = re.search(r'var names = (\[[^\n]+\]), sizes = ', txt)
            pages = len(json.loads(m[1])) if m else 1
            sz = os.path.getsize(p)
            res[num] = dict(num=num, name=name, file=f, pages=pages, raw=sz, size=sz)
    else:
        with ProcessPoolExecutor(2) as ex:
            fs = [ex.submit(build, *j, a.src) for j in jobs if not only or j[0] in only]
            for f in fs:
                r = f.result()
                res[r['num']] = r
                print('%s %s  %d 页  %.2f -> %.2f MB' % (r['num'], r['name'], r['pages'], r['raw'] / 1e6, r['size'] / 1e6), flush=True)
        if only:
            return
    rows = []
    for g in groups:
        rows.append('<h2>%s</h2>' % g['group'])
        for i in g['items']:
            r = res[i[0]]
            rows.append('<div class="r"><a class="t" href="{0}"><b>{1}</b><span>{2}<small>{3:.1f} MB{4}</small></span></a>'
                        '<a class="d" href="{0}" download="{0}">下载</a></div>'.format(
                            html.escape(r['file']), r['num'], html.escape(r['name']), max(r['size'] / 1e6, .1),
                            '，%d 页合一' % r['pages'] if r['pages'] > 1 else ''))
    files = [res[j[0]]['file'] for j in jobs]
    if not a.catalog:
        with zipfile.ZipFile(os.path.join(OUT, ZIP), 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in files:                      # 固定时间戳，内容没变时压缩包也不变
                zi = zipfile.ZipInfo('离线网页/' + f, (2026, 1, 1, 0, 0, 0))
                zi.compress_type, zi.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                with open(os.path.join(OUT, f), 'rb') as h:
                    z.writestr(zi, h.read())
    zs = os.path.getsize(os.path.join(OUT, ZIP))
    t = rd(os.path.join(HERE, 'catalog.html'))
    for k, v in (('__ROWS__', '\n'.join(rows)), ('__COUNT__', str(len(files))),
                 ('__ZIP__', ZIP), ('__ZIPMB__', '%.0f' % (zs / 1e6)), ('__TOTAL__', '%.0f' % (sum(r['size'] for r in res.values()) / 1e6))):
        t = t.replace(k, v)
    with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf8', newline='\n') as f:
        f.write(t)
    write_sw(files)
    if a.catalog:
        print('已更新目录页和 sw.js（%d 个项目，zip %.1f MB）' % (len(files), zs / 1e6))
    else:
        print('合计 %.1f -> %.1f MB，zip %.1f MB' % (sum(r['raw'] for r in res.values()) / 1e6, sum(r['size'] for r in res.values()) / 1e6, zs / 1e6))


if __name__ == '__main__':
    main()

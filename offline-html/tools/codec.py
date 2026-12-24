"""无损压缩：可逆的字节重排 + LZMA。网页里由 decode.js 还原，逐字节一致。"""
import base64, gzip, json, lzma, struct, zlib
import numpy as np

COMP = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
NUM = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
DT = {1: 'u1', 2: '<u2', 4: '<u4'}
CHUNK = 96 * 1024


def lz(b, lc=3, lp=0, pb=2):
    return lzma.compress(b, lzma.FORMAT_RAW, filters=[{
        'id': lzma.FILTER_LZMA1, 'preset': 9 | lzma.PRESET_EXTREME,
        'dict_size': 1 << 26, 'lc': lc, 'lp': lp, 'pb': pb}])


def fwd(b, w, st, mode):
    """mode 第 0 位：和上一个元素做差；第 1 位：同一字节位置的排到一起"""
    a = np.frombuffer(b, DT[w]).reshape(-1, st // w)
    if mode & 1:
        x = a.copy()
        x[1:] = a[1:] - a[:-1]
        a = x
    if mode & 2:
        return np.frombuffer(a.tobytes(), 'u1').reshape(-1, st).T.tobytes()
    return a.tobytes()


def glb_segs(d):
    """GLB 里每个顶点/索引数组的 (起点, 长度, 字长, 步长)"""
    if d[:4] != b'glTF':
        return []
    n = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20:20 + n])
    if 'EXT_meshopt_compression' in j.get('extensionsUsed', []):
        return []
    base, out = 28 + n, set()
    for a in j['accessors']:
        if 'bufferView' not in a:
            continue
        v = j['bufferViews'][a['bufferView']]
        w = COMP[a['componentType']]
        el = w * NUM[a['type']]
        st, vo = v.get('byteStride') or el, base + v.get('byteOffset', 0)
        if st != el:
            out.add((vo, v['byteLength'] // st * st, w, st))
        else:
            out.add((vo + a.get('byteOffset', 0), el * a['count'], w, el))
    r, e = [], 0
    for s in sorted(out):
        if s[0] >= e and s[1] >= s[3] * 4 and s[0] + s[1] <= len(d):
            r.append(s)
            e = s[0] + s[1]
    return r


def auto_segs(d):
    """不认识的二进制：分块试几种步长，按 zlib 估出来的大小挑"""
    r = []
    for o in range(0, len(d), CHUNK):
        c = d[o:o + CHUNK]
        best = (len(zlib.compress(c, 4)) * .97, 1, 1, 0)
        for w, st in ((1, 1), (1, 3), (1, 4), (2, 2), (2, 4), (2, 6), (2, 8), (4, 4), (4, 8), (4, 12), (4, 16)):
            m = c[:len(c) // st * st]
            for mode in ((1, 2, 3) if st > 1 else (1,)):
                k = len(zlib.compress(fwd(m, w, st, mode), 4))
                if k < best[0]:
                    best = (k, w, st, mode)
        _, w, st, mode = best
        n = len(c) // st * st
        if mode:
            if r and r[-1][2:] == [w, st, mode] and r[-1][0] + r[-1][1] == o:
                r[-1][1] += n
            else:
                r.append([o, n, w, st, mode])
    return r


def apply(d, segs):
    o = bytearray(d)
    for a, n, w, st, mode in segs:
        o[a:a + n] = fwd(d[a:a + n], w, st, mode)
    return bytes(o)


def pack(d):
    """-> 给 decode.js 用的数组 [base64, 原长, lc, lp, pb, 是否 gzip, 段表]"""
    gz = int(d[:2] == b'\x1f\x8b')
    if gz:
        d = gzip.decompress(d)
    cand = [([], 3, 0, 2), ([], 0, 2, 2)]
    s = glb_segs(d)
    if s:
        cand += [([[*x, 1 if x[2] == x[3] else 2] for x in s], 3, 0, 2),
                 ([[*x, 3] for x in s], 3, 0, 2)]
    elif d[:4] != b'glTF':
        a = auto_segs(d)
        if a:
            cand += [(a, 3, 0, 2)]
    best = None
    for segs, lc, lp, pb in cand:
        z = lz(apply(d, segs), lc, lp, pb)
        if best is None or len(z) + len(segs) * 6 < best[0]:
            best = (len(z) + len(segs) * 6, z, segs, lc, lp, pb)
    _, z, segs, lc, lp, pb = best
    flat, e = [], 0
    for a, n, w, st, mode in segs:      # 起点存成和上一段末尾的间隔，数字更短
        flat += [a - e, n, w, st, mode]
        e = a + n
    return [base64.b64encode(z).decode().rstrip('='), len(d), lc, lp, pb, gz, flat]

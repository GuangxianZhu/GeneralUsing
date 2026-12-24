// 还原 codec.py 压过的数据。__blob64__(i) 返回和原网页里一样的 base64 字符串。
(function (P) {
  function lzma(src, size, lc, lp, pb) {
    var out = new Uint8Array(size), pos = 0, ip = 5, range = -1 >>> 0, code = 0, i;
    for (i = 1; i < 5; i++) code = (code << 8 | src[i]) >>> 0;
    function probs(n) { var a = new Uint16Array(n); a.fill(1024); return a; }
    var lit = probs(0x300 << (lc + lp)), isMatch = probs(192), isRep = probs(12), g0 = probs(12), g1 = probs(12), g2 = probs(12),
      rep0Long = probs(192), slot = probs(256), spec = probs(128), align = probs(16),
      lenC = probs(2), lenL = probs(128), lenM = probs(128), lenH = probs(256),
      repC = probs(2), repL = probs(128), repM = probs(128), repH = probs(256);
    var state = 0, r0 = 0, r1 = 0, r2 = 0, r3 = 0, pbm = (1 << pb) - 1, lpm = (1 << lp) - 1;
    function bit(p, k) {
      var v = p[k], b = (range >>> 11) * v;
      if (code < b) { range = b; p[k] = v + (2048 - v >> 5); v = 0; }
      else { range = range - b >>> 0; code = code - b >>> 0; p[k] = v - (v >> 5); v = 1; }
      if (range < 16777216) { range = range << 8 >>> 0; code = (code << 8 | src[ip++]) >>> 0; }
      return v;
    }
    function tree(p, off, n) { var m = 1, k = n; while (k--) m = m << 1 | bit(p, off + m); return m - (1 << n); }
    function rtree(p, off, n) { var m = 1, s = 0, k, b; for (k = 0; k < n; k++) { b = bit(p, off + m); m = m << 1 | b; s |= b << k; } return s; }
    function len(c, l, m, h, ps) {
      if (!bit(c, 0)) return 2 + tree(l, ps << 3, 3);
      if (!bit(c, 1)) return 10 + tree(m, ps << 3, 3);
      return 18 + tree(h, 0, 8);
    }
    while (pos < size) {
      var ps = pos & pbm, n;
      if (!bit(isMatch, (state << 4) + ps)) {
        var base = 0x300 * (((pos & lpm) << lc) + ((pos ? out[pos - 1] : 0) >> 8 - lc)), sym = 1;
        if (state >= 7) {
          var mb = out[pos - r0 - 1];
          do { var x = mb >> 7 & 1; mb <<= 1; var b = bit(lit, base + (1 + x << 8) + sym); sym = sym << 1 | b; if (x !== b) break; } while (sym < 256);
        }
        while (sym < 256) sym = sym << 1 | bit(lit, base + sym);
        out[pos++] = sym;
        state = state < 4 ? 0 : state < 10 ? state - 3 : state - 6;
        continue;
      }
      if (bit(isRep, state)) {
        if (!bit(g0, state)) {
          if (!bit(rep0Long, (state << 4) + ps)) { state = state < 7 ? 9 : 11; out[pos] = out[pos - r0 - 1]; pos++; continue; }
        } else {
          var d;
          if (!bit(g1, state)) d = r1; else { if (!bit(g2, state)) d = r2; else { d = r3; r3 = r2; } r2 = r1; }
          r1 = r0; r0 = d;
        }
        n = len(repC, repL, repM, repH, ps); state = state < 7 ? 8 : 11;
      } else {
        r3 = r2; r2 = r1; r1 = r0;
        n = len(lenC, lenL, lenM, lenH, ps); state = state < 7 ? 7 : 10;
        var s = tree(slot, (n < 6 ? n - 2 : 3) << 6, 6);
        if (s < 4) r0 = s;
        else {
          var nb = (s >> 1) - 1; r0 = (2 | s & 1) << nb;
          if (s < 14) r0 += rtree(spec, r0 - s, nb);
          else {
            var q = 0, k = nb - 4;
            while (k--) { range >>>= 1; if (code >= range) { code = code - range >>> 0; q = q << 1 | 1; } else q <<= 1; if (range < 16777216) { range = range << 8 >>> 0; code = (code << 8 | src[ip++]) >>> 0; } }
            r0 = (r0 + (q << 4) >>> 0) + rtree(align, 0, 4);
          }
        }
      }
      var from = pos - r0 - 1, end = Math.min(pos + n, size);
      while (pos < end) out[pos++] = out[from++];
    }
    return out;
  }
  function unfilter(d, S) {
    for (var i = 0, o = 0; i < S.length; i += 5) {
      o += S[i]; var n = S[i + 1], w = S[i + 2], st = S[i + 3], mode = S[i + 4], a = d.slice(o, o + n), j, k, c;
      if (mode & 2) { var t = a, m = n / st; a = new Uint8Array(n); for (k = 0, c = 0; k < st; k++) for (j = k; j < n; j += st) a[j] = t[c++]; }
      if (mode & 1) { var v = w === 1 ? a : w === 2 ? new Uint16Array(a.buffer) : new Uint32Array(a.buffer), e = st / w; for (j = e; j < v.length; j++) v[j] += v[j - e]; }
      d.set(a, o); o += n;
    }
    return d;
  }
  // 原数据是 gzip 的，套一层“不压缩的 gzip”，网页原来的解压代码照常能读
  function gzip(d) {
    var T = new Uint32Array(256), c, i, k, n = Math.ceil(d.length / 65535) || 1, o = new Uint8Array(18 + n * 5 + d.length), p = 10;
    for (i = 0; i < 256; i++) { c = i; for (k = 0; k < 8; k++) c = c & 1 ? c >>> 1 ^ 0xEDB88320 : c >>> 1; T[i] = c; }
    o.set([31, 139, 8, 0, 0, 0, 0, 0, 0, 255]);
    for (i = 0; i < n; i++) { var s = d.subarray(i * 65535, (i + 1) * 65535), l = s.length; o.set([i === n - 1 ? 1 : 0, l & 255, l >> 8, ~l & 255, ~l >> 8 & 255], p); o.set(s, p + 5); p += 5 + l; }
    for (c = -1, i = 0; i < d.length; i++) c = T[(c ^ d[i]) & 255] ^ c >>> 8;
    new DataView(o.buffer).setUint32(p, ~c >>> 0, true); new DataView(o.buffer).setUint32(p + 4, d.length, true);
    return o;
  }
  function bytes(i) {
    var p = P[i], s = atob(p[0]), a = new Uint8Array(s.length + 8), j;
    for (j = 0; j < s.length; j++) a[j] = s.charCodeAt(j);
    return unfilter(lzma(a, p[1], p[2], p[3], p[4]), p[6]);
  }
  window.__bytes__ = bytes;
  window.__blob64__ = function (i) {
    var d = bytes(i), r = [], j; if (P[i][5]) d = gzip(d);
    for (j = 0; j < d.length; j += 24573) r.push(btoa(String.fromCharCode.apply(null, d.subarray(j, j + 24573))));
    return r.join('');
  };
  window.__fill__ = function (i) { document.currentScript.previousElementSibling.textContent = window.__blob64__(i); };
})(__PAYLOAD__);

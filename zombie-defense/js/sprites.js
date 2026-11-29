// 贴图加载：按 assets/index.js 的清单加载 WebP，提供取图、染色副本、角色切件缓存。
// 没加载完或没有这张图时返回 null，调用方退回几何画法。
(function (root) {
  'use strict';
  const LIST = root.ZD_ASSETS || {};
  const imgs = {};
  let total = 0, done = 0;

  function load() {   // 引入脚本时自动开始加载
    for (const id in LIST) {
      const n = Math.abs(LIST[id]), multi = LIST[id] < 0;
      imgs[id] = [];
      for (let k = 1; k <= n; k++) {
        const im = new Image();
        im.decoding = 'async';
        im.onload = () => { im._ok = true; done++; };
        im.onerror = () => { done++; };
        im.src = 'assets/' + (multi ? `${id}_${k}` : id) + '.webp';
        imgs[id].push(im);
        total++;
      }
    }
  }

  // 第 k 张（超出张数就取模）；没加载好返回 null
  function img(id, k) {
    const a = imgs[id];
    if (!a || !a.length) return null;
    const im = a[((k | 0) % a.length + a.length) % a.length];
    return im._ok ? im : null;
  }
  function count(id) { const a = imgs[id]; return a ? a.length : 0; }
  function has(id) { return !!LIST[id]; }

  function canvasOf(w, h) {
    const c = document.createElement('canvas');
    c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h));
    return c;
  }

  // 染色副本：形状不变，颜色按 amount 往 color 靠
  const tintCache = {};
  function tinted(id, k, color, amount) {
    const key = id + '|' + (k | 0) + '|' + color + '|' + amount;
    if (tintCache[key]) return tintCache[key];
    const im = img(id, k);
    if (!im) return null;
    const c = canvasOf(im.naturalWidth, im.naturalHeight), x = c.getContext('2d');
    x.drawImage(im, 0, 0);
    x.globalCompositeOperation = 'source-atop';
    x.globalAlpha = amount; x.fillStyle = color; x.fillRect(0, 0, c.width, c.height);
    return (tintCache[key] = c);
  }

  // 角色切件：rigs.js 里的定义 + 图片（可选染色）→ ZD_RIG.build 的结果，缓存
  const rigCache = {};
  function rig(id, tint) {
    const key = tint ? id + '|' + tint.join(',') : id;
    if (key in rigCache) return rigCache[key];
    const def = (root.ZD_RIGS || {})[id];
    const src = tint ? tinted(id, 0, tint[0], tint[1]) : img(id, 0);
    if (!def || !src || !root.ZD_RIG) return null;   // 没加载完：下次再试
    const b = root.ZD_RIG.build(def, src);
    b.src = src;
    return (rigCache[key] = b);
  }

  load();
  root.ZD_ART = { img, count, has, tinted, rig, canvasOf, get progress() { return total ? done / total : 1; } };
})(window);

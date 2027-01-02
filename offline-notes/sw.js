// 存过的页面断网也能打开。每个文件按内容记版本，更新时只换改过的那几个，其余留着
// 改过的文件联网打开才换新；没网或 4 秒没响应，先看存着的旧版
const C = 'offline-notes', FILES = {
 "01-28nm训练卡、国产光刻机和禁令之后.html": "b0a5dede5b",
 "02-中美AI、芯片和国力差距.html": "89f72bfb4e",
 "03-中国AI向华为芯片集结.html": "902e5ab45e",
 "04-国产DUV光刻机现状.html": "1b735683e4",
 "05-用AI研发EUV光刻机-详细版.html": "b5ef6e0dd8",
 "06-用AI研发EUV光刻机-三分钟版.html": "74dbdaf2ba",
 "07-RTX5090里面是HBM吗.html": "b3385cf3fe",
 "08-AI为什么会顺着你说.html": "0e519436c9",
 "09-AI画图会取代机械工程师吗.html": "204b60e768",
 "10-为什么写RTL总要状态机.html": "ea46d251ea",
 "11-iOS限制帧速率会不会变慢.html": "d5d4e814da",
 "12-PuraXView对比iPhone14ProMax.html": "22627ac794",
 "13-智商代表着什么.html": "ac87ecec39",
 "14-图形找规律-套路和练习.html": "c398a870ee",
 "15-图形找规律-本质在考什么.html": "c331d6cf72",
 "16-长征案例研究.html": "a6d8e7df61",
 "17-辽宁中小学教育改革.html": "d1d3be6d21",
 "18-日本冷冻食品嫩肉粉合规.html": "aba966b41e",
 "19-冷冻炸鸡专利-鸡肉处理.html": "1053ba8ea9",
 "20-冷冻炸鸡专利-总报告.html": "3f787a284b",
 "21-没想过的问题怎么补-三年思维规划.html": "c81e6bfd8c",
 "22-美国能靠AI和芯片甩开中国吗.html": "87182d6fc6",
 "23-2027年AI怎么嵌进现实世界.html": "afb64eb1d9",
 "24-美区日区AppleID礼品卡订阅ChatGPT攻略.html": "ef31cd7f59",
 "25-日区AppleID礼品卡订阅ChatGPT全攻略.html": "07e85771b5",
 "26-AI时代怎么帮父母更新思维方式.html": "9367114625",
 "27-客机起飞前和降落后要做哪些检查.html": "eb3e4cdc4f"
};   // 文件名 → 内容的 sha256 前 10 位
const DIR = new URL('./', location.href).href;
const nameOf = url => {   // 目录页记成空字符串
  const f = decodeURIComponent(new URL(url).pathname.slice(new URL(DIR).pathname.length));
  return f === 'index.html' ? '' : f;
};
const verOf = req => new URL(req.url).searchParams.get('v');
const copies = async (c, f) => (await c.keys()).filter(r => nameOf(r.url) === f);

// 版本号按实际内容算，服务器给的是旧文件也不会被当成新的
async function save(c, f, res) {
  const copy = res.clone(), sum = new Uint8Array(await crypto.subtle.digest('SHA-256', await res.arrayBuffer()));
  const v = [...sum].map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 10);
  await c.put(`${DIR}${encodeURIComponent(f)}?v=${v}`, copy);
  for (const r of await copies(c, f)) if (verOf(r) !== v) await c.delete(r);
}

// 以前每次更新换一个缓存（offline-notes-版本号），把里面存过的搬过来。搬一个删一个，中断了下次接着搬
let moving;
const move = () => moving ??= (async () => {
  const c = await caches.open(C);
  for (const n of (await caches.keys()).filter(n => n.startsWith(C + '-'))) {
    const old = await caches.open(n);
    for (const r of await old.keys()) {
      const f = nameOf(r.url), res = await old.match(r);
      if (res && f in FILES && !(await copies(c, f)).length) await save(c, f, res);
      await old.delete(r);
    }
    await caches.delete(n);
  }
  for (const r of await c.keys()) { const f = nameOf(r.url); if (f && !(f in FILES)) await c.delete(r); }   // 已经下架的
})().finally(() => { moving = null; });

async function get(e, f) {
  const c = await caches.open(C), had = (await copies(c, f))[0], old = had && await c.match(had);
  if (old && f && verOf(had) === FILES[f]) return old;
  const net = fetch(DIR + encodeURIComponent(f), { cache: 'no-cache' }).then(async r => {
    if (!r.ok) return old || r;
    const saved = save(c, f, r.clone());
    if (e.request.mode === 'navigate') e.waitUntil(saved.catch(() => {}));   // 打开页面不用等存完
    else await saved;                                                       // 目录页的「存」按钮要等存完，存不下会报错
    return r;
  });
  if (!old) return net;
  e.waitUntil(net.catch(() => {}));
  return Promise.race([net, new Promise(r => setTimeout(r, 4000, old))]).catch(() => old);
}

self.addEventListener('install', e => e.waitUntil((async () => {
  const r = await fetch(DIR, { cache: 'no-cache' });
  if (!r.ok) throw new Error(r.status);
  await save(await caches.open(C), '', r);
  await self.skipWaiting();
})()));
self.addEventListener('activate', e => e.waitUntil(move().catch(() => {}).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || !u.href.startsWith(DIR)) return;
  const f = nameOf(u.href);
  if (!f || f in FILES) e.respondWith(get(e, f));
});
// 目录页问：还有哪些没存，或者存的是旧版
self.addEventListener('message', e => e.waitUntil((async () => {
  await move().catch(() => {});
  const has = new Set((await (await caches.open(C)).keys()).map(r => nameOf(r.url) + ' ' + verOf(r)));
  const all = Object.keys(FILES);
  e.ports[0].postMessage({ total: all.length, todo: all.filter(f => !has.has(f + ' ' + FILES[f])) });
})()));

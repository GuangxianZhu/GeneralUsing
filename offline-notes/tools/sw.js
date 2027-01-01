// 存过的页面断网也能打开。每个文件按内容记版本，更新时只换改过的那几个，其余留着
// 改过的文件联网打开才换新；没网或 4 秒没响应，先看存着的旧版
const C = 'offline-notes', FILES = __FILES__;   // 文件名 → 内容的 sha256 前 10 位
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

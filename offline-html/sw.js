// 存过的页面断网也能打开。每个文件按内容记版本，更新时只换改过的那几个，其余留着
// 改过的文件联网打开才换新；没网或 4 秒没响应，先看存着的旧版
const C = 'offline-html', FILES = {
 "01-单片式旋转清洗.html": "5c3d51d86a",
 "02-热磷酸槽补水控温.html": "44dea4ee7b",
 "03-双槽控制设计入门.html": "8b09e50f2e",
 "04-干法刻蚀机.html": "acb33a3e45",
 "05-半导体湿法设备的泵.html": "4f20d6fa7b",
 "06-湿法设备流量计.html": "9598ffb596",
 "07-超声波流量计参数实验室.html": "5075313ed3",
 "08-湿法浓度计原理.html": "5bfa4536a5",
 "09-湿法温调器原理.html": "5a0a6fb21f",
 "10-液体调压阀.html": "124280a3f0",
 "11-气体调压阀.html": "114dc79a82",
 "12-无尘室空气过滤.html": "712ab38442",
 "13-汽车模拟器.html": "4450adcea6",
 "14-飞度混动原理.html": "2fbd49a6dd",
 "15-飞度动力总成拆解.html": "624904eebd",
 "16-软件定义汽车.html": "feedf0747c",
 "17-双叉臂前悬架.html": "6b67488fac",
 "18-踏板摩托车动力系统.html": "5c75d1e361",
 "19-电动车电机调速.html": "c827d9f68b",
 "20-电流怎么转动磁场.html": "376bdac6c7",
 "21-陀飞轮机械表.html": "25725202c6",
 "22-圆甲变形机器人.html": "4df526b0b9",
 "23-车钻铣三合一机床.html": "882bba5745",
 "24-行星锥盘无级变速器.html": "d9894f1a42",
 "25-立体车库原理.html": "bf38f3cce1",
 "26-数字工厂.html": "62673a1b12",
 "27-现代建筑工地.html": "fc8c597ea7",
 "28-无转盘微波炉.html": "dc4f66e3d5",
 "29-MechLab.html": "5620801a3f",
 "30-HBM芯片制造.html": "b9239a5f01",
 "31-H200显卡拆解.html": "f104a69a3d",
 "32-4位CPU互动教学.html": "cdc14bf526",
 "33-GPIO引脚实验台.html": "b68e88c908",
 "34-一条指令到手指.html": "b568a4b431",
 "35-按D到闪现.html": "48abda35df",
 "36-电梯调度算法.html": "3788e89484",
 "37-机器听谁的.html": "11a622449e",
 "38-力学课.html": "af5c5cc3db",
 "A-上海迪士尼3D地图.html": "c79679097c",
 "B-从图纸到17张表.html": "e27e5f8d6a",
 "C-别墅网页看房.html": "b6cc59a072"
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

// 以前每次更新换一个缓存（offline-html-版本号），把里面存过的搬过来。搬一个删一个，中断了下次接着搬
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

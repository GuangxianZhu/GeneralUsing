// 界面：出战页（区域地图、出战槽、深渊、自由挑战）、基地地块和建筑、人员、装备、任务、设置、局内选卡、暂停、结算、存档、主循环
(function () {
  'use strict';
  const DATA = window.ZD_DATA, { Game } = window.ZD_ENGINE, M = window.ZD_META;
  const Q = window.ZD_QUIZ, QFIG = window.ZD_QFIG || { draw: () => '' };   // 答题工单、配图
  // 新旧文件混在缓存里时 audio.js 可能还没有：用空实现兜底
  const AUD = window.ZD_AUDIO || { unlock() {}, play() {}, loop() {}, stopAll() {}, vibe() {}, set() {} };
  const { SKILLS, RARITY, BUILDS, TERRAIN, WEAPONS, VEHICLES, ENEMIES } = DATA;
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = n => Math.floor(n).toLocaleString('en-US');

  const KEY_SET = 'zd_settings_v1', KEY_RUN = 'zd_run_v1';
  const load = (k, d) => { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch (e) { return d; } };
  const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* 存储满或被禁用 */ } };
  const del = k => { try { localStorage.removeItem(k); } catch (e) { /* ignore */ } };

  const settings = Object.assign({ diff: 3, custom: false, cHp: 100, cCount: 100, cWall: 100, auto: true, speed2: false, nums: true, fps: false, art: true, sound: true, vibe: true, build: 'balanced', startSkill: 'lance', sup1: '', sup2: '', res: 'std', quizOn: true, quizLv: 0 }, load(KEY_SET, {}));
  let P = M.load(localStorage);
  const saveP = () => M.save(localStorage, P);
  const saveSettings = () => save(KEY_SET, settings);
  const qOpt = () => ({ off: !settings.quizOn, lv: settings.quizLv || 0 });
  const benchMode = /[?&]bench=1/.test(location.search);
  const stressMode = benchMode || /[?&]stress=1/.test(location.search);
  const devMode = /[?&]dev=1/.test(location.search);

  const canvas = $('cv');
  const renderer = window.ZD_RENDER.createRenderer(canvas);
  // 画面清晰度：画布最多几像素 / 游戏单位（贴图存储 1.25）；高清 = 按屏幕满分辨率（最多 2 倍）
  const RES = { low: 0.9, std: 1.25, high: Infinity };
  renderer.setDensity(RES[settings.res] || RES.std);
  let view = renderer.resize();
  function setRes(v) {
    settings.res = RES[v] ? v : 'std'; saveSettings();
    renderer.setDensity(RES[settings.res]);
    view = renderer.resize(); if (game) game.setHeight(view.H);
  }

  // ================= 电脑版：宽屏时基地用左侧导航 + 多栏，战斗两侧加信息栏 =================
  const FW = window.ZD_ENGINE.W;
  let desk = false, sideOk = false;
  function layoutDesk() {
    const was = desk;
    desk = window.innerWidth >= 1000 && window.innerWidth > window.innerHeight * 1.05;
    document.body.classList.toggle('desk', desk);
    const fw = FW * view.scale, fx = view.ox, gap = 14, sw = Math.min(560, fx - gap * 2);
    const st = document.documentElement.style;
    st.setProperty('--z', Math.max(1, Math.min(1.6, window.innerHeight / 1000)).toFixed(3));
    st.setProperty('--sw', sw + 'px'); st.setProperty('--lx', (fx - gap - sw) + 'px'); st.setProperty('--rx', (fx + fw + gap) + 'px');
    sideOk = desk && sw >= 240;
    return was !== desk;
  }
  layoutDesk();

  let game = null, paused = false, cardsShown = false, ended = false, autoTimer = 0, saveT = 0;
  let tab = 'map', taskTab = 'daily', selNode = null, regionIdx = -1, importArmed = false, rebirthArmed = false;
  let baseSel = -1, moveFrom = -1, demoArmed = -1, toTop = false;   // 基地页：选中的地块、搬迁起点、拆除确认

  function show(id, on) { $(id).classList.toggle('show', on); }
  const rarColor = r => RARITY[r].color;
  const slotName = k => M.SLOTS.find(s => s.k === k).name;
  const itemName = it => `${RARITY[it.rar].name}${slotName(it.slot)}${it.enh ? ' +' + it.enh : ''}`;
  const starText = n => '★'.repeat(n) + '☆'.repeat(3 - n);
  const myPower = () => M.power(M.bonus(P));

  // ================= 基地 =================
  const PRODN = { coin: '金币', parts: '零件', fuel: '燃料', chips: '芯片', bp: '蓝图' };
  // 界面图：assets/ui/<id>.webp（清单在 assets/ui/index.js）；没有这张图就显示文字
  const UI_IMG = window.ZD_UI_ASSETS || {};
  const uimg = id => UI_IMG[id] ? `assets/ui/${id}.webp` : '';
  const ico = (id, alt, cls) => UI_IMG[id] ? `<img class="ico ${cls || ''}" src="assets/ui/${id}.webp" alt="${alt || ''}" title="${alt || ''}">` : (alt ? `<b>${alt}</b>` : '');
  const RES_ICO = { coin: 'ui_res_coin', coins: 'ui_res_coin', chips: 'ui_res_chip', parts: 'ui_res_parts', fuel: 'ui_res_fuel', tickets: 'ui_res_ticket' };
  const resTxt = (k, name) => RES_ICO[k] && UI_IMG[RES_ICO[k]] ? ico(RES_ICO[k], name, 'sm') : name;
  const REGION_MAP = { farm: 'ui_map_farm', highway: 'ui_map_highway', port: 'ui_map_port', chem: 'ui_map_chem', city: 'ui_map_city' };
  if (UI_IMG.ui_bg_base) { $('base').classList.add('bgimg'); $('base').style.setProperty('--bg', 'url("' + new URL('assets/ui/ui_bg_base.webp', location.href).href + '")'); }   // 绝对地址：css/game.css 里用到它
  // 图鉴头像：用战斗里的僵尸贴图
  const PORTRAIT = { walker: 'z_walker_farmer', runner: 'z_runner', shield: 'z_shield', flyer: 'z_flyer', bloater: 'z_bloater', dog: 'z_dog', rammer: 'z_rammer', toxic: 'z_toxic', spitter: 'z_spitter', drowner: 'z_drowner' };
  const segBar = (cur, act, list) => '<div class="seg">' + list.map(([v, t, dot]) => `<button class="${cur === v ? '' : 'alt'}${dot ? ' dot' : ''}" data-act="${act}" data-v="${v}">${t}</button>`).join('') + '</div>';
  const achReady = () => M.ACH.some(a => !P.ach[a.id] && a.check(P));
  const fmtLeft = ms => { ms = Math.max(0, ms); const h = Math.floor(ms / 3600000), m = Math.floor(ms % 3600000 / 60000), s = Math.floor(ms % 60000 / 1000); return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`; };

  function showBase() {
    game = null;
    document.body.classList.remove('inGame'); show('sideL', false); show('sideR', false);
    const now = Date.now();
    M.updateSieges(P, now); M.dailyEnsure(P, now); Q.tick(P, now, qOpt()); saveP();
    show('base', true); show('hudBtns', false); show('devPanel', false);
    renderBase();
    if (P.notice) {   // 旧存档升上来：说明一次（v3 地图重置、v4 基地重盖）
      const ns = String(P.notice).split(',');
      const lines = [];
      if (ns.indexOf('v3') >= 0) lines.push(
        '<span>攻城</span><span>没收复的据点改成攻城：车队推进，打掉尸巢核心；收复后打守城</span>',
        '<span>地图</span><span>据点全部重置，要用攻城重新收复；重置前攒的前哨产出已经自动收取</span>');
      if (ns.indexOf('v4') >= 0) {
        const rf = P.refund || { coin: 0, chip: 0 }, B = M.baseOf(P);
        lines.push(
          '<span>新基地</span><span>3 × 5 地块，自己决定每块盖什么，相邻的建筑互相加成</span>',
          `<span>指挥部</span><span>Lv ${B.hq}（按打过的区域 BOSS 算），开放 ${M.openTiles(B.hq).length} 块地</span>`,
          `<span>研究、城防</span><span>等级清零，花掉的全额返还：芯片 +${fmt(rf.chip)}、金币 +${fmt(rf.coin)}</span>`,
          ...(rf.addCoin || rf.addParts ? [`<span>盖建筑补贴</span><span>够把建筑盖回原来等级的档位：${rf.addCoin ? '金币 +' + fmt(rf.addCoin) + '、' : ''}零件 +${fmt(rf.addParts)}</span>`] : []),
          '<span>先盖建筑</span><span>实验室才能研究，城防工坊才能升城防；没有武器库只能用突击步枪，没有机库不能带载具，没有补给站不能带消耗品</span>',
          '<span>保留</span><span>主武器等级和星级、载具、装备、图鉴、消耗品、据点、检查点</span>',
          '<span>页签</span><span>养成、补给并进基地：点建筑打开原来的面板，补给箱在基地页顶部；没打完的那一局作废</span>');
      }
      if (ns.indexOf('p11') >= 0) lines.push(
        '<span>幸存者</span><span>攻城第一次收复据点会救回幸存者，各有职业、品质和特长</span>',
        `<span>补发</span><span>按你收复过的据点补了 ${P.grant || 0} 人：${M.peopleOf(P).list.filter(p => p.post).length} 人已经安排到岗位上${M.peopleOf(P).wait.length ? `，${M.peopleOf(P).wait.length} 人人满了在待安置（这次不算超）` : ''}</span>`,
        '<span>岗位</span><span>基地建筑各有岗位：对口职业 100% 效果，不对口 40%。在「人员」页调</span>',
        '<span>宿舍</span><span>新建筑：人口上限 +2 / 级；别挨着发电机</span>');
      const title = ns.indexOf('v4') >= 0 ? '基地改建' : ns.indexOf('v3') >= 0 ? '攻城模式上线' : '幸存者上线';
      P.notice = ''; delete P.refund; delete P.grant; saveP();
      if (lines.length) openRewards(title, lines);
    }
    else if (M.peopleOf(P).wait.length > M.waitMax(P)) openSheet(overflowSheet);
  }

  let prevRes = null;   // 上次显示的资源数，涨了就让那一格跳一下
  const RES_ALL = [['ui_res_coin', '金币', 'coins'], ['ui_res_chip', '芯片', 'chips'], ['ui_res_parts', '零件', 'parts'], ['ui_res_fuel', '燃料', 'fuel'], ['ui_res_ticket', '补给券', 'tickets']];
  const TAB_RES = { map: ['coins', 'fuel', 'tickets'], base: ['coins', 'chips', 'parts'], people: ['coins'], gear: ['coins'], task: ['coins', 'chips', 'tickets'] };
  // 底部导航的图标：没有这张图就只剩文字
  const firstImg = (...ids) => ids.find(id => UI_IMG[id]) || '';
  const TAB_ICO = { base: firstImg('ui_nav_base', 'ui_d_wall'), gear: firstImg('ui_nav_gear', 'ui_g_helmet'), map: firstImg('ui_nav_go', 'ui_r_start'), people: firstImg('ui_nav_people', 'ui_r_xp'), task: firstImg('ui_nav_task', 'ui_badge') };
  for (const t of $('tabs').children) { const id = TAB_ICO[t.dataset.tab]; if (UI_IMG[id]) t.insertAdjacentHTML('afterbegin', `<span class="tic"><img src="${uimg(id)}" alt=""></span>`); }
  function renderBase() {
    const now = Date.now();
    if (Q.tick(P, now, qOpt())) saveP();
    // 顶栏只放这一页用得到的资源，点一下看全部
    const mine = TAB_RES[tab] || [];
    $('resLine').innerHTML = RES_ALL.filter(r => mine.indexOf(r[2]) >= 0).map(([id, k, key]) => `<span class="${prevRes && P[key] > prevRes[key] ? 'bump' : ''}">${ico(id, k)}${fmt(P[key])}</span>`).join('');
    prevRes = {}; for (const r of RES_ALL) prevRes[r[2]] = P[r[2]];
    $('rPow').innerHTML = (UI_IMG.ui_res_power ? ico('ui_res_power', '战力') : '战力 ') + fmt(myPower());
    const d = M.dailyEnsure(P, now);
    const taskDot = d.tasks.some(t => !t.claimed && t.prog >= t.goal) || (!d.bonus && d.tasks.every(t => t.claimed)) || achReady();
    const baseDot = baseCanBuild() || Object.keys(M.stoppedSet(P)).length > 0;
    const mapDot = M.boxFreeToday(P, now) || Q.ensure(P).cards.length > 0;
    M.postFix(P);
    const pplDot = peopleDot();
    for (const t of $('tabs').children) {
      t.classList.toggle('on', t.dataset.tab === tab);
      t.classList.toggle('dot', (t.dataset.tab === 'task' && taskDot) || (t.dataset.tab === 'base' && baseDot) || (t.dataset.tab === 'people' && pplDot && tab !== 'people') || (t.dataset.tab === 'map' && mapDot && tab !== 'map'));
    }
    $('page').classList.toggle('goPage', tab === 'map');
    const html = { map: pageMap, base: pageBase, people: pagePeople, gear: pageGear, task: pageTask, set: pageSet }[tab]();
    const keep = toTop ? 0 : $('page').scrollTop;
    toTop = false;
    $('page').innerHTML = html;
    $('page').scrollTop = keep;
    if (sheetFn && $('sheet').classList.contains('show')) drawSheet();
    tickCountdowns();
  }

  // ---------- 弹卡 ----------
  // sheetFn：现在这张弹卡的内容函数，页面重画时跟着重画；sheetBack：关掉奖励弹窗后回到哪张弹卡
  let sheetFn = null, sheetBack = null;
  function drawSheet() { const b = $('sheetBody'), keep = b.scrollTop; b.innerHTML = sheetFn(); b.scrollTop = keep; refreshFree(); tickCountdowns(); }
  function openSheet(fn) { sheetFn = fn; sheetBack = null; $('sheetBody').scrollTop = 0; drawSheet(); show('sheet', true); }
  function closeSheet() {
    if (sheetBack) { sheetFn = sheetBack; sheetBack = null; $('sheetBody').scrollTop = 0; renderBase(); return; }
    sheetFn = null; show('sheet', false); renderBase();
  }
  const boxSheet = () => boxCard() + CLOSE;
  const resSheet = () => '<div class="big" style="font-size:24px">资源</div>' + `<div class="kv2"><span>${ico('ui_res_power', '战力', 'sm')}战力</span><span>${fmt(myPower())}</span></div>`
    + RES_ALL.map(([id, k, key]) => `<div class="kv2"><span>${ico(id, '', 'sm')}${k}</span><span>${fmt(P[key])}</span></div>`).join('') + CLOSE;
  $('resLine').onclick = $('rPow').onclick = () => { AUD.play('ui_open'); openSheet(resSheet); };

  function tickCountdowns() {
    const now = Date.now();
    for (const el of document.querySelectorAll('[data-end]')) el.textContent = fmtLeft(+el.dataset.end - now);
  }
  setInterval(() => { if (!game) tickCountdowns(); }, 1000);

  $('tabs').onclick = e => {
    const t = e.target.closest('[data-tab]');
    if (!t) return;
    if (tab === 'base' && t.dataset.tab === 'base') { baseSel = -1; moveFrom = -1; }   // 在基地页再点一次「基地」：回到地块图
    tab = t.dataset.tab; importArmed = false; rebirthArmed = false; demoArmed = -1;
    $('page').scrollTop = 0;
    renderBase(); pageEnter();
  };
  $('btnSet').onclick = () => { tab = 'set'; importArmed = false; $('page').scrollTop = 0; renderBase(); pageEnter(); };
  function pageEnter() { const pg = $('page'); pg.classList.remove('enter'); void pg.offsetWidth; pg.classList.add('enter'); }

  // ---------- 界面动效 ----------
  // 刚升级 / 领取的那一行亮一下
  function flash(sel, box) {
    const el = document.querySelector(sel), row = el && (box ? el.closest(box) : el);
    if (row) { row.classList.remove('flash'); void row.offsetWidth; row.classList.add('flash'); }
  }
  // 列表一行行滑进来
  function reveal(els, step, t0) { [...els].forEach((el, i) => { el.classList.add('rev'); el.style.animationDelay = ((t0 || 0) + i * (step || 0.06)).toFixed(2) + 's'; }); }
  // "+1,234" 这种数字从 0 滚到目标值，边滚边响
  function rollNums(root, delay) {
    for (const el of root.querySelectorAll('.kv2 > span:last-child, .kv > b')) {
      if (el.children.length) continue;
      const m = /^\+([\d,]+)(.*)$/.exec(el.textContent);
      if (!m) continue;
      const to = +m[1].replace(/,/g, ''), tail = m[2];
      if (!(to > 0)) continue;
      el.textContent = '+0' + tail;
      const t0 = performance.now() + (delay || 0) * 1000, T = Math.min(900, 350 + to.toString().length * 70);
      const tick = now => {
        if (!el.isConnected) return;
        const k = Math.max(0, Math.min(1, (now - t0) / T));
        el.textContent = '+' + fmt(Math.round(to * (1 - Math.pow(1 - k, 3)))) + tail;
        if (k > 0 && k < 1) AUD.play('coin_tick');
        if (k < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }
  }
  // 点到灰掉的按钮：抖一下 + 闷响（disabled 的按钮收不到 click，按下抬起自己判断）
  let downAt = null;
  document.addEventListener('pointerdown', e => { const b = e.target.closest('button:disabled'); downAt = b ? { b, x: e.clientX, y: e.clientY } : null; }, true);
  document.addEventListener('pointerup', e => {
    if (!downAt || Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y) > 10) { downAt = null; return; }
    const b = downAt.b; downAt = null;
    if (!b.disabled || !b.isConnected) return;
    AUD.unlock(); AUD.play('ui_deny');
    b.classList.remove('deny'); void b.offsetWidth; b.classList.add('deny');
  }, true);
  // 点按钮的声音：结果要看成没成功的（升级、领取、开箱）在各自的处理里放
  const ACT_SND = { node: 'ui_tab', region: 'ui_tab', nodeInfo: 'ui_open', regionInfo: 'ui_open', openProd: 'ui_open', openBoxCard: 'ui_open', openAbyss: 'ui_open', openFree: 'ui_open', openRebirth: 'ui_open', openCfg: 'ui_open', openPick: 'ui_open', taskTab: 'ui_tab', siegeGo: 'ui_tab', item: 'ui_open', tile: 'ui_tab', bBack: 'ui_tab', bMove: 'ui_open', prioUp: 'ui_equip', openQuiz: 'ui_open', qNext: 'ui_tab', qBook: 'ui_tab',
    start: 'ui_start', free: 'ui_start', abyss: 'ui_start', resume: 'ui_start',
    wEquip: 'ui_equip', vEquip: 'ui_equip', autoEquip: 'ui_equip', equip: 'ui_equip', unequip: 'ui_equip', salvageLow: 'ui_salvage', salvage: 'ui_salvage' };
  const ACT_LATER = { pick: 1, up: 1, wLv: 1, wStar: 1, vBuild: 1, vLv: 1, craft: 1, enhance: 1, merge: 1, collect: 1, claim: 1, claimAch: 1, claimBonus: 1, box: 1, boxFree: 1, sweep: 1, bBuild: 1, bUp: 1, hqUp: 1, bDemo: 1, qAns: 1, qSkip: 1 };
  document.addEventListener('click', e => {
    const el = e.target.closest('button, [data-act], [data-tab], [data-sact], #hudBtns > div');
    if (!el || el.closest('#title')) return;
    AUD.unlock();
    const act = el.dataset.act;
    if (el.dataset.tab || el.id === 'btnSet') { AUD.play('ui_tab'); return; }
    if (el.id === 'btnReroll') { AUD.play('card_flip'); return; }
    if (el.id === 'btnAgain') { AUD.play('ui_start'); return; }
    if (act && ACT_LATER[act]) return;
    AUD.play(ACT_SND[act] || 'ui_click');
  }, true);

  // ---------- 地图 ----------
  function runLabel(run) {
    const c = run.opt && run.opt.ctx;
    const where = c && c.mode === 'node' && M.NODES[c.id] ? M.NODES[c.id].name : c && c.mode === 'abyss' ? '无尽深渊' : '自由挑战';
    return `${where} · 第 ${run.wave} ${run.opt && run.opt.mode === 'attack' ? '段' : '波'}`;
  }

  // ================= 出战页 =================
  // 区域地图铺满，界面浮在四边：上面区域牌子，四角悬浮入口，底部固定操作栏（据点、出战槽、出战按钮）
  const A_IMG = window.ZD_ASSETS || {};
  const GEAR = $('btnSet').innerHTML;
  const CLOSE = '<button class="alt" data-act="close">关闭</button>';
  const compact = n => n >= 1e8 ? (n / 1e8).toFixed(1) + ' 亿' : n >= 1e4 ? (n / 1e4).toFixed(n >= 1e5 ? 0 : 1) + ' 万' : fmt(n);
  function floatBtn(act, src, label, bub, bubCls, off) {
    return `<div class="fb${off ? ' off' : ''}" data-act="${act}">${bub ? `<i class="bub ${bubCls || ''}">${bub}</i>` : ''}<span class="fc">${src ? `<img src="${src}" alt="">` : `<b>${label.charAt(0)}</b>`}</span><em>${label}</em></div>`;
  }

  function pageMap() {
    const now = Date.now();
    if (regionIdx < 0) regionIdx = M.topRegionIdx(P);
    const region = M.REGIONS[regionIdx];
    const run = load(KEY_RUN, null);
    if (!selNode || M.NODES[selNode].region !== region.id) {
      const open = region.nodes.filter(n => M.nodeOpen(P, n.id));
      selNode = (open.filter(n => !P.nodes[n.id] || P.nodes[n.id].stars < 3).pop() || open.pop() || region.nodes[0]).id;
    }
    const n = M.NODES[selNode];
    // 区域牌子：左右换区域，点名字看说明；下面一排提示胶囊（反扑、轮回）
    const arrow = (d, ch) => {
      const r = M.REGIONS[regionIdx + d];
      if (!r) return '<b class="arr none"></b>';
      return M.regionOpen(P, r) ? `<b class="arr" data-act="region" data-r="${r.idx}">${ch}</b>` : `<b class="arr off" data-act="regionInfo">${ch}</b>`;
    };
    const lib = region.nodes.filter(x => M.liberated(P, x.id)).length;
    let pills = '';
    for (const sg of P.sieges) pills += `<span class="pill red" data-act="siegeGo" data-id="${sg.id}">反扑 · ${M.NODES[sg.id].name} <b data-end="${sg.end}"></b></span>`;
    if (M.canRebirth(P)) pills += '<span class="pill gold" data-act="openRebirth">可以轮回</span>';
    else if (P.cycle > 1) pills += `<span class="pill" data-act="regionInfo">第 ${P.cycle} 轮回</span>`;
    const top = `<div class="goTop"><div class="rgPlate">${arrow(-1, '◀')}<span data-act="regionInfo">${region.name}<small>${lib} / ${region.nodes.length}</small></span>${arrow(1, '▶')}</div>${pills ? `<div class="pills">${pills}</div>` : ''}</div>`;
    // 四角悬浮入口：收取、补给箱、深渊、自由挑战
    let fl = '';
    if (P.lastCollect) {
      const pd = M.pending(P, now), sum = pd.coin + pd.parts + pd.fuel + pd.chips, full = pd.hours >= M.collectCap(P) - 0.01;
      fl += `<div class="goFl tl">${floatBtn(sum > 0 ? 'collect' : 'openProd', uimg('ui_sk_coin'), '收取', sum > 0 ? (full ? '满了' : '+' + compact(pd.coin || sum)) : '', full ? 'red' : '')}</div>`;
    }
    const free = M.boxFreeToday(P, now), boxN = Math.floor(P.tickets / M.BOX_COST);
    const Qz = Q.ensure(P), qn = Qz.cards.length, qFull = qn >= Q.cap(P);
    fl += `<div class="goFl tr col">${floatBtn('openBoxCard', uimg('ui_box'), '补给箱', free ? '免费' : boxN ? '×' + boxN : '', free ? 'g' : '')}`
      + (Qz.on ? floatBtn('openQuiz', uimg(firstImg('ui_quiz', 'ui_sk_repair')), '工单', qn ? (qFull ? '满了' : '×' + qn) : '', qFull ? 'red' : '') : '') + '</div>';
    const mid = `<div class="goMid">${mapSvg(region, now)}<div class="goFl bl">${floatBtn('openAbyss', uimg('ui_e_abyss') || (A_IMG.st_core ? 'assets/st_core.webp' : ''), '深渊', '', '', !M.abyssOpen(P))}</div>
      <div class="goFl br">${floatBtn('openFree', uimg(firstImg('ui_e_free', 'ui_r_crit')), '挑战')}</div></div>`;
    // 底部操作栏。没收复的据点打攻城（车队推进），收复了的打守城
    const open = M.nodeOpen(P, n.id), rec = P.nodes[n.id] || { stars: 0, clears: 0 };
    const sg = M.siegeOf(P, n.id), atk = M.nodeMode(P, n.id) === 'attack', cp = M.checkpointOf(P, n.id);
    const pw = atk ? M.attackPower(M.bonus(P)) : myPower(), recPw = Math.round(M.nodeRec(P, n.id) * (sg ? 1.12 : 1)), md = M.nodeMod(P, n.id);
    const pc = pw >= recPw ? '#7ddc6a' : pw >= recPw * 0.8 ? '#ffcf5a' : '#ff6a5a';
    let st = '';
    if (!open) st = '<span class="no">先收复相邻的据点</span>';
    else if (sg) st = `<span class="no">被围攻，剩 <b data-end="${sg.end}"></b>　怪物血量 +15%</span>`;
    else if (rec.lost) st = '<span class="no">失守了，停产中：攻城打赢就夺回来</span>';
    else if (cp) st = `<span class="hi">检查点：已推进到第 ${cp.sec} 段</span>`;
    else if ((rec.boostUntil || 0) > now) st = `<span class="hi">双倍产出中，剩 <b data-end="${rec.boostUntil}"></b></span>`;
    else if (md) st = `<span class="hi">轮回词条：${md.name}</span>`;
    const fb = open ? fitBad(n.id) : null;
    if (fb && !sg && !rec.lost) st = `<span class="no" data-act="nodeInfo">⚠ ${WEAPONS[M.curWeapon(P)].name}：${fb.join('，')}</span>`;
    const sub = run ? '<small>放弃上局</small>' : '';
    let btn;
    if (!open) btn = '<button class="goBtn" data-act="start" disabled>未开放</button>';
    else if (cp) btn = `<button class="goBtn sm" data-act="start">从第 ${cp.sec + 1} 段出发${sub}</button>`;
    else btn = `<button class="goBtn" data-act="start">${atk ? '出战' : sg ? '守城' : '巡防'}${sub}</button>`;
    const right = rec.stars >= 3
      ? `<button class="small alt sweep" data-act="sweep" ${M.canSweep(P, n.id) ? '' : 'disabled'}>扫荡 ${ico('ui_res_fuel', '燃料', 'sm')}${M.sweepCost(n.id)}</button>`
      : `<span class="rec">推荐<b style="color:${pc}">${fmt(recPw)}</b></span>`;
    const bar = `<div class="goBar">${run ? `<button class="green small resume" data-act="resume">继续上局（${esc(runLabel(run))}）</button>` : ''}
      <div class="r1"><span class="nm" data-act="nodeInfo">${n.name}<i>›</i></span><span class="${atk ? 'tagN' : 'tagE'}">${atk ? '攻城' : '守城'}</span>${n.boss ? '<span class="tagN">BOSS</span>' : ''}<span class="stars">${rec.lost ? '' : starText(rec.stars)}</span>
        <span class="sp"></span>${right}<span class="cfg" data-act="openCfg" title="战前设置">${GEAR}</span></div>
      ${st ? `<div class="st">${st}</div>` : ''}
      <div class="r2">${loadSlots()}${btn}</div></div>`;
    const bgm = uimg(REGION_MAP[region.id]);
    return `<div class="goWrap"><div class="goMap"${bgm ? ` style="background-image:url(${bgm})"` : ''}></div>${fl}${top}${mid}${bar}</div>`;
  }

  // 出战槽：主武器、载具、补给 × 2。点开是选择弹卡
  function loadSlots() {
    const cw = M.curWeapon(P), cv = M.useVehicle(P), ns = M.supplySlots(P);
    if (!(P.supplies[settings.sup1] > 0) || ns < 1) settings.sup1 = '';
    if (!(P.supplies[settings.sup2] > 0) || settings.sup2 === settings.sup1 || ns < 2) settings.sup2 = '';
    const slot = (kind, id, name, label, lock) => {
      const src = id && uimg(id);
      return `<div class="ld${id ? '' : ' add'}${lock ? ' lock' : ''}" data-act="openPick" data-k="${kind}">${id ? (src ? `<img src="${src}" alt="">` : `<b class="t">${name}</b>`) : `<b>${lock ? '🔒' : '+'}</b>`}<em>${label}</em></div>`;
    };
    const sup = k => { const s = M.SUPPLIES.find(x => x.id === settings[k]); return s ? ['ui_s_' + s.id, s.name] : ['', '']; };
    const s1 = sup('sup1'), s2 = sup('sup2');
    const wb = selNode && M.nodeOpen(P, selNode) ? fitBad(selNode) : null;
    return slot('weapon', 'ui_w_' + cw, WEAPONS[cw].name, '主武器', false).replace('class="ld', wb ? 'class="ld warn' : 'class="ld') + slot('vehicle', cv ? 'ui_v_' + cv : '', cv ? VEHICLES[cv].name : '', '载具', !M.bLv(P, 'hangar'))
      + slot('sup1', s1[0], s1[1], '补给', ns < 1) + slot('sup2', s2[0], s2[1], '补给', ns < 2);
  }

  // 选择弹卡里的一个图块
  function pk(k, v, src, name, sub, on, off, badge) {
    return `<div class="pk${on ? ' on' : ''}${off ? ' off' : ''}${src === null ? ' txt' : ''}" data-act="pick" data-k="${k}" data-v="${v}">${src ? `<img src="${src}" alt="">` : src === null ? '' : `<b class="ph">${v ? name.charAt(0) : '✕'}</b>`}<div class="n">${name}</div>${sub ? `<div class="s">${sub}</div>` : ''}${badge ? `<i class="ct">${badge}</i>` : ''}</div>`;
  }
  function pickSheet(kind) {
    let t = '', note = '', g = '';
    if (kind === 'weapon') {
      t = '主武器';
      const arm = M.bLv(P, 'armory'), cw = M.curWeapon(P);
      if (!arm) note = '基地里盖了武器库才能换主武器。';
      else if (selNode) note = `「克制」「不利」按${M.NODES[selNode].name}的特色怪和地形算。`;
      for (const w in WEAPONS) {
        const ok = (arm && M.weaponUnlocked(P, w)) || w === cw;
        const f = selNode ? M.weaponFit(P, selNode, w) : null, badge = f && f.score < 0.9 ? '不利' : f && f.score > 1.05 ? '克制' : '';
        g += pk('weapon', w, uimg('ui_w_' + w), WEAPONS[w].name, M.weaponUnlocked(P, w) ? 'Lv ' + M.weaponState(P, w).lv : '没解锁', w === cw, !ok, badge).replace('<i class="ct">不利', '<i class="ct bad">不利');
      }
    } else if (kind === 'vehicle') {
      t = '载具';
      const cv = M.useVehicle(P);
      if (!M.bLv(P, 'hangar')) note = '基地里盖了机库才能带载具。';
      g += pk('vehicle', '', '', '不带', '', !cv, false);
      for (const v in VEHICLES) {
        const own = !!P.garage[v], ok = own && M.vehAllowed(P, v);
        g += pk('vehicle', v, uimg('ui_v_' + v), VEHICLES[v].name, own ? (ok ? 'Lv ' + P.garage[v].lv : '机库等级不够') : '没造', v === cv, !ok);
      }
    } else {
      t = '补给（开局时消耗）';
      const ns = M.supplySlots(P), other = settings[kind === 'sup1' ? 'sup2' : 'sup1'];
      if (ns < (kind === 'sup1' ? 1 : 2)) note = ns ? '补给站升到 Lv3 能带 2 个。' : '基地里盖了补给站才能带消耗品。';
      g += pk(kind, '', '', '不带', '', !settings[kind], false);
      for (const s of M.SUPPLIES) {
        const c = P.supplies[s.id] || 0, ok = !note && c > 0 && s.id !== other;
        g += pk(kind, s.id, uimg('ui_s_' + s.id), s.name, s.id === other ? '另一格带了' : s.text, settings[kind] === s.id, !ok, c ? '' + c : '');
      }
    }
    return `<div class="big" style="font-size:24px">${t}</div>${note ? `<div class="muted">${note}</div>` : ''}<div class="pkGrid">${g}</div>${CLOSE}`;
  }
  // 战前设置：自动选卡、流派、开局技能
  function cfgSheet() {
    let h = `<div class="big" style="font-size:24px">战前设置</div><div class="sw"><label style="flex-basis:100%"><input type="checkbox" data-set="auto" ${settings.auto ? 'checked' : ''}>自动选卡</label></div>
      <h3>流派</h3><div class="pkGrid">${Object.entries(BUILDS).map(([k, b]) => pk('build', k, null, b.name, b.skills.map(s => SKILLS[s].short).join(' '), settings.build === k, false)).join('')}</div>`;
    if (P.research.r_start) h += `<h3>开局技能</h3><div class="pkGrid">${Object.keys(SKILLS).filter(k => k !== 'gun').map(k => pk('startSkill', k, uimg('ui_sk_' + k), SKILLS[k].name, '', settings.startSkill === k, false)).join('')}</div>`;
    return h + CLOSE;
  }

  // 区域说明 + 直接跳区域
  function regionSheet() {
    const region = M.REGIONS[regionIdx];
    let h = `<div class="big" style="font-size:24px">${region.name}</div><div class="kv2"><span>特色怪</span><span>${region.specialName}（${region.specialDesc}）</span></div>`;
    if (P.cycle > 1) h += `<div class="kv2"><span>第 ${P.cycle} 轮回</span><span style="color:#ffb35a">怪物血量 ×${M.cycleHp(P).toFixed(2)}，每个据点带一个词条；伤害 +${20 * (P.cycle - 1)}%、城墙 +${10 * (P.cycle - 1)}%；前哨产出和据点金币 ×${M.cycleGain(P).toFixed(1)}</span></div>`;
    h += '<h3>区域</h3><div class="pkGrid">' + M.REGIONS.map(r => {
      const ok = M.regionOpen(P, r), src = uimg(REGION_MAP[r.id]);
      return `<div class="pk rg${r.idx === regionIdx ? ' on' : ''}${ok ? '' : ' off'}" ${ok ? `data-act="region" data-r="${r.idx}"` : ''}>${src ? `<img src="${src}" alt="">` : ''}<div class="n">${r.name}</div><div class="s">${ok ? `已收复 ${r.nodes.filter(x => M.liberated(P, x.id)).length} / ${r.nodes.length}` : '打过上一个区域的 BOSS 开放'}</div></div>`;
    }).join('') + '</div>';
    return h + CLOSE;
  }

  // 前哨产出说明（没东西可收时点「收取」看这个）
  function prodSheet() {
    const now = Date.now(), pd = M.pending(P, now), rate = { coin: 0, parts: 0, fuel: 0, chips: 0 };
    for (const id in M.NODES) rate[M.NODES[id].prod] += M.nodeRate(P, id, now);
    const ks = ['coin', 'parts', 'fuel', 'chips'];
    const got = ks.filter(k => pd[k] > 0).map(k => `${PRODN[k]} +${fmt(pd[k])}`).join('　') || '还没攒够';
    const sum = pd.coin + pd.parts + pd.fuel + pd.chips;
    return `<div class="big" style="font-size:24px">前哨产出</div><div class="kv2"><span>已经攒了（${pd.hours.toFixed(1)} / ${M.collectCap(P)} 小时）</span><span>${got}</span></div>
      <div class="kv2"><span>每小时</span><span>${ks.filter(k => rate[k] > 0).map(k => PRODN[k] + ' ' + (rate[k] >= 10 ? fmt(rate[k]) : rate[k].toFixed(1))).join('　') || '收复据点后开始产出'}</span></div>
      ${sum > 0 ? '<button data-act="collect">收取</button>' : ''}${CLOSE}`;
  }

  function abyssCard(hasRun, now) {
    if (!M.abyssOpen(P)) return `<div class="card2"><div class="title">无尽深渊 🔒</div><div class="muted">打过城郊农场 BOSS 开放。</div></div>`;
    const A = M.abyssEnsure(P, now), d = M.abyssDiff(P), mul = M.REGION_MUL[M.topRegionIdx(P)];
    const next = A.claimed + 1;
    const mon = new Date(A.week + 'T00:00:00'); mon.setDate(mon.getDate() + 7);
    let h = `<div class="card2"><div class="title">无尽深渊 <span class="tagN">每周</span></div>
      <div class="muted">没有最后一波，第 5 波起怪物每波硬 30%，每 10 波一个 BOSS。已开放区域的特色怪都会来。</div>`;
    h += `<div class="kv2"><span>本周最好</span><span>第 <b>${A.weekBest}</b> 波（历史 ${A.best}）</span></div>`;
    h += `<div class="kv2"><span>下个里程碑</span><span>打完第 ${next * 10} 波：芯片 +${Math.round(2 * next * mul)}、补给券 +1、金币 +${fmt(500 * next * mul)}</span></div>`;
    h += `<div class="kv2"><span>重置</span><span>每周一，还剩 <b data-end="${mon.getTime()}"></b></span></div>`;
    h += `<div class="kv2"><span>怪物血量</span><span>×${d.hp.toFixed(2)}（按你的战力定）</span></div>`;
    h += `<div class="kv2"><span>特色怪</span><span>${M.abyssSpecials(P).map(k => ENEMIES[k].name).join('、')}</span></div>`;
    h += `<button data-act="abyss">${hasRun ? '放弃上局并进入深渊' : '进入深渊'}</button>`;
    return h + '</div>';
  }

  function rebirthCard() {
    const c = P.cycle;
    return `<div class="card2"><div class="title">轮回（第 ${c} → ${c + 1} 轮）</div>
      <div class="muted">地图重置，40 个据点重新收复。怪物血量再 ×1.6，每个据点多一个随机词条。实验室、城防、装备、武器、载具、图鉴全部保留；解锁过的武器不收回。永久伤害 +20%、城墙 +10%（每轮叠加），前哨产出和据点金币变成 ×${(1 + 0.6 * c).toFixed(1)}。</div>
      <button class="alt" data-act="rebirth" style="border-color:#ffb35a;color:#ffb35a">${rebirthArmed ? '再点一次：确认轮回' : '开始轮回'}</button></div>`;
  }

  function mapSvg(region, now) {
    let lines = '', nodes = '';
    const qNodes = {}; for (const c of Q.ensure(P).cards) if (c.src.indexOf('n:') === 0) qNodes[c.src.slice(2)] = 1;   // 有工单的据点挂「!」
    const done = id => P.nodes[id] && P.nodes[id].stars > 0;
    for (const n of region.nodes) {
      for (const l of n.links) {
        if (l < n.id) continue;
        const m = M.NODES[l];
        const both = M.liberated(P, n.id) && M.liberated(P, l), one = done(n.id) || done(l);
        lines += `<line x1="${n.x}" y1="${n.y}" x2="${m.x}" y2="${m.y}" stroke="#0c0d0a" stroke-width="8" stroke-linecap="round" opacity="0.55"/>
          <line x1="${n.x}" y1="${n.y}" x2="${m.x}" y2="${m.y}" stroke="${both ? '#8fe060' : one ? '#e5b52c' : '#6f7262'}" stroke-width="4" stroke-linecap="round"${both ? '' : ' stroke-dasharray="1 9"'}/>`;
      }
    }
    const bossImg = A_IMG['boss_' + region.id] ? `assets/boss_${region.id}.webp` : '';
    for (const n of region.nodes) {
      const open = M.nodeOpen(P, n.id), rec = P.nodes[n.id], st = rec ? rec.stars : 0;
      const lost = rec && rec.lost, sg = M.siegeOf(P, n.id), boost = rec && (rec.boostUntil || 0) > now;
      const fill = lost ? 'url(#ngR)' : st > 0 ? 'url(#ngG)' : open ? 'url(#ngO)' : 'url(#ngK)';
      const sel = n.id === selNode, r = (n.boss ? 26 : 20) + (sel ? 3 : 0);
      const face = n.boss && bossImg;
      nodes += `<g data-act="node" data-id="${n.id}" style="cursor:pointer">
        <circle cx="${n.x}" cy="${n.y}" r="${r + 12}" fill="transparent"/>
        ${sg ? `<circle cx="${n.x}" cy="${n.y}" r="${r + 9}" fill="none" stroke="#ff3b2f" stroke-width="4"><animate attributeName="opacity" values="1;0.2;1" dur="1s" repeatCount="indefinite"/></circle>` : ''}
        ${sel ? `<circle cx="${n.x}" cy="${n.y}" r="${r + 9}" fill="#ffcb4a" opacity="0.35"><animate attributeName="r" values="${r + 6};${r + 11};${r + 6}" dur="1.6s" repeatCount="indefinite"/></circle>` : ''}
        <circle cx="${n.x}" cy="${n.y + 3}" r="${r}" fill="#000" opacity="0.5"/>
        <circle cx="${n.x}" cy="${n.y}" r="${r}" fill="${face ? '#2a0f0c' : fill}" stroke="${sel ? '#fff' : n.boss ? '#ff4a3a' : boost ? '#ffd34a' : '#0c0d0a'}" stroke-width="${sel || n.boss || boost ? 3 : 2}"/>
        ${face ? `<clipPath id="bc${n.id}"><circle cx="${n.x}" cy="${n.y}" r="${r - 2}"/></clipPath><image href="${bossImg}" x="${n.x - r}" y="${n.y - r + 3}" width="${r * 2}" height="${r * 2}" preserveAspectRatio="xMidYMin slice" clip-path="url(#bc${n.id})"${open ? '' : ' opacity="0.45"'}/>`
          : `<text x="${n.x}" y="${n.y + 6}" text-anchor="middle" font-size="18" class="nn" fill="${open ? '#fff' : '#b9b9a4'}">${n.boss ? '王' : n.tier}</text>`}
        ${n.buff ? `<text x="${n.x + r - 1}" y="${n.y - r + 7}" text-anchor="middle" font-size="15" class="nl" fill="#ffd34a">★</text>` : ''}
        ${qNodes[n.id] ? `<g data-act="openQuiz"><circle cx="${n.x - r + 2}" cy="${n.y - r + 2}" r="10" fill="#ffcb4a" stroke="#2a1e05" stroke-width="2"><animate attributeName="r" values="9;11;9" dur="1.4s" repeatCount="indefinite"/></circle><text x="${n.x - r + 2}" y="${n.y - r + 7}" text-anchor="middle" font-size="14" font-weight="900" fill="#221a06">!</text></g>` : ''}
        <text x="${n.x}" y="${n.y + r + 15}" text-anchor="middle" font-size="12.5" class="nl" fill="${open ? '#fff' : '#c4c4b0'}">${n.name}</text>
        <text x="${n.x}" y="${n.y + r + 29}" text-anchor="middle" font-size="11.5" class="nl" fill="${lost ? '#ff7a6a' : '#ffd34a'}">${lost ? '失守' : open ? starText(st) : ''}</text>
      </g>`;
    }
    const grad = (id, a, b) => `<radialGradient id="${id}" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></radialGradient>`;
    return `<svg viewBox="0 0 360 470"><defs>${grad('ngG', '#8fdc62', '#2c7426')}${grad('ngO', '#ffb85a', '#a85a0c')}${grad('ngK', '#7a7d6c', '#2d2f26')}${grad('ngR', '#c0453a', '#571511')}</defs>${lines}${nodes}</svg>`;
  }

  // 主武器克制：据点详情里一行；手上有更合适的就点名
  function fitRow(id) {
    const cw = M.curWeapon(P), f = M.weaponFit(P, id, cw), bw = M.betterWeapon(P, id);
    if (!f.bad.length && !f.good.length) return '';
    const txt = f.bad.map(t => `<span class="no">${t}</span>`).concat(f.good.map(t => `<span style="color:#9fe07a">${t}</span>`)).join('，');
    return `<div class="kv2"><span>主武器 · ${WEAPONS[cw].name}</span><span>${txt}${bw ? `<br><span style="color:#ffd34a">换${WEAPONS[bw].name}更合适</span>` : ''}</span></div>`;
  }
  const fitBad = id => { const f = M.weaponFit(P, id, M.curWeapon(P)); return f.score < 0.9 ? f.bad : null; };
  // 据点详情（点操作栏里的据点名打开）
  function nodeSheet() {
    const now = Date.now(), n = M.NODES[selNode];
    const rec = P.nodes[n.id] || { stars: 0, clears: 0 };
    const T = TERRAIN[n.terrain], region = M.REGIONS.find(r => r.id === n.region);
    const sg = M.siegeOf(P, n.id);
    const atk = M.nodeMode(P, n.id) === 'attack', cp = M.checkpointOf(P, n.id);
    const pw = atk ? M.attackPower(M.bonus(P)) : myPower(), recPw = Math.round(M.nodeRec(P, n.id) * (sg ? 1.12 : 1)), md = M.nodeMod(P, n.id);
    const pc = pw >= recPw ? '#7ddc6a' : pw >= recPw * 0.8 ? '#ffcf5a' : '#ff6a5a';
    let h = `<div class="big" style="font-size:26px">${n.name} <span class="${atk ? 'tagN' : 'tagE'}">${atk ? '攻城' : '守城'}</span>${n.boss ? ' <span class="tagN">BOSS</span>' : ''}</div>`;
    if (sg) h += `<div class="alert" style="margin-top:8px">被尸潮围攻，剩 <b data-end="${sg.end}"></b>。这局怪物血量 +15%；守住：双倍产出 24 小时、金币 ×1.5、补给券 +2。没守住就失守，要攻城打回来。</div>`;
    else if (rec.lost) h += `<div class="alert" style="margin-top:8px">失守了，停产中。攻城打赢一次就夺回来。</div>`;
    else if (atk) h += `<div class="muted" style="margin-top:6px">车队沿路推进，拆掉路障和尸巢，天黑前打掉尸巢核心、清完剩下的僵尸就收复。城防照样生效：炮塔装在车头，地雷抛在车前。</div>`;
    else if ((rec.boostUntil || 0) > now) h += `<div class="muted" style="color:#ffd34a">双倍产出中，剩 <span data-end="${rec.boostUntil}"></span></div>`;
    h += `<div class="kv2"><span>地形</span><span>${T.name}（${T.desc}）</span></div>`;
    h += `<div class="kv2"><span>特色怪</span><span>${region.specialName}</span></div>`;
    h += fitRow(n.id);
    if (md) h += `<div class="kv2"><span>轮回词条</span><span style="color:#ffb35a">${md.name}：${md.text}</span></div>`;
    if (atk) h += `<div class="kv2"><span>路程</span><span>${n.waves} 段（2 倍速约 ${n.waves === 20 ? 3 : 1.5} 分钟），每 ${n.waves / 5} 段一个检查点</span></div>`;
    else h += `<div class="kv2"><span>波数</span><span>${n.waves} 波（2 倍速约 ${n.waves === 20 ? 3 : 1.5} 分钟）</span></div>`;
    h += `<div class="kv2"><span>推荐战力</span><span><b style="color:${pc}">${fmt(recPw)}</b>　你的${atk ? '攻城战力' : ''} ${fmt(pw)}</span></div>`;
    if (cp) h += `<div class="kv2"><span>检查点</span><span style="color:#ffd34a">已推进到第 ${cp.sec} 段：从第 ${cp.sec + 1} 段起、车队 60% 血、最多 2 星、只能用一次</span></div>`;
    h += `<div class="kv2"><span>最好成绩</span><span class="stars">${starText(rec.stars)}</span></div>`;
    const rate = M.nodeRate(P, n.id, now), links = M.linkCount(P, n.id);
    h += `<div class="kv2"><span>前哨产出</span><span>${M.liberated(P, n.id) ? `每小时 ${PRODN[n.prod]} ${rate >= 10 ? fmt(rate) : rate.toFixed(1)}（补给线 ${links} 条 +${links * 5}%）` : `收复后产出${PRODN[n.prod]}`}</span></div>`;
    if (n.buff) h += `<div class="kv2"><span>全局加成</span><span style="color:${M.liberated(P, n.id) ? '#ffd34a' : '#8a9099'}">★ ${n.buff.text}${M.liberated(P, n.id) ? '（生效中）' : '（收复后生效）'}</span></div>`;
    h += `<div class="kv2"><span>星级</span><span>${atk ? '收复 1 星，车队剩 50% 2 星、80% 3 星' : '守住 1 星，城墙剩 50% 2 星、80% 3 星'}；新星芯片 +3</span></div>`;
    if (rec.stars >= 3) h += `<div class="kv2"><span>扫荡</span><span>花燃料 ${M.sweepCost(n.id)}，拿约 70% 的金币</span></div>`;
    if (cp && M.nodeOpen(P, n.id)) h += `<button class="alt" data-act="startFresh">${load(KEY_RUN, null) ? '放弃上局并' : ''}从头出发（不用检查点）</button>`;
    return h + CLOSE;
  }

  function currentDiff() {
    return settings.custom
      ? DATA.customDiff(settings.cHp / 100, settings.cCount / 100, settings.cWall / 100)
      : DATA.presetDiff(settings.diff);
  }

  function freeBlock(hasRun) {
    return `<div class="big" style="font-size:24px">自由挑战</div>
      <div class="muted">20 波守城，自定义难度。不计星级。奖励金币、芯片和装备，难度越高越多。</div>
      <div class="row"><span>难度</span><input data-set="diff" type="range" min="1" max="10" step="1" value="${settings.diff}"><span class="val" id="diffVal"></span></div>
      <div class="sw" style="margin-top:0"><label><input type="checkbox" data-set="custom" ${settings.custom ? 'checked' : ''}>自定义倍率</label></div>
      <div id="custom" style="display:${settings.custom ? 'block' : 'none'}">
        <div class="row"><span>怪物血量</span><input data-set="cHp" type="range" min="30" max="3000" step="10" value="${settings.cHp}"><span class="val" id="cHpV"></span></div>
        <div class="row"><span>怪物数量</span><input data-set="cCount" type="range" min="50" max="300" step="10" value="${settings.cCount}"><span class="val" id="cCountV"></span></div>
        <div class="row"><span>城墙血量</span><input data-set="cWall" type="range" min="30" max="300" step="10" value="${settings.cWall}"><span class="val" id="cWallV"></span></div>
      </div>
      <div class="mult" id="multInfo"></div>
      <button data-act="free">${hasRun ? '放弃上局并开始' : '开始自由挑战'}</button>`;
  }

  function refreshFree() {
    if (!$('multInfo')) return;
    const d = currentDiff();
    $('diffVal').textContent = settings.custom ? '自定义' : settings.diff;
    $('cHpV').textContent = settings.cHp + '%'; $('cCountV').textContent = settings.cCount + '%'; $('cWallV').textContent = settings.cWall + '%';
    $('custom').style.display = settings.custom ? 'block' : 'none';
    $('multInfo').innerHTML = `怪物血量 <b>×${d.hp.toFixed(2)}</b> · 数量 <b>×${d.count.toFixed(2)}</b> · 城墙 <b>×${d.wall.toFixed(2)}</b><br>金币奖励 <b>×${d.reward.toFixed(2)}</b>`;
  }

  // ---------- 研究 / 城防一行 ----------
  function upRow(def, table) {
    const lv = P[table][def.id] || 0, c = M.upCost(P, def, table, lv), full = lv >= def.max;
    const reqOk = M.reqMet(P, def), gate = M.upGate(P, def, table), cap = M.upCap(P, def, table);
    const can = !full && !gate && reqOk && P.coins >= c.coin && P.chips >= c.chip;
    let cost;
    if (full) cost = '已满级';
    else if (gate) cost = `<span class="no">${gate}</span>`;
    else if (!reqOk) cost = '<span class="no">需要：' + Object.entries(def.req).map(([k, v]) => M.RESEARCH.find(r => r.id === k).name + ' Lv' + v).join('、') + '</span>';
    else cost = (c.chip ? `<span class="${P.chips < c.chip ? 'no' : ''}">芯片 ${fmt(c.chip)}</span> · ` : '') + `<span class="${P.coins < c.coin ? 'no' : ''}">金币 ${fmt(c.coin)}</span>`;
    return `<div class="up">${ico('ui_' + def.id, '', 'uico')}<div class="info"><div class="n">${def.name}<small>Lv ${lv} / ${def.max}${!full && cap < def.max ? `（上限 ${cap}）` : ''}</small></div>
      <div class="d">${def.max > 1 ? '每级：' : ''}${def.unit}</div><div class="c">${cost}</div></div>
      <button class="small" data-act="up" data-t="${table}" data-id="${def.id}" ${can ? '' : 'disabled'}>${full ? '满级' : '升级'}</button></div>`;
  }
  const pctTxt = v => Math.round(v * 100) + '%';
  function labPanel() {
    const d = M.labDisc(P);
    let h = `<h3>研究</h3><div class="muted">研究立即生效。芯片来自精英、BOSS、据点星级、雷达站类前哨和补给箱。${d ? `<span style="color:#9fe07a">现在研究金币 -${pctTxt(d)}</span>` : ''}</div>`;
    for (const br of ['火力', '战术']) h += `<h3>${br}</h3><div class="grid">` + M.RESEARCH.filter(r => r.br === br).map(r => upRow(r, 'research')).join('') + '</div>';
    return h;
  }
  function defPanel() {
    const m = M.defMul(P);
    return `<h3>城防</h3><div class="muted">城防只花金币，立即生效。攻城时装在车队上：城墙血量就是车队血量，炮塔在车头，地雷抛在车前。${m > 1 ? `<span style="color:#9fe07a">靠墙：城墙加固、装甲板、自动修复效果 +${pctTxt(m - 1)}</span>` : ''}</div><div class="grid">` + M.DEFENSE.map(d => upRow(d, 'defense')).join('') + '</div>';
  }

  // ================= 基地：3 × 5 地块 =================
  const BN = M.BUILDINGS;
  const bImg = k => k ? uimg('ui_b_' + k) : '';   // 建筑图：没有这张图就退回文字格子
  const costSpan2 = c => costSpan(P.coins, c.coin, '金币') + (c.parts ? ' · ' + costSpan(P.parts, c.parts, '零件') : '');
  function baseCanBuild() {
    if (!M.hqBlock(P)) return true;
    const B = M.baseOf(P);
    return M.openTiles(B.hq).some(i => !B.tiles[i] && M.B_ORDER.some(k => !M.buildBlock(P, i, k)));
  }
  // 每级效果的说明
  function levelText(type, lv) {
    const supNames = M.SUPPLIES.filter(s => (s.depot || 1) <= lv).map(s => s.name).join('、');
    switch (type) {
      case 'lab': return `每项研究上限 = 满级的 ${lv * 20}%${lv >= 5 ? '；能研究预先部署、扩展平台' : lv >= 3 ? '；能研究预先部署' : ''}`;
      case 'workshop': return `每项城防上限 = 满级的 ${lv * 20}%`;
      case 'armory': return `主武器 Lv ${6 * lv} 以内、${lv} 星以内`;
      case 'hangar': return `能用${Object.keys(M.VEH_HANGAR).filter(v => M.VEH_HANGAR[v] <= lv).map(v => VEHICLES[v].name).join('、')}；载具 Lv ${4 * lv} 以内`;
      case 'depot': return `出战带 ${lv >= 3 ? 2 : 1} 个；配方：${supNames}`;
      case 'gen': return `电力 +${M.GEN_POWER * lv}；挨着实验室：研究金币 -${2 * lv}%`;
      case 'store': return `前哨产出上限 +${2 * lv} 小时；挨着补给站：制作花费 -${4 * lv}%`;
      case 'dorm': return `人口上限 +${2 * lv}；每挨着一台发电机 -1`;
    }
    return '';
  }
  function traitLine(i, type) {
    const tr = M.traitOf(i);
    if (!tr) return '';
    const T = M.TRAITS[tr], fx = Object.entries(T.fx);
    const txt = fx.length ? fx.map(([k, v]) => `<span style="color:${!type || type === k ? '#e6e2cc' : '#8a8a78'}">${BN[k].name}：${v}</span>`).join('<br>') : '后续开放的建筑才用得上';
    return `<div class="kv2"><span>地块特性 · ${T.name}</span><span>${txt}</span></div>`;
  }
  const fxLines = fx => fx.map(f => `<div class="fx ${f.good ? 'g' : 'r'}">${f.good ? '＋' : '－'} ${f.text}</div>`).join('');

  function powerStrip() {
    const sup = M.powerSupply(P), use = M.powerUse(P), n = Object.keys(M.stoppedSet(P)).length;
    const p = Math.min(1, use / Math.max(1, sup));
    let h = `<div class="pwr${use > sup ? ' over' : ''}"><span class="pl">电力</span><div class="pbar"><div style="width:${(p * 100).toFixed(1)}%"></div></div><b>${use} / ${sup}</b><span class="pl hqx" data-act="goPeople">人口 ${M.peopleOf(P).list.length}/${M.popCap(P)}</span><span class="pl hqx">指挥部 Lv${M.baseOf(P).hq}</span></div>`;
    if (n) h += `<div class="alert">电力不够：${n} 座建筑停工。盖或升发电机、升指挥部，或者在指挥部里调停工顺序。</div>`;
    return h;
  }
  function baseGrid() {
    const B = M.baseOf(P), st = M.stoppedSet(P), open = M.openTiles(B.hq);
    const qTiles = {}; for (const c of Q.ensure(P).cards) if (c.src.indexOf('b:') === 0) qTiles[c.src.slice(2)] = 1;
    const gnd = uimg('ui_base_ground');
    let h = `<div class="bmap${gnd ? ' gnd' : ''}"><div class="bwall"><span>城墙</span></div><div class="btiles"${gnd ? ` style="background-image:linear-gradient(rgba(10,11,8,0.25),rgba(10,11,8,0.4)),url(${gnd})"` : ''}>`;
    for (let i = 0; i < M.BASE_COLS * M.BASE_ROWS; i++) {
      const t = B.tiles[i], tr = M.traitOf(i), isOpen = open.indexOf(i) >= 0, cls = ['tile'];
      let inner = '', style = '';
      const pic = bImg(i === M.HQ_TILE ? 'hq' : t ? t.b : '');
      const cap = (name, lv) => pic ? `<img class="timg" src="${pic}" alt=""><div class="tcap"><span class="tn">${name}</span><span class="tl">Lv ${lv}</span></div>` : `<div class="tn">${name}</div><div class="tl">Lv ${lv}</div>`;
      if (pic) cls.push('pic');
      if (i === M.HQ_TILE) { cls.push('hq'); inner = cap('指挥部', B.hq); }
      else if (!isOpen) { cls.push('lock'); inner = `<div class="tl">指挥部</div><div class="tl">Lv${M.tileUnlockLv(i)} 开放</div>`; }
      else if (!t) { cls.push('empty'); inner = '<div class="tn">＋</div><div class="tl">空地</div>'; }
      else {
        cls.push('built'); style = `--bc:${BN[t.b].color}`;
        if (st[t.u]) cls.push('off');
        inner = cap(BN[t.b].name, t.lv) + (st[t.u] ? '<div class="tstop">停工</div>' : '');
      }
      if (tr) inner += `<span class="ttr ${tr}">${M.TRAITS[tr].name}</span>`;
      if (t && qTiles[t.b]) inner += '<i class="qmark" data-act="openQuiz">!</i>';
      if (i === baseSel && moveFrom < 0) cls.push('sel');
      if (moveFrom >= 0) { if (i === moveFrom) cls.push('from'); else if (isOpen && i !== M.HQ_TILE) cls.push('target'); }
      h += `<div class="${cls.join(' ')}" data-act="tile" data-i="${i}" style="${style}">${inner}</div>`;
    }
    // 相邻加成标记：画在两块地中间
    for (const m of M.adjMarks(P)) {
      const r = Math.floor(m.a / M.BASE_COLS), c = m.a % M.BASE_COLS;
      const pos = m.b === m.a + 1
        ? `left:calc(${c + 1} * (100% - 2 * var(--tg)) / 3 + ${c + 0.5} * var(--tg));top:calc(${r + 0.5} * var(--th) + ${r} * var(--tg))`
        : `left:calc(${c + 0.5} * (100% - 2 * var(--tg)) / 3 + ${c} * var(--tg));top:calc(${r + 1} * var(--th) + ${r + 0.5} * var(--tg))`;
      h += `<i class="amark ${m.good ? 'g' : 'r'}${m.on ? '' : ' dim'}" style="${pos}">${m.good ? '+' : '−'}</i>`;
    }
    return h + '</div></div>';
  }
  function boxCard() {
    const bx = P.box, free = M.boxFreeToday(P, Date.now());
    return `<div class="card2 boxCard">${UI_IMG.ui_box ? `<img class="boxMini" src="${uimg('ui_box')}" alt="">` : ''}<div class="bci"><div class="title">补给箱</div>
      <div class="muted">补给券 ${P.tickets}（开一次 ${M.BOX_COST} 张）· 再开 ${10 - bx.pity10} 次必出史诗，${40 - bx.pity40} 次必出传说</div>
      <div class="btnRow"><button class="small" data-act="boxFree" ${free ? '' : 'disabled'}>${free ? '免费开 1 次' : '今日免费已用'}</button>
        <button class="small alt" data-act="box" data-n="1" ${P.tickets >= M.BOX_COST ? '' : 'disabled'}>开 1 次</button>
        <button class="small alt" data-act="box" data-n="10" ${P.tickets >= M.BOX_COST * 10 ? '' : 'disabled'}>开 10 次</button></div></div></div>`;
  }
  function pageBase() {
    const mv = moveFrom >= 0 ? `<div class="note">搬迁${BN[M.baseOf(P).tiles[moveFrom].b].name}：点目标地块（空地，或者和别的建筑互换）<button class="small alt" data-act="bMoveCancel">取消</button></div>` : '';
    const map = powerStrip() + quizStrip() + mv + baseGrid() + '<div class="muted btip">点空地建造，点建筑升级、搬迁、拆除，进去用原来的功能（研究、城防、武器、载具、制作）。两块地中间的 ＋ 是相邻加成。</div>';
    if (desk) {
      const right = baseSel >= 0 ? tilePanel(baseSel) : baseSummary();
      return `<div class="cols"><div class="colA sticky">${map}</div><div class="colB">${right}</div></div>`;
    }
    if (baseSel >= 0) return '<button class="alt back" data-act="bBack">‹ 返回基地</button>' + tilePanel(baseSel);
    return map;
  }
  // 电脑版右栏（没选地块时）：基地概况
  function baseSummary() {
    const B = M.baseOf(P), st = M.stoppedSet(P);
    let h = `<div class="card2"><div class="title">基地概况</div><div class="muted">左边点地块：空地建造，建筑升级、搬迁、拆除，进去用研究、城防、武器、载具、制作。</div>`;
    h += `<div class="kv2"><span>指挥部</span><span>Lv ${B.hq} · 开放 ${M.openTiles(B.hq).length} / 14 块地 · 建筑最高 Lv${M.bCap(P)}</span></div>`;
    for (const k of M.B_ORDER) {
      const list = B.tiles.filter(t => t && t.b === k);
      h += `<div class="kv2"><span>${BN[k].name}</span><span>${list.length ? list.map(t => 'Lv' + t.lv + (st[t.u] ? '（停工）' : '')).join('、') : '<span class="no">没盖</span>'}</span></div>`;
    }
    return h + `<div class="kv2"><span>前哨产出上限</span><span>${M.collectCap(P)} 小时</span></div></div>`;
  }
  function tilePanel(i) {
    const B = M.baseOf(P);
    if (i === M.HQ_TILE) return hqPanel();
    if (!M.tileOpen(P, i)) return `<div class="card2"><div class="title">没开放的地块</div><div class="muted">指挥部升到 Lv${M.tileUnlockLv(i)} 开放。</div>${traitLine(i)}</div>`;
    const t = B.tiles[i];
    if (!t) return buildList(i);
    return bPanel(i, t) + ({ lab: labPanel, workshop: defPanel, armory: pageArmory, hangar: pageHangar, depot: () => depotPanel() + '<h3>补给箱</h3>' + boxCard() }[t.b] || (() => ''))();
  }
  function buildList(i) {
    let h = `<div class="card2"><div class="title">空地 · 建造</div>${traitLine(i)}<div class="muted">建造、升级立即完成；拆除全额返还；搬迁免费。</div></div>`;
    for (const k of M.B_ORDER) {
      const d = BN[k];
      if (!d.multi && M.findB(P, k)) continue;
      const why = M.buildBlock(P, i, k), c = M.bCost(k, 1);
      const fx = M.tileEffects(P, i, k, 1);
      h += `<div class="up bitem">${bImg(k) ? `<img class="bsw pic" src="${bImg(k)}" alt="">` : `<div class="bsw" style="--bc:${d.color}">${d.name[0]}</div>`}<div class="info"><div class="n">${d.name}${d.multi ? '<small>可以盖多座</small>' : ''}</div><div class="d">${d.desc}</div>
        <div class="c">${costSpan2(c)} · ${k === 'gen' ? '电力 +' + M.GEN_POWER : '耗电 ' + M.bUseOf({ b: k, lv: 1 })}</div>${fxLines(fx)}</div>
        <button class="small" data-act="bBuild" data-b="${k}" data-i="${i}" ${why ? 'disabled' : ''}>${why && why !== '资源不够' ? why : '建造'}</button></div>`;
    }
    return h;
  }
  function bPanel(i, t) {
    const d = BN[t.b], off = !!M.stoppedSet(P)[t.u];
    let h = `<div class="card2">${bImg(t.b) ? `<img class="bpic${off ? ' off' : ''}" src="${bImg(t.b)}" alt="">` : ''}<div class="title">${d.name}${off ? ' <span class="tagN">停工</span>' : ''}<span class="lv">Lv ${t.lv} / ${M.B_MAX}</span></div><div class="muted">${d.desc}</div>`;
    h += `<div class="kv2"><span>现在</span><span>${levelText(t.b, t.lv)}</span></div>`;
    if (t.lv < M.B_MAX) h += `<div class="kv2"><span>下一级</span><span>${levelText(t.b, t.lv + 1)}</span></div>`;
    h += `<div class="kv2"><span>${t.b === 'gen' ? '供电' : '耗电'}</span><span>${t.b === 'gen' ? '+' + M.GEN_POWER * t.lv : M.bUseOf(t)}</span></div>`;
    h += traitLine(i, t.b);
    const fx = M.tileEffects(P, i, t.b, t.lv);
    if (fx.length) h += `<div class="kv2"><span>相邻加成</span><span>${fxLines(fx)}</span></div>`;
    if (t.b === 'dorm') h += `<div class="kv2"><span>容量</span><span>${M.dormCap(P, i, t)} 人</span></div>`;
    h += postRows(t);
    if (off) h += `<div class="alert" style="margin-top:8px">停工中：电力不够。${d.kind === 'func' ? '已有的等级照常生效，但不能升级、不能制作。' : '自身效果和给出的相邻加成都失效。'}</div>`;
    if (t.lv < M.B_MAX) {
      const why = M.upBlock(P, i), c = M.bCost(t.b, t.lv + 1), du = M.bUseOf({ b: t.b, lv: t.lv + 1 }) - M.bUseOf(t);
      const sub = why && why !== '资源不够' ? `<span class="no">${why}</span>` : costSpan2(c) + (t.b === 'gen' ? ' · 电力 +' + M.GEN_POWER : ' · 耗电 +' + du);
      h += `<button data-act="bUp" data-i="${i}" ${why ? 'disabled' : ''}>升到 Lv${t.lv + 1}<small style="display:block;font-size:13px;margin-top:2px">${sub}</small></button>`;
    }
    const dw = M.demolishBlock(P, i), ref = M.bSpent(t.b, t.lv);
    h += `<div class="btnRow"><button class="alt" data-act="bMove" data-i="${i}">搬迁<small>和别的地块互换，免费</small></button>
      <button class="alt" data-act="bDemo" data-i="${i}" ${dw ? 'disabled' : ''}>${dw || (demoArmed === i ? '再点一次：确认' : '拆除')}<small>返还 金币 ${fmt(ref.coin)}${ref.parts ? ' · 零件 ' + fmt(ref.parts) : ''}</small></button></div>`;
    return h + '</div>';
  }
  function hqPanel() {
    const B = M.baseOf(P), st = M.stoppedSet(P), bc = M.bossCount(P);
    const gens = B.tiles.reduce((s, t) => s + (t && t.b === 'gen' ? M.GEN_POWER * t.lv : 0), 0), plant = M.liberated(P, M.PLANT_ID);
    let h = `<div class="card2">${bImg('hq') ? `<img class="bpic" src="${bImg('hq')}" alt="">` : ''}<div class="title">指挥部<span class="lv">Lv ${B.hq} / ${M.HQ_MAX}</span></div><div class="muted">固定在中间，不能拆、不能搬。等级决定开放几块地、其它建筑最高几级、基础电力。</div>`;
    h += `<div class="kv2"><span>开放地块</span><span>${M.openTiles(B.hq).length} / 14</span></div>`;
    h += `<div class="kv2"><span>建筑等级上限</span><span>Lv ${M.bCap(P)}</span></div>`;
    h += `<div class="kv2"><span>供电</span><span>指挥部 ${M.HQ_POWER0 + M.HQ_POWER * B.hq} + 发电机 ${gens}${plant ? ' + 发电厂 ' + M.PLANT_POWER : ''} = <b>${M.powerSupply(P)}</b></span></div>`;
    h += `<div class="kv2"><span>耗电</span><span>功能建筑 2 / 级，仓库、宿舍 1 / 级 = <b>${M.powerUse(P)}</b></span></div>`;
    h += `<div class="kv2"><span>人口</span><span>指挥部 ${M.POP_BASE} + 宿舍 = <b>${M.popCap(P)}</b></span></div>`;
    if (!plant) h += `<div class="kv2"><span>发电厂</span><span>收复港口的发电厂：电力 +${M.PLANT_POWER}</span></div>`;
    if (B.hq < M.HQ_MAX) {
      const n = B.hq + 1, c = M.HQ_COST[n], why = M.hqBlock(P);
      h += `<div class="kv2"><span>下一级</span><span>再开 2 块地、电力 +${M.HQ_POWER}${n <= M.B_MAX ? '、建筑上限 Lv' + n : ''}</span></div>`;
      h += `<div class="kv2"><span>条件</span><span style="color:${bc >= n - 1 ? '#9fe07a' : '#ff6a5a'}">打过 ${n - 1} 个区域 BOSS（已打 ${bc}）</span></div>`;
      h += `<button data-act="hqUp" ${why ? 'disabled' : ''}>升到 Lv${n}<small style="display:block;font-size:13px;margin-top:2px">${why && why !== '资源不够' ? `<span class="no">${why}</span>` : costSpan2({ coin: c[0], parts: c[1] })}</small></button>`;
    }
    h += '</div>';
    const cons = B.prio.map(u => B.tiles.find(t => t && t.u === u)).filter(t => t && M.bUseOf(t) > 0);
    if (cons.length > 1) {
      h += `<div class="card2"><div class="title">停工顺序</div><div class="muted">电力不够时从最下面开始停工（港口的发电厂失守、轮回后会掉 ${M.PLANT_POWER} 电力）。点 ↑ 往前挪。</div>`;
      cons.forEach((t, k) => {
        h += `<div class="prow${st[t.u] ? ' off' : ''}"><span>${k + 1}. ${BN[t.b].name} Lv${t.lv}</span><span class="muted">耗电 ${M.bUseOf(t)}${st[t.u] ? ' · <span class="no">停工</span>' : ''}</span>
          <button class="small alt" data-act="prioUp" data-u="${t.u}" ${k ? '' : 'disabled'}>↑</button></div>`;
      });
      h += '</div>';
    }
    return h;
  }
  // ================= 人员：幸存者、岗位、待安置 =================
  const JB = M.JOBS;
  // 头像：ui_p_<职业>_<m/f>；没有图用职业色块 + 字
  function face(p, big) {
    const id = 'ui_p_' + p.job + '_' + (p.sex ? 'f' : 'm'), src = uimg(id);
    return `<span class="pface${big ? ' big' : ''}" style="--rc:${rarColor(p.rar)};--jc:${JB[p.job].color}">${src ? `<img src="${src}" alt="">` : `<b>${JB[p.job].name.charAt(0)}</b>`}</span>`;
  }
  const rarTag = p => `<span class="prar" style="--rc:${rarColor(p.rar)}">${RARITY[p.rar].name}</span>`;
  const talTxt = p => (p.tal || []).map(k => `<span class="ptal" title="${M.TALENTS[k].text}">${M.TALENTS[k].name}</span>`).join('');
  // 岗位 key → { 建筑名, 效果文字 }
  function slotInfo(keys, key) {
    const s = keys[key];
    if (!s) return null;
    const lvl = M.baseOf(P).tiles[s.i];
    return { s, name: BN[s.b].name + (M.postCount(lvl) > 1 ? ' ' + (s.k + 1) + ' 号岗' : ''), off: !!M.stoppedSet(P)[s.u] };
  }
  const fitTag = (p, b) => M.jobFits(p.job, b) ? '<span class="tagE">对口</span>' : '<span class="pmis">不对口 40%</span>';
  const peopleDot = () => {
    const D = M.peopleOf(P), keys = M.postFix(P), free = Object.keys(keys).some(k => !M.personAt(P, k));
    return D.wait.length > M.waitMax(P) || (D.wait.length && D.list.length < M.popCap(P)) || (free && D.list.some(p => !p.post));
  };
  function personRow(p, keys, btn) {
    const si = p.post ? slotInfo(keys, p.post) : null;
    const where = si ? `在${si.name}${si.off ? '（停工）' : ''} · ${M.POSTS[si.s.b].text(M.postVal(p, si.s.b))}` : p.where === 'wait' || M.peopleOf(P).wait.indexOf(p) >= 0 ? '待安置' : '<span class="no">空闲</span>';
    return `<div class="up pp" data-act="person" data-id="${p.id}">${face(p)}<div class="info"><div class="n">${esc(p.n)} ${rarTag(p)}<small>${JB[p.job].name}</small></div>
      <div class="d">${where}</div>${(p.tal || []).length ? `<div class="c">${talTxt(p)}</div>` : ''}</div>${btn || ''}</div>`;
  }
  function pagePeople() {
    const D = M.peopleOf(P), cap = M.popCap(P), keys = M.postFix(P), slots = M.postSlots(P);
    const idle = D.list.filter(p => !p.post).length, freeSlots = slots.filter(s => !M.personAt(P, s.key)).length;
    let h = `<div class="card2"><div class="title">人员<span class="lv">${D.list.length} / ${cap}</span></div>`;
    h += `<div class="kv2"><span>人口</span><span>${D.list.length} / ${cap}（指挥部 ${M.POP_BASE} + 宿舍 ${cap - M.POP_BASE}）</span></div>`;
    h += `<div class="kv2"><span>岗位</span><span>${slots.length - freeSlots} / ${slots.length} 有人${idle ? ` · <b style="color:#ffd34a">${idle} 人空闲</b>` : ''}</span></div>`;
    if (D.wait.length) h += `<div class="kv2"><span>待安置</span><span style="color:${D.wait.length > M.waitMax(P) ? '#ff6a5a' : '#ffd34a'}">${D.wait.length} / ${M.waitMax(P)}</span></div>`;
    if (D.list.length) h += `<button data-act="pAuto" ${slots.length ? '' : 'disabled'}>一键安排<small style="display:block;font-size:13px;margin-top:2px">按对口和品质重新排所有人</small></button>`;
    else h += `<div class="muted" style="margin-top:8px">攻城第一次收复据点会救回幸存者：普通据点 1 人，有全局加成的据点 1 人（至少蓝），BOSS 据点 2 人（1 人至少紫）。守住反扑也有 20% 概率救回 1 人。</div>`;
    h += '</div>';
    if (D.wait.length) {
      const room = D.list.length < cap;
      h += `<h3>待安置</h3>${D.wait.length > M.waitMax(P) ? `<div class="alert">待安置最多 ${M.waitMax(P)} 人：遣散，或者替换掉名单里的人。</div>` : `<div class="muted btip">人满了，盖宿舍或升宿舍就能住进来；待安置的人不能上岗。</div>`}`;
      for (const p of D.wait) h += personRow(p, keys, room ? `<button class="small" data-act="pAdmit">住进来</button>` : `<button class="small alt" data-act="pSwap" data-id="${p.id}">替换</button>`);
    }
    if (D.list.length) {
      h += '<h3>名单</h3>';
      const list = D.list.slice().sort((a, b) => b.rar - a.rar || M.JOB_ORDER.indexOf(a.job) - M.JOB_ORDER.indexOf(b.job));
      for (const p of list) h += personRow(p, keys);
    }
    let r = '';
    if (slots.length) {
      r += '<h3>岗位</h3><div class="card2">';
      for (const s of slots) {
        const p = M.personAt(P, s.key), si = slotInfo(keys, s.key);
        r += `<div class="prow${si.off ? ' off' : ''}" data-act="slot" data-key="${s.key}"><span>${si.name}${si.off ? ' <span class="no">停工</span>' : ''}</span>
          <span class="muted">${p ? `${esc(p.n)} · ${M.POSTS[s.b].text(M.postVal(p, s.b))}` : '<span class="no">空</span>'}</span><button class="small alt">›</button></div>`;
      }
      r += '</div>';
    }
    r += '<h3>职业</h3><div class="card2">';
    for (const j of M.JOB_ORDER) r += `<div class="kv2"><span style="color:${JB[j].color}">${JB[j].name}</span><span>${JB[j].posts.length ? JB[j].posts.map(b => BN[b].name).join('、') : ''}${JB[j].later ? `<span class="muted">${JB[j].posts.length ? '；' : ''}${JB[j].later}</span>` : ''}</span></div>`;
    r += `<div class="muted" style="margin-top:6px">对口岗位拿 100% 效果，不对口 40%。品质倍率 白 1 / 绿 1.3 / 蓝 1.7 / 紫 2.2 / 金 3。蓝、紫带 1 条特长，金带 2 条。</div></div>`;
    return desk ? `<div class="cols"><div class="colA">${h}</div><div class="colB">${r}</div></div>` : h + r;
  }
  let dismissArmed = 0;
  function personSheet(id) {
    const D = M.peopleOf(P), keys = M.postFix(P), p = D.list.concat(D.wait).find(x => x.id === id);
    if (!p) return '<div class="muted">这个人已经不在了。</div>' + CLOSE;
    const inWait = D.wait.indexOf(p) >= 0;
    let h = `<div class="phead">${face(p, true)}<div><div class="big" style="font-size:24px">${esc(p.n)}</div><div>${rarTag(p)} <b style="color:${JB[p.job].color}">${JB[p.job].name}</b> · ${p.sex ? '女' : '男'}</div></div></div>`;
    h += `<div class="kv2"><span>对口</span><span>${JB[p.job].posts.map(b => BN[b].name).join('、') || ''}${JB[p.job].later ? `<span class="muted">${JB[p.job].posts.length ? '；' : ''}${JB[p.job].later}</span>` : ''}</span></div>`;
    h += `<div class="kv2"><span>品质倍率</span><span>× ${M.P_RAR_MUL[p.rar]}</span></div>`;
    for (const k of p.tal || []) h += `<div class="kv2"><span>特长 · ${M.TALENTS[k].name}</span><span>${M.TALENTS[k].text}</span></div>`;
    if (inWait) h += `<div class="alert" style="margin-top:8px">待安置：人满了，住进名单才能上岗。</div>`;
    else {
      const si = p.post ? slotInfo(keys, p.post) : null;
      h += `<div class="kv2"><span>现在</span><span>${si ? `${si.name} · ${M.POSTS[si.s.b].text(M.postVal(p, si.s.b))}` : '空闲'}</span></div>`;
      const slots = M.postSlots(P).map(s => ({ s, v: M.postMul(p, s.b) })).sort((a, b) => b.v - a.v);
      if (slots.length) {
        h += '<h3>派到</h3>';
        for (const { s } of slots) {
          const o = M.personAt(P, s.key), si2 = slotInfo(keys, s.key), here = p.post === s.key;
          h += `<div class="up"><div class="info"><div class="n">${si2.name} ${fitTag(p, s.b)}</div><div class="d">${M.POSTS[s.b].text(M.postVal(p, s.b))}</div>
            <div class="c">${o ? (here ? '就是这里' : '现在是 ' + esc(o.n) + '，会换下来') : '空岗位'}${si2.off ? ' · <span class="no">停工中，暂时没效果</span>' : ''}</div></div>
            <button class="small${here ? ' alt' : ''}" data-act="pAssign" data-id="${p.id}" data-key="${here ? '' : s.key}">${here ? '撤下' : '派驻'}</button></div>`;
        }
      } else h += '<div class="muted">基地里还没有带岗位的建筑。</div>';
    }
    const dv = M.dismissValue(P, p);
    h += `<button class="alt" data-act="pDismiss" data-id="${p.id}">${dismissArmed === p.id ? '再点一次：确认遣散' : '遣散'}<small>给金币 ${fmt(dv)}，人就走了</small></button>`;
    return h + CLOSE;
  }
  function slotSheet(key) {
    const keys = M.postFix(P), si = slotInfo(keys, key);
    if (!si) return '<div class="muted">这个岗位已经没了。</div>' + CLOSE;
    const D = M.peopleOf(P), cur = M.personAt(P, key);
    let h = `<div class="big" style="font-size:24px">${si.name} · 岗位</div><div class="muted">${M.POSTS[si.s.b].text(M.POSTS[si.s.b].v)}（白色、对口时），× 品质倍率</div>`;
    if (si.off) h += '<div class="alert" style="margin-top:8px">建筑停工中，岗位暂时没效果。</div>';
    h += `<div class="kv2"><span>现在</span><span>${cur ? `${esc(cur.n)} · ${M.POSTS[si.s.b].text(M.postVal(cur, si.s.b))}` : '空'}</span></div>`;
    if (cur) h += `<button class="alt" data-act="pAssign" data-id="${cur.id}" data-key="">撤下 ${esc(cur.n)}</button>`;
    const cand = D.list.filter(p => p !== cur).sort((a, b) => M.postMul(b, si.s.b) - M.postMul(a, si.s.b));
    if (cand.length) h += '<h3>换人</h3>';
    for (const p of cand) {
      const ps = p.post ? slotInfo(keys, p.post) : null;
      h += `<div class="up">${face(p)}<div class="info"><div class="n">${esc(p.n)} ${rarTag(p)} ${fitTag(p, si.s.b)}</div><div class="d">${M.POSTS[si.s.b].text(M.postVal(p, si.s.b))}</div><div class="c">${ps ? '现在在' + ps.name : '空闲'}${(p.tal || []).length ? ' · ' + talTxt(p) : ''}</div></div>
        <button class="small" data-act="pAssign" data-id="${p.id}" data-key="${key}">派驻</button></div>`;
    }
    if (!D.list.length) h += '<div class="muted" style="margin-top:8px">还没有幸存者：攻城第一次收复据点会救回来。</div>';
    return h + CLOSE;
  }
  // 待安置满了，或者点了「替换」：选名单里的一个人换走
  let swapIn = 0;
  function swapSheet() {
    const D = M.peopleOf(P), keys = M.postFix(P), pin = D.wait.find(p => p.id === swapIn);
    if (!pin) return '<div class="muted">这个人已经不在待安置里了。</div>' + CLOSE;
    let h = `<div class="big" style="font-size:24px">替换</div><div class="muted">遣散名单里的一个人（给金币），${esc(pin.n)}住进来并接手他的岗位。</div>` + personRow(pin, keys);
    h += '<h3>换走谁</h3>';
    const list = D.list.slice().sort((a, b) => a.rar - b.rar);
    for (const p of list) h += personRow(p, keys, `<button class="small alt" data-act="pSwapDo" data-out="${p.id}">换走<small>+${fmt(M.dismissValue(P, p))}</small></button>`);
    return h + CLOSE;
  }
  function overflowSheet() {
    const D = M.peopleOf(P), keys = M.postFix(P);
    if (D.wait.length <= M.waitMax(P)) return `<div class="big" style="font-size:24px">处理好了</div><div class="muted">待安置还剩 ${D.wait.length} 人。</div>` + CLOSE;
    let h = `<div class="big" style="font-size:24px">待安置满了</div><div class="alert" style="margin-top:8px">待安置最多 ${M.waitMax(P)} 人，现在 ${D.wait.length} 人：遣散 ${D.wait.length - M.waitMax(P)} 个，或者替换掉名单里的人。</div>`;
    for (const p of D.wait) h += personRow(p, keys, `<span class="pbtns"><button class="small alt" data-act="pSwap" data-id="${p.id}">替换</button><button class="small alt" data-act="pDismissNow" data-id="${p.id}">遣散<small>+${fmt(M.dismissValue(P, p))}</small></button></span>`);
    return h + CLOSE;
  }
  // 建筑面板里的岗位行
  function postRows(t) {
    const n = M.postCount(t);
    if (!n) return '';
    const keys = M.postFix(P);
    let h = '';
    for (let k = 0; k < n; k++) {
      const key = t.u + ':' + k, p = M.personAt(P, key);
      h += `<div class="kv2 pslot" data-act="slot" data-key="${key}"><span>岗位${n > 1 ? ' ' + (k + 1) : ''}</span><span>${p ? `${face(p)} ${esc(p.n)} · ${M.POSTS[t.b].text(M.postVal(p, t.b))}` : `<span class="no">空</span> · ${M.POSTS[t.b].text(M.POSTS[t.b].v)} 起`} ›</span></div>`;
    }
    if (M.BUILDINGS[t.b].kind === 'func' && t.lv < M.B_MAX) h += `<div class="kv2"><span></span><span class="muted">Lv5 多一个岗位</span></div>`;
    return h;
  }

  // ---------- 武器库 / 机库（基地建筑里打开） ----------
  const costSpan = (have, need, name) => `<span class="${have < need ? 'no' : ''}">${name} ${fmt(need)}</span>`;
  function weaponStats(d) {
    if (d.kind === 'flame') return `持续喷射，射程 ${d.range}`;
    if (d.kind === 'rail') return `每 ${d.interval} 秒一发，贯穿整条直线`;
    return `每秒 ${(1 / d.interval).toFixed(1)} 次${d.pellets > 1 ? ' × ' + d.pellets + ' 发' : ''} · 单发 ×${d.dmg}${d.pierce ? ' · 穿透 ' + d.pierce : ''}`;
  }
  function pageArmory() {
    const cap = M.weaponCaps(P), cw = M.curWeapon(P);
    let h = `<h3>主武器</h3><div class="muted">主武器决定射速、弹道和伤害方式。等级花金币，每级伤害 +4%；星级花零件和蓝图，每星伤害 +15%。蓝图：BOSS 掉给出战的那把，补给箱和扫荡随机给已解锁的。现在最高 Lv${cap.lv}、${cap.star} 星。</div><div class="grid">`;
    for (const id of Object.keys(WEAPONS)) {
      const d = WEAPONS[id], w = M.weaponState(P, id), un = M.weaponUnlocked(P, id), on = cw === id;
      h += `<div class="card2" style="margin-top:8px;${on ? 'border-color:#ffd34a' : ''}"><div class="title">${d.name}${on ? ' <span class="tagE">出战中</span>' : ''}
        <span class="stars lv" style="color:#ffd34a;font-size:17px">${un ? '★'.repeat(w.star) + '<span class="off">' + '★'.repeat(M.WEAPON_STAR_MAX - w.star) + '</span>' : ''}</span></div>
        ${UI_IMG['ui_w_' + id] ? `<img class="wimg${un ? '' : ' lock'}" src="${uimg('ui_w_' + id)}" alt="">` : ''}<div class="muted">${d.desc}</div>`;
      if (!un) {
        const r = M.REGIONS.find(x => x.id === M.WEAPON_UNLOCK[id]);
        h += `<div class="kv2"><span>解锁</span><span class="no">打过${r.name} BOSS</span></div></div>`;
        continue;
      }
      h += `<div class="kv2"><span>弹道</span><span>${weaponStats(d)}</span></div>`;
      h += `<div class="kv2"><span>等级</span><span>Lv ${w.lv} / ${M.WEAPON_LV_MAX} · 伤害 ×${M.weaponMul(P, id).toFixed(2)}</span></div>`;
      h += `<div class="kv2"><span>蓝图</span><span>${w.bp}</span></div>`;
      const lc = M.weaponLvCost(w.lv), sc = M.weaponStarCost(w.star);
      const lvFull = w.lv >= M.WEAPON_LV_MAX, stFull = w.star >= M.WEAPON_STAR_MAX, lg = M.armGate(P, id), sg = M.armGate(P, id, true);
      h += `<div class="btnRow">${on ? '' : `<button class="small" data-act="wEquip" data-id="${id}">出战</button>`}
        <button class="small alt" data-act="wLv" data-id="${id}" ${!lvFull && !lg && P.coins >= lc.coin ? '' : 'disabled'}>${lvFull ? '等级满' : '升级<small>' + (lg ? `<span class="no">${lg}</span>` : costSpan(P.coins, lc.coin, '金币')) + '</small>'}</button>
        <button class="small alt" data-act="wStar" data-id="${id}" ${!stFull && !sg && P.parts >= sc.parts && w.bp >= sc.bp ? '' : 'disabled'}>${stFull ? '星级满' : '升星<small>' + (sg ? `<span class="no">${sg}</span>` : costSpan(P.parts, sc.parts, '零件') + ' · ' + costSpan(w.bp, sc.bp, '蓝图')) + '</small>'}</button></div></div>`;
    }
    return h + '</div>';
  }
  function pageHangar() {
    const cv = M.useVehicle(P);
    let h = `<h3>载具</h3><div class="muted">带 1 辆载具进战斗，冷却好了自动出击，不用操作。建造和升级花零件和金币，每级载具伤害 +8%；攻城时它带队，每级车队血量再 +2%。现在载具最高 Lv${M.vehLvCap(P)}。</div><div class="grid">`;
    for (const id of Object.keys(VEHICLES)) {
      const d = VEHICLES[id], v = P.garage[id], on = cv === id, gate = M.vehGate(P, id);
      h += `<div class="card2" style="margin-top:8px;${on ? 'border-color:#ffd34a' : ''}"><div class="title">${d.name}${on ? ' <span class="tagE">出战中</span>' : ''}${v ? `<span class="lv">Lv ${v.lv} / ${M.VEH_LV_MAX}</span>` : ''}</div>
        ${UI_IMG['ui_v_' + id] ? `<img class="wimg vimg${v ? '' : ' lock'}" src="${uimg('ui_v_' + id)}" alt="">` : ''}<div class="muted">${d.desc}</div><div class="kv2"><span>冷却</span><span>${d.cd} 秒</span></div>`;
      if (!v) {
        const c = M.VEH_BUILD[id];
        h += `<div class="btnRow"><button data-act="vBuild" data-id="${id}" ${!gate && P.parts >= c.parts && P.coins >= c.coin ? '' : 'disabled'}>建造<small>${gate ? `<span class="no">${gate}</span>` : costSpan(P.parts, c.parts, '零件') + ' · ' + costSpan(P.coins, c.coin, '金币')}</small></button></div></div>`;
        continue;
      }
      const c = M.vehLvCost(v.lv), full = v.lv >= M.VEH_LV_MAX, ok = M.vehAllowed(P, id);
      h += `<div class="btnRow">${ok ? `<button class="small${on ? ' alt' : ''}" data-act="vEquip" data-id="${on ? '' : id}">${on ? '不带' : '出战'}</button>` : ''}
        <button class="small alt" data-act="vLv" data-id="${id}" ${!full && !gate && P.parts >= c.parts && P.coins >= c.coin ? '' : 'disabled'}>${full ? '等级满' : '升级<small>' + (gate ? `<span class="no">${gate}</span>` : costSpan(P.parts, c.parts, '零件') + ' · ' + costSpan(P.coins, c.coin, '金币')) + '</small>'}</button></div></div>`;
    }
    return h + '</div>';
  }

  // ---------- 装备 ----------
  // 装备页上半：立绘在中间，装备槽左右各 3 个（没有立绘图时用原来的 3 × 2 文字槽）
  function gearDoll() {
    const cell = s => {
      const it = M.itemById(P, P.equip[s.k]);
      return `<div class="dslot${it ? '' : ' none'}" data-act="${it ? 'item' : ''}" data-id="${it ? it.id : ''}" style="--q:${it ? rarColor(it.rar) : '#3a3c30'}">
        ${UI_IMG['ui_g_' + s.k] ? `<img src="${uimg('ui_g_' + s.k)}" alt="">` : `<b>${s.name}</b>`}${it && it.enh ? `<i class="enh">+${it.enh}</i>` : ''}<em>${it ? M.mainText(it) : s.name}</em></div>`;
    };
    const half = Math.ceil(M.SLOTS.length / 2);
    return `<div class="doll"><div class="dcol">${M.SLOTS.slice(0, half).map(cell).join('')}</div>
      <div class="dhero"><img src="${uimg('ui_hero')}" alt=""><div class="dpw">${ico('ui_res_power', '战力', 'sm')}${fmt(myPower())}</div></div>
      <div class="dcol">${M.SLOTS.slice(half).map(cell).join('')}</div></div>`;
  }
  function pageGear() {
    let h = '<div class="cols even"><div class="colA">';
    if (UI_IMG.ui_hero) h += gearDoll();
    else {
      h += '<div class="slots">';
      for (const s of M.SLOTS) {
        const it = M.itemById(P, P.equip[s.k]);
        h += `<div class="slot" data-act="${it ? 'item' : ''}" data-id="${it ? it.id : ''}" style="border-color:${it ? rarColor(it.rar) : '#30353b'}">
          ${ico('ui_g_' + s.k, '', 'sico' + (it ? '' : ' off'))}<div class="s">${s.name}</div>${it ? `<div class="nm" style="color:${rarColor(it.rar)}">${esc(itemName(it))}</div><div class="m">${M.mainText(it)}</div>` : '<div class="m" style="margin-top:8px">空</div>'}</div>`;
      }
      h += '</div>';
    }
    h += `<div class="btnRow"><button data-act="autoEquip">一键穿最好的</button><button class="alt" data-act="merge">一键合成</button><button class="alt" data-act="salvageLow">拆解白绿</button></div>`;
    h += `<div class="muted">背包 ${P.bag.length} / ${M.BAG_MAX}。3 件同品质（未装备）合成 1 件高一档的。背包满了新掉的装备直接拆成金币。</div></div><div class="colB">`;
    const list = P.bag.slice().sort((a, b) => b.rar - a.rar || M.itemScore(b) - M.itemScore(a));
    h += '<div class="bag">' + (list.length ? list.map(it => `<div class="it" data-act="item" data-id="${it.id}">
      ${UI_IMG['ui_g_' + it.slot] ? `<img class="bico" src="${uimg('ui_g_' + it.slot)}" style="border-color:${rarColor(it.rar)}" alt="">` : `<span class="dot" style="background:${rarColor(it.rar)}"></span>`}<span class="nm" style="color:${rarColor(it.rar)}">${esc(itemName(it))}</span>
      ${M.isEquipped(P, it) ? '<span class="tagE">已装备</span>' : ''}${it.isNew ? '<span class="tagN">新</span>' : ''}
      <span class="m">${M.mainText(it)}<br>${it.aff.length} 条词条</span></div>`).join('') : (uimg('ui_empty_bag') ? `<img class="emptyImg" src="${uimg('ui_empty_bag')}" alt="">` : '') + '<div class="muted" style="padding:12px 0;text-align:center">还没有装备。打据点、杀精英、开补给箱会掉。</div>') + '</div></div></div>';
    return h;
  }

  function openItem(id) {
    sheetFn = null; sheetBack = null;
    const it = M.itemById(P, id);
    if (!it) return;
    it.isNew = false; saveP();
    const eq = M.isEquipped(P, it);
    const pwNow = myPower();
    const alt = Object.assign({}, P, { equip: Object.assign({}, P.equip, { [it.slot]: it.id }) });
    const pwIf = M.power(M.bonus(alt));
    const ec = M.enhCost(it);
    let h = (UI_IMG['ui_g_' + it.slot] ? `<img class="bigico" src="${uimg('ui_g_' + it.slot)}" style="border-color:${rarColor(it.rar)}" alt="">` : '') +
      `<div class="big" style="color:${rarColor(it.rar)};font-size:24px">${esc(itemName(it))}</div>`;
    h += `<div class="kv2"><span>主属性</span><span>${M.mainText(it)}</span></div>`;
    for (const a of it.aff) {
      const ex = a.k.indexOf('ex_') === 0;
      h += `<div class="kv2"><span>${ex ? '<span style="color:#ffc23a">★ 专属</span>' : '词条'}</span><span>${M.affText(a)}</span></div>`;
    }
    h += `<div class="kv2"><span>强化</span><span>Lv ${it.enh} / ${M.ENH_MAX}（每级主属性 +15%）</span></div>`;
    h += eq ? `<button class="alt" data-act="unequip" data-k="${it.slot}">卸下</button>`
      : `<button data-act="equip" data-id="${it.id}">装备（战力 ${fmt(pwNow)} → ${fmt(pwIf)}）</button>`;
    h += `<button class="alt" data-act="enhance" data-id="${it.id}" ${it.enh < M.ENH_MAX && P.coins >= ec ? '' : 'disabled'}>${it.enh >= M.ENH_MAX ? '已强化满' : '强化（金币 ' + fmt(ec) + '）'}</button>`;
    h += `<button class="alt" data-act="salvage" data-id="${it.id}" ${eq ? 'disabled' : ''}>拆解（+${fmt(M.salvageValue(it))} 金币）</button>`;
    h += `<button class="alt" data-act="close">关闭</button>`;
    $('sheetBody').innerHTML = h;
    show('sheet', true);
  }

  // 通用弹窗：显示一串奖励
  function openRewards(title, lines) {
    sheetFn = null; sheetBack = null;
    $('sheetBody').innerHTML = `<div class="big" style="font-size:24px">${title}</div>` + lines.map(l => `<div class="kv2">${l}</div>`).join('') +
      '<button class="alt" data-act="close">好</button>';
    show('sheet', true);
    reveal($('sheetBody').querySelectorAll('.kv2'), 0.06, 0.12);
    rollNums($('sheetBody'), 0.2);
  }

  // 开补给箱：箱子抖 → 炸开发光（颜色看开到的最好品质）→ 东西一行行出来
  function openBox(out) {
    sheetFn = null;
    const rarOf = r => r.kind === 'item' ? r.item.rar : r.kind === 'bp' ? 2 : 0;
    const best = Math.max(0, ...out.map(rarOf));
    $('sheetBody').innerHTML = `<div class="boxOpen r${best}"><div class="rays"></div><div class="glow"></div>
      ${UI_IMG.ui_box ? `<img class="boxImg shake" src="${uimg('ui_box')}" alt="">` : '<div class="boxPh shake"></div>'}</div><div class="boxList"></div>`;
    show('sheet', true);
    AUD.play('box_shake');
    setTimeout(() => {
      const bo = $('sheetBody').querySelector('.boxOpen');
      if (!bo || !$('sheet').classList.contains('show')) return;
      bo.classList.add('open');
      AUD.play('box_open', best); AUD.vibe(best >= 3 ? [30, 40, 70] : 20);
      const list = $('sheetBody').querySelector('.boxList');
      list.innerHTML = `<div class="big" style="font-size:24px;margin-top:0">补给箱 ×${out.length}</div>` +
        out.map(r => { const k = rarOf(r); return `<div class="kv2${k >= 3 ? ' hi' : ''}" style="--hc:${k >= 3 ? RARITY[k].color + '40' : 'transparent'}">${boxLine(r)}</div>`; }).join('') +
        '<button class="alt" data-act="close">好</button>';
      reveal(list.querySelectorAll('.kv2'), out.length > 5 ? 0.07 : 0.12, 0.1);
      rollNums(list, 0.2);
    }, 640);
  }
  const itemLine = it => `<span style="color:${rarColor(it.rar)};font-weight:700">${esc(itemName(it))}</span><span>${M.mainText(it)}</span>`;

  $('sheet').onclick = e => {
    if (e.target === $('sheet')) { closeSheet(); return; }
    const b = e.target.closest('[data-act]');
    if (!b || b.disabled) return;
    const id = +b.dataset.id, act = b.dataset.act;
    if (act === 'close') { closeSheet(); return; }
    if (act === 'equip') M.equip(P, id);
    else if (act === 'unequip') M.unequip(P, b.dataset.k);
    else if (act === 'enhance') { const ok = M.enhance(P, id); saveP(); renderBase(); openItem(id); AUD.play(ok ? 'ui_up' : 'ui_deny'); if (ok) flash('#sheetBody .bigico'); return; }
    else if (act === 'salvage') M.salvage(P, [id]);
    else { onAct(e); return; }   // 其它按钮和页面里的一样处理
    saveP(); closeSheet();
  };

  function upOk(sel, box) { AUD.play('ui_up'); AUD.vibe(8); flash(sel, box); }

  // ---------- 补给站（基地建筑里打开）：制作消耗品 ----------
  function depotPanel() {
    const n = M.supplySlots(P), disc = M.craftDisc(P);
    let h = `<h3>制作</h3><div class="muted">出战前在出战页的补给槽里选，现在能带 ${n} 个，开局时消耗。零件来自工厂类前哨、补给箱。${disc ? `<span style="color:#9fe07a">制作花费 -${pctTxt(disc)}</span>` : ''}</div><div class="grid">`;
    for (const s of M.SUPPLIES) {
      const c = M.craftCost(P, s), gate = M.craftBlock(P, s), can = !gate && P.parts >= c.parts && P.coins >= c.coin;
      h += `<div class="up">${ico('ui_s_' + s.id, '', 'uico' + (M.supplyOpen(P, s) ? '' : ' off'))}<div class="info"><div class="n">${s.name}<small>库存 ${P.supplies[s.id] || 0}</small></div><div class="d">${s.text}</div>
        <div class="c">${gate ? `<span class="no">${gate}</span>` : `<span class="${P.parts < c.parts ? 'no' : ''}">零件 ${c.parts}</span> · <span class="${P.coins < c.coin ? 'no' : ''}">金币 ${fmt(c.coin)}</span>`}</div></div>
        <button class="small" data-act="craft" data-id="${s.id}" ${can ? '' : 'disabled'}>制作</button></div>`;
    }
    return h + '</div>';
  }

  function boxLine(r) {
    if (r.kind === 'item') return r.items.length ? itemLine(r.item) : `<span>${esc(itemName(r.item))}</span><span>背包满，拆成 ${fmt(r.salvaged)} 金币</span>`;
    if (r.kind === 'bp') return `<span>蓝图 · ${WEAPONS[r.weapon].name}</span><span>+${r.amount}</span>`;
    return `<span>${resTxt(r.kind, PRODN[r.kind])}</span><span>+${fmt(r.amount)}</span>`;
  }

  // ================= 答题工单 =================
  // 工单弹卡：一张接一张答；qRes 是刚答完的那一张（结果、解析、奖励），点「下一张」清掉
  let qRes = null;
  const SUB_TAG = { E: '嵌入式', M: '机械汽车', P: '物理数学' };
  const LETTERS = 'ABCD';
  const lvStars = n => '★'.repeat(n) + `<span class="off">${'★'.repeat(5 - n)}</span>`;
  const qResKeys = res => ['coin', 'parts', 'fuel', 'chips'].filter(k => res[k] > 0);
  function qRewardLines(res, rp, boost) {
    const out = qResKeys(res).map(k => `<div class="kv2"><span>${resTxt(k, PRODN[k])}${PRODN[k]}</span><span>+${fmt(res[k])}</span></div>`);
    if (rp) out.push(`<div class="kv2"><span>研发点</span><span>+${rp}</span></div>`);
    if (boost) out.push(`<div class="kv2"><span>${esc(boost.name)}</span><span>双倍产出 ${boost.h} 小时</span></div>`);
    return out;
  }
  function qPreviewText(pv) {
    const parts = qResKeys(pv.res).map(k => `${PRODN[k]} +${compact(pv.res[k])}`);
    if (pv.rp) parts.push(`研发点 +${pv.rp}`);
    if (pv.boost) parts.push(`${esc(M.NODES[pv.boost.id].name)}双倍 ${pv.boost.h} 小时`);
    return parts.join(' · ') || '暂时没有产出可拿（先收复据点）';
  }
  const qFig = v => v.fig ? `<div class="qfig">${QFIG.draw(v.fig)}</div>` : '';
  function quizHead(v) {
    return `<div class="qhead"><span class="qkind ${v.src.kind}">${v.src.kind === 'prod' ? '生产工单' : '研发工单'} · ${esc(v.src.name)}</span>${v.rev ? '<span class="qrev">复习</span>' : ''}`
      + `<span class="qsub">${SUB_TAG[v.sub]}</span><span class="qlv stars">${lvStars(v.lv)}</span></div>`;
  }
  function quizFoot() {
    const Qz = Q.ensure(P), n = Qz.cards.length, cp = Q.cap(P);
    const nx = !settings.quizOn ? ' · 已在设置里关掉，不再补单' : Qz.t ? ` · 下一张 <b data-end="${Qz.t}"></b>` : n >= cp ? ' · 满了，答掉才会补' : '';
    return `<div class="qfoot">工单 ${n} / ${cp}${nx}</div>`;
  }
  function quizSheet() {
    const Qz = Q.ensure(P);
    if (qRes) {
      const R = qRes, v = R.v;
      let h = `<div class="qstamp ${R.ok ? 'ok' : R.skip ? 'skip' : 'no'}">${R.ok ? '答对' : R.skip ? '看解析' : '答错'}</div>` + quizHead(v)
        + `<div class="qtxt qscene">${esc(v.scene)}</div>${qFig(v)}<div class="qtxt qq">${esc(v.q)}</div>`;
      h += '<div class="qopts done">' + v.opts.map((o, i) => `<div class="qopt ${i === v.ans ? 'right' : i === R.choice ? 'wrong' : ''}"><i>${LETTERS[i]}</i><span>${esc(o)}</span></div>`).join('') + '</div>';
      h += `<div class="qwhy qtxt"><b>解析</b>${esc(v.why)}</div>`;
      const lines = qRewardLines(R.res, R.rp, R.boost);
      h += lines.length ? `<div class="qrw">${R.dbl ? '<div class="qdbl">连对奖励 ×2</div>' : ''}${lines.join('')}</div>` : '<div class="qrw none">这张没有奖励</div>';
      const notes = [];
      if (R.box === 1) notes.push('进了错题本，1 天后再出');
      else if (R.box > 1) notes.push(`复习答对，${Q.BOX_DAYS[R.box - 1]} 天后再复习一次`);
      if (R.mastered) notes.push('这题掌握了，移出错题本');
      if (R.newDbl) notes.push(`连对 ${Q.STREAK_N} 题：下一张奖励翻倍`);
      else if (R.ok && R.streak) notes.push(`连对 ${R.streak}，再对 ${Q.STREAK_N - R.streak} 题下一张翻倍`);
      if (notes.length) h += `<div class="qnote">${notes.join('<br>')}</div>`;
      h += `<div class="qbtns"><button class="small alt" data-act="qFlag" data-id="${v.id}">${Qz.flag.indexOf(v.id) >= 0 ? '已标记：这题有问题' : '这题有问题'}</button></div>`;
      if (Qz.cards.length) h += `<button data-act="qNext">下一张（还有 ${Qz.cards.length} 张）</button>`;
      return h + quizFoot() + CLOSE;
    }
    if (!Qz.cards.length) {
      return '<div class="big" style="font-size:24px">答题工单</div><div class="qempty">工单都处理完了。</div>' + quizFoot()
        + (Object.keys(Qz.box).length ? '<button class="alt" data-act="qBook">看错题本</button>' : '') + CLOSE;
    }
    const v = Q.view(Qz.cards[0]), pv = Q.preview(P, Qz.cards[0]);
    let h = quizHead(v) + `<div class="qwho">${esc(v.who)}：</div><div class="qtxt qscene">${esc(v.scene)}</div>${qFig(v)}<div class="qtxt qq">${esc(v.q)}</div>`;
    h += '<div class="qopts">' + v.opts.map((o, i) => `<button class="qopt" data-act="qAns" data-c="${i}"><i>${LETTERS[i]}</i><span>${esc(o)}</span></button>`).join('') + '</div>';
    h += `<div class="qpre">${pv.dbl ? '<b>×2</b>' : ''}答对：${qPreviewText(pv)}</div>`;
    h += `<div class="qbtns"><button class="small alt" data-act="qSkip">不会，看解析</button>${Qz.streak ? `<span class="qstreak">连对 ${Qz.streak}</span>` : ''}</div>`;
    return h + quizFoot() + CLOSE;
  }
  function openQuiz() { qRes = null; openSheet(quizSheet); }
  // 基地页地块图上方：工单数和下一张倒计时
  function quizStrip() {
    const Qz = Q.ensure(P);
    if (!Qz.on) return '';
    const n = Qz.cards.length;
    return `<div class="qstrip" data-act="openQuiz"><span class="qsi">!</span><span>答题工单 <b>${n}</b> / ${Q.cap(P)}</span>`
      + `<span class="sp"></span>${settings.quizOn && Qz.t ? `<small>下一张 <b data-end="${Qz.t}"></b></small>` : ''}<span class="qgo">${n ? '去答题' : '错题本'}</span></div>`;
  }
  // 任务页：错题本和答题统计
  function pageQuizBook() {
    const Qz = Q.ensure(P), st = Qz.stats, now = Date.now();
    const rate = (a, b) => b ? Math.round(a / b * 100) + '%' : '—';
    let h = `<div class="muted">答错和按「不会」的题进错题本，1 / 3 / 7 / 21 天后作为工单复习；连续答对 4 次算掌握。</div>`;
    h += `<div class="card2"><div class="title">答题统计</div>
      <div class="kv2"><span>答过</span><span>${st.n} 张（答对 ${st.right}、不会 ${st.skip}、答错 ${st.wrong}）</span></div>
      <div class="kv2"><span>正确率</span><span>${rate(st.right, st.n)}</span></div>
      ${Object.keys(Q.SUBS).map(k => `<div class="kv2"><span>${Q.SUBS[k]}</span><span>${rate(st.bySub[k][1], st.bySub[k][0])}（${st.bySub[k][0]} 张）</span></div>`).join('')}
      <div class="kv2"><span>已掌握</span><span>${Qz.mastered} 题</span></div>
      <div class="kv2"><span>研发点</span><span>${Qz.rp}（攒着，工程学开放后使用）</span></div>
      <div class="kv2"><span>连对</span><span>${Qz.streak}${Qz.dbl ? ' · 下一张奖励翻倍' : ''}</span></div></div>`;
    const list = Q.book(P);
    h += `<h3>错题本（${list.length}）</h3>`;
    if (!list.length) h += '<div class="muted">没有错题。</div>';
    for (const q of list) {
      const due = q.box.due <= now ? '已到期，等下一张工单' : `${Math.max(1, Math.round((q.box.due - now) / 864e5))} 天后复习`;
      h += `<details class="qbook"><summary><span class="qsub">${SUB_TAG[q.sub]}</span><span class="qtxt qs">${esc(q.q)}</span><small class="qtxt">第 ${q.box.lv} 档 · ${due}</small></summary>
        <div class="qtxt qscene">${esc(q.scene)}${q.gen ? '（数字每次不同，这是一道示例）' : ''}</div>${qFig(q)}<div class="qtxt"><b>答案：</b>${esc(q.right)}</div><div class="qwhy qtxt"><b>解析</b>${esc(q.why)}</div></details>`;
    }
    if (Qz.flag.length) {
      h += `<h3>标记有问题的题（${Qz.flag.length}）</h3><div class="muted">复制下面的文字发给维护的人。</div>
        <textarea id="flagTxt" readonly>${esc(Qz.flag.map(id => { const s = Q.sample(id); return s ? `${id}：${s.scene}${s.q}` : id; }).join('\n'))}</textarea>
        <div class="btnRow"><button class="alt" data-act="copyFlags">复制</button><button class="alt" data-act="clearFlags">清空标记</button></div>`;
    }
    return h;
  }

  // ---------- 任务 ----------
  function pageTask() {
    const now = Date.now(), d = M.dailyEnsure(P, now);
    const dDot = d.tasks.some(t => !t.claimed && t.prog >= t.goal) || (!d.bonus && d.tasks.every(t => t.claimed));
    const qDue = Object.keys(Q.ensure(P).box).some(id => P.quiz.box[id].due <= now);
    const h0 = segBar(taskTab, 'taskTab', [['daily', '每日', dDot], ['ach', '成就', achReady()], ['codex', '图鉴'], ['quiz', '错题本', qDue]]);
    if (taskTab === 'ach') return h0 + pageAch();
    if (taskTab === 'quiz') return h0 + pageQuizBook();
    if (taskTab === 'codex') return h0 + pageCodex();
    return h0 + pageDaily(now, d);
  }
  function pageAch() {
    let h = '<div class="muted">一次性的长期目标，完成后点领取。</div><div class="grid">';
    for (const a of M.ACH) {
      const done = !!P.ach[a.id], ok = a.check(P);
      const rw = [a.r.tickets ? '补给券 +' + a.r.tickets : '', a.r.chips ? '芯片 +' + a.r.chips : ''].filter(Boolean).join('、');
      h += `<div class="up">${ico('ui_badge', '', 'uico' + (done ? '' : ok ? '' : ' off'))}<div class="info"><div class="n">${a.t}</div><div class="c">${rw}</div></div>
        <button class="small" data-act="claimAch" data-id="${a.id}" ${ok && !done ? '' : 'disabled'}>${done ? '已领' : ok ? '领取' : '未完成'}</button></div>`;
    }
    return h + '</div>';
  }
  function pageCodex() {
    const T = M.CODEX_TIERS;
    let h = `<div class="muted">每种僵尸累计击杀 ${T.map(fmt).join(' / ')} 只，对它伤害永久 +${M.CODEX_VS.map(v => v * 100).join(' / ')}%。第一次拿到某个进化，芯片 +10。</div><h3>僵尸</h3><div class="grid">`;
    for (const k of Object.keys(ENEMIES)) {
      const e = ENEMIES[k], n = P.codex.kills[k] || 0, t = M.codexTier(n), goal = T[t];
      const pt = PORTRAIT[k] && window.ZD_ASSETS && window.ZD_ASSETS[PORTRAIT[k]] ? `<img class="uico face${n ? '' : ' off'}" src="assets/${PORTRAIT[k]}.webp" alt="">` : '';
      h += `<div class="up">${pt}<div class="info"><div class="n">${pt ? '' : `<span class="dot" style="display:inline-block;width:12px;height:12px;border-radius:6px;background:${n ? e.color : '#444'};margin-right:6px"></span>`}${n ? e.name : '？？？'}<small>${'★'.repeat(t)}${'☆'.repeat(T.length - t)}</small></div>
        <div class="c">击杀 ${fmt(n)}${goal ? ' / ' + fmt(goal) : '（满）'}${t ? ' · 对它伤害 +' + M.CODEX_VS[t - 1] * 100 + '%' : ''}</div>
        ${goal ? `<div class="prog"><div style="width:${Math.min(100, n / goal * 100)}%"></div></div>` : ''}</div></div>`;
    }
    h += `</div><h3>进化（${Object.keys(P.codex.evos).length} / ${DATA.EVOS.length}）</h3><div class="bag grid">`;
    for (const ev of DATA.EVOS) {
      const got = !!P.codex.evos[ev.id];
      h += `<div class="it"><span class="dot" style="background:${got ? '#ffc23a' : '#444'}"></span><span class="nm" style="color:${got ? '#ffc23a' : '#888'}">${got ? ev.name : '？？？'}</span><span class="m">${got ? ev.text : SKILLS[ev.skill].name + '的进化'}</span></div>`;
    }
    return h + '</div>';
  }
  function pageDaily(now, d) {
    const rw = M.taskReward(P);
    let h = `<div class="muted">每天换 3 个任务（${d.date}）。每个奖励 补给券 +${rw.tickets}、金币 +${fmt(rw.coins)}。</div>`;
    d.tasks.forEach((t, i) => {
      const done = t.prog >= t.goal;
      h += `<div class="up"><div class="info"><div class="n">${esc(t.text)}</div><div class="c">${fmt(t.prog)} / ${fmt(t.goal)}</div>
        <div class="prog"><div style="width:${t.prog / t.goal * 100}%"></div></div></div>
        <button class="small" data-act="claim" data-i="${i}" ${done && !t.claimed ? '' : 'disabled'}>${t.claimed ? '已领' : '领取'}</button></div>`;
    });
    const all = d.tasks.every(t => t.claimed);
    h += `<div class="up"><div class="info"><div class="n">全部完成</div><div class="d">补给券 +3、芯片 +${Math.round(5 * M.REGION_MUL[M.topRegionIdx(P)])}；连续 7 天再送补给券 +10</div>
      <div class="c">连续完成 ${d.streak} 天</div></div>
      <button class="small" data-act="claimBonus" ${all && !d.bonus ? '' : 'disabled'}>${d.bonus ? '已领' : '领取'}</button></div>`;
    return h;
  }

  // ---------- 设置 ----------
  function pageSet() {
    let h = `<div class="sw">
      <label><input type="checkbox" data-set="speed2" ${settings.speed2 ? 'checked' : ''}>2 倍速</label>
      <label><input type="checkbox" data-set="nums" ${settings.nums ? 'checked' : ''}>伤害数字</label>
      <label><input type="checkbox" data-set="fps" ${settings.fps ? 'checked' : ''}>显示帧率</label>
      <label><input type="checkbox" data-set="art" ${settings.art ? 'checked' : ''}>贴图画面</label>
      <label><input type="checkbox" data-set="sound" ${settings.sound ? 'checked' : ''}>音效</label>
      <label><input type="checkbox" data-set="vibe" ${settings.vibe ? 'checked' : ''}>震动</label></div>
      <div class="muted">手机卡顿可以关掉「贴图画面」，换回几何画法。震动只在安卓上有效。</div>
      <h3>答题工单</h3><div class="sw"><label><input type="checkbox" data-set="quizOn" ${settings.quizOn ? 'checked' : ''}>补工单</label></div>
      ${segBar(settings.quizLv || 0, 'quizLv', [[-1, '偏易'], [0, '标准'], [1, '偏难']])}
      <div class="muted">关掉后不再补新工单，已有的留着。难度：偏易 / 偏难把出题难度整体降低 / 提高一档。</div>
      <h3>画面清晰度</h3>${segBar(settings.res, 'res', [['low', '流畅'], ['std', '标准'], ['high', '高清']])}
      <div class="muted">标准：和贴图本身一样清楚。流畅：像素更少，手机发烫、电脑同时在跑重活时用。高清：按屏幕满分辨率画，大屏上更吃显卡。</div>`;
    h += `<h3>存档备份</h3><div class="muted">存档在这台手机的浏览器里。定期复制下面这段文字存到备忘录，换手机或丢档时导入。</div>
      <textarea id="expTxt" readonly>${esc(M.exportText(P))}</textarea><button class="alt" data-act="copy">复制存档</button>`;
    h += `<h3>导入存档</h3><textarea id="impTxt" placeholder="粘贴以 ZD2: 开头的存档文字"></textarea>
      <div class="muted" id="impMsg"></div><button class="alt" data-act="import">${importArmed ? '再点一次：覆盖当前存档' : '导入'}</button>`;
    h += `<h3>统计</h3><div class="kv2"><span>局数</span><span>${P.stats.runs}（胜 ${P.stats.wins}）</span></div>
      <div class="kv2"><span>击杀</span><span>${fmt(P.stats.kills)}</span></div>
      <div class="kv2"><span>补给箱</span><span>开过 ${P.box.opened} 次</span></div>`;
    h += `<button class="alt" data-act="stress">性能压测（300 只怪）</button>`;
    h += `<button class="alt" data-act="bench">性能测试<small>自动跑 10 组对照，约 40 秒，最后出一张表（截图发给开发者）</small></button>`;
    return h;
  }

  // ---------- 基地里的点击和输入 ----------
  function onAct(e) {
    const b = e.target.closest('[data-act]');
    if (!b || b.disabled || !b.dataset.act) return;
    const act = b.dataset.act, now = Date.now();
    const hideSheet = () => { sheetFn = null; sheetBack = null; show('sheet', false); };
    if (act === 'node' || act === 'siegeGo') {
      selNode = b.dataset.id; regionIdx = M.REGIONS.findIndex(r => r.id === M.NODES[selNode].region); hideSheet(); renderBase();
    }
    else if (act === 'region') { regionIdx = +b.dataset.r; selNode = null; hideSheet(); renderBase(); }
    // ----- 出战页的弹卡 -----
    else if (act === 'nodeInfo') openSheet(nodeSheet);
    else if (act === 'regionInfo') openSheet(regionSheet);
    else if (act === 'openProd') openSheet(prodSheet);
    else if (act === 'openBoxCard') openSheet(boxSheet);
    else if (act === 'openAbyss') openSheet(() => abyssCard(!!load(KEY_RUN, null), Date.now()) + CLOSE);
    else if (act === 'openFree') openSheet(() => freeBlock(!!load(KEY_RUN, null)) + CLOSE);
    else if (act === 'openRebirth') openSheet(() => rebirthCard() + CLOSE);
    else if (act === 'openCfg') openSheet(cfgSheet);
    // ----- 答题工单 -----
    else if (act === 'openQuiz') openQuiz();
    else if (act === 'qAns' || act === 'qSkip') {
      if (qRes || !Q.ensure(P).cards.length) return;
      const R = Q.answer(P, 0, act === 'qSkip' ? -1 : +b.dataset.c, now, qOpt());
      saveP();
      if (!R) { renderBase(); return; }
      qRes = R; renderBase();
      AUD.play(R.ok ? 'ui_claim' : R.skip ? 'ui_open' : 'ui_deny'); if (R.ok) AUD.vibe(R.dbl ? [20, 40, 30] : 12);
      const sb = $('sheetBody'); sb.scrollTop = 0;
      reveal(sb.querySelectorAll('.qrw .kv2'), 0.08, 0.25); rollNums(sb, 0.3);
    }
    else if (act === 'qNext') { qRes = null; $('sheetBody').scrollTop = 0; drawSheet(); }
    else if (act === 'qFlag') { Q.toggleFlag(P, b.dataset.id); saveP(); drawSheet(); }
    else if (act === 'qBook') { taskTab = 'quiz'; tab = 'task'; qRes = null; sheetFn = null; show('sheet', false); toTop = true; renderBase(); pageEnter(); }
    else if (act === 'copyFlags') {
      const t = $('flagTxt'); t.select();
      try { navigator.clipboard.writeText(t.value).then(() => { b.textContent = '已复制'; }, () => { document.execCommand('copy'); b.textContent = '已复制'; }); } catch (err) { b.textContent = '长按上面的文字手动复制'; }
    }
    else if (act === 'clearFlags') { Q.ensure(P).flag.length = 0; saveP(); renderBase(); }
    else if (act === 'quizLv') { settings.quizLv = +b.dataset.v; saveSettings(); renderBase(); }
    else if (act === 'openPick') { const k = b.dataset.k; openSheet(() => pickSheet(k)); }
    // ----- 人员 -----
    else if (act === 'person') { const id = +b.dataset.id; dismissArmed = 0; openSheet(() => personSheet(id)); }
    else if (act === 'slot') { const key = b.dataset.key; openSheet(() => slotSheet(key)); }
    else if (act === 'goPeople') { tab = 'people'; hideSheet(); toTop = true; renderBase(); pageEnter(); }
    else if (act === 'pAuto') { M.autoAssign(P); saveP(); AUD.play('ui_equip'); renderBase(); }
    else if (act === 'pAssign') { if (M.assign(P, +b.dataset.id, b.dataset.key)) { saveP(); AUD.play('ui_equip'); } renderBase(); }
    else if (act === 'pAdmit') { M.admit(P); saveP(); AUD.play('ui_claim'); renderBase(); }
    else if (act === 'pDismiss') {
      const id = +b.dataset.id;
      if (dismissArmed !== id) { dismissArmed = id; drawSheet(); return; }
      dismissArmed = 0; M.dismiss(P, id); saveP(); AUD.play('ui_claim'); hideSheet(); renderBase();
    }
    else if (act === 'pDismissNow') { M.dismiss(P, +b.dataset.id); saveP(); AUD.play('ui_claim'); renderBase(); }
    else if (act === 'pSwap') { swapIn = +b.dataset.id; openSheet(swapSheet); }
    else if (act === 'pSwapDo') {
      M.replacePerson(P, swapIn, +b.dataset.out); saveP(); AUD.play('ui_equip');
      if (M.peopleOf(P).wait.length > M.waitMax(P)) openSheet(overflowSheet); else hideSheet();
      renderBase();
    }
    else if (act === 'pick') {
      if (b.classList.contains('off')) { AUD.play('ui_deny'); return; }
      const k = b.dataset.k, v = b.dataset.v;
      if (k === 'weapon') M.setWeapon(P, v); else if (k === 'vehicle') M.setVehicle(P, v); else { settings[k] = v; saveSettings(); }
      saveP(); AUD.play('ui_equip');
      if (k === 'build' || k === 'startSkill') renderBase(); else closeSheet();   // 战前设置选完不关
    }
    else if (act === 'start') startNode(selNode);
    else if (act === 'startFresh') startNode(selNode, true);
    else if (act === 'free') startFree();
    else if (act === 'resume') resumeRun();
    else if (act === 'collect') {
      const g = M.collect(P, now); saveP(); renderBase(); AUD.play('ui_claim');
      openRewards('前哨产出', ['coin', 'parts', 'fuel', 'chips'].filter(k => g[k] > 0).map(k => `<span>${PRODN[k]}</span><span>+${fmt(g[k])}</span>`));
    }
    else if (act === 'sweep') {
      const R = M.sweep(P, selNode, now); saveP(); renderBase();
      AUD.play(R ? 'ui_claim' : 'ui_deny');
      if (R) openRewards('扫荡 ' + M.NODES[selNode].name, [`<span>金币</span><span>+${fmt(R.coins + R.salvaged)}</span>`, `<span>芯片</span><span>+${R.chips}</span>`]
        .concat(R.bp ? [`<span>蓝图 · ${WEAPONS[R.bp.w].name}</span><span>+${R.bp.n}</span>`] : []).concat(R.items.map(itemLine)));
    }
    // ----- 基地地块 -----
    else if (act === 'tile') {
      const i = +b.dataset.i;
      if (moveFrom >= 0) {
        if (i === moveFrom) { baseSel = moveFrom; moveFrom = -1; renderBase(); return; }
        const from = moveFrom;
        // 手机：搬完留在地块图上看结果；电脑：右栏显示搬过去的建筑
        if (M.moveB(P, from, i)) { moveFrom = -1; baseSel = desk ? i : -1; saveP(); renderBase(); AUD.play('ui_equip'); flash(`.tile[data-i="${i}"]`); if (M.baseOf(P).tiles[from]) flash(`.tile[data-i="${from}"]`); }
        else AUD.play('ui_deny');
        return;
      }
      baseSel = i; demoArmed = -1; toTop = true; renderBase();
    }
    else if (act === 'bBack') { baseSel = -1; moveFrom = -1; demoArmed = -1; toTop = true; renderBase(); }
    else if (act === 'bBuild') {
      const i = +b.dataset.i;
      if (M.build(P, i, b.dataset.b)) { saveP(); baseSel = i; toTop = true; renderBase(); upOk(`.tile[data-i="${i}"]`); } else AUD.play('ui_deny');
    }
    else if (act === 'bUp') { const i = +b.dataset.i; if (M.bUpgrade(P, i)) { saveP(); renderBase(); upOk(`.tile[data-i="${i}"]`); flash('[data-act=bUp]', '.card2'); } else AUD.play('ui_deny'); }
    else if (act === 'bMove') { moveFrom = +b.dataset.i; demoArmed = -1; if (!desk) baseSel = -1; toTop = true; renderBase(); }
    else if (act === 'bMoveCancel') { baseSel = moveFrom; moveFrom = -1; renderBase(); }
    else if (act === 'bDemo') {
      const i = +b.dataset.i;
      if (demoArmed !== i) { demoArmed = i; renderBase(); return; }
      demoArmed = -1;
      const r = M.demolish(P, i);
      if (r) { saveP(); renderBase(); AUD.play('ui_salvage'); flash(`.tile[data-i="${i}"]`); } else AUD.play('ui_deny');
    }
    else if (act === 'hqUp') { if (M.hqUp(P)) { saveP(); renderBase(); upOk(`.tile[data-i="${M.HQ_TILE}"]`); flash('[data-act=hqUp]', '.card2'); } else AUD.play('ui_deny'); }
    else if (act === 'prioUp') { if (M.prioUp(P, +b.dataset.u)) { saveP(); renderBase(); } }
    else if (act === 'taskTab') { taskTab = b.dataset.v; renderBase(); }
    else if (act === 'abyss') startAbyss();
    else if (act === 'rebirth') {
      if (!rebirthArmed) { rebirthArmed = true; renderBase(); return; }
      rebirthArmed = false;
      if (M.rebirth(P)) { saveP(); del(KEY_RUN); selNode = null; regionIdx = 0; renderBase(); openRewards(`第 ${P.cycle} 轮回`, ['<span>地图</span><span>已重置，从城郊农场重新开始</span>', `<span>怪物血量</span><span>×${M.cycleHp(P).toFixed(2)}</span>`, `<span>永久加成</span><span>伤害 +${20 * (P.cycle - 1)}%、城墙 +${10 * (P.cycle - 1)}%</span>`, `<span>产出 / 金币</span><span>×${M.cycleGain(P).toFixed(1)}</span>`]); }
    }
    else if (act === 'wEquip') { M.setWeapon(P, b.dataset.id); saveP(); renderBase(); }
    else if (act === 'wLv') { if (M.weaponLvUp(P, b.dataset.id)) { saveP(); renderBase(); upOk(`[data-act=wLv][data-id="${b.dataset.id}"]`, '.card2'); } else AUD.play('ui_deny'); }
    else if (act === 'wStar') { if (M.weaponStarUp(P, b.dataset.id)) { saveP(); renderBase(); upOk(`[data-act=wStar][data-id="${b.dataset.id}"]`, '.card2'); } else AUD.play('ui_deny'); }
    else if (act === 'vBuild') { if (M.buildVehicle(P, b.dataset.id)) { saveP(); renderBase(); upOk(`[data-act=vLv][data-id="${b.dataset.id}"]`, '.card2'); } else AUD.play('ui_deny'); }
    else if (act === 'vEquip') { M.setVehicle(P, b.dataset.id); saveP(); renderBase(); }
    else if (act === 'vLv') { if (M.vehLvUp(P, b.dataset.id)) { saveP(); renderBase(); upOk(`[data-act=vLv][data-id="${b.dataset.id}"]`, '.card2'); } else AUD.play('ui_deny'); }
    else if (act === 'claimAch') {
      const r = M.claimAch(P, b.dataset.id); saveP(); renderBase(); AUD.play(r ? 'ui_claim' : 'ui_deny');
      if (r) openRewards('成就达成', [r.tickets ? `<span>补给券</span><span>+${r.tickets}</span>` : '', r.chips ? `<span>芯片</span><span>+${r.chips}</span>` : ''].filter(Boolean));
    }
    else if (act === 'up') {
      const t = b.dataset.t, def = (t === 'research' ? M.RESEARCH : M.DEFENSE).find(d => d.id === b.dataset.id);
      if (M.upgrade(P, def, t)) { saveP(); renderBase(); upOk(`[data-act=up][data-id="${def.id}"]`, '.up'); } else AUD.play('ui_deny');
    }
    else if (act === 'craft') { if (M.craft(P, b.dataset.id)) { saveP(); renderBase(); upOk(`[data-act=craft][data-id="${b.dataset.id}"]`, '.up'); } else AUD.play('ui_deny'); }
    else if (act === 'boxFree' || act === 'box') {
      const n = act === 'boxFree' ? 1 : +b.dataset.n, out = [];
      for (let i = 0; i < n; i++) { const r = M.openBox(P, now, Math.random, act === 'boxFree'); if (r) out.push(r); }
      const back = sheetFn === boxSheet ? boxSheet : null;
      saveP(); renderBase();
      if (out.length) { openBox(out); sheetBack = back; }
    }
    else if (act === 'claim') { if (M.claimTask(P, now, +b.dataset.i)) { saveP(); renderBase(); AUD.play('ui_claim'); flash(`[data-act=claim][data-i="${b.dataset.i}"]`, '.up'); } else AUD.play('ui_deny'); }
    else if (act === 'claimBonus') {
      const r = M.claimBonus(P, now); saveP(); renderBase(); AUD.play(r ? 'ui_claim' : 'ui_deny');
      if (r) openRewards('今日任务全部完成', [`<span>补给券</span><span>+${r.tickets + r.streakBonus}${r.streakBonus ? '（含连续 7 天奖励）' : ''}</span>`, `<span>芯片</span><span>+${r.chips}</span>`]);
    }
    else if (act === 'item') openItem(+b.dataset.id);
    else if (act === 'autoEquip') { M.autoEquip(P); saveP(); renderBase(); }
    else if (act === 'merge') {
      let n = 0;
      for (let r = 0; r < DATA.GOLD; r++) while (M.mergeOnce(P, r)) n++;
      saveP(); renderBase(); AUD.play(n ? 'ui_up' : 'ui_deny');
    }
    else if (act === 'salvageLow') { M.salvage(P, P.bag.filter(it => it.rar < 2 && !M.isEquipped(P, it)).map(it => it.id)); saveP(); renderBase(); }
    else if (act === 'copy') {
      const t = $('expTxt'); t.select();
      const done = () => { b.textContent = '已复制'; };
      const fallback = () => { try { document.execCommand('copy'); done(); } catch (e2) { b.textContent = '长按上面的文字手动复制'; } };
      try { navigator.clipboard.writeText(t.value).then(done, fallback); } catch (err) { fallback(); }
    }
    else if (act === 'import') {
      try {
        const np = M.importText($('impTxt').value);
        if (!importArmed) { importArmed = true; b.textContent = '再点一次：覆盖当前存档'; return; }
        P = np; saveP(); del(KEY_RUN); importArmed = false; tab = 'map'; selNode = null; regionIdx = -1; baseSel = -1; moveFrom = -1; showBase();
      } catch (err) { $('impMsg').textContent = '导入失败：' + err.message; importArmed = false; }
    }
    else if (act === 'stress') { location.search = '?stress=1'; }
    else if (act === 'bench') { location.search = '?bench=1'; }
    else if (act === 'res') { setRes(b.dataset.v); renderBase(); }
  }
  $('page').addEventListener('click', onAct);

  function onSet(e) {
    const ps = e.target.closest('[data-pset]');
    if (ps) {
      if (e.type !== 'change') return;
      if (ps.dataset.pset === 'weapon') M.setWeapon(P, ps.value); else M.setVehicle(P, ps.value);
      saveP(); renderBase(); return;
    }
    const el = e.target.closest('[data-set]');
    if (!el) return;
    const k = el.dataset.set;
    settings[k] = el.type === 'checkbox' ? el.checked : el.type === 'range' ? +el.value : el.value;
    saveSettings();
    if (k === 'sound' || k === 'vibe') { AUD.set(settings); if (k === 'sound' && settings.sound) { AUD.unlock(); AUD.play('pick'); } }
    if (['diff', 'custom', 'cHp', 'cCount', 'cWall'].indexOf(k) >= 0) refreshFree();
    if (k === 'quizOn' && e.type === 'change') renderBase();
    if ((k === 'sup1' || k === 'sup2') && e.type === 'change') renderBase();
  }
  $('page').addEventListener('input', onSet);
  $('page').addEventListener('change', onSet);
  $('sheet').addEventListener('input', onSet);
  $('sheet').addEventListener('change', onSet);

  // ================= 出战 =================
  // fresh = 不用检查点，从头打
  function startNode(id, fresh) {
    const o = Object.assign(M.nodeGame(P, id), { ctx: { mode: 'node', id, build: settings.build } });
    if (fresh) M.clearCheckpoint(P, id);
    startGame(o, o.mode === 'attack' ? M.takeCheckpoint(P, id) : null);   // 检查点用一次就没了
  }
  function startFree() { startGame({ diff: currentDiff(), waves: DATA.WAVES, terrain: 'plain', weapon: M.curWeapon(P), ctx: { mode: 'free', build: settings.build } }); }
  function startAbyss() { M.abyssEnsure(P, Date.now()); startGame(Object.assign(M.abyssGame(P), { ctx: { mode: 'abyss', build: settings.build } })); }
  function startGame(o, cp) {
    del(KEY_RUN);
    const B = M.bonus(P);
    o.ctx.supplies = M.useSupplies(P, B, [settings.sup1, settings.sup2].slice(0, M.supplySlots(P)).filter(Boolean));
    saveP();
    const base = { H: view.H, showNumbers: settings.nums, B, startSkill: settings.startSkill, vehicle: M.useVehicle(P) };
    o.weapon = M.curWeapon(P);
    if (cp) {
      // 从检查点接着打：技能和等级是当时的，全局加成、载具按现在的
      try { enterGame(Game.fromCheckpoint(cp.snap, Object.assign(base, { ctx: o.ctx }))); return; }
      catch (e) { console.error(e); }
    }
    enterGame(new Game(Object.assign(base, o)));
  }
  function resumeRun() {
    const run = load(KEY_RUN, null);
    if (!run) return renderBase();
    try { enterGame(Game.restore(run, { H: view.H, showNumbers: settings.nums })); }
    catch (e) { console.error(e); del(KEY_RUN); renderBase(); }
  }

  let cpSaved = null;   // 攻城：已经写进存档的检查点
  function enterGame(g) {
    game = g; paused = false; cardsShown = false; ended = false; cpSaved = g.cp;
    game.showNumbers = settings.nums;
    game.setHeight(view.H);
    show('base', false); show('end', false); show('pause', false); show('cards', false); show('sheet', false); sheetFn = null; sheetBack = null;
    show('hudBtns', true); refreshHudBtns();
    show('devPanel', devMode);
    document.body.classList.add('inGame');
    buildSides();
  }

  // ---------- 电脑版战斗两侧信息栏 ----------
  const skillLv = (g, k) => { let lv = 0; for (const id in g.cardLv) if (id.indexOf(k === 'thermo' ? 'th_' : k + '_') === 0) lv += g.cardLv[id]; return lv; };
  function buildSides() {
    $('sideR').innerHTML = `<div class="sz"><div id="srInfo"></div><h4>操作</h4>
      <div class="btns"><button data-sact="auto"></button><button data-sact="speed"></button><button data-sact="pause" class="alt">暂停</button></div>
      <div class="keys"><b>1</b><b>2</b><b>3</b>选卡　<b>R</b>刷新卡牌<br><b>空格</b>暂停 / 继续　<b>A</b>自动选卡　<b>S</b>倍速</div></div>`;
    sideT = 9;
    updateSides(true);
  }
  $('sideR').addEventListener('click', e => {
    const b = e.target.closest('[data-sact]');
    if (!b) return;
    ({ auto: 'btnAuto', speed: 'btnSpeed', pause: 'btnPause' })[b.dataset.sact] && $(({ auto: 'btnAuto', speed: 'btnSpeed', pause: 'btnPause' })[b.dataset.sact]).click();
    updateSides(true);
  });
  let sideT = 0;
  const formName = (k, f) => { const c = DATA.CARDS.find(x => x.skill === k && x.form === f); return c ? c.name : f; };
  function updateSides(force) {
    const on = !!game && sideOk;
    show('sideL', on); show('sideR', on);
    if (!on || (!force && sideT < 0.25)) return;
    sideT = 0;
    const g = game, c = g.ctx, T = TERRAIN[g.terrain] || {};
    const where = g.stress ? '性能压测' : c && c.mode === 'node' && M.NODES[c.id] ? M.NODES[c.id].name : c && c.mode === 'abyss' ? '无尽深渊' : '自由挑战';
    // 左栏：据点、技能、伤害占比
    let h = `<h4>${esc(where)}</h4><div class="sub">${T.name || ''}${T.desc ? ' · ' + T.desc : ''}</div><h4>技能</h4>`;
    for (const k of g.owned) {
      const sk = SKILLS[k], lv = skillLv(g, k);
      const name = k === 'gun' ? g.weapon.name : sk.name;
      const cd = g.cd[k] !== undefined && g.S[k] && g.S[k].cd ? 1 - Math.max(0, Math.min(1, g.cd[k] / g.S[k].cd)) : -1;
      h += `<div class="sk">${ico(k === 'gun' ? 'ui_w_' + g.weaponId : 'ui_sk_' + k, '', 'uico')}<div style="flex:1;min-width:0"><div class="nm">${name}${lv ? `<small>+${lv}</small>` : ''}${g.S[k].form ? `<span class="evo frm">${formName(k, g.S[k].form)}</span>` : ''}${g.evolved(k) ? '<span class="evo">进化</span>' : ''}</div>
        ${cd >= 0 ? `<div class="cdb"><div style="width:${cd * 100}%"></div></div>` : ''}</div></div>`;
    }
    const tot = Object.values(g.dmgBySkill).reduce((a, b) => a + b, 0);
    if (tot > 0) {
      h += '<h4>伤害占比</h4>' + Object.entries(g.dmgBySkill).sort((a, b) => b[1] - a[1]).slice(0, 9).map(([k, v]) => {
        const p = v / tot * 100;
        return `<div class="bar"><span class="n">${DMG_NAME[k] || k}</span><span class="b"><div style="width:${p}%;background:${DMG_COL[k] || '#aaa'}"></div></span><span class="p">${p.toFixed(0)}%</span></div>`;
      }).join('');
    }
    $('sideL').innerHTML = '<div class="sz">' + h + '</div>';
    // 右栏：波次、场面、城墙、载具
    let alive = 0, elite = 0, boss = 0;
    for (const e of g.enemies) if (e.alive) { alive++; if (e.boss) boss++; else if (e.elite) elite++; }
    const m = Math.floor(g.time / 60), sec = Math.floor(g.time % 60), hp = g.wallHp / g.wallMax;
    let r = `<div class="big2">${g.endless ? `深渊 · 第 ${g.wave} 波` : g.attack ? `攻城 · 第 ${g.wave} / ${g.waves} 段` : `第 ${g.wave} / ${g.waves} 波`}</div><div class="sub">用时 ${m}:${String(sec).padStart(2, '0')} · Lv ${g.level}${settings.speed2 ? ' · 2 倍速' : ''}</div>
      <h4>战场</h4><div class="kv2"><span>场上僵尸</span><span>${alive}${elite || boss ? `（精英 ${elite}${boss ? '，BOSS ' + boss : ''}）` : ''}</span></div>
      <div class="kv2"><span>${g.attack ? '这段还没出来' : '本波还没出来'}</span><span>${Math.max(0, g.spawnList.length - g.spawnIdx)}</span></div>
      <div class="kv2"><span>击杀</span><span>${fmt(g.kills)}</span></div><div class="kv2"><span>${ico('ui_res_coin', '', 'sm')}金币</span><span>${fmt(g.coins)}</span></div>
      <h4>${g.attack ? '车队' : '城墙'}</h4><div class="hpb"><div style="width:${hp * 100}%;background:${hp > 0.5 ? '#45c15a' : hp > 0.25 ? '#e0b23a' : '#e0473a'}"></div></div><div class="sub">${fmt(Math.ceil(g.wallHp))} / ${fmt(g.wallMax)}</div>`;
    if (g.vehicle) {
      const V = g.vehicle, rd = 1 - Math.max(0, Math.min(1, V.t / V.def.cd));
      r += `<h4>载具</h4><div class="sk">${ico('ui_v_' + V.id, '', 'uico')}<div style="flex:1"><div class="nm">${V.def.name}</div><div class="cdb"><div style="width:${rd * 100}%"></div></div></div></div>`;
    }
    $('srInfo').innerHTML = r;
    const bs = $('sideR').querySelectorAll('[data-sact]');
    bs[0].textContent = settings.auto ? '自动选卡：开' : '自动选卡：关'; bs[0].className = settings.auto ? '' : 'alt';
    bs[1].textContent = settings.speed2 ? '×2' : '×1'; bs[1].className = settings.speed2 ? '' : 'alt';
  }

  // ---------- 键盘（电脑） ----------
  document.addEventListener('keydown', e => {
    if (e.target.closest && e.target.closest('input, textarea, select')) return;
    if (!game || ended) return;
    const k = e.key.toLowerCase();
    if (cardsShown && game.state === 'choose' && /^[1-4]$/.test(k)) {
      if (+k <= game.cards.length) choose(+k - 1);
      e.preventDefault(); return;
    }
    if (k === 'r' && cardsShown) { if ($('btnReroll').style.display !== 'none' && !$('btnReroll').disabled) $('btnReroll').click(); return; }
    if (k === ' ' || k === 'escape' || k === 'p') { e.preventDefault(); if (paused) $('btnContinue').click(); else openPause(); return; }
    if (k === 'a') { $('btnAuto').click(); updateSides(true); }
    if (k === 's') { $('btnSpeed').click(); updateSides(true); }
  });

  // ---------- 局内按钮 ----------
  function refreshHudBtns() {
    $('btnAuto').classList.toggle('on', settings.auto);
    $('btnSpeed').textContent = settings.speed2 ? '×2' : '×1';
    $('btnSpeed').classList.toggle('on', settings.speed2);
  }
  $('btnAuto').onclick = () => { settings.auto = !settings.auto; saveSettings(); refreshHudBtns(); if (cardsShown && settings.auto) startAutoPick(); };
  $('btnSpeed').onclick = () => { settings.speed2 = !settings.speed2; saveSettings(); refreshHudBtns(); };
  $('btnPause').onclick = () => openPause();

  function openPause() {
    if (!game || ended) return;
    if (game.stress) { location.search = ''; return; }
    paused = true; saveRun();
    const owned = game.owned.map(k => SKILLS[k].name).join('、');
    $('pauseInfo').innerHTML = `第 <b>${game.wave}</b>${game.endless ? '' : ' / ' + game.waves} ${game.attack ? '段' : '波'} · Lv <b>${game.level}</b> · 击杀 <b>${game.kills}</b><br>技能：${owned}`;
    pauseRes();
    show('pause', true);
  }
  const pauseRes = () => { $('pauseRes').innerHTML = '<div class="muted">画面清晰度</div>' + segBar(settings.res, 'res', [['low', '流畅'], ['std', '标准'], ['high', '高清']]); };
  $('pauseRes').addEventListener('click', e => {
    const b = e.target.closest('[data-act=res]');
    if (b) { setRes(b.dataset.v); pauseRes(); }
  });
  $('btnContinue').onclick = () => { paused = false; show('pause', false); };
  $('btnToMenu').onclick = () => { saveRun(); show('pause', false); show('cards', false); clearTimeout(autoTimer); cardsShown = false; showBase(); };
  $('btnGiveUp').onclick = () => { show('pause', false); if (game) { game.state = 'lose'; paused = false; } };

  // ---------- 开发面板（网址加 ?dev=1） ----------
  let devGod = false, devLast = {}, devT = 0;
  $('devWave').onclick = () => { if (game && game.wave < game.waves) { game.enemies.forEach(e => { e.alive = false; }); game.startWave(game.wave + 1); } };
  $('devPick').onclick = () => { if (game) game.pickQueue.push(0); };
  $('devGold').onclick = () => { if (game) game.pickQueue.push(DATA.GOLD); };
  $('devGod').onclick = () => { devGod = !devGod; $('devGod').textContent = '城墙无敌：' + (devGod ? '开' : '关'); };
  function devTick(dt) {
    if (!devMode || !game) return;
    if (devGod) game.wallHp = game.wallMax;
    devT += dt;
    if (devT < 1) return;
    const lines = [];
    for (const k in game.dmgBySkill) lines.push(k.padEnd(10) + ' ' + Math.round((game.dmgBySkill[k] - (devLast[k] || 0)) / devT));
    devLast = Object.assign({}, game.dmgBySkill); devT = 0;
    $('devDps').textContent = 'DPS\n' + lines.join('\n') + '\n怪 ' + game.enemies.length;
  }

  // ---------- 选卡 ----------
  function cardLevelText(c) {
    const R = RARITY[c.rar];
    const rar = `<span class="rar" style="color:${R.dark}">${R.name}</span>`;
    if (c.evo) return rar + ' · 进化';
    if (c.learn) return rar + ' · 新技能';
    if (!c.skill) return rar;
    return `${rar} · ${game.cardLv[c.id] || 0} / ${c.def.max}`;
  }

  function cardImg(c) {
    const id = c.skill === 'gun' ? 'ui_w_' + game.weaponId : c.skill ? 'ui_sk_' + c.skill : c.id === 'repair' ? 'ui_sk_repair' : 'ui_sk_coin';
    return uimg(id);
  }
  function showCards() {
    cardsShown = true;
    const row = $('cardRow'); row.innerHTML = '';
    game.cards.forEach((c, i) => {
      const sk = c.skill ? SKILLS[c.skill] : null;
      const R = RARITY[c.rar];
      const d = document.createElement('div');
      d.className = 'card' + (c.rar === DATA.GOLD ? ' gold' : '');
      d.style.borderColor = R.color;
      d.innerHTML = `${c.learn ? '<div class="tag">新</div>' : c.evo ? '<div class="tag evo">进化</div>' : c.form ? '<div class="tag form">形态</div>' : ''}
        <div class="key">${i + 1}</div><div class="name" style="background:${R.dark}">${c.name}</div>
        <div class="icon${cardImg(c) ? ' img' : ''}${cardImg(c) && c.skill === 'gun' ? ' wide' : ''}" style="${cardImg(c) ? `--ring:${sk ? sk.color : (c.id === 'repair' ? '#7fd17f' : '#ffd34a')}` : `background:${sk ? sk.color : (c.id === 'repair' ? '#7fd17f' : '#ffd34a')}`};${c.evo ? 'border-color:#ffc23a;border-width:5px' : ''}">${cardImg(c) ? `<img src="${cardImg(c)}" alt="">` : sk ? (c.skill === 'gun' ? game.weapon.short : sk.short) : (c.id === 'repair' ? '修' : '金')}</div>
        <div class="desc">${c.text}</div>
        <div class="lv">${cardLevelText(c)}</div>`;
      d.onclick = () => choose(i);
      row.appendChild(d);
    });
    $('cardsLeft').textContent = game.pendingPicks > 1 ? `还有 ${game.pendingPicks - 1} 次选择` : '';
    $('btnReroll').style.display = game.B.rerolls > 0 ? 'block' : 'none';
    $('btnReroll').disabled = game.rerolls <= 0;
    $('btnReroll').textContent = `刷新卡牌（剩 ${game.rerolls} 次）`;
    show('cards', true);
    [0, 80, 160].forEach(ms => setTimeout(() => AUD.play('card_flip'), ms));
    if (settings.auto) startAutoPick(); else { clearTimeout(autoTimer); $('autoBar').firstElementChild.style.width = '0'; }
  }

  $('btnReroll').onclick = () => { if (game && !choosing && game.reroll()) showCards(); };

  function startAutoPick() {
    clearTimeout(autoTimer);
    const bar = $('autoBar').firstElementChild;
    bar.style.transition = 'none'; bar.style.width = '0';
    requestAnimationFrame(() => { bar.style.transition = 'width 1.8s linear'; bar.style.width = '100%'; });
    autoTimer = setTimeout(() => {
      if (!cardsShown || !settings.auto || paused || !game || game.state !== 'choose' || !game.cards) return;
      choose(game.autoPickIndex(game.cards, settings.build));
    }, 1850);
  }

  let choosing = false;
  function choose(i) {
    if (!game || game.state !== 'choose' || choosing) return;
    choosing = true;
    clearTimeout(autoTimer);
    const el = $('cardRow').children[i];
    if (el) el.classList.add('chosen');
    AUD.play('pick'); AUD.vibe(10);
    setTimeout(() => {
      choosing = false;
      if (!game || game.state !== 'choose') return;
      game.pick(game.cards[i]);
      if (game.state === 'choose') showCards();
      else { cardsShown = false; show('cards', false); }
    }, 220);
  }

  // ---------- 结算 ----------
  const DMG_NAME = { convoy: '车头撞击', vehicle: '载具', barrel: '油桶', gun: '主武器', split: '分裂子弹', boombullet: '爆炸子弹', elecbullet: '电磁子弹', lance: '电磁穿刺', air: '空投轰炸', thermo: '温压弹', ice: '冰爆', drone: '无人机', turret: '墙上炮塔', mine: '地雷' };
  const DMG_COL = { convoy: '#8d969e', vehicle: '#9fb3c8', barrel: '#e0662f', gun: SKILLS.gun.color, split: '#ff9d3c', boombullet: '#ffb15a', elecbullet: '#8cc8ff', lance: SKILLS.lance.color, air: SKILLS.air.color, thermo: SKILLS.thermo.color, ice: SKILLS.ice.color, drone: SKILLS.drone.color, turret: '#c9cdd2', mine: '#ff9a3a' };

  function endRun() {
    ended = true; clearTimeout(autoTimer);
    show('cards', false); show('hudBtns', false); show('devPanel', false);
    const win = game.state === 'win';
    AUD.stopAll();
    if (!game.stress) { AUD.play(win || (game.ctx && game.ctx.mode === 'abyss') ? 'win' : 'lose'); if (!win) AUD.vibe([80, 50, 80]); }
    let R = null;
    if (!game.stress) { del(KEY_RUN); R = M.finishRun(P, game, game.ctx, Math.random, Date.now()); saveP(); }
    const c = game.ctx, node = c && c.mode === 'node' ? M.NODES[c.id] : null, abyss = !!(c && c.mode === 'abyss');
    const atk = !!game.attack;
    $('endTitle').textContent = abyss ? `深渊 · 打完第 ${Math.max(0, game.wave - 1)} 波` : atk ? (win ? '据点收复！' : game.loseWhy === 'dark' ? '天黑了，车队撤回' : '车队被打退') : win ? '防线守住了！' : '城墙被攻破';
    $('endTitle').style.color = win || abyss ? '#ffd34a' : '#ff6a5a';
    const m = Math.floor(game.time / 60), s = Math.floor(game.time % 60);
    const kv = [
      ['据点', node ? node.name : abyss ? '无尽深渊' : (game.diff.level ? '自由挑战 · 难度 ' + game.diff.level : '自由挑战 · 自定义')],
      ['打到', game.endless ? `第 ${game.wave} 波` : `第 ${game.wave} / ${game.waves} ${atk ? '段' : '波'}`],
      ['主武器', WEAPONS[game.weaponId].name + (game.vehicle ? ' · ' + VEHICLES[game.vehicle.id].name : '')], ['击杀', game.kills], ['用时', `${m}:${String(s).padStart(2, '0')}`],
    ];
    if (R) {
      if (node && win) kv.push(['星级', `<span class="stars">${starText(R.stars)}</span>${R.newStars ? '（新 +' + R.newStars + '）' : ''}`]);
      kv.push(['金币', '+' + fmt(R.coins) + (win || abyss ? '' : '（失败拿 60%）')]);
      kv.push(['芯片', '+' + R.chips]);
      if (R.tickets) kv.push(['补给券', '+' + R.tickets]);
      if (R.siege === 'defended') kv.push(['反扑', '<span style="color:#7ddc6a">守住了！双倍产出 24 小时</span>']);
      if (R.siege === 'retaken') kv.push(['据点', '<span style="color:#7ddc6a">夺回来了，恢复产出</span>']);
      else if (atk && node && win) kv.push(['前哨', `<span style="color:#7ddc6a">开始产出${PRODN[node.prod]}，以后在这里打守城</span>`]);
      if (R.cp) kv.push(['检查点', `<span style="color:#ffd34a">已保存，下次从第 ${R.cp + 1} 段出发</span>`]);
      if (R.abyss) {
        const A = P.abyss;
        kv.push(['本周最好', `第 ${A.weekBest} 波（历史 ${A.best}）`]);
        if (R.abyss.ms.length) kv.push(['里程碑', `<span style="color:#ffd34a">${R.abyss.ms.join('、')} 波：芯片 +${R.abyss.chips}、补给券 +${R.abyss.tickets}、金币 +${fmt(R.abyss.coins)}</span>`]);
      }
      if (R.bp) kv.push(['蓝图', `${WEAPONS[R.bp.w].name} +${R.bp.n}`]);
      if (R.people && R.people.length) kv.push(['救回', R.people.map(p => `<span style="color:${rarColor(p.rar)}">${esc(p.n)}</span>（${RARITY[p.rar].name}${M.JOBS[p.job].name}${p.where === 'wait' ? '，人满了进待安置' : ''}）`).join('<br>')]);
      if (R.unlocked) kv.push(['新武器', `<span style="color:#ffd34a">${R.unlocked.split(',').map(w => WEAPONS[w].name).join('、')} 解锁！去基地的武器库装备</span>`]);
      if (R.newEvos.length) kv.push(['图鉴', `新进化 ${R.newEvos.map(id => DATA.EVOS.find(e => e.id === id).name).join('、')}（芯片 +${10 * R.newEvos.length}）`]);
    }
    if (c && c.supplies && c.supplies.length) kv.push(['补给', c.supplies.map(id => M.SUPPLIES.find(x => x.id === id).name).join('、')]);
    $('endKv').innerHTML = kv.map(([k, v]) => `<div class="kv"><span>${k}</span><b>${v}</b></div>`).join('');
    const et = $('endTitle'); et.classList.remove('stamp'); void et.offsetWidth; et.classList.add('stamp');
    setTimeout(() => AUD.play('stamp'), 220);
    reveal($('endKv').children, 0.05, 0.3);
    rollNums($('endKv'), 0.5);
    let loot = '';
    if (R && (R.items.length || R.salvaged)) {
      loot = '<div style="margin-top:10px;font-size:14px;color:#aaa">掉落</div>' + R.items.map(it =>
        `<div class="kv2"><span style="color:${rarColor(it.rar)};font-weight:700">${esc(itemName(it))}</span><span>${M.mainText(it)}</span></div>`).join('');
      if (R.salvaged) loot += `<div class="muted">背包满了，有装备直接拆成了 ${fmt(R.salvaged)} 金币</div>`;
    }
    $('endLoot').innerHTML = loot;
    const tot = Object.values(game.dmgBySkill).reduce((a, b) => a + b, 0) || 1;
    $('endBars').innerHTML = Object.entries(game.dmgBySkill).sort((a, b) => b[1] - a[1]).map(([k, v]) => {
      const p = v / tot * 100;
      return `<div class="bar"><span class="n">${DMG_NAME[k] || k}</span><span class="b"><div style="width:${p}%;background:${DMG_COL[k] || '#aaa'}"></div></span><span class="p">${p.toFixed(0)}%</span></div>`;
    }).join('');
    $('btnAgain').textContent = game.stress ? '退出压测' : atk && win ? '巡防一局（守城）' : R && R.cp ? '从检查点再来' : '再打一次';
    show('end', true);
  }
  $('btnAgain').onclick = () => {
    show('end', false);
    if (!game || game.stress) { location.search = ''; return; }
    const c = game.ctx;
    if (c && c.mode === 'node') startNode(c.id); else if (c && c.mode === 'abyss') startAbyss(); else startFree();
  };
  $('btnEndMenu').onclick = () => {
    if (game && game.stress) { location.search = ''; return; }
    show('end', false); showBase();
  };

  // ---------- 存档：切后台 / 锁屏 / 定时 ----------
  function saveRun() {
    if (!game || game.stress || ended || game.state === 'win' || game.state === 'lose') return;
    save(KEY_RUN, game.serialize());
  }
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && game && !ended) { saveRun(); if (!paused && !game.stress) openPause(); }
  });
  window.addEventListener('pagehide', saveRun);
  window.addEventListener('resize', () => {
    view = renderer.resize(); if (game) game.setHeight(view.H);
    if (layoutDesk() && !game) renderBase();
    if (game) updateSides(true);
  });

  // ---------- 主循环 ----------
  let last = performance.now(), fps = 60;
  function frame(now) {
    const raw = (now - last) / 1000; last = now;
    if (raw > 0) fps = fps * 0.95 + Math.min(240, 1 / raw) * 0.05;
    const dt = Math.min(0.05, raw);
    if (game) {
      if (!paused && game.state === 'run') {
        const n = settings.speed2 ? 2 : 1;
        const t0 = performance.now();
        for (let i = 0; i < n && game.state === 'run'; i++) game.update(dt);
        if (bench) bench.up += performance.now() - t0;
      }
      // 攻城：到了新的检查点马上写进存档，中途退出也不丢
      if (game.cp && game.cp !== cpSaved && game.cp.snap && game.ctx && game.ctx.mode === 'node') { cpSaved = game.cp; M.setCheckpoint(P, game.ctx.id, game.cp); saveP(); }
      if (game.state === 'choose' && !cardsShown && !paused) showCards();
      if ((game.state === 'win' || game.state === 'lose') && !ended) endRun();
      devTick(raw);
      const live = !paused && !ended && game.state === 'run';
      const t1 = performance.now();
      renderer.draw(game, { fps: (settings.fps || game.stress) ? fps : 0, art: settings.art, sfx: live ? AUD : null, amb: !ended && !game.stress ? AUD : null });
      if (bench) benchTick(now, performance.now() - t1);
      saveT += raw; sideT += raw;
      if (sideOk) updateSides();
      if (saveT > 3) { saveT = 0; if (!paused) saveRun(); }
    }
    requestAnimationFrame(frame);
  }

  // 离线缓存（GitHub Pages 上生效；预览环境里会被拒绝，忽略）
  if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
    try { navigator.serviceWorker.register('sw.js').catch(() => { /* 不支持就算了 */ }); } catch (e) { /* ignore */ }
    // 新版本缓存装好后接管页面：在基地就刷新一次，打开就是新版；战斗或结算中等回基地再刷新
    const hadSW = !!navigator.serviceWorker.controller;
    let reloaded = false, pendingReload = false;
    const tryReload = () => {
      if (reloaded || game) { pendingReload = true; return; }
      reloaded = true; saveRun(); location.reload();
    };
    navigator.serviceWorker.addEventListener('controllerchange', () => { if (hadSW) tryReload(); });
    setInterval(() => { if (pendingReload && !game) tryReload(); }, 1000);
  }

  // 音效：手机要在第一次点击时解锁
  AUD.set(settings);
  document.addEventListener('pointerdown', () => AUD.unlock(), true);

  // 标题画面：每次打开显示一次（同一个标签页里自动刷新不再显示），点一下进基地，顺便解锁声音
  const titleEl = $('title');
  if (UI_IMG.ui_title) titleEl.style.setProperty('--tbg', `url("${new URL('assets/ui/ui_title.webp', location.href).href}")`);
  if (UI_IMG.ui_title_wide) titleEl.style.setProperty('--tbgw', `url("${new URL('assets/ui/ui_title_wide.webp', location.href).href}")`);
  let titleSeen = false;
  try { titleSeen = sessionStorage.getItem('zd_title') === '1'; } catch (e) { /* 无痕模式 */ }
  if (!stressMode && !titleSeen) show('title', true);
  const LOG = window.ZD_CHANGELOG || [];
  titleEl.querySelector('.tVer').textContent = LOG.length ? `v${LOG[0].v} · 更新记录` : '更新记录';
  $('tLogBody').innerHTML = LOG.map(r => `<div class="ver"><div class="vh"><b>v${r.v}</b>${esc(r.t)}</div><ul>${r.items.map(i => `<li>${esc(i)}</li>`).join('')}</ul></div>`).join('');
  titleEl.onclick = e => {
    const ta = e.target.closest('[data-tact]');
    if (ta && ta.dataset.tact === 'log') { AUD.unlock(); AUD.play('ui_open'); show('tLog', true); $('tLogBody').scrollTop = 0; return; }
    if (ta && ta.dataset.tact === 'close') { AUD.play('ui_click'); show('tLog', false); return; }
    if (e.target.closest('#tLog')) return;     // 看更新记录时点空白处不进游戏
    if (titleEl.classList.contains('out')) return;
    AUD.unlock(); AUD.play('ui_start'); AUD.vibe(15);
    try { sessionStorage.setItem('zd_title', '1'); } catch (e) { /* ignore */ }
    titleEl.classList.add('out');
    setTimeout(() => { show('title', false); titleEl.classList.remove('out'); }, 450);
  };

  // ---------- 性能测试（?bench=1）：压测场景下按顺序跑几组对照，每组先热身 1 秒再量 3 秒 ----------
  // up = 逻辑 update 的 JS 时间，dr = 绘制的 JS 时间，帧 = 两帧之间的实际间隔（含 GPU 和浏览器合成）
  const BENCH = [
    ['100 只 · 切件', { n: 100 }], ['200 只 · 切件', { n: 200 }], ['200 只 · 逐件画（旧）', { n: 200, noCache: 1 }], ['200 只 · 整张图', { n: 200, lod: 1 }],
    ['200 只 · 关伤害数字', { n: 200, noNums: 1 }], ['200 只 · 关叠加特效', { n: 200, noAdd: 1 }], ['200 只 · 低清', { n: 200, den: 0.6 }],
    ['200 只 · 不画怪', { n: 200, noEnemies: 1 }], ['300 只 · 自动整张', { n: 300 }], ['0 只', { n: 0 }],
  ];
  let bench = null;
  function benchSet(i) {
    const c = BENCH[i][1], D = window.__zdPerf;
    for (const k of ['lod', 'noCache', 'noNums', 'noAdd', 'noEnemies']) D[k] = !!c[k];
    renderer.setDensity(c.den || RES[settings.res] || RES.std); view = renderer.resize(); game.setHeight(view.H);
    game.stressN = c.n;
    bench.i = i; bench.t0 = performance.now(); bench.last = 0; bench.fr = []; bench.up = 0; bench.dr = 0; bench.n = 0;
  }
  function benchTick(now, drMs) {
    const B = bench, el = now - B.t0;
    if (el < 1000) { B.up = 0; return; }   // 热身
    if (B.last) B.fr.push(now - B.last);
    B.last = now; B.dr += drMs; B.n++;
    $('benchMsg').textContent = `性能测试 ${B.i + 1} / ${BENCH.length}：${BENCH[B.i][0]}`;
    if (el < 4000) return;
    const fr = B.fr.slice().sort((a, b) => a - b), avg = fr.reduce((a, b) => a + b, 0) / Math.max(1, fr.length);
    B.res.push([BENCH[B.i][0], 1000 / avg, fr[Math.floor(fr.length * 0.9)] || 0, B.up / B.n, B.dr / B.n, game.enemies.filter(e => e.alive).length]);
    if (B.i + 1 < BENCH.length) { benchSet(B.i + 1); return; }
    // 出结果
    bench = null; paused = true;
    renderer.setDensity(RES[settings.res] || RES.std); view = renderer.resize(); game.setHeight(view.H);
    const ua = navigator.userAgent.match(/(iPhone|iPad|Android[^;]*|Windows|Mac OS X)/), cv = $('cv');
    let h = `<div class="big" style="font-size:22px">性能测试结果</div><div class="muted">${ua ? ua[1] : ''} · 屏幕 ${innerWidth}×${innerHeight} × ${devicePixelRatio} · 画布 ${cv.width}×${cv.height} · 贴图${settings.art === false ? '关' : '开'} · 清晰度 ${settings.res || 'std'}</div>`;
    h += '<table class="btab"><tr><th>场景</th><th>帧数</th><th>慢帧ms</th><th>逻辑ms</th><th>绘制ms</th></tr>';
    for (const r of B.res) h += `<tr><td>${r[0]}</td><td><b>${r[1].toFixed(1)}</b></td><td>${r[2].toFixed(0)}</td><td>${r[3].toFixed(1)}</td><td>${r[4].toFixed(1)}</td></tr>`;
    h += '</table><div class="muted">帧数 = 平均每秒帧数；慢帧 = 最慢 10% 的帧间隔；逻辑、绘制 = 每帧 JS 用时。帧间隔明显大于逻辑 + 绘制，说明卡在 GPU 或浏览器合成。</div>';
    $('benchBox').innerHTML = h + '<button class="alt" onclick="location.search=\'\'">退出</button>';
    $('benchBox').style.display = 'block'; $('benchMsg').style.display = 'none';
  }

  if (stressMode) {
    show('base', false);
    enterGame(new Game({ stress: true, H: view.H, showNumbers: settings.nums, stressN: benchMode ? 100 : 300 }));
    if (benchMode) {
      document.body.insertAdjacentHTML('beforeend', '<div id="benchMsg"></div><div id="benchBox" class="card2"></div>');
      bench = { res: [] }; benchSet(0);
    }
  } else {
    showBase();
  }
  window.__zd = { get game() { return game; }, get P() { return P; }, settings, M, Q, renderBase };  // 调试用
  requestAnimationFrame(frame);
})();

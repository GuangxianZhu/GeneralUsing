// 界面：基地（地图、深渊、养成、装备、补给、任务、设置）、局内选卡、暂停、结算、存档、主循环
(function () {
  'use strict';
  const DATA = window.ZD_DATA, { Game } = window.ZD_ENGINE, M = window.ZD_META;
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

  const settings = Object.assign({ diff: 3, custom: false, cHp: 100, cCount: 100, cWall: 100, auto: true, speed2: false, nums: true, fps: false, art: true, sound: true, vibe: true, build: 'balanced', startSkill: 'lance', sup1: '', sup2: '', res: 'std' }, load(KEY_SET, {}));
  let P = M.load(localStorage);
  const saveP = () => M.save(localStorage, P);
  const saveSettings = () => save(KEY_SET, settings);
  const stressMode = /[?&]stress=1/.test(location.search);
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
  let tab = 'map', growTab = 'lab', taskTab = 'daily', selNode = null, regionIdx = -1, importArmed = false, rebirthArmed = false;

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
    M.updateSieges(P, now); M.dailyEnsure(P, now); saveP();
    show('base', true); show('hudBtns', false); show('devPanel', false);
    renderBase();
    if (P.notice === 'v3') {   // 旧存档升上来：说明一次地图重置
      P.notice = ''; saveP();
      openRewards('攻城模式上线', [
        '<span>新玩法</span><span>没收复的据点改成攻城：车队推进，打掉尸巢核心</span>',
        '<span>守城</span><span>收复后的据点打守城：反扑、巡防、无尽深渊</span>',
        '<span>地图</span><span>据点全部重置，要用攻城重新收复</span>',
        '<span>保留</span><span>实验室、城防、装备、武器、载具、图鉴、资源</span>',
        '<span>前哨产出</span><span>重置前攒的已经自动收取</span>',
      ]);
    }
  }

  let prevRes = null;   // 上次显示的资源数，涨了就让那一格跳一下
  function renderBase() {
    const now = Date.now();
    const res = [['ui_res_coin', '金币', P.coins], ['ui_res_chip', '芯片', P.chips], ['ui_res_parts', '零件', P.parts], ['ui_res_fuel', '燃料', P.fuel], ['ui_res_ticket', '补给券', P.tickets]];
    $('resLine').innerHTML = res.map(([id, k, v], i) => `<span class="${prevRes && v > prevRes[i] ? 'bump' : ''}">${ico(id, k)}${fmt(v)}</span>`).join('');
    prevRes = res.map(r => r[2]);
    $('rPow').innerHTML = (UI_IMG.ui_res_power ? ico('ui_res_power', '战力') : '战力 ') + fmt(myPower());
    const d = M.dailyEnsure(P, now);
    const taskDot = d.tasks.some(t => !t.claimed && t.prog >= t.goal) || (!d.bonus && d.tasks.every(t => t.claimed)) || achReady();
    for (const t of $('tabs').children) {
      t.classList.toggle('on', t.dataset.tab === tab);
      t.classList.toggle('dot', (t.dataset.tab === 'task' && taskDot) || (t.dataset.tab === 'supply' && M.boxFreeToday(P, now)));
    }
    const html = { map: pageMap, grow: pageGrow, gear: pageGear, supply: pageSupply, task: pageTask, set: pageSet }[tab]();
    const keep = $('page').scrollTop;
    $('page').innerHTML = html;
    $('page').scrollTop = keep;
    if (tab === 'map') refreshFree();
    tickCountdowns();
  }

  function tickCountdowns() {
    const now = Date.now();
    for (const el of document.querySelectorAll('[data-end]')) el.textContent = fmtLeft(+el.dataset.end - now);
  }
  setInterval(() => { if (!game) tickCountdowns(); }, 1000);

  $('tabs').onclick = e => {
    const t = e.target.closest('[data-tab]');
    if (!t) return;
    tab = t.dataset.tab; importArmed = false; rebirthArmed = false;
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
  const ACT_SND = { node: 'ui_tab', region: 'ui_tab', growTab: 'ui_tab', taskTab: 'ui_tab', siegeGo: 'ui_tab', item: 'ui_open',
    start: 'ui_start', free: 'ui_start', abyss: 'ui_start', resume: 'ui_start',
    wEquip: 'ui_equip', vEquip: 'ui_equip', autoEquip: 'ui_equip', equip: 'ui_equip', unequip: 'ui_equip', salvageLow: 'ui_salvage', salvage: 'ui_salvage' };
  const ACT_LATER = { up: 1, wLv: 1, wStar: 1, vBuild: 1, vLv: 1, craft: 1, enhance: 1, merge: 1, collect: 1, claim: 1, claimAch: 1, claimBonus: 1, box: 1, boxFree: 1, sweep: 1 };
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

  function pageMap() {
    const now = Date.now();
    if (regionIdx < 0) regionIdx = M.topRegionIdx(P);
    const region = M.REGIONS[regionIdx];
    const run = load(KEY_RUN, null);
    if (!selNode || M.NODES[selNode].region !== region.id) {
      const open = region.nodes.filter(n => M.nodeOpen(P, n.id));
      selNode = (open.filter(n => !P.nodes[n.id] || P.nodes[n.id].stars < 3).pop() || open.pop() || region.nodes[0]).id;
    }
    let h = '';   // 顶部提示（继续上局、反扑、产出、轮回说明）
    if (run) h += `<button class="green" style="margin:0 0 10px" data-act="resume">继续上局（${esc(runLabel(run))}）</button>`;
    // 反扑警报
    for (const sg of P.sieges) {
      const n = M.NODES[sg.id];
      h += `<div class="alert" data-act="siegeGo" data-id="${n.id}">尸潮反扑！<b>${n.name}</b> 被围攻，剩 <b data-end="${sg.end}"></b>。守城守住双倍产出 24 小时，没守住就失守，要攻城打回来。</div>`;
    }
    // 前哨产出
    if (P.lastCollect) {
      const pd = M.pending(P, now);
      const rate = { coin: 0, parts: 0, fuel: 0, chips: 0 };
      for (const id in M.NODES) rate[M.NODES[id].prod] += M.nodeRate(P, id, now);
      const got = ['coin', 'parts', 'fuel', 'chips'].filter(k => pd[k] > 0).map(k => `${PRODN[k]} +${fmt(pd[k])}`).join('　') || '还没攒够';
      h += `<div class="card2" style="margin:0 0 10px"><div class="kv2"><span>前哨产出（${pd.hours.toFixed(1)} / ${M.COLLECT_CAP_H} 小时）</span><span>${got}</span></div>
        <div class="muted">每小时：${['coin', 'parts', 'fuel', 'chips'].filter(k => rate[k] > 0).map(k => PRODN[k] + ' ' + (rate[k] >= 10 ? fmt(rate[k]) : rate[k].toFixed(1))).join('　')}。最多攒 ${M.COLLECT_CAP_H} 小时。</div>
        <button data-act="collect" ${pd.coin + pd.parts + pd.fuel + pd.chips > 0 ? '' : 'disabled'} style="margin-top:8px">收取</button></div>`;
    }
    if (P.cycle > 1) h += `<div class="muted" style="color:#ffb35a;margin-bottom:6px">第 ${P.cycle} 轮回：怪物血量 ×${M.cycleHp(P).toFixed(2)}，每个据点带一个词条；伤害 +${20 * (P.cycle - 1)}%、城墙 +${10 * (P.cycle - 1)}%；前哨产出和据点金币 ×${M.cycleGain(P).toFixed(1)}</div>`;
    let m = '<div class="seg">' + M.REGIONS.map(r => {
      const open = M.regionOpen(P, r);
      return `<button class="${r.idx === regionIdx ? '' : 'alt'}" data-act="region" data-r="${r.idx}" ${open ? '' : 'disabled'}>${r.name}${open ? '' : '🔒'}</button>`;
    }).join('') + '</div>';
    m += `<div class="muted" style="margin-bottom:8px">特色怪：${region.specialName}（${region.specialDesc}）</div>`;
    const bgm = uimg(REGION_MAP[region.id]);
    m += `<div class="mapWrap${bgm ? ' img' : ''}"${bgm ? ` style="background-image:linear-gradient(rgba(10,12,10,0.35),rgba(10,12,10,0.45)),url(${bgm})"` : ''}>${mapSvg(region, now)}</div>`;
    let r = nodeCard(M.NODES[selNode], !!run, now);
    r += abyssCard(!!run, now);
    if (M.canRebirth(P)) r += rebirthCard();
    r += freeBlock(!!run);
    // 电脑版：左边地图，右边提示和据点详情；手机：从上到下
    if (desk) return `<div class="cols"><div class="colA sticky">${m}</div><div class="colB">${h}${r}</div></div>`;
    return h + m + r;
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
    return `<div class="card2" style="border-color:#ffb35a"><div class="title">轮回（第 ${c} → ${c + 1} 轮）</div>
      <div class="muted">地图重置，40 个据点重新收复。怪物血量再 ×1.6，每个据点多一个随机词条。实验室、城防、装备、武器、载具、图鉴全部保留；解锁过的武器不收回。永久伤害 +20%、城墙 +10%（每轮叠加），前哨产出和据点金币变成 ×${(1 + 0.6 * c).toFixed(1)}。</div>
      <button class="alt" data-act="rebirth" style="border-color:#ffb35a;color:#ffb35a">${rebirthArmed ? '再点一次：确认轮回' : '开始轮回'}</button></div>`;
  }

  function mapSvg(region, now) {
    let lines = '', nodes = '';
    const done = id => P.nodes[id] && P.nodes[id].stars > 0;
    for (const n of region.nodes) {
      for (const l of n.links) {
        if (l < n.id) continue;
        const m = M.NODES[l];
        const c = M.liberated(P, n.id) && M.liberated(P, l) ? '#7fbf4f' : (done(n.id) || done(l)) ? '#c9a23a' : '#3d4436';
        lines += `<line x1="${n.x}" y1="${n.y}" x2="${m.x}" y2="${m.y}" stroke="${c}" stroke-width="5" stroke-linecap="round"/>`;
      }
    }
    for (const n of region.nodes) {
      const open = M.nodeOpen(P, n.id), rec = P.nodes[n.id], st = rec ? rec.stars : 0;
      const lost = rec && rec.lost, sg = M.siegeOf(P, n.id), boost = rec && (rec.boostUntil || 0) > now;
      const fill = lost ? '#6b2420' : st > 0 ? '#3f7d3a' : open ? '#b8721d' : '#353a33';
      const r = n.boss ? 25 : 20;
      const sel = n.id === selNode;
      nodes += `<g data-act="node" data-id="${n.id}" style="cursor:pointer">
        <circle cx="${n.x}" cy="${n.y}" r="${r + 10}" fill="transparent"/>
        ${sg ? `<circle cx="${n.x}" cy="${n.y}" r="${r + 9}" fill="none" stroke="#ff3b2f" stroke-width="4"><animate attributeName="opacity" values="1;0.2;1" dur="1s" repeatCount="indefinite"/></circle>` : ''}
        ${sel ? `<circle cx="${n.x}" cy="${n.y}" r="${r + 5}" fill="none" stroke="#fff" stroke-width="3"/>` : ''}
        <circle cx="${n.x}" cy="${n.y}" r="${r}" fill="${fill}" stroke="${n.boss ? '#ff4a3a' : boost ? '#ffd34a' : '#111'}" stroke-width="${n.boss || boost ? 4 : 2}"/>
        <text x="${n.x}" y="${n.y + 6}" text-anchor="middle" font-size="17" font-weight="900" fill="${open ? '#fff' : '#777'}">${n.boss ? '王' : n.tier}</text>
        ${n.buff ? `<text x="${n.x + r - 2}" y="${n.y - r + 6}" text-anchor="middle" font-size="14" fill="#ffd34a">★</text>` : ''}
        <text x="${n.x}" y="${n.y + r + 16}" text-anchor="middle" font-size="12" font-weight="700" fill="${open ? '#e6e6e6' : '#777'}">${n.name}</text>
        <text x="${n.x}" y="${n.y + r + 30}" text-anchor="middle" font-size="11" fill="${lost ? '#ff6a5a' : '#ffd34a'}">${lost ? '失守' : open ? starText(st) : ''}</text>
      </g>`;
    }
    return `<svg viewBox="0 0 360 470">${lines}${nodes}</svg>`;
  }

  function nodeCard(n, hasRun, now) {
    const open = M.nodeOpen(P, n.id), rec = P.nodes[n.id] || { stars: 0, clears: 0 };
    const T = TERRAIN[n.terrain], region = M.REGIONS.find(r => r.id === n.region);
    const sg = M.siegeOf(P, n.id);
    // 没收复的据点打攻城（车队推进），收复了的打守城
    const atk = M.nodeMode(P, n.id) === 'attack', cp = M.checkpointOf(P, n.id);
    const pw = atk ? M.attackPower(M.bonus(P)) : myPower(), recPw = Math.round(M.nodeRec(P, n.id) * (sg ? 1.12 : 1)), md = M.nodeMod(P, n.id);
    const pc = pw >= recPw ? '#7ddc6a' : pw >= recPw * 0.8 ? '#ffcf5a' : '#ff6a5a';
    let h = `<div class="card2"><div class="title">${n.name} <span class="${atk ? 'tagN' : 'tagE'}">${atk ? '攻城' : '守城'}</span>${n.boss ? ' <span class="tagN">BOSS</span>' : ''}</div>`;
    if (sg) h += `<div class="alert" style="margin-top:8px">被尸潮围攻，剩 <b data-end="${sg.end}"></b>。这局怪物血量 +15%；守住：双倍产出 24 小时、金币 ×1.5、补给券 +2。</div>`;
    else if (rec.lost) h += `<div class="alert" style="margin-top:8px">失守了，停产中。攻城打赢一次就夺回来。</div>`;
    else if (atk) h += `<div class="muted" style="margin-top:6px">车队沿路推进，拆掉路障和尸巢，天黑前打掉尸巢核心、清完剩下的僵尸就收复。城防照样生效：炮塔装在车头，地雷抛在车前。</div>`;
    else if ((rec.boostUntil || 0) > now) h += `<div class="muted" style="color:#ffd34a">双倍产出中，剩 <span data-end="${rec.boostUntil}"></span></div>`;
    h += `<div class="kv2"><span>地形</span><span>${T.name}（${T.desc}）</span></div>`;
    h += `<div class="kv2"><span>特色怪</span><span>${region.specialName}</span></div>`;
    if (md) h += `<div class="kv2"><span>轮回词条</span><span style="color:#ffb35a">${md.name}：${md.text}</span></div>`;
    if (atk) h += `<div class="kv2"><span>路程</span><span>${n.waves} 段（2 倍速约 ${n.waves === 20 ? 3 : 1.5} 分钟），每 ${n.waves / 5} 段一个检查点</span></div>`;
    else h += `<div class="kv2"><span>波数</span><span>${n.waves} 波（2 倍速约 ${n.waves === 20 ? 3 : 1.5} 分钟）</span></div>`;
    h += `<div class="kv2"><span>推荐战力</span><span><b style="color:${pc}">${fmt(recPw)}</b>　你的${atk ? '攻城战力' : ''} ${fmt(pw)}</span></div>`;
    if (cp) h += `<div class="kv2"><span>检查点</span><span style="color:#ffd34a">已推进到第 ${cp.sec} 段</span></div>`;
    h += `<div class="kv2"><span>最好成绩</span><span class="stars">${starText(rec.stars)}</span></div>`;
    const rate = M.nodeRate(P, n.id, now), links = M.linkCount(P, n.id);
    h += `<div class="kv2"><span>前哨产出</span><span>${M.liberated(P, n.id) ? `每小时 ${PRODN[n.prod]} ${rate >= 10 ? fmt(rate) : rate.toFixed(1)}（补给线 ${links} 条 +${links * 5}%）` : `收复后产出${PRODN[n.prod]}`}</span></div>`;
    if (n.buff) h += `<div class="kv2"><span>全局加成</span><span style="color:${M.liberated(P, n.id) ? '#ffd34a' : '#8a9099'}">★ ${n.buff.text}${M.liberated(P, n.id) ? '（生效中）' : '（收复后生效）'}</span></div>`;
    h += `<div class="kv2"><span>星级</span><span>${atk ? '收复 1 星，车队剩 50% 2 星、80% 3 星' : '守住 1 星，城墙剩 50% 2 星、80% 3 星'}；新星芯片 +3</span></div>`;
    h += preBattle();
    const pre = hasRun ? '放弃上局并' : '';
    if (!open) h += `<button data-act="start" disabled>先收复相邻的据点</button>`;
    else if (cp) h += `<button data-act="start">${pre}从检查点出发<small style="display:block;font-size:13px;opacity:0.85;margin-top:2px">第 ${cp.sec + 1} 段起 · 车队 60% 血 · 最多 2 星 · 只能用一次</small></button><button class="alt" data-act="startFresh">${pre}从头出发</button>`;
    else h += `<button data-act="start">${pre}${atk ? '出战攻城' : sg ? '出战守城' : '巡防（守城）'}</button>`;
    if (rec.stars >= 3) {
      const c = M.sweepCost(n.id);
      h += `<button class="alt" data-act="sweep" ${M.canSweep(P, n.id) ? '' : 'disabled'}>扫荡（燃料 ${c}，拿约 70% 的金币）</button>`;
    }
    return h + '</div>';
  }

  function supplyOptions(cur, other) {
    return '<option value="">不带</option>' + M.SUPPLIES.filter(s => (P.supplies[s.id] || 0) > 0 && s.id !== other)
      .map(s => `<option value="${s.id}" ${cur === s.id ? 'selected' : ''}>${s.name}（${P.supplies[s.id]}）</option>`).join('');
  }

  function preBattle() {
    let h = `<div class="sw"><label><input type="checkbox" data-set="auto" ${settings.auto ? 'checked' : ''}>自动选卡</label>
      <label style="flex-basis:100%">流派 <select data-set="build" style="margin-left:auto">${Object.entries(BUILDS).map(([k, b]) =>
        `<option value="${k}" ${settings.build === k ? 'selected' : ''}>${b.name}${b.skills.length ? '（' + b.skills.map(s => SKILLS[s].short).join('') + '）' : ''}</option>`).join('')}</select></label>`;
    const ws = Object.keys(WEAPONS).filter(w => M.weaponUnlocked(P, w));
    if (ws.length > 1) h += `<label style="flex-basis:100%">主武器 <select data-pset="weapon" style="margin-left:auto">${ws.map(w => `<option value="${w}" ${P.weapon === w ? 'selected' : ''}>${WEAPONS[w].name}</option>`).join('')}</select></label>`;
    const vs = Object.keys(VEHICLES).filter(v => P.garage[v]);
    if (vs.length) h += `<label style="flex-basis:100%">载具 <select data-pset="vehicle" style="margin-left:auto"><option value="">不带</option>${vs.map(v => `<option value="${v}" ${P.vehicle === v ? 'selected' : ''}>${VEHICLES[v].name} Lv${P.garage[v].lv}</option>`).join('')}</select></label>`;
    if (P.research.r_start) {
      h += `<label style="flex-basis:100%">开局技能 <select data-set="startSkill" style="margin-left:auto">${Object.keys(SKILLS).filter(k => k !== 'gun').map(k =>
        `<option value="${k}" ${settings.startSkill === k ? 'selected' : ''}>${SKILLS[k].name}</option>`).join('')}</select></label>`;
    }
    if (M.SUPPLIES.some(s => P.supplies[s.id] > 0)) {
      if (!(P.supplies[settings.sup1] > 0)) settings.sup1 = '';
      if (!(P.supplies[settings.sup2] > 0) || settings.sup2 === settings.sup1) settings.sup2 = '';
      h += `<label style="flex-basis:100%">补给 1 <select data-set="sup1" style="margin-left:auto">${supplyOptions(settings.sup1, settings.sup2)}</select></label>
        <label style="flex-basis:100%">补给 2 <select data-set="sup2" style="margin-left:auto">${supplyOptions(settings.sup2, settings.sup1)}</select></label>`;
    }
    return h + '</div>';
  }

  function currentDiff() {
    return settings.custom
      ? DATA.customDiff(settings.cHp / 100, settings.cCount / 100, settings.cWall / 100)
      : DATA.presetDiff(settings.diff);
  }

  function freeBlock(hasRun) {
    return `<details><summary>自由挑战（20 波，自定义难度）</summary>
      <div class="muted" style="margin-top:6px">不计星级。奖励金币、芯片和装备，难度越高越多。</div>
      <div class="row"><span>难度</span><input data-set="diff" type="range" min="1" max="10" step="1" value="${settings.diff}"><span class="val" id="diffVal"></span></div>
      <div class="sw" style="margin-top:0"><label><input type="checkbox" data-set="custom" ${settings.custom ? 'checked' : ''}>自定义倍率</label></div>
      <div id="custom" style="display:${settings.custom ? 'block' : 'none'}">
        <div class="row"><span>怪物血量</span><input data-set="cHp" type="range" min="30" max="3000" step="10" value="${settings.cHp}"><span class="val" id="cHpV"></span></div>
        <div class="row"><span>怪物数量</span><input data-set="cCount" type="range" min="50" max="300" step="10" value="${settings.cCount}"><span class="val" id="cCountV"></span></div>
        <div class="row"><span>城墙血量</span><input data-set="cWall" type="range" min="30" max="300" step="10" value="${settings.cWall}"><span class="val" id="cWallV"></span></div>
      </div>
      <div class="mult" id="multInfo"></div>
      <button data-act="free">${hasRun ? '放弃上局并开始' : '开始自由挑战'}</button></details>`;
  }

  function refreshFree() {
    if (!$('multInfo')) return;
    const d = currentDiff();
    $('diffVal').textContent = settings.custom ? '自定义' : settings.diff;
    $('cHpV').textContent = settings.cHp + '%'; $('cCountV').textContent = settings.cCount + '%'; $('cWallV').textContent = settings.cWall + '%';
    $('custom').style.display = settings.custom ? 'block' : 'none';
    $('multInfo').innerHTML = `怪物血量 <b>×${d.hp.toFixed(2)}</b> · 数量 <b>×${d.count.toFixed(2)}</b> · 城墙 <b>×${d.wall.toFixed(2)}</b><br>金币奖励 <b>×${d.reward.toFixed(2)}</b>`;
  }

  // ---------- 养成：实验室 / 城防 ----------
  function upRow(def, table) {
    const lv = P[table][def.id] || 0, c = M.costOf(def, lv), full = lv >= def.max;
    const reqOk = M.reqMet(P, def);
    const can = !full && reqOk && P.coins >= c.coin && P.chips >= c.chip;
    let cost;
    if (full) cost = '已满级';
    else if (!reqOk) cost = '<span class="no">需要：' + Object.entries(def.req).map(([k, v]) => M.RESEARCH.find(r => r.id === k).name + ' Lv' + v).join('、') + '</span>';
    else cost = (c.chip ? `<span class="${P.chips < c.chip ? 'no' : ''}">芯片 ${fmt(c.chip)}</span> · ` : '') + `<span class="${P.coins < c.coin ? 'no' : ''}">金币 ${fmt(c.coin)}</span>`;
    return `<div class="up">${ico('ui_' + def.id, '', 'uico')}<div class="info"><div class="n">${def.name}<small>Lv ${lv} / ${def.max}</small></div>
      <div class="d">${def.max > 1 ? '每级：' : ''}${def.unit}</div><div class="c">${cost}</div></div>
      <button class="small" data-act="up" data-t="${table}" data-id="${def.id}" ${can ? '' : 'disabled'}>${full ? '满级' : '升级'}</button></div>`;
  }

  function pageGrow() {
    let h = segBar(growTab, 'growTab', [['lab', '实验室'], ['def', '城防'], ['arm', '武器库'], ['veh', '机库']]);
    if (growTab === 'arm') return h + pageArmory();
    if (growTab === 'veh') return h + pageHangar();
    if (growTab === 'lab') {
      h += '<div class="muted">研究立即生效。芯片来自精英、BOSS、据点星级、雷达站类前哨和补给箱。</div>';
      for (const br of ['火力', '战术']) h += `<h3>${br}</h3><div class="grid">` + M.RESEARCH.filter(r => r.br === br).map(r => upRow(r, 'research')).join('') + '</div>';
    } else {
      h += '<div class="muted">城防只花金币，立即生效。攻城时装在车队上：城墙血量就是车队血量，炮塔在车头，地雷抛在车前。</div><div class="grid">' + M.DEFENSE.map(d => upRow(d, 'defense')).join('') + '</div>';
    }
    return h;
  }

  // ---------- 养成：武器库 / 机库 ----------
  const costSpan = (have, need, name) => `<span class="${have < need ? 'no' : ''}">${name} ${fmt(need)}</span>`;
  function weaponStats(d) {
    if (d.kind === 'flame') return `持续喷射，射程 ${d.range}`;
    if (d.kind === 'rail') return `每 ${d.interval} 秒一发，贯穿整条直线`;
    return `每秒 ${(1 / d.interval).toFixed(1)} 次${d.pellets > 1 ? ' × ' + d.pellets + ' 发' : ''} · 单发 ×${d.dmg}${d.pierce ? ' · 穿透 ' + d.pierce : ''}`;
  }
  function pageArmory() {
    let h = '<div class="muted">主武器决定射速、弹道和伤害方式。等级花金币，每级伤害 +4%；星级花零件和蓝图，每星伤害 +15%。蓝图：BOSS 掉给出战的那把，补给箱和扫荡随机给已解锁的。</div><div class="grid">';
    for (const id of Object.keys(WEAPONS)) {
      const d = WEAPONS[id], w = M.weaponState(P, id), un = M.weaponUnlocked(P, id), on = P.weapon === id || (!P.weapon && id === 'rifle');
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
      const lvFull = w.lv >= M.WEAPON_LV_MAX, stFull = w.star >= M.WEAPON_STAR_MAX;
      h += `<div class="btnRow">${on ? '' : `<button class="small" data-act="wEquip" data-id="${id}">出战</button>`}
        <button class="small alt" data-act="wLv" data-id="${id}" ${!lvFull && P.coins >= lc.coin ? '' : 'disabled'}>${lvFull ? '等级满' : '升级<small>' + costSpan(P.coins, lc.coin, '金币') + '</small>'}</button>
        <button class="small alt" data-act="wStar" data-id="${id}" ${!stFull && P.parts >= sc.parts && w.bp >= sc.bp ? '' : 'disabled'}>${stFull ? '星级满' : '升星<small>' + costSpan(P.parts, sc.parts, '零件') + ' · ' + costSpan(w.bp, sc.bp, '蓝图') + '</small>'}</button></div></div>`;
    }
    return h + '</div>';
  }
  function pageHangar() {
    let h = '<div class="muted">带 1 辆载具进战斗，冷却好了自动出击，不用操作。建造和升级花零件和金币，每级载具伤害 +8%；攻城时它带队，每级车队血量再 +2%。</div><div class="grid">';
    for (const id of Object.keys(VEHICLES)) {
      const d = VEHICLES[id], v = P.garage[id], on = P.vehicle === id;
      h += `<div class="card2" style="margin-top:8px;${on ? 'border-color:#ffd34a' : ''}"><div class="title">${d.name}${on ? ' <span class="tagE">出战中</span>' : ''}${v ? `<span class="lv">Lv ${v.lv} / ${M.VEH_LV_MAX}</span>` : ''}</div>
        ${UI_IMG['ui_v_' + id] ? `<img class="wimg vimg${v ? '' : ' lock'}" src="${uimg('ui_v_' + id)}" alt="">` : ''}<div class="muted">${d.desc}</div><div class="kv2"><span>冷却</span><span>${d.cd} 秒</span></div>`;
      if (!v) {
        const c = M.VEH_BUILD[id];
        h += `<div class="btnRow"><button data-act="vBuild" data-id="${id}" ${P.parts >= c.parts && P.coins >= c.coin ? '' : 'disabled'}>建造<small>${costSpan(P.parts, c.parts, '零件')} · ${costSpan(P.coins, c.coin, '金币')}</small></button></div></div>`;
        continue;
      }
      const c = M.vehLvCost(v.lv), full = v.lv >= M.VEH_LV_MAX;
      h += `<div class="btnRow"><button class="small${on ? ' alt' : ''}" data-act="vEquip" data-id="${on ? '' : id}">${on ? '不带' : '出战'}</button>
        <button class="small alt" data-act="vLv" data-id="${id}" ${!full && P.parts >= c.parts && P.coins >= c.coin ? '' : 'disabled'}>${full ? '等级满' : '升级<small>' + costSpan(P.parts, c.parts, '零件') + ' · ' + costSpan(P.coins, c.coin, '金币') + '</small>'}</button></div></div>`;
    }
    return h + '</div>';
  }

  // ---------- 装备 ----------
  function pageGear() {
    let h = '<div class="cols even"><div class="colA"><div class="slots">';
    for (const s of M.SLOTS) {
      const it = M.itemById(P, P.equip[s.k]);
      h += `<div class="slot" data-act="${it ? 'item' : ''}" data-id="${it ? it.id : ''}" style="border-color:${it ? rarColor(it.rar) : '#30353b'}">
        ${ico('ui_g_' + s.k, '', 'sico' + (it ? '' : ' off'))}<div class="s">${s.name}</div>${it ? `<div class="nm" style="color:${rarColor(it.rar)}">${esc(itemName(it))}</div><div class="m">${M.mainText(it)}</div>` : '<div class="m" style="margin-top:8px">空</div>'}</div>`;
    }
    h += '</div>';
    h += `<div class="btnRow"><button data-act="autoEquip">一键穿最好的</button><button class="alt" data-act="merge">一键合成</button><button class="alt" data-act="salvageLow">拆解白绿</button></div>`;
    h += `<div class="muted">背包 ${P.bag.length} / ${M.BAG_MAX}。3 件同品质（未装备）合成 1 件高一档的。背包满了新掉的装备直接拆成金币。</div></div><div class="colB">`;
    const list = P.bag.slice().sort((a, b) => b.rar - a.rar || M.itemScore(b) - M.itemScore(a));
    h += '<div class="bag">' + (list.length ? list.map(it => `<div class="it" data-act="item" data-id="${it.id}">
      ${UI_IMG['ui_g_' + it.slot] ? `<img class="bico" src="${uimg('ui_g_' + it.slot)}" style="border-color:${rarColor(it.rar)}" alt="">` : `<span class="dot" style="background:${rarColor(it.rar)}"></span>`}<span class="nm" style="color:${rarColor(it.rar)}">${esc(itemName(it))}</span>
      ${M.isEquipped(P, it) ? '<span class="tagE">已装备</span>' : ''}${it.isNew ? '<span class="tagN">新</span>' : ''}
      <span class="m">${M.mainText(it)}<br>${it.aff.length} 条词条</span></div>`).join('') : '<div class="muted" style="padding:12px 0">还没有装备。打据点、杀精英、开补给箱会掉。</div>') + '</div></div></div>';
    return h;
  }

  function openItem(id) {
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
    $('sheetBody').innerHTML = `<div class="big" style="font-size:24px">${title}</div>` + lines.map(l => `<div class="kv2">${l}</div>`).join('') +
      '<button class="alt" data-act="close">好</button>';
    show('sheet', true);
    reveal($('sheetBody').querySelectorAll('.kv2'), 0.06, 0.12);
    rollNums($('sheetBody'), 0.2);
  }

  // 开补给箱：箱子抖 → 炸开发光（颜色看开到的最好品质）→ 东西一行行出来
  function openBox(out) {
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
    if (e.target === $('sheet')) { show('sheet', false); renderBase(); return; }
    const b = e.target.closest('[data-act]');
    if (!b || b.disabled) return;
    const id = +b.dataset.id, act = b.dataset.act;
    if (act === 'close') { show('sheet', false); renderBase(); return; }
    if (act === 'equip') M.equip(P, id);
    else if (act === 'unequip') M.unequip(P, b.dataset.k);
    else if (act === 'enhance') { const ok = M.enhance(P, id); saveP(); renderBase(); openItem(id); AUD.play(ok ? 'ui_up' : 'ui_deny'); if (ok) flash('#sheetBody .bigico'); return; }
    else if (act === 'salvage') M.salvage(P, [id]);
    saveP(); show('sheet', false); renderBase();
  };

  function upOk(sel, box) { AUD.play('ui_up'); AUD.vibe(8); flash(sel, box); }

  // ---------- 补给：补给站 + 补给箱 ----------
  function pageSupply() {
    const now = Date.now();
    let h = '<div class="cols even"><div class="colA"><h3 style="margin-top:0">补给站</h3><div class="muted">出战前在据点详情里选，最多带 2 种，开局时消耗。零件来自工厂类前哨、补给箱。</div>';
    for (const s of M.SUPPLIES) {
      const can = P.parts >= s.parts && P.coins >= s.coin;
      h += `<div class="up">${ico('ui_s_' + s.id, '', 'uico')}<div class="info"><div class="n">${s.name}<small>库存 ${P.supplies[s.id] || 0}</small></div><div class="d">${s.text}</div>
        <div class="c"><span class="${P.parts < s.parts ? 'no' : ''}">零件 ${s.parts}</span> · <span class="${P.coins < s.coin ? 'no' : ''}">金币 ${fmt(s.coin)}</span></div></div>
        <button class="small" data-act="craft" data-id="${s.id}" ${can ? '' : 'disabled'}>制作</button></div>`;
    }
    const bx = P.box, free = M.boxFreeToday(P, now);
    h += `</div><div class="colB"><h3 class="boxH">补给箱</h3>${UI_IMG.ui_box ? `<img class="boxImg" src="${uimg('ui_box')}" alt="">` : ''}<div class="muted">掉装备、芯片、零件、燃料。补给券来自每日任务、BOSS 首通、守住反扑。</div>
      <div class="kv2"><span>补给券</span><span>${P.tickets}（开一次 ${M.BOX_COST} 张）</span></div>
      <div class="kv2"><span>保底</span><span>再开 ${10 - bx.pity10} 次必出史诗以上，再开 ${40 - bx.pity40} 次必出传说</span></div>
      <div class="btnRow"><button data-act="boxFree" ${free ? '' : 'disabled'}>${free ? '今日免费开 1 次' : '今日免费已用'}</button></div>
      <div class="btnRow"><button class="alt" data-act="box" data-n="1" ${P.tickets >= M.BOX_COST ? '' : 'disabled'}>开 1 次</button>
        <button class="alt" data-act="box" data-n="10" ${P.tickets >= M.BOX_COST * 10 ? '' : 'disabled'}>开 10 次</button></div></div></div>`;
    return h;
  }

  function boxLine(r) {
    if (r.kind === 'item') return r.items.length ? itemLine(r.item) : `<span>${esc(itemName(r.item))}</span><span>背包满，拆成 ${fmt(r.salvaged)} 金币</span>`;
    if (r.kind === 'bp') return `<span>蓝图 · ${WEAPONS[r.weapon].name}</span><span>+${r.amount}</span>`;
    return `<span>${resTxt(r.kind, PRODN[r.kind])}</span><span>+${fmt(r.amount)}</span>`;
  }

  // ---------- 任务 ----------
  function pageTask() {
    const now = Date.now(), d = M.dailyEnsure(P, now);
    const dDot = d.tasks.some(t => !t.claimed && t.prog >= t.goal) || (!d.bonus && d.tasks.every(t => t.claimed));
    const h0 = segBar(taskTab, 'taskTab', [['daily', '每日', dDot], ['ach', '成就', achReady()], ['codex', '图鉴']]);
    if (taskTab === 'ach') return h0 + pageAch();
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
    return h;
  }

  // ---------- 基地里的点击和输入 ----------
  $('page').addEventListener('click', e => {
    const b = e.target.closest('[data-act]');
    if (!b || b.disabled || !b.dataset.act) return;
    const act = b.dataset.act, now = Date.now();
    if (act === 'node' || act === 'siegeGo') {
      selNode = b.dataset.id; regionIdx = M.REGIONS.findIndex(r => r.id === M.NODES[selNode].region); renderBase();
    }
    else if (act === 'region') { regionIdx = +b.dataset.r; selNode = null; renderBase(); }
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
    else if (act === 'growTab') { growTab = b.dataset.v; renderBase(); }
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
      saveP(); renderBase();
      if (out.length) openBox(out);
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
        P = np; saveP(); del(KEY_RUN); importArmed = false; tab = 'map'; selNode = null; regionIdx = -1; renderBase();
      } catch (err) { $('impMsg').textContent = '导入失败：' + err.message; importArmed = false; }
    }
    else if (act === 'stress') { location.search = '?stress=1'; }
    else if (act === 'res') { setRes(b.dataset.v); renderBase(); }
  });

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
    if ((k === 'sup1' || k === 'sup2') && e.type === 'change') renderBase();
  }
  $('page').addEventListener('input', onSet);
  $('page').addEventListener('change', onSet);

  // ================= 出战 =================
  // fresh = 不用检查点，从头打
  function startNode(id, fresh) {
    const o = Object.assign(M.nodeGame(P, id), { ctx: { mode: 'node', id, build: settings.build } });
    if (fresh) M.clearCheckpoint(P, id);
    startGame(o, o.mode === 'attack' ? M.takeCheckpoint(P, id) : null);   // 检查点用一次就没了
  }
  function startFree() { startGame({ diff: currentDiff(), waves: DATA.WAVES, terrain: 'plain', weapon: P.weapon || 'rifle', ctx: { mode: 'free', build: settings.build } }); }
  function startAbyss() { M.abyssEnsure(P, Date.now()); startGame(Object.assign(M.abyssGame(P), { ctx: { mode: 'abyss', build: settings.build } })); }
  function startGame(o, cp) {
    del(KEY_RUN);
    const B = M.bonus(P);
    o.ctx.supplies = M.useSupplies(P, B, [settings.sup1, settings.sup2].filter(Boolean));
    saveP();
    const base = { H: view.H, showNumbers: settings.nums, B, startSkill: settings.startSkill, vehicle: M.useVehicle(P) };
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
    show('base', false); show('end', false); show('pause', false); show('cards', false); show('sheet', false);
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
      h += `<div class="sk">${ico(k === 'gun' ? 'ui_w_' + g.weaponId : 'ui_sk_' + k, '', 'uico')}<div style="flex:1;min-width:0"><div class="nm">${name}${lv ? `<small>+${lv}</small>` : ''}${g.evolved(k) ? '<span class="evo">进化</span>' : ''}</div>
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
      d.innerHTML = `${c.learn ? '<div class="tag">新</div>' : c.evo ? '<div class="tag evo">进化</div>' : ''}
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
      if (!cardsShown || !settings.auto || paused || !game) return;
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
      if (R.unlocked) kv.push(['新武器', `<span style="color:#ffd34a">${R.unlocked.split(',').map(w => WEAPONS[w].name).join('、')} 解锁！去武器库装备</span>`]);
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
        for (let i = 0; i < n && game.state === 'run'; i++) game.update(dt);
      }
      // 攻城：到了新的检查点马上写进存档，中途退出也不丢
      if (game.cp && game.cp !== cpSaved && game.cp.snap && game.ctx && game.ctx.mode === 'node') { cpSaved = game.cp; M.setCheckpoint(P, game.ctx.id, game.cp); saveP(); }
      if (game.state === 'choose' && !cardsShown && !paused) showCards();
      if ((game.state === 'win' || game.state === 'lose') && !ended) endRun();
      devTick(raw);
      const live = !paused && !ended && game.state === 'run';
      renderer.draw(game, { fps: (settings.fps || game.stress) ? fps : 0, art: settings.art, sfx: live ? AUD : null, amb: !ended && !game.stress ? AUD : null });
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

  if (stressMode) {
    show('base', false);
    enterGame(new Game({ stress: true, H: view.H, showNumbers: settings.nums }));
  } else {
    showBase();
  }
  window.__zd = { get game() { return game; }, get P() { return P; }, settings, M };  // 调试用
  requestAnimationFrame(frame);
})();

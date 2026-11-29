// 界面：基地（地图、实验室、城防、装备、设置）、局内选卡、暂停、结算、存档、主循环
(function () {
  'use strict';
  const DATA = window.ZD_DATA, { Game } = window.ZD_ENGINE, M = window.ZD_META;
  const { SKILLS, RARITY, BUILDS, TERRAIN } = DATA;
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = n => Math.floor(n).toLocaleString('en-US');

  const KEY_SET = 'zd_settings_v1', KEY_RUN = 'zd_run_v1';
  const load = (k, d) => { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch (e) { return d; } };
  const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* 存储满或被禁用 */ } };
  const del = k => { try { localStorage.removeItem(k); } catch (e) { /* ignore */ } };

  const settings = Object.assign({ diff: 3, custom: false, cHp: 100, cCount: 100, cWall: 100, auto: true, speed2: false, nums: true, fps: false, build: 'balanced', startSkill: 'lance', sup1: '', sup2: '' }, load(KEY_SET, {}));
  let P = M.load(localStorage);
  const saveP = () => M.save(localStorage, P);
  const saveSettings = () => save(KEY_SET, settings);
  const stressMode = /[?&]stress=1/.test(location.search);
  const devMode = /[?&]dev=1/.test(location.search);

  const canvas = $('cv');
  const renderer = window.ZD_RENDER.createRenderer(canvas);
  let view = renderer.resize();

  let game = null, paused = false, cardsShown = false, ended = false, autoTimer = 0, saveT = 0;
  let tab = 'map', growTab = 'lab', selNode = null, regionIdx = -1, importArmed = false;

  function show(id, on) { $(id).classList.toggle('show', on); }
  const rarColor = r => RARITY[r].color;
  const slotName = k => M.SLOTS.find(s => s.k === k).name;
  const itemName = it => `${RARITY[it.rar].name}${slotName(it.slot)}${it.enh ? ' +' + it.enh : ''}`;
  const starText = n => '★'.repeat(n) + '☆'.repeat(3 - n);
  const myPower = () => M.power(M.bonus(P));

  // ================= 基地 =================
  const PRODN = { coin: '金币', parts: '零件', fuel: '燃料', chips: '芯片' };
  const fmtLeft = ms => { ms = Math.max(0, ms); const h = Math.floor(ms / 3600000), m = Math.floor(ms % 3600000 / 60000), s = Math.floor(ms % 60000 / 1000); return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`; };

  function showBase() {
    game = null;
    const now = Date.now();
    M.updateSieges(P, now); M.dailyEnsure(P, now); saveP();
    show('base', true); show('hudBtns', false); show('devPanel', false);
    renderBase();
  }

  function renderBase() {
    const now = Date.now();
    $('resLine').innerHTML = [['金币', P.coins], ['芯片', P.chips], ['零件', P.parts], ['燃料', P.fuel], ['补给券', P.tickets]]
      .map(([k, v]) => `<span><b>${k}</b>${fmt(v)}</span>`).join('');
    $('rPow').textContent = '战力 ' + fmt(myPower());
    const d = M.dailyEnsure(P, now);
    const taskDot = d.tasks.some(t => !t.claimed && t.prog >= t.goal) || (!d.bonus && d.tasks.every(t => t.claimed));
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
    tab = t.dataset.tab; importArmed = false;
    $('page').scrollTop = 0;
    renderBase();
  };
  $('btnSet').onclick = () => { tab = 'set'; importArmed = false; $('page').scrollTop = 0; renderBase(); };

  // ---------- 地图 ----------
  function runLabel(run) {
    const c = run.opt && run.opt.ctx;
    const where = c && c.mode === 'node' && M.NODES[c.id] ? M.NODES[c.id].name : '自由挑战';
    return `${where} · 第 ${run.wave} 波`;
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
    let h = '';
    if (run) h += `<button class="green" style="margin:0 0 10px" data-act="resume">继续上局（${esc(runLabel(run))}）</button>`;
    // 反扑警报
    for (const sg of P.sieges) {
      const n = M.NODES[sg.id];
      h += `<div class="alert" data-act="siegeGo" data-id="${n.id}">尸潮反扑！<b>${n.name}</b> 被围攻，剩 <b data-end="${sg.end}"></b>。守住双倍产出 24 小时，没守住就停产。</div>`;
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
    h += '<div class="seg">' + M.REGIONS.map(r => {
      const open = M.regionOpen(P, r);
      return `<button class="${r.idx === regionIdx ? '' : 'alt'}" data-act="region" data-r="${r.idx}" ${open ? '' : 'disabled'}>${r.name}${open ? '' : '🔒'}</button>`;
    }).join('') + '</div>';
    h += `<div class="muted" style="margin-bottom:8px">特色怪：${region.specialName}（${region.specialDesc}）</div>`;
    h += `<div class="mapWrap">${mapSvg(region, now)}</div>`;
    h += nodeCard(M.NODES[selNode], !!run, now);
    h += freeBlock(!!run);
    return h;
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
    const pw = myPower(), recPw = Math.round(n.rec * (sg ? 1.12 : 1));
    const pc = pw >= recPw ? '#7ddc6a' : pw >= recPw * 0.8 ? '#ffcf5a' : '#ff6a5a';
    let h = `<div class="card2"><div class="title">${n.name}${n.boss ? ' <span class="tagN">BOSS</span>' : ''}</div>`;
    if (sg) h += `<div class="alert" style="margin-top:8px">被尸潮围攻，剩 <b data-end="${sg.end}"></b>。这局怪物血量 +15%；守住：双倍产出 24 小时、金币 ×1.5、补给券 +2。</div>`;
    else if (rec.lost) h += `<div class="alert" style="margin-top:8px">失守了，停产中。打赢一次就夺回来。</div>`;
    else if ((rec.boostUntil || 0) > now) h += `<div class="muted" style="color:#ffd34a">双倍产出中，剩 <span data-end="${rec.boostUntil}"></span></div>`;
    h += `<div class="kv2"><span>地形</span><span>${T.name}（${T.desc}）</span></div>`;
    h += `<div class="kv2"><span>特色怪</span><span>${region.specialName}</span></div>`;
    h += `<div class="kv2"><span>波数</span><span>${n.waves} 波（2 倍速约 ${n.waves === 20 ? 3 : 1.5} 分钟）</span></div>`;
    h += `<div class="kv2"><span>推荐战力</span><span><b style="color:${pc}">${fmt(recPw)}</b>　你的 ${fmt(pw)}</span></div>`;
    h += `<div class="kv2"><span>最好成绩</span><span class="stars">${starText(rec.stars)}</span></div>`;
    const rate = M.nodeRate(P, n.id, now), links = M.linkCount(P, n.id);
    h += `<div class="kv2"><span>前哨产出</span><span>${M.liberated(P, n.id) ? `每小时 ${PRODN[n.prod]} ${rate >= 10 ? fmt(rate) : rate.toFixed(1)}（补给线 ${links} 条 +${links * 5}%）` : `解放后产出${PRODN[n.prod]}`}</span></div>`;
    if (n.buff) h += `<div class="kv2"><span>全局加成</span><span style="color:${M.liberated(P, n.id) ? '#ffd34a' : '#8a9099'}">★ ${n.buff.text}${M.liberated(P, n.id) ? '（生效中）' : '（解放后生效）'}</span></div>`;
    h += `<div class="kv2"><span>星级</span><span>★ 通关　★★ 城墙 ≥50%　★★★ ≥80%；新星 芯片 +3</span></div>`;
    h += preBattle();
    h += `<button data-act="start" ${open ? '' : 'disabled'}>${open ? (hasRun ? '放弃上局并出战' : sg ? '出战守城' : '出战') : '先解放相邻的据点'}</button>`;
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
    return `<div class="up"><div class="info"><div class="n">${def.name}<small>Lv ${lv} / ${def.max}</small></div>
      <div class="d">${def.max > 1 ? '每级：' : ''}${def.unit}</div><div class="c">${cost}</div></div>
      <button class="small" data-act="up" data-t="${table}" data-id="${def.id}" ${can ? '' : 'disabled'}>${full ? '满级' : '升级'}</button></div>`;
  }

  function pageGrow() {
    let h = `<div class="seg"><button class="${growTab === 'lab' ? '' : 'alt'}" data-act="growTab" data-v="lab">实验室</button><button class="${growTab === 'def' ? '' : 'alt'}" data-act="growTab" data-v="def">城防</button></div>`;
    if (growTab === 'lab') {
      h += '<div class="muted">研究立即生效。芯片来自精英、BOSS、据点星级、雷达站类前哨和补给箱。</div>';
      for (const br of ['火力', '战术']) h += `<h3>${br}</h3>` + M.RESEARCH.filter(r => r.br === br).map(r => upRow(r, 'research')).join('');
    } else {
      h += '<div class="muted">城防只花金币，立即生效。</div>' + M.DEFENSE.map(d => upRow(d, 'defense')).join('');
    }
    return h;
  }

  // ---------- 装备 ----------
  function pageGear() {
    let h = '<div class="slots">';
    for (const s of M.SLOTS) {
      const it = M.itemById(P, P.equip[s.k]);
      h += `<div class="slot" data-act="${it ? 'item' : ''}" data-id="${it ? it.id : ''}" style="border-color:${it ? rarColor(it.rar) : '#30353b'}">
        <div class="s">${s.name}</div>${it ? `<div class="nm" style="color:${rarColor(it.rar)}">${esc(itemName(it))}</div><div class="m">${M.mainText(it)}</div>` : '<div class="m" style="margin-top:8px">空</div>'}</div>`;
    }
    h += '</div>';
    h += `<div class="btnRow"><button data-act="autoEquip">一键穿最好的</button><button class="alt" data-act="merge">一键合成</button><button class="alt" data-act="salvageLow">拆解白绿</button></div>`;
    h += `<div class="muted">背包 ${P.bag.length} / ${M.BAG_MAX}。3 件同品质（未装备）合成 1 件高一档的。背包满了新掉的装备直接拆成金币。</div>`;
    const list = P.bag.slice().sort((a, b) => b.rar - a.rar || M.itemScore(b) - M.itemScore(a));
    h += '<div class="bag">' + (list.length ? list.map(it => `<div class="it" data-act="item" data-id="${it.id}">
      <span class="dot" style="background:${rarColor(it.rar)}"></span><span class="nm" style="color:${rarColor(it.rar)}">${esc(itemName(it))}</span>
      ${M.isEquipped(P, it) ? '<span class="tagE">已装备</span>' : ''}${it.isNew ? '<span class="tagN">新</span>' : ''}
      <span class="m">${M.mainText(it)}<br>${it.aff.length} 条词条</span></div>`).join('') : '<div class="muted" style="padding:12px 0">还没有装备。打据点、杀精英、开补给箱会掉。</div>') + '</div>';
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
    let h = `<div class="big" style="color:${rarColor(it.rar)};font-size:24px">${esc(itemName(it))}</div>`;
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
    else if (act === 'enhance') { M.enhance(P, id); saveP(); renderBase(); openItem(id); return; }
    else if (act === 'salvage') M.salvage(P, [id]);
    saveP(); show('sheet', false); renderBase();
  };

  // ---------- 补给：补给站 + 补给箱 ----------
  function pageSupply() {
    const now = Date.now();
    let h = '<h3 style="margin-top:0">补给站</h3><div class="muted">出战前在据点详情里选，最多带 2 种，开局时消耗。零件来自工厂类前哨、补给箱。</div>';
    for (const s of M.SUPPLIES) {
      const can = P.parts >= s.parts && P.coins >= s.coin;
      h += `<div class="up"><div class="info"><div class="n">${s.name}<small>库存 ${P.supplies[s.id] || 0}</small></div><div class="d">${s.text}</div>
        <div class="c"><span class="${P.parts < s.parts ? 'no' : ''}">零件 ${s.parts}</span> · <span class="${P.coins < s.coin ? 'no' : ''}">金币 ${fmt(s.coin)}</span></div></div>
        <button class="small" data-act="craft" data-id="${s.id}" ${can ? '' : 'disabled'}>制作</button></div>`;
    }
    const bx = P.box, free = M.boxFreeToday(P, now);
    h += `<h3>补给箱</h3><div class="muted">掉装备、芯片、零件、燃料。补给券来自每日任务、BOSS 首通、守住反扑。</div>
      <div class="kv2"><span>补给券</span><span>${P.tickets}（开一次 ${M.BOX_COST} 张）</span></div>
      <div class="kv2"><span>保底</span><span>再开 ${10 - bx.pity10} 次必出史诗以上，再开 ${40 - bx.pity40} 次必出传说</span></div>
      <div class="btnRow"><button data-act="boxFree" ${free ? '' : 'disabled'}>${free ? '今日免费开 1 次' : '今日免费已用'}</button></div>
      <div class="btnRow"><button class="alt" data-act="box" data-n="1" ${P.tickets >= M.BOX_COST ? '' : 'disabled'}>开 1 次</button>
        <button class="alt" data-act="box" data-n="10" ${P.tickets >= M.BOX_COST * 10 ? '' : 'disabled'}>开 10 次</button></div>`;
    return h;
  }

  function boxLine(r) {
    if (r.kind === 'item') return r.items.length ? itemLine(r.item) : `<span>${esc(itemName(r.item))}</span><span>背包满，拆成 ${fmt(r.salvaged)} 金币</span>`;
    return `<span>${PRODN[r.kind]}</span><span>+${fmt(r.amount)}</span>`;
  }

  // ---------- 任务 ----------
  function pageTask() {
    const now = Date.now(), d = M.dailyEnsure(P, now), rw = M.taskReward(P);
    let h = `<div class="muted">每天换 3 个任务（${d.date}）。每个奖励 补给券 +${rw.tickets}、金币 +${fmt(rw.coins)}。</div>`;
    d.tasks.forEach((t, i) => {
      const done = t.prog >= t.goal;
      h += `<div class="up"><div class="info"><div class="n">${esc(t.text)}</div><div class="c">${fmt(t.prog)} / ${fmt(t.goal)}</div>
        <div class="prog"><div style="width:${t.prog / t.goal * 100}%"></div></div></div>
        <button class="small" data-act="claim" data-i="${i}" ${done && !t.claimed ? '' : 'disabled'}>${t.claimed ? '已领' : '领取'}</button></div>`;
    });
    const all = d.tasks.every(t => t.claimed);
    h += `<div class="up"><div class="info"><div class="n">全部完成</div><div class="d">补给券 +3、芯片 +${Math.round(5 * [1, 1.8, 3][M.topRegionIdx(P)])}；连续 7 天再送补给券 +10</div>
      <div class="c">连续完成 ${d.streak} 天</div></div>
      <button class="small" data-act="claimBonus" ${all && !d.bonus ? '' : 'disabled'}>${d.bonus ? '已领' : '领取'}</button></div>`;
    return h;
  }

  // ---------- 设置 ----------
  function pageSet() {
    let h = `<div class="sw">
      <label><input type="checkbox" data-set="speed2" ${settings.speed2 ? 'checked' : ''}>2 倍速</label>
      <label><input type="checkbox" data-set="nums" ${settings.nums ? 'checked' : ''}>伤害数字</label>
      <label><input type="checkbox" data-set="fps" ${settings.fps ? 'checked' : ''}>显示帧率</label></div>`;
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
    else if (act === 'free') startFree();
    else if (act === 'resume') resumeRun();
    else if (act === 'collect') {
      const g = M.collect(P, now); saveP(); renderBase();
      openRewards('前哨产出', ['coin', 'parts', 'fuel', 'chips'].filter(k => g[k] > 0).map(k => `<span>${PRODN[k]}</span><span>+${fmt(g[k])}</span>`));
    }
    else if (act === 'sweep') {
      const R = M.sweep(P, selNode, now); saveP(); renderBase();
      if (R) openRewards('扫荡 ' + M.NODES[selNode].name, [`<span>金币</span><span>+${fmt(R.coins + R.salvaged)}</span>`, `<span>芯片</span><span>+${R.chips}</span>`].concat(R.items.map(itemLine)));
    }
    else if (act === 'growTab') { growTab = b.dataset.v; renderBase(); }
    else if (act === 'up') {
      const t = b.dataset.t, def = (t === 'research' ? M.RESEARCH : M.DEFENSE).find(d => d.id === b.dataset.id);
      if (M.upgrade(P, def, t)) { saveP(); renderBase(); }
    }
    else if (act === 'craft') { if (M.craft(P, b.dataset.id)) { saveP(); renderBase(); } }
    else if (act === 'boxFree' || act === 'box') {
      const n = act === 'boxFree' ? 1 : +b.dataset.n, out = [];
      for (let i = 0; i < n; i++) { const r = M.openBox(P, now, Math.random, act === 'boxFree'); if (r) out.push(r); }
      saveP(); renderBase();
      if (out.length) openRewards(`补给箱 ×${out.length}`, out.map(boxLine));
    }
    else if (act === 'claim') { if (M.claimTask(P, now, +b.dataset.i)) { saveP(); renderBase(); } }
    else if (act === 'claimBonus') {
      const r = M.claimBonus(P, now); saveP(); renderBase();
      if (r) openRewards('今日任务全部完成', [`<span>补给券</span><span>+${r.tickets + r.streakBonus}${r.streakBonus ? '（含连续 7 天奖励）' : ''}</span>`, `<span>芯片</span><span>+${r.chips}</span>`]);
    }
    else if (act === 'item') openItem(+b.dataset.id);
    else if (act === 'autoEquip') { M.autoEquip(P); saveP(); renderBase(); }
    else if (act === 'merge') {
      for (let r = 0; r < DATA.GOLD; r++) while (M.mergeOnce(P, r)) { /* 合到不能合 */ }
      saveP(); renderBase();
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
  });

  function onSet(e) {
    const el = e.target.closest('[data-set]');
    if (!el) return;
    const k = el.dataset.set;
    settings[k] = el.type === 'checkbox' ? el.checked : el.type === 'range' ? +el.value : el.value;
    saveSettings();
    if (['diff', 'custom', 'cHp', 'cCount', 'cWall'].indexOf(k) >= 0) refreshFree();
    if ((k === 'sup1' || k === 'sup2') && e.type === 'change') renderBase();
  }
  $('page').addEventListener('input', onSet);
  $('page').addEventListener('change', onSet);

  // ================= 出战 =================
  function startNode(id) {
    const n = M.NODES[id], region = M.REGIONS.find(r => r.id === n.region);
    const sg = M.siegeOf(P, id);
    startGame({ diff: { level: 0, hp: n.hp * (sg ? 1.15 : 1), count: 1, wall: 1, reward: n.reward }, waves: n.waves, terrain: n.terrain, special: region.special,
      ctx: { mode: 'node', id, build: settings.build } });
  }
  function startFree() {
    startGame({ diff: currentDiff(), waves: DATA.WAVES, terrain: 'plain', ctx: { mode: 'free', build: settings.build } });
  }
  function startGame(o) {
    del(KEY_RUN);
    const B = M.bonus(P);
    o.ctx.supplies = M.useSupplies(P, B, [settings.sup1, settings.sup2].filter(Boolean));
    saveP();
    enterGame(new Game(Object.assign({ H: view.H, showNumbers: settings.nums, B, startSkill: settings.startSkill }, o)));
  }
  function resumeRun() {
    const run = load(KEY_RUN, null);
    if (!run) return renderBase();
    try { enterGame(Game.restore(run, { H: view.H, showNumbers: settings.nums })); }
    catch (e) { console.error(e); del(KEY_RUN); renderBase(); }
  }

  function enterGame(g) {
    game = g; paused = false; cardsShown = false; ended = false;
    game.showNumbers = settings.nums;
    game.setHeight(view.H);
    show('base', false); show('end', false); show('pause', false); show('cards', false); show('sheet', false);
    show('hudBtns', true); refreshHudBtns();
    show('devPanel', devMode);
  }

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
    $('pauseInfo').innerHTML = `第 <b>${game.wave}</b> / ${game.waves} 波 · Lv <b>${game.level}</b> · 击杀 <b>${game.kills}</b><br>技能：${owned}`;
    show('pause', true);
  }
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
        <div class="name" style="background:${R.dark}">${c.name}</div>
        <div class="icon" style="background:${sk ? sk.color : (c.id === 'repair' ? '#7fd17f' : '#ffd34a')};${c.evo ? 'border-color:#ffc23a;border-width:5px' : ''}">${sk ? sk.short : (c.id === 'repair' ? '修' : '金')}</div>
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
    setTimeout(() => {
      choosing = false;
      if (!game || game.state !== 'choose') return;
      game.pick(game.cards[i]);
      if (game.state === 'choose') showCards();
      else { cardsShown = false; show('cards', false); }
    }, 220);
  }

  // ---------- 结算 ----------
  const DMG_NAME = { gun: '枪械', split: '分裂子弹', boombullet: '爆炸子弹', elecbullet: '电磁子弹', lance: '电磁穿刺', air: '空投轰炸', thermo: '温压弹', ice: '冰爆', drone: '无人机', turret: '墙上炮塔', mine: '地雷' };
  const DMG_COL = { gun: SKILLS.gun.color, split: '#ff9d3c', boombullet: '#ffb15a', elecbullet: '#8cc8ff', lance: SKILLS.lance.color, air: SKILLS.air.color, thermo: SKILLS.thermo.color, ice: SKILLS.ice.color, drone: SKILLS.drone.color, turret: '#c9cdd2', mine: '#ff9a3a' };

  function endRun() {
    ended = true; clearTimeout(autoTimer);
    show('cards', false); show('hudBtns', false); show('devPanel', false);
    const win = game.state === 'win';
    let R = null;
    if (!game.stress) { del(KEY_RUN); R = M.finishRun(P, game, game.ctx, Math.random, Date.now()); saveP(); }
    $('endTitle').textContent = win ? '防线守住了！' : '城墙被攻破';
    $('endTitle').style.color = win ? '#ffd34a' : '#ff6a5a';
    const c = game.ctx, node = c && c.mode === 'node' ? M.NODES[c.id] : null;
    const m = Math.floor(game.time / 60), s = Math.floor(game.time % 60);
    const kv = [
      ['据点', node ? node.name : (game.diff.level ? '自由挑战 · 难度 ' + game.diff.level : '自由挑战 · 自定义')],
      ['打到', `第 ${game.wave} / ${game.waves} 波`], ['击杀', game.kills], ['用时', `${m}:${String(s).padStart(2, '0')}`],
    ];
    if (R) {
      if (node && win) kv.push(['星级', `<span class="stars">${starText(R.stars)}</span>${R.newStars ? '（新 +' + R.newStars + '）' : ''}`]);
      kv.push(['金币', '+' + fmt(R.coins) + (win ? '' : '（失败拿 60%）')]);
      kv.push(['芯片', '+' + R.chips]);
      if (R.tickets) kv.push(['补给券', '+' + R.tickets]);
      if (R.siege === 'defended') kv.push(['反扑', '<span style="color:#7ddc6a">守住了！双倍产出 24 小时</span>']);
      if (R.siege === 'retaken') kv.push(['据点', '<span style="color:#7ddc6a">夺回来了，恢复产出</span>']);
    }
    if (c && c.supplies && c.supplies.length) kv.push(['补给', c.supplies.map(id => M.SUPPLIES.find(x => x.id === id).name).join('、')]);
    $('endKv').innerHTML = kv.map(([k, v]) => `<div class="kv"><span>${k}</span><b>${v}</b></div>`).join('');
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
    $('btnAgain').textContent = game.stress ? '退出压测' : '再打一次';
    show('end', true);
  }
  $('btnAgain').onclick = () => {
    show('end', false);
    if (!game || game.stress) { location.search = ''; return; }
    const c = game.ctx;
    if (c && c.mode === 'node') startNode(c.id); else startFree();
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
  window.addEventListener('resize', () => { view = renderer.resize(); if (game) game.setHeight(view.H); });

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
      if (game.state === 'choose' && !cardsShown && !paused) showCards();
      if ((game.state === 'win' || game.state === 'lose') && !ended) endRun();
      devTick(raw);
      renderer.draw(game, { fps: (settings.fps || game.stress) ? fps : 0 });
      saveT += raw;
      if (saveT > 3) { saveT = 0; if (!paused) saveRun(); }
    }
    requestAnimationFrame(frame);
  }

  // 离线缓存（GitHub Pages 上生效；预览环境里会被拒绝，忽略）
  if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
    try { navigator.serviceWorker.register('sw.js').catch(() => { /* 不支持就算了 */ }); } catch (e) { /* ignore */ }
  }

  if (stressMode) {
    show('base', false);
    enterGame(new Game({ stress: true, H: view.H, showNumbers: settings.nums }));
  } else {
    showBase();
  }
  window.__zd = { get game() { return game; }, get P() { return P; }, settings, M };  // 调试用
  requestAnimationFrame(frame);
})();

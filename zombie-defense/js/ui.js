// 菜单、选卡、暂停、存档、主循环
(function () {
  'use strict';
  const DATA = window.ZD_DATA, { Game } = window.ZD_ENGINE, { SKILLS, RARITY, BUILDS } = DATA;
  const $ = id => document.getElementById(id);

  const KEY_SET = 'zd_settings_v1', KEY_META = 'zd_meta_v1', KEY_RUN = 'zd_run_v1';
  const load = (k, d) => { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch (e) { return d; } };
  const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* 存储满或被禁用 */ } };
  const del = k => { try { localStorage.removeItem(k); } catch (e) { /* ignore */ } };

  const settings = Object.assign({ diff: 3, custom: false, cHp: 100, cCount: 100, cWall: 100, auto: true, speed2: false, nums: true, fps: false, build: 'balanced' }, load(KEY_SET, {}));
  const meta = Object.assign({ coins: 0, best: 0, runs: 0, wins: 0 }, load(KEY_META, {}));
  const stressMode = /[?&]stress=1/.test(location.search);
  const devMode = /[?&]dev=1/.test(location.search);
  $('optBuild').innerHTML = Object.entries(BUILDS).map(([k, b]) => `<option value="${k}">${b.name}${b.skills.length ? '（' + b.skills.map(s => SKILLS[s].short).join('') + '）' : ''}</option>`).join('');

  const canvas = $('cv');
  const renderer = window.ZD_RENDER.createRenderer(canvas);
  let view = renderer.resize();

  let game = null, paused = false, cardsShown = false, ended = false, autoTimer = 0, saveT = 0;

  // ---------- 菜单 ----------
  function currentDiff() {
    return settings.custom
      ? DATA.customDiff(settings.cHp / 100, settings.cCount / 100, settings.cWall / 100)
      : DATA.presetDiff(settings.diff);
  }

  function refreshMenu() {
    $('diff').value = settings.diff; $('diffVal').textContent = settings.custom ? '自定义' : settings.diff;
    $('diff').disabled = settings.custom;
    $('useCustom').checked = settings.custom;
    $('custom').style.display = settings.custom ? 'block' : 'none';
    $('cHp').value = settings.cHp; $('cHpV').textContent = settings.cHp + '%';
    $('cCount').value = settings.cCount; $('cCountV').textContent = settings.cCount + '%';
    $('cWall').value = settings.cWall; $('cWallV').textContent = settings.cWall + '%';
    const d = currentDiff();
    $('multInfo').innerHTML = `怪物血量 <b>×${d.hp.toFixed(2)}</b> · 数量 <b>×${d.count.toFixed(2)}</b> · 城墙 <b>×${d.wall.toFixed(2)}</b><br>金币奖励 <b>×${d.reward.toFixed(2)}</b>`;
    $('optAuto').checked = settings.auto; $('optSpeed').checked = settings.speed2;
    $('optNums').checked = settings.nums; $('optFps').checked = settings.fps;
    $('optBuild').value = BUILDS[settings.build] ? settings.build : 'balanced';
    const run = load(KEY_RUN, null);
    $('btnResume').style.display = run ? 'block' : 'none';
    if (run) $('btnResume').textContent = `继续上局（第 ${run.wave} 波 · ${run.diff.level ? '难度 ' + run.diff.level : '自定义'}）`;
    $('stats').innerHTML = `累计金币 <b>${Math.floor(meta.coins)}</b>（之后用于养成）<br>已玩 ${meta.runs} 局 · 胜 ${meta.wins} 局 · 通关最高难度 <b>${meta.best || '-'}</b>`;
    save(KEY_SET, settings);
  }

  $('diff').oninput = e => { settings.diff = +e.target.value; refreshMenu(); };
  $('useCustom').onchange = e => { settings.custom = e.target.checked; refreshMenu(); };
  $('cHp').oninput = e => { settings.cHp = +e.target.value; refreshMenu(); };
  $('cCount').oninput = e => { settings.cCount = +e.target.value; refreshMenu(); };
  $('cWall').oninput = e => { settings.cWall = +e.target.value; refreshMenu(); };
  $('optAuto').onchange = e => { settings.auto = e.target.checked; refreshMenu(); };
  $('optSpeed').onchange = e => { settings.speed2 = e.target.checked; refreshMenu(); };
  $('optNums').onchange = e => { settings.nums = e.target.checked; refreshMenu(); };
  $('optFps').onchange = e => { settings.fps = e.target.checked; refreshMenu(); };
  $('optBuild').onchange = e => { settings.build = e.target.value; refreshMenu(); };

  function show(id, on) { $(id).classList.toggle('show', on); }

  function enterGame(g) {
    game = g; paused = false; cardsShown = false; ended = false;
    game.showNumbers = settings.nums;
    game.setHeight(view.H);
    show('menu', false); show('end', false); show('pause', false); show('cards', false);
    show('hudBtns', true); refreshHudBtns();
    show('devPanel', devMode);
  }

  // ---------- 开发面板（网址加 ?dev=1） ----------
  let devGod = false, devLast = {}, devT = 0;
  $('devWave').onclick = () => { if (game && game.wave < DATA.WAVES) { game.enemies.forEach(e => { e.alive = false; }); game.startWave(game.wave + 1); } };
  $('devPick').onclick = () => { if (game) game.pickQueue.push(0); };
  $('devGold').onclick = () => { if (game) game.pickQueue.push(DATA.GOLD); };
  $('devGod').onclick = () => { devGod = !devGod; $('devGod').textContent = '城墙无敌：' + (devGod ? '开' : '关'); };
  function devTick(dt) {
    if (!devMode || !game) return;
    if (devGod) game.wallHp = game.wallMax;
    devT += dt;
    if (devT < 1) return;
    const lines = [];
    for (const k in game.dmgBySkill) {
      const d = (game.dmgBySkill[k] - (devLast[k] || 0)) / devT;
      lines.push(k.padEnd(10) + ' ' + Math.round(d));
    }
    devLast = Object.assign({}, game.dmgBySkill); devT = 0;
    $('devDps').textContent = 'DPS\n' + lines.join('\n') + '\n怪 ' + game.enemies.length;
  }

  $('btnStart').onclick = () => { del(KEY_RUN); enterGame(new Game({ diff: currentDiff(), H: view.H, showNumbers: settings.nums })); };
  $('btnResume').onclick = () => {
    const run = load(KEY_RUN, null);
    if (!run) return refreshMenu();
    try { enterGame(Game.restore(run, { H: view.H, showNumbers: settings.nums })); }
    catch (e) { console.error(e); del(KEY_RUN); refreshMenu(); }
  };
  $('btnStress').onclick = () => { location.search = '?stress=1'; };

  // ---------- 局内按钮 ----------
  function refreshHudBtns() {
    $('btnAuto').classList.toggle('on', settings.auto);
    $('btnSpeed').textContent = settings.speed2 ? '×2' : '×1';
    $('btnSpeed').classList.toggle('on', settings.speed2);
  }
  $('btnAuto').onclick = () => { settings.auto = !settings.auto; save(KEY_SET, settings); refreshHudBtns(); if (cardsShown && settings.auto) startAutoPick(); };
  $('btnSpeed').onclick = () => { settings.speed2 = !settings.speed2; save(KEY_SET, settings); refreshHudBtns(); };
  $('btnPause').onclick = () => openPause();

  function openPause() {
    if (!game || ended || game.stress) { if (game && game.stress) location.search = ''; return; }
    paused = true; saveRun();
    const owned = game.owned.map(k => SKILLS[k].name).join('、');
    $('pauseInfo').innerHTML = `第 <b>${game.wave}</b> 波 · Lv <b>${game.level}</b> · 击杀 <b>${game.kills}</b><br>技能：${owned}`;
    show('pause', true);
  }
  $('btnContinue').onclick = () => { paused = false; show('pause', false); };
  $('btnToMenu').onclick = () => { saveRun(); game = null; show('pause', false); show('hudBtns', false); show('cards', false); show('menu', true); refreshMenu(); };
  $('btnGiveUp').onclick = () => { show('pause', false); if (game) { game.state = 'lose'; paused = false; } };

  // ---------- 选卡 ----------
  function cardLevelText(c) {
    const R = RARITY[c.rar];
    const rar = `<span class="rar" style="color:${R.dark}">${R.name}</span>`;
    if (c.evo) return rar + ' · 进化';
    if (c.learn) return rar + ' · 新技能';
    if (!c.skill) return rar;
    const lv = game.cardLv[c.id] || 0;
    return `${rar} · ${lv} / ${c.def.max}`;
  }

  function showCards() {
    cardsShown = true;
    const row = $('cardRow'); row.innerHTML = '';
    game.cards.forEach((c, i) => {
      const sk = c.skill ? SKILLS[c.skill] : null;
      const d = document.createElement('div');
      const R = RARITY[c.rar];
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
    show('cards', true);
    if (settings.auto) startAutoPick(); else $('autoBar').firstElementChild.style.width = '0';
  }

  function startAutoPick() {
    clearTimeout(autoTimer);
    const bar = $('autoBar').firstElementChild;
    bar.style.transition = 'none'; bar.style.width = '0';
    requestAnimationFrame(() => { bar.style.transition = 'width 1.8s linear'; bar.style.width = '100%'; });
    autoTimer = setTimeout(() => {
      if (!cardsShown || !settings.auto || paused) return;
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
  function endRun() {
    ended = true; clearTimeout(autoTimer);
    show('cards', false); show('hudBtns', false); show('devPanel', false);
    const win = game.state === 'win';
    if (!game.stress) {
      del(KEY_RUN);
      meta.runs++; meta.coins += game.coins;
      if (win) { meta.wins++; if (game.diff.level) meta.best = Math.max(meta.best, game.diff.level); }
      save(KEY_META, meta);
    }
    $('endTitle').textContent = win ? '防线守住了！' : '城墙被攻破';
    $('endTitle').style.color = win ? '#ffd34a' : '#ff6a5a';
    const m = Math.floor(game.time / 60), s = Math.floor(game.time % 60);
    const kv = [
      ['难度', game.diff.level ? game.diff.level : '自定义'],
      ['打到', `第 ${game.wave} 波`], ['等级', 'Lv ' + game.level],
      ['击杀', game.kills], ['用时', `${m}:${String(s).padStart(2, '0')}`],
      ['金币', '+' + Math.floor(game.coins)],
    ];
    $('endKv').innerHTML = kv.map(([k, v]) => `<div class="kv"><span>${k}</span><b>${v}</b></div>`).join('');
    const names = { gun: '枪械', split: '分裂子弹', boombullet: '爆炸子弹', elecbullet: '电磁子弹', lance: '电磁穿刺', air: '空投轰炸', thermo: '温压弹', ice: '冰爆', drone: '无人机' };
    const cols = { gun: SKILLS.gun.color, split: '#ff9d3c', boombullet: '#ffb15a', elecbullet: '#8cc8ff', lance: SKILLS.lance.color, air: SKILLS.air.color, thermo: SKILLS.thermo.color, ice: SKILLS.ice.color, drone: SKILLS.drone.color };
    const tot = Object.values(game.dmgBySkill).reduce((a, b) => a + b, 0) || 1;
    $('endBars').innerHTML = Object.entries(game.dmgBySkill).sort((a, b) => b[1] - a[1]).map(([k, v]) => {
      const p = v / tot * 100;
      return `<div class="bar"><span class="n">${names[k] || k}</span><span class="b"><div style="width:${p}%;background:${cols[k] || '#aaa'}"></div></span><span class="p">${p.toFixed(0)}%</span></div>`;
    }).join('');
    show('end', true);
  }
  $('btnAgain').onclick = () => { show('end', false); if (game && game.stress) { location.search = ''; return; } enterGame(new Game({ diff: currentDiff(), H: view.H, showNumbers: settings.nums })); };
  $('btnEndMenu').onclick = () => { if (game && game.stress) { location.search = ''; return; } game = null; show('end', false); show('menu', true); refreshMenu(); };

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
    } else {
      if (idleGame.state === 'choose') idleGame.pick(idleGame.cards[idleGame.autoPickIndex(idleGame.cards, 'balanced')]);
      idleGame.update(dt);
      renderer.draw(idleGame, null);
    }
    requestAnimationFrame(frame);
  }

  // 主菜单背后放一局慢慢走的僵尸当背景
  const idleGame = new Game({ diff: DATA.presetDiff(1), H: view.H, showNumbers: false });
  idleGame.wallHp = idleGame.wallMax = 1e9;

  refreshMenu();
  if (stressMode) {
    enterGame(new Game({ stress: true, H: view.H, showNumbers: settings.nums }));
  }
  window.__zd = { get game() { return game; }, settings };  // 调试用
  requestAnimationFrame(frame);
})();

# 无头浏览器测试：手机视口走一遍（含幸存者和人员页、武器克制提醒） 地图 → 据点（攻城、检查点、收复后守城）→ 战斗 → 结算 → 答题工单 → 基地（建造、升级、电力不够、搬迁、拆除、停工、研究、城防、制作、补给箱）→ 任务 → 区域 → 武器库 / 机库 → 深渊 → 后两个区域 → 成就图鉴 → 轮回 → 存档 → 旧存档迁移（v2、v3）→ 电脑版，截图
# 用法：python3 tools/browser_test.py [截图目录]   （需要 playwright 和 chrome）
import sys, pathlib, http.server, threading, functools
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/zd_shots'); OUT.mkdir(exist_ok=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8765), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:8765/index.html'

FAST = """(target) => { const g = window.__zd.game; let n = 0;
  while (g && g.state !== 'win' && g.state !== 'lose' && n < 30 * 900 && !(target && g.wave >= target)) {
    if (g.state === 'choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1 / 30); n++; } }"""
PAUSE = "document.getElementById('btnPause').click()"
# 出战页换区域：点区域牌子打开区域弹卡，再点那个区域
REGION = "(i) => { document.querySelector('[data-act=regionInfo]').click(); document.querySelector('#sheet [data-act=region][data-r=\"' + i + '\"]').click(); }"
# 界面指标（设计-界面改进.md 第 2 节）：首屏图片占屏、页面里的字数、系统下拉框个数、出战按钮在不在屏幕里
METRICS = """() => { const vw = innerWidth, vh = innerHeight;
  const clip = r => Math.max(0, Math.min(r.right, vw) - Math.max(r.left, 0)) * Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, 0));
  let img = 0; for (const el of document.querySelectorAll('#base img, #base .goMap')) if (!el.closest('.goMap, svg') || el.classList.contains('goMap')) img += clip(el.getBoundingClientRect());
  let chars = 0; const w = document.createTreeWalker(document.getElementById('page'), NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const r = w.currentNode.parentElement.getBoundingClientRect(); if (r.bottom > 0 && r.top < vh && r.width > 0) chars += w.currentNode.textContent.trim().length; }
  const go = document.querySelector('[data-act=start]'), gr = go && go.getBoundingClientRect(), pg = document.getElementById('page');
  return { img: Math.round(img / (vw * vh) * 100) + '%', chars, selects: document.querySelectorAll('#page select').length, tabIcons: document.querySelectorAll('#tabs .tic img').length,
    start: go ? (gr.top >= 0 && gr.bottom <= vh ? 'on screen' : 'OFF SCREEN') : 'none', scroll: pg.scrollHeight > pg.clientHeight + 1 }; }"""
GOD = "(() => { const g = window.__zd.game; g.wallMax = g.wallHp = 1e9; g.timeLimit = 1e9; })()"   # 只看画面的局：打不死、不天黑

errors = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e) + ' @ ' + (e.stack or '')[:600]))
    pg.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    pg.goto(URL); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / '00_title.png'))
    pg.tap('#title .tVer'); pg.wait_for_timeout(400)
    pg.screenshot(path=str(OUT / '00_log.png'))
    pg.tap('#tLog [data-tact=close]'); pg.wait_for_timeout(200)
    pg.tap('#title'); pg.wait_for_timeout(600)
    pg.screenshot(path=str(OUT / '0_map.png'))
    m = pg.evaluate(METRICS); print('出战页指标:', m)
    if m['start'] != 'on screen' or m['selects'] or m['scroll'] or m['tabIcons'] != 5 or int(m['img'][:-1]) < 70: errors.append('出战页指标没过: ' + str(m))
    # 出战页的弹卡：据点详情、区域、战前设置、出战槽
    for act, name in [('nodeInfo', 'node'), ('regionInfo', 'region'), ('openCfg', 'cfg'), ('openFree', 'free'), ('openAbyss', 'abyss')]:
        pg.tap('[data-act=%s]' % act); pg.wait_for_timeout(250)
        if name in ('node', 'cfg'): pg.screenshot(path=str(OUT / ('0_sheet_%s.png' % name)))
        pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(120)
    pg.tap('[data-act=openPick][data-k=weapon]'); pg.wait_for_timeout(250)
    pg.screenshot(path=str(OUT / '0_pick_weapon.png'))
    print('没武器库时点别的枪不换:', pg.evaluate("(() => { document.querySelector('[data-act=pick][data-v=shotgun]').click(); return window.__zd.M.curWeapon(window.__zd.P); })()"))
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(120)
    pg.tap('#resLine'); pg.wait_for_timeout(200); print('资源弹卡:', pg.inner_text('#sheetBody').replace('\n', ' ')); pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(120)

    # 第一个据点：手动选一张卡
    pg.evaluate("window.__zd.settings.auto = false")
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.wait_for_selector('#cards.show', timeout=30000)
    pg.evaluate("window.__zd.settings.auto = true")
    pg.tap('#cardRow .card >> nth=0'); pg.wait_for_timeout(500)
    pg.evaluate(FAST)
    pg.wait_for_selector('#end.show', timeout=10000); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '1_end.png'))
    print('第一局:', pg.inner_text('#endTitle'), pg.evaluate("JSON.stringify({c: window.__zd.P.coins, chip: window.__zd.P.chips, nodes: window.__zd.P.nodes, daily: window.__zd.P.daily.tasks.map(t => t.text + ' ' + t.prog)})"))
    print('第一局是攻城:', pg.evaluate("[window.__zd.game.attack, window.__zd.M.nodeMode(window.__zd.P, 'f1')]"))
    pg.tap('#btnEndMenu'); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '1b_map_after.png'), full_page=True)

    # 攻城：第二个据点打到一半被打退 → 检查点 → 从检查点出发打赢
    pg.tap('[data-act=node][data-id=f2]', force=True); pg.wait_for_timeout(150)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 3); pg.wait_for_timeout(2600)
    pg.screenshot(path=str(OUT / '1c_attack.png'))
    pg.evaluate(FAST, 5)
    pg.evaluate("window.__zd.game.wallHp = 1"); pg.evaluate(FAST)
    pg.wait_for_selector('#end.show', timeout=10000); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '1d_attack_lose.png'))
    print('攻城被打退:', pg.inner_text('#endTitle'), '|', pg.inner_text('#endKv').replace('\n', ' '), '| 存档检查点', pg.evaluate("window.__zd.P.cps.f2 && window.__zd.P.cps.f2.sec"), '| 按钮', pg.inner_text('#btnAgain'))
    pg.tap('#btnEndMenu'); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '1e_map_cp.png'), full_page=True)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(300)
    print('从检查点出发:', pg.evaluate("(() => { const g = window.__zd.game; return [g.attack, g.fromCp, g.wave, Math.round(g.wallHp / g.wallMax * 100) + '%', g.timeLimit, g.level, g.owned.join(',')]; })()"))
    pg.evaluate("window.__zd.game.wallMax *= 50; window.__zd.game.wallHp = window.__zd.game.wallMax * 0.9")
    pg.evaluate(FAST, 10)
    pg.evaluate("window.__zd.game.blockY > 0 && (() => { const g = window.__zd.game; let n = 0; while (!g.blocked && g.state === 'run' && n++ < 3000) g.update(1 / 30); })()"); pg.wait_for_timeout(1200)
    pg.screenshot(path=str(OUT / '1f_core.png'))
    pg.evaluate("window.__zd.game.timeLimit = 1e9"); pg.evaluate(FAST)
    pg.wait_for_selector('#end.show', timeout=10000); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '1g_attack_win.png'))
    print('攻城收复:', pg.inner_text('#endTitle'), '|', pg.inner_text('#endKv').replace('\n', ' '), '| 星', pg.evaluate("window.__zd.P.nodes.f2.stars"), '| 检查点清掉', pg.evaluate("!window.__zd.P.cps.f2"), '| 按钮', pg.inner_text('#btnAgain'))
    pg.tap('#btnAgain'); pg.wait_for_timeout(300)
    print('再打是守城:', pg.evaluate("[window.__zd.game.attack, window.__zd.game.ctx.id]"))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)
    # 攻城打到一半存档续玩
    pg.tap('[data-act=node][data-id=f3]', force=True); pg.wait_for_timeout(150)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 4); pg.wait_for_timeout(300)
    before = pg.evaluate("(() => { const g = window.__zd.game; return [g.wave, Math.round(g.dist), g.enemies.filter(e => e.alive && e.struct).length]; })()")
    pg.evaluate(PAUSE); pg.wait_for_timeout(150); pg.tap('#btnToMenu'); pg.wait_for_timeout(200)
    pg.reload(); pg.wait_for_timeout(600)
    print('攻城续玩按钮:', pg.inner_text('[data-act=resume]'))
    pg.tap('[data-act=resume]'); pg.wait_for_timeout(300)
    print('攻城续玩:', before, '→', pg.evaluate("(() => { const g = window.__zd.game; return [g.attack, g.wave, Math.round(g.dist), g.enemies.filter(e => e.alive && e.struct).length, g.cp && g.cp.sec]; })()"))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 任务页
    pg.tap('#tabs [data-tab=task]'); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '2_task.png'))

    # 答题工单：收复第一个据点后开放，送 3 张；答对给奖励、答错进错题本、不会拿 1/3；标记有问题；刷新不换题；关掉不补单
    QZ = "JSON.stringify((() => { const Q = window.__zd.P.quiz; return { on: Q.on, cards: Q.cards.length, t: Q.t > 0, box: Object.keys(Q.box).length, streak: Q.streak, rp: Q.rp, n: Q.stats.n, right: Q.stats.right, skip: Q.stats.skip, wrong: Q.stats.wrong, flag: Q.flag.length }; })())"
    RES = "[window.__zd.P.coins, window.__zd.P.parts, window.__zd.P.fuel, window.__zd.P.chips]"
    QV = "(() => { const v = window.__zd.Q.view(window.__zd.P.quiz.cards[0]); return [v.ans, v.scene, v.opts.join('|')]; })()"
    pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(250)
    print('工单开放:', pg.evaluate(QZ), '| 入口气泡:', pg.inner_text('[data-act=openQuiz] .bub'))
    pg.screenshot(path=str(OUT / '2a_quiz_map.png'))
    v0 = pg.evaluate(QV)
    pg.reload(); pg.wait_for_timeout(800)
    print('刷新后同一道题、同一个选项顺序:', pg.evaluate(QV) == v0)
    pg.tap('[data-act=openQuiz]'); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '2b_quiz_card.png'))
    r0 = pg.evaluate(RES)
    pg.tap(f'#sheet [data-act=qAns][data-c="{v0[0]}"]'); pg.wait_for_timeout(1300)
    pg.screenshot(path=str(OUT / '2c_quiz_right.png'), full_page=True)
    r1 = pg.evaluate(RES)
    print('答对:', pg.inner_text('#sheetBody .qstamp'), '| 奖励:', pg.inner_text('#sheetBody .qrw').replace('\n', ' '), '| 资源变化:', [b - a for a, b in zip(r0, r1)])
    if not any(b > a for a, b in zip(r0, r1)): errors.append('答对没拿到资源')
    pg.tap('#sheet [data-act=qNext]'); pg.wait_for_timeout(250)
    a = pg.evaluate(QV)[0]
    pg.tap(f'#sheet [data-act=qAns][data-c="{(a + 1) % 4}"]'); pg.wait_for_timeout(900)
    pg.screenshot(path=str(OUT / '2d_quiz_wrong.png'), full_page=True)
    print('答错:', pg.inner_text('#sheetBody .qstamp'), '| 选错的标红:', pg.locator('#sheetBody .qopt.wrong').count(), '| 正确的标绿:', pg.locator('#sheetBody .qopt.right').count())
    pg.tap('#sheet [data-act=qFlag]'); pg.wait_for_timeout(150)
    print('标记按钮:', pg.inner_text('#sheet [data-act=qFlag]'))
    pg.tap('#sheet [data-act=qNext]'); pg.wait_for_timeout(250)
    r0 = pg.evaluate(RES)
    pg.tap('#sheet [data-act=qSkip]'); pg.wait_for_timeout(900)
    print('不会:', pg.inner_text('#sheetBody .qstamp'), '| 资源变化:', [b - a for a, b in zip(r0, pg.evaluate(RES))], '| 状态:', pg.evaluate(QZ))
    q = pg.evaluate("JSON.parse(" + QZ + ")")
    if q['box'] != 2 or q['right'] != 1 or q['wrong'] != 1 or q['skip'] != 1 or q['flag'] != 1 or not q['t']: errors.append('工单状态不对: ' + str(q))
    pg.screenshot(path=str(OUT / '2e_quiz_empty.png'))
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(150)
    # 配图题：时序图、仪表；据点上的「!」
    pg.evaluate("window.__zd.P.quiz.cards.push({ src: 'n:f1', qid: 'e_i2c_start', seed: 5, rev: false }, { src: 'b:gen', qid: 'g_divider', seed: 9, rev: false }); window.__zd.renderBase()"); pg.wait_for_timeout(200)
    print('地图上的工单「!」:', pg.locator('.goMid [data-act=openQuiz]').count())
    if not pg.locator('.goMid [data-act=openQuiz]').count(): errors.append('地图上没有工单标记')
    pg.locator('.goMid [data-act=openQuiz]').first.tap(force=True); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '2g_quiz_fig.png'))
    print('配图:', pg.locator('#sheetBody .qfig svg').count())
    if not pg.locator('#sheetBody .qfig svg').count(): errors.append('配图没画出来')
    a = pg.evaluate(QV)[0]; pg.tap(f'#sheet [data-act=qAns][data-c="{a}"]'); pg.wait_for_timeout(800)
    pg.tap('#sheet [data-act=qNext]'); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '2h_quiz_fig2.png'))
    a = pg.evaluate(QV)[0]; pg.tap(f'#sheet [data-act=qAns][data-c="{a}"]'); pg.wait_for_timeout(800)
    print('每日任务里的答题:', pg.evaluate("JSON.stringify(window.__zd.P.daily.tasks.map(t => t.text + ' ' + t.prog))"))
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(150)
    pg.tap('#tabs [data-tab=task]'); pg.wait_for_timeout(150)
    pg.tap('[data-act=taskTab][data-v=quiz]'); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelectorAll('details.qbook')[0].open = true")
    pg.screenshot(path=str(OUT / '2f_quiz_book.png'), full_page=True)
    print('错题本:', pg.locator('details.qbook').count(), '题 | 标记列表:', pg.input_value('#flagTxt')[:40])
    # 关掉工单：不补单、停表；再打开从现在计时
    pg.evaluate("window.__zd.P.quiz.t = Date.now() - 1")
    pg.tap('#btnSet'); pg.wait_for_timeout(150); pg.tap('[data-set=quizOn]'); pg.wait_for_timeout(150)
    print('关掉工单后:', pg.evaluate(QZ))
    pg.tap('[data-set=quizOn]'); pg.wait_for_timeout(150)
    print('再打开:', pg.evaluate(QZ))
    pg.tap('#tabs [data-tab=task]'); pg.wait_for_timeout(100); pg.tap('[data-act=taskTab][data-v=daily]'); pg.wait_for_timeout(100)

    # 基地：给资源；没盖实验室不能研究，打过两个区域 BOSS 可以把指挥部升到 Lv3
    BASE = "JSON.stringify((() => { const P = window.__zd.P, M = window.__zd.M, B = M.baseOf(P); return { hq: B.hq, tiles: B.tiles.map((t, i) => t ? i + ':' + t.b + t.lv : '').filter(Boolean).join(' '), pw: M.powerUse(P) + '/' + M.powerSupply(P), stop: Object.keys(M.stoppedSet(P)).length, coins: P.coins, parts: P.parts }; })())"
    pg.evaluate("Object.assign(window.__zd.P, {coins: 400000, chips: 1000, parts: 1500, fuel: 200, tickets: 60}); Object.assign(window.__zd.P.unlockedWeapons, {shotgun: true, sniper: true})")
    pg.tap('#tabs [data-tab=base]'); pg.wait_for_timeout(250)
    pg.screenshot(path=str(OUT / '3_base_empty.png'))
    print('没盖实验室能研究:', pg.evaluate("window.__zd.M.upgrade(window.__zd.P, window.__zd.M.RESEARCH[0], 'research')"))
    def tile(i):
        if pg.locator('[data-act=bBack]').count(): pg.tap('[data-act=bBack]'); pg.wait_for_timeout(120)
        pg.tap(f'.tile[data-i="{i}"]'); pg.wait_for_timeout(150)
    tile(6); pg.screenshot(path=str(OUT / '3a_build_list.png'), full_page=True)
    pg.tap('[data-act=bBuild][data-b=lab]'); pg.wait_for_timeout(150)
    for _ in range(3): pg.tap('[data-act=up][data-id=r_dmg]'); pg.wait_for_timeout(60)
    print('实验室 Lv1 研究:', pg.evaluate("JSON.stringify(window.__zd.P.research)"), '| 第 5 级:', pg.evaluate("(() => { const P = window.__zd.P, M = window.__zd.M; P.research.r_dmg = 4; return M.upGate(P, M.RESEARCH[0], 'research'); })()"))
    pg.evaluate("window.__zd.P.research.r_dmg = 3")
    tile(4); pg.tap('[data-act=bBuild][data-b=workshop]'); pg.wait_for_timeout(150)
    pg.tap('[data-act=up][data-id=d_turret]'); pg.tap('[data-act=up][data-id=d_mine]'); pg.wait_for_timeout(100)
    tile(8); pg.tap('[data-act=bBuild][data-b=armory]'); pg.wait_for_timeout(150)
    tile(10); pg.tap('[data-act=bBuild][data-b=hangar]'); pg.wait_for_timeout(150)
    print('指挥部 Lv1 建满:', pg.evaluate(BASE))
    tile(7); pg.tap('[data-act=hqUp]'); pg.wait_for_timeout(150); pg.tap('[data-act=hqUp]'); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '3b_hq.png'), full_page=True)
    tile(6)
    for _ in range(2): pg.tap('[data-act=bUp]'); pg.wait_for_timeout(120)
    print('升指挥部 Lv3、实验室 Lv3:', pg.evaluate(BASE))
    # 电力不够：12 / 12 时空地上不让盖补给站
    tile(5)
    print('电力不够:', pg.inner_text('[data-act=bBuild][data-b=depot]'), '| 按钮灰:', pg.is_disabled('[data-act=bBuild][data-b=depot]'))
    pg.screenshot(path=str(OUT / '3c_no_power.png'), full_page=True)
    tile(3); pg.tap('[data-act=bBuild][data-b=gen]'); pg.wait_for_timeout(150)
    tile(5); pg.tap('[data-act=bBuild][data-b=depot]'); pg.wait_for_timeout(150)
    pg.tap('[data-act=craft][data-id=medkit]'); pg.tap('[data-act=craft][data-id=terminal]'); pg.wait_for_timeout(100)
    print('盖发电机后盖补给站、制作:', pg.evaluate(BASE), pg.evaluate("JSON.stringify(window.__zd.P.supplies)"))
    # 搬迁：补给站 5 → 9（空地）；仓库盖在 11，再和机库（10）互换到补给站旁边，有相邻加成
    tile(5); pg.tap('[data-act=bMove]'); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '3d_move.png'))
    pg.tap('.tile[data-i="9"]'); pg.wait_for_timeout(150)
    print('手机搬完回到地块图:', pg.locator('.btiles').count() == 1)
    tile(11); pg.tap('[data-act=bBuild][data-b=store]'); pg.wait_for_timeout(150)
    print('搬迁后:', pg.evaluate(BASE), '| 加成标记', pg.locator('.amark').count(), '| 制作折扣', pg.evaluate("window.__zd.M.craftDisc(window.__zd.P)"))
    pg.tap('[data-act=bMove]'); pg.wait_for_timeout(120); pg.tap('.tile[data-i="10"]'); pg.wait_for_timeout(250)
    print('互换后:', pg.evaluate(BASE), '| 加成标记', pg.locator('.amark').count(), '| 制作折扣', pg.evaluate("window.__zd.M.craftDisc(window.__zd.P)"), '| 研究金币折扣', pg.evaluate("window.__zd.M.labDisc(window.__zd.P)"))
    pg.screenshot(path=str(OUT / '3d2_swapped.png'), full_page=True)
    # 拆除：全额返还；拆发电机后电力不够的不让拆
    c0 = pg.evaluate("window.__zd.P.coins")
    tile(10); pg.tap('[data-act=bDemo]'); pg.wait_for_timeout(100); pg.tap('[data-act=bDemo]'); pg.wait_for_timeout(150)
    print('拆仓库返还:', pg.evaluate("window.__zd.P.coins") - c0, '| 地块空了:', pg.evaluate("!window.__zd.M.baseOf(window.__zd.P).tiles[10]"))
    tile(3); print('拆发电机:', pg.inner_text('[data-act=bDemo]').split('\n')[0], pg.is_disabled('[data-act=bDemo]'))
    pg.tap('[data-act=bBack]'); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '3e_base.png'), full_page=True)
    # 停工：收复港口发电厂多 8 电，用满后发电厂失守 → 排在后面的停工
    pg.evaluate("""() => { const P = window.__zd.P, M = window.__zd.M; P.coins += 1e6; P.parts += 2000; P.nodes.p5 = { stars: 1, clears: 1 }; M.build(P, 10, 'store'); M.bUpgrade(P, 10); M.bUpgrade(P, 4); M.bUpgrade(P, 8); M.bUpgrade(P, 4); P.nodes.p5.lost = true; }""")
    tile(7); pg.screenshot(path=str(OUT / '3f_stop_hq.png'), full_page=True)
    pg.tap('[data-act=bBack]'); pg.wait_for_timeout(150)
    print('发电厂失守停工:', pg.evaluate(BASE), '| 停工地块', pg.locator('.tile.off').count(), '| 提示', pg.locator('.alert').count())
    pg.screenshot(path=str(OUT / '3g_stop.png'), full_page=True)
    pg.evaluate("(() => { const P = window.__zd.P, M = window.__zd.M; delete P.nodes.p5; M.demolish(P, 10); const g = M.findB(P, 'gen'); M.bUpgrade(P, g.i); M.bUpgrade(P, g.i); })()")
    print('补发电后:', pg.evaluate(BASE))
    pg.tap('#tabs [data-tab=people]'); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '3h_people.png'))

    # 补给箱：出战页右上角的悬浮入口，开完回到补给箱弹卡
    pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(200)
    print('补给箱气泡:', pg.inner_text('[data-act=openBoxCard] .bub'))
    pg.tap('[data-act=openBoxCard]'); pg.wait_for_timeout(200)
    pg.tap('#sheet [data-act=boxFree]'); pg.wait_for_timeout(900); pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(150)
    pg.tap('#sheet [data-act=box][data-n="10"]'); pg.wait_for_timeout(1600)
    pg.screenshot(path=str(OUT / '4_box.png'))
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(150)
    print('开完回到补给箱弹卡:', pg.evaluate("!!document.querySelector('#sheet.show [data-act=boxFree]')"))
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(100)
    print('补给:', pg.evaluate("JSON.stringify({sup: window.__zd.P.supplies, box: window.__zd.P.box, bag: window.__zd.P.bag.length, t: window.__zd.P.tickets})"))
    pg.tap('#tabs [data-tab=gear]'); pg.wait_for_timeout(150); pg.tap('[data-act=autoEquip]'); pg.wait_for_timeout(150)

    # 第一区域全解放 + 产出 + 反扑
    pg.evaluate("""() => { const P = window.__zd.P, now = Date.now();
      for (const id of ['f1','f2','f3','f4','f5','f6','f7','f8']) P.nodes[id] = { stars: id === 'f8' ? 1 : 3, clears: 1, bestCoins: 900 };
      P.lastCollect = now - 5 * 3600e3; P.sieges = [{ id: 'f2', end: now + 3 * 3600e3 }]; P.siegeNext = now + 9e7; }""")
    pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(200)
    pg.evaluate(REGION, 0); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '5_farm.png'))
    pg.tap('[data-act=collect]'); pg.wait_for_timeout(200); pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(100)
    pg.tap('[data-act=node][data-id=f1]', force=True); pg.wait_for_timeout(150)
    pg.tap('[data-act=sweep]'); pg.wait_for_timeout(200)
    print('扫荡:', pg.inner_text('#sheetBody').replace('\n', ' '))
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(100)

    # 守城：打 f2
    pg.tap('[data-act=siegeGo]'); pg.wait_for_timeout(150)
    pg.tap('[data-act=openPick][data-k=sup1]'); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '5b_pick_supply.png'))
    pg.tap('#sheet [data-act=pick][data-v=medkit]'); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '5c_siege_bar.png'))
    print('带上急救包:', pg.evaluate('window.__zd.settings.sup1'))
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST); pg.wait_for_selector('#end.show', timeout=10000); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '6_siege_end.png'))
    print('守城:', pg.inner_text('#endKv').replace('\n', ' '))
    pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 高速公路：撞车尸
    pg.evaluate(REGION, 1); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '7_highway_map.png'))
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(GOD); pg.evaluate(FAST, 5); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / '8_rammer.png'))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 港口：水鬼
    pg.evaluate("window.__zd.P.nodes.h8 = { stars: 1, clears: 1 }")
    pg.tap('#tabs [data-tab=gear]'); pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(150)
    pg.evaluate(REGION, 2); pg.wait_for_timeout(200)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(GOD); pg.evaluate(FAST, 4); pg.wait_for_timeout(1200)
    pg.screenshot(path=str(OUT / '9_drowner.png'))

    # 存档续玩
    pg.evaluate(PAUSE); pg.wait_for_timeout(150); pg.tap('#btnToMenu'); pg.wait_for_timeout(200)
    pg.reload(); pg.wait_for_timeout(600)
    pg.tap('[data-act=resume]'); pg.wait_for_timeout(300)
    print('续玩:', pg.evaluate("[window.__zd.game.terrain, window.__zd.game.special, window.__zd.game.wave]"))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 武器库 / 机库
    pg.evaluate("Object.assign(window.__zd.P, {coins: 900000, parts: 5000}); window.__zd.P.arsenal.rifle = Object.assign(window.__zd.M.weaponState(window.__zd.P, 'rifle'), {bp: 12})")
    pg.tap('#tabs [data-tab=base]'); pg.wait_for_timeout(150)
    tile(8)
    for _ in range(3): pg.tap('[data-act=wLv][data-id=rifle]'); pg.wait_for_timeout(60)
    pg.tap('[data-act=wStar][data-id=rifle]'); pg.wait_for_timeout(100)
    pg.screenshot(path=str(OUT / '10_armory.png'), full_page=True)
    print('武器库 Lv1 上限:', pg.evaluate("JSON.stringify(window.__zd.M.weaponCaps(window.__zd.P))"), pg.evaluate("window.__zd.M.armGate(window.__zd.P, 'rifle', true)"))
    pg.tap('[data-act=wEquip][data-id=shotgun]'); pg.wait_for_timeout(100)
    tile(11)
    pg.tap('[data-act=vBuild][data-id=apc]'); pg.wait_for_timeout(100)
    pg.tap('[data-act=vLv][data-id=apc]'); pg.wait_for_timeout(100)
    pg.screenshot(path=str(OUT / '11_hangar.png'), full_page=True)
    print('机库 Lv1 造直升机:', pg.evaluate("window.__zd.M.vehGate(window.__zd.P, 'heli')"))
    print('武器库:', pg.evaluate("JSON.stringify({w: window.__zd.P.weapon, a: window.__zd.P.arsenal, g: window.__zd.P.garage, v: window.__zd.P.vehicle})"))

    # 深渊：霰弹枪 + 装甲车
    pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '11b_map_loadout.png'))
    pg.tap('[data-act=openAbyss]'); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '11c_abyss_sheet.png'))
    pg.tap('#sheet [data-act=abyss]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 11); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / '12_abyss.png'))
    print('深渊:', pg.evaluate("[window.__zd.game.endless, window.__zd.game.weaponId, window.__zd.game.vehicle && window.__zd.game.vehicle.id, window.__zd.game.wave, window.__zd.game.specials.join(',')]"))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '13_abyss_end.png'))
    print('深渊结算:', pg.inner_text('#endKv').replace('\n', ' '))
    pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 化工园区：喷火器 + 坦克 + 油桶
    pg.evaluate("""() => { const P = window.__zd.P, M = window.__zd.M; P.nodes.p8 = { stars: 1, clears: 1 }; P.unlockedWeapons.flamer = true; P.unlockedWeapons.railgun = true;
      M.setWeapon(P, 'flamer'); P.coins += 200000; P.parts += 5000; M.findB(P, 'hangar').t.lv = 3; M.buildVehicle(P, 'tank'); M.buildVehicle(P, 'heli'); M.setVehicle(P, 'tank'); }""")
    pg.tap('#tabs [data-tab=gear]'); pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(150)
    pg.evaluate(REGION, 3); pg.wait_for_timeout(200)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(GOD); pg.evaluate(FAST, 3); pg.wait_for_timeout(1200)
    pg.screenshot(path=str(OUT / '14_chem_flamer.png'))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 市中心：电磁炮 + 直升机
    pg.evaluate("() => { const P = window.__zd.P, M = window.__zd.M; P.nodes.k8 = { stars: 1, clears: 1 }; M.setWeapon(P, 'railgun'); M.setVehicle(P, 'heli'); }")
    pg.tap('#tabs [data-tab=gear]'); pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(150)
    pg.evaluate(REGION, 4); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '15_city_map.png'))
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(GOD); pg.evaluate(FAST, 4); pg.wait_for_timeout(1000)
    pg.screenshot(path=str(OUT / '16_city_rail.png'))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 技能形态：自由挑战里直接给 6 个技能，各选一个形态，看画面；再弹一次带形态卡的选卡
    FORMS = """(ids) => { const g = window.__zd.game, D = window.ZD_DATA;
      for (const k of ['lance', 'air', 'thermo', 'ice', 'drone']) if (!g.has(k)) { g.owned.push(k); g.cardLv['learn_' + k] = 1; }
      g.maxSlots = 6; g.xpMult = 0;
      for (const id of ids) { const c = D.CARDS.find(x => x.id === id); g.applyDef(c, 2); g.cardLv[id] = 1; }
      return ['gun', 'lance', 'air', 'thermo', 'ice', 'drone'].map(k => k + ':' + g.S[k].form).join(' '); }"""
    for tag, ids in [('a', ['gun_f_fire', 'lance_f_field', 'air_f_fire', 'th_f_vac', 'ice_f_field', 'drone_f_missile']), ('b', ['gun_f_frost', 'lance_f_chain', 'air_f_cluster', 'th_f_burn', 'ice_f_shatter', 'drone_f_beam'])]:
        pg.evaluate("window.__zd.settings.auto = false")
        pg.tap('[data-act=openFree]'); pg.wait_for_timeout(200); pg.tap('#sheet [data-act=free]'); pg.wait_for_timeout(300)
        print('形态 ' + tag + ':', pg.evaluate(FORMS, ids))
        pg.evaluate(GOD); pg.evaluate(FAST, 6); pg.wait_for_timeout(1800)
        pg.screenshot(path=str(OUT / f'26{tag}_forms.png'))
        print('形态 ' + tag + ' 伤害:', pg.evaluate("JSON.stringify(Object.fromEntries(Object.entries(window.__zd.game.dmgBySkill).map(([k, v]) => [k, Math.round(v)])))"), '| 场上电场/冰面', pg.evaluate("window.__zd.game.fx.fields.length"))
        if tag == 'a':
            pg.evaluate("""() => { const g = window.__zd.game, D = window.ZD_DATA;
              g.cards = [g.makeCard(D.CARDS.find(c => c.id === 'lance_field_t'), 2), g.makeCard(D.CARDS.find(c => c.id === 'ice_f_shatter'), 3), g.makeCard(D.CARDS.find(c => c.id === 'drone_mis_r'), 1)];
              g.pickQueue.push(0); g.state = 'choose'; }""")
            pg.wait_for_timeout(900)
            pg.screenshot(path=str(OUT / '26c_follow_cards.png'))
            pg.tap('#cardRow .card >> nth=0'); pg.wait_for_timeout(300)
        pg.evaluate("window.__zd.settings.auto = true")
        pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 成就 / 图鉴
    pg.tap('#tabs [data-tab=task]'); pg.wait_for_timeout(150)
    pg.tap('[data-act=taskTab][data-v=ach]'); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '17_ach.png'))
    n = pg.locator('[data-act=claimAch]:not([disabled])').count()
    if n: pg.locator('[data-act=claimAch]:not([disabled])').first.tap(); pg.wait_for_timeout(150); pg.tap('#sheet [data-act=close]')
    pg.tap('[data-act=taskTab][data-v=codex]'); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '18_codex.png'), full_page=True)
    print('成就可领:', n, '已领:', pg.evaluate("Object.keys(window.__zd.P.ach).join(',')"))

    # 轮回
    pg.evaluate("window.__zd.P.nodes.m8 = { stars: 1, clears: 1 }")
    pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(200)
    pg.tap('[data-act=openRebirth]'); pg.wait_for_timeout(150)
    pg.tap('#sheet [data-act=rebirth]'); pg.wait_for_timeout(100); pg.tap('#sheet [data-act=rebirth]'); pg.wait_for_timeout(200)
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '19_rebirth.png'))
    print('轮回:', pg.evaluate("[window.__zd.P.cycle, Object.keys(window.__zd.P.nodes).length, window.__zd.M.nodeMod(window.__zd.P, 'f1').name]"), pg.inner_text('.goBar .st'))
    pg.tap('[data-act=nodeInfo]'); pg.wait_for_timeout(150); print('据点详情里的词条:', pg.inner_text('#sheetBody .kv2:has-text("轮回词条")').replace('\n', ' ')); pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(100)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    print('轮回局:', pg.evaluate("[window.__zd.game.diff.hp, JSON.stringify(window.__zd.game.mods)]"))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 导出 → 导入
    pg.tap('#btnSet'); pg.wait_for_timeout(200)
    txt = pg.input_value('#expTxt')
    coins = pg.evaluate("window.__zd.P.coins")
    pg.fill('#impTxt', txt); pg.tap('[data-act=import]'); pg.tap('[data-act=import]'); pg.wait_for_timeout(200)
    print('导入后金币一致:', coins == pg.evaluate("window.__zd.P.coins"), len(txt), '字')

    # 旧存档（v2）升级：地图重置、基地保留、弹一次说明
    ctx2 = b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg2 = ctx2.new_page()
    pg2.on('pageerror', lambda e: errors.append(str(e)))
    pg2.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    pg2.goto(URL); pg2.wait_for_timeout(500)
    pg2.evaluate("""() => { const M = window.__zd.M, P = M.newProfile(), now = Date.now(); P.v = 2; delete P.cps; delete P.abyssUnlocked; delete P.notice;
      for (const id of ['f1','f2','f3','f4','f5','f6','f7','f8','h1','h2']) P.nodes[id] = { stars: 3, clears: 2, bestCoins: 900 };
      P.coins = 5000; P.research = { r_dmg: 5 }; P.defense = { d_wall: 6, d_turret: 2, d_mine: 1 }; P.lastCollect = now - 6 * 3600e3;
      localStorage.clear(); localStorage.setItem('zd_profile_v2', JSON.stringify(P)); localStorage.setItem('zd_run_v1', JSON.stringify({ wave: 3 })); }""")
    pg2.reload(); pg2.wait_for_timeout(1200)
    pg2.tap('#title'); pg2.wait_for_timeout(700)
    pg2.screenshot(path=str(OUT / '20_migrate.png'))
    print('v2 存档升级:', pg2.evaluate("(() => { const P = window.__zd.P; return JSON.stringify({ v: P.v, nodes: Object.keys(P.nodes).length, coins: P.coins, chips: P.chips, research: P.research, defense: P.defense, hq: P.base.hq, shotgun: !!P.unlockedWeapons.shotgun, abyss: P.abyssUnlocked, run: localStorage.getItem('zd_run_v1'), oldKept: !!localStorage.getItem('zd_profile_v2'), newSaved: !!localStorage.getItem('zd_profile_v4') }); })()"), '| 说明:', pg2.inner_text('#sheetBody').replace('\n', ' ')[:80])
    pg2.tap('#sheet [data-act=close]'); pg2.wait_for_timeout(200)
    pg2.tap('[data-act=start]'); pg2.wait_for_timeout(300)
    pg2.evaluate(FAST, 3); pg2.wait_for_timeout(1500)
    pg2.screenshot(path=str(OUT / '21_attack_turrets.png'))
    print('升级后第一局:', pg2.evaluate("(() => { const g = window.__zd.game; return [g.attack, g.B.turrets, g.B.mines, g.wallMax]; })()"))
    ctx2.close()

    # 旧存档（v3）升 v4：研究、城防清零全额返还；指挥部按打过的 BOSS 数；武器、载具、据点、检查点保留；旧 key 不动；说明只弹一次
    ctx4 = b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg4 = ctx4.new_page()
    pg4.on('pageerror', lambda e: errors.append(str(e)))
    pg4.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    pg4.goto(URL); pg4.wait_for_timeout(500)
    old = pg4.evaluate("""() => { const M = window.__zd.M, P = M.newProfile(); P.v = 3; delete P.base;
      for (const id of ['f1','f2','f3','f4','f5','f6','f7','f8','h1','h2','h3','h4','h5','h6','h7','h8','p1']) P.nodes[id] = { stars: 3, clears: 2, bestCoins: 900 };
      P.cps = { p2: { sec: 4, snap: { x: 1 } } }; P.stats.runs = 120; P.coins = 7000; P.chips = 30; P.parts = 900;
      P.research = { r_dmg: 8, r_luck: 3, r_crit: 4 }; P.defense = { d_wall: 9, d_turret: 2, d_mine: 1 };
      P.arsenal = { rifle: { lv: 14, star: 2, bp: 3 }, shotgun: { lv: 6, star: 1, bp: 0 } }; P.weapon = 'shotgun'; P.garage = { apc: { lv: 7 } }; P.vehicle = 'apc';
      P.supplies = { medkit: 3 }; P.codex.kills = { walker: 5000 };
      let coin = 0, chip = 0;
      for (const [defs, t] of [[M.RESEARCH, 'research'], [M.DEFENSE, 'defense']]) for (const d of defs) for (let l = 0; l < (P[t][d.id] || 0); l++) { const c = M.costOf(d, l); coin += c.coin; chip += c.chip; }
      const rb = M.rebuildCost(P, 3);
      localStorage.clear(); const raw = JSON.stringify(P); localStorage.setItem('zd_profile_v3', raw); localStorage.setItem('zd_run_v1', JSON.stringify({ wave: 3 }));
      return { coin: P.coins + coin + Math.max(0, rb.coin - coin), chip: P.chips + chip, parts: P.parts + rb.parts, raw }; }""")
    pg4.reload(); pg4.wait_for_timeout(1200)
    pg4.tap('#title'); pg4.wait_for_timeout(700)
    pg4.screenshot(path=str(OUT / '24_v4_notice.png'))
    print('v3 存档升 v4:', pg4.evaluate("""(() => { const P = window.__zd.P, B = window.__zd.M.baseOf(P); return JSON.stringify({ v: P.v, hq: B.hq, tiles: B.tiles.filter(Boolean).length, coins: P.coins, chips: P.chips, research: P.research, defense: P.defense,
      arsenal: P.arsenal.rifle.lv + '/' + P.arsenal.rifle.star + ' ' + P.arsenal.shotgun.lv, garage: P.garage.apc.lv, nodes: Object.keys(P.nodes).length, cp: !!P.cps.p2, sup: P.supplies.medkit, codex: P.codex.kills.walker,
      run: localStorage.getItem('zd_run_v1'), weapon: window.__zd.M.curWeapon(P), veh: window.__zd.M.useVehicle(P) }); })()"""))
    print('返还和补贴对得上:', pg4.evaluate("[window.__zd.P.coins, window.__zd.P.chips, window.__zd.P.parts]") == [old['coin'], old['chip'], old['parts']], '| 旧 key 没动:', pg4.evaluate("localStorage.getItem('zd_profile_v3')") == old['raw'], '| 说明:', pg4.inner_text('#sheetBody').replace('\n', ' ')[:90])
    pg4.tap('#sheet [data-act=close]'); pg4.wait_for_timeout(200)
    pg4.tap('#tabs [data-tab=base]'); pg4.wait_for_timeout(250)
    pg4.screenshot(path=str(OUT / '25_v4_base.png'))
    pg4.reload(); pg4.wait_for_timeout(1000)
    print('升上来的老存档补发工单:', pg4.evaluate("JSON.stringify({ on: window.__zd.P.quiz.on, cards: window.__zd.P.quiz.cards.length })"))
    print('再打开不再弹说明:', not pg4.evaluate("document.getElementById('sheet').classList.contains('show')"), '| 存档 v', pg4.evaluate("JSON.parse(localStorage.getItem('zd_profile_v4')).v"))
    ctx4.close()

    # 电脑版：攻城画面
    ctx3 = b.new_context(viewport={'width': 1600, 'height': 900})
    pg3 = ctx3.new_page()
    pg3.on('pageerror', lambda e: errors.append(str(e)))
    pg3.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    pg3.goto(URL); pg3.wait_for_timeout(1200)
    pg3.click('#title'); pg3.wait_for_timeout(700)
    pg3.screenshot(path=str(OUT / '22_desk_map.png'))
    # 电脑版基地：左边地块图，右边建筑面板
    pg3.evaluate("Object.assign(window.__zd.P, {coins: 300000, parts: 2000, chips: 500})")
    pg3.click('#tabs [data-tab=base]'); pg3.wait_for_timeout(250)
    pg3.screenshot(path=str(OUT / '22a_desk_base.png'))
    pg3.click('.tile[data-i="6"]'); pg3.wait_for_timeout(150); pg3.click('[data-act=bBuild][data-b=lab]'); pg3.wait_for_timeout(150)
    pg3.click('.tile[data-i="10"]'); pg3.wait_for_timeout(150); pg3.click('[data-act=bBuild][data-b=gen]'); pg3.wait_for_timeout(150)
    pg3.click('.tile[data-i="4"]'); pg3.wait_for_timeout(150)
    pg3.screenshot(path=str(OUT / '22b_desk_build.png'))
    pg3.click('[data-act=bBuild][data-b=workshop]'); pg3.wait_for_timeout(150)
    pg3.click('.tile[data-i="6"]'); pg3.wait_for_timeout(200)
    pg3.screenshot(path=str(OUT / '22c_desk_lab.png'))
    pg3.evaluate("window.__zd.P.nodes.f1 = { stars: 1, clears: 1 }; window.__zd.renderBase()"); pg3.wait_for_timeout(200)
    pg3.click('[data-act=openQuiz] >> nth=0'); pg3.wait_for_timeout(300)
    pg3.screenshot(path=str(OUT / '22d_desk_quiz.png'))
    pg3.click('#sheet [data-act=close]'); pg3.wait_for_timeout(150)
    pg3.click('[data-act=bMove]'); pg3.wait_for_timeout(150); pg3.click('.tile[data-i="8"]'); pg3.wait_for_timeout(150)
    print('电脑版基地搬迁:', pg3.evaluate("window.__zd.M.baseOf(window.__zd.P).tiles.map((t, i) => t ? i + ':' + t.b : '').filter(Boolean).join(' ')"))
    pg3.click('#tabs [data-tab=map]'); pg3.wait_for_timeout(200)
    pg3.click('[data-act=start]'); pg3.wait_for_timeout(300)
    pg3.evaluate(GOD); pg3.evaluate(FAST, 6); pg3.wait_for_timeout(2500)
    pg3.screenshot(path=str(OUT / '23_desk_attack.png'))
    ctx3.close()

    # 幸存者：攻城收复救人、人员页、岗位、一键安排、待安置满了、遣散、替换，武器克制提醒
    ctx5 = b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg5 = ctx5.new_page()
    pg5.on('pageerror', lambda e: errors.append(str(e) + ' @ ' + (e.stack or '')[:600]))
    pg5.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    pg5.goto(URL); pg5.wait_for_timeout(1200)
    pg5.tap('#title'); pg5.wait_for_timeout(600)
    pg5.tap('#tabs [data-tab=people]'); pg5.wait_for_timeout(250)
    pg5.screenshot(path=str(OUT / '30_people_empty.png'))
    pg5.tap('#tabs [data-tab=map]'); pg5.wait_for_timeout(200)
    pg5.tap('[data-act=start]'); pg5.wait_for_timeout(300)
    pg5.evaluate(GOD); pg5.evaluate(FAST, 0); pg5.wait_for_timeout(600)
    print('收复救人:', pg5.inner_text('#endKv').replace('\n', ' ')[-60:])
    pg5.screenshot(path=str(OUT / '31_rescue_end.png'))
    pg5.tap('#btnEndMenu'); pg5.wait_for_timeout(300)
    # 盖几座建筑，塞一批人
    pg5.evaluate("""(() => { const Z = window.__zd, P = Z.P, M = Z.M; Object.assign(P, { coins: 5e6, parts: 2e4, chips: 2000 }); M.baseOf(P).hq = 3;
      for (const [i, b] of [[6, 'lab'], [4, 'workshop'], [8, 'armory'], [10, 'gen'], [3, 'dorm'], [5, 'depot'], [9, 'gen'], [11, 'store']]) M.build(P, i, b);
      let s = 9; const r = () => { s = (s * 16807) % 2147483647; return s / 2147483647; };
      for (let k = 0; k < 7; k++) M.addPerson(P, M.makePerson(P, r, k % 5));
      Z.renderBase(); })()""")
    pg5.tap('#tabs [data-tab=people]'); pg5.wait_for_timeout(250)
    pg5.screenshot(path=str(OUT / '32_people_list.png'))
    pg5.tap('[data-act=pAuto]'); pg5.wait_for_timeout(200)
    print('一键安排:', pg5.evaluate("window.__zd.P.people.list.map(p => p.job + p.rar + '@' + (p.post || '-')).join(' ')"), '| 战力', pg5.evaluate("window.__zd.M.power(window.__zd.M.bonus(window.__zd.P))"))
    pg5.screenshot(path=str(OUT / '33_people_auto.png'), full_page=True)
    pg5.tap('h3:has-text("名单") ~ .up.pp >> nth=0'); pg5.wait_for_timeout(250)
    pg5.screenshot(path=str(OUT / '34_person_sheet.png'))
    pg5.tap('#sheet [data-act=pAssign] >> nth=1'); pg5.wait_for_timeout(200)
    pg5.tap('#sheet [data-act=close]'); pg5.wait_for_timeout(150)
    pg5.tap('.prow[data-act=slot] >> nth=0'); pg5.wait_for_timeout(250)
    pg5.screenshot(path=str(OUT / '35_slot_sheet.png'))
    pg5.tap('#sheet [data-act=close]'); pg5.wait_for_timeout(150)
    # 待安置满了：再塞 7 人，回基地弹出处理
    pg5.evaluate("""(() => { const Z = window.__zd, P = Z.P, M = Z.M; let s = 77; const r = () => { s = (s * 16807) % 2147483647; return s / 2147483647; };
      for (let k = 0; k < 7; k++) M.addPerson(P, M.makePerson(P, r, 0)); })()""")
    pg5.tap('#tabs [data-tab=map]'); pg5.wait_for_timeout(200)
    pg5.tap('[data-act=start]'); pg5.wait_for_timeout(300); pg5.evaluate(PAUSE); pg5.wait_for_timeout(200)
    pg5.tap('#btnToMenu'); pg5.wait_for_timeout(500)
    print('待安置满了弹窗:', pg5.evaluate("document.getElementById('sheet').classList.contains('show')"), pg5.inner_text('#sheetBody')[:30].replace('\n', ' '))
    pg5.screenshot(path=str(OUT / '36_overflow.png'))
    pg5.tap('#sheet [data-act=pDismissNow] >> nth=0'); pg5.wait_for_timeout(150)
    pg5.tap('#sheet [data-act=pSwap] >> nth=0'); pg5.wait_for_timeout(200)
    pg5.screenshot(path=str(OUT / '37_swap.png'))
    pg5.tap('#sheet [data-act=pSwapDo] >> nth=0'); pg5.wait_for_timeout(200)
    print('遣散、替换后:', pg5.evaluate("JSON.stringify({ list: window.__zd.P.people.list.length, wait: window.__zd.P.people.wait.length, cap: window.__zd.M.popCap(window.__zd.P), sheet: document.getElementById('sheet').classList.contains('show') })"))
    pg5.evaluate("document.querySelectorAll('#sheet [data-act=close]').forEach(e => e.click())")
    # 建筑面板里的岗位、宿舍
    pg5.tap('#tabs [data-tab=base]'); pg5.wait_for_timeout(200)
    pg5.tap('.tile[data-i="3"]'); pg5.wait_for_timeout(200)
    pg5.screenshot(path=str(OUT / '38_dorm.png'))
    pg5.tap('[data-act=bBack]'); pg5.wait_for_timeout(150)
    pg5.tap('.tile[data-i="6"]'); pg5.wait_for_timeout(200)
    pg5.screenshot(path=str(OUT / '39_lab_post.png'))
    # 武器克制：市中心带喷火器
    pg5.evaluate("""(() => { const Z = window.__zd, P = Z.P, M = Z.M; for (const id in M.NODES) if (M.NODES[id].region !== 'city') P.nodes[id] = { stars: 3, clears: 1 };
      P.unlockedWeapons.flamer = true; P.arsenal.flamer = { lv: 1, star: 0, bp: 0 }; M.setWeapon(P, 'flamer'); Z.renderBase(); })()""")
    pg5.tap('#tabs [data-tab=map]'); pg5.wait_for_timeout(200)
    pg5.evaluate(REGION, 4); pg5.wait_for_timeout(250)
    print('克制提醒:', pg5.inner_text('.goBar .st') if pg5.query_selector('.goBar .st') else '无', '| 武器槽红点', pg5.evaluate("!!document.querySelector('.ld.warn')"))
    pg5.screenshot(path=str(OUT / '40_fit_warn.png'))
    pg5.tap('[data-act=nodeInfo]'); pg5.wait_for_timeout(200)
    pg5.screenshot(path=str(OUT / '41_fit_sheet.png'))
    pg5.tap('#sheet [data-act=close]'); pg5.wait_for_timeout(150)
    pg5.tap('[data-act=openPick][data-k=weapon]'); pg5.wait_for_timeout(200)
    pg5.screenshot(path=str(OUT / '42_fit_pick.png'))
    ctx5.close()

    # 老存档补发幸存者：收复过 12 个据点的 v4 存档，人比人口多也不弹「待安置满了」
    ctx6 = b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg6 = ctx6.new_page()
    pg6.on('pageerror', lambda e: errors.append(str(e)))
    pg6.goto(URL); pg6.wait_for_timeout(800)
    pg6.evaluate("""(() => { const M = window.__zd.M, P = M.newProfile(); delete P.people; P.base.hq = 3; P.stats.runs = 50;
      Object.keys(M.NODES).slice(0, 12).forEach(id => P.nodes[id] = { stars: 2, clears: 3 });
      localStorage.setItem('zd_profile_v4', JSON.stringify(P)); localStorage.removeItem('zd_run_v1'); })()""")
    pg6.reload(); pg6.wait_for_timeout(1000); pg6.tap('#title'); pg6.wait_for_timeout(600)
    print('补发说明:', pg6.inner_text('#sheetBody').replace('\n', ' ')[:70], '| 人数', pg6.evaluate("JSON.stringify({ list: window.__zd.P.people.list.length, wait: window.__zd.P.people.wait.length, posted: window.__zd.P.people.list.filter(p => p.post).length })"))
    pg6.screenshot(path=str(OUT / '43_grant.png'))
    pg6.reload(); pg6.wait_for_timeout(1200)   # 同一标签页刷新不再显示标题画面
    print('补发后再打开不弹:', not pg6.evaluate("document.getElementById('sheet').classList.contains('show')"))
    pg6.tap('#tabs [data-tab=people]'); pg6.wait_for_timeout(250)
    pg6.screenshot(path=str(OUT / '44_grant_people.png'))
    ctx6.close()
    b.close()

srv.shutdown()
print('errors:', errors if errors else 'none')
sys.exit(1 if errors else 0)

# 无头浏览器测试：手机视口走一遍 基地 → 据点 → 战斗 → 结算 → 养成 → 存档，截图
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

errors = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    pg.goto(URL); pg.wait_for_timeout(600)
    pg.screenshot(path=str(OUT / '0_map.png'))

    # 第一个据点：手动选一张卡
    pg.evaluate("window.__zd.settings.auto = false")
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.wait_for_selector('#cards.show', timeout=30000)
    pg.tap('#cardRow .card >> nth=0'); pg.wait_for_timeout(500)
    pg.evaluate("window.__zd.settings.auto = true")
    pg.evaluate(FAST)
    pg.wait_for_selector('#end.show', timeout=10000); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '1_end.png'))
    print('第一局:', pg.inner_text('#endTitle'), pg.evaluate("JSON.stringify({c: window.__zd.P.coins, chip: window.__zd.P.chips, bag: window.__zd.P.bag.length, nodes: window.__zd.P.nodes})"))
    pg.tap('#btnEndMenu'); pg.wait_for_timeout(300)

    # 给点资源，测养成界面
    pg.evaluate("window.__zd.P.coins += 50000; window.__zd.P.chips += 300; for (let i = 0; i < 8; i++) window.__zd.P.bag.push(window.__zd.M.makeItem(window.__zd.P, i % 5));")
    pg.tap('#tabs [data-tab=lab]'); pg.wait_for_timeout(200)
    for _ in range(3): pg.tap('[data-act=up][data-id=r_dmg]'); pg.wait_for_timeout(80)
    pg.tap('[data-act=up][data-id=r_reroll]'); pg.wait_for_timeout(80)
    pg.screenshot(path=str(OUT / '2_lab.png'))
    pg.tap('#tabs [data-tab=def]'); pg.wait_for_timeout(200)
    pg.tap('[data-act=up][data-id=d_turret]'); pg.tap('[data-act=up][data-id=d_mine]'); pg.wait_for_timeout(100)
    pg.tap('#tabs [data-tab=gear]'); pg.wait_for_timeout(200)
    pg.tap('[data-act=autoEquip]'); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '3_gear.png'))
    pg.tap('.bag .it >> nth=0'); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '4_item.png'))
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(100)
    print('养成后:', pg.inner_text('#resBar'))

    # 解锁并打老石桥（窄桥地形），看炮塔、地雷
    pg.evaluate("Object.assign(window.__zd.P.nodes, {f1:{stars:3,clears:1}, f2:{stars:2,clears:1}, f3:{stars:1,clears:1}})")
    pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(200)
    pg.tap('[data-act=node][data-id=f4]', force=True); pg.wait_for_timeout(200)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 6)
    pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / '5_bridge.png'))
    # 刷新按钮
    pg.evaluate("window.__zd.settings.auto = false; window.__zd.game.pickQueue.push(0)")
    pg.wait_for_selector('#cards.show', timeout=10000)
    left = pg.inner_text('#btnReroll'); pg.tap('#btnReroll'); pg.wait_for_timeout(200)
    print('刷新:', left, '->', pg.inner_text('#btnReroll'))
    pg.screenshot(path=str(OUT / '5b_reroll.png'))
    pg.evaluate("window.__zd.settings.auto = true")
    pg.tap('#cardRow .card >> nth=1'); pg.wait_for_timeout(400)

    # 存档续玩
    pg.evaluate("document.getElementById('btnPause').click()"); pg.wait_for_timeout(200)
    pg.tap('#btnToMenu'); pg.wait_for_timeout(300)
    pg.reload(); pg.wait_for_timeout(600)
    assert pg.is_visible('[data-act=resume]'), 'no resume'
    pg.tap('[data-act=resume]'); pg.wait_for_timeout(400)
    print('续玩:', pg.evaluate("[window.__zd.game.terrain, window.__zd.game.wave, window.__zd.game.B.turrets]"))
    pg.evaluate(FAST)
    pg.wait_for_selector('#end.show', timeout=10000)
    print('老石桥:', pg.inner_text('#endTitle'))
    pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 夜路画面
    pg.evaluate("window.__zd.P.nodes.f3 = {stars:3, clears:1}")
    pg.tap('[data-act=node][data-id=f6]', force=True); pg.wait_for_timeout(150)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 5); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / '6_night.png'))
    pg.evaluate("document.getElementById('btnPause').click()"); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu')

    # 导出 → 导入
    pg.tap('#tabs [data-tab=set]'); pg.wait_for_timeout(200)
    txt = pg.input_value('#expTxt')
    coins = pg.evaluate("window.__zd.P.coins")
    pg.fill('#impTxt', txt); pg.tap('[data-act=import]'); pg.tap('[data-act=import]'); pg.wait_for_timeout(200)
    print('导入后金币一致:', coins == pg.evaluate("window.__zd.P.coins"), len(txt), '字')

    # 压测
    pg.goto(URL + '?stress=1'); pg.wait_for_timeout(6000)
    pg.screenshot(path=str(OUT / '7_stress.png'))
    st = pg.evaluate("""() => new Promise(r => { let n=0, t0=performance.now(); function f(){ n++; if (performance.now()-t0<3000) requestAnimationFrame(f); else r({fps: n/3, enemies: window.__zd.game.enemies.length}); } requestAnimationFrame(f); })""")
    print('压测（无头软件渲染）:', st)
    b.close()

srv.shutdown()
print('errors:', errors if errors else 'none')
sys.exit(1 if errors else 0)

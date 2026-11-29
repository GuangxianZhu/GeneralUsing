# 无头浏览器测试：手机视口走一遍 基地 → 据点 → 战斗 → 结算 → 养成 → 补给 → 任务 → 区域 → 存档，截图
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
    pg.evaluate("window.__zd.settings.auto = true")
    pg.tap('#cardRow .card >> nth=0'); pg.wait_for_timeout(500)
    pg.evaluate(FAST)
    pg.wait_for_selector('#end.show', timeout=10000); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '1_end.png'))
    print('第一局:', pg.inner_text('#endTitle'), pg.evaluate("JSON.stringify({c: window.__zd.P.coins, chip: window.__zd.P.chips, nodes: window.__zd.P.nodes, daily: window.__zd.P.daily.tasks.map(t => t.text + ' ' + t.prog)})"))
    pg.tap('#btnEndMenu'); pg.wait_for_timeout(300)

    # 任务页
    pg.tap('#tabs [data-tab=task]'); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '2_task.png'))

    # 养成：给资源，升级
    pg.evaluate("Object.assign(window.__zd.P, {coins: 200000, chips: 1000, parts: 500, fuel: 200, tickets: 60})")
    pg.tap('#tabs [data-tab=grow]'); pg.wait_for_timeout(200)
    for _ in range(3): pg.tap('[data-act=up][data-id=r_dmg]'); pg.wait_for_timeout(60)
    pg.tap('[data-act=growTab][data-v=def]'); pg.wait_for_timeout(150)
    pg.tap('[data-act=up][data-id=d_turret]'); pg.tap('[data-act=up][data-id=d_mine]'); pg.wait_for_timeout(100)
    pg.screenshot(path=str(OUT / '3_grow.png'))

    # 补给：制作、开箱
    pg.tap('#tabs [data-tab=supply]'); pg.wait_for_timeout(200)
    pg.tap('[data-act=craft][data-id=medkit]'); pg.tap('[data-act=craft][data-id=ammo]'); pg.wait_for_timeout(100)
    pg.tap('[data-act=boxFree]'); pg.wait_for_timeout(200); pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(100)
    pg.tap('[data-act=box][data-n="10"]'); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '4_box.png'))
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(100)
    print('补给:', pg.evaluate("JSON.stringify({sup: window.__zd.P.supplies, box: window.__zd.P.box, bag: window.__zd.P.bag.length, t: window.__zd.P.tickets})"))
    pg.tap('#tabs [data-tab=gear]'); pg.wait_for_timeout(150); pg.tap('[data-act=autoEquip]'); pg.wait_for_timeout(150)

    # 第一区域全解放 + 产出 + 反扑
    pg.evaluate("""() => { const P = window.__zd.P, now = Date.now();
      for (const id of ['f1','f2','f3','f4','f5','f6','f7','f8']) P.nodes[id] = { stars: id === 'f8' ? 1 : 3, clears: 1, bestCoins: 900 };
      P.lastCollect = now - 5 * 3600e3; P.sieges = [{ id: 'f2', end: now + 3 * 3600e3 }]; P.siegeNext = now + 9e7; }""")
    pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('[data-act=region][data-r=\"0\"]').click()"); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '5_farm.png'))
    pg.tap('[data-act=collect]'); pg.wait_for_timeout(200); pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(100)
    pg.tap('[data-act=node][data-id=f1]', force=True); pg.wait_for_timeout(150)
    pg.tap('[data-act=sweep]'); pg.wait_for_timeout(200)
    print('扫荡:', pg.inner_text('#sheetBody').replace('\n', ' '))
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(100)

    # 守城：打 f2
    pg.tap('.alert[data-act=siegeGo]'); pg.wait_for_timeout(150)
    pg.select_option('[data-set=sup1]', 'medkit'); pg.wait_for_timeout(150)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST); pg.wait_for_selector('#end.show', timeout=10000); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '6_siege_end.png'))
    print('守城:', pg.inner_text('#endKv').replace('\n', ' '))
    pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 高速公路：撞车尸
    pg.evaluate("document.querySelector('[data-act=region][data-r=\"1\"]').click()"); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '7_highway_map.png'))
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 5); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / '8_rammer.png'))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 港口：水鬼
    pg.evaluate("window.__zd.P.nodes.h8 = { stars: 1, clears: 1 }")
    pg.tap('#tabs [data-tab=gear]'); pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(150)
    pg.evaluate("document.querySelector('[data-act=region][data-r=\"2\"]').click()"); pg.wait_for_timeout(200)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 4); pg.wait_for_timeout(1200)
    pg.screenshot(path=str(OUT / '9_drowner.png'))

    # 存档续玩
    pg.evaluate(PAUSE); pg.wait_for_timeout(150); pg.tap('#btnToMenu'); pg.wait_for_timeout(200)
    pg.reload(); pg.wait_for_timeout(600)
    pg.tap('[data-act=resume]'); pg.wait_for_timeout(300)
    print('续玩:', pg.evaluate("[window.__zd.game.terrain, window.__zd.game.special, window.__zd.game.wave]"))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 导出 → 导入
    pg.tap('#btnSet'); pg.wait_for_timeout(200)
    txt = pg.input_value('#expTxt')
    coins = pg.evaluate("window.__zd.P.coins")
    pg.fill('#impTxt', txt); pg.tap('[data-act=import]'); pg.tap('[data-act=import]'); pg.wait_for_timeout(200)
    print('导入后金币一致:', coins == pg.evaluate("window.__zd.P.coins"), len(txt), '字')
    b.close()

srv.shutdown()
print('errors:', errors if errors else 'none')
sys.exit(1 if errors else 0)

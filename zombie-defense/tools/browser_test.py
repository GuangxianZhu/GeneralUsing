# 无头浏览器测试：手机视口走一遍 基地 → 据点 → 战斗 → 结算 → 养成 → 补给 → 任务 → 区域 → 武器库 / 机库 → 深渊 → 后两个区域 → 成就图鉴 → 轮回 → 存档，截图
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
    pg.goto(URL); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / '00_title.png'))
    pg.tap('#title .tVer'); pg.wait_for_timeout(400)
    pg.screenshot(path=str(OUT / '00_log.png'))
    pg.tap('#tLog [data-tact=close]'); pg.wait_for_timeout(200)
    pg.tap('#title'); pg.wait_for_timeout(600)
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
    pg.tap('[data-act=box][data-n="10"]'); pg.wait_for_timeout(1600)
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

    # 武器库 / 机库
    pg.evaluate("Object.assign(window.__zd.P, {coins: 900000, parts: 5000}); window.__zd.P.arsenal.rifle = Object.assign(window.__zd.M.weaponState(window.__zd.P, 'rifle'), {bp: 12})")
    pg.tap('#tabs [data-tab=grow]'); pg.wait_for_timeout(150)
    pg.tap('[data-act=growTab][data-v=arm]'); pg.wait_for_timeout(150)
    for _ in range(3): pg.tap('[data-act=wLv][data-id=rifle]'); pg.wait_for_timeout(60)
    pg.tap('[data-act=wStar][data-id=rifle]'); pg.wait_for_timeout(100)
    pg.screenshot(path=str(OUT / '10_armory.png'), full_page=True)
    pg.tap('[data-act=wEquip][data-id=shotgun]'); pg.wait_for_timeout(100)
    pg.tap('[data-act=growTab][data-v=veh]'); pg.wait_for_timeout(150)
    pg.tap('[data-act=vBuild][data-id=apc]'); pg.wait_for_timeout(100)
    pg.tap('[data-act=vLv][data-id=apc]'); pg.wait_for_timeout(100)
    pg.screenshot(path=str(OUT / '11_hangar.png'))
    print('武器库:', pg.evaluate("JSON.stringify({w: window.__zd.P.weapon, a: window.__zd.P.arsenal, g: window.__zd.P.garage, v: window.__zd.P.vehicle})"))

    # 深渊：霰弹枪 + 装甲车
    pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(200)
    pg.tap('[data-act=abyss]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 11); pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / '12_abyss.png'))
    print('深渊:', pg.evaluate("[window.__zd.game.endless, window.__zd.game.weaponId, window.__zd.game.vehicle && window.__zd.game.vehicle.id, window.__zd.game.wave, window.__zd.game.specials.join(',')]"))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '13_abyss_end.png'))
    print('深渊结算:', pg.inner_text('#endKv').replace('\n', ' '))
    pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 化工园区：喷火器 + 坦克 + 油桶
    pg.evaluate("""() => { const P = window.__zd.P, M = window.__zd.M; P.nodes.p8 = { stars: 1, clears: 1 }; P.unlockedWeapons.flamer = true; P.unlockedWeapons.railgun = true;
      M.setWeapon(P, 'flamer'); P.coins += 200000; P.parts += 5000; M.buildVehicle(P, 'tank'); M.buildVehicle(P, 'heli'); M.setVehicle(P, 'tank'); }""")
    pg.tap('#tabs [data-tab=gear]'); pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(150)
    pg.evaluate("document.querySelector('[data-act=region][data-r=\"3\"]').click()"); pg.wait_for_timeout(200)
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 3); pg.wait_for_timeout(1200)
    pg.screenshot(path=str(OUT / '14_chem_flamer.png'))
    pg.evaluate(PAUSE); pg.tap('#btnGiveUp'); pg.wait_for_selector('#end.show'); pg.tap('#btnEndMenu'); pg.wait_for_timeout(200)

    # 市中心：电磁炮 + 直升机
    pg.evaluate("() => { const P = window.__zd.P, M = window.__zd.M; P.nodes.k8 = { stars: 1, clears: 1 }; M.setWeapon(P, 'railgun'); M.setVehicle(P, 'heli'); }")
    pg.tap('#tabs [data-tab=gear]'); pg.tap('#tabs [data-tab=map]'); pg.wait_for_timeout(150)
    pg.evaluate("document.querySelector('[data-act=region][data-r=\"4\"]').click()"); pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / '15_city_map.png'))
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    pg.evaluate(FAST, 4); pg.wait_for_timeout(1000)
    pg.screenshot(path=str(OUT / '16_city_rail.png'))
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
    pg.tap('[data-act=rebirth]'); pg.wait_for_timeout(100); pg.tap('[data-act=rebirth]'); pg.wait_for_timeout(200)
    pg.tap('#sheet [data-act=close]'); pg.wait_for_timeout(150)
    pg.screenshot(path=str(OUT / '19_rebirth.png'))
    print('轮回:', pg.evaluate("[window.__zd.P.cycle, Object.keys(window.__zd.P.nodes).length, window.__zd.M.nodeMod(window.__zd.P, 'f1').name]"), pg.inner_text('.card2 .kv2:has-text("轮回词条")'))
    pg.tap('[data-act=start]'); pg.wait_for_timeout(200)
    print('轮回局:', pg.evaluate("[window.__zd.game.diff.hp, JSON.stringify(window.__zd.game.mods)]"))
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

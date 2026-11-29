# 无头浏览器测试：手机视口打开游戏，跑一局、存档续玩、压测，截图
# 用法：python3 tools/browser_test.py  （需要 playwright 和 chrome）
import json, sys, time, pathlib, http.server, threading, functools
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/zd_shots'); OUT.mkdir(exist_ok=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
handler = functools.partial(Quiet, directory=str(ROOT))
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8765), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:8765/index.html'

errors = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    pg.goto(URL); pg.wait_for_timeout(800)
    pg.screenshot(path=str(OUT / '0_menu.png'))

    # 手动选卡流程：关掉自动选卡，开局，等第一次选卡，点第一张
    pg.evaluate("document.getElementById('optAuto').checked=false; document.getElementById('optAuto').dispatchEvent(new Event('change'))")
    pg.tap('#btnStart'); pg.wait_for_timeout(200)
    pg.wait_for_selector('#cards.show', timeout=30000)
    pg.screenshot(path=str(OUT / '1_cards.png'))
    pg.tap('#cardRow .card >> nth=0'); pg.wait_for_timeout(500)
    assert pg.evaluate("window.__zd.game.state") in ('run', 'choose'), 'pick failed'

    # 打开自动 + 2 倍速，快进：直接在页面里加速跑逻辑到第 8 波，看画面
    pg.tap('#btnAuto'); pg.tap('#btnSpeed')
    pg.evaluate("""() => { const g = window.__zd.game;
        let n = 0; while (g.wave < 13 && n < 30*600) { if (g.state==='choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1/30); n++; } }""")
    pg.wait_for_timeout(1500)
    pg.screenshot(path=str(OUT / '2_wave8.png'))
    info = pg.evaluate("() => { const g = window.__zd.game; return {wave:g.wave, lv:g.level, owned:g.owned, wall:g.wallHp, state:g.state} }")
    print('wave8:', info)

    # 存档 → 刷新 → 继续上局
    pg.tap('#btnPause'); pg.wait_for_timeout(200)
    saved = pg.evaluate("JSON.parse(localStorage.getItem('zd_run_v1')).wave")
    pg.reload(); pg.wait_for_timeout(800)
    assert pg.is_visible('#btnResume'), 'no resume button'
    pg.tap('#btnResume'); pg.wait_for_timeout(500)
    resumed = pg.evaluate("window.__zd.game.wave")
    print('saved wave', saved, 'resumed wave', resumed)
    assert saved == resumed

    # 实时跑 2 秒看后期画面（飞行尸、肥尸）
    pg.wait_for_timeout(2500)
    pg.screenshot(path=str(OUT / '2b_resumed.png'))

    # 金卡选卡界面
    pg.evaluate("window.__zd.settings.auto = false; window.__zd.game.pickQueue.push(4)")
    pg.wait_for_selector('#cards.show', timeout=10000); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / '2c_gold.png'))
    pg.evaluate("window.__zd.settings.auto = true")

    # 跑完整局
    pg.evaluate("""() => { const g = window.__zd.game;
        let n = 0; while (g.state!=='win' && g.state!=='lose' && n < 30*900) { if (g.state==='choose') g.pick(g.cards[g.autoPickIndex(g.cards)]); else g.update(1/30); n++; } }""")
    pg.wait_for_timeout(800)
    pg.wait_for_selector('#end.show', timeout=5000)
    pg.screenshot(path=str(OUT / '3_end.png'))
    print('end:', pg.inner_text('#endTitle'), pg.evaluate("localStorage.getItem('zd_meta_v1')"))

    # 压测：真实帧循环跑 8 秒，量帧率
    pg.goto(URL + '?stress=1'); pg.wait_for_timeout(8000)
    pg.screenshot(path=str(OUT / '4_stress.png'))
    st = pg.evaluate("""() => new Promise(r => { let n=0, t0=performance.now(); function f(){ n++; if (performance.now()-t0<3000) requestAnimationFrame(f); else r({fps: n/3, enemies: window.__zd.game.enemies.length, bullets: window.__zd.game.bullets.length}); } requestAnimationFrame(f); })""")
    print('stress (headless, software render):', st)
    b.close()

srv.shutdown()
print('errors:', errors if errors else 'none')
sys.exit(1 if errors else 0)

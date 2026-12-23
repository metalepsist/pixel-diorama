"""기반 틀을 실제로 띄워 보는 회귀 시험."""
from conftest import BASE


def _open(browser, query="", size=(800, 600), dsf=1):
    ctx = browser.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=dsf)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(BASE.as_uri() + query)
    page.wait_for_function("window.__stats && window.__stats.voxels > 0")
    page.wait_for_timeout(300)
    return ctx, page, errs


def test_time_freeze_is_deterministic(browser):
    shots = []
    for _ in range(2):
        ctx, page, errs = _open(browser, "?t=1.5")
        page.wait_for_timeout(400)
        shots.append(page.screenshot())
        assert not errs
        ctx.close()
    assert shots[0] == shots[1]


def test_frozen_redraws_on_drag(browser):
    ctx, page, _ = _open(browser, "?t=1")
    a = page.screenshot()
    page.mouse.move(400, 300); page.mouse.down(); page.mouse.move(520, 300, steps=6); page.mouse.up()
    page.wait_for_timeout(200)
    assert page.screenshot() != a
    ctx.close()


def test_quality_forced_and_stats(browser):
    ctx, page, _ = _open(browser, "?q=0")
    page.wait_for_timeout(1300)
    st = page.evaluate("Object.assign({}, window.__stats)")
    assert st["quality"] == 0 and st["voxels"] > 1000 and st["fps"] > 0
    assert page.evaluate("window.__diorama.D.quality.particles") == 0.35
    ctx.close()


def test_integer_scale_and_portrait_buffer(browser):
    ctx, page, _ = _open(browser, "?t=1", size=(1280, 720))
    page.wait_for_timeout(1200)
    st = page.evaluate("Object.assign({}, window.__stats)")
    assert st["scale"] == 3 and st["buffer"][1] == 240          # 1280x720 → 3배, 세로 240 그대로
    ctx.close()
    ctx, page, _ = _open(browser, "?t=1", size=(390, 844), dsf=2)
    page.wait_for_timeout(1200)
    st = page.evaluate("Object.assign({}, window.__stats)")
    assert st["buffer"][0] >= 320 and st["buffer"][1] > 400    # 세로 화면은 버퍼를 화면 비율로 늘림(픽셀 크기 유지)
    r = page.evaluate("window.__diorama.sceneRect()")
    assert r["x"] >= 0 and r["x"] + r["w"] <= 391 and r["w"] / 390 > 0.85
    ctx.close()


def test_space_pauses(browser):
    ctx, page, _ = _open(browser)
    page.keyboard.press("Space"); page.wait_for_timeout(200)
    a = page.screenshot(); page.wait_for_timeout(500)
    assert page.screenshot() == a
    ctx.close()


def test_bad_sprite_resolves_null(browser):
    ctx, page, errs = _open(browser)
    assert page.evaluate("window.__diorama.D.loadSprite('data:image/png;base64,AAAA').then(s => s)") is None
    assert not errs
    ctx.close()


def test_no_network(browser):
    ctx = browser.new_context()
    page = ctx.new_page()
    seen = []
    page.on("request", lambda r: seen.append(r.url))
    page.goto(BASE.as_uri()); page.wait_for_timeout(800)
    assert all(u.split(":", 1)[0] in ("file", "data", "blob") for u in seen), seen
    ctx.close()


def test_measure_subjects(browser):
    ctx, page, errs = _open(browser, "?t=1")
    reg = page.evaluate("window.__diorama.subjects()")
    assert [r["name"] for r in reg] == ["등 기둥", "물길", "붉은 덩어리"] and reg[0]["need"]
    m = page.evaluate("window.__diorama.measure(2)")
    assert m["t"] == 2 and len(m["subjects"]) == 3
    for s in m["subjects"]:
        assert s["px"] > 0 and s["alonePx"] >= s["px"] and 0 <= s["occluded"] <= 1 and s["css"]["w"] > 0
    # 측정 뒤 화면은 그 시각 그대로(?t=2 로 연 그림과 같음)
    page.wait_for_timeout(200)
    a = page.screenshot()
    ctx2, page2, _ = _open(browser, "?t=2")
    page2.wait_for_timeout(200)
    assert a == page2.screenshot()
    assert not errs
    ctx.close(); ctx2.close()


def test_bench_hook(browser):
    ctx, page, errs = _open(browser, "?t=1&q=2")
    b = page.evaluate("window.__diorama.bench(20, 2)")
    assert b["ms"] > 0 and len(b["rounds"]) == 2 and b["n"] == 20 and b["quality"] == 2
    page.wait_for_timeout(200)
    a = page.screenshot()
    ctx2, page2, _ = _open(browser, "?t=1&q=2")
    page2.wait_for_timeout(200)
    assert a == page2.screenshot()      # 측정 뒤 화면은 원래 시각 그대로
    assert not errs
    ctx.close(); ctx2.close()

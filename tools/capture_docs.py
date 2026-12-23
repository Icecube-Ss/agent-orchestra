"""Export the README and gallery with Chromium. No live account, local server or network."""
from datetime import date, timedelta
from pathlib import Path
from random import Random
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
UI = ROOT / "runtime/card-editor"
sys.path.insert(0, str(UI))
from orchestra_core import CHANNELS, HOST, SERVICES, TRIGGERS

AG, Z = "Antigravity", "ZCode"
PATHS = ["/projects/reader", "/projects/sandbox", "/projects/docs"]
FOLDERS = [dict(name=name, path=path) for name, path in zip(
    ["阅读器", "个人实验", "文档站"], PATHS)]
TODAY = date(2026, 12, 22)


def settings():
    def card(label, lead=HOST, execute=HOST, review=()):
        return dict(label=label, lead=lead, execute=execute, review=list(review), enabled=True)

    levels = ["low", "medium", "high"]
    primary, backup = "Claude Opus 5.5", "Gemini Carbon"
    subs = {
        AG: dict(models={primary: levels, backup: levels}, live=True,
                 pools={primary: "Claude/GPT", backup: "Gemini"},
                 route=dict(model=primary, level="medium", backup=backup, backupLevel="medium")),
        Z: dict(models={"GLM-5.4": levels}, active="GLM-5.4",
                route=dict(model="GLM-5.4", level="high")),
        "Codex CLI": dict(models={}, route={}), "Claude Code": dict(models={}, route={}),
    }
    profile = dict(host="Codex", vendor="DeepSeek", model="", url="", subscriptions=subs,
                   direct={"MiniMax Token Plan": {}}, arkPresets={}, zkeys={},
                   arkNames=dict(low="低", medium="中", high="高"))
    rows = [card(HOST), card("代码开发 · ZCode 独立复核", review=[Z]),
            card("方案评审 · Antigravity 独立复核", review=[AG]),
            card("三方协作 · 开发与复核", HOST, Z, [AG]),
            card("交叉检查 · 两方复核", review=[Z, AG])]
    services = [HOST, AG, "Ark DeepSeek", Z, *sorted(SERVICES - {HOST, AG, "Ark DeepSeek", Z})]
    state = {s: dict(ok=s in (AG, Z), note="已找到程序和配置" if s in (AG, Z) else "待配置")
             for s in services}
    return dict(services=services, state=state, enabled=[AG, Z], profile=profile, rev="demo",
                defaults=rows[:1], rows=rows, channels=CHANNELS,
                scope=dict(default=True, folders={PATHS[1]: False}, threads={}, triggers=TRIGGERS))


def usage():
    rng = Random(42)
    rows = []
    for day in range((TODAY - date(TODAY.year, 1, 1)).days + 1):
        d = date(TODAY.year, 1, 1) + timedelta(days=day)
        if day < 325 and rng.random() < (0.64 if d.weekday() >= 5 else 0.16):
            continue
        factor = rng.uniform(0.1, 1) * (0.35 if d.weekday() >= 5 else 1)
        for srv, model, maximum in [(Z, "GLM-5.4", 18000), (AG, "Gemini Carbon", 9200),
                                    ("DeepSeek API", "deepseek-chat", 6500)]:
            calls = rng.randint(2, 9)
            skipped = int(rng.random() < 0.16)
            rows.append(dict(day=str(d), service=srv, model=model, calls=calls,
                             reported=calls-skipped, failures=int(skipped and rng.random() < 0.4),
                             tokens=int(factor*rng.uniform(0.2, 1)*maximum)))
    return rows


def editor(browser, errors):
    page = browser.new_page(viewport={"width": 1080, "height": 950}, color_scheme="dark",
                            device_scale_factor=2, timezone_id="UTC")
    page.set_default_timeout(8000)
    page.on("pageerror", lambda error: errors.append(str(error)))

    page.clock.set_fixed_time(str(TODAY) + "T12:00:00Z")
    responses = {"/open": "sample", "/options": settings(), "/scope-list": FOLDERS,
                 "/usage": usage()}

    def serve(route):
        path = route.request.url.removeprefix("https://gallery.invalid")
        if path == "/":
            route.fulfill(path=UI / "index.html", content_type="text/html; charset=utf-8")
        elif path in responses:
            route.fulfill(json=responses[path])
        else:
            route.abort()

    page.route("**/*", serve)
    page.goto("https://gallery.invalid/#sample")
    page.wait_for_selector("#app")
    return page


def capture(browser, number, path):
    errors = []
    page = editor(browser, errors)
    if number == 13:
        page.locator("#picks button").filter(has_text=AG).first.click()
        page.locator("#list button").filter(has_text="Antigravity 独立复核").first.click()
        assert page.locator("#reviewPolicies select").input_value() == "smart"
        assert not page.locator("#simulate").is_checked()
    elif number in (4, 5):
        page.locator("#picks button").filter(has_text=Z if number == 4 else AG).first.click()
    elif number == 6:
        page.locator("#list button").nth(2).click()
        page.locator("#simulate").evaluate("e => e.click()")
    elif number in (7, 8):
        page.locator("#scopeTitle").evaluate("e => e.click()")
        page.wait_for_selector("#scopeList label")
    elif number == 9:
        page.click("#overview")
    elif number == 12:
        page.click("#addService")
        page.click("#customTab")
        page.wait_for_selector("#extName")
    elif number >= 10:
        page.locator("#usageTab").evaluate("e => e.click()")
        page.wait_for_selector("#uNumbers strong")
        if number == 11:
            page.select_option("#uRange", "30")
            page.wait_for_function("document.querySelectorAll('#uTrend i').length === 30")
    page.evaluate(Path(__file__).with_name("preview_frames.js").read_text(encoding="utf-8"))
    page.evaluate("n => frame(n)", number)
    page.evaluate("document.fonts.ready")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if number in (10, 11):
        assert page.locator("#uHeat i").count() >= 365
        assert page.locator("#uHeat").bounding_box()["height"] > 80
        assert page.locator("#uRing").is_visible()
    elif number == 6:
        assert "Gemini Carbon" in page.inner_text("#forecast")
    elif number == 8:
        assert page.locator("#scopeList label").count() == len(FOLDERS)
    elif number == 13:
        assert page.locator("#sheet .brand").inner_text().strip() == "AGENT ORCHESTRA"
        assert page.locator("#sheet .sample").is_visible()
        previews = page.locator("#sheet .reviewPreview")
        assert previews.count() == 2
        for index, field in enumerate(("#zmodel", "#backup")):
            preview = previews.nth(index)
            assert preview.locator("input").is_checked() == bool(index)
            assert page.locator(field).input_value() == preview.locator(".outcome").inner_text()
        assert "仅重试一次" in previews.last.inner_text()
        assert previews.first.bounding_box()["y"] == previews.last.bounding_box()["y"]
    assert not page.locator("input[type=password]").count() or page.evaluate(
        """[...document.querySelectorAll('input[type=password]')].every(el => !el.value)""")
    page.locator("#sheet").screenshot(path=path, animations="disabled")
    print(path.name, page.locator("#sheet").bounding_box()["height"])
    if number == 13:
        page.set_viewport_size({"width": 540, "height": 1200})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert previews.first.bounding_box()["y"] < previews.last.bounding_box()["y"]
        assert page.locator("#sheet .fragment").evaluate("e => e.scrollWidth <= e.clientWidth")
        page.locator("#sheet").screenshot(path=path.with_name("model-fallback-mobile.png"),
                                          animations="disabled")
    page.close()
    assert not errors, errors


if __name__ == "__main__":
    topics = ["cover", "presets", "roles", "channels", "fallback", "simulation", "timing", "scope"]
    posters = [DOCS / "posters" / f"{i:02d}-{topic}.png" for i, topic in enumerate(topics, 1)]
    files = [DOCS / "intro.png", *posters,
             DOCS / "orchestra-settings.png", DOCS / "orchestra-usage.png", DOCS / "analytics.png",
             DOCS / "external.png", DOCS / "model-fallback.png"]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=pw.chromium.executable_path)
        for index, target in enumerate(files):
            capture(browser, index, target)
        for name, version, width in [("lab.png", "0.4", 1140), ("preview.png", "0.2", 1220)]:
            demo = browser.new_page(viewport={"width": width, "height": 950},
                                    device_scale_factor=1.5, offline=True, color_scheme="light",
                                    reduced_motion="reduce")
            demo.goto(next(DOCS.glob(f"*-V{version}.html")).as_uri())
            demo.evaluate("document.fonts.ready")
            demo.screenshot(path=DOCS / name, full_page=True, animations="disabled")
            if version == "0.2":
                demo.locator("#usageTab").evaluate("e => e.click()")
                demo.wait_for_selector("#total")
                demo.screenshot(path=DOCS / "usage-tab.png", full_page=True, animations="disabled")
            demo.close()
        browser.close()

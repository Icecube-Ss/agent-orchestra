from pathlib import Path
from playwright.sync_api import sync_playwright

docs = Path(__file__).resolve().parents[1] / "docs"
url = (docs / "AgentOrchestra-20261222-Codex-V0.2.html").as_uri()
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    for width, height, theme in [(1220, 950, "dark"), (393, 852, "light")]:
        p = browser.new_page(viewport=dict(width=width, height=height), color_scheme=theme, offline=True)
        errors = []
        p.on("pageerror", lambda error: errors.append(str(error)))
        p.goto(url)
        def choose(name, index):
            p.select_option("#"+name, index=index)
        def tab(index):
            p.locator("nav button").nth(index).click()
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        tab(0)
        if width > 800:
            p.screenshot(path=docs / "preview.png", full_page=True)
        p.click("#usageTab")
        assert p.locator("#total").text_content() == "664,000"
        if width > 800:
            p.screenshot(path=docs / "usage-tab.png", full_page=True)
        p.click("#range button:last-child")
        assert p.locator("#view").count() == 0
        assert p.locator("#list .row").count() == 4
        monthly = p.locator("#total").text_content()
        assert monthly != "664,000"
        p.click("#detail")
        p.keyboard.press("Escape")
        p.click("#configTab")
        p.click("#usageTab")
        assert p.locator("#total").text_content() == monthly
        assert p.locator("#list .row").count() == 4
        p.click("#configTab")
        initial = p.inner_text("#result")
        choose("quota", 1)
        assert "Gemini" in p.inner_text("#steps")
        choose("strategy", 1)
        assert "流程停止" in p.inner_text("#steps")
        choose("quota", 2)
        assert "流程停止" in p.inner_text("#steps") and "独立复核" not in p.inner_text("#steps")
        tab(1)
        choose("channel", 1)
        assert "计费" in p.inner_text("#cost") and p.inner_text("#result") == initial
        tab(2)
        choose("base", 1)
        assert "不弹卡" in p.inner_text("#result")
        choose("chat", 1)
        assert p.inner_text("#result") == initial
        choose("event", 0)
        assert p.is_disabled("#chat") and "不弹卡" in p.inner_text("#result")
        choose("space", 1)
        assert p.inner_text("#result") == initial
        choose("event", 3)
        assert "沿用本轮模式" in p.inner_text("#result")
        choose("event", 2)
        assert "不弹卡" in p.inner_text("#result")
        choose("when", 0)
        assert p.inner_text("#result") == initial
        choose("event", 4)
        assert p.is_disabled("#when") and "不弹卡" in p.inner_text("#result")
        tab(0)
        choose("lead", 2)
        assert p.input_value("#review") == "不复核"
        choose("theme", 1)
        assert p.evaluate("getComputedStyle(document.documentElement).colorScheme") == "dark"
        p.locator("#reset").click()
        p.wait_for_load_state()
        p.wait_for_function("document.querySelector('#result').textContent === " + repr(initial))
        p.locator("#lead").focus()
        p.keyboard.press("Tab")
        assert p.evaluate("document.activeElement.id === 'run' && getComputedStyle(document.activeElement).outlineWidth === '3px'")
        assert not errors, errors
        print(width, theme, "OK")
        p.close()
    browser.close()

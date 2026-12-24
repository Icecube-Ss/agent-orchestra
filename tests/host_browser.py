"""Installed editor, scope, picker and confirmation. Only disposable profiles and loopback."""
from concurrent.futures import ThreadPoolExecutor
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from antigravity_fixture import Fixture, TITLE, TITLE_EN
from timed_browser import check_timed_cards


def fits(page):
    for width in (1440, 1024, 390):
        page.set_viewport_size(dict(width=width, height=855))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width


def card_layout(page):
    """The installed editor must retain the same controls when the preview moves."""
    def examples(route):
        res=route.fetch()
        data=res.json()
        agent=data["services"][0]
        a,b,c="Antigravity","Ark DeepSeek","ZCode"
        data["enabled"]=[a,b,c]
        data["rows"]=data["defaults"][:1]
        for index,(lead,execute,review) in enumerate([
            (agent,agent,[a]),(a,a,[agent]),(a,a,[]),(agent,b,[a]),
            (c,agent,[a]),(agent,agent,[c]),(a,b,[agent]),(agent,agent,[c,a])]):
            data["rows"].append(dict(label="Review example "+str(index),lead=lead,execute=execute,
                                       review=review,enabled=True))
        for key in data["enabled"]:
            data["state"][key]=dict(ok=True,note="Configured")
        route.fulfill(response=res,json=data)
    page.route("**/options",examples)
    page.reload()
    page.wait_for_selector("#list > :nth-child(9) button")
    page.click("#list > :nth-child(2) button")
    page.fill("#name","Temporary unsaved title")
    page.check("#simulate")
    for lang in ("en","zh-CN"):
        page.click("#language")
        page.wait_for_function("l=>document.documentElement.lang===l&&!document.getElementById('language').disabled",arg=lang)
        assert page.is_checked("#simulate") and page.input_value("#name")=="Temporary unsaved title"
        assert page.is_enabled("#save")
    for theme in ("dark","light","system"):
        page.select_option("#appearance",theme)
        for width in (1440,1024,851,800,390):
            page.set_viewport_size(dict(width=width,height=900))
            expected="cardChoices" if width>850 else "fields"
            page.wait_for_function("id => document.getElementById('forecast').parentElement.id === id",arg=expected)
            assert page.is_checked("#simulate") and page.input_value("#name")=="Temporary unsaved title"
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if width>850:
                left=page.locator("#cardChoices").bounding_box()
                right=page.locator("#cardEditor").bounding_box()
                assert abs(left["height"]-right["height"])<=1
                assert abs(left["width"]-right["width"])<=1
                preview=page.locator("#forecast").bounding_box()
                assert 0<=left["y"]+left["height"]-preview["y"]-preview["height"]<=32
    page.click("#usageTab")
    page.wait_for_selector("#usagePage")
    page.click("#usageTab")
    assert page.is_checked("#simulate") and page.input_value("#name")=="Temporary unsaved title"
    page.click("#undo")
    page.unroute("**/options",examples)
    page.reload()
    page.wait_for_selector("#app")


def test(f, browser, children):
    sys.path[:0] = [str(f.root), str(f.editor)]
    import launch
    import antigravity_host as agy
    import host_adapter
    import client_hosts
    import picker
    import bridge

    def forbidden(*args):
        raise AssertionError("Unexpected browser")
    urls = queue.Queue()
    def ready(url):
        urls.put(url)
        return True
    real = subprocess.Popen
    def capture(*args, **kw):
        p = real(*args, **kw)
        children.append(p)
        return p
    def settings(context, agent="Antigravity"):
        with patch.object(subprocess, "Popen", capture):
            return ready(launch.start(context, agent))

    errors = []
    page = browser.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(6000)
    def navigate():
        page.goto(urls.get(timeout=15), wait_until="domcontentloaded")
        page.wait_for_function("!location.hash")
    def synced():
        page.locator("#msg").filter(has_text="已同步").wait_for()
    def save():
        page.click("#save")
        page.locator("#msg").filter(has_text="已保存，下次弹卡生效").wait_for()
        page.reload()
        synced()
        if not page.locator("#scopePanel").evaluate("(e) => e.open"):
            page.click("#scopeTitle")

    answer = agy.handle(f.event(text="## 打开协作卡片设置"), "chat", settings, forbidden)
    assert answer["terminationBehavior"] == "terminate" and "已在本机" in str(answer)
    navigate()
    synced()
    assert page.text_content("#agentName") == "Antigravity"
    assert page.text_content("#app + p.notice").startswith("仅第一项固定保留，60 秒未选择时使用。")
    if not page.locator("#scopePanel").evaluate("(e) => e.open"):
        page.click("#scopeTitle")
    page.locator("#scopeList label").wait_for()
    assert page.locator("#scopeList label").count() == 1
    assert f.work.name.casefold() in page.inner_text("#scopeList").casefold()
    page.select_option("#scopeKind", "threads")
    assert page.locator("#scopeList label").count() == 1
    assert f.thread[-8:] in page.inner_text("#scopeList")
    assert page.is_disabled("#trigger-queue") and page.is_disabled("#trigger-steer")
    page.uncheck("#trigger-first")
    save()
    assert not page.is_checked("#trigger-first")
    page.check("#trigger-first")
    save()
    assert page.is_checked("#trigger-first")
    fits(page)
    page.click("#usageTab")
    page.locator("#uMessage").filter(has_text="暂无记录").wait_for()
    assert page.locator("#uHeat i").count() >= 365
    fits(page)
    page.click("#usageTab")
    page.set_viewport_size(dict(width=1024, height=800))
    page.click("#language")
    page.locator("#language:enabled").filter(has_text="简体中文").wait_for()
    assert agy.turns.title() == TITLE_EN
    assert page.text_content("#agentName") == "Antigravity"
    fits(page)
    page.click("#language")
    synced()
    card_layout(page)
    for client in sorted(client_hosts.PORTABLE):
        event = dict(prompt="Open collaboration card settings", hook_event_name="UserPromptSubmit",
                     cwd=str(f.work), session_id="local-session")
        result = host_adapter.present(client, event, "chat", settings, forbidden)
        assert result.get("opened"), client
        navigate()
        synced()
        assert page.text_content("#agentName") == client_hosts.LABELS[client]
        assert page.locator("#usageTab").is_visible()
        if not page.locator("#scopePanel").evaluate("(e) => e.open"):
            page.click("#scopeTitle")
        page.select_option("#scopeKind", "threads")
        page.locator("#scopeList label").wait_for()
        assert page.locator("#scopeList label").count() == 1
        assert client_hosts.LABELS[client] in page.inner_text("#scopeList")
        children[-1].terminate()
        children[-1].wait(timeout=5)

    pool = ThreadPoolExecutor(max_workers=1)
    try:
        def pick(index):
            navigate()
            page.wait_for_selector("#cards button")
            assert page.locator("#cards button").count() == 2
            assert page.inner_text("#title") == TITLE
            assert page.locator("#cards button strong").first.text_content() == "Antigravity"
            fits(page)
            page.locator("#cards button").nth(index).press("Enter")
            page.locator("#note").filter(has_text="已选择").wait_for()
        for index in (1, 0):
            job = pool.submit(agy.handle, f.event(pos=3-index), "web", forbidden, ready)
            pick(index)
            text = job.result(timeout=10)["injectSteps"][0]["systemMessage"]["systemMessage"]
            if index:
                assert "第 2 项" in text
                turn = re.search(r'"turn":"([0-9a-f]{32})"', text)[1]
                assert len(bridge.menu(agent="Antigravity", turn=turn, card=2)["cards"]) == 2
                try:
                    bridge.menu(agent="Antigravity", turn=turn, card=1)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Changed selection accepted")
            else:
                assert "不外发" in text
        for index in (0, 1):
            job = pool.submit(picker.confirm, "Sample · test only", ready)
            navigate()
            page.wait_for_selector("#cards button")
            assert page.inner_text("h1") == "确认发送给外部服务"
            assert page.inner_text("#title") == "Sample · test only"
            assert page.locator("#cards button").first.text_content() == "取消"
            page.locator("#cards button").nth(index).click()
            assert job.result(timeout=10) is bool(index)
    finally:
        pool.shutdown(wait=False)
    assert not errors, errors
    assert not (f.editor/"usage.sqlite3").exists()
    print("PASS local host browser, scopes, save/reload, language, usage, keyboard selection and confirmation")


with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    f = Fixture(tmp)
    exe = shutil.which("google-chrome") or pw.chromium.executable_path
    browser = pw.chromium.launch(executable_path=exe, headless=True)
    children = []
    try:
        check_timed_cards(browser)
        with patch.dict(os.environ, f.env, clear=True):
            test(f, browser, children)
    finally:
        browser.close()
        for child in children:
            if child.poll() is None:
                child.terminate()
            child.wait(timeout=10)
            child.stdout.close()

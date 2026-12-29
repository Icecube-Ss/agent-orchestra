"""Test the installed settings page offline. Use only a temporary home and a memory vault."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright
from antigravity_fixture import install, isolated_env

SERVER = """
import sys, types
vault = sys.modules["vault"] = types.ModuleType("vault")
import editor, model_settings, direct, clients, subscriptions, providers
store = {}
def write(item, flags):
    store[item["TargetName"]] = {"CredentialBlob": item["CredentialBlob"].encode("utf-16le")}
def read(target, kind):
    if target not in store:
        raise FileNotFoundError
    return store[target]
vault.CredRead, vault.CredWrite = read, write
clients.agy = lambda: "agy"
providers.probe = lambda *args: False
subscriptions.agy = lambda refresh=False: dict(live=True, models={
    "Claude Opus 5.5": {"medium": "claude-opus-5-5-medium"},
    "Gemini Carbon": {"medium": "gemini-4-carbon-medium"}})
host, ark, plan, ali = editor.C, model_settings.ARK, direct.ALI_PLAN, direct.BAILIAN
def row(service):
    return dict(label=host+"主导，"+service+"执行", lead=host, execute=service, review=[], enabled=True)
rows = editor.defaults()+[row(ali), row(ark), row("Antigravity"), row(host)]
rows[1].update(policies={"execute|"+plan:"alt"})
rows[-1].update(label="仅"+ark, lead=ark, execute=ark)
editor.write(editor.CONFIG, rows, [plan, ark, "Antigravity"])
direct.change(dict(action="directSave", service=plan, url=direct.URLS[plan], model="qwen4-max",
                   effort="high", backup="glm-5.4", backupEffort="low", key="sk-sp-"+"example-only"))
model_settings.change(dict(action="ark", model="deepseek-v4-1-flash-261017", vendor="DeepSeek",
                           url=model_settings.URL, key="example-only", arkLevels=["none", "high"],
                           arkEffort="high", backup="deepseek-v4-1-flash-261214", backupEffort="low"))
editor.serve()
"""


def exercise(page, folder):
    def switch(name):
        page.locator("#picks button").filter(has_text=name).first.click()

    def capture(name, start, end):
        # Optional sanitized snapshots of the isolated profile for the documentation.
        if os.getenv("AO_FIT_PREVIEW"):
            page.evaluate("window.scrollTo(0,0)")
            a, b = page.locator(start).bounding_box(), page.locator(end).bounding_box()
            top = max(0, a["y"] - 12)
            page.screenshot(path=Path(os.environ["AO_FIT_PREVIEW"])/(name+".png"),
                            full_page=True, clip=dict(x=max(0,a["x"]-12), y=top,
                            width=a["width"]+24, height=b["y"]+b["height"]-top+8))

    stored = (folder/"options.json").read_bytes()
    switch("Alibaba Cloud Model Studio")
    page.click("#list > :nth-child(2) button")
    assert "AliBailian GLM" in page.input_value("#name")
    assert not page.is_checked("#taskFit") and page.is_hidden("#fitTrial")
    assert page.locator(".fitGraph svg").count() == 2
    assert page.locator(".fitRadar strong").count() == 12
    page.check("#taskFit")
    assert page.is_disabled("#saveOptions") and page.is_enabled("#save")
    page.focus("#taskFit")
    page.keyboard.press("Space")
    assert page.is_hidden("#fitTrial") and "AliBailian GLM" in page.input_value("#name")
    page.keyboard.press("Space")
    assert page.locator("#fitHead label").bounding_box()["height"] >= 44
    assert "AliBailian执行" in page.input_value("#name")
    assert "智能调用" in page.inner_text("#executePolicy")
    assert page.input_value("#policy-execute-1") == "task_fit"
    assert page.is_disabled("#policy-execute-1")
    assert "qwen4-max" in page.inner_text("#fitResult")
    page.select_option("#fitType", "code")
    assert "glm-5.4" in page.inner_text("#fitResult")
    page.select_option("#appearance", "dark")
    page.click("#fitHelp")
    capture("task-fit", "#fitHead", "#fitTrial")
    page.click("#preview")
    assert "AliBailian执行" in page.inner_text("#previewList")
    page.keyboard.press("Escape")
    page.select_option("#fitReserve", "deepseek-v4-pro")
    page.select_option("#fitReserveEffort", "high")
    assert "glm-5.4" in page.inner_text("#fitResult")
    assert "未收录" in page.inner_text("#fitReserveRow")
    page.click("#fitSwap")
    assert page.input_value("#directBackup") == "deepseek-v4-pro"
    assert page.input_value("#directBackupEffort") == "high"
    assert page.input_value("#fitReserveEffort") == "low"
    assert "缺少同版评分" in page.inner_text("#fitResult")
    assert page.locator("#fitBars strong").count() == 0
    page.click("#fitSwap")
    switch("Claude")
    assert page.is_hidden("#fitHead") and not page.locator(".fitGraph").count()
    switch("Ark")
    assert not page.is_checked("#taskFit")
    page.check("#taskFit")
    assert "Ark执行" in page.inner_text("#list")
    assert "仅Ark DeepSeek" in page.inner_text("#list")
    page.click("#undoModel")
    assert "Ark DeepSeek执行" in page.inner_text("#list")
    switch("Antigravity")
    assert page.is_hidden("#fitReserveRow")
    page.check("#taskFit")
    assert page.locator(".fitGraph svg").count() == 2
    page.click("#agSwap")
    assert page.is_checked("#taskFit") and page.input_value("#zmodel") == "Gemini Carbon"
    switch("Alibaba Cloud Model Studio")
    assert page.is_checked("#taskFit")
    assert page.input_value("#fitReserve") == "deepseek-v4-pro"
    page.click("#save")
    page.wait_for_selector("#draftModel", state="hidden")
    assert page.is_disabled("#save")
    assert (folder/"options.json").read_bytes() == stored
    page.reload()
    page.wait_for_selector("#app")
    switch("Antigravity")
    assert page.is_checked("#taskFit") and page.input_value("#zmodel") == "Gemini Carbon"
    switch("Alibaba Cloud Model Studio")
    assert page.is_checked("#taskFit") and page.input_value("#fitReserve") == "deepseek-v4-pro"
    assert "AliBailian执行" in page.inner_text("#list")
    page.select_option("#fitReserve", "@custom")
    page.fill("#reserveCustom", " DEEPSEEK-V4-PRO ")
    assert "与已保存 ID 相同" in page.inner_text("#reserveMatch")
    assert page.input_value("#fitReserve") == "DEEPSEEK-V4-PRO"
    assert page.locator("#fitReserve option").evaluate_all(
        "options => options.filter(o=>o.value.toLowerCase()==='deepseek-v4-pro').length") == 1
    page.fill("#reserveCustom", " QWEN4-MAX ")
    assert "与主模型重复" in page.inner_text("#reserveMatch")
    assert page.get_attribute("#reserveCustom", "aria-invalid") == "true"
    page.fill("#reserveCustom", "glm-5.4")
    assert "与备选模型重复" in page.inner_text("#reserveMatch")
    assert page.is_disabled("#fitSwap")
    page.fill("#reserveCustom", "qwen3.8-max")
    assert "已在候选列表" in page.inner_text("#reserveMatch")
    assert page.get_attribute("#reserveCustom", "aria-invalid") == "false"
    page.fill("#reserveCustom", "")
    assert not page.inner_text("#reserveMatch")
    # A known score is not evidence that the ID is in the provider's list.
    page.locator("#reserveCustom").press_sequentially("glm-5.3-flash")
    assert page.evaluate("document.activeElement.id") == "reserveCustom"
    assert "已匹配评分" in page.inner_text("#reserveMatch")
    assert page.input_value("#fitReserve") == "glm-5.3-flash"
    assert page.locator("#fitReserveRow .fitRadar strong").count() == 6
    assert not page.locator('#directPrimarySelect option[value="glm-5.3-flash"]').count()
    page.select_option("#fitReserveEffort", "high")
    page.click("#save")
    page.wait_for_selector("#draftModel", state="hidden")
    page.reload()
    page.wait_for_selector("#app")
    switch("Alibaba Cloud Model Studio")
    assert page.input_value("#fitReserve") == "glm-5.3-flash"
    assert page.inner_text("#fitReserve option:checked") == "glm-5.3-flash"
    assert page.input_value("#fitReserveEffort") == "high"
    assert page.is_hidden("#reserveCustom")
    page.select_option("#fitReserve", "@custom")
    page.fill("#reserveCustom", "custom-example")
    assert "未收录" in page.inner_text("#fitReserveRow")
    page.select_option("#fitReserve", "")
    page.uncheck("#taskFit")
    assert "AliBailian GLM" in page.inner_text("#list")
    page.click("#directSave")
    page.wait_for_selector("#draftModel", state="hidden")
    assert not page.is_checked("#taskFit") and not page.input_value("#fitReserve")
    page.check("#taskFit")
    for lang in ("zh", "en"):
        if lang == "en":
            page.click("#language")
            assert page.inner_text("#fitLabel") == "Task-based selection"
        page.select_option("#appearance", "light" if lang == "zh" else "dark")
        for width in (1480, 1024, 843, 390, 320):
            page.set_viewport_size({"width":width, "height":900})
            if width == 390:
                capture("task-fit-" + lang + "-mobile", "#fitHead", "#fitTrial")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (lang,width)
            assert page.locator(".fitRadar").evaluate_all(
                "els=>els.length===2&&els.every(el=>el.scrollWidth<=el.clientWidth+1)"), (lang,width)
    assert (folder/"options.json").read_bytes() == stored


def main():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        folder = install(Path(tmp)/".codex", standalone=True).parent/"card-editor"
        env = dict(isolated_env(Path(tmp)), CARD_AGENT_HOST="Codex")
        server = subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", SERVER, "--serve"],
                                  cwd=folder, env=env, stdout=subprocess.PIPE)
        try:
            url = server.stdout.readline().decode().strip()
            assert url.startswith("http://127.0.0.1:")
            exe = shutil.which("google-chrome") or pw.chromium.executable_path
            browser = pw.chromium.launch(executable_path=exe, headless=True)
            page = browser.new_page(viewport=dict(width=1480,height=1350))
            page.set_default_timeout(6000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_selector("#app")
            exercise(page, folder)
            assert not errors, errors
            browser.close()
            print("PASS task-fit editor, saved profiles, role names, local previews, missing scores, sizes and languages")
        finally:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    main()

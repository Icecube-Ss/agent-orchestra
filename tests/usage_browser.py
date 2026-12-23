"""Optional local headless regression test. Only temporary data and loopback requests."""
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from install import install

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    root=install(Path(tmp)/".codex",standalone=True).parent
    folder=root/"card-editor"
    sys.path.insert(0,str(folder))
    import usage
    env=dict(os.environ,HOME=tmp,LOCALAPPDATA=tmp,USERPROFILE=tmp,CODEX_HOME=str(root.parent),PATH=str(Path(sys.executable).parent))
    server=subprocess.Popen([sys.executable,"-X","utf8",str(folder/"editor.py"),"--serve"],env=env,stdout=subprocess.PIPE)
    try:
        url=server.stdout.readline().decode().strip()
        assert url.startswith('http://127.0.0.1:')
        exe=shutil.which("google-chrome") or pw.chromium.executable_path
        browser=pw.chromium.launch(executable_path=exe,headless=True)
        page=browser.new_page(timezone_id="Asia/Shanghai")
        page.set_default_timeout(15000)
        errors=[]
        polls=[]
        # Browser local date matches the recorder, but UTC is still yesterday.
        today=date.today()
        page.clock.install(time=datetime.combine(today,time(0,30),timezone(timedelta(hours=8))))
        page.on("request",lambda r: polls.append(r.headers['x-usage-poll'])
                if r.url.endswith('/usage') and 'x-usage-poll' in r.headers else None)
        page.on("pageerror",lambda e:errors.append(e))
        page.goto(url,wait_until="domcontentloaded")
        page.wait_for_selector("#app")
        assert page.inner_text('#usageTab')=='用量概览'
        page.click('#usageTab')
        page.locator('#uMessage').filter(has_text='暂无记录').wait_for()
        assert '暂无记录' in page.inner_text('#uMessage')
        assert page.inner_text('#uDay')==f"{today} · 无调用"
        assert page.locator("#uHeat i").count()>=365
        assert page.locator("#uNumbers strong").all_text_contents()==["—","0 / 0","0","0"]
        assert page.get_attribute("#usageTab","aria-expanded")=="true"
        assert page.is_checked("#uAuto")
        assert page.inner_text("#uChecked").startswith("上次检查")
        # Simulate an independent adapter finishing while an empty tab stays open.
        usage.record("Antigravity","example",dict(usageMetadata=dict(totalTokenCount=31)),True)
        page.clock.fast_forward(11000)
        page.locator("#uNumbers strong").filter(has_text="1 / 1").wait_for()
        assert page.inner_text("#uMessage")==""
        assert page.locator("#uNumbers strong").all_text_contents()==["31","1 / 1","0","0"]
        assert "Antigravity / example" in page.text_content("#uDates")
        assert polls==["1"]
        assert page.inner_text("#uDay")==f"{today} · 31 Token"
        other=today.replace(month=9,day=14 if today.day==13 else 13)
        page.hover(f'#uHeat i[title^="{other}"]')
        assert page.inner_text('#uDay')==f"{other} · 无调用"
        page.hover('#uLegend')
        assert page.inner_text('#uDay')==f"{today} · 31 Token"
        page.uncheck("#uAuto")
        usage.summary(clear=True)
        page.clock.fast_forward(22000)
        assert len(polls)==1
        assert page.locator("#uNumbers strong").all_text_contents()[0]=="31"
        page.click("#uRefresh")
        page.locator('#uMessage').filter(has_text='暂无记录').wait_for()
        assert page.locator("#uNumbers strong").all_text_contents()[0]=="—"
        usage.record("Sample","unreported",{},True)
        page.click("#uRefresh")
        page.locator("#uDay").filter(has_text=f"{today} · 未返回").wait_for()
        usage.record("Sample","reported-zero",dict(usage=dict(total_tokens=0)),True)
        page.click("#uRefresh")
        page.locator("#uDay").filter(has_text=f"{today} · 0 Token").wait_for()
        usage.summary(clear=True)
        for n in range(4):usage.record("ZCode",f"model-{n}",dict(usage=dict(total_tokens=12+n)),True)
        usage.record("ZCode","model-4",{},False)
        page.click("#uRefresh")
        page.locator("#uNumbers strong").filter(has_text="4 / 5").wait_for()
        assert page.locator("#uNumbers strong").all_text_contents()==["54","4 / 5","1","1"]
        assert page.locator("#uHeat i").count()>=365
        assert page.locator("#uModels>div").count()==4
        assert page.locator("#uTrend i").count()==7
        page.select_option("#uRange","30")
        assert page.locator("#uTrend i").count()==30
        for width in (1440,1024,390):
            page.set_viewport_size({"width":width,"height":860})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),width
        page.check("#uAuto")
        page.wait_for_selector('#uRefresh:enabled')
        page.click("#uTableTitle")
        # A temporary failure preserves the last good data and retries quietly.
        page.route("**/usage",lambda route: route.fulfill(status=503,body='busy'),times=1)
        page.clock.fast_forward(11000)
        page.locator("#uMessage").filter(has_text="上次读取").wait_for()
        assert page.locator("#uNumbers strong").all_text_contents()==["54","4 / 5","1","1"]
        usage.record("Antigravity","example",dict(usageMetadata=dict(totalTokenCount=31)),True)
        page.clock.fast_forward(11000)
        page.locator("#uNumbers strong").filter(has_text="5 / 6").wait_for()
        assert page.locator("#uNumbers strong").all_text_contents()==["85","5 / 6","1","1"]
        assert page.inner_text('#uDay')==f"{today} · 85 Token"
        assert page.inner_text("#uMessage")==""
        assert page.locator("#uDates").is_visible()
        assert page.input_value("#uRange")=="30"
        assert len(polls)>=3
        page.click("#usageTab")
        n=len(polls)
        page.clock.fast_forward(22000)
        assert len(polls)==n
        page.wait_for_selector("#app")
        (folder/"language.txt").write_text("en")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#app")
        assert page.inner_text("#usageTab")=="Usage"
        page.click("#usageTab")
        page.wait_for_selector("#uNumbers strong")
        assert page.inner_text("#usageTitle").startswith("All services")
        assert "Refresh every 10 seconds" in page.inner_text("#uAutoLabel")
        assert page.inner_text("#uDay")==f"{today} · 85 Token"
        page.clock.fast_forward(86400000)
        tomorrow=today+timedelta(days=1)
        page.locator("#uDay").filter(has_text=f"{tomorrow} · No calls").wait_for()
        assert page.input_value("#uYear")==str(tomorrow.year)
        assert not errors,errors
        print("PASS headless usage, local day, hover reset, rollover, empty state, live updates, pause, manual refresh, recovery, coverage, 7/30 days, widths, English")
        browser.close()
    finally:
        server.terminate()
        server.wait()

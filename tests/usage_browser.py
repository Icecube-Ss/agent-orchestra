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

def editor_controls(page):
    """Mock all connection submissions. A language flip must never submit a draft."""
    base="https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
    metered="https://dashscope.aliyuncs.com/compatible-mode/v1"
    calls=[]
    state=page.evaluate("() => structuredClone(state)")
    profile=page.evaluate("() => structuredClone(profile)")
    def submit(route):
        data=route.request.post_data_json
        calls.append((data["action"],data.get("service"),data["url"]))
        if len(calls) in (1,4):
            route.fulfill(status=400,json="请求失败，HTTP 401，请检查密钥、模型和参数")
            return
        if data["action"]=="directSave":
            service=data["service"]
            state[service]={"ok":True,"note":"Configured"}
            profile["direct"][service].update(url=base+"/chat/completions",configured=True,model=data["model"])
        route.fulfill(json=profile)
    page.route("**/models",submit)
    page.route("**/check",lambda r:r.fulfill(json=state))
    def check_selects():
        # All single-select controls use the same padded arrow, including dynamically added controls.
        positions=page.locator("select:visible").evaluate_all("""nodes=>nodes.map(el=>{
          const style=getComputedStyle(el)
          return [style.appearance,style.paddingRight,style.backgroundPosition,el.offsetHeight]
        })""")
        assert positions and all(p[0]=="none" and p[1]=="40px" and p[3]>=44 for p in positions),positions
        assert len({p[2] for p in positions})==1 and "14px" in positions[0][2],positions
    def flip(title):
        with page.expect_response("**/language"):
            page.click("#language")
        page.wait_for_function("t=>document.title===t&&!document.getElementById('language').disabled",arg=title)
    def confirm(selector,accept=True):
        page.once("dialog",lambda d:d.accept() if accept else d.dismiss())
        page.click(selector)
    def result(state,icon,reason):
        target=page.locator(f"#connectionResult[data-state='{state}']")
        target.wait_for()
        assert icon in target.text_content() and reason in target.text_content()
    page.locator("#picks button").filter(has_text="Alibaba Cloud Model Studio").click()
    assert page.input_value("#directUrl")==base and not page.is_visible("#channels")
    page.click("#aliAddress")
    assert page.input_value("#directUrl")==metered
    page.fill("#directUrl",base)
    page.select_option("#directPrimarySelect","qwen4-max")
    page.select_option("#directEffort","high")
    page.select_option("#directBackupSelect","deepseek-v4-pro")
    page.select_option("#directBackupEffort","high")
    page.fill("#directKey","test-only-placeholder")
    confirm("#directTest",False)
    assert not page.is_visible("#connectionResult") and not calls
    page.click("#scopeTitle")
    page.uncheck("#trigger-first")
    flip("Collaboration card settings")
    assert page.input_value("#directKey")=="test-only-placeholder"
    assert page.input_value("#directBackupSelect")=="deepseek-v4-pro"
    assert page.input_value("#directEffort")==page.input_value("#directBackupEffort")=="high"
    assert not page.is_checked("#trigger-first") and page.is_enabled("#save")
    assert page.inner_text("#directLabel")=="Default model" and not calls
    check_selects()
    confirm("#directTest")
    result("error","❌","HTTP 401")
    assert calls==[("directTest","AliBailian Token Plan",base)]
    assert "test-only-placeholder" not in page.inner_text("#connectionResult")
    flip("协作卡片设置")
    result("error","❌","连接失败")
    assert page.input_value("#directKey")=="test-only-placeholder"
    assert page.inner_text("#directLabel")=="默认模型"
    page.select_option("#directEffort","low")
    assert not page.is_visible("#connectionResult")
    confirm("#directTest")
    result("ok","✅","连接成功")
    assert page.is_disabled("#on")
    page.click("#directSave")
    page.wait_for_selector("#on:enabled")
    assert not page.is_visible("#connectionResult") and page.input_value("#directKey")==""
    assert page.input_value("#directUrl")==base
    page.click("#on")
    assert page.evaluate("() => channel(bailian)===aliPlan && !enabled.includes(bailian)")
    page.click("#aliAddress")
    assert page.input_value("#directUrl")==metered
    assert page.evaluate("() => channel(bailian)===aliPlan")
    page.locator("#picks button").filter(has_text="Ark").click()
    page.fill("#apikey","temporary-example")
    confirm("#testkey")
    result("error","❌","401")
    page.fill("#apikey","changed-example")
    assert not page.is_visible("#connectionResult")
    confirm("#testkey")
    result("ok","✅","连接成功")
    flip("Collaboration card settings")
    result("ok","✅","Connection successful")
    page.locator("#picks button").filter(has_text="DeepSeek API").click()
    assert not page.is_visible("#connectionResult")
    page.click("#usageTab")
    page.wait_for_selector("#uData")
    page.select_option("#uRange","30")
    page.click("#uTableTitle")
    flip("用量概览")
    assert page.input_value("#uRange")=="30" and page.is_visible("#uDates")
    assert page.inner_text("#usageTitle").startswith("全部服务")
    check_selects()
    page.click("#usageTab")
    assert not page.is_checked("#trigger-first")
    page.click("#undo")
    page.unroute("**/models")
    page.unroute("**/check")
    assert len(calls)==5
    page.reload(wait_until="domcontentloaded")
    page.wait_for_selector("#app")
    assert page.title()=="协作卡片设置"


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
        editor_controls(page)
        assert page.inner_text('#usageTab')=='用量概览'
        assert page.inner_text('h1')==page.title()=='协作卡片设置'
        assert not page.is_visible('#usageScope') and page.is_visible('#settingsNote')
        page.click('#usageTab')
        assert page.inner_text('h1')==page.title()=='用量概览'
        assert page.inner_text('#usageScope')=='只展示外部服务调用量'
        assert page.is_visible('#usageScope') and not page.is_visible('#settingsNote')
        assert not page.is_visible('#save') and not page.is_visible('#msg')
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
        assert page.inner_text('h1')==page.title()=='协作卡片设置'
        assert not page.is_visible('#usageScope') and page.is_visible('#settingsNote')
        assert page.is_visible('#save') and page.is_visible('#msg')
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
        assert page.inner_text('h1')==page.title()=='Usage overview'
        assert page.inner_text('#usageScope')=='External service usage only'
        usage.summary(clear=True)
        page.clock.fast_forward(11000)
        page.locator('#uMessage').filter(has_text='No calls recorded').wait_for()
        with usage.Attempt('ZCode API Key','one',900) as z, usage.Attempt('Ark DeepSeek','two',600) as ark:
            page.clock.fast_forward(11000)
            page.locator('#uProgress').filter(has_text='In progress').wait_for()
            assert 'ZCode' in page.inner_text('#uProgress') and 'Ark' in page.inner_text('#uProgress')
            assert 'DeepSeek' not in page.inner_text('#uProgress')
            assert page.locator('#uNumbers strong').all_text_contents()==['—','0 / 0','0','0']
            z.payload=dict(usage=dict(totalTokens=12,cacheReadTokens=5))
            ark.payload=dict(usage=dict(total_tokens=20))
        for key,m in [('ZCode','one'),('Ark Plan','two'),('Claude Code','three'),('Claude API','three'),
                      ('Codex CLI','four'),('OpenAI API','four'),('MiniMax API','five'),('MiniMax Token Plan','five'),
                      ('AliBailian Token Plan','six'),('Alibaba Cloud Model Studio','six'),('DeepSeek API','seven'),
                      ('Antigravity','eight'),('external:kimi','nine')]:
            usage.record(key,m,dict(usage=dict(total_tokens=2)),True)
        page.clock.fast_forward(11000)
        page.locator('#uNumbers strong').filter(has_text='15 / 15').wait_for()
        assert page.locator('#uNumbers strong').all_text_contents()==['58','15 / 15','0','0']
        assert not page.is_visible('#uProgress')
        page.click('#uTableTitle')
        details=page.locator('#uDates tr').all_text_contents()[1:]
        assert len(details)==9,details
        for label in ('ZCode / one','Ark / two','Claude / three','OpenAI / four','MiniMax / five',
                      'AliBailian / six','DeepSeek / seven','Antigravity / eight','Kimi / nine'):
            assert sum(label in s for s in details)==1,label
        for width in (375,851,1024,1440):
            page.set_viewport_size({'width':width,'height':850})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert page.is_visible('#usageScope')
        assert not errors,errors
        print("PASS editor signals, Token Plan, draft language changes, headless usage, local day, hover reset, rollover, empty state, live updates, provider names, pending requests, paired titles, pause, manual refresh, recovery, coverage, 7/30 days, widths, English")
        browser.close()
    finally:
        server.terminate()
        server.wait()

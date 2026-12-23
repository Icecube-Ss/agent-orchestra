"""Optional local headless regression test. Only temporary data and loopback requests."""
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from install import install
from antigravity_fixture import isolated_env, TITLE

def option_controls(page,folder):
    """Exercise draft display, read-only preview and both save scopes on a real temporary file."""
    path=folder/"options.json"
    initial=path.read_bytes()
    host,ali,plan,ark="当前会话区模型","Alibaba Cloud Model Studio","AliBailian Token Plan","Ark DeepSeek"
    def row(text,execute=host,review=(),enabled=True):
        return dict(label=text,lead=host,execute=execute,review=list(review),enabled=enabled)
    options=[row(host),row("由"+ali+"执行，"+ark+"复核",ali,[ark]),row("Disabled",enabled=False),
             row("Unavailable","ZCode")]
    path.write_text(json.dumps(dict(rows=options,enabled=[plan,ark]),ensure_ascii=False),encoding="utf8")
    posts=[]
    def fixture(route):
        if route.request.method=="POST":
            posts.append(route.request.post_data_json)
        res=route.fetch()
        if not res.ok:
            route.fulfill(response=res)
            return
        data=res.json()
        profile=data["profile"]
        profile.update(model="deepseek-v4-1-flash-261214",vendor="Other",
                       arkBackup="doubao-seed-2.1-lite",bailianVendor="Other")
        profile["direct"][plan].update(model="qwen4-max",backup="deepseek-v4.1-flash",configured=True)
        for service in (plan,ark):
            data["state"][service].update(ok=True)
        data["state"]["ZCode"]["ok"]=False
        route.fulfill(response=res,json=data)
    page.route("**/options",fixture)
    page.reload()
    page.wait_for_selector("#list button:nth-child(2)")
    assert page.inner_text("#save")=="一键整体保存" and page.inner_text("#saveOptions")=="保存选项"
    assert page.is_disabled("#saveOptions") and page.is_disabled("#save")
    page.click("#list button:nth-child(2)")
    assert page.input_value("#name")=="由AliBailian Qwen4执行，Ark DeepSeek复核"
    page.select_option("#policy-execute-1","alt")
    page.select_option("#policy-review-2","alt")
    expected="由AliBailian DeepSeek执行，Ark Doubao复核"
    assert page.input_value("#name")==expected
    assert expected in page.inner_text("#list") and "deepseek-v4.1-flash" in page.inner_text("#executePolicy")
    assert page.inner_text("#execute option:checked")=="AliBailian DeepSeek"
    assert "Ark Doubao" in page.inner_text("#review") and "AliBailian DeepSeek" in page.inner_text("#review")
    forecast=page.locator("#forecastRows > div").evaluate_all("rows=>rows.map(row=>row.firstChild.textContent)")
    assert forecast[1:]==["实际执行 · AliBailian","独立复核 · Ark"]
    assert "doubao-seed-2.1-lite" in page.inner_text("#forecastRows") and "deepseek-v4.1-flash" in page.inner_text("#forecastRows")
    assert "AliBailian DeepSeek" in page.inner_text("#summary")
    assert "AliBailian DeepSeek" in page.inner_text("#cardRoute")
    page.click("#preview")
    assert page.inner_text("#previewCount")=="共 2 项"
    assert page.locator("#previewList label").count()==2
    assert page.locator("#previewList input").first.is_checked()
    assert page.locator("#previewList label").last.inner_text()==expected
    page.locator("#previewList label").last.click()
    assert "AliBailian DeepSeek" in page.inner_text("#previewRoles")
    assert "Ark Doubao" in page.inner_text("#previewRoles")
    assert page.inner_text("#previewQuestion")==TITLE
    page.keyboard.press("Escape")
    assert page.is_hidden("#optionPreview") and not posts
    page.click("#enabled")
    page.click("#preview")
    assert page.locator("#previewList label").count()==1 and "不会弹卡" in page.inner_text("#previewNote")
    page.click("#optionPreview button")
    page.click("#enabled")
    page.locator("#picks button").filter(has_text=ali).click()
    assert "AliBailian Qwen4" in page.inner_text("#bailianPreview") and "AliBailian DeepSeek" in page.inner_text("#bailianPreview")
    page.fill("#directKey","unsaved-placeholder")
    saved_scope=page.evaluate("scope")
    if not page.is_visible("#trigger-first"):
        page.click("#scopeTitle")
    page.uncheck("#trigger-first")
    assert page.evaluate("scope")!=saved_scope
    page.fill("#name","")
    page.click("#saveOptions")
    page.wait_for_selector("#cardMsg.err")
    assert page.is_enabled("#saveOptions") and page.is_enabled("#save")
    page.fill("#name",expected+" · Example")
    page.click("#saveOptions")
    page.wait_for_selector("#cardMsg.saved")
    data=json.loads(path.read_bytes())
    assert data["rows"][1]["label"]==options[1]["label"]+" · Example"
    assert data["rows"][1]["policies"]=={"execute|"+plan:"alt","review|"+ark:"alt"}
    assert data["scope"]==saved_scope and not page.is_checked("#trigger-first")
    assert page.is_enabled("#save") and page.is_disabled("#saveOptions")
    assert page.input_value("#directKey")=="unsaved-placeholder"
    assert "弹卡范围" in page.inner_text("#cardMsg")
    page.click("#save")
    page.locator("#cardMsg").filter(has_text="已保存，下次弹卡生效").wait_for()
    assert page.input_value("#directKey")=="unsaved-placeholder"
    assert page.is_disabled("#save") and page.is_disabled("#saveOptions")
    assert json.loads(path.read_bytes())["scope"]==page.evaluate("scope")!=saved_scope
    assert len(posts)==3 and "unsaved-placeholder" not in json.dumps(posts)
    page.reload()
    page.wait_for_selector("#list button:nth-child(2)")
    assert expected+" · Example" in page.inner_text("#list")
    page.unroute("**/options",fixture)
    path.write_bytes(initial)
    page.reload()
    page.wait_for_selector("#app")

def settings_fields(page,folder):
    """Use throwaway drafts only. Toggling the eye never reads, saves or tests a key."""
    assert page.inner_text("#settingsNote")=="保存后对所有已勾选的工作区和会话生效"
    assert not page.locator("#duplicateCard").count()
    assert page.is_visible("#saveOptions") and page.is_visible("#preview")
    for selector in ("#vendor","#bailianVendor"):
        assert page.get_attribute(selector,"placeholder")=="请输入模型厂商名称"
    page.locator("#picks button").filter(has_text="Ark").click()
    def check_location():
        paths=page.locator("#paths").filter(has_text="Ark-DeepSeek/API")
        paths.wait_for()
        info=paths.inner_text()
        assert str(folder.resolve()/"models.json") in info and "••••" not in info
        assert "API Key" in info and "draft-for-display" not in info
    check_location()
    page.click("#storage summary")
    assert page.is_hidden("#paths")
    page.click("#storage summary")
    check_location()
    sent=[]
    def watch(req):
        if req.method=="POST" and (req.url.endswith(("/external","/models","/options")) or
                                  "draft-for-display" in (req.post_data or "")):
            sent.append(req.url.split("/")[-1])
    page.on("request",watch)
    def exercise(field):
        entry=page.locator("#"+field)
        eye=page.locator("#"+field+"Eye")
        assert entry.get_attribute("type")=="password" and not entry.input_value() and eye.is_hidden()
        entry.fill("draft-for-display")
        assert eye.is_visible() and eye.get_attribute("aria-controls")==field
        rect,button=entry.bounding_box(),eye.bounding_box()
        assert button['width']>=44 and button['height']>=44
        assert abs(rect["x"]+rect["width"]-button["x"]-button["width"])<=1
        assert abs(rect["y"]+rect["height"]/2-button["y"]-button["height"]/2)<=1
        eye.click()
        assert entry.get_attribute("type")=="text" and eye.get_attribute("aria-pressed")=="true"
        assert entry.input_value()=="draft-for-display" and eye.get_attribute("aria-label")=="隐藏 API Key"
        eye.press("Enter")
        assert entry.get_attribute("type")=="password" and entry.input_value()=="draft-for-display"
        eye.press("Space")
        assert entry.get_attribute("type")=="text"
        eye.press("Escape")
        assert entry.get_attribute("type")=="password"
        eye.click()
        page.clock.fast_forward(21000)
        assert entry.get_attribute("type")=="password" and entry.input_value()=="draft-for-display"
        eye.click()
        entry.fill("")
        assert eye.is_hidden() and entry.get_attribute("type")=="password"
    exercise("apikey")
    page.fill("#apikey","draft-for-display")
    page.click("#apikeyEye")
    page.click("#language")
    page.locator("#language").filter(has_text="简体中文").wait_for()
    assert page.input_value("#apikey")=="draft-for-display"
    assert page.get_attribute("#apikey","type")=="password"
    assert page.get_attribute("#apikeyEye","aria-label")=="Show API key"
    assert page.get_attribute("#vendor","placeholder")=="Enter the model provider name"
    assert page.inner_text("#settingsNote")=="Saved changes apply to all selected workspaces and chats"
    check_location()
    page.click("#language")
    page.locator("#language").filter(has_text="English").wait_for()
    page.click("#apikeyEye")
    page.click("#clearark")
    assert page.is_hidden("#apikeyEye") and not page.input_value("#apikey")
    page.locator("#picks button").filter(has_text="DeepSeek API").click()
    page.locator("#paths").filter(has_text="CardEditor/DeepSeek API").wait_for()
    assert "Ark-DeepSeek" not in page.inner_text("#paths")
    exercise("directKey")
    page.click("#addService")
    page.click("#customTab")
    exercise("extKey")
    page.fill("#extKey","draft-for-display")
    page.click("#extKeyEye")
    page.click("#extCancel")
    from playwright.sync_api import expect
    expect(page.locator("#extKey")).to_have_value("")
    assert page.get_attribute("#extKey","type")=="password"
    assert not sent,sent
    page.remove_listener("request",watch)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_selector("#app")


def editor_controls(page):
    """Mock all connection submissions. A language flip must never submit a draft."""
    base="https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
    metered="https://dashscope.aliyuncs.com/compatible-mode/v1"
    calls=[]
    state=page.evaluate("() => structuredClone(state)")
    profile=page.evaluate("() => structuredClone(profile)")
    # A confirmed host sign-in is a positive status, independent of external activation.
    states=page.evaluate("""() => {
        const saved={host:profile.host,state,enabled}
        const sub='Codex CLI',key='OpenAI API'
        function read(host,loggedIn,active,ready=false){
            profile.host=host
            state={...saved.state,[sub]:{ok:loggedIn},[key]:{ok:ready}}
            enabled=active
            listServices()
            const badge=Array.from(document.querySelectorAll('#picks button'))
                .find(b=>b.querySelector('span').textContent==='OpenAI').querySelector('small')
            return [badge.textContent,badge.classList.contains('connected'),enabled.length]
        }
        try {
            return [read('Codex',true,[]),read('Codex',false,[]),read('Qoder',true,[]),
                    read('Codex',true,[key]),read('Codex',false,[key],true)]
        } finally {
            profile.host=saved.host
            state=saved.state
            enabled=saved.enabled
            listServices()
        }
    }""")
    assert states[0]==["已通过订阅登录会话",True,0],states
    assert [s[1:] for s in states[1:]]==[[False,0],[False,0],[False,1],[True,1]],states
    assert page.text_content("#app + p.notice")=="仅第一项固定保留，60 秒未选择时使用。外部服务会收到必要内容。OpenAI API 和 Claude API 按用量计费。"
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
    assert page.inner_text("#save")=="Save all" and page.inner_text("#saveOptions")=="Save options"
    assert page.inner_text("#preview")=="Preview options" and "AliBailian DeepSeek" in page.text_content("#bailianPreview")
    assert page.text_content("#app + p.notice").startswith("Only the first option is fixed and used after 60 seconds")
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
    env=isolated_env(Path(tmp))
    (folder/"vault.py").write_text("def CredRead(*args):raise FileNotFoundError\n"
                                   "def CredWrite(*args):raise AssertionError\nCredDelete=CredWrite\n",encoding="utf8")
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
        settings_fields(page,folder)
        editor_controls(page)
        option_controls(page,folder)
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
        print("PASS card previews, draft key toggles, storage paths, model labels, scoped saves, editor signals, Token Plan, draft language changes, headless usage, local day, hover reset, rollover, empty state, live updates, provider names, pending requests, paired titles, pause, manual refresh, recovery, coverage, 7/30 days, widths, English")
        browser.close()
    finally:
        server.terminate()
        server.wait()

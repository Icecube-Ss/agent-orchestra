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
from antigravity_fixture import isolated_env, TITLE, TITLE_EN

def trend_controls(page,today):
    """One keyboard stop, an explicit daily scale, and the same data in both periods."""
    plot=page.locator("#uPlot")
    assert plot.get_attribute("role")=="slider"
    assert page.inner_text("#uUnit")=="每日已报告 Token"
    assert page.locator("#uTrend i").count()==7
    assert page.locator("#uScale span").all_text_contents()==["60","45","30","15","0"]
    assert page.locator("#uPlot svg path[stroke]").count()==1
    assert page.locator("#uPlot i.idle").count()==6
    assert plot.get_attribute("aria-valuetext")==f"{today} · 54 Token"
    box=plot.bounding_box()
    plot.hover(position={"x":box["width"]/2,"y":box["height"]/2})
    assert page.inner_text("#uPoint")==f"{today-timedelta(days=3)} · 无调用"
    page.hover("#uTrendTitle")
    assert page.inner_text("#uPoint")==f"{today} · 54 Token"
    plot.press("Home")
    assert plot.get_attribute("aria-valuenow")=="1"
    assert page.inner_text("#uPoint")==f"{today-timedelta(days=6)} · 无调用"
    plot.press("ArrowRight")
    assert plot.get_attribute("aria-valuenow")=="2"
    plot.press("End")
    plot.press("ArrowLeft")
    assert plot.get_attribute("aria-valuenow")=="6"
    plot.press("Escape")
    assert page.inner_text("#uPoint")==f"{today} · 54 Token"
    for period in ("7","30"):
        page.select_option("#uRange",period)
        assert page.locator("#uTrend i").count()==int(period)
        assert plot.get_attribute("aria-valuemax")==period
        # Both periods contain just today's event rows, but the visible period must change.
        start=today-timedelta(days=int(period)-1)
        assert page.inner_text("#uRingRange")==f"近 {period} 天"
        assert page.inner_text("#uWindow")==f"{start} 至 {today} · 1 天有用量记录"
        assert page.inner_text("#uRingTotal")=="54"
        assert page.is_visible("#uShareNote") and "占比相同" in page.inner_text("#uShareNote")
        assert page.locator("#uEndpoints span").first.inner_text()==(today-timedelta(days=int(period)-1)).strftime("%m-%d")
        assert page.locator("#uEndpoints span").last.inner_text()==today.strftime("%m-%d")
        for width in (1440,1024,851,740,390,320):
            page.set_viewport_size({"width":width,"height":860})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),width
            assert page.locator("#uEndpoints span:visible").evaluate_all("""nodes=>{
                const r=nodes.map(n=>n.getBoundingClientRect())
                return r.length>=2&&r.every((b,i)=>i===0||b.left>r[i-1].right)
            }"""),(period,width)
    page.set_viewport_size({"width":390,"height":860})


def model_share_periods(page,today):
    """Check both ends of each period and switch back without requesting fresh usage."""
    page.uncheck("#uAuto")
    sample=[dict(day=str(today-timedelta(days=age)),service="Sample",model=model,
                 calls=1,reported=int(tokens is not None),tokens=tokens)
            for age,model,tokens in [(0,"A",20),(1,"B",None),(6,"B",80),
                                     (7,"A",100),(29,"C",200),(30,"Excluded",999)]]
    page.route("**/usage",lambda route:route.fulfill(json=sample),times=1)
    page.click("#uRefresh")
    page.locator("#uModels").filter(has_text="B · 80").wait_for()
    annual=page.locator("#uNumbers strong").all_text_contents()
    week=[("B · 80","80.0%"),("A · 20","20.0%")]
    month=[("C · 200","50.0%"),("A · 120","30.0%"),("B · 80","20.0%")]
    rings,colors=[],{}
    for length,covered,total,expected in [(7,2,100,week),(30,4,400,month),(1,1,20,[("A · 20","100.0%")]),(7,2,100,week)]:
        page.select_option("#uRange",str(length))
        assert page.inner_text("#uRingTotal")==str(total)
        assert not page.is_visible("#uShareNote")
        if length==1:
            assert page.inner_text("#uRingRange")=="Today"
            assert page.inner_text("#uWindow")==str(today)
            assert not page.is_visible("#uTrendPanel")
            assert page.locator("#uTodayStats strong").all_inner_texts()==["1 / 1","0","0"]
        else:
            assert page.locator("#uPlot i").count()==length
            assert page.is_visible("#uTrendPanel") and not page.is_visible("#uTodayStats")
            assert page.inner_text("#uRingRange")==f"Last {length} days"
            start=today-timedelta(days=length-1)
            assert page.inner_text("#uWindow")==f"{start} – {today} · Usage reported on {covered} days"
        models=page.locator("#uModels span").all_inner_texts()
        shares=page.locator("#uModels strong").all_inner_texts()
        assert list(zip(models,shares))==expected
        ring=page.locator("#uRing").evaluate("ring=>getComputedStyle(ring).backgroundImage")
        assert ring.startswith("conic-gradient(")
        dots=page.locator("#uModels i").evaluate_all("dots=>dots.map(d=>getComputedStyle(d).backgroundColor)")
        for label,color in zip(models,dots):
            assert color in ring and colors.setdefault(label.split(" · ")[0],color)==color
        rings.append(ring)
        assert page.locator("#uNumbers strong").all_text_contents()==annual
    assert rings[0]==rings[-1] and len(set(rings))==3


def wave_trend(page,today):
    """Sample the rendered wave at and between days, including a plateau and a steep drop."""
    week=[0,96,100,5,5,0,70]
    data=[dict(day=str(today-timedelta(days=age)),service="Sample",model="wave",
               calls=1,reported=int(n is not None),tokens=n)
          for age,n in enumerate(reversed([None,32,None]+week))]
    page.route("**/usage",lambda route:route.fulfill(json=data),times=1)
    page.click("#uRefresh")
    page.locator("#uModels").filter(has_text="wave").wait_for()
    for length in (7,30):
        page.select_option("#uRange",str(length))
        assert page.locator("#uScale span").first.inner_text()=="100"
        paths=page.locator("#uPlot svg path[stroke]")
        assert paths.count()==(1 if length==7 else 3)
        line=paths.last
        assert line.evaluate("p=>p.previousElementSibling.getAttribute('d').startsWith(p.getAttribute('d')+'V100')")
        # Locate each x position along the actual SVG path to check the displayed values.
        samples=line.evaluate("""(p,days)=>{
            const size=p.getTotalLength()
            return Array.from({length:49},(_,k)=>{
                const x=100*(1-(6-k/8)/(days-1))
                let lo=0,hi=size
                for(let j=0;j<22;j++){
                    const mid=(lo+hi)/2
                    if(p.getPointAtLength(mid).x<x)lo=mid
                    else hi=mid
                }
                return 100-p.getPointAtLength((lo+hi)/2).y
            })
        }""",length)
        assert all(abs(a-b)<.1 for a,b in zip(samples[::8],week)),samples[::8]
        assert samples[2]<20  # A straight segment would be at 24.
        for i,(a,b) in enumerate(zip(week,week[1:])):
            assert all(min(a,b)-.1<=n<=max(a,b)+.1 for n in samples[8*i:8*i+9])
    # The isolated reading between two missing reports must remain visible.
    assert page.locator("#uPlot i.gap:visible").count()==2
    assert page.locator("#uPlot i:not(.gap):visible").count()==2
    page.locator("#uPlot").press("ArrowLeft")
    assert page.locator("#uPlot i.active").is_visible()
    assert page.inner_text("#uPoint")==f"{today-timedelta(days=1)} · 0 Token"


def check_option_actions(page):
    """Save stays between enable/disable and deletion, including on small screens."""
    assert page.locator("#optionActions > button").evaluate_all("els=>els.map(el=>el.id)")==["enabled","saveOptions","del"]
    assert page.locator("#cardEditor footer button").evaluate_all("els=>els.map(el=>el.id)")==["reset","undo"]
    size=page.viewport_size
    for width in (1650,1024,851,800,390,320):
        page.set_viewport_size({"width":width,"height":900})
        buttons=[page.locator("#"+name).bounding_box() for name in ("enabled","saveOptions","del")]
        assert all(b["width"]>=44 and b["height"]>=44 and b["x"]>=0 and b["x"]+b["width"]<=width for b in buttons),(width,buttons)
        for left,right in zip(buttons,buttons[1:]):
            assert abs(left["y"]-right["y"])<1 and left["x"]+left["width"]<right["x"],(width,buttons)
        assert page.locator("#undo").bounding_box()["y"]>buttons[1]["y"]+buttons[1]["height"]
    page.set_viewport_size(size)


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
    page.wait_for_selector("#list > :nth-child(2) button")
    assert page.inner_text("#save")=="一键整体保存" and page.inner_text("#saveOptions")=="保存选项"
    assert page.is_disabled("#saveOptions") and page.is_disabled("#save")
    page.click("#list > :nth-child(2) button")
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
    assert page.locator("#previewRoles span").all_text_contents()==[page.evaluate("profile.host"),"AliBailian","Ark"]
    page.locator("#previewList label").first.click()
    assert page.locator("#previewRoles span").last.inner_text()=="未安排独立复核"
    assert page.inner_text("#previewQuestion")==TITLE
    page.keyboard.press("Escape")
    assert page.is_hidden("#optionPreview") and not posts
    page.click("#language")
    page.locator("#language:enabled").filter(has_text="简体中文").wait_for()
    page.click("#preview")
    assert page.inner_text("#previewQuestion")==TITLE_EN
    assert page.locator("#previewList label").count()==2
    assert page.locator("#optionPreview").evaluate("d=>d.scrollWidth<=d.clientWidth")
    page.keyboard.press("Escape")
    page.click("#language")
    page.locator("#language:enabled").filter(has_text="English").wait_for()
    assert page.input_value("#name")==expected and not posts
    assert page.inner_text("#enabled")=="停用选项"
    check_option_actions(page)
    page.click("#enabled")
    assert page.inner_text("#enabled")=="启用选项"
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
    page.wait_for_selector("#list > :nth-child(2) button")
    assert expected+" · Example" in page.inner_text("#list")
    # Selections are independent of the editor, survive a move and only target visible rows.
    first=page.locator("#list input").first
    assert first.is_disabled() and "共 4 项" in page.inner_text("#capacity") and "256 KiB" in page.inner_text("#capacity")
    page.locator("#list button").first.click()
    assert page.is_disabled("#del")
    page.check("#all")
    page.check("#selectAll")
    assert page.locator("#list input:checked").count()==3
    page.uncheck("#all")
    assert page.locator("#list input:checked").count()==2 and page.is_enabled("#del")
    check_option_actions(page)
    page.locator("#list input").nth(2).uncheck()
    assert page.locator("#selectAll").evaluate("el=>el.indeterminate")
    page.locator("#list button").nth(1).click()
    page.click("#down")
    assert page.locator("#list input").nth(2).is_checked()
    page.check("#selectAll")
    page.click("#del")
    assert page.locator("#deleteNames li").all_text_contents()==["Disabled",expected+" · Example"]
    assert page.locator("#cancelDelete").evaluate("el=>document.activeElement===el")
    page.click("#cancelDelete")
    assert page.locator("#list input:checked").count()==2
    page.click("#del")
    page.click("#confirmDelete")
    assert page.locator("#list button").count()==2 and not page.locator("#list input:checked").count()
    assert page.evaluate("rows.map(x=>x.label)")==[host,"Unavailable"]
    page.click("#undo")
    assert page.locator("#list button").count()==4 and page.is_disabled("#saveOptions")
    # Exact boundary for a UTF-8 POST. A group is added in full or left untouched.
    page.evaluate("""() => {maxOptionsBytes=optionBytes([...rows,nextOption()])-1;update()}""")
    assert page.is_disabled("#add") and "容量不足" in page.inner_text("#capacity")
    assert page.evaluate("""() => pairs(ark)""")==-1 and page.locator("#list button").count()==4
    page.evaluate("() => {maxOptionsBytes++;update()}")
    assert page.is_enabled("#add")
    page.click("#add")
    assert page.is_disabled("#add") and page.is_enabled("#saveOptions")
    page.fill("#name","测试"*20)
    assert page.is_disabled("#saveOptions") and page.is_disabled("#save")
    page.evaluate("() => sync(true)")
    assert len(posts)==3 and "超出" in page.inner_text("#cardMsg")
    page.click("#undo")
    page.reload()
    page.wait_for_selector("#list button")
    page.locator("#list button").nth(2).click()
    page.click("#del")
    assert page.locator("#deleteNames li").all_text_contents()==["Disabled"]
    page.keyboard.press("Escape")
    page.check("#selectAll")
    page.click("#del")
    page.click("#confirmDelete")
    page.click("#saveOptions")
    page.wait_for_selector("#cardMsg.saved")
    saved=json.loads(path.read_bytes())
    assert [r["label"] for r in saved["rows"]]==[host,"Unavailable"] and saved["enabled"]==data["enabled"]
    page.reload()
    page.wait_for_selector("#list button")
    assert page.locator("#list button").count()==2 and page.is_disabled("#selectAll")
    page.unroute("**/options",fixture)
    path.write_bytes(initial)
    page.reload()
    page.wait_for_selector("#app")

def subscription_layout(page):
    """Compare the button centre with the actual free space, including wrapped text."""
    def account(route):
        res=route.fetch()
        data=res.json()
        data["profile"]["host"]="Codex"
        data["state"]["Codex CLI"]={"ok":True,"loginConfirmed":True,"note":"Signed in"}
        route.fulfill(response=res,json=data)
    original=page.viewport_size
    page.route("**/options",account)
    page.reload()
    page.wait_for_selector("#cliDetails")
    for width in (1650,1440,1024,851,800,390,375):
        page.set_viewport_size(dict(width=width,height=900))
        offsets=page.evaluate("""() => {
            const box=id=>document.getElementById(id).getBoundingClientRect()
            const btn=box('cliDetails'),guide=box('guide'),note=box('local')
            return [(btn.left+btn.right-guide.left-guide.right)/2,
                    (btn.top+btn.bottom-note.bottom-guide.bottom)/2,
                    box('del').top-box('enabled').top]
        }""")
        assert all(abs(n)<1 for n in offsets),(width,offsets)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size(original)
    page.click("#cliDetails")
    assert page.is_visible("#subscription")
    page.keyboard.press("Escape")
    page.click("#cliDetails")
    page.click("#continueSub")
    page.locator("#cliDetails").wait_for(state="hidden")
    assert page.is_visible("#setup") and page.is_disabled("#save")
    page.unroute("**/options",account)
    page.reload()
    page.wait_for_selector("#app")


def service_defaults(page,folder):
    """Exercise the real editor with temporary settings, including an extra local service."""
    path=folder/"options.json"
    before=path.read_bytes()
    builtins=["MiniMax","OpenAI","Claude","Alibaba Cloud Model Studio","DeepSeek API","Antigravity","Ark","ZCode"]
    def listed():
        return page.locator("#picks button span").all_text_contents()
    assert listed()==builtins,listed()
    assert page.locator("#scopePanel").evaluate("e=>e.open") and page.is_visible("#trigger-first")
    assert page.is_disabled("#enabled") and page.inner_text("#enabled")=="始终启用"
    assert page.locator("#optionActions #enabled").count()==1
    for kind in ("threads","folders"):
        page.select_option("#scopeKind",kind)
        style=page.locator("#inheritHelp").evaluate("""el=>{
            const s=getComputedStyle(el)
            return [s.fontFamily.split(',')[0],s.fontWeight,parseFloat(s.fontSize),
                    parseFloat(s.lineHeight),s.color===getComputedStyle(document.body).color,el.scrollWidth<=el.clientWidth]
        }""")
        assert "Cascadia Mono" in style[0] and style[1]=="400" and style[2]>=16,style
        assert style[3]>=style[2]*1.5 and all(style[4:]),style
    page.click("#scopeTitle")
    assert page.is_hidden("#trigger-first")
    page.click("#scopeTitle")
    assert page.is_visible("#trigger-first")
    page.click("#addService")
    ids=page.locator("#office option").evaluate_all("options=>options.map(o=>o.value)")
    assert "bigmodel" not in ids and {"kimi","xai"}<=set(ids)
    page.click("#extCancel")
    assert page.locator("#zlogin option").all_text_contents()==["BigModel（中国大陆）","Z.AI（国际）"]
    page.locator("#picks button").filter(has_text="ZCode").click()
    assert page.is_visible("#zlogin")
    def remove(name):
        page.locator("#picks button").filter(has_text=name).click()
        page.click("#removeService")
        page.click("#extApply")
        page.locator("#serviceModal").wait_for(state="hidden")
        page.locator("#picks button").filter(has_text=name).wait_for(state="detached")
        assert name not in listed()
    remove("ZCode")
    page.click("#addService")
    assert page.locator('#office option[value="ZCode"]').count()==1
    assert not page.locator('#office option[value="bigmodel"]').count()
    page.click("#extCancel")
    remove("Claude")
    # A user-added, keyless loopback profile must survive a restore.
    saved=json.loads(path.read_bytes())
    saved["directory"]["items"]["external:sample"]=dict(id="sample",name="Sample",protocol="chat",
        url="http://127.0.0.1:9999/v1",model="demo",models=["demo"])
    saved["enabled"]=["external:sample"]
    host=saved["rows"][0]["lead"]
    saved["rows"].append(dict(label="Keep",lead=host,execute=host,review=["external:sample"],enabled=True))
    path.write_text(json.dumps(saved),encoding="utf8")
    calls=[]
    def track(req):
        if req.url.endswith("/external"):calls.append(req.post_data_json)
    page.on("request",track)
    def directory(route):
        route.fulfill(json=[dict(name="Sample workspace",path="D:/Example")])
    page.route("**/scope-list",directory)
    page.reload()
    page.get_by_text("Sample workspace",exact=False).first.wait_for()
    assert listed()==[x for x in builtins if x not in ("Claude","ZCode")]+["Sample"]
    page.locator("#picks button").filter(has_text="Ark").click()
    page.fill("#apikey","draft-only")
    page.uncheck("#trigger-first")
    page.click("#restoreServices")
    page.locator("#restoreNotice").filter(has_text="已恢复默认服务").wait_for()
    assert len(calls)==1 and calls[0]["allDefaults"] and calls[0]["action"]=="restore"
    assert "draft-only" not in json.dumps(calls)
    assert listed()==builtins+["Sample"] and page.input_value("#apikey")=="draft-only"
    assert not page.is_checked("#trigger-first") and page.is_enabled("#save")
    saved["directory"]["hidden"]=[]
    assert json.loads(path.read_bytes())==saved
    page.click("#restoreServices")
    assert "均已显示" in page.inner_text("#restoreNotice") and len(calls)==1
    page.click("#save")
    page.locator("#cardMsg").filter(has_text="已保存，下次弹卡生效").wait_for()
    assert json.loads(path.read_bytes())["scope"]["triggers"]["first"] is False
    page.remove_listener("request",track)
    page.unroute("**/scope-list",directory)
    path.write_bytes(before)
    page.reload()
    page.wait_for_selector("#app")


def settings_fields(page,folder):
    """Use throwaway drafts only. Toggling the eye never reads, saves or tests a key."""
    subscription_layout(page)
    service_defaults(page,folder)
    assert page.inner_text("#settingsNote")=="已勾选的工作区或会话区，保存后生效"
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
    assert page.inner_text("#settingsNote")=="Changes apply to selected workspaces or chats after saving"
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


def model_controls(page,folder):
    """Use the actual editor for menu persistence, intercept only the list lookup."""
    calls=[]
    source=["qwen3.7-plus","example-new","deepseek-v4-pro"]
    plan="AliBailian Token Plan"
    lookup=[]
    def intercept(route):
        if route.request.method!="POST":return route.continue_()
        data=route.request.post_data_json
        calls.append(data["action"])
        if data["action"] in ("removeModel","restoreModels"):
            assert not {"key","url","modelid"} & data.keys()
            return route.continue_()
        assert data["action"]=="listPlanModels" and data["service"]==plan
        assert set(data)=={"action","service","key","url"}
        lookup.append(data["key"])
        if len(lookup)==2:
            return route.fulfill(status=400,json="Token Plan HTTP 403")
        if len(lookup)==3:
            deferred.append(route)
            return
        route.fulfill(json={"models":source})
    deferred=[]
    page.route("**/models",intercept)
    select=lambda name:page.locator("#picks button").filter(has_text=name).first.click()
    choose=lambda:select("Alibaba Cloud Model Studio")
    def options(name="directBackupSelect"):
        return page.locator("#"+name+" option").evaluate_all("nodes=>nodes.map(n=>n.value)")
    def row(name):
        return page.locator("#modelPicker").get_by_role("button",name=name,exact=True)
    def confirm():
        page.locator("#confirmModel[open]").wait_for()
        with page.expect_response("**/models") as resp:page.click("#confirmModelAction")
        assert resp.value.ok
        page.locator("#confirmModel").wait_for(state="hidden")
    def reopen():
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#app")
        choose()
    def check_bounds():
        bounds=page.locator("#modelPicker").bounding_box()
        assert 0<=bounds["x"] and bounds["x"]+bounds["width"]<=page.viewport_size["width"]+1
        assert 0<=bounds["y"] and bounds["y"]+bounds["height"]<=page.viewport_size["height"]+1
    prefs=folder/"model-menu.json"
    old=(folder/"options.json").read_bytes()
    choose()
    assert "仅支持百炼 Token Plan" in page.inner_text("#connectionMode")
    assert page.is_visible("#fetchPlanModels") and not calls
    page.click("#fetchPlanModels")
    assert not calls and "专属 API Key" in page.inner_text("#directModelNotice")
    page.select_option("#directPrimarySelect","qwen4-max")
    page.select_option("#directBackupSelect","qwen3.7-plus")
    page.select_option("#directBackupEffort","high")
    page.click("#directBackupSelect")
    check_bounds()
    row("qwen3.7-plus").click(button="right")
    page.click("#removeModel")
    remove_dialog=page.get_by_role("dialog",name="从列表删除「qwen3.7-plus」？",exact=True)
    assert remove_dialog.is_visible() and remove_dialog.get_by_role("heading").is_visible()
    assert page.locator("#modelTitle").count()==1 and "qwen3.7-plus" not in page.inner_text("#modelTitle")
    page.click("#cancelModel")
    assert not prefs.exists() and not calls
    assert page.input_value("#directBackupSelect")=="qwen3.7-plus"
    # Delete the currently selected fallback. Nothing should silently replace it.
    page.click("#directPrimarySelect")
    row("qwen3.7-plus").click(button="right")
    page.click("#removeModel")
    confirm()
    assert json.loads(prefs.read_text(encoding="utf8"))=={plan:["qwen3.7-plus"]}
    assert page.input_value("#directPrimarySelect")=="qwen4-max"
    assert page.input_value("#directBackup")==page.input_value("#directBackupSelect")==""
    assert page.is_disabled("#directBackupEffort") and not page.input_value("#directBackupEffort")
    assert all("qwen3.7-plus" not in options(n) for n in ["directBackupSelect","directPrimarySelect"])
    page.click("#aliAddress")
    assert not page.is_visible("#fetchPlanModels") and "qwen3.7-plus" in options()
    assert "按量付费" in page.inner_text("#connectionMode")
    reopen()
    assert "qwen3.7-plus" not in options() and calls==["removeModel"]
    # A saved but hidden ID must remain explicit without becoming a suggestion again.
    page.evaluate("""() => {
        const saved=profile.direct[aliPlan].backup
        profile.direct[aliPlan].backup='qwen3.7-plus'
        directForm(aliPlan)
        profile.direct[aliPlan].backup=saved
    }""")
    assert page.input_value("#directBackupSelect")=="@custom"
    assert page.is_visible("#directBackup") and page.input_value("#directBackup")=="qwen3.7-plus"
    assert "qwen3.7-plus" not in options()
    page.click("#directCancel")
    assert not page.input_value("#directBackup")
    page.select_option("#directPrimarySelect","qwen4-max")
    page.fill("#directKey","sk-sp-demo-placeholder")
    page.click("#fetchPlanModels")
    page.locator("#modelSource").filter(has_text="返回 3 个").wait_for()
    assert options()==["","example-new","deepseek-v4-pro","@custom"]
    assert page.input_value("#directPrimarySelect")=="@custom"
    assert page.input_value("#directModel")=="qwen4-max" and page.is_visible("#directModel")
    page.click("#fetchPlanModels")
    page.locator("#directModelNotice").filter(has_text="403").wait_for()
    assert "example-new" in options() and not page.is_disabled("#fetchPlanModels")
    page.click("#directBackupSelect")
    row("example-new").click()
    assert page.input_value("#directBackup")=="example-new"
    page.press("#directBackupSelect","Enter")
    page.keyboard.press("Shift+F10")
    page.locator("#removeModel").wait_for()
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    assert not page.is_visible("#modelPicker")
    page.press("#directBackupSelect","Space")
    page.keyboard.press("End")
    page.keyboard.press("Enter")
    assert page.get_by_role("dialog",name="恢复此渠道已删除的模型？",exact=True).is_visible()
    confirm()
    assert "qwen3.7-plus" in options() and page.input_value("#directBackupSelect")=="example-new"
    assert json.loads(prefs.read_text(encoding="utf8"))=={}
    # A late response for a discarded key must never repopulate the picker.
    page.click("#fetchPlanModels")
    page.wait_for_function("document.getElementById('fetchPlanModels').disabled")
    page.fill("#directKey","different-key")
    assert "example-new" not in options()
    with page.expect_response("**/models"):
        deferred.pop().fulfill(json={"models":["wrong-account"]})
    assert "wrong-account" not in options()
    assert "example-new" not in options() and page.input_value("#directBackup")=="example-new"
    assert not page.is_disabled("#fetchPlanModels")
    assert lookup==["sk-sp-demo-placeholder"]*3
    assert (folder/"options.json").read_bytes()==old
    select("Ark")
    assert "暂不支持 Token Plan" in page.inner_text("#connectionMode")
    assert not page.is_visible("#fetchPlanModels")
    page.set_viewport_size({"width":360,"height":690})
    page.click("#arkPrimarySelect")
    check_bounds()
    page.locator("#modelPicker .more").first.click()
    page.click("#removeModel")
    page.keyboard.press("Escape")
    assert not page.is_visible("#confirmModel")
    assert calls==["removeModel","listPlanModels","listPlanModels","restoreModels","listPlanModels"]
    page.set_viewport_size({"width":1280,"height":720})
    page.unroute("**/models",intercept)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_selector("#app")

def antigravity_swap(page):
    """Interchange model/effort pairs in a draft, without touching live providers."""
    ag="Antigravity"
    main,alt="Claude Opus 5.5","Gemini Carbon"
    def choose(name):
        page.locator("#picks button").filter(has_text=name).first.click()
    def values():
        return [page.input_value("#"+name) for name in ("zmodel","effort","backup","backupLevel")]
    original=[main,"high",alt,"low"]
    reversed_pair=[alt,"low",main,"high"]
    profile=page.evaluate("""() => {
        const sub=profile.subscriptions.Antigravity
        Object.assign(sub,{live:true,models:{
            'Claude Opus 5.5':['medium','high'],'Gemini Carbon':['low','medium'],'Claude Sonnet':['low']},
            pools:{'Claude Opus 5.5':'Claude / GPT','Gemini Carbon':'Gemini','Claude Sonnet':'Claude / GPT'},
            route:{model:'Claude Opus 5.5',level:'high',backup:'Gemini Carbon',backupLevel:'low'}})
        return structuredClone(profile)
    }""")
    calls=[]
    def save(route):
        data=route.request.post_data_json
        calls.append(data)
        profile["subscriptions"][ag]["route"]={k:data[k] for k in ("model","level","backup","backupLevel")}
        route.fulfill(json=profile)
    page.route("**/models",save)
    choose(ag)
    assert values()==original and page.is_enabled("#agSwap")
    assert "Claude Sonnet" not in page.locator("#backup option").all_text_contents()
    page.focus("#agSwap")
    page.keyboard.press("Enter")
    assert values()==reversed_pair and "Gemini" in page.inner_text("#poolHelp")
    assert page.is_enabled("#save") and page.is_disabled("#saveOptions")
    assert "默认 Claude Opus 5.5 · high" in page.inner_text("#savedModel")
    assert "默认 Gemini Carbon · low" in page.inner_text("#draftModel")
    assert "Claude Sonnet" in page.locator("#backup option").all_text_contents()
    page.click("#agSwap")
    assert values()==original and not calls and page.is_disabled("#save") and page.is_hidden("#draftModel")
    page.select_option("#backup","")
    assert page.is_disabled("#agSwap")
    page.select_option("#backup",alt)
    page.select_option("#backupLevel","low")
    page.click("#agSwap")
    with page.expect_response("**/language"):page.click("#language")
    assert page.inner_text("#agSwap")=="Swap primary and backup" and values()==reversed_pair
    assert "Unsaved" in page.inner_text("#draftModel") and "Primary Gemini Carbon" in page.inner_text("#draftModel")
    assert not calls
    with page.expect_response("**/models"):page.click("#savez")
    assert calls==[dict(action="subscription",service=ag,model=alt,level="low",backup=main,backupLevel="high")]
    page.locator("#savedModel").filter(has_text="Primary Gemini Carbon").wait_for()
    assert page.evaluate("profile.subscriptions.Antigravity.route.model")=="Gemini Carbon"
    assert page.is_hidden("#draftModel") and page.is_disabled("#save")
    with page.expect_response("**/language"):page.click("#language")
    choose("ZCode")
    assert not page.is_visible("#agSwap")
    choose(ag)
    assert values()==reversed_pair
    page.click("#clearz")
    assert values()==[main,"medium",alt,"medium"]
    page.evaluate("() => {profile.subscriptions.Antigravity.live=false;routeForm('Antigravity')}")
    assert page.is_disabled("#agSwap") and page.is_disabled("#savez")
    page.click("#save")
    assert page.is_visible("#msg.err") and page.is_enabled("#save") and len(calls)==1
    page.evaluate("""() => {
        profile.subscriptions.Antigravity.live=true
        routeForm('Antigravity',false,{model:'Claude Opus 5.5',backup:'Claude Sonnet'})
    }""")
    assert not page.input_value("#backup") and page.is_disabled("#agSwap")
    page.unroute("**/models",save)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_selector("#app")

def save_all_models(page,folder,env):
    """Save through the real editor, reload it, then capture the installed adapter's first model."""
    options,models=folder/"options.json",folder/"models.json"
    original=options.read_bytes()
    writes=[]
    def track(req):
        if req.method=="POST" and req.url.endswith(("/models","/options")):
            writes.append(req.post_data_json)
    def select(name):
        page.locator("#picks button").filter(has_text=name).first.click()
    def reload():
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#app")
        select("Antigravity")
    page.on("request",track)
    select("Antigravity")
    assert page.is_enabled("#agSwap") and page.is_disabled("#save")
    page.click("#agSwap")
    assert "未保存" in page.inner_text("#msg") and page.is_enabled("#undo")
    assert page.evaluate("() => !window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")
    select("ZCode")
    select("Antigravity")
    with page.expect_response("**/models"):page.click("#check")
    page.wait_for_selector("#check:enabled")
    assert page.input_value("#zmodel")=="Gemini Carbon"
    assert page.input_value("#backup")=="Claude Opus 5.5"
    assert not writes
    with page.expect_response("**/models"):page.press("#save","Enter")
    page.wait_for_selector("#draftModel",state="hidden")
    assert page.is_disabled("#save") and options.read_bytes()==original
    assert writes==[dict(action="subscription",service="Antigravity",model="Gemini Carbon",
                         level="medium",backup="Claude Opus 5.5",backupLevel="medium")]
    route=json.loads(models.read_bytes())["routes"]["Antigravity"]
    assert (route["primaryId"],route["backupId"])==("gemini-4-carbon-medium","claude-opus-5-5-medium")
    reload()
    assert page.input_value("#zmodel")=="Gemini Carbon" and page.is_hidden("#draftModel")
    assert "默认 Gemini Carbon" in page.inner_text("#savedModel")
    # Stop before run_task can start a real client. Exercise main's normal config lookup.
    probe="""import runpy
main=runpy.run_path('invoke.py')['main']
main.__globals__['run_task']=lambda task,model,fallback:([model,fallback],0)
raise SystemExit(main())
"""
    result=subprocess.run([sys.executable,"-B","-X","utf8","-c",probe],env=env,
        cwd=folder.parent/"adapters/google-ai/scripts",input=b"example",capture_output=True,check=True,timeout=15)
    assert json.loads(result.stdout)==["gemini-4-carbon-medium","claude-opus-5-5-medium"]

    # A card-only save must not consume pending model changes or the visibility draft.
    page.select_option("#effort","low")
    page.select_option("#backupLevel","high")
    page.evaluate("() => {state.Antigravity.ok=true;connections()}")
    page.click("#on")
    page.uncheck("#trigger-first")
    page.once("dialog",lambda dialog:dialog.accept())
    page.click("#saveOptions")
    page.wait_for_selector("#cardMsg.saved")
    assert page.is_visible("#draftModel") and "模型" in page.inner_text("#cardMsg")
    assert len(writes)==2 and set(writes[-1])=={"rows","enabled","scope","rev"}
    assert page.is_enabled("#save") and page.is_disabled("#saveOptions")
    assert json.loads(models.read_bytes())["routes"]["Antigravity"]==route
    select("Claude")
    page.select_option("#zmodel","sonnet")
    page.select_option("#effort","high")
    select("Antigravity")
    # A failed write keeps that service pending and stops the rest of Save all.
    def reject(request):
        request.fulfill(status=400,json="请选择该模型支持的思考强度")
    page.route("**/models",reject)
    page.click("#save")
    page.wait_for_selector("#msg.err")
    assert "Antigravity" in page.inner_text("#msg") and page.is_visible("#draftModel")
    assert page.is_enabled("#save") and len(writes)==3
    page.unroute("**/models",reject)
    page.click("#save")
    page.wait_for_selector("#cardMsg.saved")
    assert [d.get("service") for d in writes[3:]]==["Antigravity","Claude Code",None]
    assert not json.loads(options.read_bytes())["scope"]["triggers"]["first"]
    routes=json.loads(models.read_bytes())["routes"]
    assert routes["Antigravity"]["primaryId"]=="gemini-4-carbon-low"
    assert routes["Antigravity"]["backupId"]=="claude-opus-5-5-high"
    assert routes["Claude Code"]["model"]=="sonnet" and routes["Claude Code"]["level"]=="high"
    assert page.is_disabled("#save") and page.is_hidden("#draftModel")
    page.click("#clearz")
    assert page.is_visible("#draftModel")
    page.click("#undoModel")
    assert page.input_value("#zmodel")=="Gemini Carbon" and page.is_disabled("#save")
    page.click("#agSwap")
    page.click("#undo")
    assert page.input_value("#zmodel")=="Gemini Carbon" and page.is_disabled("#save")
    page.remove_listener("request",track)
    options.write_bytes(original)
    models.unlink()
    reload()


def save_zcode_profile(page,folder):
    """A first profile save should enable the local controls without a manual recheck."""
    models=folder/"models.json"
    for button,failed_check in (("#zkSave",False),("#save",False),("#save",True)):
        page.locator("#picks button").filter(has_text="ZCode").click()
        page.click("#tabKey")
        assert page.is_disabled("#on")
        page.select_option("#zkModel","glm-test-2")
        if failed_check:
            page.route("**/check",lambda route:route.fulfill(status=503,json="unavailable"),times=1)
        page.click(button)
        if failed_check:
            page.wait_for_selector("#msg.err")
            assert "已保存" in page.inner_text("#msg") and "重新检测" in page.inner_text("#msg")
            assert page.is_disabled("#save") and page.is_hidden("#draftModel")
            page.click("#check")
            page.wait_for_selector("#check:enabled")
        else:
            page.wait_for_selector("#cardMsg.saved")
        assert json.loads(models.read_bytes())["zkey"]==dict(provider="bigmodel-api",model="glm-test-2")
        assert page.is_enabled("#on") and page.get_attribute("#on","aria-pressed")=="false"
        page.once("dialog",lambda dialog:dialog.accept())
        page.click("#on")
        assert page.is_enabled("#pair") and page.is_enabled("#solo")
        page.click("#undo")
        models.unlink()
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("#app")


def save_connected_models(page):
    """A partial save must not resubmit the successful service, a URL edit or a typed key."""
    plan="AliBailian Token Plan"
    profile=page.evaluate("""() => {
        Object.assign(profile.direct[aliPlan],{configured:true,model:'qwen4-max',effort:'high',
            backup:'deepseek-v4-pro',backupEffort:'low'})
        Object.assign(profile,{configured:true,model:'deepseek-v4-1-flash-261214',arkEffort:'high',
            arkBackup:'doubao-seed-2.1-lite',arkBackupEffort:'low'})
        fillSettings()
        return structuredClone(profile)
    }""")
    calls=[]
    def submit(route):
        data=route.request.post_data_json
        calls.append(data)
        assert data["key"]=="" and data["action"] in ("directSave","ark")
        if data["action"]=="directSave":
            assert data["service"]==plan and data["url"]==profile["direct"][plan]["url"]
            for k in ("model","effort","backup","backupEffort"):profile["direct"][plan][k]=data[k]
        elif len(calls)>2:
            # First reply deliberately reports success with the old model.
            profile.update(model=data["model"],arkLevels=data["arkLevels"],arkEffort=data["arkEffort"],
                           arkBackup=data["backup"],arkBackupEffort=data["backupEffort"])
        route.fulfill(json=profile)
    page.route("**/models",submit)
    def select(provider):
        page.locator("#picks button").filter(has_text=provider).first.click()
    select("Alibaba Cloud Model Studio")
    page.click("#directSwap")
    page.fill("#directKey","unsaved-key-example")
    page.click("#save")
    page.wait_for_selector("#msg.err")
    assert not calls and "保存接入设置" in page.inner_text("#modelHelp")
    assert "unsaved-key-example" not in page.inner_text("#modelState")
    page.click("#undoModel")
    assert page.input_value("#directKey")=="unsaved-key-example" and page.is_disabled("#save")
    page.click("#directSwap")
    # Changing services clears the replacement key, but retains the model draft.
    select("Claude")
    select("Alibaba Cloud Model Studio")
    assert not page.input_value("#directKey") and page.is_visible("#draftModel")
    assert "保存接入设置" not in page.inner_text("#modelHelp")
    select("Ark")
    page.click("#arkSwap")
    page.fill("#endpoint","https://example.invalid/changed")
    page.click("#save")
    page.wait_for_selector("#msg.err")
    assert not calls and page.is_visible("#draftModel")
    page.fill("#endpoint",profile["url"])
    select("Alibaba Cloud Model Studio")
    assert page.input_value("#directModel")=="deepseek-v4-pro"
    assert page.input_value("#directEffort")=="low" and page.input_value("#directBackupEffort")=="high"
    page.click("#save")
    page.wait_for_selector("#msg.err")
    assert page.is_hidden("#draftModel") and "已保存" in page.inner_text("#msg")
    assert "Ark" in page.inner_text("#msg") and page.is_enabled("#save")
    select("Ark")
    assert page.is_visible("#draftModel")
    assert page.input_value("#modelid")=="doubao-seed-2.1-lite"
    page.click("#save")
    page.wait_for_selector("#draftModel",state="hidden")
    assert [d["action"] for d in calls]==["directSave","ark","ark"]
    assert page.is_disabled("#save") and "doubao-seed-2.1-lite" in page.inner_text("#savedModel")
    page.unroute("**/models",submit)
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
    assert states[0]==["订阅登录 · 已启用",True,0],states
    assert states[1][0]=="未配置"
    assert states[3][0]=="API Key · 已启用"
    assert [s[1:] for s in states[1:]]==[[False,0],[False,0],[False,1],[True,1]],states
    # Account badges follow the enabled channel, not the currently selected tab.
    badges=page.evaluate("""() => {
        const saved={state,enabled,items,host:profile.host}
        function read(service,active,confirmed=true){
            const key=groupOf(service)?.key
            state={...saved.state,[service]:{ok:true,loginConfirmed:confirmed},[key]:{ok:true}}
            enabled=active?[active]:[]
            listServices()
            const badge=Array.from(document.querySelectorAll('#picks button'))
                .find(b=>b.querySelector('span').textContent===labelService(service)).querySelector('small')
            return [badge.textContent,badge.classList.contains('connected')]
        }
        try {
            items={'external:kimi':{name:'Kimi',ref:'demo'},'external:xai':{name:'xAI Grok',ref:'demo'},'external:local':{name:'Local',url:'http://localhost'}}
            return {
                login:[cli,'Claude Code','Antigravity','ZCode'].map(s=>read(s,s)),
                idle:read('ZCode',''),
                host:(()=>{profile.host='ZCode';return read('ZCode','')})(),
                keyless:read('external:local','external:local'),
                inactive:[read(mmPlan,''),read(ark,''),read('external:kimi','')],
                api:[cli,'Claude Code','ZCode',mmPlan,ark,bailian].map(s=>read(s,
                    [ark,bailian].includes(s)?s:groupOf(s).key)),
                custom:['external:kimi','external:xai'].map(s=>read(s,s)),
                plan:[read(mmPlan,mmPlan),read(ark,arkPlan),read(bailian,aliPlan)],
                pending:['Antigravity','ZCode'].map(s=>read(s,s,false))
            }
        } finally {
            state=saved.state;enabled=saved.enabled;items=saved.items;profile.host=saved.host
            listServices()
        }
    }""")
    assert badges["login"]==[["订阅登录 · 已启用",True]]*4,badges
    assert badges["idle"]==["订阅登录 · 未启用",False]
    assert badges["host"]==["订阅登录 · 已启用",True]
    assert badges["keyless"]==["本地免密 · 已启用",True]
    assert badges["inactive"]==[["Token Plan · 未启用",False]]+[["API Key · 未启用",False]]*2
    assert badges["api"]+badges["custom"]==[["API Key · 已启用",True]]*8
    assert badges["plan"]==[[p+" · 已启用",True] for p in ("Token Plan","Ark Plan","Token Plan")]
    assert badges["pending"]==[["订阅登录 · 已启用",False]]*2
    def check_badge_labels(unconfigured,disabled,enabled):
        labels=page.locator("#picks button small").all_text_contents()
        assert all(b==unconfigured or b.endswith((" · "+disabled," · "+enabled)) for b in labels),labels
        # No default method should leak into an unconfigured service, even with multiple tabs.
        empty=page.evaluate("""() => {
            const saved={state,enabled}
            try {
                state={};enabled=[];listServices()
                return Array.from(document.querySelectorAll('#picks button small'), b=>b.textContent)
            } finally {
                state=saved.state;enabled=saved.enabled;listServices()
            }
        }""")
        assert empty and set(empty)=={unconfigured},empty
    check_badge_labels("未配置","未启用","已启用")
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
        page.wait_for_selector("#language:enabled")
        assert page.title()==title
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
    assert page.is_visible("#trigger-first")
    page.uncheck("#trigger-first")
    flip("Collaboration card settings")
    assert page.input_value("#directKey")=="test-only-placeholder"
    assert page.input_value("#directBackupSelect")=="deepseek-v4-pro"
    assert page.input_value("#directEffort")==page.input_value("#directBackupEffort")=="high"
    assert not page.is_checked("#trigger-first") and page.is_enabled("#save")
    assert page.inner_text("#directLabel")=="Default model" and not calls
    check_option_actions(page)
    check_badge_labels("Not configured","Disabled","Enabled")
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
    assert page.locator("#picks button[aria-pressed=true] small").inner_text()=="Token Plan · 已启用"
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
    # Supply a fixed catalog in the throwaway editor, never query an installed account.
    serve="""import editor, subscriptions, clients, zchannels
clients.zcode=lambda:True
zchannels.config=lambda:{"providerConfigRules":{"providerRules":[
    {"providerId":"bigmodel-api","config":{"modelOrder":["glm-test-1","glm-test-2"]}}]}}
subscriptions.agy=lambda refresh=False: dict(live=True,models={
    "Claude Opus 5.5":{"medium":"claude-opus-5-5-medium","high":"claude-opus-5-5-high"},
    "Gemini Carbon":{"medium":"gemini-4-carbon-medium","low":"gemini-4-carbon-low"}})
editor.serve()
"""
    server=subprocess.Popen([sys.executable,"-X","utf8","-c",serve,"--serve"],cwd=folder,env=env,stdout=subprocess.PIPE)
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
        with page.expect_response("**/presence") as opened:
            page.goto(url,wait_until="domcontentloaded")
        assert opened.value.status==200
        page.wait_for_selector("#app")
        with page.expect_response("**/presence") as reopened:
            page.reload(wait_until="domcontentloaded")
        assert reopened.value.status==200
        page.wait_for_selector("#app")
        settings_fields(page,folder)
        model_controls(page,folder)
        antigravity_swap(page)
        save_all_models(page,folder,env)
        save_zcode_profile(page,folder)
        save_connected_models(page)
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
        assert page.inner_text("#uPoint")==f"{today} · 无调用"
        assert page.locator("#uPlot i.idle").count()==7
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
        assert page.inner_text("#uPoint")==f"{today} · 未返回"
        assert page.inner_text("#uRingTotal")=="—"
        assert not page.is_visible("#uShareNote")
        assert page.is_visible("#uGap") and page.locator("#uPlot i.gap").count()==1
        usage.record("Sample","reported-zero",dict(usage=dict(total_tokens=0)),True)
        page.click("#uRefresh")
        page.locator("#uDay").filter(has_text=f"{today} · 0 Token").wait_for()
        assert page.inner_text("#uPoint")==f"{today} · 0 Token"
        assert page.inner_text("#uRingTotal")=="0"
        assert not page.is_visible("#uShareNote")
        assert not page.is_visible("#uGap") and page.locator("#uPlot i.idle").count()==6
        usage.summary(clear=True)
        for n in range(4):usage.record("ZCode",f"model-{n}",dict(usage=dict(total_tokens=12+n)),True)
        usage.record("ZCode","model-4",{},False)
        page.click("#uRefresh")
        page.locator("#uNumbers strong").filter(has_text="4 / 5").wait_for()
        assert page.locator("#uNumbers strong").all_text_contents()==["54","4 / 5","1","1"]
        assert page.locator("#uHeat i").count()>=365
        assert page.locator("#uModels>div").count()==4
        trend_controls(page,today)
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
        assert page.inner_text("#uPoint")==f"{today} · 85 Token"
        assert page.inner_text("#uRingTotal")=="85"
        assert page.is_visible("#uShareNote")
        assert page.inner_text("#uUnit")=="Daily reported tokens"
        page.clock.fast_forward(86400000)
        tomorrow=today+timedelta(days=1)
        page.locator("#uDay").filter(has_text=f"{tomorrow} · No calls").wait_for()
        assert page.input_value("#uYear")==str(tomorrow.year)
        assert page.inner_text("#uPoint")==f"{tomorrow} · No calls"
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
        # A missing report splits the line. It must not create a dip to zero.
        refreshes=iter((139207,139208))
        def sample_trend(route):
            data=[dict(day=str(tomorrow-timedelta(days=age)),service="Sample",
                       model="example",calls=1,reported=int(n is not None),tokens=n)
                  for age,n in [(2,21000),(1,None),(0,next(refreshes))]]
            route.fulfill(json=data)
        page.route("**/usage",sample_trend,times=2)
        page.click("#uRefresh")
        page.locator("#uPoint").filter(has_text="139,207").wait_for()
        assert page.locator("#uScale span").all_text_contents()==["160,000","120,000","80,000","40,000","0"]
        assert page.locator("#uPlot svg path[stroke]").count()==2
        assert page.locator("#uPlot i.gap").count()==1 and page.is_visible("#uGap")
        plot=page.locator("#uPlot")
        plot.press("ArrowLeft")
        assert plot.get_attribute("aria-valuetext")==f"{today} · Not reported"
        plot.press("ArrowLeft")
        assert page.inner_text("#uPoint")==f"{today-timedelta(days=1)} · 21,000 Token"
        page.clock.fast_forward(11000)
        page.locator("#uModels").filter(has_text="160,208").wait_for()
        assert page.inner_text("#uRingTotal")=="160,208"
        assert plot.evaluate("node=>node===document.activeElement")
        assert page.inner_text("#uPoint")==f"{today-timedelta(days=1)} · 21,000 Token"
        model_share_periods(page,tomorrow)
        wave_trend(page,tomorrow)
        for width in (1440,851,390,320):
            page.set_viewport_size({"width":width,"height":860})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors,errors
        print("PASS card previews, smooth daily trend, labeled scales, missing data, keyboard and hover, draft key toggles, storage paths, model labels, scoped saves, editor signals, three service states, option action layout, Antigravity swap and Save all through adapter selection, partial save retry, model removal/restore, Token Plan discovery (mocked), draft language changes, headless usage, local day, hover reset, rollover, empty state, live updates, provider names, pending requests, paired titles, pause, manual refresh, recovery, coverage, 7/30 days, widths, English")
        browser.close()
    finally:
        server.terminate()
        server.wait()

"""Cross-platform smoke test, isolated home, synthetic thread and no provider calls."""
import json, os, subprocess, sys, tempfile, time, uuid
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from contextlib import contextmanager
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from install import install

@contextmanager
def editor(root,env):
    server=subprocess.Popen([sys.executable,"-X","utf8","card-editor/editor.py","--serve","--codex-desktop"],
        cwd=root,env=env,stdout=subprocess.PIPE)
    try:
        url,token=server.stdout.readline().decode().strip().split("#")
        assert url.startswith("http://127.0.0.1:")
        assert b'X-Session' in urlopen(url).read()
        request=Request(url+'open',b'',{'X-Session':token})
        token=json.load(urlopen(request))
        try:urlopen(request)
        except HTTPError as e:assert e.code==403
        else:raise AssertionError
        assert json.load(urlopen(Request(url+'usage',headers={'X-Session':token})))==[]
        try:urlopen(url+'usage')
        except HTTPError as e:assert e.code==403
        else:raise AssertionError
        def api(data=None,key=token,route='options'):
            req=Request(url+route,json.dumps(data).encode() if data else None,{"X-Session":key})
            with urlopen(req,timeout=15) as r:return json.load(r)
        yield api
    finally:
        server.terminate()
        server.wait()

with tempfile.TemporaryDirectory(prefix="AO 中文 ") as tmp:
    home=Path(tmp)/".codex"
    home.mkdir()
    rules=home/"AGENTS.md"
    rules.write_bytes(b"# Existing\r\n")
    root=install(home).parent
    if os.name=="nt":
        from win32com.client import Dispatch
        from install import create_link
        shell=Dispatch("WScript.Shell")
        create_link(root/"launch.py",shell,home)
        import pythoncom
        from win32com.shell import shell as links
        link=pythoncom.CoCreateInstance(links.CLSID_ShellLink,None,pythoncom.CLSCTX_INPROC_SERVER,links.IID_IShellLink)
        link.QueryInterface(pythoncom.IID_IPersistFile).Load(str(home/"Agent Orchestra.lnk"))
        assert link.GetPath(0)[0].lower().endswith("pythonw.exe") and str(root/"launch.py") in link.GetArguments()
    original=rules.read_bytes()
    assert original.startswith(b"# Existing\r\n") and original.count(b"agent-orchestra:start")==1
    # Codex writes the chat response from its installed instructions. A notice
    # in the settings page or a tool log alone cannot explain an expired reply.
    instructions=original.decode("utf8")
    for command in ("打开协作设置","打开协作卡片设置","打开写作设置","Open collaboration card settings"):
        assert "「"+command+"」" in instructions
    assert "--card --timed" in instructions and "--wait-card <id>" in instructions
    assert "不要再用 request_user_input_async" in instructions and "SELECTED" in instructions
    assert "选择本轮分工" in instructions and "choose here" in instructions
    assert instructions.index("跳过协作模式检查和弹卡") < instructions.index("collaboration_card_gate.py")
    for notice in (
        "协作卡在 60 秒内未收到回复，本轮由 Codex 独立执行，不调用外部模型。",
        "最终答复中也必须单独写明「协作卡超时（60 秒），本轮由 Codex 独立完成，未调用外部模型。」",
        "协作卡已超时，这次选择未生效。",
        "两个入口共用发卡时的截止时间", "其他有效答复照常生效", "插话卡超时沿用原分工",
    ):
        assert instructions.count(notice)==1,notice
    tid=str(uuid.uuid4())
    env=dict(os.environ,USERPROFILE=tmp,HOME=tmp,LOCALAPPDATA=tmp,CODEX_HOME=str(home),
        PATH=os.path.dirname(sys.executable),CODEX_THREAD_ID=tid,OPENAI_MODEL="test-model",OPENAI_API_KEY="dummy")
    for script,flag in [("card-editor/providers.py",["--api"]),("adapters/google-ai/scripts/invoke.py",[]),
                        ("adapters/ark-deepseek/scripts/invoke.py",["--model","test"]),("adapters/zcode-ai/scripts/invoke.py",[])]:
        result=subprocess.run([sys.executable,"-X","utf8",script,*flag],env=env,cwd=root,
            input=b"Bearer "+b"x"*30,capture_output=True)
        assert b"Possible credential" in result.stderr,(script,result.stderr)
    def gate(*args):
        return subprocess.check_output([sys.executable,"-X","utf8","scripts/collaboration_card_gate.py",
                                        *(args or ["--card"])],env=env,cwd=root,timeout=45).decode().splitlines()
    folder=home/"sessions/2026/01/01"
    folder.mkdir(parents=True)
    session=folder/f"rollout-{tid}.jsonl"
    def simulate(message,trigger="composer"):
        events=[dict(type="session_meta",payload=dict(id=tid,cwd=tmp)),
            dict(type="event_msg",payload=dict(type="task_started",turn_attribution=dict(turn_trigger=trigger))),
            dict(type="response_item",payload=dict(role="user",content=[dict(text=message)]))]
        session.write_text("\n".join(map(json.dumps,events)),encoding="utf8")
    simulate("test")
    assert gate()==["SKIP"]
    assert gate("--card","--timed")==["SKIP"]
    with editor(root,env) as api:
        try:api(key="bad")
        except HTTPError as e:assert e.code==403
        else:raise AssertionError
        a=api()
        assert a["enabled"]==[] and not a["recover"] and a["profile"]["host"]=="Codex"
        host=a["services"][0]
        a["rows"].append(dict(label="review",lead=host,execute=host,review=["Codex CLI"],enabled=True))
        a["enabled"]=["OpenAI API"]
        saved=api(a)
        assert saved["rev"]!=a["rev"]
    install(home)
    assert rules.read_bytes()==original
    with editor(root,env) as api:
        assert api()["rows"]==saved["rows"]
        result=gate()
        assert result[0]=="SHOW" and json.loads(result[1])[1]["review"]==["OpenAI API"],result
        # The editor locale affects the prompt, never stored card labels or role assignments.
        language=root/"card-editor/language.txt"
        language.write_text("en",encoding="utf8")
        localized=json.loads(gate()[1])
        assert localized[0].pop("ui_language")=="en" and localized==json.loads(result[1])
        started=time.monotonic()
        active=gate("--card","--timed")
        print("Timed gate including interpreter startup: %.2fs" % (time.monotonic()-started),flush=True)
        assert active[0]=="SHOW" and len(active)==2,active[:1]
        receipt=json.loads(active[1])
        assert set(receipt)=={"id","url","code","lang","expiresAt"} and receipt["lang"]=="en"
        assert receipt["code"]==receipt["id"][:6].upper()
        folder=root/'card-editor'/'.timed-cards'/receipt['id']
        origin="http://127.0.0.1:"+str(int((folder/'ready').read_text()))
        assert receipt["url"]==origin+"/card/"+receipt["id"]
        assert gate("--card","--timed")==["SKIP"]
        for req,code in ((Request(origin+"/"),404), (Request(origin+"/card/"+("a"*32)),404),
                         (Request(origin+"/select",b"2",{"Origin":origin,"X-Selection":receipt["id"]}),403)):
            try:urlopen(req,timeout=4)
            except HTTPError as e:assert e.code==code
            else:raise AssertionError("Unexpected card access")
        for data in (None,dict(id=receipt["id"],choice=2)):
            try:api(data,key="wrong",route="timed-cards")
            except HTTPError as e:assert e.code==403
            else:raise AssertionError("Unauthenticated access")
        current=api(route="timed-cards")
        assert len(current)==1 and current[0]["expiresAt"]==receipt["expiresAt"]
        assert "Open collaboration card settings" in current[0]["title"]
        assert current[0]["cards"]==[{"label":r["label"]} for r in localized]
        assert api(dict(id=receipt["id"],choice=2),route="timed-cards")["label"]==localized[1]["label"]
        assert api(route="timed-cards")==[]
        chosen=gate("--wait-card",receipt["id"])
        assert chosen[0]=="SELECTED" and json.loads(chosen[1])==localized[1]
        assert gate("--wait-card",receipt["id"])==["SKIP"]
        for _ in range(200):
            if not folder.exists():break
            time.sleep(.025)
        assert not folder.exists()
        assert gate("--card","--timed")==["SKIP"]
        simulate("打开协作卡片设置")
        assert gate()==gate("--card","--timed")==["SKIP"]
        language.unlink()
        # A delayed card reply can arrive bundled with a separate question.
        # Neither one is a new independent request, even after reinstallation.
        replies=[dict(questionItemId=json.dumps(["request_user_input_async",name,0]),answer=answer)
                 for name,answer in [("expired","review"),("other","offline")]]
        simulate("<send_user_message_question_reply>\n"+json.dumps(replies)+"\n</send_user_message_question_reply>")
        assert gate()==["SKIP"]
        for command in ("打开协作设置","打开协作卡片设置","打开写作设置"," ## 打开写作设置。 ",
                        "Open collaboration card settings","OPEN COLLABORATION CARD SETTINGS"):
            simulate(command)
            assert gate()==["SKIP"],command
        for request in ("为什么「打开写作设置」还会弹卡？","打开协作设置并修改模型",
                        "Explain 'Open collaboration card settings'"):
            simulate(request)
            assert gate()[0]=="SHOW",request
        simulate("test","queue")
        assert gate()==gate("--card","--timed")==["SKIP"]
        simulate("test")
        saved["scope"]["default"]=False
        api(saved)
        assert gate()==gate("--card","--timed")==["SKIP"]
    print("PASS install, authorization, save, reinstall, restart, routing, gate, scope")


    rules.write_text("legacy collaboration_card_gate.py",encoding="utf8")
    try: install(home)
    except SystemExit: pass
    else: raise AssertionError
    assert rules.read_text()=="legacy collaboration_card_gate.py"
    print("PASS legacy conflict protection")

    rules.write_bytes(b"\xff\xfe")
    try:install(home)
    except SystemExit:pass
    else:raise AssertionError
    assert rules.read_bytes()==b"\xff\xfe"
    print("PASS invalid encoding and sensitive input guard")

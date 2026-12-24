"""Exercise real generated process commands using isolated profiles and local stub data."""
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
import zipfile

from antigravity_fixture import Fixture, ROOT, TITLE, TITLE_EN, LOCAL
import host_setup
from install import install, replace
sys.path.insert(0,str(ROOT/"runtime/card-editor"))
import bridge
import client_hosts as hosts
import editor
import host_adapter as adapter
import host_turns as turns
import model_settings
import qwen_hook


class Hosts(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix="AO 工作 ' ")
        self.addCleanup(temp.cleanup)
        self.f=f=Fixture(temp.name)
        self.settings=Mock(return_value=True)
        self.browser=Mock(side_effect=AssertionError("Unexpected browser"))
        for stub in (patch.dict(os.environ,{**f.env,"CARD_AGENT_HOST":"ZCode"},clear=True),
                     patch.object(turns,"DB",f.editor/"host-turns.sqlite3"),
                     patch.object(editor,"CONFIG",f.options),patch.object(editor,"ROOT",f.editor),
                     patch.object(bridge,"ROOT",f.editor),patch.object(model_settings,"BASE",f.editor),
                     patch.object(editor.external,"FILE",f.options),
                     patch.object(bridge.providers,"detect",return_value={"external:sample":{"ok":True}})):
            stub.start()
            self.addCleanup(stub.stop)

    def event(self,**values):
        base=dict(hook_event_name="UserPromptSubmit",session_id="desktop_18",
                  cwd=str(self.f.work),prompt="An example prompt",message_id="host_100")
        return {**base,**values}

    def emit(self,client,event):
        return adapter.hook(client,event,"chat",self.settings,self.browser)

    def test_exact_names_and_role_conflicts(self):
        for key,agent in hosts.LABELS.items():
            self.assertEqual(hosts.identify(key),agent)
            self.assertEqual(hosts.identify(agent),agent)
            self.assertIsNone(hosts.identify(key+"-pretend"))
            self.assertEqual(list(model_settings.render(editor.defaults(),agent))[0]["label"],agent)
        for local in ("Antigravity","ZCode"):
            row=dict(label="Codex主导，"+local+" 独立复核",lead=LOCAL,execute=LOCAL,review=[local])
            rendered=list(model_settings.render([row],local))[0]
            self.assertEqual(rendered["label"],local+"主导，"+local+" CLI 独立复核")
            self.assertEqual(rendered["review"],[local])
        self.assertIsNone(hosts.identify("CodeBuddy"))
        self.assertEqual(hosts.identify("qwenwork"),"千问 Go")
        self.assertEqual(hosts.identify("doubao-work"),"豆包办公")

    def test_first_follow_scope_replays_expiry_and_no_prompt_logging(self):
        for key in sorted(hosts.NATIVE|{"qwen-go"}):
            event=self.event()
            instruction=self.emit(key,event)["hookSpecificOutput"]["additionalContext"]
            self.assertIn(TITLE,instruction)
            self.assertIn("client "+key+" menu",instruction)
            self.assertNotIn(event["prompt"],instruction)
            self.assertEqual(self.emit(key,event),{})
            turn=re.search("menu ([0-9a-f]{32})",instruction)[1]
            snap=bridge.menu(agent=hosts.LABELS[key],turn=turn)
            self.assertEqual(snap["cards"][0]["label"],hosts.LABELS[key])
            self.assertEqual(adapter.select(key,turn,2)["card"],2)
            with self.assertRaises(ValueError):adapter.select(key,turn,1)
            with self.assertRaises(ValueError):bridge.menu(agent="Antigravity",turn=turn)
            with self.assertRaises(ValueError):bridge.menu(agent=hosts.LABELS[key],turn=turn,card=1)
            self.emit(key,self.event(message_id="next"))
            with self.assertRaises(ValueError):bridge.menu(agent=hosts.LABELS[key],turn=turn)
        raw=turns.DB.read_bytes()
        for token in ("An example prompt","host_100","desktop_18",str(self.f.work)):
            self.assertNotIn(token.encode(),raw)
        self.f.data["scope"]=dict(default=True,triggers=dict(first=False,follow=True),threads={},folders={})
        self.f.save()
        self.assertFalse(self.emit("zcode",self.event(session_id="new",message_id="1")))
        self.assertTrue(self.emit("zcode",self.event(session_id="new",message_id="2")))
        self.f.data["scope"]["threads"][hosts.thread_id("zcode","new")]=False
        self.f.save()
        self.assertFalse(self.emit("zcode",self.event(session_id="new",message_id="3")))

    def test_reject_non_human_and_unrecognized_sources(self):
        for update in (dict(is_subagent=True),dict(agent_type="worker"),dict(source="script"),
                       dict(source="queue"),dict(source="steer"),dict(automation=True),dict(isAutomation=True),
                       dict(isQueued=True),dict(scheduled=True),dict(isSteer=True),dict(agent_id="unknown"),
                       dict(parent_session_id="unknown"),dict(is_background=True),dict(is_headless=True),
                       dict(is_interactive=False),dict(isRemote=True),dict(hook_event_name="SessionStart"),
                       dict(hook_event_name="Stop"),dict(session_id=None),dict(session_id=""),
                       dict(cwd="relative"),dict(prompt=""),dict(prompt=123),dict(event="SessionStart"),
                       dict(prompt="<send_user_message_question_reply>")):
            self.assertFalse(self.emit("workbuddy",self.event(**update)))
        with patch.dict(os.environ,ORCHESTRA_ROLE="review"):
            self.assertFalse(self.emit("zcode",self.event(prompt="打开协作设置")))
        with patch.dict(os.environ,ORCHESTRA_CHILD="1"):
            self.assertFalse(self.emit("zcode",self.event(prompt="打开协作设置")))
        self.assertTrue(self.emit("qwen-go",self.event(agent_type="main",agent_id="root")))
        self.settings.assert_not_called()
        self.browser.assert_not_called()

    def test_settings_command_is_exact_and_skips_disabled_cards(self):
        self.f.data["scope"]=dict(default=False,folders={},threads={})
        self.f.save()
        for client in sorted(hosts.NATIVE|{"qwen-go","dsh"}):
            self.assertEqual(adapter.present(client,self.event(prompt="请解释打开协作设置"),
                             "chat",self.settings,self.browser),{})
            for i,command in enumerate(("## 打开协作设置","打开写作设置","打开协作卡片设置",
                                        "Open collaboration card settings")):
                e=self.event(message_id=f"cmd_{i}",prompt=command)
                if client=="dsh":
                    self.assertTrue(adapter.present(client,e,"prepare",self.settings,self.browser)["opened"])
                else:
                    reply=self.emit(client,e)
                    self.assertIn(hosts.LABELS[client],reply["reason"])
                    self.assertTrue(reply.get("decision")=="block" or reply.get("continue") is False)
                    self.assertEqual(self.emit(client,e),{})
                self.settings.assert_called_once_with((hosts.thread_id(client,e["session_id"]),
                            adapter.card_scope.folder(e["cwd"])),hosts.LABELS[client])
                self.settings.reset_mock()
        self.browser.assert_not_called()

    def test_live_question_uses_the_saved_editor_language(self):
        language=self.f.editor/"language.txt"
        for i,(value,title) in enumerate((("en",TITLE_EN),("zh-CN",TITLE),("invalid",TITLE))):
            language.write_text(value,encoding="utf8")
            reply=self.emit("zcode",self.event(message_id=f"language_{i}"))
            self.assertIn(title,reply["hookSpecificOutput"]["additionalContext"])
        self.settings.assert_not_called()

    def test_windows_hook_keeps_unicode_arguments_without_a_shell_wrapper(self):
        launch=r"C:\Example\项目 ' & 组\agent-orchestra\launch.py"
        args=[r"C:\Python-3.13\python.exe","-I","-X","utf8",launch,"client","workbuddy","hook","chat"]
        cmd=host_setup.windows_hook(args)
        self.assertEqual(cmd,args[0]+' "-I" "-X" "utf8" "'+launch+'" "client" "workbuddy" "hook" "chat"')
        with patch.dict(os.environ,{"SystemRoot":r"C:\Windows"}):
            wrapped=host_setup.windows_hook([r"C:\Program Files\Python\python.exe",*args[1:]])
            self.assertIn("powershell.exe -NoProfile",wrapped)
            self.assertIn("项目 '' & 组",wrapped)
        for extra in ('%', chr(34), '$', '!', '^', chr(96)):
            with self.assertRaises(SystemExit):
                host_setup.windows_hook([args[0],launch+extra])

    def test_generated_shell_hooks_preserve_other_handlers_and_can_be_removed(self):
        f=self.f
        guard=f.home/".codex/AGENTS.md"
        guard.write_text("keep",encoding="utf8")
        original=f.options.read_bytes()
        for client,rel in host_setup.FILES.items():
            with self.subTest(client=client):
                path=f.home/rel
                path.parent.mkdir(parents=True,exist_ok=True)
                other={"hooks":[{"type":"command","command":"other"}]}
                events={"UserPromptSubmit":[other],"Stop":[other]}
                obj=dict(preference=42,hooks=dict(enabled=True,events=events) if client=="zcode" else events)
                path.write_text(json.dumps(obj),encoding="utf8")
                install(f.home/".codex",client=client)
                state=path.read_bytes()
                install(f.home/".codex",client=client)
                self.assertEqual(state,path.read_bytes())
                self.assertEqual(len(list(path.parent.glob(path.name+".before-orchestra-*"))),1)
                self.assertEqual(f.options.read_bytes(),original)
                self.assertEqual(guard.read_text(),"keep")
                data=json.loads(state)
                container=data["hooks"]
                if client=="zcode":container=container["events"]
                first,ours=container["UserPromptSubmit"]
                self.assertEqual(first,other)
                self.assertEqual(container["Stop"],[other])
                self.assertEqual(data["preference"],42)
                h=ours["hooks"][0]
                if client=="zcode":
                    self.assertEqual(h["type"],"process")
                    cmd=[h["command"],*h["args"]]
                elif os.name=="nt":
                    # cmd.exe /s /c expects a raw shell string, not CRT backslash-escaped argv.
                    cmd='"'+os.environ["COMSPEC"]+'" /d /s /c "'+h["command"]+'"'
                else:cmd=["/bin/sh","-c",h["command"]]
                # Isolate the credential backend again after updating program files.
                (f.editor/"vault.py").write_text("def CredRead(*a):raise FileNotFoundError\n",encoding="utf8")
                proc=subprocess.run(cmd,input=json.dumps(self.event()).encode(),env=f.env,cwd=f.work,
                                    capture_output=True,timeout=45,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                self.assertEqual(proc.returncode,0,proc.stderr[:200])
                context=json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"]
                self.assertIn(TITLE,context)
                install(f.home/".codex",client=client,mode="web")
                self.assertIn("web",path.read_text("utf8"))
                for i in range(2):host_setup.apply_edit(host_setup.edit(f.home/".codex",client,"remove"),replace)
                self.assertEqual(json.loads(path.read_bytes()),obj)

    def test_uninstall_only_restores_fields_created_by_our_installer(self):
        home=self.f.home
        def apply(client,mode):
            host_setup.apply_edit(host_setup.edit(home/".codex",client,mode),replace)
        for client in host_setup.FILES:
            path=home/host_setup.FILES[client]
            path.parent.mkdir(exist_ok=True,parents=True)
            for baseline in ({"theme":"dark"},{"hooks":{}},{"hooks":{"UserPromptSubmit":[]}}):
                with self.subTest(client=client,baseline=baseline):
                    path.write_text(json.dumps(baseline),encoding="utf8")
                    apply(client,"chat")
                    apply(client,"web")
                    apply(client,"remove")
                    self.assertEqual(json.loads(path.read_bytes()),baseline)
            path.write_text("{}",encoding="utf8")
            apply(client,"chat")
            data=json.loads(path.read_bytes())
            hooks=data["hooks"]["events"] if client=="zcode" else data["hooks"]
            hooks["Stop"]=[{"hooks":[{"type":"command","command":"keep-other-command"}]}]
            path.write_text(json.dumps(data),encoding="utf8")
            apply(client,"web")
            marker=home/".codex/agent-orchestra/hooks"/(client+".json")
            self.assertNotIn("keep-other-command",marker.read_text(encoding="utf8"))
            apply(client,"remove")
            del hooks["UserPromptSubmit"]
            self.assertEqual(json.loads(path.read_bytes()),data)

    def test_installed_launcher_single_and_multiple_arguments(self):
        f=self.f
        def run(*args):
            path=f.root/"bin/agent-orchestra"
            if os.name=="nt":
                cmd='"'+os.environ["COMSPEC"]+'" /d /s /c ""'+str(path)+'.cmd" '+" ".join(args)+'"'
            else:
                cmd=[path,*args]
            data=subprocess.run(cmd,env=f.env,cwd=f.work,input=json.dumps(self.event()).encode(),
                                capture_output=True,timeout=45,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            self.assertEqual(data.returncode,0,data.stderr[:150])
            return json.loads(data.stdout)
        self.assertEqual(run("usage"),[])
        hint=run("client","trae","hook","chat")["hookSpecificOutput"]["additionalContext"]
        key=re.search("menu ([0-9a-f]{32})",hint)[1]
        snapshot=run("client","trae","menu",key)
        self.assertEqual(snapshot["host"],"TRAE")
        self.assertIn("独立复核",snapshot["cards"][1]["label"])
        self.assertTrue(run("client","trae","send",key,"1","1")["local"])

    def test_decline_conflicts_invalid_json_and_disabled_hooks(self):
        home=self.f.home
        for client,bad in [("zcode",'{"hooks":{"enabled":false}}'),("qoder",'{"hooks":[] }'),
                           ("workbuddy",'{"hooks":{"UserPromptSubmit":[{"command":"agent-mode-card"}]}}'),
                           ("trae",'{"version":2}'),("trae-cn",'{"hooks":{},"hooks":{}}'),("qoder-cn",'[')]:
            path=home/host_setup.FILES[client]
            path.parent.mkdir(exist_ok=True,parents=True)
            path.write_text(bad)
            with self.assertRaises(SystemExit):install(home/".codex",client=client)
            self.assertEqual(path.read_text(),bad)

    def test_dsh_installable_bundle_matches_plugin(self):
        f=self.f
        install(f.home/".codex",client="dsh")
        path=f.root/"hosts/dsh/agent-orchestra-dsh.tgz"
        first=path.read_bytes()
        install(f.home/".codex",client="dsh")
        self.assertEqual(first,path.read_bytes())
        with tarfile.open(path,mode="r:gz") as bundle:
            self.assertEqual(sorted(bundle.getnames()),[
                "package/cordis.patch.yml","package/index.js","package/package.json"])
            for entry in bundle:
                self.assertTrue(entry.isfile() and not entry.uname and not entry.gname)
                data=bundle.extractfile(entry).read()
                self.assertEqual(data,(ROOT/"runtime/dsh"/Path(entry.name).name).read_bytes())
                self.assertNotIn(str(f.home).encode(),data)

    def test_skill_packages_and_manual_entry(self):
        f=self.f
        for client in ("doubao","doubao-office","qwen-go","workbuddy"):
            install(f.home/".codex",client=client)
            folder=f.root/"hosts"/client
            for path in folder.glob("*.zip"):
                with zipfile.ZipFile(path) as z:
                    self.assertIsNone(z.testzip())
                    for file in z.namelist():
                        raw=z.read(file)
                        self.assertNotIn(str(f.home).encode(),raw)
                        if file.endswith(".json"):json.loads(raw)
                        if file.endswith("SKILL.md"):
                            self.assertIn(("client "+client+" settings").encode(),raw)
                            self.assertIn(("client "+client+" card").encode(),raw)
                            self.assertTrue(raw.startswith(b"---\n"))
            with patch("picker.choose",side_effect=lambda s,**kw:s["cards"][1]):
                choice=adapter.present(client,self.event(),"manual",self.settings,self.browser)
                self.assertIn("第 2 项",choice["instruction"])
                self.assertTrue(choice["label"].startswith(hosts.LABELS[client]))
                self.assertEqual(bridge.menu(turn=choice["turn"],agent=hosts.LABELS[client])["host"],hosts.LABELS[client])

    def test_authenticated_qwen_enterprise_http(self):
        config=self.f.home/"private"
        path,key=qwen_hook.configure(config,17842)
        self.assertEqual(qwen_hook.configure(config,17842),(path,key))
        self.assertIn("127.0.0.1",path.read_text("utf8"))
        with qwen_hook.Receiver(0,key,self.settings,self.browser) as server:
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            def call(event,auth=key,**headers):
                c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=10)
                try:
                    c.request("POST",qwen_hook.ROUTE,json.dumps(event),dict(Authorization=auth,**headers))
                    r=c.getresponse()
                    return r.status,r.read()
                finally:c.close()
            try:
                self.assertEqual(call(self.event(),auth="")[0],403)
                self.assertEqual(call(self.event(),Origin="http://example.invalid")[0],403)
                self.assertEqual(call(self.event(hook_event_name="Other"))[0],400)
                status,body=call(self.event())
                self.assertEqual(status,200)
                self.assertIn(TITLE,json.loads(body)["hookSpecificOutput"]["additionalContext"])
                self.assertNotIn(key.encode(),body)
                self.assertEqual(json.loads(call(self.event(message_id="cmd",prompt="打开协作设置"))[1])["decision"],"block")
            finally:
                server.shutdown()
                worker.join(3)


if __name__=="__main__":unittest.main()

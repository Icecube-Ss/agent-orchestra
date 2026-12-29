"""Antigravity event and MCP tests. No real account, desktop or external task."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
import uuid

from antigravity_fixture import Fixture, LOCAL, ROOT, TITLE
from install import install
sys.path.insert(0,str(ROOT/"runtime/card-editor"))
import antigravity_host as ag
import bridge
import editor
import model_settings


def instruction(result):
    return result["injectSteps"][0]["systemMessage"]["systemMessage"]


def turn(result):
    return re.search(r'"turn":"([a-f0-9]{32})"',instruction(result))[1]


class Antigravity(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory(prefix="Orchestra 中 ")
        self.addCleanup(directory.cleanup)
        self.f=f=Fixture(directory.name)
        self.settings=Mock(return_value=True)
        self.browser=Mock(side_effect=AssertionError("Unexpected browser"))
        self.db=f.editor/"antigravity.sqlite3"
        for stub in (
            patch.dict(os.environ,{**f.env,"CARD_AGENT_HOST":"Antigravity"},clear=True),
            patch.object(ag.turns,"DB",self.db),
            patch.object(editor,"CONFIG",f.options),
            patch.object(editor,"ROOT",f.editor),
            patch.object(model_settings,"BASE",f.editor),
            patch.object(bridge,"ROOT",f.editor),
            patch.object(editor.external,"FILE",f.options),
            patch.object(bridge.providers,"detect",return_value={"external:sample":{"ok":True}}),
        ):
            stub.start()
            self.addCleanup(stub.stop)

    def handle(self,event,mode="chat"):
        return ag.handle(event,mode,self.settings,self.browser)

    def test_lead_review_is_local_or_separately_confirmed(self):
        f = self.f
        row = f.data["rows"][1]
        row.update(label="Two roles", lead=LOCAL, execute="external:sample", review=[])
        f.save()
        first = self.handle(f.event())
        self.assertIn("lead_review", instruction(first))
        snapshot = bridge.menu(turn=turn(first))
        card = snapshot["cards"][1]
        self.assertIn("主导方复核", card["label"])
        self.assertEqual(card["steps"][2]["display"], "Antigravity")
        args = dict(revision=snapshot["revision"], card=2, step=3, text="Example result", turn=turn(first))
        with patch.object(bridge, "invoke") as invoke:
            with self.assertRaises(ValueError):
                bridge.send_step(args, self.fail)
            invoke.assert_not_called()
            invoke.return_value = dict(service="external:sample", response="Actual execution result")
            executed = bridge.send_step(dict(args, step=2), lambda _:True)
            pending = executed["lead_review"]
            self.assertEqual(pending["status"], "pending")
            self.assertEqual(pending["reviewer"], "Antigravity")
            self.assertEqual(executed["response"], "Actual execution result")
            report = dict(ref=pending["ref"], verdict="changes_requested")
            with self.assertRaises(ValueError):
                bridge.send_step(dict(args, text=json.dumps(report)), self.fail)
            report["evidence"] = "The required totals are absent."
            args["text"] = json.dumps(report)
            outcome = bridge.send_step(args, self.fail)
            self.assertEqual(outcome["lead_review"], dict(status="completed", reviewer="Antigravity",
                             verdict="changes_requested", evidence=report["evidence"]))
            with self.assertRaises(ValueError):
                bridge.send_step(args, self.fail)
            invoke.assert_called_once()
            invoke.reset_mock()
            row.update(lead="external:sample", execute=LOCAL)
            f.save()
            with self.assertRaises(ValueError):
                bridge.send_step(args, self.fail)
            second = bridge.menu()
            self.assertIn("额外调用", second["cards"][1]["label"])
            def handoff():
                plan = dict(revision=second["revision"], card=2, step=1, text="Plan only")
                invoke.return_value = dict(service="external:sample", response="Check totals")
                planned = bridge.send_step(plan, lambda _:True)["lead_review"]
                active = bridge.send_step(dict(plan, step=2, text=planned["ref"]), self.fail)["lead_review"]
                self.assertEqual(active["status"], "awaiting_execution")
                report = dict(ref=active["ref"], status="success", criteria="Sum", result="2 + 3 = 5")
                return dict(plan, step=3, text=json.dumps(report))

            args = handoff()
            invoke.reset_mock()
            self.assertEqual(bridge.send_step(args, lambda _:False)["lead_review"]["status"], "cancelled")
            with self.assertRaises(ValueError):
                bridge.send_step(args, lambda _:True)
            invoke.assert_not_called()
            args = handoff()
            invoke.reset_mock()
            invoke.return_value = dict(service="external:sample", response="OK")
            self.assertEqual(bridge.send_step(args, lambda _:True)["lead_review"]["status"], "incomplete")
            part, prompt = invoke.call_args.args
            self.assertEqual(part, second["cards"][1]["steps"][2])
            self.assertIn("只读复核", prompt)
            self.assertIn("2 + 3 = 5", prompt)
            self.assertNotIn(json.loads(args["text"])["ref"], prompt)
            args = handoff()
            invoke.return_value = dict(service="external:other", response=json.dumps(
                dict(verdict="pass", evidence="Looks correct to another service.")))
            self.assertEqual(bridge.send_step(args, lambda _:True)["lead_review"]["status"], "incomplete")
            args = handoff()
            invoke.reset_mock()
            with patch("lead_review.time.time", return_value=time.time()+3601):
                with self.assertRaisesRegex(ValueError, "expired"):
                    bridge.send_step(args, self.fail)
            invoke.assert_not_called()
        row["skip_lead_review"] = True
        f.save()
        self.assertEqual(len(bridge.menu()["cards"][1]["steps"]), 2)
        for bad in (dict(row, skip_lead_review="true"), dict(row, lead_review=True),
                    dict(row, review=["external:sample"])):
            with self.assertRaises(ValueError):
                editor.validate(editor.defaults()+[bad])

    def test_install_opt_in_conflicts_and_coexistence(self):
        f=self.f
        path=f.home/".codex/AGENTS.md"
        self.assertFalse(path.exists())
        settings=f.options.read_bytes()
        path.write_bytes(b"User rules\n")
        install(path.parent,antigravity="web")
        self.assertEqual(path.read_bytes(),b"User rules\n")
        self.assertEqual(settings,f.options.read_bytes())
        original={name.name:name.read_bytes() for name in f.plugin.iterdir()}
        install(path.parent,antigravity="web")
        self.assertEqual(original,{name.name:name.read_bytes() for name in f.plugin.iterdir()})
        install(path.parent)
        instructions=path.read_bytes()
        self.assertIn(b"collaboration_card_gate",instructions)
        install(path.parent,antigravity="chat")
        self.assertEqual(instructions,path.read_bytes())
        self.assertFalse((f.root/"standalone").exists())
        self.assertFalse((f.plugin.parent.parent/"mcp_config.json").exists())
        self.assertFalse((f.plugin.parent.parent/"hooks.json").exists())
        (f.plugin/".managed").write_bytes(b"another plugin")
        with self.assertRaises(SystemExit):install(path.parent,antigravity="web")
        self.assertEqual(settings,f.options.read_bytes())

    def test_labels_are_presentation_only(self):
        self.assertEqual(model_settings.host(),"Antigravity")
        row=dict(label="Codex主导，Antigravity 复核",lead=LOCAL,execute=LOCAL,review=["Antigravity"])
        with patch.dict(os.environ,CARD_AGENT_HOST="ANTIGRAVITY-CLIENT",CODEX_THREAD_ID=self.f.thread):
            shown=next(model_settings.render([row]))
            self.assertEqual(shown["label"],"Antigravity主导，Antigravity CLI 复核")
            self.assertEqual(shown["lead"],LOCAL)
            self.assertEqual(shown["review"],["Antigravity"])
        with patch.dict(os.environ,CARD_AGENT_HOST="Codex"):
            self.assertEqual(row,next(model_settings.render([row])))
        with patch.dict(os.environ,CARD_AGENT_HOST="antigravity-client-unknown"):
            self.assertEqual(model_settings.host(),LOCAL)
        self.assertEqual(model_settings.display("Antigravity","Antigravity"),"Antigravity CLI")

    def test_settings_shortcuts_bypass_all_card_rules(self):
        f=self.f
        f.data["rows"]=f.data["rows"][:1]
        f.data["scope"]=dict(default=False,folders={},threads={},triggers=dict(first=False,follow=False))
        f.save()
        commands=("打开协作设置"," ## 打开协作设置 ","打开协作卡片设置","打开写作设置",
                  "Open collaboration card settings")
        for i,prompt in enumerate(commands):
            event=f.event(prompt,pos=i+1)
            result=self.handle(event)
            self.assertEqual(result["terminationBehavior"],"terminate")
            self.assertNotIn("http",str(result))
            self.assertNotIn("ask_question",str(result))
            self.handle(event)
            self.assertEqual(self.settings.call_count,i+1)
        self.assertEqual(self.handle(f.event("请解释「打开协作设置」",pos=len(commands)+1)),{})
        self.assertEqual(self.settings.call_count,len(commands))
        self.settings.side_effect=OSError("private text")
        out=self.handle(f.event("打开协作卡片设置",pos=len(commands)+2))
        self.assertEqual(out["terminationBehavior"],"terminate")
        self.assertNotIn("private text",str(out))
        self.assertIn("agent-orchestra settings",str(out))
        self.browser.assert_not_called()

    def test_source_and_subagent_guards(self):
        f=self.f
        for override in [dict(rootConversationId=str(uuid.uuid4())),dict(rootConversationId=None),
                         dict(hookEventName="PreToolUse"),dict(transcriptPath=""),dict(app="antigravity-cli"),
                         dict(cwd="relative"),dict(source="queue"),dict(source="automation"),
                         dict(isAutomation=True),dict(isRemote=True),dict(isSubagent=True),
                         dict(isAutoContinue=True),dict(isQueued=True),dict(isScheduled=True),
                         dict(isHeadless=True),dict(isBackground=True),dict(app="unrecognized"),
                         dict(num=1),dict(num=False),dict(pos=-1),dict(pos="wrong")]:
            with self.subTest(override=override):
                self.assertEqual(self.handle(f.event("打开协作设置",**override)),{})
        for key in ("ORCHESTRA_AGY_CHILD","ORCHESTRA_CHILD","ORCHESTRA_ROLE","SSH_CONNECTION","SSH_TTY"):
            with patch.dict(os.environ,{key:"1"}):
                self.assertEqual(self.handle(f.event("打开协作设置")),{})
        self.settings.assert_not_called()
        with patch.dict(os.environ,ORCHESTRA_AGY_TUI="1"):
            self.assertIn("ask_question",instruction(self.handle(f.event(app="antigravity-cli"))))

    def test_concurrent_duplicate_and_idle_followup(self):
        f=self.f
        initial=f.event("Private text not retained",app="antigravity-ide")
        with ThreadPoolExecutor(4) as workers:
            attempts=list(workers.map(lambda _:self.handle(initial),range(4)))
        self.assertEqual(sum(map(bool,attempts)),1)
        first=next(x for x in attempts if x)
        self.assertIn(TITLE,instruction(first))
        self.assertNotIn("Private text",instruction(first))
        self.assertNotIn("Sample",instruction(first))
        self.assertNotIn(b"Private text",self.db.read_bytes())
        self.assertNotIn(f.thread.encode(),self.db.read_bytes())
        self.assertNotIn(str(f.work).encode(),self.db.read_bytes())
        self.assertEqual(self.handle(f.event(pos=3,num=1)),{})
        self.handle(f.event(hookEventName="Stop",fullyIdle=False))
        self.assertEqual(self.handle(f.event(pos=4,num=2)),{})
        self.handle(f.event(hookEventName="Stop",fullyIdle=True))
        with self.assertRaises(ValueError):bridge.menu(turn=turn(first))
        second=self.handle(f.event("Private text not retained",pos=7,num=3))
        self.assertNotEqual(turn(first),turn(second))
        with self.assertRaises(ValueError):bridge.menu(turn=turn(first))
        with patch.object(ag.turns.time,"time",return_value=2**34):
            with self.assertRaises(ValueError):bridge.menu(turn=turn(second))

    def test_scope_timing_and_revalidation(self):
        f=self.f
        f.data["scope"]=dict(default=True,folders={str(f.work):False},threads={},triggers=dict(first=False))
        f.save()
        self.handle(f.event(hookEventName="SessionStart"))
        self.assertEqual(self.handle(f.event(pos=4)),{})
        self.assertEqual(self.handle(f.event(pos=8)),{})
        f.data["scope"]["threads"]={f.thread:True}
        f.save()
        result=self.handle(f.event(pos=12))
        snapshot=bridge.menu(turn=turn(result))
        self.assertEqual(len(snapshot["cards"]),2)
        self.assertEqual(snapshot["host"],"Antigravity")
        self.assertEqual(snapshot["cards"][0]["label"],"Antigravity")
        self.assertTrue(snapshot["cards"][1]["label"].startswith("Antigravity"))
        self.assertEqual(snapshot["cards"][1]["steps"][0]["service"],LOCAL)
        self.assertEqual(snapshot["cards"][1]["steps"][0]["display"],"Antigravity")
        self.assertEqual(bridge.send_step(dict(turn=turn(result),revision=snapshot["revision"],
                             card=2,step=1,text="sample"),lambda _:False),dict(local=True,role="both"))
        f.data["rows"][1]["label"]="Changed"
        f.save()
        with self.assertRaises(ValueError):bridge.menu(turn=turn(result))
        f.data["scope"]["triggers"]["follow"]=False
        f.save()
        self.assertEqual(self.handle(f.event(pos=13)),{})
        f.data["scope"]["triggers"]["follow"]=True
        f.data["rows"][1]["enabled"]=False
        f.save()
        self.assertEqual(self.handle(f.event(pos=14)),{})

    def test_web_cancel_stays_local(self):
        self.browser.side_effect=None
        self.browser.return_value=False
        with patch.object(bridge,"invoke") as send:
            result=self.handle(self.f.event(),"web")
            self.assertIn("不外发",instruction(result))
            self.assertNotIn("turn",instruction(result))
            self.assertEqual(self.browser.call_count,1)
            send.assert_not_called()

    def test_installed_antigravity_lead_review_of_cli_result(self):
        """The installed hook and MCP server talk to a disposable read-only CLI stand-in."""
        f = self.f
        f.data["rows"][1].update(lead=LOCAL, execute="Codex CLI", review=[], label="Pair")
        f.data["enabled"] = ["Codex CLI"]
        f.save()
        fake = f.home / "codex"
        script = """import os,sys
from pathlib import Path
if sys.argv[1:] == ['login','status']:
    print('Logged in using ChatGPT')
else:
    assert sys.argv[1]=='exec' and sys.argv[sys.argv.index('--sandbox')+1]=='read-only'
    assert os.environ['ORCHESTRA_ROLE']=='execute' and b'2+3' in sys.stdin.buffer.read()
    Path(sys.argv[sys.argv.index('-o')+1]).write_text('2+3 = 6',encoding='utf8')
"""
        if os.name == "nt":
            fake.with_suffix(".py").write_text(script,encoding="utf8")
            fake.with_suffix(".cmd").write_text('@echo off\n"'+sys.executable+'" -B "%~dp0codex.py" %*\n',encoding="utf8")
        else:
            fake.write_text("#!"+sys.executable+"\n"+script,encoding="utf8")
            fake.chmod(0o700)
        f.env["PATH"] = str(f.home)
        first = f.hook(f.event())
        tid = turn(first)
        with subprocess.Popen(f.mcp(),env=f.env,cwd=f.plugin,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as proc:
            timer=threading.Timer(30,proc.kill)
            timer.start()
            def send(**fields):
                proc.stdin.write(json.dumps(dict(jsonrpc="2.0", **fields)).encode()+b"\n")
                proc.stdin.flush()
            def read():
                return json.loads(proc.stdout.readline())
            def call(i,name,**fields):
                send(id=i,method="tools/call",params=dict(name=name,arguments=dict(turn=tid,**fields)))
                reply=read()
                if reply.get("method")=="elicitation/create":
                    self.assertEqual(i,4)
                    self.assertIn("Codex CLI",reply["params"]["message"])
                    send(id=reply["id"],result=dict(action="accept",content=dict(send=True)))
                    reply=read()
                self.assertFalse(reply["result"].get("isError"),reply)
                return json.loads(reply["result"]["content"][0]["text"])
            try:
                send(id=1,method="initialize",params=dict(capabilities=dict(elicitation={})))
                self.assertIn("tools",read()["result"]["capabilities"])
                send(method="notifications/initialized")
                menu=call(2,"orchestra_menu")
                args=dict(revision=menu["revision"],card=2)
                self.assertEqual(call(3,"orchestra_step",step=1,text="Check sum",**args)["role"],"lead")
                output=call(4,"orchestra_step",step=2,text="2+3",**args)
                self.assertEqual(output["response"],"2+3 = 6")
                pending=output["lead_review"]
                self.assertEqual((pending["status"],pending["reviewer"]),("pending","Antigravity"))
                verdict=dict(ref=pending["ref"],verdict="changes_requested",evidence="2+3 is 5, not 6.")
                done=call(5,"orchestra_step",step=3,text=json.dumps(verdict),**args)["lead_review"]
                self.assertEqual((done["reviewer"],done["verdict"]),("Antigravity","changes_requested"))
            finally:
                proc.stdin.close()
                proc.wait(timeout=8)
                timer.cancel()

    def test_installed_plugin_shell_and_mcp(self):
        f=self.f
        f.data["scope"]=dict(default=False,folders={str(f.work):True},threads={})
        f.save()
        self.assertEqual(f.hook(f.event(hookEventName="SessionStart")),{})
        first=f.hook(f.event())
        self.assertIn("ask_question",instruction(first))
        self.assertEqual(f.hook(f.event()),{})
        self.assertEqual(f.hook(f.event(pos=3,num=2)),{})
        client=f.mcp()[:-1] # Exercise SDK-style auto-detection without the explicit host flag.
        with subprocess.Popen(client,env=f.env,cwd=f.plugin,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
            timer=threading.Timer(25,proc.kill)
            timer.start()
            def rpc(method,params,rid=None):
                request=dict(jsonrpc="2.0",method=method,params=params)
                if rid is not None:request["id"]=rid
                proc.stdin.write(json.dumps(request).encode()+b"\n")
                proc.stdin.flush()
                if rid is not None:return json.loads(proc.stdout.readline())["result"]
            try:
                rpc("initialize",dict(clientInfo=dict(name="antigravity-client"),capabilities={}),1)
                rpc("notifications/initialized",{})
                params=dict(name="orchestra_menu",arguments=dict(turn=turn(first)))
                local=rpc("tools/call",dict(name="orchestra_menu",arguments={}),2)
                self.assertEqual(len(json.loads(local["content"][0]["text"])["cards"]),1)
                snapshot=json.loads(rpc("tools/call",params,3)["content"][0]["text"])
                self.assertEqual(snapshot["host"],"Antigravity")
                self.assertEqual(len(snapshot["cards"]),2)
                self.assertEqual(f.hook(f.event(hookEventName="Stop",fullyIdle=True)),{})
                self.assertTrue(rpc("tools/call",params,4)["isError"])
            finally:
                proc.stdin.close()
                proc.wait(timeout=8)
                timer.cancel()


if __name__=="__main__":
    unittest.main()

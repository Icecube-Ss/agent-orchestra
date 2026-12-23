"""Isolated runtime tests. No API accounts, desktop windows or external requests."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"runtime/card-editor")]
import bridge
import editor
import external
from install import install
from orchestra_core import HOST
import usage


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.server.paths.append(self.path)
        self.rfile.read(int(self.headers["Content-Length"]))
        body = {
            "/v1/chat/completions": dict(choices=[{"message":{"content":"response"}}], usage=dict(total_tokens=17)),
            "/v1/messages": dict(content=[{"text":"response"}],usage=dict(input_tokens=3,output_tokens=2,cache_read_input_tokens=11)),
            "/v1/models/demo:generateContent": dict(candidates=[{"content":{"parts":[{"text":"response"}]}}],
                                                   usageMetadata=dict(totalTokenCount=13)),
        }.get(self.path)
        self.send_response(200 if body else 400)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())


class Runtime(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="Orchestra 中 ")
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.launch=install(self.home/".codex",standalone=True)
        self.cfg=self.launch.parent/"card-editor/options.json"
        self.env=dict(os.environ,HOME=tmp.name,USERPROFILE=tmp.name,CODEX_HOME=str(self.home/".codex"),
                      PATH=str(Path(sys.executable).parent))
        self.cmd=[sys.executable,"-B","-X","utf8",str(self.launch)]
        self.db=self.cfg.with_name("usage.sqlite3")
        mock=patch.object(usage,"DB",self.db)
        mock.start()
        self.addCleanup(mock.stop)

    def run_cli(self,*args,data=b"",success=True):
        result=subprocess.run(self.cmd+list(args),input=data,capture_output=True,env=self.env,timeout=30)
        self.assertEqual(result.returncode==0,success,result.stderr[:300])
        if success:return result.stdout

    def stub(self):
        server=HTTPServer(("127.0.0.1",0),Stub)
        server.paths=[]
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.url=f"http://127.0.0.1:{server.server_port}/v1"
        return server

    def test_install_standalone_and_entry(self):
        self.assertFalse((self.home/".codex/AGENTS.md").exists())
        self.assertEqual(json.loads(self.run_cli("usage")),[])
        self.run_cli("choose",data=b"2\n",success=False)
        if os.name!="nt":
            env=dict(self.env,PATH=os.environ["PATH"])
            subprocess.run([sys.executable,"-B",str(ROOT/"install.py"),"--standalone"],env=env,
                           check=True,capture_output=True,timeout=30)
            link=self.home/".local/bin/agent-orchestra"
            self.assertTrue(link.is_symlink())
            self.assertEqual(json.loads(subprocess.check_output([link,"usage"],env=env)),[])
            self.assertFalse((self.home/".codex/AGENTS.md").exists())

    def test_import_and_rollback(self):
        before=self.cfg.read_bytes()
        source=self.home/"old.json"
        raw=json.loads(before)
        raw["rows"].append(dict(label="private label",lead=HOST,execute=HOST,review=["ZCode"],enabled=True))
        raw["enabled"]=["ZCode"]
        raw["scope"]=dict(default=False,folders={"private":True},threads={})
        source.write_text(json.dumps(raw))
        self.assertEqual(json.loads(self.run_cli("import-plan",source))["cards"],2)
        self.assertEqual(self.cfg.read_bytes(),before)
        result=json.loads(self.run_cli("import-plan",source,"--apply"))
        saved=json.loads(self.cfg.read_bytes())
        self.assertEqual(saved["enabled"],[])
        self.assertEqual(saved["rows"][1]["review"],["ZCode"])
        self.assertNotIn("private",str(saved))
        self.run_cli("import-plan",source,"--apply",success=False)
        self.run_cli("rollback","bad",success=False)
        self.run_cli("rollback",result["revision"])
        self.assertEqual(self.cfg.read_bytes(),before)
        self.assertEqual(json.loads(source.read_bytes()),raw)

    def test_credential_backend(self):
        if os.name=="nt":
            import vault,win32cred
            self.assertIs(vault.CredRead,win32cred.CredRead)
            return
        import vault
        with patch.object(vault,"backend") as store:
            fake=store.return_value
            vault.CredWrite(dict(TargetName="demo",UserName="model",CredentialBlob="dummy"),0)
            fake.get_password.return_value=fake.set_password.call_args.args[2]
            actual=vault.CredRead("demo",1)
            self.assertEqual(actual["CredentialBlob"].decode("utf-16le"),"dummy")
            self.assertEqual(actual["UserName"],"model")
            vault.CredDelete("demo",1,0)
            fake.delete_password.assert_called_once_with("AgentOrchestra","demo")
            store.side_effect=OSError()
            with self.assertRaises(OSError):vault.CredWrite(dict(TargetName="demo",CredentialBlob="dummy"),0)

    def test_protocols_and_clear(self):
        server=self.stub()
        for protocol in ("chat","messages","gemini"):
            self.assertEqual(external.call(dict(protocol=protocol,model="demo",url=self.url,id="demo"),"","private body"),"response")
        with self.assertRaises(ValueError):
            external.call(dict(protocol="chat",model="demo",url=self.url+"/bad",id="demo"),"","test")
        self.assertEqual(len(server.paths),4)
        row=usage.summary()[0]
        self.assertEqual((row["reported"],row["calls"],row["tokens"],row["failures"]),(3,4,46,1))
        self.assertNotIn(b"private body",self.db.read_bytes())
        self.run_cli("usage","--clear",data=b"CLEAR\n",success=False)
        self.assertEqual(usage.summary()[0]["calls"],4)
        usage.summary(clear=True)
        self.assertEqual(usage.summary(),[])

    def test_only_manual_usage_checks_extend_editor_session(self):
        from types import SimpleNamespace
        handler=object.__new__(editor.Handler)
        handler.path="/usage"
        handler.server=SimpleNamespace(last=0, key=uuid.uuid4().hex)
        handler.headers={"X-Usage-Poll":"1"}
        handler.reply=lambda data,code=200:(code,data)
        self.assertEqual(handler.api(False)[0],403)
        self.assertEqual(handler.server.last,0)
        handler.headers["X-Session"]=handler.server.key
        self.assertEqual(handler.api(False),(200,[]))
        self.assertEqual(handler.server.last,0)
        del handler.headers["X-Usage-Poll"]
        self.assertEqual(handler.api(False),(200,[]))
        self.assertGreater(handler.server.last,0)
        self.assertFalse(self.db.exists())

    def test_counts_and_dedup(self):
        for value in (None,True,-9,"12",2.5):
            self.assertIsNone(usage.count(dict(usage=dict(total_tokens=value))))
        event=usage.codex_events(b'{}\n{"type":"turn.completed","usage":{"input_tokens":5,"output_tokens":3,"cached_input_tokens":4}}')
        self.assertEqual(usage.count(event),8)
        raw=b'{"type":"turn.completed","usage":{"total_tokens":6}}\n'
        self.assertEqual(usage.count(usage.codex_events(raw*2)),12)
        attempt=str(uuid.uuid4())
        for _ in range(2):usage.record("ZCode","demo",{},True,attempt)
        self.assertIsNone(usage.summary()[0]["tokens"])
        usage.record("ZCode","demo",dict(usage=dict(total_tokens=0)),True)
        self.assertEqual(usage.summary()[0]["tokens"],0)
        self.assertEqual(usage.summary()[0]["calls"],2)

    def test_guard(self):
        snapshot=dict(revision="v",cards=[dict(steps=[dict(role="review",service="ZCode",policy="inherit")])])
        params=dict(revision="v",card=1,step=1,text="sample")
        with patch.object(bridge,"menu",return_value=snapshot) as menu,patch.object(bridge,"invoke") as send:
            self.assertEqual(bridge.send_step(params,lambda _:False),{"cancelled":True})
            with self.assertRaises(ValueError):bridge.send_step(dict(params,text="Bearer "+"x"*40),lambda _:True)
            with self.assertRaises(ValueError):bridge.send_step(dict(params,card=0),lambda _:True)
            with patch.object(bridge.time,"monotonic",side_effect=[0,61]):
                self.assertTrue(bridge.send_step(params,lambda _:True)["cancelled"])
            menu.side_effect=[snapshot,dict(snapshot,revision="new")]
            with self.assertRaises(ValueError):bridge.send_step(params,lambda _:True)
            send.assert_not_called()
        with patch.dict(os.environ,{"OTHER_SECRET":"test","OPENAI_API_KEY":"test"}):
            self.assertNotIn("OTHER_SECRET",bridge.child_env(snapshot["cards"][0]["steps"][0]))
            self.assertNotIn("OPENAI_API_KEY",bridge.child_env(snapshot["cards"][0]["steps"][0]))

    def test_web_picker(self):
        from urllib.request import Request, urlopen
        from urllib.error import HTTPError
        data=json.loads(self.cfg.read_bytes())
        data["rows"].append(dict(label="Second",lead=HOST,execute=HOST,review=[],enabled=True))
        self.cfg.write_text(json.dumps(data))
        with subprocess.Popen(self.cmd+["web"],env=self.env,stdout=subprocess.PIPE) as proc:
            try:
                url,key=proc.stdout.readline().decode().strip().split("#")
                headers={"Origin":url.rstrip("/"),"X-Selection":key}
                self.assertIn(b"X-Selection",urlopen(url,timeout=5).read())
                with self.assertRaises(HTTPError):
                    urlopen(Request(url+"select",b"2",{"Origin":url.rstrip("/")}),timeout=5)
                menu=json.load(urlopen(Request(url+"menu",b"0",headers),timeout=20))
                self.assertEqual(len(menu["cards"]),2)
                result=json.load(urlopen(Request(url+"select",b"2",headers),timeout=20))
                self.assertEqual(result["label"],"Second")
                self.assertEqual(json.loads(proc.communicate(timeout=8)[0])["card"],2)
            finally:
                if proc.poll() is None:proc.kill()

    def test_mcp_stubs(self):
        server=self.stub()
        data=json.loads(self.cfg.read_bytes())
        who="external:demo"
        data["directory"]=dict(items={who:dict(id="demo",name="Demo",model="demo",url=self.url,protocol="chat")})
        data["rows"].append(dict(label="review",lead=HOST,execute=HOST,review=[who],enabled=True))
        data["enabled"]=[who]
        self.cfg.write_text(json.dumps(data))
        for support in (False,True):
            with subprocess.Popen(self.cmd+["mcp"],env=self.env,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
                timer=threading.Timer(30,proc.kill)
                timer.start()
                def send(**msg):
                    proc.stdin.write(json.dumps(dict(jsonrpc="2.0",**msg)).encode()+b"\n")
                    proc.stdin.flush()
                def read():
                    return json.loads(proc.stdout.readline())
                try:
                    send(id=1,method="initialize",params=dict(capabilities={"elicitation":{}} if support else {}))
                    self.assertIn("tools",read()["result"]["capabilities"])
                    send(method="notifications/initialized")
                    send(id=2,method="tools/list")
                    self.assertEqual(len(read()["result"]["tools"]),2)
                    send(id=3,method="tools/call",params=dict(name="orchestra_menu"))
                    snapshot=json.loads(read()["result"]["content"][0]["text"])
                    self.assertEqual(len(snapshot["cards"]),2)
                    for i,accept in enumerate((False,True)):
                        send(id=4+i,method="tools/call",params=dict(name="orchestra_step",arguments=dict(
                            card=2,step=2,revision=snapshot["revision"],text="test")))
                        if support:
                            ask=read()
                            self.assertEqual(ask["method"],"elicitation/create")
                            for _ in range(2):
                                send(id=ask["id"],result=dict(action="accept" if accept else "decline",content=dict(send=True)))
                        answer=json.loads(read()["result"]["content"][0]["text"])
                        if support and accept:self.assertEqual(answer["response"],"response")
                        else:self.assertTrue(answer["cancelled"])
                finally:
                    proc.stdin.close()
                    proc.wait(timeout=10)
                    timer.cancel()
        self.assertEqual(len(server.paths),1)
        self.assertEqual(usage.summary()[0]["tokens"],17)

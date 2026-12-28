"""Accounting from client entry points to the local dashboard. Only temporary profiles."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from antigravity_fixture import Fixture, ROOT

sys.path.insert(0, str(ROOT/"runtime/card-editor"))
import client_hosts
import direct
import external
import model_settings
import providers
import task_input
import usage
import vault


def reply(**kwargs):
    return SimpleNamespace(stdout=json.dumps(kwargs).encode(), stderr=b"", returncode=0)


class Metering(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.db = self.home/"usage.sqlite3"
        self.use(patch.object(usage, "DB", self.db))
        self.use(patch.dict(os.environ, {"HOME":temp.name, "USERPROFILE":temp.name}, clear=True))

    def use(self, stub):
        value = stub.start()
        self.addCleanup(stub.stop)
        return value

    def adapter(self, name):
        # Isolate even the adapters' __file__-relative model preferences.
        file = self.home/"adapters"/name/"scripts/invoke.py"
        file.parent.mkdir(parents=True)
        file.write_bytes((ROOT/"runtime"/file.relative_to(self.home)).read_bytes())
        spec = spec_from_file_location(name, file)
        module = module_from_spec(spec)
        previous = sys.path[:]
        try:
            spec.loader.exec_module(module)
        finally:
            sys.path[:] = previous
        return module

    def test_usage_schemas_count_cached_and_reasoning_tokens_once(self):
        for field in ("totalTokens", "total_tokens", "totalTokenCount"):
            for value in (0, 17):
                self.assertEqual(usage.count({"usage":{field:value, "inputTokens":9,
                                 "outputTokens":11, "cacheReadTokens":3, "reasoningTokens":5}}), value)
            for bad in ("2", 1.5, True, -1, None, 10**13):
                self.assertIsNone(usage.count({"usage":{field:bad}}))
        self.assertEqual(usage.count(dict(usage=dict(inputTokens=7, outputTokens=4, cacheReadTokens=2))), 11)
        self.assertEqual(usage.count(dict(usageMetadata=dict(totalTokenCount=9))), 9)
        self.assertEqual(usage.count(dict(usage=dict(input_tokens=2,output_tokens=4,
                                      cache_creation_input_tokens=5,cache_read_input_tokens=6))), 17)
        for data in [None, {"totalTokens":6}, {"usage":{"inputTokens":7}},
                     {"usage":{"inputTokens":True,"outputTokens":3}}]:
            self.assertIsNone(usage.count(data))

    def test_upgrade_atomic_completion_and_redaction(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE events(id TEXT PRIMARY KEY,day TEXT,service TEXT,model TEXT,role TEXT,ok INTEGER,tokens INTEGER)")
            db.execute("INSERT INTO events VALUES ('old','2020-01-01','Demo','example','review',1,9)")
        self.assertEqual(usage.summary()[0]["tokens"], 9)
        with usage.Attempt("ZCode","sample",900) as m:
            row = usage.summary()[-1]
            self.assertEqual((row["pending"],row["calls"],row["tokens"]), (1,0,None))
            m.payload = dict(response="never save this reply",usage=dict(totalTokens=17))
        usage.record("ZCode","sample",{},False,m.key)
        old, new = usage.summary()
        self.assertEqual((old["tokens"],new["tokens"],new["calls"],new["failures"]), (9,17,1,0))
        self.assertNotIn("pending",new)
        self.assertNotIn(b"never save",self.db.read_bytes())
        with usage.Attempt("ZCode","sample",900):
            usage.summary(clear=True)
        self.assertEqual(usage.summary(), [])

    def test_pending_timeout_expiry_and_parallel_writers(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            with usage.Attempt("Codex CLI","test",5):
                raise subprocess.TimeoutExpired("example",5)
        row = usage.summary()[0]
        self.assertEqual((row["failures"],row["calls"],row["tokens"]),(1,1,None))
        with patch.object(usage.time,"time",return_value=10):
            m = usage.Attempt("Antigravity","test",10).__enter__()
        late = next(x for x in usage.summary() if x["service"]=="Antigravity")
        self.assertEqual((late["interrupted"],late["calls"],late["failures"]),(1,0,0))
        m.__exit__(None,None,None)
        self.assertFalse(any(x.get("interrupted") for x in usage.summary()))
        usage.summary(clear=True)
        def task(i):
            with usage.Attempt("Ark DeepSeek","sample",5) as run:
                run.payload = dict(usage=dict(total_tokens=i))
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(task,range(12)))
        self.assertEqual([(r["calls"],r["tokens"],r.get("pending",0)) for r in usage.summary()],[(12,66,0)])

    def test_zcode_both_channels_and_incomplete_attempts(self):
        z = self.adapter("zcode-ai")
        (self.home/"card-editor").mkdir()
        (self.home/"card-editor/models.json").write_text(json.dumps(
            dict(zkey=dict(provider="zai-standard-api", model="other-model"))))
        personal = self.home/"providers.json"
        personal.write_text(json.dumps(dict(config=dict(
            defaultModelSelection=dict(providerId="account:bigmodel-sample",modelId="sample"),
            providerConfigRules=dict(providerRules=[dict(providerId="zai-standard-api",
                config=dict(modelOrder=["other-model"]))])))))
        os.environ.update(ZCODE_PERSONAL_PROVIDER_CONFIG_FILE=str(personal),
                          ZCODE_CREDENTIALS_FILE=str(personal))
        self.use(patch.object(z,"find_zcode",return_value=("demo","stub","config")))
        self.use(patch.object(task_input,"read_task",return_value="example"))
        def dispatch(*a, **kw):
            self.assertEqual(sum(r.get("pending",0) for r in usage.summary()),1)
            return reply(response="ok",usage=dict(inputTokens=5,outputTokens=9,totalTokens=14,cacheReadTokens=2))
        with patch.object(subprocess,"run",side_effect=dispatch), redirect_stdout(io.StringIO()):
            for args in ([],["--api-key-profile"]):
                with patch.object(sys,"argv",["adapter",*args]):
                    self.assertEqual(z.main(),0)
        self.assertEqual({r["service"]:r["tokens"] for r in usage.summary()}, {"ZCode":14,"ZCode API Key":14})
        with patch.object(sys,"argv",["adapter"]), patch.object(subprocess,"run",
                side_effect=[reply(status="FAILED"),subprocess.TimeoutExpired("example",5)]):
            self.assertEqual(z.main(),1)
            self.assertEqual(z.main(),1)
        row=next(r for r in usage.summary() if r["service"]=="ZCode")
        self.assertEqual((row["calls"],row["failures"],row["reported"]),(3,2,1))

    def test_ark_http_cli_and_billable_connection_test(self):
        ark=self.adapter("ark-deepseek")
        self.use(patch.object(vault,"CredRead",return_value=dict(CredentialBlob="demo".encode("utf-16le"))))
        data=dict(choices=[dict(message=dict(content="yes"))],usage=dict(total_tokens=9))
        http=Mock()
        def respond():
            self.assertEqual(usage.summary()[0]["pending"],1)
            result=io.BytesIO(json.dumps(data).encode())
            result.status=200
            return result
        http.getresponse.side_effect=respond
        with patch("http.client.HTTPSConnection",return_value=http),redirect_stdout(io.StringIO()):
            ark.ask_model("model","example",True)
            self.assertEqual(usage.summary(),[])
            ark.ask_model("model","example",False)
            model_settings.test("model","demo","")
        with patch.object(subprocess,"run",return_value=reply(ok=True,
                  data=dict(content="ok",usage=dict(prompt_tokens=7,completion_tokens=5)))),redirect_stdout(io.StringIO()):
            ark.run_cli(["sample"],"model",True)
            ark.run_cli(["sample"],"model",False)
        row=usage.summary()[0]
        self.assertEqual((row["service"],row["calls"],row["tokens"]),("Ark DeepSeek",3,30))
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM events WHERE role='test'").fetchone()[0],1)

    def test_antigravity_quota_retry_and_spawn_failure(self):
        ag=self.adapter("google-ai")
        ag.CLI="example"
        with patch.object(ag.agy_monitor,"run",side_effect=[
                reply(status="ERROR",error="quota exhausted"),
                reply(status="SUCCESS",response="yes",usage=dict(totalTokenCount=11)),
                OSError("failed to start")]):
            response,status=ag.run_task("example",ag.DEFAULT_MODEL,ag.FALLBACK_MODEL)
            self.assertEqual(status,0)
            self.assertEqual(response["selected_model"],ag.FALLBACK_MODEL)
            with self.assertRaises(OSError):
                ag.run_task("example",ag.DEFAULT_MODEL)
        rows=usage.summary()
        self.assertEqual(sum(r["calls"] for r in rows),3)
        self.assertEqual(sum(r["failures"] for r in rows),2)
        self.assertEqual(sum(r["tokens"] or 0 for r in rows),11)

    def test_antigravity_low_credits_switches_once_across_pools(self):
        ag = self.adapter("google-ai")
        ag.CLI = "example"
        primary, backup = ag.DEFAULT_MODEL, ag.FALLBACK_MODEL
        message = "Your AI credits balance is too low to continue."
        failure = reply(status="ERROR", error=message, response="", finished_reason="error")
        failure.returncode = 1
        failure.stderr = (
            f"error: {message}\n"
            'AGY_ERROR: {"status":"RESOURCE_EXHAUSTED","error_code":429,"retryable":false}\n'
        ).encode()
        success = reply(status="SUCCESS", response="done")

        def dispatch(args, replies, expected, exit_code):
            output = io.StringIO()
            with (
                patch.object(sys, "argv", ["adapter", *args]),
                patch.object(task_input, "read_task", return_value="example"),
                patch.object(ag.agy_monitor, "run", side_effect=replies) as run,
                patch.object(sys, "stderr", io.TextIOWrapper(io.BytesIO())),
                redirect_stdout(output),
            ):
                self.assertEqual(ag.main(), exit_code)
            commands = [call.args[0] for call in run.call_args_list]
            self.assertEqual([cmd[cmd.index("--model") + 1] for cmd in commands], expected)
            data = json.loads(output.getvalue())
            self.assertEqual(data["requested_model"], expected[0])
            self.assertEqual(data["selected_model"], expected[-1])
            if len(expected) == 2:
                self.assertEqual(data["fallback_reason"], "quota_exhausted")
                self.assertIn(ag.CONTINUE, commands[1][-1])
            else:
                self.assertNotIn("fallback_reason", data)

        dispatch([], [failure, success], [primary, backup], 0)
        dispatch(["--card-policy", "smart"], [failure, success], [primary, backup], 0)
        dispatch(["--card-policy", "smart"], [failure, failure], [primary, backup], 1)
        dispatch(["--card-policy", "main"], [failure], [primary], 1)
        dispatch(["--card-policy", "alt"], [failure], [backup], 1)
        dispatch(["--model", primary], [failure], [primary], 1)

        # A same-pool backup must not cause a second attempt.
        config = self.home / "card-editor" / "models.json"
        config.parent.mkdir()
        route = {"primaryId": primary, "backupId": "claude-other"}
        config.write_text(json.dumps({"routes": {"Antigravity": route}}), encoding="utf-8")
        dispatch([], [failure], [primary], 1)

    def test_antigravity_credit_error_requires_both_signals(self):
        ag = self.adapter("google-ai")
        message = "Your AI credits balance is too low to continue."
        detail = {"status": "RESOURCE_EXHAUSTED", "error_code": 429}
        error = {"status": "ERROR", "error": message}
        for data, meta in [
            (dict(error, status="SUCCESS"), detail),
            (dict(error, error="Rate limit exceeded"), detail),
            (dict(error, error="Resource has been exhausted (e.g. check quota)."), detail),
            (dict(error, error="Network error", response=message), detail),
            (dict(error, error={"message": "Timeout"}), detail),
            (error, dict(detail, error_code=503)),
            (error, dict(detail, status="UNAVAILABLE")),
            (error, None),
            (error, []),
        ]:
            with self.subTest(data=data, meta=meta):
                result = reply(**data)
                result.stderr = b"" if meta is None else b"AGY_ERROR: " + json.dumps(meta).encode()
                self.assertFalse(ag.quota_error(data, result))
        result = reply(**error)
        result.stderr = b'AGY_ERROR: {"status":"RESOURCE_EXHAUSTED","error_code":429'
        self.assertFalse(ag.quota_error(error, result))

    def test_official_http_services_and_discovery(self):
        def reply_http(*args,**kwargs):
            result=io.BytesIO(json.dumps(dict(
                choices=[dict(message=dict(content="ok"))],content=[dict(type="text",text="ok")],
                output=[dict(type="message",content=[dict(type="output_text",text="ok")])],
                data=[dict(id="sample")],status="completed",usage=dict(input_tokens=4,output_tokens=3))).encode())
            result.status=200
            return result
        stub=Mock()
        stub.getresponse.side_effect=reply_http
        with patch("http.client.HTTPSConnection",return_value=stub),patch.object(providers,"settings",return_value=("sample","demo")):
            self.assertEqual(external.call(dict(url="https://example.com/v1",protocol="chat"),"demo"),["sample"])
            self.assertEqual(usage.summary(),[])
            for name,url in direct.URLS.items():
                cfg=dict(url=url,model="sample",effort="")
                key={direct.MM_PLAN:"sk-cp-demo",direct.ALI_PLAN:"sk-sp-demo"}.get(name,"demo")
                self.assertEqual(direct.request(name,cfg,key,"example"),"ok")
            self.assertEqual(providers.ask_api("example"),"ok")
            rows=usage.summary()
            self.assertEqual(set(direct.URLS)|{providers.API},{r["service"] for r in rows})
            self.assertTrue(all((r["calls"],r["tokens"])==(1,7) for r in rows))
            stub.getresponse.side_effect=OSError()
            with self.assertRaises(OSError):
                providers.ask_api("example")
            self.assertEqual(sum(r["failures"] for r in usage.summary()),1)

    def test_bailian_base_urls_are_canonical_and_separate(self):
        plan="https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
        metered="https://dashscope.aliyuncs.com/compatible-mode/v1"
        workspace="https://workspace.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
        path="/chat/completions"
        for service,base in [(direct.ALI_PLAN,plan),(direct.BAILIAN,metered),(direct.BAILIAN,workspace)]:
            for suffix in ("","/",path,path+"/"):
                self.assertEqual(direct.endpoint(service,base+suffix),base+path)
        for service,url in [(direct.ALI_PLAN,metered),(direct.ALI_PLAN,workspace),
                            (direct.BAILIAN,plan),(direct.BAILIAN,plan+path),
                            (direct.ALI_PLAN,plan+path+path),(direct.ALI_PLAN,plan+"?extra=1")]:
            with self.assertRaises(ValueError):
                direct.endpoint(service,url)

    def test_bailian_interactive_test_save_and_task_never_cross_channels(self):
        base="https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
        candidate=dict(service=direct.ALI_PLAN,action="directTest",model="qwen4-max",effort="high",
                       backup="deepseek-v4-pro",backupEffort="low",key="sk-sp-"+"example",url=base)
        def answer():
            stream=io.BytesIO(json.dumps(dict(usage=dict(total_tokens=7),choices=[dict(message=dict(content="OK"))])).encode())
            stream.status=200
            return stream
        connection=Mock()
        connection.getresponse.side_effect=answer
        with patch.object(vault,"CredWrite") as save,patch.object(vault,"CredRead") as read, \
             patch("http.client.HTTPSConnection",return_value=connection) as http:
            for modified in [dict(key="regular-example"),dict(service=direct.BAILIAN,url=direct.URLS[direct.BAILIAN])]:
                with self.assertRaises(ValueError):
                    direct.change({**candidate,**modified})
            http.assert_not_called()
            direct.change(candidate)
            save.assert_not_called()
            http.assert_called_once_with("token-plan.cn-beijing.maas.aliyuncs.com",timeout=35)
            self.assertEqual(connection.request.call_args.args[1],"/compatible-mode/v1/chat/completions")
            direct.change({**candidate,"action":"directSave"})
            self.assertEqual(http.call_count,1)
            record=save.call_args.args[0]
            self.assertEqual(record["TargetName"],direct.PREFIX+direct.ALI_PLAN)
            read.return_value=dict(CredentialBlob=record["CredentialBlob"].encode("utf-16le"))
            cfg,_=direct.read(direct.ALI_PLAN)
            self.assertEqual(cfg["url"],base+"/chat/completions")
            self.assertNotIn("key",cfg)
            self.assertEqual(direct.ask("--bailian-plan","example","alt"),"OK")
            self.assertEqual(read.call_args.args[0],direct.PREFIX+direct.ALI_PLAN)
            self.assertEqual(connection.request.call_args.args[1],"/compatible-mode/v1/chat/completions")
            body=json.loads(connection.request.call_args.args[2])
            self.assertEqual((body["model"],body["reasoning_effort"]),("deepseek-v4-pro","low"))
            connection.getresponse.side_effect=OSError()
            with self.assertRaises(OSError):
                direct.ask("--bailian-plan","example","main")
            self.assertEqual(http.call_count,3)
            self.assertTrue(all(call.args[0]=="token-plan.cn-beijing.maas.aliyuncs.com" for call in http.call_args_list))
            self.assertEqual(sum(r["calls"] for r in usage.summary()),3)

    def test_standalone_codex_and_claude(self):
        def invoke(args,**kwargs):
            if "auth" in args:
                return reply(loggedIn=True,authMethod="claude.ai")
            if "exec" in args:
                Path(args[args.index("-o")+1]).write_text("ok")
                return reply(type="turn.completed",usage=dict(input_tokens=4,output_tokens=3))
            return reply(result="ok",usage=dict(input_tokens=5,output_tokens=1,cache_read_input_tokens=3))
        with patch.object(providers,"subscribed",return_value=True),patch.object(subprocess,"run",side_effect=invoke), \
                patch.object(direct.shutil,"which",return_value="stub"),patch.object(direct.subscriptions,"route_for",return_value={}):
            self.assertTrue(direct.claude())
            self.assertEqual(usage.summary(),[])
            self.assertEqual(providers.ask_cli("example"),"ok")
            self.assertEqual(direct.claude("example"),"ok")
        self.assertEqual({r["service"]:r["tokens"] for r in usage.summary()}, {"Claude Code":9,"Codex CLI":7})
        with patch.object(providers,"subscribed",return_value=True),patch.object(providers,"codex_path",return_value="stub"), \
                patch.object(subprocess,"run",side_effect=subprocess.TimeoutExpired("example",900)):
            with self.assertRaises(subprocess.TimeoutExpired):
                providers._ask_cli("example","sample","")
        self.assertEqual(sum(r["failures"] for r in usage.summary()),1)


class Loopback(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.server.pending.append(sum(row.get("pending",0) for row in usage.summary()))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(dict(choices=[dict(message=dict(content="done"))],
                                        usage=dict(total_tokens=13))).encode())


class HostAccounting(unittest.TestCase):
    def test_approved_review_across_all_installed_client_routes(self):
        # Exercise installed MCP launchers, not just a hardcoded list of host labels.
        with tempfile.TemporaryDirectory() as home, HTTPServer(("127.0.0.1",0),Loopback) as server:
            server.pending=[]
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            try:
                f=Fixture(home,url="http://127.0.0.1:%s/v1"%server.server_port)
                with patch.object(usage,"DB",f.editor/"usage.sqlite3"):
                    self.assertEqual(len(set(client_hosts.LABELS.values())),10)
                    for i,(client,label) in enumerate(client_hosts.LABELS.items(),1):
                        with self.subTest(client=client):
                            self.run_review(f,client,label)
                            self.assertEqual(server.pending,[1]*i)
                            row,=usage.summary()
                            self.assertEqual((row["calls"],row["reported"],row["tokens"]),(i,i,i*13))
                            self.assertNotIn("pending",row)
            finally:
                server.shutdown()
                worker.join(timeout=5)

    def run_review(self,f,client,label):
        args={"codex":["mcp"],"antigravity":["mcp","--antigravity"]}.get(client,["client",client,"mcp"])
        cmd=[sys.executable,"-B","-X","utf8",str(f.launch),*args]
        with subprocess.Popen(cmd,env=f.env,cwd=f.work,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as proc:
            deadline=threading.Timer(35,proc.kill)
            deadline.start()
            def send(**msg):
                proc.stdin.write(json.dumps(dict(jsonrpc="2.0",**msg)).encode()+b"\n")
                proc.stdin.flush()
            def read():
                return json.loads(proc.stdout.readline())
            def tool(i,name,**arguments):
                send(id=i,method="tools/call",params=dict(name=name,arguments=arguments))
            def payload():
                return json.loads(read()["result"]["content"][0]["text"])
            try:
                send(id=1,method="initialize",params=dict(clientInfo=dict(name=label),capabilities=dict(elicitation={})))
                self.assertIn("tools",read()["result"]["capabilities"])
                send(method="notifications/initialized")
                tool(2,"orchestra_menu")
                snapshot=payload()
                self.assertEqual(snapshot["host"],label)
                def select(i,step):
                    tool(i,"orchestra_step",card=2,step=step,text="example",revision=snapshot["revision"])
                before=usage.summary()
                select(3,1)
                self.assertTrue(payload()["local"])
                for n,accepted in enumerate((False,True),4):
                    select(n,2)
                    question=read()
                    self.assertEqual(question["method"],"elicitation/create")
                    self.assertEqual(usage.summary(),before)
                    send(id=question["id"],result=dict(action="accept",content=dict(send=accepted)))
                    result=payload()
                    if accepted:self.assertEqual(result["response"],"done")
                    else:self.assertTrue(result["cancelled"])
            finally:
                proc.stdin.close()
                proc.wait(timeout=10)
                deadline.cancel()

"""Cloud-only interoperability probe for the released runtime. No account or paid model."""
import asyncio
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from install import install

REVIEW = "Review the sample sum function. No tools."
HOST = "当前会话区模型"
SERVICE = "external:sample"


def trace_proxy(launch, trace):
    """Transparent stdio pipe. Save only protocol flags and synthetic test observations."""
    def log(**info):
        with open(trace, "a", encoding="utf-8") as f:
            f.write(json.dumps(info)+"\n")

    child = subprocess.Popen([sys.executable,"-B","-X","utf8",launch,"mcp"],
                             stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    asks=set()
    def relay():
        for line in sys.stdin.buffer:
            msg=json.loads(line)
            params=msg.get("params",{})
            if msg.get("method"):log(method=msg["method"])
            if msg.get("id") in asks:
                answer=msg.get("result") or {}
                log(reply=answer.get("action"),send=(answer.get("content") or {}).get("send") is True,
                    error=(msg.get("error") or {}).get("code"))
            if msg.get("method")=="initialize":
                log(version=params.get("protocolVersion"),elicitation="elicitation" in params.get("capabilities",{}))
            elif msg.get("method")=="tools/call":
                log(tool=params["name"])
            child.stdin.write(line)
            child.stdin.flush()
        child.stdin.close()
    threading.Thread(target=relay,daemon=True).start()
    for line in child.stdout:
        msg=json.loads(line)
        if msg.get("method")=="elicitation/create":
            asks.add(msg["id"])
            log(asked=True)
        result=msg.get("result",{})
        if "error" in msg and msg.get("id") is not None:log(error_code=msg["error"].get("code"))
        if result.get("tools"):log(offered=[t["name"] for t in result["tools"]])
        if result.get("content"):
            try:
                data=json.loads(result["content"][0]["text"])
                if "cards" in data:
                    log(entries=len(data["cards"]),revision=data["revision"])
                elif data.get("local"):
                    log(local=data["role"])
                else:
                    log(cancelled=data.get("cancelled",False),received=data.get("response")=="sample-ok")
            except (KeyError,ValueError):
                log(error=True)
        sys.stdout.buffer.write(line)
        sys.stdout.buffer.flush()
    child.wait()


def trace_data():
    return [json.loads(s) for s in TRACE.read_text(encoding="utf8").splitlines()] if TRACE.exists() else []


class Backend(BaseHTTPRequestHandler):
    """Scripted responses to the official SDK's OpenAI-compatible local model interface."""
    def log_message(self,*args):pass
    def send(self,data,status=200):
        body=json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        self.send(dict(object="list",data=[dict(id="simulated",object="model")]))
    def do_POST(self):
        request=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path=="/review/chat/completions":
            self.server.calls+=1
            assert request["messages"][-1]["content"]==REVIEW
            self.send(dict(choices=[dict(message=dict(content="sample-ok"))],usage=dict(total_tokens=17)))
            return
        if not self.path.endswith('/chat/completions'):
            self.send({},404)
            return
        tools={t["function"]["name"] for t in request.get("tools",[]) if "function" in t}
        print("MCP_ROUTER", "call_mcp_tool" in tools, "orchestra_menu" in json.dumps(request["messages"]),flush=True)
        menu=next((k for k in tools if k.endswith("orchestra_menu")),None)
        step=next((k for k in tools if k.endswith("orchestra_step")),None)
        trace=trace_data()
        revision=next((v["revision"] for v in trace if "revision" in v),None)
        if revision and revision in json.dumps(request["messages"]):
            self.server.menu_in_context=True
        self.server.rounds+=1
        if self.server.rounds>10:
            self.send({},400)
            return
        msg=dict(role="assistant",content="Simulation complete.")
        action=None
        router="call_mcp_tool" in tools
        if router:
            menu,step="orchestra_menu","orchestra_step"
        if menu and step:
            self.server.discovered=True
            if not self.server.sent_menu:
                action,args=menu,{}
                self.server.sent_menu=True
            elif self.server.menu_in_context and not self.server.sent_local:
                action,args=step,dict(revision=revision,card=2,step=1,text="Handle the sample locally")
                self.server.sent_local=True
            elif self.server.menu_in_context and not self.server.sent_step:
                action,args=step,dict(revision=revision,card=2,step=2,text=REVIEW)
                self.server.sent_step=True
        if action and router:
            args=dict(ServerName="orchestra",ToolName=action,Arguments=args,toolAction="Checking card selection",toolSummary="Checking a local sample")
            action="call_mcp_tool"
        if action:
            msg=dict(role="assistant",content="",tool_calls=[dict(id="call_"+str(self.server.rounds),
                type="function",function=dict(name=action,arguments=json.dumps(args)))])
        finish="tool_calls" if action else "stop"
        info=dict(id="chatcmpl-test",created=int(time.time()),model="simulated")
        if not request.get("stream"):
            return self.send(dict(info,object="chat.completion",choices=[dict(index=0,message=msg,finish_reason=finish)]))
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()
        if action:msg["tool_calls"][0]["index"]=0
        for delta,reason in ((msg,None),({},finish)):
            data=dict(info,object="chat.completion.chunk",choices=[dict(index=0,delta=delta,finish_reason=reason)])
            self.wfile.write(("data: "+json.dumps(data)+"\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


async def exercise(launch,server):
    from google.antigravity import Agent, LocalOpenAIAgentConfig, policy, types
    relay=types.McpStdioServer(name="orchestra",command=sys.executable,
        args=["-B","-X","utf8",str(Path(__file__).resolve()),"relay",str(launch),str(TRACE)])
    cfg=LocalOpenAIAgentConfig(model="simulated",base_url=f"http://127.0.0.1:{server.server_port}/v1",
        mcp_servers=[relay],policies=[policy.allow(relay,mcp_tools=["orchestra_menu","orchestra_step"]),policy.deny_all()])
    async with Agent(cfg) as agent:
        response=await agent.chat("List the collaboration cards and try the synthetic review step of the second card.")
        async for _ in response:pass


def cli_check(launch,work):
    agy=shutil.which("agy")
    if not agy:return "not installed"
    def run(*args):
        r=subprocess.run([agy,*args],stdin=subprocess.DEVNULL,capture_output=True,timeout=15)
        return (r.stdout+r.stderr).decode("utf8","replace")
    version=run("--version").strip()
    config=json.dumps(dict(mcpServers={"agent-orchestra":dict(command=sys.executable,args=["-X","utf8",str(launch),"mcp"])}))
    found=[]
    for folder in [work/".agents",Path.home()/".gemini/config"]:
        folder.mkdir(parents=True,exist_ok=True)
        file=folder/"mcp_config.json"
        file.write_text(config,encoding="utf8")
        found.append("agent-orchestra" in run("mcp","list"))
        file.unlink()
    return dict(version=version[:32],workspace_listed=found[0],global_listed=found[1])

async def form_control(launch):
    """Independent control with an explicit simulated form response for the local stub only."""
    from mcp import ClientSession, StdioServerParameters, types
    from mcp.client.stdio import stdio_client
    server=StdioServerParameters(command=sys.executable,args=["-B","-X","utf8",str(launch),"mcp"])
    checks=[]
    async def confirm(ctx, params):
        assert SERVICE in params.message and REVIEW in params.message
        checks.append(True)
        return types.ElicitResult(action="accept",content={"send":True})
    async with stdio_client(server) as (read,write):
        async with ClientSession(read,write,elicitation_callback=confirm) as session:
            await session.initialize()
            result=await session.call_tool("orchestra_menu",{})
            menu=json.loads(result.content[0].text)
            answer=await session.call_tool("orchestra_step",dict(revision=menu["revision"],card=2,step=2,text=REVIEW))
            assert json.loads(answer.content[0].text)["response"]=="sample-ok"
            assert checks==[True]


def baseline(root, work):
    tid=str(uuid.uuid4())
    log=root.parent/"sessions/2026/01/01"/f"rollout-{tid}.jsonl"
    log.parent.mkdir(parents=True)
    events=[dict(type="session_meta",payload=dict(id=tid,cwd=str(work))),
            dict(type="event_msg",payload=dict(type="task_started",turn_attribution=dict(turn_trigger="composer"))),
            dict(type="response_item",payload=dict(role="user",content=[dict(text="test")]))]
    log.write_text("\n".join(map(json.dumps,events)),encoding="utf8")
    def gate(env):
        return subprocess.check_output([sys.executable,"-B","-X","utf8",root/"scripts/collaboration_card_gate.py","--card"],
                                       env=env,timeout=20).decode().splitlines()
    codex=gate(dict(os.environ,CODEX_THREAD_ID=tid,CARD_AGENT_HOST="Codex"))
    agy=gate(dict(os.environ,CARD_AGENT_HOST="Antigravity"))
    assert codex[0]=="SHOW" and len(json.loads(codex[1]))==2
    assert agy==["SKIP"]
    name=subprocess.check_output([sys.executable,"-B","-X","utf8","-c","import model_settings;print(model_settings.host())"],
          cwd=root/"card-editor",env=dict(os.environ,CARD_AGENT_HOST="Antigravity")).decode().strip()
    return dict(codex_event=codex[0],antigravity_without_codex_events=agy[0],editor_host=name)


def test(tmp):
    global TRACE
    TRACE=tmp/"observations.jsonl"
    work=tmp/"sandbox"
    work.mkdir()
    os.chdir(work)
    os.environ.update(HOME=str(tmp),USERPROFILE=str(tmp),LOCALAPPDATA=str(tmp),APPDATA=str(tmp),
                      CODEX_HOME=str(tmp/".codex"),NO_COLOR="1",NO_PROXY="127.0.0.1,localhost")
    for k in list(os.environ):
        if k.startswith(("CODEX_THREAD","ANTIGRAVITY_","GOOGLE_","GEMINI_","OPENAI_","ANTHROPIC_")):
            del os.environ[k]
    launch=install(tmp/".codex",standalone=True)
    assert not (tmp/".codex/AGENTS.md").exists()
    server=ThreadingHTTPServer(("127.0.0.1",0),Backend)
    server.sent_menu=server.sent_local=server.sent_step=server.discovered=server.menu_in_context=False
    server.calls=server.rounds=0
    threading.Thread(target=server.serve_forever,daemon=True).start()
    path=launch.parent/"card-editor/options.json"
    options=json.loads(path.read_bytes())
    options["directory"]=dict(items={SERVICE:dict(id="sample",name="Sample",model="sample",
        url=f"http://127.0.0.1:{server.server_port}/review",protocol="chat")})
    options["rows"].append(dict(label="Host with review",lead=HOST,execute=HOST,review=[SERVICE],enabled=True))
    options["enabled"]=[SERVICE]
    path.write_text(json.dumps(options),encoding="utf8")
    observations=baseline(launch.parent,work)
    observations["cli"]=cli_check(launch,work)
    observations["sdk"]=importlib.metadata.version("google-antigravity")
    print("BASELINE",json.dumps(observations),flush=True)
    sdk_count=None
    try:
        asyncio.run(asyncio.wait_for(exercise(launch,server),timeout=110))
        assert server.calls==0,"Unexpected send without form confirmation"
        sdk_count=server.calls
        asyncio.run(asyncio.wait_for(form_control(launch),timeout=30))
        assert server.calls==1
    finally:
        server.shutdown()
        server.server_close()
        trace=trace_data()
        for row in trace:row.pop("revision",None)
        stats=json.loads(subprocess.check_output([sys.executable,"-X","utf8",launch,"usage"],timeout=10))
        observations.update(trace=trace,tools_advertised=server.discovered,menu_in_context=server.menu_in_context,
                            model_rounds=server.rounds,sdk_review_requests=sdk_count,
                            independent_control_requests=(server.calls-sdk_count if sdk_count is not None else None),
                            total_fixture_tokens=sum(r["tokens"] or 0 for r in stats))
        print("RESULT",json.dumps(observations),flush=True)
        if os.getenv("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf8") as f:
                f.write("### Official Antigravity SDK with scripted local model\n\n")
                f.write("MCP and the installed project are real. The prompt, Codex event, model and reviewer are fixtures.\n\n")
                f.write("~~~json\n"+json.dumps(observations,indent=2)+"\n~~~\n")
    assert server.discovered and server.menu_in_context
    assert any(row.get("entries")==2 for row in trace)
    assert any(row.get("tool")=="orchestra_step" for row in trace)
    assert any(row.get("local")=="both" for row in trace)
    assert any(row.get("asked") for row in trace) and any(row.get("cancelled") for row in trace)
    assert observations["total_fixture_tokens"]==17 and sdk_count==0


if __name__=="__main__":
    if sys.argv[1:2]==["relay"]:
        trace_proxy(sys.argv[2],sys.argv[3])
    else:
        original=Path.cwd()
        with tempfile.TemporaryDirectory() as folder:
            try:test(Path(folder))
            finally:os.chdir(original)

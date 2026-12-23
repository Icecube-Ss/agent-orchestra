"""Real Antigravity SDK and MCP, synthetic prompt event, local model, choice and reviewer."""
import asyncio
import importlib.metadata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from antigravity_fixture import Fixture, REVIEW as SERVICE, TITLE

REVIEW="Check the example sum function."
SERVER="agent-orchestra_cards"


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
                log(client=params.get("clientInfo",{}).get("name"),version=params.get("protocolVersion"),elicitation="elicitation" in params.get("capabilities",{}))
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
                    log(labels=[c["label"] for c in data["cards"]],host=data["host"],revision=data["revision"])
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
        # A deterministic local LLM fixture. Only follow instructions present in the
        # installed hook's result. The real SDK constructs and handles the question.
        context=json.dumps(request["messages"],ensure_ascii=False).replace('\\"','"')
        token=re.search(r'"turn":"([0-9a-f]{32})"',context)
        trace=trace_data()
        menu=next((row for row in trace if "revision" in row),{})
        s=self.server
        s.rounds+=1
        msg=dict(role="assistant",content="Complete")
        action=None
        if s.rounds>8:return self.send({},400)
        if token and TITLE in context and "ask_question" in tools and "orchestra_menu" in context:
            args=dict(turn=token[1])
            if not s.sent_menu:
                s.sent_menu=True
                action="orchestra_menu"
            elif menu and menu["revision"] in context:
                if not s.sent_question:
                    action="ask_question"
                    args=dict(questions=[dict(question=TITLE,options=menu["labels"],is_multi_select=False)],
                              toolAction="Choosing a card",toolSummary="Collaboration card")
                    s.sent_question=True
                elif s.selected and not s.sent_local:
                    action="orchestra_step"
                    args.update(card=s.selected,step=1,text="Local",revision=menu["revision"])
                    s.sent_local=True
                elif s.selected==2 and not s.sent_step:
                    action="orchestra_step"
                    args.update(card=2,step=2,text=REVIEW,revision=menu["revision"])
                    s.sent_step=True
        if action and action!="ask_question":
            args=dict(ServerName=SERVER,ToolName=action,Arguments=args,
                      toolAction="Checking a card",toolSummary="Local test")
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


async def exercise(f,server,instruction,choice):
    from google.antigravity import Agent, LocalOpenAIAgentConfig, hooks, policy, types

    relay=types.McpStdioServer(name=SERVER,command=sys.executable,
        args=["-B","-X","utf8",str(Path(__file__).resolve()),"relay",str(f.launch),str(TRACE)])

    @hooks.on_interaction
    async def on_question(spec):
        server.questions+=1
        assert len(spec.questions)==1
        q=spec.questions[0]
        assert q.question==TITLE and not q.is_multi_select
        assert [x.text for x in q.options]==["Antigravity","Antigravity主导并执行，Sample 独立复核"]
        if not choice:return types.QuestionHookResult(responses=[],cancelled=True)
        server.selected=choice
        reply=types.QuestionResponse(selected_option_ids=[q.options[choice-1].id])
        return types.QuestionHookResult(responses=[reply])

    caps=types.CapabilitiesConfig(agent_behavior=types.AgentBehavior.INTERACTIVE,
        enabled_tools=[*types.BuiltinTools.default(),types.BuiltinTools.ASK_QUESTION])
    cfg=LocalOpenAIAgentConfig(model="simulated",base_url=f"http://127.0.0.1:{server.server_port}/v1",
        system_instructions=instruction,hooks=[on_question],capabilities=caps,mcp_servers=[relay],
        policies=[policy.allow("ask_question"),policy.allow(relay,mcp_tools=["orchestra_menu","orchestra_step"]),
                  policy.deny_all()])
    async with Agent(cfg) as agent:
        response=await agent.chat(f.event()["lastUserInput"])
        async for _ in response:pass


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


def plugin_check(f,exe):
    if not exe:
        if os.getenv("REQUIRE_AGY"):raise RuntimeError("Antigravity CLI required for this job")
        return "CLI not installed"
    def cli(*args):
        return subprocess.check_output([exe,*args],cwd=f.work,env=f.env,
            stdin=subprocess.DEVNULL,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    checked=json.loads(cli("plugin","validate",str(f.plugin),"--strict","--json"))
    assert checked["name"]=="agent-orchestra"
    assert checked["components"]["hooks"]==checked["components"]["mcpServers"]==1
    active=next(x for x in json.loads(cli("plugin","list","--json")) if x["name"]=="agent-orchestra")
    assert active["enabled"] and "cards" in active["mcpServers"] and "agent-orchestra" in active["hooks"]
    return cli("--version").decode().strip()[:24]


def test(tmp):
    global TRACE
    server=ThreadingHTTPServer(("127.0.0.1",0),Backend)
    server.calls=0
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        f=Fixture(tmp,url=f"http://127.0.0.1:{server.server_port}/review")
        cli=plugin_check(f,shutil.which("agy"))
        os.chdir(f.work)
        os.environ.update(f.env)
        for k in list(os.environ):
            if k.startswith(("CODEX_THREAD","CARD_AGENT_HOST","ANTIGRAVITY_","GOOGLE_","GEMINI_","OPENAI_","ANTHROPIC_")):
                del os.environ[k]
        print("Antigravity SDK",importlib.metadata.version("google-antigravity"),"CLI",cli,flush=True)
        for choice in (2,0):
            TRACE=tmp/f"events-{choice}.jsonl"
            server.rounds=server.questions=server.selected=0
            server.sent_menu=server.sent_question=server.sent_local=server.sent_step=False
            event=f.event(pos=1 if choice else 9)
            directive=f.hook(event)["injectSteps"][0]["systemMessage"]["systemMessage"]
            assert f.hook(event)=={}
            asyncio.run(asyncio.wait_for(exercise(f,server,directive,choice),timeout=100))
            trace=trace_data()
            print("Choice",choice,"questions",server.questions,"review requests",server.calls,
                  "observations",[{k:v for k,v in row.items() if k not in ("revision","labels")} for row in trace],flush=True)
            assert any(row.get("client")=="antigravity-client" for row in trace)
            assert any(row.get("host")=="Antigravity" for row in trace)
            assert server.questions==1 and server.selected==choice and server.calls==0
            if choice:
                assert any(row.get("local")=="both" for row in trace)
                assert any(row.get("asked") for row in trace) and any(row.get("cancelled") for row in trace)
            else:
                assert not any(row.get("tool")=="orchestra_step" for row in trace)
            assert f.hook(f.event(hookEventName="Stop",fullyIdle=True))=={}
        asyncio.run(asyncio.wait_for(form_control(f.launch),timeout=30))
        assert server.calls==1
        stats=json.loads(subprocess.check_output([sys.executable,"-X","utf8",f.launch,"usage"],timeout=10))
        assert sum(r["tokens"] or 0 for r in stats)==17
        print("PASS real SDK question select and cancel, local steps, cancelled approval, 1 approved stub control")
    finally:
        server.shutdown()
        server.server_close()


if __name__=="__main__":
    if sys.argv[1:2]==["relay"]:
        trace_proxy(sys.argv[2],sys.argv[3])
    else:
        original=Path.cwd()
        with tempfile.TemporaryDirectory() as folder:
            try:test(Path(folder))
            finally:os.chdir(original)

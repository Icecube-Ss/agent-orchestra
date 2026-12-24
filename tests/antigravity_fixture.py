"""Isolated homes, deterministic local service profiles and native hook fixtures."""
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from install import install

LOCAL="当前会话区模型"
REVIEW="external:sample"
TITLE=("本轮使用哪种协作模式？选择外部服务会发送必要内容。"
       "OpenAI API和Claude API 可能按量计费，如需修改配置项请在输入框输入：打开协作卡片设置")
TITLE_EN=("Which collaboration mode would you like to use this turn? "
          "External services receive the content they need. OpenAI API and Claude API usage may incur charges. "
          "To change settings, send “Open collaboration card settings” on its own.")


def isolated_env(home):
    keep={"TEMP","TMP","TMPDIR","COMSPEC","SYSTEMROOT","WINDIR","PATHEXT","LANG","LC_ALL",
          "SYSTEMDRIVE","PROGRAMFILES","PROGRAMFILES(X86)","NUMBER_OF_PROCESSORS"}
    env={k:v for k,v in os.environ.items() if k.upper() in keep}
    env.update({k:str(home) for k in ("HOME","USERPROFILE","APPDATA","LOCALAPPDATA","XDG_CONFIG_HOME")})
    env.update(CODEX_HOME=str(home/".codex"),NO_PROXY="localhost,127.0.0.1",PATH=str(Path(sys.executable).parent))
    if os.name=="nt":env["PATH"]+=os.pathsep+str(Path(os.environ["SystemRoot"])/"System32")
    return env


class Fixture:
    def __init__(self,home,mode="chat",url="http://127.0.0.1:1/review"):
        self.home=Path(home).resolve()
        self.work=self.home/"Unit Project"
        self.work.mkdir(exist_ok=True)
        self.env=isolated_env(self.home)
        self.plugin=self.home/".gemini/config/plugins/agent-orchestra"
        self.thread=str(uuid.uuid4())
        self.launch=install(self.home/".codex",antigravity=mode)
        self.root=self.launch.parent
        self.editor=self.root/"card-editor"
        # These tests must never open the real OS key store or browser.
        (self.editor/"vault.py").write_text(
            "def CredRead(*args):raise FileNotFoundError\n"
            "def CredWrite(*args):raise AssertionError\nCredDelete=CredWrite\n",encoding="utf8")
        self.options=self.editor/"options.json"
        self.data=json.loads(self.options.read_bytes())
        self.data.update(enabled=[REVIEW],directory=dict(items={REVIEW:dict(
            id="sample",name="Sample",model="sample",protocol="chat",url=url)}))
        self.data["rows"].append(dict(label=LOCAL+"主导并执行，Sample 独立复核",lead=LOCAL,
                                      execute=LOCAL,review=[REVIEW],enabled=True))
        self.save()

    def save(self):
        self.options.write_text(json.dumps(self.data,ensure_ascii=False),encoding="utf8")

    def event(self,text="Handle the example.",pos=1,num=0,app="antigravity",**change):
        path=self.home/".gemini"/app/"brain"/self.thread/".system_generated/logs/transcript.jsonl"
        event=dict(hookEventName="PreInvocation",conversationId=self.thread,rootConversationId=self.thread,
                   initialNumSteps=pos,invocationNum=num,workspacePaths=[str(self.work)],cwd=str(self.work),
                   transcriptPath=str(path),lastUserInput=text)
        event.update(change)
        return event

    def hook(self,event,extra=None):
        """Run exactly the installed chat/stop command using the documented host shell."""
        hooks=json.loads((self.plugin/"hooks.json").read_bytes())["agent-orchestra"]
        name=event.get("hookEventName") if event.get("hookEventName") in hooks else "PreInvocation"
        command=hooks[name][0]["command"]
        assert "打开协作" not in str(event)
        if os.name=="nt":
            runner=(self.plugin/"hook.cmd").read_text()
            assert "agy-hook chat" in runner
            if sys.executable.isascii() and "%" not in sys.executable:
                assert "powershell" not in runner.lower() and sys.executable in runner
        else:assert command.endswith("chat")
        cmd=[os.environ["COMSPEC"],"/d","/c",command] if os.name=="nt" else ["/bin/sh","-c",command]
        run=subprocess.run(cmd,env={**self.env,**(extra or {})},cwd=self.plugin,
                           input=json.dumps(event).encode(),capture_output=True,timeout=15,
                           creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if run.returncode or run.stderr:
            raise AssertionError("Hook failed: "+run.stderr.decode("utf8","replace")[:500])
        return json.loads(run.stdout)

    def mcp(self):
        spec=json.loads((self.plugin/"mcp_config.json").read_bytes())["mcpServers"]["cards"]
        return [spec["command"],*spec["args"]]

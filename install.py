"""Per-user setup. Preserve previous preferences and unrelated instructions."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import shlex
import sys
import tempfile
import host_setup

SOURCE = Path(__file__).resolve().parent / "runtime"
BEGIN = "<!-- agent-orchestra:start -->"
END = "<!-- agent-orchestra:end -->"

def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)

def antigravity_files(home, mode):
    """Create a separate local plugin. Leave shared hooks and MCP settings untouched."""
    if mode not in ("chat","web"):
        raise ValueError("Unknown Antigravity mode")
    folder=home.parent/".gemini/config/plugins/agent-orchestra"
    marker=folder/".managed"
    if (folder.is_symlink() or folder.resolve()!=home.parent.resolve()/".gemini/config/plugins/agent-orchestra"
            or folder.exists() and (not marker.is_file() or marker.is_symlink()
                                   or marker.read_bytes()!=b"agent-orchestra\n")):
        raise SystemExit("Antigravity plugin path already in use or redirected. No changes made.")
    launch=home/"agent-orchestra/launch.py"
    args=[sys.executable,"-I","-X","utf8",str(launch)]
    if any("\n" in s or "\r" in s for s in args):
        raise SystemExit("Unsupported installation path")
    extra={}
    parts=[*args,"agy-hook",mode]
    command=shlex.join(parts)
    if os.name=="nt":
        # Resolve the user's home in cmd itself, preserving non-ASCII folder names.
        # Avoid Windows PowerShell startup on every prompt when the binary path
        # can be represented as a literal ASCII batch string.
        command=r".\hook.cmd"
        if sys.executable.isascii() and not any(c in sys.executable for c in '"%'):
            runner=(f'"{sys.executable}" -I -X utf8 '
                    r'"%USERPROFILE%\.codex\agent-orchestra\launch.py" agy-hook '+mode)
        else:
            runner=(r""""%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$root=Join-Path $env:USERPROFILE '.codex/agent-orchestra'; & (Get-Content -LiteralPath (Join-Path $root python.txt) -Raw -Encoding UTF8) -I -X utf8 (Join-Path $root launch.py) agy-hook MODE; exit $LASTEXITCODE" """.strip().replace("MODE",mode))
        extra[folder/"hook.cmd"]=("@echo off\r\nsetlocal DisableDelayedExpansion\r\n"
                                  +runner+"\r\n").encode("ascii")
    action={"type":"command","command":command}
    hook={"agent-orchestra":{event:[dict(action,timeout=timeout)] for event,timeout in
                              (("SessionStart",10),("PreInvocation",90),("Stop",10))}}
    server={"mcpServers":{"cards":{"command":args[0],"args":[*args[1:],"mcp","--antigravity"]}}}
    return {**extra,marker:b"agent-orchestra\n",
            folder/"plugin.json":(SOURCE/"antigravity/plugin.json").read_bytes(),
            folder/"mcp_config.json":json.dumps(server,indent=2).encode(),
            folder/"hooks.json":json.dumps(hook,indent=2).encode()}


def install(home, standalone=False, *, antigravity=None, client=None, mode="chat"):
    if client and (antigravity or client not in host_setup.hosts.PORTABLE or mode not in ("chat","web")):
        raise ValueError("Unknown integration or mode")
    plan=host_setup.edit(home,client,mode) if client in host_setup.FILES else None
    plugin=antigravity_files(home,antigravity) if antigravity else {}
    if client:plugin.update(host_setup.artifacts(home,client,mode))
    standalone=standalone or bool(plugin)
    target = home/"agent-orchestra"
    instructions = home/"AGENTS.md"
    previous = instructions.read_bytes() if not standalone and instructions.exists() else b""
    try:
        text = previous.decode("utf-8")
    except UnicodeDecodeError:
        raise SystemExit("Save AGENTS.md as UTF-8 before installation. No changes made.")
    if text.count(BEGIN) != text.count(END) or text.count(BEGIN)>1 or text.find(END)<text.find(BEGIN):
        raise SystemExit("Invalid managed block in AGENTS.md")
    if BEGIN in text:
        before, after = text.split(BEGIN)
        after = after.split(END,1)[1]
    else:
        before, after = text, ""
        if before and not before.endswith("\n"):
            before += "\n"
    if "collaboration_card_gate.py" in before+after:
        raise SystemExit("Existing collaboration rules detected. No changes made.")
    if target.is_symlink() or target.resolve()!=home.resolve()/"agent-orchestra":
        raise SystemExit("Unexpected installation path")
    if target.exists() and not (target/".managed").is_file():
        raise SystemExit("Directory already in use. No changes made.")
    block = (SOURCE/"instructions.md").read_text(encoding="utf8").strip()
    python = "& '" + sys.executable.replace("'", "''") + "' -X utf8"
    if os.name != "nt":
        python = shlex.quote(sys.executable) + " -X utf8"
    block = block.replace("python -X utf8",python)
    new = (before+BEGIN+"\n"+block+"\n"+END+after).encode()
    if len(new)>32768:
        raise SystemExit("AGENTS.md would exceed 32 KiB. Shorten it before installing.")
    names = ["launch.py", "settings.ico", "scripts/collaboration_card_gate.py"]
    names.extend("card-editor/"+n for n in (
        "antigravity_host.py","client_hosts.py","host_turns.py","host_adapter.py","qwen_hook.py","picker.py","migration.py","bridge.py","usage.py","vault.py","clients.py","orchestra_core.py","external.py","task_input.py","index.html","en.json","editor.py","card_scope.py","model_settings.py",
        "task_fit.py","livebench.json","fit_runner.py","provider_step.py","lead_review.py","agy_monitor.py","agy_moves.py",
        "providers.py","direct.py","subscriptions.py","signin.py","zchannels.py"))
    names.extend(f"adapters/{name}/scripts/invoke.py" for name in ("google-ai","ark-deepseek","zcode-ai"))
    files={Path(n):(SOURCE/n).read_bytes() for n in names}
    files[Path("card-editor/portable.py")]=(SOURCE.parent/"portable.py").read_bytes()
    for name, data in files.items():
        if name.suffix==".py":
            compile(data,str(name),"exec")
    target.mkdir(mode=0o700,parents=True,exist_ok=True)
    replace(target/".managed",b"0.4\n")
    for name, data in files.items():
        replace(target/name,data)
    launch = target/"launch.py"
    replace(target/"python.txt",sys.executable.encode())
    if standalone and not (target/"codex-installed").exists():replace(target/"standalone",b"1")
    if not standalone:
        replace(target/"codex-installed",b"1")
        (target/"standalone").unlink(missing_ok=True)
    command = r"""@echo off
setlocal
set "AO_ACTION="
for %%a in (settings choose web run mcp usage agy client) do if /I "%~1"=="%%a" set "AO_ACTION=%%a"
if not defined AO_ACTION exit /b 2
set "AO_ROOT=%~dp0.."
set "AO_ARG2=%~2"
set "AO_ARG3=%~3"
set "AO_ARG4=%~4"
set "AO_ARG5=%~5"
set "AO_ARG6=%~6"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$p=(Get-Content -LiteralPath (Join-Path $env:AO_ROOT python.txt) -Raw -Encoding UTF8); [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); $a=@(@($env:AO_ACTION,$env:AO_ARG2,$env:AO_ARG3,$env:AO_ARG4,$env:AO_ARG5,$env:AO_ARG6) | Where-Object {$_}); & $p -X utf8 (Join-Path $env:AO_ROOT launch.py) @a; exit $LASTEXITCODE"
"""
    if os.name=="nt":
        replace(target/"bin/agent-orchestra.cmd", command.replace("\n","\r\n").encode())
    else:
        script = target/"bin/agent-orchestra"
        replace(script, ('#!/bin/sh\nexec '+shlex.join([sys.executable, "-X","utf8",str(launch)])+' "$@"\n').encode())
        script.chmod(0o700)
    options = target/"card-editor/options.json"
    if not options.exists():
        replace(options, b'{"enabled":[],"rows":' + subprocess.check_output(
            [sys.executable,"-X","utf8","-c","import json,editor;print(json.dumps(editor.defaults()))"],
            cwd=options.parent).strip()+b'}')
    if not standalone and previous != new:
        if previous:
            with tempfile.NamedTemporaryFile(dir=home,prefix="AGENTS-before-orchestra-",suffix=".bak",delete=False) as backup:
                backup.write(previous)
        replace(instructions,new)
    for path, data in plugin.items():
        replace(path,data)
    host_setup.apply_edit(plan,replace)
    return launch

def integrate(launch,desktop):
    import winreg
    import win32con, win32gui
    folder=str(launch.parent/"bin")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,"Environment") as env:
        try:
            path, kind=winreg.QueryValueEx(env,"Path")
        except FileNotFoundError:
            path, kind="",winreg.REG_EXPAND_SZ
        if folder.casefold() not in path.casefold().split(";"):
            winreg.SetValueEx(env,"Path",0,kind,path.rstrip(";")+(";" if path else "")+folder)
            try:
                win32gui.SendMessageTimeout(win32con.HWND_BROADCAST,win32con.WM_SETTINGCHANGE,0,"Environment",2,1000)
            except win32gui.error:
                print("PATH updated. Sign in again if needed.")
    if desktop:
        from win32com.client import Dispatch
        shell=Dispatch("WScript.Shell")
        create_link(launch,shell,Path(shell.SpecialFolders("Desktop")))

def create_link(launch,shell,folder):
    link=folder/"Agent Orchestra.lnk"
    import pythoncom
    from win32com.shell import shell as links
    shortcut=pythoncom.CoCreateInstance(links.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER, links.IID_IShellLink)
    file=shortcut.QueryInterface(pythoncom.IID_IPersistFile)
    if link.exists():
        file.Load(str(link))
        if shortcut.GetArguments()!=f'-X utf8 "{launch}" settings':
            raise SystemExit("Existing desktop shortcut belongs to another application.")
    shortcut.SetPath(str(Path(sys.executable).with_name("pythonw.exe")))
    shortcut.SetArguments(f'-X utf8 "{launch}" settings')
    shortcut.SetWorkingDirectory(str(launch.parent))
    shortcut.SetIconLocation(str(launch.with_name("settings.ico")),0)
    file.Save(str(link),1)


def offer_settings(launch):
    """Use the installed launcher directly, even before a new PATH is visible."""
    try:
        answer=input("现在用系统浏览器打开协作卡片设置？ [y/N] ").strip().lower()
    except EOFError:
        return
    if answer not in ("y","yes"):
        return
    try:
        if subprocess.call([sys.executable,"-X","utf8",str(launch),"settings"])==0:
            return
    except OSError:
        pass
    print("已安装，但未能打开设置。请在新终端运行 agent-orchestra settings。")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--standalone", action="store_true", help="Leave Codex instructions unchanged")
    ap.add_argument("--antigravity",nargs="?",const="chat",choices=("chat","web"),
                    help="Install Antigravity host integration only. Choose in-chat or local web picker.")
    ap.add_argument("--host",choices=sorted(host_setup.hosts.PORTABLE),
                    help="Install one client integration without editing Codex instructions")
    ap.add_argument("--picker",choices=("chat","web"),default="chat",
                    help="Prompt hooks only. Use the chat question tool or the local web card.")
    ap.add_argument("--remove-hook",choices=sorted(host_setup.FILES),help="Remove only our managed prompt hook")
    ap.add_argument("--desktop", action="store_true")
    ap.add_argument("--interactive", action="store_true")
    args=ap.parse_args()
    if sum(bool(v) for v in (args.host,args.antigravity,args.interactive,args.remove_hook))>1:
        ap.error("Choose one host at a time")
    if args.picker=="web" and args.host not in host_setup.FILES:
        ap.error("--picker web requires a native UserPromptSubmit host")
    if args.remove_hook:
        host_setup.apply_edit(host_setup.edit(Path.home()/".codex",args.remove_hook,"remove"),replace)
        print("No managed prompt hook remains for this client. Preferences are unchanged.")
        sys.exit(0)
    def finish_client():
        if not args.host:return
        folder=home/"agent-orchestra/hosts"/args.host
        if args.host in host_setup.FILES:
            print("已合并本机消息钩子。请重启客户端，在宿主中检查钩子并按需确认信任。")
        elif args.host=="dsh":
            print("请在支持本地安装的 DSH 插件管理页选择添加插件，使用这个文件",folder/"agent-orchestra-dsh.tgz")
        else:
            print("请在支持本地任务的客户端导入技能包",folder/"agent-orchestra-skill.zip")
        print("设置入口  agent-orchestra client",args.host,"settings")
        sys.exit(0)
    if sys.version_info<(3,10):
        sys.exit("Python 3.10+ required")
    home=Path.home()/".codex"
    if Path(os.getenv("CODEX_HOME") or home).resolve()!=home.resolve():
        sys.exit("Custom CODEX_HOME not supported yet.")
    if os.name!="nt":
        if args.desktop:sys.exit("--desktop requires Windows")
        link=Path.home()/".local/bin/agent-orchestra"
        script=home/"agent-orchestra/bin/agent-orchestra"
        if (link.exists() or link.is_symlink()) and not (link.is_symlink() and link.readlink()==script):
            sys.exit("An unrelated launcher already exists. No changes made.")
        install(home,args.standalone,antigravity=args.antigravity,client=args.host,mode=args.picker)
        link.parent.mkdir(parents=True,exist_ok=True)
        if not link.is_symlink():link.symlink_to(script)
        finish_client()
        if args.antigravity:print("Restart Antigravity and enter Open collaboration card settings. For the interactive CLI run agent-orchestra agy.")
        else:print(f"Installed. Run {shlex.quote(str(link))} settings")
        sys.exit(0)
    desktop=args.desktop
    if args.interactive and not os.getenv("AO_PIP_RESTARTED"):
        print("将安装到当前用户的 .codex，添加协作规则及用户 PATH，按需安装 pywin32。默认不启用外部服务。")
        desktop=desktop or input("创建 Agent Orchestra 桌面快捷方式？ [y/N] ").strip().lower() in ("y","yes")
    try:
        import win32cred, win32com.client
    except ImportError:
        if os.getenv("AO_PIP_RESTARTED") or subprocess.call([sys.executable,"-m","pip","install","pywin32"]):
            sys.exit("Could not load pywin32. Check pip and your Python environment, then retry.")
        restart=[sys.executable,"-X","utf8",__file__,*sys.argv[1:]]
        if desktop and not args.desktop:restart.append("--desktop")
        raise SystemExit(subprocess.call(restart,
                                        env=dict(os.environ,AO_PIP_RESTARTED="1")))
    launch=install(home,args.standalone,antigravity=args.antigravity,client=args.host,mode=args.picker)
    integrate(launch,desktop)
    finish_client()
    if args.antigravity:
        print("请重启 Antigravity，输入「打开协作卡片设置」。使用交互 CLI 时运行 agent-orchestra agy。")
        sys.exit(0)
    print("安装完成。请在新终端运行 agent-orchestra settings。" if args.standalone else "安装完成。请在 Codex 新会话中输入「打开协作卡片设置」，或在新终端运行 agent-orchestra settings。")
    if desktop:print("也可以双击桌面的 Agent Orchestra 打开设置。")
    if args.interactive:offer_settings(launch)

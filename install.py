"""Per-user setup. Preserve previous preferences and unrelated instructions."""
import argparse
import os
from pathlib import Path
import subprocess
import shlex
import sys
import tempfile

SOURCE = Path(__file__).resolve().parent / "runtime"
BEGIN = "<!-- agent-orchestra:start -->"
END = "<!-- agent-orchestra:end -->"

def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)

def install(home, standalone=False):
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
        "picker.py","migration.py","bridge.py","usage.py","vault.py","clients.py","orchestra_core.py","external.py","task_input.py","index.html","en.json","editor.py","card_scope.py","model_settings.py",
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
for %%a in (settings choose web run mcp usage) do if /I "%~1"=="%%a" set "AO_ACTION=%%a"
if not defined AO_ACTION exit /b 2
set "AO_ROOT=%~dp0.."
powershell.exe -NoProfile -NonInteractive -Command "& (Get-Content -LiteralPath (Join-Path $env:AO_ROOT python.txt) -Raw -Encoding UTF8) -X utf8 (Join-Path $env:AO_ROOT launch.py) $env:AO_ACTION; exit $LASTEXITCODE"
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


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--standalone", action="store_true", help="Leave Codex instructions unchanged")
    ap.add_argument("--desktop", action="store_true")
    ap.add_argument("--interactive", action="store_true")
    args=ap.parse_args()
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
        install(home,args.standalone)
        link.parent.mkdir(parents=True,exist_ok=True)
        if not link.is_symlink():link.symlink_to(script)
        print(f"Installed. Run {shlex.quote(str(link))} settings")
        sys.exit(0)
    if args.interactive:
        print("将安装到当前用户的 .codex，添加协作规则及用户 PATH，按需安装 pywin32。默认不启用外部服务。")
        desktop=input("创建桌面快捷方式？ [y/N] ").strip().lower()=="y"
    else:
        desktop=args.desktop
    try:
        import win32cred, win32com.client
    except ImportError:
        if os.getenv("AO_PIP_RESTARTED") or subprocess.call([sys.executable,"-m","pip","install","pywin32"]):
            sys.exit("Could not load pywin32. Check pip and your Python environment, then retry.")
        raise SystemExit(subprocess.call([sys.executable,"-X","utf8",__file__]+(["--desktop"] if desktop else [])+(["--standalone"] if args.standalone else []),
                                        env=dict(os.environ,AO_PIP_RESTARTED="1")))
    launch=install(home,args.standalone)
    integrate(launch,desktop)
    print("安装完成。请在新终端运行 agent-orchestra settings。" if args.standalone else "安装完成。请在 Codex 新会话中输入「打开协作设置」，或在新终端运行 agent-orchestra settings。")

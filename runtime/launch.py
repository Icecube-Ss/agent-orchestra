"""Start a private loopback editor. The parent exits before browser interaction."""
import os, queue, threading
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent

def start(context=None,agent='Antigravity'):
    flags=[] if context or (ROOT/"standalone").exists() else ["--codex-desktop"]
    env=os.environ.copy()
    if (ROOT/"standalone").exists() and (ROOT.parent.parent/".gemini/config/plugins/agent-orchestra/.managed").is_file():
        env.setdefault("CARD_AGENT_HOST","Antigravity")
    if context:
        import client_hosts
        env=client_hosts.editor_env(agent,context)
    child = subprocess.Popen(
        [sys.executable, "-X", "utf8", str(ROOT/"card-editor/editor.py"), *flags, "--serve"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        start_new_session=os.name!="nt",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), cwd=ROOT, env=env,
    )
    ready = queue.Queue()
    threading.Thread(target=lambda:ready.put(child.stdout.readline()),daemon=True).start()
    try:
        return ready.get(timeout=15).decode().strip()
    except queue.Empty:
        child.kill()
        child.wait()
        sys.exit("Editor startup timed out. Check your local Python installation.")

def open_local(url):
    import re
    if not re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}/#[A-Za-z0-9_-]{24,64}",url):
        return False
    if os.name=="nt":
        os.startfile(url)
        return True
    import webbrowser
    return webbrowser.open(url)

def interactive_agy():
    import clients
    exe=clients.agy()
    if not exe or not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit("Use an interactive terminal with the Antigravity CLI installed.")
    # Scope the signal to this TUI only. Never attach to a shared server or accept -p.
    return subprocess.call([exe,"--no-server"],env=dict(os.environ,ORCHESTRA_AGY_TUI="1"))

def main():
    import argparse, json
    sys.path.insert(0,str(ROOT/"card-editor"))
    parser=argparse.ArgumentParser()
    commands=parser.add_subparsers(dest="command",required=True)
    commands.add_parser("settings").add_argument("--iab",action="store_true")
    commands.add_parser("mcp").add_argument("--antigravity",action="store_true")
    import client_hosts
    client=commands.add_parser("client",help="Use a local client integration")
    client.add_argument("host",choices=sorted(client_hosts.PORTABLE))
    actions=client.add_subparsers(dest="action",required=True)
    for operation in ("settings","mcp","card","http"):
        actions.add_parser(operation)
    actions.add_parser("hook").add_argument("mode",choices=["chat","web","prepare"])
    for operation in ("menu","pick","select","send"):
        call=actions.add_parser(operation)
        call.add_argument("turn")
        if operation in ("select","send"):call.add_argument("card",type=int)
        if operation=="send":
            import task_fit
            call.add_argument("step",type=int)
            call.add_argument("--task-kind",choices=task_fit.WEIGHTS)
            call.add_argument("--selection",choices=["main","alt"])
    commands.add_parser("agy")
    commands.add_parser("agy-hook").add_argument("mode",choices=["chat","web"])
    commands.add_parser("choose")
    commands.add_parser("web")
    commands.add_parser("run")
    flow=commands.add_parser("card-step",allow_abbrev=False,help="Run a selected Codex lead-review step")
    flow.add_argument("turn")
    flow.add_argument("card",type=int)
    flow.add_argument("step",type=int,choices=(1,2,3))
    consent=flow.add_mutually_exclusive_group()
    consent.add_argument("--send",action="store_true")
    consent.add_argument("--confirm-review",action="store_true")
    flow.add_argument("--task-kind")
    flow.add_argument("--selection",choices=("main","alt"))
    flow.add_argument("--task-size",choices=("simple","complex"))
    flow.add_argument("--verify-move",nargs=2,action="append",default=[])
    commands.add_parser("usage").add_argument("--clear",action="store_true")
    migrate=commands.add_parser("import-plan")
    migrate.add_argument("path",type=Path)
    migrate.add_argument("--apply",action="store_true")
    migrate.add_argument("--bind",action="append",default=[],metavar="external:provider-1=external:target")
    commands.add_parser("rollback").add_argument("revision")
    args=parser.parse_args()
    if args.command=="client":
        import host_adapter
        return host_adapter.command(args,lambda context,host:open_local(start(context,host)),open_local)
    if args.command=="agy":sys.exit(interactive_agy())
    if args.command=="agy-hook":
        os.environ["CARD_AGENT_HOST"]="Antigravity"
        import antigravity_host
        return antigravity_host.run(args.mode,lambda context:open_local(start(context)),open_local)
    if args.command=="mcp" and args.antigravity:
        os.environ.update(CARD_AGENT_HOST="Antigravity",AO_PINNED_HOST="1")
    if args.command=="settings":
        url=start()
        if not url.startswith("http://127.0.0.1:"):
            sys.exit("Editor failed to start. Check Python and installation.")
        if args.iab:
            print(url)
        elif os.name=="nt":
            os.startfile(url)
        else:
            import webbrowser
            if not webbrowser.open(url):sys.exit("Browser unavailable. Use settings --iab in a private terminal.")
        return
    if args.command=="card-step":
        import bridge
        try:
            result=bridge.codex_step(args)
        except bridge.AntigravityStopped as exc:
            print(json.dumps(exc.detail))
            sys.exit(1)
    elif args.command=="usage":
        import usage
        if args.clear and (not sys.stdin.isatty() or input("清空本机用量记录？输入 CLEAR 确认。 ")!="CLEAR"):
            sys.exit("Cancelled")
        result=usage.summary(args.clear)
    elif args.command in ("import-plan","rollback"):
        import migration
        if args.command=="rollback":
            result=migration.rollback(args.revision)
        else:
            result=migration.import_plan(args.path,args.apply,dict(b.split("=",1) for b in args.bind))
    else:
        import bridge
        if args.command=="mcp":return bridge.mcp()
        if args.command=="web":
            import picker
            result=picker.choose()
        elif args.command=="run":result=bridge.run_terminal()
        else:result=bridge.terminal()
    print(json.dumps(result,ensure_ascii=False))

if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,OSError,IndexError) as exc:
        sys.exit(f"Operation stopped ({type(exc).__name__}). Check settings, bindings and input.")

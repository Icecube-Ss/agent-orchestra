"""Start a private loopback editor. The parent exits before browser interaction."""
import os, queue, threading
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent

def start():
    flags=[] if (ROOT/"standalone").exists() else ["--codex-desktop"]
    child = subprocess.Popen(
        [sys.executable, "-X", "utf8", str(ROOT/"card-editor/editor.py"), *flags, "--serve"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        start_new_session=os.name!="nt",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), cwd=ROOT,
    )
    ready = queue.Queue()
    threading.Thread(target=lambda:ready.put(child.stdout.readline()),daemon=True).start()
    try:
        return ready.get(timeout=15).decode().strip()
    except queue.Empty:
        child.kill()
        child.wait()
        sys.exit("Editor startup timed out. Check your local Python installation.")

def main():
    import argparse, json
    sys.path.insert(0,str(ROOT/"card-editor"))
    parser=argparse.ArgumentParser()
    commands=parser.add_subparsers(dest="command",required=True)
    commands.add_parser("settings").add_argument("--iab",action="store_true")
    commands.add_parser("mcp")
    commands.add_parser("choose")
    commands.add_parser("web")
    commands.add_parser("run")
    commands.add_parser("usage").add_argument("--clear",action="store_true")
    migrate=commands.add_parser("import-plan")
    migrate.add_argument("path",type=Path)
    migrate.add_argument("--apply",action="store_true")
    migrate.add_argument("--bind",action="append",default=[],metavar="external:provider-1=external:target")
    commands.add_parser("rollback").add_argument("revision")
    args=parser.parse_args()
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
    if args.command=="usage":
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

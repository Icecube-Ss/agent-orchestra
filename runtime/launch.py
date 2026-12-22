"""Start a private loopback editor. The parent exits before browser interaction."""
import os, queue, threading
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent

def start():
    child = subprocess.Popen(
        [sys.executable, "-X", "utf8", str(ROOT/"card-editor/editor.py"), "--codex-desktop", "--serve"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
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

if __name__ == "__main__":
    if sys.argv[1:] not in (["settings"], ["settings", "--iab"]):
        sys.exit("agent-orchestra settings [--iab]")
    url = start()
    if not url.startswith("http://127.0.0.1:"):
        sys.exit("Editor failed to start. Check Python and installation.")
    if "--iab" in sys.argv:
        print(url)
    else:
        os.startfile(url)

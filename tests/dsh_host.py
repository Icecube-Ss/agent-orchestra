"""Run the installed plugin with DSH's published event dispatcher and question service."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from antigravity_fixture import Fixture, TITLE, install

sdk = Path(os.environ["AO_DSH_SDK"]).resolve(strict=True)
node = shutil.which("node")
assert node, "Node.js required"

with tempfile.TemporaryDirectory(prefix="DSH Local ") as home:
    f = Fixture(home)
    vault = (f.editor/"vault.py").read_bytes()
    install(f.home/".codex", client="dsh")
    (f.editor/"vault.py").write_bytes(vault)
    # The settings handler is exercised with a real browser in host_browser.py.
    # This run verifies routing without touching a desktop or starting a long-lived service.
    source = f.launch.read_text(encoding="utf8")
    head, tail = source.split("def start(", 1)
    _, end = tail.split("def interactive_agy", 1)
    f.launch.write_text(head + """
def start(context,agent):
    assert agent == "DSH" and context[0]
    return "test"
def open_local(url):
    assert url == "test"
    (ROOT/"settings-called").touch()
    return True
def interactive_agy""" + end, encoding="utf8")
    env = {**f.env, "AO_DSH_SDK":str(sdk), "EXPECTED_TITLE":TITLE}
    run = subprocess.run([node, str(Path(__file__).resolve().with_suffix(".mjs"))],
                   env=env, cwd=f.work, timeout=90, capture_output=True, encoding="utf8",
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert run.returncode == 0, run.stderr[:1200]
    print(run.stdout.strip())
    assert (f.root/"settings-called").is_file()
    assert not (f.editor/"usage.sqlite3").exists()

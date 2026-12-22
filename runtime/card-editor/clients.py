"""Discovery shared by setup, health checks and execution."""
import os
import shutil
from pathlib import Path


def agy():
    if os.name == "nt":
        exe = Path(os.getenv("LOCALAPPDATA") or Path.home()/"AppData/Local")/"agy/bin/agy.exe"
        if exe.is_file():
            return str(exe)
    return shutil.which("agy")


def zcode():
    local = Path(os.getenv("LOCALAPPDATA") or Path.home()/"AppData/Local")
    roots = ([local/"Programs/ZCode", local/"ZCode"] if os.name == "nt" else
             [Path("/Applications/ZCode.app"), Path.home()/"Applications/ZCode.app", Path("/opt/ZCode"), Path("/opt/zcode")])
    if os.getenv("ZCODE_INSTALL_DIR"):
        roots = [Path(os.environ["ZCODE_INSTALL_DIR"]).expanduser()]
    for root in roots:
        if not root.is_absolute():
            continue
        for binary, resources in (("ZCode.exe", "resources"), ("Contents/MacOS/ZCode", "Contents/Resources"),
                                  ("zcode", "resources"), ("ZCode", "resources")):
            app = root/binary
            entry = root/resources/"glm/zcode.cjs"
            config = root/resources/"config/provider/zcode-builtin.json"
            if app.is_file() and os.access(app, os.X_OK) and entry.is_file() and config.is_file():
                return app, entry, config
    return None

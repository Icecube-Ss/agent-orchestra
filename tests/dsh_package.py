"""Optional DSH bundle test. Use the Web profile in a disposable DSH_HOME only."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from antigravity_fixture import install, isolated_env


def test():
    node = Path(os.getenv("AO_NODE") or shutil.which("node")).resolve(strict=True)
    entry = Path(os.environ["AO_DSH_CLI"]).resolve(strict=True)
    pnpm = shutil.which("pnpm")
    if not pnpm:
        raise SystemExit("pnpm is required for this optional test")
    name = "agent-orchestra-dsh"
    with tempfile.TemporaryDirectory(prefix="AO DSH ") as tmp:
        home = Path(tmp).resolve()
        root = install(home/".codex", client="dsh").parent
        package = root/"hosts"/"dsh"/(name+".tgz")
        env = isolated_env(home)
        path = os.pathsep.join((str(node.parent), str(Path(pnpm).parent), env["PATH"], os.defpath))
        env.update(PATH=path, DSH_HOME=str(home/".dsh"), CI="true", NO_COLOR="1",
                   XDG_CACHE_HOME=str(home/".cache"), PNPM_HOME=str(home/"pnpm-home"),
                   npm_config_userconfig=str(home/".npmrc"), npm_config_cache=str(home/".npm-cache"),
                   npm_config_ignore_scripts="true")

        def cli(*args):
            result = subprocess.run([node, entry, *args], cwd=home, env=env,
                                    stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode:
                raise AssertionError(f"DSH {args[:4]} failed ({result.returncode})")
            return result.stdout.decode("utf8")
        print("DSH CLI", cli("--version").strip())
        base = cli("--profile", "web", "--dump-config")
        assert name not in base
        cli("plugin", "--profile", "web", "add", str(package))
        assert name in cli("plugin", "--profile", "web", "list")
        assert cli("--profile", "web", "--dump-config").count("id: "+name) == 1
        cli("plugin", "--profile", "web", "remove", name)
        assert name not in cli("--profile", "web", "--dump-config")
        print("PASS Web profile install, list, single registration and removal")


if __name__ == "__main__":
    test()

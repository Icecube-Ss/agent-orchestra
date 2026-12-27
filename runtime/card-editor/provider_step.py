"""Run one already-authorized step with a concrete card policy."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import providers
import task_fit
from task_input import SECRET

ROOT = Path(__file__).resolve().parent


def child_env(part):
    safe = {"PATH","HOME","USERPROFILE","HOMEDRIVE","HOMEPATH","LOCALAPPDATA","APPDATA","TEMP","TMP","TMPDIR",
            "SYSTEMROOT","WINDIR","SYSTEMDRIVE","PATHEXT","COMSPEC","PROGRAMFILES","PROGRAMFILES(X86)",
            "LANG","LC_ALL","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_RUNTIME_DIR","DBUS_SESSION_BUS_ADDRESS",
            "HTTP_PROXY","HTTPS_PROXY","NO_PROXY","SSL_CERT_FILE","SSL_CERT_DIR"}
    if part["service"] == "OpenAI API":
        safe.update(("OPENAI_API_KEY","OPENAI_MODEL"))
    if part["service"] in ("ZCode", "ZCode API Key"):
        safe.update(("ZCODE_INSTALL_DIR","ZCODE_PERSONAL_PROVIDER_CONFIG_FILE","ZCODE_CREDENTIALS_FILE"))
    return dict({k:v for k,v in os.environ.items() if k.upper() in safe}, ORCHESTRA_ROLE=part["role"])


def invoke(part, text):
    service = part["service"]
    args = [sys.executable, "-X", "utf8"]
    adapters = {"Antigravity":"google-ai", "ZCode":"zcode-ai", "ZCode API Key":"zcode-ai", "Ark DeepSeek":"ark-deepseek"}
    if service in adapters:
        args.append(str(providers.SKILLS/adapters[service]/"scripts/invoke.py"))
        if service == "ZCode API Key":
            args.append("--api-key-profile")
    else:
        args.append(str(ROOT/"providers.py"))
        if re.fullmatch("external:[a-z][a-z0-9-]{0,39}",service):
            args.extend(["--external",service])
        else:
            flags = {v:k for k,v in providers.direct.FLAGS.items()}
            flags.update({"Codex CLI":"--codex","OpenAI API":"--api"})
            args.append(flags[service])
    if part["policy"] != "inherit":
        if part["policy"] not in ("main","alt","smart"):
            raise ValueError("Invalid policy")
        args.extend(["--card-policy",part["policy"]])
    env = child_env(part)
    decision = part.get("decision")
    if decision:
        env["AO_EXECUTION_PIN"] = task_fit.pin(service, part["policy"],
                                                decision["requested_model"], decision["effort"])
    result = subprocess.run(args, input=text.encode(), capture_output=True, timeout=1950,
                            creationflags=providers.SILENT, env=env)
    if result.returncode:
        raise ValueError("Provider failed")
    body = json.loads(result.stdout)
    answer = body.get("response")
    if not isinstance(answer,str) or not answer.strip() or SECRET.search(answer):
        raise ValueError("Missing or sensitive reply")
    result = dict(service=service, response=answer, fallback=body.get("fallback_reason")=="quota_exhausted")
    if decision:
        result.update(decision=decision, sent=True)
    return result

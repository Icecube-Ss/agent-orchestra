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


class AntigravityStopped(ValueError):
    """An incomplete step must not become a valid answer for the next role."""
    def __init__(self, body):
        super().__init__("Antigravity stopped. Verify changes before takeover.")
        self.detail = {"service": "Antigravity", "error": str(self)}
        for key in ("status", "report_status", "execution_status", "reason"):
            value = body.get(key)
            if isinstance(value, str) and re.fullmatch("[a-zA-Z_]{1,32}", value):
                self.detail[key] = value
        progress = body.get("progress")
        if isinstance(progress, dict) and type(progress.get("cleanup_confirmed")) is bool:
            self.detail["cleanup_confirmed"] = progress["cleanup_confirmed"]
        verification = body.get("verification")
        pairs = verification.get("pairs") if isinstance(verification, dict) else None
        if isinstance(pairs, list) and all(s in ("moved", "unchanged", "unknown") for s in pairs):
            self.detail["moves"] = pairs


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


def invoke(part, text, *, task_size=None, verify_move=()):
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
    if task_size or verify_move:
        if service != "Antigravity":
            raise ValueError("Monitoring flags require Antigravity")
        if task_size:
            args.extend(["--task-size", task_size])
        for source, target in verify_move:
            args.extend(["--verify-move", source, target])
    env = child_env(part)
    decision = part.get("decision")
    if decision:
        env["AO_EXECUTION_PIN"] = task_fit.pin(service, part["policy"],
                                                decision["requested_model"], decision["effort"])
    # Only the adapter's redacted progress goes to stderr. Keep stdout as one JSON reply.
    result = subprocess.run(args, input=text.encode(), stdout=subprocess.PIPE,
                            stderr=None if service == "Antigravity" else subprocess.PIPE, timeout=1950,
                            creationflags=providers.SILENT, env=env)
    if result.returncode and service != "Antigravity":
        raise ValueError("Provider failed")
    body = json.loads(result.stdout)
    if service == "Antigravity" and (result.returncode or body.get("status") != "SUCCESS"):
        raise AntigravityStopped(body)
    answer = body.get("response")
    if not isinstance(answer,str) or not answer.strip() or SECRET.search(answer):
        raise ValueError("Missing or sensitive reply")
    result = dict(service=service, response=answer, fallback=body.get("fallback_reason")=="quota_exhausted")
    if service == "Antigravity":
        result.update(execution_status=body.get("execution_status"), report_status=body.get("report_status"))
    if decision:
        result.update(decision=decision, sent=True)
    return result

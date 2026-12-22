"""Resolve native ZCode profiles by channel. Never export provider credentials."""
import json, os, re
from pathlib import Path
KEY="ZCode API Key"
TEMPLATES={"zai-api":"Z.AI Coding Plan","bigmodel-api":"BigModel Coding Plan",
           "zai-standard-api":"Z.AI Standard API","bigmodel-standard-api":"BigModel Standard API"}

def config():
    path=Path(os.getenv("ZCODE_PERSONAL_PROVIDER_CONFIG_FILE") or Path.home()/".zcode/v2/provider_config.json")
    try:return json.loads(path.read_text(encoding="utf-8-sig"))["config"]
    except (OSError,ValueError,KeyError,TypeError):return {}

def profiles(c):
    current=c.get("defaultModelSelection",{})
    channels={}
    for rule in [*c.get("providerConfigRules",{}).get("providerRules",[]),current]:
        pid=rule.get("providerId","")
        if not re.fullmatch(r"[a-zA-Z0-9:._-]{1,100}",pid) or pid in channels:continue
        template=rule.get("templateId",pid)
        sub=pid.startswith(("account:bigmodel-","account:zai-"))
        if not sub and template not in TEMPLATES:continue
        cfg=rule.get("config",{})
        names=([current.get("modelId")] if current.get("providerId")==pid else [])+list(cfg.get("modelOrder") or cfg.get("personalModelIds") or [])
        names=list(dict.fromkeys(m for m in names if isinstance(m,str) and re.fullmatch(r"[A-Za-z0-9._:/-]{1,128}",m)))
        if names:channels[pid]=dict(sub=sub,models=names,name=pid if sub else TEMPLATES[template])
    return channels

def subscription(c):
    active=c.get("defaultModelSelection",{}).get("providerId")
    ids=[k for k,v in profiles(c).items() if v["sub"]]
    return active if active in ids else (ids[0] if len(ids)==1 else None)

def keys(c):
    return {k:v for k,v in profiles(c).items() if not v["sub"]}

def ready(prefs,c):
    k=prefs.get("zkey",{})
    return k.get("model") in keys(c).get(k.get("provider"),{}).get("models",[])

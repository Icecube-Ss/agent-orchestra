"""Host identity is presentation metadata. It is never proof of user consent."""
import os
import uuid

LABELS={
    "codex":"Codex", "antigravity":"Antigravity", "zcode":"ZCode",
    "qoder":"Qoder", "qoder-cn":"Qoder", "workbuddy":"WorkBuddy",
    "trae":"TRAE", "trae-cn":"TRAE", "dsh":"DSH", "qwen-go":"千问 Go",
    "doubao":"豆包", "doubao-office":"豆包办公",
}
NATIVE={"zcode","workbuddy","qoder","qoder-cn","trae","trae-cn"}
PORTABLE=set(LABELS)-{"codex","antigravity"}
AGY_NAMES={"antigravity","antigravity-client","antigravity-cli","antigravity-ide","google antigravity","agy"}
ALIASES={
    **LABELS, **{v.casefold():v for v in LABELS.values()},
    **dict.fromkeys(AGY_NAMES,"Antigravity"),
    "codex-cli":"Codex", "codex-desktop":"Codex",
    "zcode-cli":"ZCode", "zcode-desktop":"ZCode",
    "workbuddy-desktop":"WorkBuddy", "workbuddy-client":"WorkBuddy",
    "qodercli":"Qoder","qoderclicn":"Qoder","qoder-cli":"Qoder",
    "trae-ide":"TRAE","trae ide":"TRAE","trae cn":"TRAE",
    "deepseek-harness":"DSH","dsh-desktop":"DSH",
    "千问go":"千问 Go", "qwen go":"千问 Go", "qwengo":"千问 Go",
    "qwenwork":"千问 Go","qwenwork-cn":"千问 Go","千问办公":"千问 Go",
    "doubao-desktop":"豆包","doubao-work":"豆包办公","doubao work":"豆包办公",
    "豆包工作":"豆包办公",
}


def identify(name):
    return ALIASES.get(name.strip().casefold()) if isinstance(name,str) else None


def scoped(agent):
    return agent in set(LABELS.values())-{"Codex"}


def thread_id(client,session):
    # Avoid collisions with real Codex UUIDs or similarly named sessions on other hosts.
    return str(uuid.uuid5(uuid.NAMESPACE_URL,"agent-orchestra/"+client+"/"+session))


def editor_env(agent,context):
    values=dict(os.environ,CARD_AGENT_HOST=agent)
    if scoped(agent):
        values.pop("CODEX_THREAD_ID",None)
        values.update(AO_THREAD=context[0],AO_FOLDER=context[1])
    return values

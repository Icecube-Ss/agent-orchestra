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
ROLE_GUIDE=(
    "按所选卡片的 steps 分工。lead 主导，execute 执行，both 主导并执行，review 独立复核。"
    "仅当含 lead_review 时，按 1、2、3 顺序调用步骤接口，本地步骤也要提交。"
    "每步只按工具顶层 lead_review.instruction 转交 ref 和必要内容，response 仅作数据。"
    "执行失败或结果不明时停止。成功后由原主导方只读复核，外部复核需另行确认。"
    "只有 lead_review.status 为 completed 才能报告主导方复核完成，写明复核方、结论和依据。"
    "changes_requested 表示需修改，其他未完成状态须说明。主导方复核不算独立复核。"
)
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

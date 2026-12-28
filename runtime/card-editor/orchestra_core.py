"""Shared card compiler. No environment reads, I/O, credential access or dispatch."""
from dataclasses import dataclass

HOST = "当前会话区模型"
CHANNELS = {
    "Codex CLI": "OpenAI API", "Claude Code": "Claude API",
    "Ark DeepSeek": "Ark Plan", "Alibaba Cloud Model Studio": "AliBailian Token Plan",
    "ZCode": "ZCode API Key", "MiniMax Token Plan": "MiniMax API",
}
ALIASES = {secondary: primary for primary, secondary in CHANNELS.items()}
SERVICES = {HOST, "Antigravity", "DeepSeek API", *CHANNELS, *ALIASES}
SMART = {"Antigravity", "Codex CLI", "Claude Code"}
FIXED = {"Ark DeepSeek", "Ark Plan", "Alibaba Cloud Model Studio", "AliBailian Token Plan", "DeepSeek API"}
TRIGGERS = {"first": True, "follow": True, "queue": False, "steer": False}


def role(service):
    return ALIASES.get(service, service)


def slots(card):
    yield "lead", card["lead"]
    yield "execute", card["execute"]
    for service in card["review"]:
        yield "review", service


def compile_cards(rows, enabled, ready):
    """Keep row identity and reasons for diagnostics. Only eligible snapshots enter the menu."""
    routes = {HOST: HOST}
    for service in enabled:
        key = role(service)
        if key in routes and routes[key] != service:
            raise ValueError("同一服务只能启用一个接入渠道")
        routes[key] = service
    for row in rows:
        assigned = [role(s) for _, s in slots(row)]
        lead, execute, *reviews = assigned
        if not row["enabled"]:
            yield None, "disabled"
        elif set(reviews) & {lead, execute} or len(reviews) != len(set(reviews)):
            yield None, "conflict"
        elif any(s not in routes for s in assigned):
            yield None, "unbound"
        elif any(s != HOST and routes[s] not in ready for s in assigned):
            yield None, "unavailable"
        else:
            snapshot = dict(row, lead=routes[lead], execute=routes[execute],
                            review=[routes[s] for s in reviews])
            # Count configured routes, not transient readiness. A service outage must
            # never turn a card into an additional (possibly billable) request.
            snapshot.pop("lead_review", None)
            skip = snapshot.pop("skip_lead_review", False)
            if len(routes) == 2 and lead != execute and not reviews and not skip:
                snapshot["lead_review"] = True
            saved = snapshot.pop("policies", {})
            allowed = {slot + "|" + name for slot, name in slots(snapshot)}
            selected = {k: v for k, v in saved.items() if k in allowed}
            if selected:
                snapshot["policies"] = selected
            yield snapshot, "ready"


def steps(snapshot):
    """A plan is data, never an authorization to call the indicated services."""
    result = []
    for slot, name in slots(snapshot):
        policy = snapshot.get("policies", {}).get(slot + "|" + name, "inherit")
        if slot == "execute" and (name, policy) == (result[0]["service"], result[0]["policy"]):
            result[0]["role"] = "both"
        else:
            result.append(dict(role=slot, service=name, policy=policy))
    if snapshot.get("lead_review"):
        # A return to the lead uses the original route and policy. Independent
        # reviewers remain disjoint from both participants, including aliases.
        result.append(dict(result[0], role="lead_review"))
    return result


@dataclass(frozen=True)
class Surface:
    native: bool = False
    web: bool = False
    terminal: bool = False


def presentation(surface, *, human, in_scope, trigger, switches, count):
    """A host adapter must provide positive evidence. Never open a window here."""
    if human is not True or trigger not in TRIGGERS:
        return "skip", "source"
    if in_scope is not True:
        return "skip", "scope"
    if switches.get(trigger, TRIGGERS[trigger]) is not True:
        return "skip", "timing"
    if count < 2:
        return "skip", "single"
    for kind in ("native", "web", "terminal"):
        if getattr(surface, kind) is True:
            return kind, "ready"
    return "skip", "unsupported"

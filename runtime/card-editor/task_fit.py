"""Execution-only task fit. No network, prompt parsing or provider access."""
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import re

ARK = "Ark DeepSeek"
AG = "Antigravity"
BAILIAN = ("Alibaba Cloud Model Studio", "AliBailian Token Plan")
SUPPORTED = (ARK, *BAILIAN, AG)
FIELDS = ("taskFit", "reserve", "reserveEffort")
# Shared with the editor. These are product heuristics, not a benchmark ranking.
WEIGHTS = {
    "doc":      [45, 0, 0, 15, 0, 40],
    "code":     [25, 65, 0, 10, 0, 0],
    "build":    [25, 55, 0, 20, 0, 0],
    "data":     [20, 0, 65, 15, 0, 0],
    "research": [0, 0, 0, 20, 45, 35],
    "reason":   [75, 0, 10, 15, 0, 0],
    "long":     [25, 0, 10, 50, 0, 15],
}
# Only version-specific aliases. Never treat a Pro, Flash or floating endpoint
# as another release. Subscription effort is a dispatch setting, not a score.
ARK_ALIASES = {f"deepseek-v4-1-flash-26{d}": f"deepseek-v4.1-flash-{d}"
               for d in ("1017", "1214")}
AG_ALIASES = {
    "gemini-4-carbon": "gemini-4-carbon", "gemini-4-neon": "gemini-4-neon",
    "gemini-4-hydrogen": "gemini-4-hydrogen", "gemini-helium": "gemini-helium",
    **{f"claude-{name}-{v.replace('.', '-')}": f"claude-{name}-{v}"
       for name in ("sonnet", "opus", "haiku") for v in ("5.5", "5.6")},
}


@lru_cache(maxsize=1)
def catalog():
    # Keep unrelated settings usable if an installation is missing its score file.
    # A partial or reordered table must never silently drive model selection.
    axes = ["reasoning", "coding", "data_analysis", "long_agentic", "browser", "research"]
    try:
        source = json.loads(Path(__file__).with_name("livebench.json").read_bytes())
        if (source["axes"] != axes or not isinstance(source["scores"], dict)
                or not source["scores"] or not isinstance(source["release"], str)
                or not isinstance(source["source"], str)):
            raise ValueError("Invalid benchmark snapshot")
        for values in source["scores"].values():
            if (not isinstance(values, list) or len(values) != 6 or
                    not all(type(v) in (float, int) and math.isfinite(v) and 0 <= v <= 100 for v in values)):
                raise ValueError("Invalid benchmark data")
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        source = dict(source="LiveBench", release="", scores={}, axes=axes)
    return dict(source, weights=WEIGHTS, ark=ARK_ALIASES, ag=AG_ALIASES)


def preferences(service, data, presets=None):
    """Validate before saving the connection. Reserve is never eligible at runtime."""
    if not any(k in data for k in FIELDS):
        return {}
    if service not in SUPPORTED or type(data.get("taskFit")) is not bool:
        raise ValueError("Invalid task fit service or setting")
    reserve, effort = data.get("reserve", ""), data.get("reserveEffort", "")
    if not isinstance(reserve, str) or not isinstance(effort, str):
        raise ValueError("Invalid reserve model")
    reserve = reserve.strip()
    result = {"taskFit": data["taskFit"]}
    if reserve:
        if service == AG or not data.get("backup", "").strip():
            raise ValueError("请先选择备选模型，再设置次选模型")
        if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,126}", reserve)
                or reserve.lower().startswith(("sk-", "ark-", "ghp_", "github_pat_"))):
            raise ValueError("请检查次选模型 ID")
        if reserve.lower() in (data["model"].strip().lower(), data["backup"].strip().lower()):
            raise ValueError("次选模型不能与主备模型重复")
        levels = (presets or {}).get(reserve, ("none", "low", "medium", "high", "xhigh", "max"))
        if effort and effort not in levels:
            raise ValueError("请选择该模型支持的思考强度")
        result.update(reserve=reserve, reserveEffort=effort)
    elif effort:
        raise ValueError("缺少次选模型")
    return result


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def benchmark_id(service, model):
    key = model.lower()
    if service == ARK:
        key = ARK_ALIASES.get(key, key)
    elif service == AG:
        base = re.sub(r"-(low|medium|high|xhigh|max|ultra)$", "", key)
        key = AG_ALIASES.get(base, key)
    return key if key in catalog()["scores"] else None


def candidates(service, settings):
    if service == AG:
        pair = [(settings.get("primaryId"), ""), (settings.get("backupId"), "")]
    elif service == ARK:
        pair = [(settings.get("model"), settings.get("arkEffort", "")),
                (settings.get("arkBackup"), settings.get("arkBackupEffort", ""))]
    else:
        pair = [(settings.get("model"), settings.get("effort", "")),
                (settings.get("backup"), settings.get("backupEffort", ""))]
    if not pair[0][0] or (pair[1][0] and pair[0][0].casefold() == pair[1][0].casefold()):
        raise ValueError("Invalid execution candidates")
    return [{"model": model, "effort": effort, "benchmark": benchmark_id(service, model)}
            for model, effort in pair if model]


def decorate(row, cfg, state, revision):
    """Overlay only a separate executor. Never split a combined role into two paid calls."""
    service = row["execute"]
    if row["lead"] == service or service not in SUPPORTED:
        return row
    if service == ARK:
        settings = cfg
    elif service == AG:
        settings = cfg.get("routes", {}).get(AG, {})
    else:
        settings = state.get(service, {})
    if settings.get("taskFit") is not True:
        return row
    options = candidates(service, settings)
    ref = digest([revision, row, options, settings.get("url", ""), catalog()])
    policies = {**row.get("policies", {}), "execute|" + service: "task_fit"}
    return dict(row, policies=policies, task_fit=dict(ref=ref, candidates=options))


def score(key, kind):
    # Tenths with integer weights. A tie at the precision shown favors the primary.
    points = catalog()["scores"][key]
    return (sum(round(p * 10) * w for p, w in zip(points, WEIGHTS[kind])) + 50) // 100 / 10


def resolve(fit, kind=None, selection=None):
    """The lead supplies a task class, never a model ID, URL or arbitrary weights."""
    items = fit["candidates"]
    if (not 1 <= len(items) <= 2 or selection not in (None, "main", "alt")
            or kind is not None and kind not in WEIGHTS):
        raise ValueError("Invalid task fit request")
    values = None
    if kind and all(v["benchmark"] for v in items):
        values = [score(v["benchmark"], kind) for v in items]
    if selection:
        index, reason = int(selection == "alt"), "user_choice"
    elif len(items) == 1:
        index, reason = 0, "only_primary"
    elif values is None:
        return dict(needs_selection=True, sent=False, candidates=items,
                    reason="missing_scores" if kind else "unknown_task")
    else:
        index = int(values[1] > values[0])
        reason = "tie" if values[1] == values[0] else "task_fit"
    if index >= len(items):
        raise ValueError("No backup configured")
    return dict(kind=kind, policy=("main", "alt")[index], reason=reason, scores=values,
                requested_model=items[index]["model"], effort=items[index]["effort"])


def resolve_part(part, kind=None, selection=None):
    if part["role"] != "execute" or part["service"] not in SUPPORTED or part["policy"] != "task_fit":
        raise ValueError("Task fit is only available for an opted-in executor")
    result = resolve(part["task_fit"], kind, selection)
    if result.get("needs_selection"):
        return None, result
    return dict(part, policy=result["policy"], decision=result), result


def pin(service, policy, model, effort):
    return digest([service, policy, model, effort])


def verify(service, policy, model, effort, *, enabled):
    """The adapter checks the resolved slot again immediately before sending."""
    expected = os.environ.get("AO_EXECUTION_PIN")
    if expected and (enabled is not True or policy not in ("main", "alt")
                     or expected != pin(service, policy, model, effort)):
        raise ValueError("Execution model changed. Select the card again.")

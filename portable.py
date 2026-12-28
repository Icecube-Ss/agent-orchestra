"""Agent Orchestra portable routing lab. All results are dry runs, never grants."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
PAGE = "OrchestraLab-20261222-Codex-V0.4.html"
if not hasattr(__loader__, "archive") and (ROOT/"runtime/card-editor").is_dir():
    sys.path.insert(0, str(ROOT / "runtime/card-editor"))

from orchestra_core import (HOST, CHANNELS, SERVICES, FIXED, SMART, TRIGGERS, Surface,
                             compile_cards, presentation, slots, steps, role)

SCHEMA = "orchestra.plan/1"
SURFACES = {
    "desktop": Surface(native=True, web=True),
    "web": Surface(web=True),
    "terminal": Surface(terminal=True),
    "none": Surface(),
}


def example():
    def card(lead=HOST, execute=HOST, review=(), policies=None):
        return dict(lead=lead, execute=execute, review=list(review), enabled=True,
                    policies=policies or {})
    return dict(enabled=["ZCode", "Antigravity", "DeepSeek API"], rows=[
        card(),
        card(review=["ZCode"]),
        card(execute="ZCode", review=["Antigravity"], policies={"review|Antigravity": "smart"}),
        card(execute="DeepSeek API", review=["ZCode"], policies={"execute|DeepSeek API": "main"}),
        card(lead="Antigravity", execute="Antigravity", review=[HOST]),
    ])


def check(condition):
    if not condition:
        raise ValueError("Invalid or unsupported card configuration")


def service(value):
    check(isinstance(value, str) and (value in SERVICES or
          re.fullmatch(r"external:[a-z][a-z0-9-]{0,39}", value)))
    return value


def normalize(data):
    try:
        return _normalize(data)
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Missing or invalid fields") from error


def _normalize(data):
    """Project v0.3 settings into a non-executable allowlist. Never copy raw labels or profile data."""
    check(isinstance(data, dict))
    imported = "schema" in data
    check(not imported or data["schema"] == SCHEMA)
    rows = data["rows"]
    check(isinstance(rows, list) and 1 <= len(rows) <= 500)
    result = []
    for row in rows:
        check(isinstance(row, dict) and isinstance(row["review"], list)
              and type(row["enabled"]) is bool and len(row["review"]) <= 100)
        policies = row.get("policies", {})
        check(isinstance(policies, dict))
        safe = {}
        for key, mode in policies.items():
            slot, _, name = key.partition("|")
            check(slot in ("lead", "execute", "review") and name in FIXED | SMART)
            check(mode in ("main", "alt") or (mode == "smart" and name in SMART))
            safe[key] = mode
        check(type(row.get("skip_lead_review", False)) is bool)
        result.append(dict(lead=service(row["lead"]), execute=service(row["execute"]),
                           review=[service(s) for s in row["review"]],
                           enabled=row["enabled"], policies=safe))
        if row.get("skip_lead_review"):
            result[-1]["skip_lead_review"] = True
    first = result[0]
    check(first["enabled"] and first["lead"] == first["execute"] == HOST
          and not first["review"] and not first["policies"] and not first.get("skip_lead_review"))
    wanted = data["requested" if imported else "enabled"]
    check(isinstance(wanted, list) and HOST not in wanted and len(wanted) <= 500)
    requested = list(dict.fromkeys(service(s) for s in wanted))
    # Even user-provided provider IDs can contain personal information.
    aliases = {}
    def alias(name):
        if name in SERVICES:
            return name
        return aliases.setdefault(name, f"external:provider-{len(aliases) + 1}")

    requested = [alias(name) for name in requested]
    for row in result:
        row["lead"] = alias(row["lead"])
        row["execute"] = alias(row["execute"])
        row["review"] = [alias(name) for name in row["review"]]
    scope = data.get("scope", {})
    check(isinstance(scope, dict) and type(scope.get("default", True)) is bool)
    flags = scope.get("triggers", {})
    check(isinstance(flags, dict) and all(k in TRIGGERS and type(v) is bool for k, v in flags.items()))
    counts = {}
    for kind in ("folders", "threads"):
        if imported:
            n = data["omitted"][kind]
            check(type(n) is int and 0 <= n <= 1048576)
        else:
            check(isinstance(scope.get(kind, {}), dict))
            n = len(scope.get(kind, {}))
        counts[kind] = n
    return dict(schema=SCHEMA, rows=result, requested=requested, omitted=counts,
                scope=dict(default=scope.get("default", True), triggers={**TRIGGERS, **flags}))


def report(plan, demo=False):
    requested = plan["requested"]
    blocked = {s for a,b in CHANNELS.items() if a in requested and b in requested for s in (a,b)}
    enabled = [s for s in requested if s not in blocked]
    cards = []
    for i, (row, (snapshot, reason)) in enumerate(zip(plan["rows"], compile_cards(
            plan["rows"], enabled, set(enabled))), 1):
        candidates = [s for _, s in slots(row)]
        if reason == "unbound" and blocked.intersection(candidates):
            reason = "channels"
        inherited = []
        if snapshot:
            for slot, current in slots(snapshot):
                if slot + "|" + current in row["policies"]:
                    continue
                if any(k == slot and role(s) == role(current)
                       for k, s in (key.split("|", 1) for key in row["policies"])):
                    inherited.append(current)
        cards.append(dict(number=i, status=reason, steps=steps(snapshot) if snapshot else [],
                          otherChannelPolicy=list(dict.fromkeys(inherited)),
                          roles=[dict(role=slot, service=name) for slot, name in slots(row)]
                          if not snapshot else []))
    modes = {}
    for name, surface in SURFACES.items():
        modes[name] = {}
        for trigger in [*TRIGGERS, "background"]:
            modes[name][trigger] = [presentation(
                surface, human=trigger in TRIGGERS, trigger=trigger, count=count,
                in_scope=plan["scope"]["default"], switches=plan["scope"]["triggers"]
            ) for count in (1, 2)]
    return dict(demo=demo, dryRun=True, readiness="assumed", scopeMode="global-only",
                cards=cards, services=enabled,
                conflicts=sorted(blocked), omitted=plan["omitted"], modes=modes)


def read_plan(path):
    with path.open("rb") as stream:
        raw = stream.read(1048577)
    check(len(raw) <= 1048576)
    return normalize(json.loads(raw.decode("utf-8-sig")))


def html(data):
    if hasattr(__loader__, "archive"):
        with zipfile.ZipFile(__loader__.archive) as app:
            page = app.read(PAGE).decode("utf8")
    else:
        page = (ROOT / "docs" / PAGE).read_text(encoding="utf8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    start, end = '<script type="application/json" id="report">', "</script>"
    before, sep, tail = page.partition(start)
    check(sep and end in tail)
    return before + start + payload + end + tail.split(end, 1)[1]


def write_new(path, content):
    # Never overwrite live options, even when input and output paths coincide.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf8", newline="\n") as stream:
        stream.write(content)


def choose(data):
    if not sys.stdin.isatty():
        raise ValueError("Interactive terminal required")
    print("Preview only. Global rules, no workspace or thread overrides.", file=sys.stderr)
    choices = {c["number"]: c for c in data["cards"] if c["status"] == "ready"}
    mode, reason = data["modes"]["terminal"]["follow"][int(len(choices) > 1)]
    if mode == "skip":
        return dict(dryRun=True, status=reason)
    print("DRY RUN · No requests will be sent. Assume requested services are ready.", file=sys.stderr)
    for n, c in choices.items():
        print(n, " / ".join(s["role"] + " · " + s["service"] + " [" + s["policy"] + "]"
                            for s in c["steps"]), file=sys.stderr)
        if c["otherChannelPolicy"]:
            print("  Ignoring policy for a different channel. Using service settings.", file=sys.stderr)
    print("Card number (Enter to cancel): ", end="", file=sys.stderr, flush=True)
    answer = sys.stdin.readline().strip()
    if not answer or not answer.isdecimal() or int(answer) not in choices:
        return dict(dryRun=True, status="cancelled")
    return dict(dryRun=True, selection=choices[int(answer)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true")
    source.add_argument("--config", type=Path, help="explicit options.json or exported plan")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export", type=Path, help="create a new, unbound migration plan (.json)")
    mode.add_argument("--html", type=Path, help="create an offline routing preview (.html)")
    mode.add_argument("--choose", action="store_true", help="terminal dry run for a manual follow-up")
    args = parser.parse_args()
    try:
        plan = normalize(example()) if args.demo else read_plan(args.config)
        data = report(plan, args.demo)
        if args.export:
            check(args.export.suffix.lower() == ".json")
            write_new(args.export, json.dumps(plan, ensure_ascii=False, indent=2))
        elif args.html:
            check(args.html.suffix.lower() == ".html")
            write_new(args.html, html(data))
        else:
            print(json.dumps(choose(data) if args.choose else data, ensure_ascii=False, indent=2))
    except FileExistsError:
        parser.exit(2, "Output exists. Choose a new file.\n")
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        parser.exit(2, "Check the input schema, output path and terminal. No services called.\n")


if __name__ == "__main__":
    main()

"""Codex handoff for a user-selected task-fit card. Preview unless --send is explicit."""
import argparse
import json
import os
import re
import sys

import editor
import model_settings
import provider_step
import providers
import task_fit
from task_input import read_task


def selected(ref):
    if not re.fullmatch("[0-9a-f]{64}", ref) or os.environ.get("ORCHESTRA_ROLE"):
        raise ValueError("Invalid execution reference")
    before = editor.revision()
    rows, enabled = editor.config()
    state = providers.detect()
    if providers.direct.CODE in enabled:
        state[providers.direct.CODE]["ok"] = providers.direct.claude()
    if providers.CLI in enabled:
        state[providers.CLI]["ok"] = providers.subscribed()
    cards = editor.menu(rows, enabled, state)
    matches = [entry for entry in model_settings.render(cards, state=state)
               if entry.get("task_fit", {}).get("ref") == ref]
    if len(matches) != 1 or editor.revision() != before:
        raise ValueError("Card or models changed. Choose again.")
    card = matches[0]
    return dict(role="execute", service=card["execute"], policy="task_fit", task_fit=card["task_fit"])


def run(ref, kind, selection, send, *, task_size=None, verify_move=()):
    # Read stdin before resolving so edits made while the lead was working invalidate the reference.
    if send:
        text = read_task()
        if not text:
            raise ValueError("No task supplied")
    step = selected(ref)
    if (task_size or verify_move) and step["service"] != "Antigravity":
        raise ValueError("Monitoring flags require Antigravity")
    part, decision = task_fit.resolve_part(step, kind, selection)
    if part is None or not send:
        return dict(decision, service=step["service"], sent=False)
    return provider_step.invoke(part, text, task_size=task_size, verify_move=verify_move)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--ref", required=True)
    parser.add_argument("--kind", choices=task_fit.WEIGHTS)
    parser.add_argument("--selection", choices=("main", "alt"), help="Only for a user's explicit one-time choice")
    parser.add_argument("--task-size", choices=("simple", "complex"))
    parser.add_argument("--verify-move", nargs=2, metavar=("SOURCE", "TARGET"), action="append", default=[])
    parser.add_argument("--send", action="store_true", help="Send the approved task from UTF-8 stdin once")
    args = parser.parse_args()
    try:
        result = run(args.ref, args.kind, args.selection, args.send,
                     task_size=args.task_size, verify_move=args.verify_move)
        print(json.dumps(result, ensure_ascii=False))
    except provider_step.AntigravityStopped as exc:
        print(json.dumps(exc.detail))
        sys.exit(1)
    except Exception:
        sys.exit("Task fit stopped. Check the selected card, saved models and provider. Do not retry automatically.")

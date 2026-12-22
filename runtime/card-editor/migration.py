"""Import a portable plan only into an unconfigured runtime. Keep a rollback copy."""
import json
import os
import tempfile
from pathlib import Path

import card_scope
import editor
import external
from orchestra_core import slots, HOST, role
from portable import read_plan


def import_plan(source, apply=False, bindings=None):
    plan = read_plan(Path(source))
    bindings = bindings or {}
    rows = editor.defaults()
    custom = sorted({s for row in plan["rows"] for _, s in slots(row) if s.startswith("external:")})
    info = dict(cards=len(plan["rows"]), bindings=custom, omitted=plan["omitted"], enabled=[])
    if not apply:
        return info
    with external.writing():
        current, enabled = editor.config()
        if current != editor.defaults() or enabled or card_scope.read(editor.CONFIG) != card_scope.validate(dict(default=True, folders={}, threads={})):
            raise ValueError("Import requires default cards, scope and no active providers")
        available = set(external.read().get("items", {}))
        if set(bindings) != set(custom) or not set(bindings.values()) <= available or len(set(bindings.values())) != len(custom):
            raise ValueError("Bind each anonymous provider to a distinct configured service")
        for i, row in enumerate(plan["rows"][1:], 2):
            for key in ("lead", "execute"):
                row[key] = bindings.get(row[key], row[key])
            row["review"] = [bindings.get(s, s) for s in row["review"]]
            names = ["Host" if name == HOST else name for _, name in slots(row)]
            row["label"] = (f"{i:02} · " + " / ".join(names))[:100].strip()
            rows.append(row)
        for row in rows:
            reviews=list(map(role,row["review"]))
            if len(set(reviews))!=len(reviews) or set(reviews)&{role(row["lead"]),role(row["execute"])}:
                raise ValueError("Review role conflict")
        editor.validate(rows)
        scope = dict(plan["scope"], folders={}, threads={})
        path = editor.CONFIG
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,suffix=".bak") as f:
            backup=Path(f.name)
            f.write(path.read_bytes())
        try:
            editor.write(path, rows, [], scope)
        except Exception:
            backup.unlink()
            raise
        info["revision"] = editor.revision()
        os.replace(backup, path.with_suffix("."+info["revision"]+".bak"))
        return info


def rollback(revision):
    with external.writing():
        if editor.revision() != revision:
            raise ValueError("Settings changed since import")
        path = editor.CONFIG
        backup = path.with_suffix("."+revision+".bak")
        if not backup.is_file() or backup.is_symlink():
            raise ValueError("No backup")
        data = json.loads(backup.read_bytes())
        if data["rows"] != editor.defaults() or data["enabled"]:
            raise ValueError("Invalid backup")
        os.replace(backup, path)
        return dict(restored=True)

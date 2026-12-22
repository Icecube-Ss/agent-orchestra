"""Local per-attempt accounting. Never persist requests, replies or arbitrary fields."""
from contextlib import closing
from datetime import date
import json
import os
from pathlib import Path
import re
import sqlite3
import uuid

from task_input import SECRET

DB = Path(__file__).with_name("usage.sqlite3")
LIMIT = 10**12


def count(data):
    if not isinstance(data, dict):
        return None
    u = data.get("usage") or data.get("usageMetadata")
    if not isinstance(u, dict):
        return None

    def valid(n):
        return type(n) is int and 0 <= n <= LIMIT

    for key in ("total_tokens", "totalTokenCount"):
        if key in u:
            return u[key] if valid(u[key]) else None
    for keys in (("input_tokens", "output_tokens"), ("prompt_tokens", "completion_tokens")):
        if all(valid(u.get(k)) for k in keys):
            values = [u[k] for k in keys]
            # Anthropic cache reads and writes are separate from input_tokens.
            if keys[0] == "input_tokens":
                values.extend(0 if u.get(k) is None else u[k] for k in ("cache_creation_input_tokens", "cache_read_input_tokens"))
            return sum(values) if all(map(valid, values)) else None
    return None


def codex_events(raw):
    totals=[]
    for line in raw.splitlines():
        try:
            event = json.loads(line)
            if isinstance(event, dict) and event.get("type") == "turn.completed":
                value=count(event)
                if value is None:return None
                totals.append(value)
        except ValueError:
            pass
    if totals:return {"usage":{"total_tokens":sum(totals)}}


def identifier(value):
    if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:+ /-]{0,127}", value) and not SECRET.search(value):
        return value
    return "—"


def record(service, model, payload, ok, attempt=None):
    try:
        role = os.getenv("ORCHESTRA_ROLE")
        role = role if role in ("lead", "execute", "both", "review", "test") else "unknown"
        key = uuid.UUID(attempt).hex if attempt else uuid.uuid4().hex
        if not DB.exists():
            try:
                with DB.open("xb"):pass
            except FileExistsError:pass
        with closing(sqlite3.connect(DB, timeout=2)) as db, db:
            if os.name!="nt":DB.chmod(0o600)
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                       id TEXT PRIMARY KEY, day TEXT, service TEXT, model TEXT,
                       role TEXT, ok INTEGER, tokens INTEGER)""")
            db.execute("INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?)",
                       (key, date.today().isoformat(), identifier(service), identifier(model), role, int(ok), count(payload)))
    except (sqlite3.Error, ValueError, OSError, TypeError, OverflowError):
        # Diagnostics stay off stdout, which is reserved for adapter JSON.
        import sys
        if sys.stderr is not None:
            try:print("Local usage unavailable. Request will not be repeated.",file=sys.stderr)
            except OSError:pass
        return


def summary(clear=False):
    if not DB.exists():
        return []
    with closing(sqlite3.connect(DB, timeout=2)) as db, db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'").fetchone():
            return []
        if clear:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("DELETE FROM events")
            return []
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute("""SELECT day, service, model, count(*) calls,
                count(tokens) reported, sum(tokens) tokens, sum(1-ok) failures
                FROM events GROUP BY day, service, model ORDER BY day""")]

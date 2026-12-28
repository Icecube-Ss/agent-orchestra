"""Local per-attempt accounting. Never persist requests, replies or arbitrary fields."""
from contextlib import closing, contextmanager
from datetime import date
import json
import os
from pathlib import Path
import re
import sqlite3
import uuid
import sys
import time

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

    for key in ("total_tokens", "totalTokenCount", "totalTokens"):
        if key in u:
            return u[key] if valid(u[key]) else None
    for keys in (("input_tokens", "output_tokens"), ("prompt_tokens", "completion_tokens"),
                 ("inputTokens", "outputTokens")):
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


@contextmanager
def _write():
    if not DB.exists():
        try:
            with DB.open("xb"):
                pass
        except FileExistsError:
            pass
    with closing(sqlite3.connect(DB, timeout=2)) as db, db:
        if os.name != "nt":
            DB.chmod(0o600)
        db.execute("BEGIN IMMEDIATE")
        # Keep the original seven-column table readable by earlier installations.
        db.execute("""CREATE TABLE IF NOT EXISTS events (
                   id TEXT PRIMARY KEY, day TEXT, service TEXT, model TEXT,
                   role TEXT, ok INTEGER, tokens INTEGER)""")
        db.execute("""CREATE TABLE IF NOT EXISTS pending (
                   id TEXT PRIMARY KEY, day TEXT, service TEXT, model TEXT, expires INTEGER)""")
        # Only the current, redacted status is available while the adapter runs.
        db.execute("""CREATE TABLE IF NOT EXISTS agy_active (
                   id TEXT PRIMARY KEY, progress TEXT, stop INTEGER DEFAULT 0)""")
        yield db


def _warn():
    # Never log a response, exception text, credentials or details of a command.
    if sys.stderr is not None:
        try:
            print("Local usage unavailable. Request will not be repeated.", file=sys.stderr)
        except (OSError, ValueError):
            pass


def record(service, model, payload, ok, attempt=None, *, test=False, started=False, interrupted=False):
    try:
        role = "test" if test else os.getenv("ORCHESTRA_ROLE")
        role = role if role in ("lead", "execute", "both", "review", "lead_review", "test") else "unknown"
        key = uuid.UUID(attempt).hex if attempt else uuid.uuid4().hex
        with _write() as db:
            if service == "Antigravity":
                db.execute("DELETE FROM agy_active WHERE id=?", (key,))
            if interrupted:
                # Use the existing "no receipt" bucket immediately. Don't invent
                # a failure, a token count or a new entry after a history clear.
                db.execute("UPDATE pending SET expires=0 WHERE id=?", (key,))
                return
            if started and not db.execute("DELETE FROM pending WHERE id=?", (key,)).rowcount:
                return  # Explicitly cleared, or this attempt already finished.
            db.execute("INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?)",
                       (key, date.today().isoformat(), identifier(service), identifier(model),
                        role, int(ok), count(payload)))
    except (sqlite3.Error, ValueError, OSError, TypeError, OverflowError):
        _warn()


class Attempt:
    """One dispatch, with a short-lived status and a single atomic completion."""
    def __init__(self, service, model, timeout, *, test=False):
        self.service, self.model = service, model
        self.key = uuid.uuid4().hex
        self.timeout, self.test = timeout, test
        self.payload = None
        self.ok = True
        self.interrupted = False
        self.started = False

    def __enter__(self):
        try:
            with _write() as db:
                db.execute("INSERT INTO pending VALUES (?,?,?,?,?)",
                           (self.key, date.today().isoformat(), identifier(self.service),
                            identifier(self.model), int(time.time()) + self.timeout + 60))
                if self.service == "Antigravity":
                    db.execute("DELETE FROM agy_active WHERE id NOT IN (SELECT id FROM pending WHERE expires>?)",
                               (int(time.time()),))
                    db.execute("INSERT INTO agy_active (id) VALUES (?)", (self.key,))
            self.started = True
        except (sqlite3.Error, OSError, ValueError, OverflowError):
            _warn()  # Still try to record the final response.
        return self

    def __exit__(self, exc_type, exc, tb):
        record(self.service, self.model, self.payload, self.ok and exc_type is None,
               self.key, test=self.test, started=self.started, interrupted=self.interrupted)


def summary(clear=False):
    if not DB.exists():
        return []
    with closing(sqlite3.connect(DB, timeout=2)) as db, db:
        db.execute("BEGIN IMMEDIATE" if clear else "BEGIN")
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if clear:
            db.execute("PRAGMA secure_delete=ON")
            if "events" in tables:
                db.execute("DELETE FROM events")
            if "pending" in tables:
                db.execute("DELETE FROM pending")
            if "agy_active" in tables:
                db.execute("DELETE FROM agy_active")
            return []
        if "events" not in tables:
            return []
        db.row_factory = sqlite3.Row
        rows = {}
        for r in db.execute("""SELECT day, service, model, count(*) calls,
                 count(tokens) reported, sum(tokens) tokens, sum(1-ok) failures
                 FROM events GROUP BY day, service, model"""):
            rows[r[:3]] = dict(r)
        if "pending" in tables:
            # A killed process may have no final receipt. Never invent a failure
            # or token total. Read both tables in the same database snapshot.
            now = int(time.time())
            for day, service, model, expiry in db.execute("SELECT day,service,model,expires FROM pending"):
                key = day, service, model
                row = rows.setdefault(key, dict(day=day, service=service, model=model,
                                      calls=0, reported=0, tokens=None, failures=0))
                field = "pending" if expiry > now else "interrupted"
                row[field] = row.get(field, 0) + 1
        return [rows[key] for key in sorted(rows)]

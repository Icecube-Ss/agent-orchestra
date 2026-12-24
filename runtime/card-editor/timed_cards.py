"""One short-lived Codex choice shared by the editor and a private loopback link.

The gate is the only issuer. The browser gets labels, never routing instructions.
Each request has its own private directory, deadline and single-use receipt.
"""
from contextlib import closing
from http.server import HTTPServer
from socketserver import TCPServer
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PENDING = ROOT / ".timed-cards"
STARTUP_SECONDS = 20  # The worker binds its socket before starting the user's clock.
SECONDS = 60
ID = re.compile("[a-f0-9]{32}")
TITLE = ("本轮使用哪种协作模式？选择外部服务会发送必要内容。"
         "OpenAI API和Claude API 可能按量计费，如需修改配置项请在输入框输入：打开协作卡片设置")
TITLE_EN = ("Which collaboration mode would you like to use this turn? "
            "External services receive the content they need. OpenAI API and Claude API usage may incur charges. "
            "To change settings, send “Open collaboration card settings” on its own.")


class LoopbackServer(HTTPServer):
    def server_bind(self):
        # HTTPServer calls getfqdn() even for 127.0.0.1. A stalled resolver
        # must not block a local editor or picker before it can accept clicks.
        if self.server_address[0] != "127.0.0.1":
            raise ValueError("Only local connections are supported")
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def revision():
    version = hashlib.sha256()
    for name in ("options.json", "models.json"):
        path = ROOT / name
        version.update(hashlib.sha256(path.read_bytes()).digest() if path.is_file() else b"-")
    return version.hexdigest()


def remaining(end, wall):
    # Monotonic prevents a wall-clock rollback extending a card. Wall time
    # also counts time spent suspended on OSes whose monotonic clock pauses.
    return min(end - time.monotonic(), wall - time.time())


def private_root():
    if PENDING.is_symlink() or PENDING.resolve() != ROOT.resolve() / PENDING.name:
        raise ValueError("Unexpected card path")
    return PENDING


def folder(ref):
    if not isinstance(ref, str) or not ID.fullmatch(ref):
        raise ValueError("Invalid card reference")
    path = private_root() / ref
    if path.is_symlink() or path.resolve() != PENDING / ref:
        raise ValueError("Unexpected card path")
    return path


def connect(ref):
    path = folder(ref) / "state.sqlite3"
    if path.is_symlink() or not path.is_file():
        raise ValueError("Inactive card")
    return sqlite3.connect(path.as_uri() + "?mode=rw", timeout=0.35, uri=True)


def claim(turn, position):
    """A repeated gate invocation must not issue a new deadline for the same event."""
    key = hashlib.sha256(f"{turn}/{position}".encode()).hexdigest()
    private_root().mkdir(mode=0o700, exist_ok=True)
    ledger = PENDING / "issued.sqlite3"
    if ledger.is_symlink():
        raise ValueError("Unexpected card path")
    # Only a digest and timestamp survive a closed card, never a menu or decision.
    with closing(sqlite3.connect(ledger, timeout=1)) as db, db:
        now = time.time()
        db.execute("CREATE TABLE IF NOT EXISTS issued (event TEXT PRIMARY KEY, stamp REAL)")
        db.execute("DELETE FROM issued WHERE stamp < ?", (now - 86400,))
        return db.execute("INSERT OR IGNORE INTO issued VALUES (?, ?)", (key, now)).rowcount == 1


def create(ref, owner, menu, version, steer=False):
    path = folder(ref)
    path.mkdir(mode=0o700)
    with closing(sqlite3.connect(path / "state.sqlite3")) as db, db:
        db.execute("""CREATE TABLE card (
            owner TEXT, version TEXT, menu TEXT, deadline REAL, wall REAL,
            choice INTEGER, consumed INTEGER DEFAULT 0, steer INTEGER)""")
        db.execute("INSERT INTO card VALUES (?,?,?,?,?,NULL,0,?)",
                   (owner, version, json.dumps(menu, ensure_ascii=False),
                    time.monotonic() + SECONDS, time.time() + SECONDS, int(steer)))


def read(ref, choice=None):
    """Serialize simultaneous clicks from any number of authorized views."""
    with closing(connect(ref)) as db, db:
        if choice is not None:
            db.execute("BEGIN IMMEDIATE")
        version, raw, end, wall, picked, consumed, steer = db.execute(
            "SELECT version,menu,deadline,wall,choice,consumed,steer FROM card").fetchone()
        if consumed or picked is not None or remaining(end, wall) <= 0 or version != revision():
            raise ValueError("Inactive card")
        menu = json.loads(raw)
        english = menu[0].get("ui_language") == "en"
        if choice is None:
            cards = [dict(label=item["label"]) for item in menu]
            return dict(id=ref, cards=cards, english=english, steer=bool(steer), title=TITLE_EN if english else TITLE,
                        expiresAt=int(wall*1000), remaining=max(0, int(remaining(end, wall)*1000)))
        if type(choice) is not int or not 1 <= choice <= len(menu) or remaining(end, wall) <= 0:
            raise ValueError("Invalid or late choice")
        db.execute("UPDATE card SET choice=?", (choice,))
        return dict(label=menu[choice-1]["label"])


def take(ref, owner):
    """Consume a timely decision once, even if delivery back to Codex takes longer."""
    with closing(connect(ref)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        expected, version, raw, end, wall, index, used = db.execute(
            "SELECT owner,version,menu,deadline,wall,choice,consumed FROM card").fetchone()
        if used or not owner or expected != owner:
            raise ValueError("Wrong or expired request")
        if version != revision():
            result = "CHANGED"
        elif index is not None:
            chosen = json.loads(raw)[index-1]
            result = "SELECTED\n" + json.dumps(chosen, ensure_ascii=False, separators=(",", ":"))
        elif remaining(end, wall) <= 0:
            result = "TIMEOUT"
        else:
            return None
        db.execute("UPDATE card SET consumed=1")
        return result


def wait(ref, owner):
    with closing(connect(ref)) as db:
        expected, end, wall = db.execute("SELECT owner,deadline,wall FROM card").fetchone()
        if not owner or expected != owner:
            raise ValueError("Wrong request")
        while True:
            index, used = db.execute("SELECT choice,consumed FROM card").fetchone()
            left = remaining(end, wall)
            if used or index is not None or left <= 0 or not (folder(ref) / "ready").exists():
                break
            time.sleep(min(left, 0.1))
    return take(ref, owner) or "SKIP"


def pending():
    try:
        return tuple(sorted(p.name for p in private_root().iterdir() if ID.fullmatch(p.name)
                            and not p.is_symlink() and (p / "ready").is_file()))
    except (OSError, ValueError):
        return ()


def menus():
    cards = []
    for ref in pending():
        try:
            cards.append(read(ref))
        except (ValueError, OSError, sqlite3.Error):
            continue  # A worker can finish between listing and reading.
    return sorted(cards, key=lambda entry: entry["expiresAt"])


def cleanup(ref):
    path = folder(ref)
    for name in ("ready", "draft", "state.sqlite3", "state.sqlite3-journal"):
        (path / name).unlink(missing_ok=True)
    path.rmdir()


def issue(menu, owner, version, steer=False):
    """Issue a view-only loopback address. Never print an editor or selection token."""
    if not owner or len(menu) < 2 or revision() != version:
        raise ValueError("Inactive menu")
    ref = secrets.token_hex(16)
    path = folder(ref)
    PENDING.mkdir(mode=0o700, exist_ok=True)
    for old in PENDING.iterdir():
        if ID.fullmatch(old.name) and not old.is_symlink():
            try:
                if time.time() - old.stat().st_mtime > 3600:
                    cleanup(old.name)
            except (OSError, ValueError):
                pass
    child = subprocess.Popen([sys.executable, "-I", "-S", "-B", "-X", "utf8", str(Path(__file__).resolve()), ref],
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                             start_new_session=(os.name != "nt"))
    try:
        with child.stdin:
            child.stdin.write(json.dumps([owner, menu, version, steer], ensure_ascii=False).encode())
        # A cold Python launch can take several seconds. This watchdog only
        # applies before issuance; the card's own deadline never moves.
        startup = time.monotonic() + STARTUP_SECONDS
        while time.monotonic() < startup:
            if (path / "ready").is_file():
                port = int((path / "ready").read_text(encoding="ascii"))
                with closing(connect(ref)) as db:
                    wall = db.execute("SELECT wall FROM card").fetchone()[0]
                return dict(id=ref, code=ref[:6].upper(), url=f"http://127.0.0.1:{port}/card/{ref}",
                            expiresAt=int(wall*1000), lang=menu[0].get("ui_language", "zh-CN"))
            if child.poll() is not None:
                raise OSError("Card worker stopped during startup")
            time.sleep(.025)
        raise TimeoutError("Card worker did not start")
    except Exception:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=3)
        raise


def serve(ref, owner, menu, version, steer):
    from picker import Picker, PickerServer
    path = folder(ref)
    with PickerServer(("127.0.0.1", 0), Picker) as server:
        server.host = f"127.0.0.1:{server.server_port}"
        server.ticket = secrets.token_urlsafe(32)
        server.ref = ref
        create(ref, owner, menu, version, steer)
        with closing(connect(ref)) as db:
            end, wall = db.execute("SELECT deadline,wall FROM card").fetchone()
            server.deadline, server.wall = end, wall
            link = path / "ready"
            draft = path / "draft"
            draft.write_text(str(server.server_port), encoding="ascii")
            draft.replace(link)
            while (left := remaining(end, wall)) > 0:
                choice, used = db.execute("SELECT choice,consumed FROM card").fetchone()
                if used or choice is not None or revision() != version:
                    break
                server.timeout = min(.2, left)
                server.handle_request()
            link.unlink(missing_ok=True)
    # No port or usable card remains. Leave just enough time for the original
    # gate to collect the receipt, even when the user picked immediately.
    with closing(connect(ref)) as db:
        while remaining(end, wall) > -15 and not db.execute("SELECT consumed FROM card").fetchone()[0]:
            time.sleep(.1)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    request = sys.argv[1]
    if folder(request).exists():
        raise SystemExit("Duplicate card")
    try:
        serve(request, *json.load(sys.stdin))
    finally:
        if folder(request).is_dir():
            cleanup(request)

"""Ephemeral local web card picker. External transfers need a separate one-time approval."""
import json
from pathlib import Path
import secrets
import select
import sqlite3
import time
from http.server import BaseHTTPRequestHandler

import timed_cards


class PickerServer(timed_cards.LoopbackServer):
    """Hold the fallback page's watch until the card closes in either view."""
    def __init__(self, *args):
        self.watchers = set()
        super().__init__(*args)

    def shutdown_request(self, request):
        if request not in self.watchers:
            super().shutdown_request(request)

    def available(self):
        if self.watchers:
            readable, _, errors = select.select(self.watchers, [], self.watchers, 0)
            for sock in set(readable + errors):
                self.watchers.remove(sock)
                self.close_request(sock)
        return len(self.watchers) < 4

    def server_close(self):
        while self.watchers:
            self.close_request(self.watchers.pop())
        super().server_close()


class Picker(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(max(.001, min(2, self.left())))

    def left(self):
        return timed_cards.remaining(self.server.deadline, self.server.wall)

    def reply(self, status, body):
        content = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if self.command == "GET" else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; connect-src 'self'; frame-ancestors 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        ref = getattr(self.server, "ref", None)
        route = "/card/" + ref if ref else "/"
        if self.path != route or self.headers.get("Host") != self.server.host:
            return self.reply(404, "")
        if self.left() <= 0:
            return self.reply(410, "")
        # The chat contains only this card's address. Its separate submission
        # token is scoped to this server, kept in the page and never in the URL.
        key = json.dumps(self.server.ticket) if ref else ""
        script = Path(__file__).with_name("timed_cards.js").read_text(encoding="utf8")
        self.reply(200, """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>选择协作卡片</title>
<body class="ao-picker"><main></main><p id="note" role="status">正在读取可用卡片…</p>
<script>""" + script + f"\ntimedCards.standalone({key})</script></body></html>")

    def do_POST(self):
        s = self.server
        if (self.headers.get("Host") != s.host or self.headers.get("Origin") != "http://" + s.host or
                self.headers.get("X-Selection") != s.ticket or self.left() <= 0 or getattr(s, "selected", None)):
            return self.reply(403, "")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 12:
                raise ValueError
            index = json.loads(self.rfile.read(size))
            if self.left() <= 0:
                return self.reply(410, "")
            if hasattr(s, "ref"):
                if self.path == "/watch" and s.available():
                    self.send_response(200)
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.close_connection = True
                    s.watchers.add(self.connection)
                    return
                if self.path == "/menu":
                    data = timed_cards.read(s.ref)
                elif self.path == "/select" and type(index) is int:
                    data = timed_cards.read(s.ref, index)
                else:
                    raise ValueError
                return self.reply(200, json.dumps(data))
            cards = s.snapshot["cards"]
            if self.path == "/menu":
                import bridge
                data = dict(cards=[dict(label=c["label"], description=bridge.describe(c)) for c in cards],
                            title=s.title, approval=s.approval, expiresAt=int(s.wall*1000),
                            remaining=max(0, int(self.left()*1000)))
                return self.reply(200, json.dumps(data))
            if self.path != "/select" or type(index) is not int or not 1 <= index <= len(cards):
                raise ValueError
            if s.refresh()["revision"] != s.snapshot["revision"] or self.left() <= 0:
                s.selected = cards[0]
                return self.reply(409, "")
            s.selected = cards[index-1]
            self.reply(200, json.dumps(dict(label=s.selected["label"])))
        except (ValueError, sqlite3.Error):
            self.reply(400, "")
        except OSError:
            self.close_connection = True


def choose(snapshot=None, *, opener=None, refresh=None, title="", approval=False):
    if refresh is None:
        import bridge
        refresh = bridge.menu
    snapshot = snapshot or refresh()
    if len(snapshot["cards"]) == 1:
        return snapshot["cards"][0]
    with PickerServer(("127.0.0.1", 0), Picker) as server:
        server.host = f"127.0.0.1:{server.server_port}"
        server.snapshot = snapshot
        server.title = title
        server.approval = approval
        server.refresh = refresh
        server.ticket = secrets.token_urlsafe(32)
        server.deadline = time.monotonic() + timed_cards.SECONDS
        server.wall = time.time() + timed_cards.SECONDS
        server.selected = None
        url = f"http://{server.host}/#{server.ticket}"
        if opener is None:
            print(url, flush=True)
        elif not opener(url):
            return snapshot["cards"][0]
        while not server.selected and (left := timed_cards.remaining(server.deadline, server.wall)) > 0:
            server.timeout = min(.5, left)
            server.handle_request()
        return server.selected or snapshot["cards"][0]


def confirm(message,opener):
    # No task content in URLs, HTML source, logs or browser history.
    snapshot=dict(revision="confirmation",cards=[
        dict(card=1,label="取消",steps=[]),
        dict(card=2,label="仅同意这一次发送",steps=[])])
    return choose(snapshot,opener=opener,refresh=lambda:snapshot,title=message,approval=True)["card"]==2

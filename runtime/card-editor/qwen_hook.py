"""Optional Qwen desktop enterprise UserPromptSubmit receiver, local requests only."""
import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import secrets
import tempfile

import host_adapter
from host_turns import MAX_EVENT

ROUTE="/agent-orchestra/UserPromptSubmit"
PORT=17842


class LocalHook(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def do_POST(self):
        s=self.server
        if (self.path!=ROUTE or self.headers.get("Host")!=s.host
                or self.headers.get("Origin") or self.headers.get("Transfer-Encoding")
                or not hmac.compare_digest(self.headers.get("Authorization","").encode(),s.auth.encode())):
            return self.send_error(403)
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=MAX_EVENT:raise ValueError
            event=json.loads(self.rfile.read(size).decode("utf-8-sig"))
            if not isinstance(event,dict) or event.get("hook_event_name")!="UserPromptSubmit":raise ValueError
            out=host_adapter.hook("qwen-go",event,"chat",s.open_settings,s.open_page)
        except (ValueError,TypeError,OSError,KeyError):
            return self.send_error(400)
        body=json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Receiver(ThreadingHTTPServer):
    def __init__(self,port,auth,open_settings,open_page):
        super().__init__(("127.0.0.1",port),LocalHook)
        self.host="127.0.0.1:"+str(self.server_port)
        self.auth=auth
        self.open_settings=open_settings
        self.open_page=open_page

    def handle_error(self,*args):
        pass  # never log request content


def configure(folder,port):
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    path=folder/"UserPromptSubmit.local.json"
    if path.exists():
        if path.is_symlink():raise ValueError("Unexpected configuration path")
        data=json.loads(path.read_bytes())
        auth=data[0]["hooks"][0]["headers"]["Authorization"]
        if not isinstance(auth,str) or not re.fullmatch(r"Bearer [A-Za-z0-9_-]{43}",auth):
            raise ValueError("Invalid local authorization")
    else:
        auth="Bearer "+secrets.token_urlsafe(32)
    config=[{"hooks":[dict(type="http",url=f"http://127.0.0.1:{port}"+ROUTE,timeout=30,
                           headers=dict(Authorization=auth))]}]
    if path.exists():
        if data!=config:raise ValueError("Unexpected configuration")
    else:
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
            f.write(json.dumps(config,indent=2).encode())
        os.replace(f.name,path)
    return path,auth


def serve(open_settings,open_page):
    folder=Path(__file__).resolve().parents[1]/"local/qwen-go"
    path,auth=configure(folder,PORT)
    with Receiver(PORT,auth,open_settings,open_page) as server:
        print("仅供本机千问 UserPromptSubmit。按 Ctrl+C 关闭。配置包含本机密钥，请勿发到会话或共享。",flush=True)
        print(path,flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass

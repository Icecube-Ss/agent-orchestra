import json, os, secrets, sys, time, webbrowser, tempfile, hashlib
import select
import sqlite3
import timed_cards
from pathlib import Path
from orchestra_core import CHANNELS, SMART, FIXED, role, compile_cards
import providers, model_settings, signin, external
from http.server import BaseHTTPRequestHandler

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT/'options.json'
C,A,D,Z = SERVICES = ['当前会话区模型','Antigravity','Ark DeepSeek','ZCode']

LEGACY=[A,D,Z]
SERVICES.extend([providers.API,providers.CLI,*providers.direct.FLAGS.values(),providers.zchannels.KEY])


def menu(rows, enabled, state):
    ready = {s for s, info in state.items() if info.get('ok')}
    return [card for card, _ in compile_cards(rows, validate_enabled(enabled), ready) if card]


def logical_row(row):
    return dict(row,lead=role(row['lead']),execute=role(row['execute']),review=list(map(role,row['review'])))

def prune(rows,prior,enabled):
    removed=set(map(role,prior))-set(map(role,enabled))
    return [x for x in rows if removed.isdisjoint(map(role,[x['lead'],x['execute'],*x['review']]))]

def defaults():
    return [dict(label=C, lead=C, execute=C, review=[], enabled=True)]

def upgrade(rows):
    # Old Codex roles represented the host, not the standalone Codex CLI.
    if isinstance(rows,list) and rows and rows[0]==dict(label='仅Codex',lead='Codex',execute='Codex',review=[],enabled=True):
        rows[0]=defaults()[0]
        for row in rows[1:]:
            if not isinstance(row,dict) or not isinstance(row.get('review'),list):
                raise ValueError('选项格式不正确')
            for role in ('lead','execute'):
                if row.get(role)=='Codex':
                    row[role]=C
            row['review']=[C if r=='Codex' else r for r in row['review']]
    return validate(rows)

def services():
    directory=external.read()
    return [s for s in SERVICES if role(s) not in directory.get('hidden',[])]+list(directory.get('items',{}))

def validate(rows):
    allowed=services()
    if not isinstance(rows,list) or not rows or rows[0]!=defaults()[0]:
        raise ValueError('请保留首项「当前会话区模型」')
    labels=set()
    for i,x in enumerate(rows,1):
        if not isinstance(x,dict) or (x.keys()-{'policies'})!=rows[0].keys() or type(x['enabled']) is not bool:
            raise ValueError('选项格式不正确')
        policies=x.get('policies',{})
        if not isinstance(policies,dict):raise ValueError('Invalid policies')
        for key,mode in policies.items():
            slot,_,service=key.partition('|')
            if slot not in ('lead','execute','review') or service not in SMART|FIXED or mode not in ('main','alt','smart') or (mode=='smart' and service not in SMART):
                raise ValueError('Invalid card model policy')
        s=x['label']
        if not isinstance(s,str) or not s.strip() or len(s)>100 or not s.isprintable() or s!=s.strip() or s.casefold() in labels:
            raise ValueError(f'第 {i} 项名称为空、重复或格式不正确')
        labels.add(s.casefold())
        m,e,r=x['lead'],x['execute'],x['review']
        if m not in allowed or e not in allowed or not isinstance(r,list) or any(a not in allowed or a in (m,e) for a in r) or len(set(r))!=len(r):
            raise ValueError(f'第 {i} 项的复核方不能同时主导或执行')
    return rows

def config():
    raw=json.loads(CONFIG.read_text(encoding='utf-8-sig'))
    if isinstance(raw,list):return upgrade(raw),LEGACY.copy()
    if not isinstance(raw,dict):raise ValueError('配置格式错误')
    enabled=raw.get('enabled')
    # Old dual selections have no unique authority. Suspend both until one is chosen.
    if isinstance(enabled,list):
        conflicts={s for pair in CHANNELS.items() if all(k in enabled for k in pair) for s in pair}
        enabled=[s for s in enabled if s not in conflicts]
    return upgrade(raw.get('rows')),validate_enabled(enabled)

def validate_enabled(enabled):
    allowed=services()[1:]
    if not isinstance(enabled,list) or any(x not in allowed for x in enabled):
        raise ValueError('服务列表无效')
    if any(sub in enabled and key in enabled for sub,key in CHANNELS.items()):
        raise ValueError('同一服务只能启用一个接入渠道')
    return list(dict.fromkeys(enabled))

def read():return config()[0]

def write(path, rows, enabled=None, scope=None, directory=None):
    import card_scope
    if scope is None: scope=card_scope.read(path)
    data=json.dumps(dict(directory=external.read() if directory is None else directory,scope=card_scope.validate(scope),rows=validate(rows),enabled=validate_enabled(LEGACY if enabled is None else enabled)),ensure_ascii=False,indent=2)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,encoding='utf8') as f:
        f.write(data)
    os.replace(f.name,path)

def english():
    """Use the same saved language for the editor, preview and live card."""
    try:
        return (ROOT/'language.txt').read_bytes().strip() == b'en'
    except OSError:
        return False


def revision():
    return hashlib.sha256(CONFIG.read_bytes()).hexdigest() if CONFIG.exists() else 'missing'

MAX_OPTIONS_BYTES = 256 * 1024


class EditorServer(timed_cards.LoopbackServer):
    """Hold one authenticated response per page without blocking editor requests."""
    close_grace = 120
    max_pages = 4  # Leave HTTP/1 connection slots for reads and saves.

    def __init__(self, *args, **kwargs):
        self.pages = set()
        self.card_pages = {}
        self.last = time.monotonic()
        self.idle_limit = 3600  # Clients without a page connection keep the old limit.
        super().__init__(*args, **kwargs)

    def shutdown_request(self, request):
        # HTTPServer normally closes the socket as soon as do_GET returns.
        if request not in self.pages:
            super().shutdown_request(request)

    def notify_cards(self):
        # Send a change signal only. Menus and decisions need a separate
        # authenticated request; no editor secrets or task data on this stream.
        if not self.card_pages:
            return
        refs = timed_cards.pending()
        for sock, previous in list(self.card_pages.items()):
            if refs == previous:
                continue
            try:
                sock.sendall(b'cards\n')
                self.card_pages[sock] = refs
            except OSError:
                self.card_pages.pop(sock, None)
                self.pages.discard(sock)
                self.close_request(sock)

    def active(self):
        if self.pages:
            # This is a one-way stream. EOF, errors or extra input end it.
            readable, _, errors = select.select(self.pages, [], self.pages, 0)
            for sock in set(readable + errors):
                self.pages.remove(sock)
                self.card_pages.pop(sock, None)
                self.close_request(sock)
            self.notify_cards()
            if self.pages:
                return True
            self.last = time.monotonic()  # Allow reload and back/forward navigation.
        return time.monotonic() - self.last < self.idle_limit

    def server_close(self):
        self.card_pages.clear()
        while self.pages:
            self.close_request(self.pages.pop())
        super().server_close()


class Handler(BaseHTTPRequestHandler):
    timeout = 10
    def log_message(self,*args): pass
    def reply(self,obj,code=200):
        raw=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',('text/html' if isinstance(obj,bytes) else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def hold_page(self):
        server = self.server
        if self.headers.get('X-Session') != server.key:
            return self.reply('Session expired', 403)
        if not isinstance(server, EditorServer):
            return self.reply('Page tracking unavailable', 404)
        if len(server.pages) >= server.max_pages:
            return self.reply('Retry later', 429)
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(b'open\n')
        self.close_connection = True
        server.pages.add(self.connection)
        if self.headers.get('X-Timed-Cards') == '1' and model_settings.host() == 'Codex':
            server.card_pages[self.connection] = ()
            server.timeout = .4
        server.idle_limit = server.close_grace

    def do_GET(self):
        if self.path=='/presence':
            return self.hold_page()
        if self.path=='/':
            page=(ROOT/'index.html').read_text(encoding='utf8')
            page=page.replace('/*timed-cards*/', (ROOT/'timed_cards.js').read_text(encoding='utf8'))
            words=json.loads((ROOT/'en.json').read_text(encoding='utf8'))
            page=page.replace('/*dictionary*/{}',json.dumps(words).replace('<',r'\u003c'))
            if english():
                page=page.replace('lang="zh-CN"','lang="en"',1)
            return self.reply(page.encode())
        if self.path=='/options':
            try:
                with external.writing():return self.api(False)
            except OSError:return self.reply('另一个窗口正在保存，请刷新后重试',409)
        self.api(False)
    def do_POST(self):
        if self.path!='/options':return self.api(True)
        try:
            with external.writing():self.api(True)
        except OSError:self.reply('另一个窗口正在保存，请刷新后重试',409)
    def api(self,save):
        if self.path == '/timed-cards':
            if (not self.server.key or self.headers.get('X-Session') != self.server.key
                    or model_settings.host() != 'Codex'):
                return self.reply('Session expired', 403)
            try:
                if not save:
                    return self.reply(timed_cards.menus())
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 128:
                    return self.reply('Invalid request', 400)
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict) or type(data.get('choice')) is not int:
                    return self.reply('Invalid request', 400)
                return self.reply(timed_cards.read(data.get('id'), data['choice']))
            except (OSError, ValueError, sqlite3.Error):
                return self.reply('Card expired or unavailable', 409)
        if self.path=='/open' and save:
            ticket=self.server.ticket
            if not ticket or self.headers.get('X-Session')!=ticket or time.monotonic()>self.server.expires:
                return self.reply('Session expired',403)
            self.server.ticket=None
            return self.reply(self.server.key)
        if self.path not in ('/usage','/external','/scope-list','/options','/check','/models','/signin','/language') or self.headers.get('X-Session')!=self.server.key:
            return self.reply('请重新打开桌面快捷方式',403)
        # Usage polling never substitutes for an open, authenticated page.
        if self.path!='/usage' or self.headers.get('X-Usage-Poll')!='1':
            self.server.last=time.monotonic()
        try:
            import card_scope
            if self.path=='/usage':
                import usage
                if save:return self.reply('GET only',405)
                try:return self.reply(usage.summary())
                except sqlite3.Error:return self.reply('Usage database unavailable',503)
            if self.path=='/external':
                size=int(self.headers.get('Content-Length','0'))
                if not save or not 0<size<65536:return self.reply('Invalid request',400)
                try:
                    data=json.loads(self.rfile.read(size))
                    return self.reply(external.manage(sys.modules[__name__],data))
                except ValueError as exc:return self.reply(str(exc),400)
                except Exception:return self.reply('操作失败，请核对基础地址、协议、凭据服务和模型权限。',400)
            if self.path=='/scope-list':
                if save:return self.reply('GET only',405)
                import client_hosts
                agent=model_settings.host()
                if client_hosts.scoped(agent):
                    # Only the workspace and thread of this settings request. No history scan.
                    tid=os.getenv('AO_THREAD','')
                    folder=card_scope.folder(os.getenv('AO_FOLDER',''))
                    project=Path(folder).name or folder or agent
                    items=[dict(name=project,path=folder)] if folder else []
                    if tid:items.append(dict(id=tid,name=agent,project=project,path=folder))
                    return self.reply(items)
                return self.reply(card_scope.inventory())
            if self.path in ('/signin','/language'):
                size=int(self.headers.get('Content-Length','0'))
                if not save or not 0<size<512:return self.reply('Invalid request',400)
                data=json.loads(self.rfile.read(size))
                if self.path=='/language':
                    if data.get('lang') not in ('en','zh-CN'):return self.reply('Invalid language',400)
                    (ROOT/'language.txt').write_text(data['lang'])
                    return self.reply(True)
                return self.reply(signin.handle(data))
            if self.path=='/models':
                if not save:return self.reply(model_settings.public())
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<8192:return self.reply('请求过长',400)
                try:
                    return self.reply(model_settings.change(json.loads(self.rfile.read(size))))
                except ValueError as exc:return self.reply(str(exc),400)
                except Exception:return self.reply('操作失败，请检查网络、模型配置和系统凭据服务',400)
            if self.path=='/check':
                model_settings.subscriptions.agy(refresh=True)
                return self.reply(providers.detail())
            try:
                old,prior = config()
                scope=card_scope.read(CONFIG)
            except (ValueError, FileNotFoundError, TypeError):
                old,prior = None,[]
                scope=dict(default=False,folders={},threads={})
            if save:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=MAX_OPTIONS_BYTES:raise ValueError('数据大小异常')
                data=json.loads(self.rfile.read(size))
                if data.get('rev')!=revision():return self.reply('配置已变更，请刷新后重试',409)
                rows=validate(data['rows'])
                enabled=validate_enabled(data['enabled'])
                # Preserve legacy channel-specific role IDs when only the channel changed.
                if old and rows==list(map(logical_row,old)):rows=old
                updated=card_scope.validate(data.get('scope',scope))
                if rows!=old or enabled!=prior or updated!=scope:
                    if data['rev']!=revision():return self.reply('配置已在另一窗口修改，请刷新后重试',409)
                    rows=prune(rows,prior,enabled)
                    if old is not None:
                        write(ROOT/'previous.json',old,prior,scope)
                    elif CONFIG.exists():
                        (ROOT/'damaged.json').write_bytes(CONFIG.read_bytes())
                    scope=updated
                    write(CONFIG,rows,enabled,scope)
            self.reply(dict(maxOptionsBytes=MAX_OPTIONS_BYTES,scope=scope,profile=model_settings.public(),enabled=enabled if save else prior,state=providers.detail(),rows=rows if save else old or defaults(),rev=revision(),defaults=defaults(),services=services(),directory=external.read(),catalog=external.CATALOG,channels=CHANNELS,recover=not save and old is None))
        except (ValueError,KeyError,TypeError,OSError) as exc:self.reply(str(exc),400)

def serve():
    with EditorServer(('127.0.0.1',0),Handler) as server:
        server.key=secrets.token_urlsafe(24)
        server.ticket=secrets.token_urlsafe(24)
        server.expires=time.monotonic()+180
        server.timeout=2
        url=f'http://127.0.0.1:{server.server_port}/#{server.ticket}'
        if '--serve' in sys.argv:
            print(url,flush=True)
            sys.stdout.close()
        else:
            webbrowser.open(url)
        while server.active() and (not server.ticket or time.monotonic()<server.expires):
            server.handle_request()

if __name__=='__main__':
    if '--codex-desktop' in sys.argv:
        os.environ.setdefault('CARD_AGENT_HOST','Codex')
    if '--menu' in sys.argv:
        rows,enabled=config()
        state=providers.detect()
        if providers.direct.CODE in enabled:state[providers.direct.CODE]['ok']=providers.direct.claude()
        if providers.CLI in enabled:state[providers.CLI]['ok']=providers.subscribed()
        print(json.dumps(list(model_settings.render(menu(rows,enabled,state),state=state)),ensure_ascii=False))
    else:serve()

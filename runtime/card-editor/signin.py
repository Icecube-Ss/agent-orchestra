"""User-triggered native browser sign-in. Never relay login output or OAuth tokens."""
import os, json, subprocess, shutil, threading, time, tempfile
from pathlib import Path
import providers as p
ROOT=Path(__file__).resolve().parent
NAMES={'Codex CLI':'codex','Claude Code':'claude','Antigravity':'agy','ZCode':'zcode'}
jobs={}
lock=threading.Lock()

def record(s):
    return ROOT/'accounts'/(NAMES[s]+'.json')

def zfile():
    return Path(os.getenv('ZCODE_CREDENTIALS_FILE') or Path.home()/'.zcode/cli/credentials-zcode-ai.json')

def location(s):
    if s=='ZCode':return str(zfile())
    if s=='Codex CLI':
        f=Path(os.getenv('CODEX_HOME') or Path.home()/'.codex')/'auth.json'
        if f.is_file():return str(f)
    if s=='Claude Code':
        f=Path(os.getenv('CLAUDE_CONFIG_DIR') or Path.home()/'.claude')/'.credentials.json'
        if f.is_file():return str(f)
    return None

def command(s,provider):
    local=Path(os.getenv('LOCALAPPDATA') or Path.home()/'AppData/Local')
    env=os.environ.copy()
    if s=='Codex CLI':
        cmd=[p.codex_path(),'login']
        env=p.cli_env()
    elif s=='Claude Code':
        cmd=[shutil.which('claude.exe' if os.name=='nt' else 'claude'),'auth','login']
        env={k:v for k,v in env.items() if not k.upper().startswith(('ANTHROPIC_','CLAUDE_'))}
    elif s=='Antigravity':
        exe=local/'agy/bin/agy.exe'
        cmd=[str(exe) if exe.is_file() else shutil.which('agy'),'login']
    elif s=='ZCode' and provider in ('bigmodel','zai'):
        roots=[os.getenv('ZCODE_INSTALL_DIR'),local/'Programs/ZCode',local/'ZCode']
        root=next((Path(r) for r in roots if r and (Path(r)/'ZCode.exe').is_file() and (Path(r)/'resources/glm/zcode.cjs').is_file()),None)
        if not root:raise FileNotFoundError()
        env.update(ELECTRON_RUN_AS_NODE='1',ZCODE_BUILTIN_PROVIDER_CONFIG_FILE=str(root/'resources/config/provider/zcode-builtin.json'),ZCODE_CREDENTIALS_FILE=str(zfile()))
        cmd=[str(root/'ZCode.exe'),str(root/'resources/glm/zcode.cjs'),'login',provider]
    else:raise ValueError()
    if not cmd[0]:raise FileNotFoundError()
    return cmd,env

def verify(s,cmd,env):
    if s=='Codex CLI':return p.subscribed()
    if s=='Claude Code':return p.direct.claude()
    if s=='ZCode':return zfile().is_file() and zfile().stat().st_size>0
    return subprocess.run(cmd+['--status'],env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,creationflags=p.SILENT).returncode==0

def login(s,provider):
    cmd,env=command(s,provider)
    before=zfile().stat().st_mtime_ns if s=='ZCode' and zfile().exists() else None
    with tempfile.TemporaryDirectory() as folder:
        proc=subprocess.run(cmd,cwd=folder,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=p.SILENT,timeout=300)
    if proc.returncode or not verify(s,cmd,env):return 'failed'
    if s=='ZCode' and before==zfile().stat().st_mtime_ns:return 'unchanged'
    f=record(s)
    f.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=f.parent,delete=False) as fp:
        json.dump(dict(service=s,provider=provider if s=='ZCode' else NAMES[s],authorized_at=int(time.time())),fp)
    os.replace(fp.name,f)
    return 'done'

def worker(s,provider):
    try:status=login(s,provider)
    except subprocess.TimeoutExpired:status='timeout'
    except FileNotFoundError:status='missing'
    except Exception:status='failed'
    with lock:jobs[s]=status

def key_location(service):
    if service==p.zchannels.KEY:
        return dict(kind='profile',target=str(Path(os.getenv('ZCODE_PERSONAL_PROVIDER_CONFIG_FILE') or Path.home()/'.zcode/v2/provider_config.json')))
    if service==p.API:
        if not p.credential(p.TARGET) and os.getenv('OPENAI_API_KEY'):
            return dict(kind='env',target='OPENAI_API_KEY')
        target=p.TARGET
    elif service.startswith('external:'):
        import external
        target=external.PREFIX+external.read()['items'][service].get('ref','')
    elif service=='Ark DeepSeek':target='AgentOrchestra/Ark-DeepSeek/API'
    elif service in p.direct.FLAGS.values():target=p.direct.PREFIX+service
    else:raise ValueError()
    return dict(kind='vault',target=target)

def handle(data):
    s=data['service']
    if data['action']=='path' and s not in NAMES:return key_location(s)
    if s not in NAMES:raise ValueError()
    action=data['action']
    if action=='path':return dict(path=str(record(s)),native=location(s))
    with lock:
        if action=='start':
            if any(v=='waiting' for v in jobs.values()):return dict(status='busy')
            provider=data.get('provider','bigmodel') if s=='ZCode' else None
            if s=='ZCode' and provider not in ('bigmodel','zai'):raise ValueError()
            jobs[s]='waiting'
            threading.Thread(target=worker,args=(s,provider),daemon=True).start()
        elif action!='status':raise ValueError()
        reply=dict(status=jobs.get(s,'saved' if record(s).exists() else 'idle'))
        if s=='ZCode' and reply['status'] in ('done','saved'):
            try:
                provider=json.loads(record(s).read_bytes()).get('provider')
                if provider in ('zai','bigmodel'):reply['provider']=provider
            except (ValueError,OSError):pass
        return reply

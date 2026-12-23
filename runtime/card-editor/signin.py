"""User-triggered native browser sign-in. Never relay login output or OAuth tokens."""
import os, sys, json, subprocess, shutil, threading, time, tempfile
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
    if s=='ZCode' and zfile().is_file():return str(zfile().absolute())
    if s=='Codex CLI':
        f=Path(os.getenv('CODEX_HOME') or Path.home()/'.codex')/'auth.json'
        if f.is_file():return str(f)
    if s=='Claude Code':
        f=Path(os.getenv('CLAUDE_CONFIG_DIR') or Path.home()/'.claude')/'.credentials.json'
        if f.is_file():return str(f)
    return None

def command(s,provider):
    import clients
    env=os.environ.copy()
    if s=='Codex CLI':
        cmd=[p.codex_path(),'login']
        env=p.cli_env()
    elif s=='Claude Code':
        cmd=[shutil.which('claude.exe' if os.name=='nt' else 'claude'),'auth','login']
        env={k:v for k,v in env.items() if not k.upper().startswith(('ANTHROPIC_','CLAUDE_'))}
    elif s=='Antigravity':
        cmd=[clients.agy(),'login']
    elif s=='ZCode' and provider in ('bigmodel','zai'):
        found=clients.zcode()
        if not found:raise FileNotFoundError()
        exe,cjs,builtin=found
        env.update(ELECTRON_RUN_AS_NODE='1',ZCODE_BUILTIN_PROVIDER_CONFIG_FILE=str(builtin),ZCODE_CREDENTIALS_FILE=str(zfile()))
        cmd=[str(exe),str(cjs),'login',provider]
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
        if os.getenv('OPENAI_API_KEY') and not p.credential(p.TARGET):
            return dict(kind='env',target='OPENAI_API_KEY')
        target=p.TARGET
    elif service.startswith('external:'):
        import external
        ref=external.read()['items'][service].get('ref')
        if not ref:return dict(kind='config')
        target=external.PREFIX+ref
    elif service=='Ark DeepSeek':target='AgentOrchestra/Ark-DeepSeek/API'
    elif service in p.direct.FLAGS.values():target=p.direct.PREFIX+service
    else:raise ValueError()
    return dict(kind='vault',target=target,store=sys.platform)

def storage_location(service):
    """Describe the active storage backend and files without serializing their contents."""
    info={}
    models=ROOT/'models.json'
    if service in NAMES:
        auth=record(service)
        info.update(path=str(auth),recorded=auth.is_file(),native=location(service))
    else:
        info=key_location(service)
    if service.startswith('external:'):
        import external
        config=external.FILE
    elif service=='Ark DeepSeek':
        legacy=p.SKILLS/'ark-deepseek/model.txt'
        config=legacy if not models.is_file() and legacy.is_file() else models
    elif service in NAMES or service==p.zchannels.KEY:
        config=models
    else:
        config=None
    if config is not None:
        info.update(config=str(config.absolute()),planned=not config.is_file())
    return info

def handle(data):
    s=data['service']
    if data['action']=='path':return storage_location(s)
    if s not in NAMES:raise ValueError()
    action=data['action']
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

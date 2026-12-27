"""Optional local provider connections. No inference during discovery."""
import os, json, sys, subprocess, shutil, re, tempfile, http.client, getpass
from pathlib import Path
import direct, subscriptions, zchannels, external
HOME=Path.home()
SKILLS=Path(__file__).resolve().parent.parent/'adapters'
API='OpenAI API'
CLI='Codex CLI'
TARGET='AgentOrchestra/CardEditor/OpenAI'
SILENT=getattr(subprocess,'CREATE_NO_WINDOW',0)
def credential(name):
    try:
        import vault as win32cred
        return win32cred.CredRead(name,1)
    except Exception:
        return None

def settings():
    item=credential(TARGET)
    if item:
        return item['UserName'],item['CredentialBlob'].decode('utf-16le')
    return os.getenv('OPENAI_MODEL',''),os.getenv('OPENAI_API_KEY','')

def setup(ark=False):
    try:import vault as win32cred
    except ImportError:sys.exit('此接入方式需要 pywin32，请先运行 python -m pip install pywin32')
    if not sys.stdin.isatty():sys.exit('请在自己的交互式终端中运行')
    target='AgentOrchestra/Ark-DeepSeek/API' if ark else TARGET
    if ark:
        config=SKILLS/'ark-deepseek/model.txt'
        if not config.is_file():sys.exit('请先配置 Ark 模型')
        model=config.read_text(encoding='utf-8-sig').strip()
        if not model.startswith('deepseek-'):sys.exit('当前配置不是 DeepSeek 模型 ID')
        print('Ark 北京区域 · '+model)
    else:model=input('OpenAI API 模型 ID: ').strip()
    if not re.fullmatch('[A-Za-z0-9._:-]+',model):sys.exit('模型 ID 无效')
    key=getpass.getpass('API Key (hidden): ').strip()
    if not key or (not ark and not key.startswith('sk-')) or not key.isascii() or not key.isprintable():sys.exit('请核对 API Key')
    if credential(target) and input('替换已保存的服务凭据？输入 YES 确认: ')!='YES':return
    win32cred.CredWrite(dict(Type=1,TargetName=target,UserName=model,CredentialBlob=key,Persist=2),0)
    print('已保存到 系统凭据管理器。请在设置页重新检测。')

def codex_path():
    return shutil.which('codex.exe') or shutil.which('codex.cmd') or shutil.which('codex')

def probe(cmd,phrase,env=None):
    try:
        p=subprocess.run(cmd,capture_output=True,stdin=subprocess.DEVNULL,creationflags=SILENT,timeout=5,env=env)
        return p.returncode==0 and phrase in (p.stdout+p.stderr).lower()
    except (OSError,subprocess.TimeoutExpired):return False

def cli_env():
    return {k:v for k,v in os.environ.items() if k.upper() not in ('OPENAI_API_KEY','CODEX_API_KEY','OPENAI_BASE_URL','CODEX_ACCESS_TOKEN')}

def subscribed():
    return bool(codex_path() and probe([codex_path(),'login','status'],b'logged in using chatgpt',cli_env()))

def detect():
    out={}
    def mark(name,ok,msg):
        out[name]=dict(ok=bool(ok),note=msg)
    def wrapper(name):
        return (SKILLS/name/'scripts/invoke.py').is_file()
    import clients
    ag=clients.agy() and wrapper('google-ai')
    mark('Antigravity',ag,'已找到 CLI 和本机适配器' if ag else '缺少 CLI 或本机适配器')
    ark=wrapper('ark-deepseek') and ((SKILLS/'ark-deepseek/model.txt').is_file() or Path(__file__).with_name('models.json').is_file()) and bool(credential('AgentOrchestra/Ark-DeepSeek/API'))
    mark('Ark DeepSeek',ark,'已找到模型配置和凭据' if ark else '需要适配器、模型 ID 和凭据')
    z=wrapper('zcode-ai') and clients.zcode() is not None
    native=zchannels.config()
    file=Path(__file__).with_name('models.json')
    prefs=json.loads(file.read_bytes()) if file.exists() else {}
    ready=z and zchannels.ready(prefs,native)
    mark(zchannels.KEY,ready,'已选择 ZCode 密钥配置' if ready else '请选择客户端中的 API Key 配置')
    z=z and bool(zchannels.subscription(native)) and all(Path(os.getenv(k,str(HOME/'.zcode'/path))).is_file() for k,path in [('ZCODE_CREDENTIALS_FILE','cli/credentials-zcode-ai.json'),('ZCODE_PERSONAL_PROVIDER_CONFIG_FILE','v2/provider_config.json')])
    mark('ZCode',z,'已找到程序和配置' if z else '需要程序、适配器和登录配置')
    key=credential(TARGET)
    ok=bool(key or (os.getenv('OPENAI_API_KEY') and os.getenv('OPENAI_MODEL')))
    mark(API,ok,'已配置本机凭据' if key else '已配置环境变量' if ok else '待配置模型 ID 和 API Key')
    cli=bool(codex_path())
    mark(CLI,cli,'已安装，调用前核对登录方式' if cli else '未检测到 CLI')
    for s,cfg in direct.profiles().items():
        mark(s,cfg['configured'],'已保存模型及凭据，未验证余额' if cfg['configured'] else '待配置模型及凭据')
        # Reuse already detected model IDs for menu labels. No extra credential lookup.
        if s in (direct.BAILIAN,direct.ALI_PLAN,direct.ARK_PLAN):
            out[s].update(model=cfg.get('model',''),backup=cfg.get('backup',''))
            if cfg.get('taskFit') is True:
                out[s].update(taskFit=True, effort=cfg.get('effort', ''),
                              backupEffort=cfg.get('backupEffort', ''), url=cfg.get('url', ''))
    mark(direct.CODE,False,'尚未检查登录')
    out.update(external.status())
    return out

def detail():
    status=detect()
    if status['ZCode']['ok']:
        # detect() checked the installed client and a distinct account-based profile.
        # Only inspect sign-in file metadata, never its contents or the API key profile.
        record=Path(os.getenv('ZCODE_CREDENTIALS_FILE') or HOME/'.zcode/cli/credentials-zcode-ai.json')
        try:confirmed=record.is_file() and record.stat().st_size>0
        except OSError:confirmed=False
        status['ZCode'].update(loginConfirmed=confirmed,note='已识别本机订阅登录记录，未联网验证有效期。' if confirmed else '未确认订阅登录，请在 ZCode 中登录后重新检测。')
    if status[CLI]['ok']:
        ok=subscribed()
        status[CLI]=dict(ok=ok,loginConfirmed=ok,note='已通过 ChatGPT 登录' if ok else '未确认 ChatGPT 登录，检查 codex login status')
    if status['Antigravity']['ok']:
        import clients
        agy=clients.agy()
        ok=probe([str(agy),'login','--status'],b'signed in as')
        # Match --menu eligibility. A transient login probe cannot disable a configured role.
        status['Antigravity'].update(loginConfirmed=ok,note='已找到登录会话' if ok else '未确认登录，已保留协作选项。请重新检测或运行 agy login --status 检查登录。')
    ok=direct.claude()
    status[direct.CODE]=dict(ok=ok,loginConfirmed=ok,note='已通过 Claude.ai 登录' if ok else '未确认 Claude.ai 登录')
    return status

def ask_api(task):
    model,key=settings()
    if not model or not key:sys.exit('请先配置 OpenAI API 和模型 ID')
    conn=http.client.HTTPSConnection('api.openai.com',timeout=300)
    import usage
    try:
        body=json.dumps(dict(model=model,input=task,store=False)).encode()
        with usage.Attempt(API,model,300) as attempt:
            conn.request('POST','/v1/responses',body,{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
            r=conn.getresponse()
            if r.status!=200:sys.exit(f'OpenAI API HTTP {r.status}，请核对授权、模型与账单。未切换渠道。')
            attempt.payload=data=json.load(r)
            if data.get('status')!='completed':sys.exit('API 响应未完成')
            answer='\n'.join(p['text'] for x in data['output'] if x.get('type')=='message' for p in x['content'] if p.get('type')=='output_text')
            if not answer.strip():sys.exit('未收到有效正文')
            return answer
    finally:
        conn.close()

def ask_cli(task,policy=None):
    return subscriptions.invoke(CLI,lambda model,level:_ask_cli(task,model,level),policy)

def _ask_cli(task,model,level):
    if not subscribed():sys.exit('未确认 ChatGPT 登录，停止调用。请检查 codex login status')
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'answer.txt'
        flags=['--model',model] if model else []
        if level:flags+=['-c','model_reasoning_effort='+json.dumps(level)]
        import usage
        with usage.Attempt(CLI,model,900) as attempt:
            p=subprocess.run([codex_path(),'exec','--json',*flags,'--ignore-user-config','--ephemeral','--skip-git-repo-check','--sandbox','read-only','-o',str(path),'-'],
                input=('仅用当前 Codex 只读处理，不弹卡、不再分派、不执行外部动作。\n'+task).encode(),env=cli_env(),capture_output=True,creationflags=SILENT,timeout=900)
            attempt.payload=usage.codex_events(p.stdout)
            if p.returncode:raise subprocess.CalledProcessError(p.returncode,"codex",stderr=p.stderr)
            if not path.is_file():sys.exit('Codex CLI 调用失败，请核对登录、版本和额度。未切换 API。')
            answer=path.read_text(encoding='utf8').strip()
            if not answer:sys.exit('未收到有效正文')
            return answer

if __name__=='__main__':
    cmd=sys.argv[1:]
    policy=None
    if len(cmd)==3 and cmd[1]=='--card-policy':
        policy=cmd[2]
        if policy not in ('main','alt','smart') or cmd[0] not in ('--codex','--claude-code','--deepseek','--bailian','--ark-plan','--bailian-plan'):sys.exit('Invalid card policy')
        cmd=cmd[:1]
    if len(cmd)==2 and cmd[0]=='--external' and re.fullmatch('external:[a-z][a-z0-9-]{0,39}',cmd[1]):
        from task_input import read_task
        try:
            answer=external.invoke(cmd[1],read_task())
            if not isinstance(answer,str) or not answer.strip():raise ValueError()
            print(json.dumps(dict(response=answer),ensure_ascii=False))
        except Exception:sys.exit('外部服务调用失败，请检查启用状态、地址、凭据与模型。未切换渠道。')
    elif cmd==['--setup-api']:setup()
    elif cmd==['--setup-ark']:setup(True)
    elif cmd==['--check']:print(json.dumps(detail(),ensure_ascii=False))
    elif cmd in (['--api'],['--codex']) or len(cmd)==1 and cmd[0] in direct.FLAGS:
        from task_input import read_task
        task=read_task()
        if not task:sys.exit('请通过标准输入提供任务')
        try:
            result=direct.ask(cmd[0],task,policy) if cmd[0] in direct.FLAGS else ask_api(task) if cmd==['--api'] else ask_cli(task,policy)
            if not result:sys.exit('未收到有效正文')
            print(json.dumps(dict(response=result),ensure_ascii=False))
        except Exception:sys.exit('调用失败，请核对网络与本机配置。未自动重试。')
    else:sys.exit('使用 --check / --setup-api / --codex / --api')

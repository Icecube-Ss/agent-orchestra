"""Official text-only services for the local card editor."""
import json, re, os, shutil, sys, http.client, subprocess, tempfile
from pathlib import Path
import subscriptions
import task_fit

CLAUDE='Claude API'
BAILIAN='Alibaba Cloud Model Studio'
DEEP='DeepSeek API'
CODE='Claude Code'
MM_PLAN='MiniMax Token Plan'
MM_API='MiniMax API'
MM=(MM_PLAN,MM_API)
MM_URLS=('https://api.minimax.cn/v1/chat/completions','https://api.minimax.io/v1/chat/completions')
FLAGS={'--minimax-plan':MM_PLAN,'--minimax-api':MM_API,'--claude-api':CLAUDE,'--bailian':BAILIAN,'--deepseek':DEEP,'--claude-code':CODE}
ARK_PLAN='Ark Plan'
ALI_PLAN='AliBailian Token Plan'
ARK_PLAN_URLS=tuple('https://ark.cn-beijing.volces.com/api/'+s+'/v3/chat/completions' for s in ('plan','coding'))
PLANS=(ARK_PLAN,ALI_PLAN)
BACKUP_SERVICES=(*PLANS,BAILIAN,DEEP)
FLAGS.update({'--ark-plan':ARK_PLAN,'--bailian-plan':ALI_PLAN})
CHAT='/compatible-mode/v1/chat/completions'
URLS={ARK_PLAN:ARK_PLAN_URLS[0],ALI_PLAN:'https://token-plan.cn-beijing.maas.aliyuncs.com'+CHAT,MM_PLAN:MM_URLS[0],MM_API:MM_URLS[0],CLAUDE:'https://api.anthropic.com/v1/messages',
      BAILIAN:'https://dashscope.aliyuncs.com'+CHAT,
      DEEP:'https://api.deepseek.com/chat/completions'}
PREFIX='AgentOrchestra/CardEditor/'
SILENT=getattr(subprocess,'CREATE_NO_WINDOW',0)

def endpoint(service,url):
    """Accept the console Base URL and legacy Chat URL, but never change billing routes."""
    if service in (BAILIAN,ALI_PLAN):
        url=url.strip().removesuffix('/')
        if url.endswith('/compatible-mode/v1'):url+='/chat/completions'
        if service==ALI_PLAN and url!=URLS[ALI_PLAN]:
            raise ValueError('请使用百炼 Token Plan 北京地域的套餐专属 Base URL')
        if service==BAILIAN and url==URLS[ALI_PLAN]:
            raise ValueError('请使用套餐专用配置')
        if service==BAILIAN and re.fullmatch(r'https://[a-z0-9][a-z0-9-]{0,62}\.cn-beijing\.maas\.aliyuncs\.com'+CHAT,url):return url
        if url!=URLS[service]:raise ValueError('请使用百炼北京地域的官方 Base URL')
    if url==URLS[service]:return url
    if service==ARK_PLAN and url in ARK_PLAN_URLS:return url
    if service in MM and url in MM_URLS:return url
    raise ValueError('请使用该服务的官方接口地址')

def read(service):
    import vault as win32cred
    try:item=win32cred.CredRead(PREFIX+service,1)
    except Exception:return {},''
    try:
        data=json.loads(item['CredentialBlob'].decode('utf-16le'))
        key=data.pop('key')
        data['url']=endpoint(service,data['url'])
        check_channel(service,key)
        cfg={k:data[k] for k in ('model','url','effort')}
        if service in BACKUP_SERVICES:
            cfg.update(backup=data.get('backup',''),backupEffort=data.get('backupEffort',''))
            if service in task_fit.BAILIAN:
                cfg.update({k: data[k] for k in task_fit.FIELDS if k in data})
        return cfg,key
    except (KeyError,ValueError,TypeError):return {},''

def profiles():
    result={}
    for s,url in URLS.items():
        try:cfg,key=read(s)
        except ImportError:cfg,key={},''
        result[s]=dict({'url':url,'model':'','effort':''},**cfg,configured=bool(key))
    return result

def menu_model_id(value):
    """Only IDs usable by the text model selectors, never key-shaped values."""
    return (isinstance(value, str)
            and bool(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._:-]{0,126}',value))
            and (value=='ark-code-latest' or not value.lower().startswith(('sk-','ark-','bearer-'))))

def plan_models(data):
    """User-initiated discovery only. Never follow redirects or try metered keys."""
    if data.get('service')!=ALI_PLAN or not isinstance(data.get('url'),str):
        raise ValueError('Invalid Token Plan connection')
    url=endpoint(ALI_PLAN,data['url'])
    key=data.get('key','')
    if not isinstance(key,str):raise ValueError('Invalid Token Plan key')
    key=key.strip()
    if not key:
        saved,key=read(ALI_PLAN)
        if saved.get('url')!=url:raise ValueError('Token Plan key required')
    if not re.fullmatch(r'sk-sp-[!-~]{6,1194}',key):
        raise ValueError('Invalid Token Plan key')
    host,path=URLS[ALI_PLAN].removeprefix('https://').split('/',1)
    conn=http.client.HTTPSConnection(host,timeout=12)
    try:
        conn.request('GET','/'+path.removesuffix('/chat/completions')+'/models',
                     headers={'Authorization':'Bearer '+key,'Accept':'application/json'})
        response=conn.getresponse()
        if response.status!=200:
            raise ValueError(f'Token Plan HTTP {response.status}')
        body=response.read(1024*1024+1)
        if len(body)>1024*1024:raise ValueError('Invalid model list')
        payload=json.loads(body)
    except (OSError,http.client.HTTPException) as exc:
        raise ValueError('Model list unavailable') from exc
    except (UnicodeError,json.JSONDecodeError,RecursionError) as exc:
        raise ValueError('Invalid model list') from exc
    finally:
        conn.close()
    rows=payload.get('data') if isinstance(payload,dict) else None
    if not isinstance(rows,list):raise ValueError('Invalid model list')
    ids=list(dict.fromkeys(row['id'] for row in rows
                           if isinstance(row,dict) and menu_model_id(row.get('id'))
                           and row['id']!='ark-code-latest' and key not in row['id']))
    if not ids or len(ids)>1000:raise ValueError('Invalid model list')
    return ids

def check_minimax(service,cfg,key):
    if service not in MM:return
    if key.startswith('sk-cp')!=(service==MM_PLAN):
        raise ValueError('Token Plan 请使用 sk-cp 专属密钥，按量渠道请使用普通 API Key')
    if service==MM_PLAN and cfg['model'].lower()=='minimax-m4-highspeed':
        raise ValueError('MiniMax-M4-Highspeed 仅支持按量渠道')
    if cfg['effort'] and cfg['model'] not in ('MiniMax-M4','MiniMax-M4-Highspeed','MiniMax-M3.1-Flash'):
        raise ValueError('请将该模型的思考强度设为自动')

def check_channel(s,key):
    if s==ALI_PLAN and not key.startswith('sk-sp-'):raise ValueError('Token Plan 请使用 sk-sp- 专属密钥')
    if s==BAILIAN and key.startswith('sk-sp-'):raise ValueError('请使用套餐专用配置')

def backup_settings(d,model,choices):
    name=d.get('backup','').strip()
    effort=d.get('backupEffort','')
    if not name:return dict(backup='',backupEffort='')
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._:-]{0,126}',name) or name.lower().startswith(('sk-','ark-')) and name!='ark-code-latest':
        raise ValueError('请检查备选模型 ID')
    if name.casefold()==model.casefold():raise ValueError('备选模型须与默认模型不同')
    if effort and effort not in choices:raise ValueError('请选择该模型支持的思考强度')
    return dict(backup=name,backupEffort=effort)

def request(service,cfg,key,task,test=False):
    check_channel(service,key)
    check_minimax(service,cfg,key)
    url=endpoint(service,cfg['url'])
    host,path=url[8:].split('/',1)
    body=dict(model=cfg['model'],messages=[dict(role='user',content=task)])
    headers={'Content-Type':'application/json'}
    if service==CLAUDE:
        headers.update({'x-api-key':key,'anthropic-version':'2026-10-21'})
        body['max_tokens']=16 if test else 8192
    else:
        headers['Authorization']='Bearer '+key
        if test:body['max_completion_tokens' if service in MM else 'max_tokens']=16
        if cfg['effort']:body['reasoning_effort']=cfg['effort']
    conn=http.client.HTTPSConnection(host,timeout=35 if test else 600)
    import usage
    try:
        with usage.Attempt(service,cfg['model'],35 if test else 600,test=test) as attempt:
            conn.request('POST','/'+path,json.dumps(body).encode(),headers)
            r=conn.getresponse()
            if r.status!=200:raise ValueError(f'请求失败，HTTP {r.status}，请检查密钥、模型和参数')
            attempt.payload=data=json.load(r)
            if service==CLAUDE:
                answer=''.join(x['text'] for x in data['content'] if x['type']=='text')
            else:answer=data['choices'][0]['message'].get('content')
            if not test and (not isinstance(answer,str) or not answer.strip()):raise ValueError('未返回正文，请检查输出限制')
            return answer
    finally:
        conn.close()

def change(d):
    s=d['service']
    if s not in URLS:raise ValueError('未知服务')
    url=endpoint(s,d['url'].strip())
    model=d['model'].strip()
    if not re.fullmatch(r'[\w][\w.:-]{0,126}',model) or (model.lower().startswith(('sk-','ark-')) and not (s==ARK_PLAN and model=='ark-code-latest')):
        raise ValueError('请填写模型 ID')
    effort=d.get('effort','')
    choices={CLAUDE:[''],DEEP:['','none','low','high','max']}.get(s,['','low','medium','high','xhigh','max'])
    if s in (*PLANS,BAILIAN):choices=['none',*choices]
    if effort not in choices:
        raise ValueError('请核对模型支持的档位')
    cfg=dict(model=model,url=url,effort=effort)
    if s in BACKUP_SERVICES:
        cfg.update(backup_settings(d,model,choices))
    cfg.update(task_fit.preferences(s, d))
    key=d['key'].strip()
    if not key:
        old,key=read(s)
        if old.get('url')!=url:raise ValueError('请为此接口输入 API Key')
    if not key.isascii() or not key.isprintable() or len(key)<12 or ' ' in key:raise ValueError('请检查 API Key')
    check_channel(s,key)
    check_minimax(s,cfg,key)
    if d['action']=='directTest':
        request(s,cfg,key,'Reply OK',True)
    elif d['action']=='directSave':
        import vault as win32cred
        win32cred.CredWrite(dict(Type=1,TargetName=PREFIX+s,UserName=s,CredentialBlob=json.dumps(dict(cfg,key=key)),Persist=2),0)
    else:raise ValueError('未知操作')

def claude(task=None,policy=None):
    exe=shutil.which('claude.exe' if os.name=='nt' else 'claude')
    if not exe:return False
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('ANTHROPIC_','CLAUDE_'))}
    with tempfile.TemporaryDirectory() as folder:
        def run(args,timeout):
            return subprocess.run([exe,*args],cwd=folder,env=env,input=(task or '').encode() if timeout>10 else b'',capture_output=True,timeout=timeout,creationflags=SILENT,check=True).stdout.decode()
        try:
            info=json.loads(run(['auth','status'],6))
            if not info.get('loggedIn') or info.get('authMethod')!='claude.ai':return False
        except (ValueError,OSError,subprocess.SubprocessError):return False
        if task is None:return True
        def invoke(model,level):
            flags=['--model',model] if model else []
            if level:flags+=['--effort',level]
            import usage
            with usage.Attempt(CODE,model,600) as attempt:
                attempt.payload=data=json.loads(run(['-p',*flags,'--restricted','--tools','','--strict-mcp-config','--no-session-persistence','--output-format','json'],600))
                if data.get('is_error') or not data['result'].strip():raise ValueError('Claude Code failed')
                return data['result'].strip()

        return subscriptions.invoke(CODE,invoke,policy)

def ask(flag,task,policy=None):
    s=FLAGS[flag]
    if s==CODE:return claude(task,policy)
    cfg,key=read(s)
    if not key:raise ValueError('请先配置服务')
    if policy=='smart':raise ValueError('No automatic retry')
    if policy=='alt':
        if s not in BACKUP_SERVICES or not cfg.get('backup'):raise ValueError('No backup configured')
        cfg=dict(cfg,model=cfg['backup'],effort=cfg.get('backupEffort',''))
    task_fit.verify(s, policy, cfg['model'], cfg.get('effort', ''), enabled=cfg.get('taskFit'))
    return request(s,cfg,key,task)

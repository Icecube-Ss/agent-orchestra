"""Local model preferences. No key material is written to the profile."""
import os,json,re,tempfile,http.client,uuid
import task_fit
from pathlib import Path
import client_hosts, providers, subscriptions
BASE=Path(__file__).resolve().parent
TARGET='AgentOrchestra/Ark-DeepSeek/API'
ARK='Ark DeepSeek'
HOST='当前会话区模型'
URL='https://ark.cn-beijing.volces.com/api/v3/chat/completions'
def normalize(s):
    s=s.strip()
    if not re.fullmatch(r'[\w][\w .+-]{0,30}',s) or s.lower().startswith(('ark-','sk-')):
        raise ValueError('请输入模型商名称，例如 DeepSeek')
    return {'deepseek':'DeepSeek','openai':'OpenAI','glm':'GLM','doubao':'Doubao'}.get(s.casefold(),s[0].upper()+s[1:])

ANTIGRAVITY='Antigravity'
def is_antigravity(name):
    return client_hosts.identify(name)==ANTIGRAVITY

def host():
    # A launcher can identify its host even outside a live conversation.
    agent=os.getenv('CARD_AGENT_HOST')
    if agent is not None:
        return client_hosts.identify(agent) or HOST
    try:
        uuid.UUID(os.environ['CODEX_THREAD_ID'])
    except (KeyError,ValueError):
        return HOST
    return 'Codex'

def load():
    f=BASE/'models.json'
    if f.exists():return json.loads(f.read_text(encoding='utf8'))
    m=providers.SKILLS/'ark-deepseek/model.txt'
    return dict(vendor='DeepSeek',url=URL,model=m.read_text(encoding='utf-8-sig').strip() if m.exists() else '',zmodel='',effort='')

def persist(cfg):
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=BASE,delete=False) as fp:
        json.dump(cfg,fp,ensure_ascii=False,indent=2)
    os.replace(fp.name,BASE/'models.json')

def zinfo():
    c=providers.zchannels.config()
    pid=providers.zchannels.subscription(c)
    sel=c.get('defaultModelSelection',{})
    names=providers.zchannels.profiles(c).get(pid,{}).get('models',[])
    return dict(models=names,active=names[0] if names else '',level=sel.get('options',{}).get('reasoningLevel','') if pid==sel.get('providerId') else '')

def levels(model):
    return ['low','high','max'] if model.lower().startswith(('glm-5.4','glm-5.3')) else []

ARK_LEVELS={'none':'关闭思考','low':'低','medium':'中','high':'高','xhigh':'超高','max':'极致'}
ARK_PRESETS={f'deepseek-v4-1-flash-{v}':['none','low','high','max'] for v in ('261214','261017','260910')}

def ark_preferences(model,data):
    selected=data.get('arkLevels',[])
    if not isinstance(selected,list) or any(not isinstance(v,str) or v not in ARK_LEVELS for v in selected):
        raise ValueError('请检查 Ark 支持的思考强度')
    choices=ARK_PRESETS.get(model,[v for v in ARK_LEVELS if v in selected])
    effort=data.get('arkEffort','')
    if effort not in ['',*choices]:raise ValueError('请选择该模型支持的思考强度')
    return dict(arkLevels=choices,arkEffort=effort)

def hidden_models():
    """Local candidate visibility is independent of saved connection settings."""
    try:
        value=json.loads((BASE/'model-menu.json').read_text(encoding='utf8'))
    except FileNotFoundError:
        return {}
    if not isinstance(value,dict):raise ValueError('Invalid model preferences')
    return {name:ids for name,ids in value.items()
            if name in (ARK,*providers.direct.BACKUP_SERVICES) and isinstance(ids,list)
            and all(map(providers.direct.menu_model_id,ids))}

def update_model_menu(data):
    import external
    service=data.get('service')
    if service not in (ARK,*providers.direct.BACKUP_SERVICES):
        raise ValueError('Unknown model list')
    with external.writing():
        hidden=hidden_models()
        if data['action']=='removeModel':
            model=data.get('model')
            if not providers.direct.menu_model_id(model):raise ValueError('Invalid model ID')
            ids=hidden.setdefault(service,[])
            if model not in ids:ids.append(model)
        elif data['action']=='restoreModels':
            hidden.pop(service,None)
        else:raise ValueError('Unknown model action')
        with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=BASE,delete=False) as fp:
            json.dump(hidden,fp,ensure_ascii=False,indent=2)
        try:os.replace(fp.name,BASE/'model-menu.json')
        finally:Path(fp.name).unlink(missing_ok=True)
    return dict(hiddenModels=hidden)

def public():
    z=zinfo()
    cfg=load()
    try:cfg['hiddenModels']=hidden_models()
    except (OSError,ValueError,RecursionError):
        # A damaged optional menu must not block editing or overwrite the file.
        cfg['hiddenModels']={}
        cfg['menuError']=True
    return dict(**cfg,taskCatalog=task_fit.catalog(),zkeys=providers.zchannels.keys(providers.zchannels.config()),subscriptions=subscriptions.catalogs(cfg,z,levels),direct=providers.direct.profiles(),arkNames=ARK_LEVELS,arkPresets=ARK_PRESETS,host=host(),scoped=client_hosts.scoped(host()),z=z,levels={m:levels(m) for m in z['models']},configured=bool(providers.credential(TARGET)))

def check_ark(url,model):
    if url!=URL:raise ValueError('仅允许 Ark 北京区域官方 Chat 接口，请检查地址')
    if not re.fullmatch(r'[a-zA-Z0-9][\w.:-]{1,126}',model) or model.startswith(('ark-','sk-')):
        raise ValueError('请填写模型 ID 或接入点 ID，不能填写密钥')

def test(model,key,effort):
    if not key:
        item=providers.credential(TARGET)
        if not item:raise ValueError('请先填写 API Key')
        key=item['CredentialBlob'].decode('utf-16le')
    conn=http.client.HTTPSConnection('ark.cn-beijing.volces.com',timeout=25)
    try:
        payload=dict(model=model,messages=[dict(role='user',content='Reply OK')],max_tokens=8)
        if effort:payload['reasoning_effort']=effort
        body=json.dumps(payload).encode()
        import usage
        with usage.Attempt(ARK,model,25,test=True) as attempt:
            conn.request('POST','/api/v3/chat/completions',body,{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
            r=conn.getresponse()
            if r.status!=200:raise ValueError(f'连接失败，HTTP {r.status}，请核对模型与密钥权限')
            attempt.payload=json.load(r)
            if not attempt.payload.get('choices'):raise ValueError('未收到标准 Chat 响应')
    finally:conn.close()

def change(d):
    action=d['action']
    if action=='listPlanModels':return dict(models=providers.direct.plan_models(d))
    if action in ('removeModel','restoreModels'):return update_model_menu(d)
    cfg=load()
    if action=='zkey':
        choice=dict(provider=d['provider'],model=d['model'])
        if not providers.zchannels.ready({'zkey':choice},providers.zchannels.config()):
            raise ValueError('请选择客户端中的 API Key 配置')
        cfg['zkey']=choice
        persist(cfg)
        return public()
    if action=='subscription':
        service=d['service']
        catalogs=subscriptions.catalogs(cfg,zinfo(),levels)
        route=subscriptions.validate(service,d,catalogs[service])
        route.update(task_fit.preferences(service, d))
        cfg.setdefault('routes',{})[service]=route
        if service=='ZCode':cfg.update(zmodel=route['model'],effort=route['level'])
        persist(cfg)
        return public()
    if action=='bailianVendor':
        cfg['bailianVendor']=normalize(d['vendor'])
        persist(cfg)
        return public()
    if action in ('directTest','directSave'):
        providers.direct.change(d)
        return public()
    if action=='vendor':cfg['vendor']=normalize(d['vendor'])
    elif action=='zcode':
        model,effort=d['zmodel'],d['effort']
        info=zinfo()
        if model and model not in info['models']:raise ValueError('该账号未配置此模型')
        if effort and effort not in levels(model or info['active']):raise ValueError('请选择受支持的思考强度')
        cfg.get('routes',{}).pop('ZCode',None)
        cfg.update(zmodel=model,effort=effort)
    elif action in ('ark','test'):
        model=d['model'].strip()
        check_ark(d['url'].strip(),model)
        prefs=ark_preferences(model,d)
        secondary=providers.direct.backup_settings(d,model,ARK_PRESETS.get(d.get('backup','').strip(),ARK_LEVELS))
        prefs.update(arkBackup=secondary['backup'],arkBackupEffort=secondary['backupEffort'])
        prefs.update(task_fit.preferences(ARK, d, ARK_PRESETS))
        key=d['key'].strip()
        if key and (not key.isascii() or not key.isprintable() or len(key)<12):raise ValueError('请检查 API Key 格式')
        if action=='test':
            test(model,key,prefs["arkEffort"])
            return public()
        if key:
            import vault as win32cred
            win32cred.CredWrite(dict(Type=1,TargetName=TARGET,UserName=model,CredentialBlob=key,Persist=2),0)
        elif not providers.credential(TARGET):raise ValueError('请先填写 API Key')
        for field in task_fit.FIELDS:
            cfg.pop(field, None)
        cfg.update(model=model,url=URL,**prefs)
    else:raise ValueError('未知操作')
    persist(cfg)
    return public()

def display(service,agent):
    if service==HOST:return agent
    if service==agent and agent in (ANTIGRAVITY,'ZCode'):return agent+' CLI'
    return service

def model_head(model, fallback):
    """Keep the family name, never an endpoint ID or a variant such as Flash."""
    # A generation attached to Qwen (qwen4-max) is part of the displayed family.
    match=re.match(r"^([a-z]+)([0-9]+(?:\.[0-9]+)*)?(?:[-_ .:]|$)",(model or "").strip(),re.I)
    if not match:return fallback
    brand=(match[1] or "").lower()
    if brand=="qwen":return "Qwen"+(match[2] or "")
    return {"deepseek":"DeepSeek","doubao":"Doubao","glm":"GLM","kimi":"Kimi",
            "minimax":"MiniMax","qvq":"QVQ","qwenlong":"QwenLong","claude":"Claude",
            "gemini":"Gemini","gpt":"GPT","llama":"Llama","mistral":"Mistral",
            "grok":"Grok","hunyuan":"Hunyuan","ernie":"ERNIE","seed":"Seed"}.get(brand,fallback)


def card_labels(row,cfg,state):
    """Compiled roles contain channel IDs. Use the model selected for each slot."""
    direct=providers.direct
    labels={}
    for slot,via in [('lead',row['lead']),('execute',row['execute']),*(('review',s) for s in row['review'])]:
        if via in (ARK,direct.ARK_PLAN):
            service,prefix,fallback=ARK,'Ark ',cfg['vendor']
        elif via in (direct.BAILIAN,direct.ALI_PLAN):
            service,prefix,fallback=direct.BAILIAN,'AliBailian ',cfg.get('bailianVendor','Qwen')
        else:
            continue
        alt=row.get('policies',{}).get(slot+'|'+via)=='alt'
        if via==ARK:
            model=cfg.get('arkBackup' if alt else 'model')
        else:
            model=state.get(via,{}).get('backup' if alt else 'model')
        smart_execution = slot == 'execute' and row.get('task_fit')
        name = prefix.strip() if smart_execution else prefix + model_head(model, fallback)
        if name not in labels.setdefault(service,[]):labels[service].append(name)
    return {service:' / '.join(names) for service,names in labels.items()}


def render(rows,agent=None,*,state=None,english=False):
    agent=agent or host()
    cfg=load()
    # Only the emitted snapshot changes. Saved names and fixed policies survive toggling.
    revision = None
    seen = set()
    for x in rows:
        if x['execute'] in task_fit.SUPPORTED:
            if revision is None:
                options = BASE/'options.json'
                revision = task_fit.digest(options.read_text(encoding='utf-8-sig') if options.exists() else '')
            x = task_fit.decorate(x, cfg, state or {}, revision)
        label=x['label']
        involved=[x['lead'],x['execute'],*x['review']]
        # Distinguish a separately invoked CLI from the local host before substituting HOST.
        if agent in (ANTIGRAVITY,'ZCode') and agent in involved:
            label=re.sub(re.escape(agent)+r'(?! CLI| API Key)',agent+' CLI',label)
        if HOST in involved:
            label=re.sub(r'Codex(?! CLI)|当前会话区模型',lambda _:agent,label)
        for service,name in card_labels(x,cfg,state or {}).items():
            label=label.replace(service,name)
        if x.get("lead_review"):
            label += " · Lead review" if english else " · 主导方复核"
            if x["lead"] != HOST:
                label += " (+1 external request)" if english else "（额外调用 1 次）"
        base, n = label, 1
        while label.casefold() in seen:
            n += 1
            label = f'{base} · {n}'
        seen.add(label.casefold())
        yield dict(x,label=label)

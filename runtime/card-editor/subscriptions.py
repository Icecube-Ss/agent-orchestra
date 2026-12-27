"""Subscription route catalogs and quota-only retry for local CLI adapters."""
import json, os, re, subprocess, sys
from pathlib import Path
AG='Antigravity'
Z='ZCode'
CC='Claude Code'
CX='Codex CLI'
DEFAULT={'model':'Claude Opus 5.5','level':'medium','backup':'Gemini Carbon','backupLevel':'medium',
         'primaryId':'claude-opus-5-5-medium','backupId':'gemini-4-carbon-medium'}
cached={}

def pool(mid):
    mid=mid.lower()
    if mid.startswith('gemini-'):return 'Gemini'
    if mid.startswith(('claude-','gpt-')):return 'Claude / GPT'
    return ''

def cross_pool(primary,backup):
    a,b=pool(primary),pool(backup)
    return bool(a and b and a!=b)

def model_pool(variants):
    groups={pool(v) for v in variants.values()}
    return groups.pop() if len(groups)==1 else ''

def agy(refresh=False):
    if cached and not refresh:return cached
    import clients
    exe=clients.agy()
    try:
        if not exe:raise FileNotFoundError
        result=subprocess.run([str(exe),'models'],capture_output=True,timeout=10,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),check=True)
        groups={}
        for line in result.stdout.decode('utf8','replace').splitlines():
            found=re.fullmatch(r'([a-zA-Z0-9_.-]+)\s+(.+)',line.strip())
            if not found:continue
            mid,title=found.groups()
            m=re.fullmatch(r'(.+) \((Low|Medium|High|XHigh|Max|Ultra)\)',title,re.I)
            name,level=(m[1],m[2].lower()) if m else (title,'')
            groups.setdefault(name,{})[level]=mid
        if groups:cached.update(models=groups,live=True)
        else:raise ValueError()
    except (OSError,ValueError,subprocess.SubprocessError):
        cached['live']=False
        cached.setdefault('models',{DEFAULT['model']:{'medium':DEFAULT['primaryId']},DEFAULT['backup']:{'medium':DEFAULT['backupId']}})
    return cached

def codex():
    try:
        raw=json.loads((Path(os.getenv('CODEX_HOME') or Path.home()/'.codex')/'models_cache.json').read_bytes())
        return {x['slug']:[l['effort'] for l in x['supported_reasoning_levels']] for x in raw['models'] if x.get('visibility')=='list'}
    except (OSError,ValueError,KeyError,TypeError):return {}

def catalogs(cfg,z,levels):
    ag=agy()
    saved=cfg.get('routes',{})
    def item(s,models,active='',default=None):
        return dict(models=models,active=active,route=primary_only(s,saved.get(s,default or {})))
    return {AG:dict(item(AG,{k:list(v) for k,v in ag['models'].items()},default=DEFAULT),live=ag['live'],variantIds=ag['models'],pools={k:model_pool(v) for k,v in ag['models'].items()}),
            Z:item(Z,{m:levels(m) for m in z['models']},z['active'],dict(model=cfg.get('zmodel',''),level=cfg.get('effort',''))),
            CX:item(CX,codex()),
            CC:item(CC,{'opus':['low','medium','high','xhigh','max'],'sonnet':['low','medium','high'],'haiku':[]})}

def primary_only(service,route):
    if service!=Z:return route
    return {k:v for k,v in route.items() if k not in ('backup','backupLevel','backupId')}

def validate(service,d,catalog):
    route={}
    for key,level,field in [('model','level','primaryId'),('backup','backupLevel','backupId')]:
        if service==Z and key=='backup':return route
        name=d.get(key,'')
        effort=d.get(level,'')
        actual=name or (catalog['active'] if key=='model' else '')
        if (name and name not in catalog['models']) or (key=='model' and service==AG and not name):
            raise ValueError('请重新检测后选择可用模型')
        choices=catalog['models'].get(actual,[])
        if effort not in choices and (effort or (service==AG and actual)):
            raise ValueError('请选择该模型支持的思考强度')
        route[key]=name
        route[level]=effort
        route[field]=agy()['models'][name][effort] if service==AG and name else name
    if route['backup'] and route['backup']==(route['model'] or catalog['active']):
        raise ValueError('备选模型须与默认模型不同')
    if service==AG and route['backupId'] and not cross_pool(route['primaryId'],route['backupId']):
        raise ValueError('请选择其他额度组的备选模型')
    if service in (CC,CX) and route['backup'] and not route['model']:
        raise ValueError('配置备选前请指定默认模型')
    return route

def route_for(service):
    path=Path(__file__).with_name('models.json')
    return primary_only(service,json.loads(path.read_bytes()).get('routes',{}).get(service,{})) if path.exists() else {}

def quota(message):
    return bool(re.search(r'insufficient quota|quota (?:has been |is )?(?:exceeded|exhausted|depleted|reached)|(?:weekly|daily|usage) limit (?:reached|exceeded)|(?:额度|配额)(?:已)?(?:耗尽|不足|用完|用尽|超限)',re.sub(r'[_\s-]+',' ',message.lower())))

def invoke(service,call,policy=None):
    route=route_for(service)
    if policy in ('alt','smart') and (service==Z or not route.get('backup')):
        raise ValueError('No backup configured')
    if policy=='alt':return call(route['backup'],route['backupLevel'])
    if policy=='main':return call(route.get('model',''),route.get('level',''))
    try:return call(route.get('model',''),route.get('level',''))
    except subprocess.CalledProcessError as exc:
        if service==Z or not route.get('backup') or not quota((exc.stderr or b'').decode(errors='replace')):raise
        print(f"{service} quota exhausted: {route['model']} -> {route['backup']}",file=sys.stderr,flush=True)
        return call(route['backup'],route['backupLevel'])

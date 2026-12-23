"""API-only extensions. No redirects, automatic fallback, or credentials in options."""
from contextlib import contextmanager
import http.client
import json
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit, quote

FILE=Path(__file__).with_name('options.json')
PREFIX='AgentOrchestra/External/'
OFFICIAL={
 'kimi':('Kimi','https://api.moonshot.cn/v1','https://platform.kimi.com/docs/get-api-key'),
 'bigmodel':('智谱 BigModel','https://open.bigmodel.cn/api/paas/v4','https://docs.bigmodel.cn/cn/guide/develop/openai/introduction'),
 'gemini':('Google Gemini','https://generativelanguage.googleapis.com/v1beta','https://aistudio.google.com/api-reference/generate-content'),
 'hunyuan':('腾讯混元 TokenHub','https://tokenhub.tencentmaas.com/v1','https://cloud.tencent.com/document/product/1823/131382'),
 'qianfan':('百度千帆','https://qianfan.baidubce.com/v2','https://cloud.baidu.com/doc/qianfan-api/s/wmwbl48n4'),
 'xai':('xAI Grok','https://api.x.ai/v1','https://docs.grok.com/developers/rest-api-reference/inference/chat'),
 'mistral':('Mistral AI','https://api.mistral.ai/v1','https://docs.mistral.ai/getting-started/quickstarts/studio/activate-and-generate-api-key'),
 'cohere':('Cohere','https://api.cohere.ai/compatibility/v1','https://docs.cohere.com/docs/compatibility-api')
}
CATALOG={k:dict(id=k,name=n,url=u,docs=d,protocol='gemini' if k=='gemini' else 'chat') for k,(n,u,d) in OFFICIAL.items()}
@contextmanager
def writing():
    # All editor processes share this sidecar, even when options.json is replaced.
    import os
    with FILE.with_suffix(".lock").open("a+b") as f:
        f.seek(0)
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def read():
    try:data=json.loads(FILE.read_text(encoding='utf-8-sig'))
    except (FileNotFoundError,ValueError):return {}
    return data.get('directory',{}) if isinstance(data,dict) else {}

def vault(ref):
    if not ref:return ''
    if not re.fullmatch('[0-9a-f]{32}',ref):raise ValueError('Invalid credential reference')
    import vault as win32cred
    return win32cred.CredRead(PREFIX+ref,1)['CredentialBlob'].decode('utf-16le')

def store(key):
    import vault as win32cred
    ref=secrets.token_hex(16)
    win32cred.CredWrite(dict(Type=1,TargetName=PREFIX+ref,CredentialBlob=key,Persist=2),0)
    return ref

def forget(ref):
    if ref:
        if not re.fullmatch('[0-9a-f]{32}',ref):raise ValueError('Invalid credential reference')
        import vault as win32cred
        win32cred.CredDelete(PREFIX+ref,1,0)

def status():
    out={}
    for who,c in read().get('items',{}).items():
        try:ok=bool(vault(c.get('ref'))) or not c.get('ref') and local(c['url'])
        except Exception:ok=False
        out[who]=dict(ok=ok,note=c['model'] if ok else 'API Key unavailable')
    return out

def local(url):
    return urlsplit(url).hostname in ('127.0.0.1','localhost','::1')

def endpoint(url):
    u=urlsplit(url)
    if (len(url)>1024 or not u.hostname or u.username is not None or u.query or u.fragment or
        not url.isascii() or not url.isprintable() or re.search(r'[\\\s?#]',url)
        or not (u.scheme=='https' or u.scheme=='http' and local(url))):
        raise ValueError('请填写 HTTPS 基础地址，本机回环可用 HTTP。不要包含账号、查询参数或密钥。')
    if u.port==0:raise ValueError('Invalid port')
    return u

def lookup(pid):
    item=CATALOG[pid]
    u=urlsplit(item['docs'])
    conn=http.client.HTTPSConnection(u.hostname,timeout=4)
    try:
        conn.request('GET',u.path,headers={'Accept':'text/html,text/plain'})
        r=conn.getresponse()
        text=r.read(1500000).decode('utf8','ignore')
        match=item['url'] in text or pid=='gemini' and 'generateContent' in text
        return dict(found=r.status==200 and match)
    except (OSError,http.client.HTTPException):return dict(found=False)
    finally:conn.close()

def call(c,key,task=None):
    u=endpoint(c['url'])
    protocol=c['protocol']
    headers={'Content-Type':'application/json'}
    model=c.get('model','')
    path='/models'
    body=None
    if protocol=='gemini':
        if key:headers['x-goog-api-key']=key
        if task:
            path='/models/'+quote(model,safe='')+':generateContent'
            body=dict(contents=[dict(role='user',parts=[dict(text=task)])])
    elif protocol=='messages':
        if key:headers['x-api-key']=key
        headers['anthropic-version']='2023-06-01'
        if task:
            path='/messages'
            body=dict(model=model,max_tokens=4096,messages=[dict(role='user',content=task)])
    elif protocol=='chat':
        if key:headers['Authorization']='Bearer '+key
        if task:
            path='/chat/completions'
            body=dict(model=model,messages=[dict(role='user',content=task)])
    else:raise ValueError('Unknown protocol')
    conn=(http.client.HTTPSConnection if u.scheme=='https' else http.client.HTTPConnection)(u.hostname,u.port,timeout=180 if task else 10)
    import usage
    from contextlib import nullcontext
    try:
        tracking=usage.Attempt('external:'+c.get('id','custom'),model,180) if task else nullcontext()
        with tracking as attempt:
            conn.request('POST' if task else 'GET',u.path.rstrip('/')+path,json.dumps(body).encode() if body else None,headers)
            r=conn.getresponse()
            if r.status!=200:raise ValueError('HTTP '+str(r.status)+' · 请核对接口和权限，可手动添加模型。')
            data=json.loads(r.read(4194304))
            if not task:
                ids=[m['name'].removeprefix('models/') for m in data['models'] if 'generateContent' in m.get('supportedGenerationMethods',['generateContent'])] if protocol=='gemini' else [m['id'] for m in data['data']]
                return list(dict.fromkeys(x for x in ids if valid_model(x)))[:200]
            attempt.payload=data
            if protocol=='chat':
                answer=data['choices'][0]['message']['content']
            else:
                parts=data['content'] if protocol=='messages' else data['candidates'][0]['content']['parts']
                answer='\n'.join(p['text'] for p in parts if 'text' in p and not p.get('thought'))
            if not isinstance(answer,str) or not answer.strip():raise ValueError('未收到有效正文')
            return answer
    except (OSError,http.client.HTTPException):
        raise ValueError('连接失败，请检查网络、证书和基础地址。') from None
    except (KeyError,IndexError,TypeError,AttributeError,json.JSONDecodeError,UnicodeError):
        raise ValueError('响应与所选协议不匹配，可手动输入模型 ID。') from None
    finally:
        conn.close()

def valid_model(s):
    return isinstance(s,str) and bool(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._:/@+-]{0,159}',s))

def setup(d,items):
    pid=d['id']
    if not re.fullmatch('[a-z][a-z0-9-]{0,39}',pid):raise ValueError('Provider ID 需以小写字母开头，仅支持小写字母、数字和短横线')
    who='external:'+pid
    old=items.get(who,{})
    if d.get('editing')!=bool(old):raise ValueError('Provider ID 已存在或配置已变更')
    label=d['name'].strip()
    if not re.fullmatch(r'[\w .()（）+-]{1,24}',label):raise ValueError('显示名称请使用 1–24 个文字、数字、空格或短横线')
    c=dict(id=pid,name=label,protocol=d['protocol'],url=d['url'].strip().rstrip('/'))
    if old and old['name']!=label:raise ValueError('Display name cannot be changed')
    # Keep the official template for editing existing installations only.
    if pid=='bigmodel' and not old:raise ValueError('请通过 ZCode 接入 BigModel 或 Z.AI')
    if pid in CATALOG:
        if not d.get('official') or any(c[k]!=CATALOG[pid][k] for k in c):raise ValueError('官方服务请使用官方目录')
    elif d.get('official'):raise ValueError('Unknown provider')
    if old and (c['url']!=old['url'] or c['protocol']!=old['protocol']):
        raise ValueError('请新建服务以更换协议或地址，防止已启用的卡片误发任务。')
    if c['protocol'] not in ('chat','messages','gemini'):raise ValueError('Invalid protocol')
    endpoint(c['url'])
    key=d.get('key','').strip()
    if key and any(key in v for v in (c['url'],label,pid,*d.get('models',[]))):raise ValueError('请勿在非密钥字段填写 API Key')
    if key and (not key.isascii() or not key.isprintable() or len(key)>1200):raise ValueError('Invalid API Key')
    if not key and old.get('ref'):
        c['ref']=old['ref']
    if not key and not c.get('ref') and not local(c['url']):raise ValueError('请输入 API Key')
    return who,c,key

def manage(editor,d):
    if d['action'] in ('lookup','models'):return apply_change(editor,d)
    with writing():return apply_change(editor,d)

def apply_change(editor,d):
    directory=read()
    items=directory.setdefault('items',{})
    hidden=directory.setdefault('hidden',[])
    action=d['action']
    if action=='lookup':return lookup(d['id'])
    if d['rev']!=editor.revision():raise ValueError('配置已变更，请刷新后重试')
    if action=='models':
        who,c,key=setup(d,items)
        return call(c,key or vault(c.get('ref')))
    rows,enabled=editor.config() if editor.CONFIG.exists() else (editor.defaults(),[])
    builtins={editor.role(s) for s in editor.SERVICES[1:]}
    who=d.get('service')
    new=obsolete=None
    if action=='remove':
        if d.get('confirm')!=who or not who:raise ValueError('请确认删除')
        if who in items:obsolete=items.pop(who).get('ref')
        elif who in builtins and who not in hidden:hidden.append(who)
        else:raise ValueError('Unknown service')
        enabled=[s for s in enabled if editor.role(s)!=who]
        rows=[x for x in rows if who not in map(editor.role,[x['lead'],x['execute'],*x['review']])]
    elif action=='restore' and who in hidden and who in builtins:
        if d.get('allDefaults') is True:
            # Only restore visibility. Keep account routes, extensions and cards untouched.
            hidden[:]=[s for s in hidden if s not in builtins]
        else:hidden.remove(who)
    elif action=='save':
        who,c,key=setup(d,items)
        taken=[*editor.SERVICES,'Codex','OpenAI','Claude','MiniMax','Ark','DeepSeek']
        taken.extend(x['name'] for k,x in items.items() if k!=who)
        taken.extend(v['name'] for k,v in CATALOG.items() if k!=c['id'])
        if c['name'].casefold() in {x.casefold() for x in taken}:raise ValueError('名称已存在')
        models=d['models']
        if not isinstance(models,list) or not 1<=len(models)<=200 or not all(map(valid_model,models)) or d['model'] not in models:raise ValueError('请添加模型并选择默认模型')
        c.update(models=list(dict.fromkeys(models)),model=d['model'])
        if key:
            obsolete=items.get(who,{}).get('ref')
            new=c['ref']=store(key)
        items[who]=c
    else:raise ValueError('Invalid action')
    try:
        if d['rev']!=editor.revision():raise ValueError('配置已变更，请刷新后重试')
        editor.write(editor.CONFIG,rows,enabled,directory=directory)
    except Exception:
        forget(new)
        raise
    if action=='restore':
        return dict(ok=True,rev=editor.revision(),hidden=hidden,services=editor.services())
    try:forget(obsolete)
    except Exception:return dict(warning=True)
    return dict(ok=True)

def invoke(who,task):
    data=json.loads(FILE.read_text(encoding='utf-8-sig'))
    if not task or who not in data['enabled']:raise ValueError('Service not enabled')
    c=data['directory']['items'][who]
    key=vault(c.get('ref'))
    if not key and not local(c['url']):raise ValueError('Missing API key')
    return call(c,key,task)

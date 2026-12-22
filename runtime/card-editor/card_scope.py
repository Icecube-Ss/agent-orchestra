"""Local collaboration card preferences. Never read message bodies."""
import json, os, sqlite3, uuid
from pathlib import Path

def folder(path):
    if os.name=='nt':
        if path.startswith('\\\\?\\UNC\\'): path='\\\\'+path[8:]
        elif path.startswith('\\\\?\\'): path=path[4:]
    return os.path.normcase(os.path.normpath(path)) if path else ''

TRIGGERS={'first':True,'follow':True,'queue':False,'steer':False}

def validate(value):
    if not isinstance(value,dict) or type(value.get('default')) is not bool:
        raise ValueError('Invalid card scope')
    switches=value.get('triggers',{})
    if not isinstance(switches,dict) or any(k not in TRIGGERS or type(v) is not bool for k,v in switches.items()):
        raise ValueError('Invalid card triggers')
    out={'default':value['default'],'triggers':{**TRIGGERS,**switches}}
    for kind in ('folders','threads'):
        rules=value.get(kind)
        if not isinstance(rules,dict): raise ValueError('Invalid rules')
        out[kind]={}
        for k,v in rules.items():
            if type(v) is not bool or not k or '\x00' in k: raise ValueError('Invalid rule')
            if kind=='folders':
                k=folder(k)
                if not os.path.isabs(k): raise ValueError('Absolute path required')
            else: k=str(uuid.UUID(k))
            out[kind][k]=v
    return out

def read(file):
    raw=json.loads(file.read_text(encoding='utf-8-sig')) if file.exists() else {}
    return validate(raw['scope'] if isinstance(raw,dict) and 'scope' in raw else dict(default=True,folders={},threads={}))

def allows(file,thread,cwd):
    scope=read(file) if not isinstance(file,dict) else file
    return scope['threads'].get(thread,scope['folders'].get(folder(cwd),scope['default']))

def inventory(home=None, *, thread=None):
    root=home or Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
    dbs=[p for p in root.glob('state_*.sqlite') if p.stem[6:].isdigit()]
    if not dbs: return None
    path=max(dbs,key=lambda p:int(p.stem[6:]))
    try:
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)
        try:
            state=root/'.codex-global-state.json'
            prefs=json.loads(state.read_bytes()) if state.exists() else {}
            mapping=prefs.get('app-server-project-id-by-legacy-project-id-by-host',{}).get('local:'+str(root),{})
            assignments=prefs.get('thread-project-assignments',{})
            unrelated=set(prefs.get('projectless-thread-ids',[]))
            projects={}
            paths={}
            for pid,label,path in db.execute("""SELECT p.id,p.name,r.path FROM projects p
                    JOIN project_roots r ON p.id=r.project_id ORDER BY p.position,r.position"""):
                key=folder(path)
                if not key: continue
                projects.setdefault(pid,[dict(id=None,path=key,name=label or Path(path).name)])
                paths[key]=pid
            title="NULL" if thread else "substr(coalesce(nullif(name,''),title),1,90)"
            rows=db.execute(f"""SELECT id,cwd,{title},project_id
                FROM threads WHERE {"id=? AND" if thread else ""} archived=0 AND attached_thread_parent_id IS NULL
                AND agent_path IS NULL AND thread_section_id IS NULL AND is_pinned=0
                AND source IN ('vscode','cli','appServer','app_server','desktop')
                ORDER BY updated_at_ms DESC,updated_at DESC""",(thread,) if thread else ())
            for tid,cwd,name,pid in rows:
                if tid in unrelated: continue
                try: tid=str(uuid.UUID(tid))
                except ValueError: continue
                assignment=assignments.get(tid) or {}
                legacy=assignment.get('projectId')
                if legacy and not pid:
                    pid=mapping.get(legacy) or legacy
                pid=pid or paths.get(folder(cwd))
                if pid not in projects: continue
                project=projects[pid][0]
                projects[pid].append(dict(id=tid,path=project['path'],project=project['name'],name=name or tid))
            return [item for group in projects.values() for item in group]
        finally: db.close()
    except (sqlite3.Error,OSError,ValueError,TypeError,AttributeError): return None

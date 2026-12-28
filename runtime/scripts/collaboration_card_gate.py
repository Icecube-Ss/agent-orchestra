"""Read only the active local thread. Apply scope and manual trigger preferences."""
import json
import os
from pathlib import Path
import re
import uuid, sys

SETTINGS = re.compile(
    r"(?:#{1,6}[ \t]+)?(?:打开(?:协作(?:卡片)?|写作)设置|"
    r"Open[ \t]+collaboration[ \t]+card[ \t]+settings)[。.!！]?",
    re.IGNORECASE | re.ASCII,
)


def settings_command(parts):
    """Only a standalone text command can bypass the normal card decision."""
    return (len(parts) == 1 and parts[0].get("type", "input_text") in ("input_text", "text")
            and SETTINGS.fullmatch(parts[0].get("text", "").strip()) is not None)


def decision(records, switches=None, steer=False):
    switches=switches or {"first":True,"follow":True,"queue":False,"steer":False}
    messages = 0
    for line in records:
        if not line.strip():
            continue
        event = json.loads(line)
        p = event.get("payload") or {}
        kind = p.get("type")
        if event.get("type") == "event_msg":
            if kind in ("task_complete", "turn_aborted"):
                return "SKIP"
            if kind == "task_started":
                a = p.get("turn_attribution") or {}
                trigger=a.get("turn_trigger")
                if (trigger not in ("composer","queue") or a.get("parent_turn_id")
                        or a.get("initiating_agent_path")):
                    return "SKIP"
                if steer:
                    return "SHOW" if messages>=2 and switches["steer"] else "SKIP"
                if messages!=1: return "SKIP"
                if trigger=="queue": return "SHOW" if switches["queue"] else "SKIP"
                if switches["first"]!=switches["follow"]: return "CHECK_HISTORY"
                return "SHOW" if switches["first"] else "SKIP"
        if event.get("type") == "response_item":
            if p.get("role") == "user":
                parts = p.get("content", [])
                if any(part.get("text","").lstrip().startswith("# AGENTS.md instructions") for part in parts):
                    if messages:
                        continue
                    return "SKIP"
                if any(part.get("text","").lstrip().startswith("<send_user_message_question_reply>") for part in parts):
                    if steer and messages: continue
                    return "SKIP"
                # Records are newest first. Earlier prompts must not suppress a new steer.
                if messages == 0 and settings_command(parts):
                    return "SKIP"
                messages += 1
            if "request_user_input_async" in p.get("name","") and not (steer and messages):
                return "SKIP"
    return "SKIP"

def session_file(root, thread):
    # Some desktop sessions append a second UUID to the rollout filename.
    # Match the file's actual session ID, never the extra UUID alone.
    matches = []
    for path in root.glob("*/*/*/*-" + thread + "*.jsonl"):
        with path.open("rb") as fp:
            meta = json.loads(fp.readline())
        if meta.get("type") == "session_meta" and meta.get("payload", {}).get("id") == thread:
            matches.append(path)
    return matches[0] if len(matches) == 1 else None

def check(steer=False, *, context=None):
    thread = str(uuid.UUID(os.environ["CODEX_THREAD_ID"]))
    root = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")/"sessions"
    path = session_file(root, thread)
    if path is None:
        return "SKIP"
    with path.open("rb") as f:
        size = f.seek(0,2)
        start = max(0, size - 4194304)
        f.seek(start)
        if start:
            f.readline()
        records=reversed(f.read().splitlines())
        settings=Path(__file__).resolve().parents[1]/'card-editor'
        f.seek(0)
        cwd=json.loads(f.readline())['payload'].get('cwd')
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'card-editor'))
        try:
            import card_scope
            scope=card_scope.read(settings/'options.json')
            if scope['folders'] and thread not in scope['threads']:
                projects=card_scope.inventory(root.parent,thread=thread)
                cwd=next((x['path'] for x in projects or [] if x['id']==thread),cwd)
            if not card_scope.allows(scope,thread,cwd): return 'SKIP'
            if context is not None:
                context.extend((thread,card_scope.folder(cwd or "")))
            switches=scope['triggers']
            result=decision(records,switches,steer)
            if result!='CHECK_HISTORY': return result
            # Count distinct starts, not tool calls, compactions or card replies.
            count=0
            for line in f:
                if b'task_started' not in line: continue
                event=json.loads(line)
                if event.get('type')=='event_msg' and event['payload'].get('type')=='task_started':
                    count+=1
                    if count==2: break
            return 'SHOW' if count and switches['first' if count==1 else 'follow'] else 'SKIP'
        except (ImportError,ValueError,TypeError,OSError,AttributeError):
            return 'SKIP'
        finally:
            sys.path.pop(0)

def prepare(steer=False):
    context=[]
    if check(steer,context=context) != "SHOW":
        return "SKIP"
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"card-editor"))
        import bridge, editor, host_turns
        english=editor.english()
        snapshot=bridge.menu(context=context,agent="Codex",include_rows=True)
        menu=snapshot["rows"]
        if len(menu)<2:return "SKIP"
        if any(row.get("lead_review") for row in menu):
            turn,_=host_turns.claim("Codex",context)
            if not host_turns.bind(turn,snapshot["revision"]):
                return "SKIP_MENU_ERROR"
            for index,row in enumerate(menu,1):
                if row.get("lead_review"):
                    row["review_flow"]=dict(turn=turn,card=index)
        # A presentation hint on the snapshot only. Leave saved roles and labels intact.
        if english:
            menu[0]=dict(menu[0],ui_language="en")
        return "SHOW\n"+json.dumps(menu,ensure_ascii=False,separators=(',',':'))
    except Exception:
        return "SKIP_MENU_ERROR"

if __name__ == "__main__":
    try:
        print(prepare("--steer" in sys.argv) if sys.argv[1:] in (["--card"],["--card","--steer"]) else check() if len(sys.argv)==1 else "SKIP")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print("SKIP")

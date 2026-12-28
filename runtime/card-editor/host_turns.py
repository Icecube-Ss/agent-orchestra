"""Short-lived host contexts. Never store prompts, choices' labels, paths or raw client IDs."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import time
import uuid

import card_scope

DB=Path(__file__).with_name("host-turns.sqlite3")
TITLE=("本轮使用哪种协作模式？选择外部服务会发送必要内容。"
       "OpenAI API和Claude API 可能按量计费，如需修改配置项请在输入框输入：打开协作卡片设置")
TITLE_EN=("Which collaboration mode would you like to use this turn? "
          "External services receive the content they need. OpenAI API and Claude API usage may incur charges. "
          "To change settings, send “Open collaboration card settings” on its own.")
SETTINGS = re.compile(
    r"(?:#{1,6}[ \t]+)?(?:打开(?:协作(?:卡片)?|写作)设置|"
    r"Open[ \t]+collaboration[ \t]+card[ \t]+settings)[。.!！]?",
    re.IGNORECASE | re.ASCII,
)
MAX_EVENT=1024*1024


def title():
    from editor import english
    return TITLE_EN if english() else TITLE


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def claim(agent,context,*,event="submit",position=None,invocation=None,message_id="",first=None):
    """Serialize retries. Antigravity exposes step positions, other hosts can supply event IDs."""
    sid,folder=map(digest,context)
    now=int(time.time())
    if position is not None and any(type(v) is not int or not 0<=v<2**31 for v in (position,invocation)):
        return None
    with closing(sqlite3.connect(DB,timeout=2)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS turns (
            agent TEXT, sid TEXT, folder TEXT, pos INTEGER, stopped INTEGER, stamp INTEGER,
            turn TEXT UNIQUE, revision TEXT, choice INTEGER, PRIMARY KEY(agent,sid))""")
        db.execute("CREATE TABLE IF NOT EXISTS seen (id TEXT PRIMARY KEY, stamp INTEGER)")
        db.execute("DELETE FROM turns WHERE stamp<?",(now-7*86400,))
        db.execute("DELETE FROM seen WHERE stamp<?",(now-86400,))
        if event=="start":
            db.execute("INSERT OR IGNORE INTO turns VALUES(?,?,?,-1,0,?,NULL,NULL,NULL)",(agent,sid,folder,now))
            return None
        if event=="stop":
            db.execute("UPDATE turns SET stopped=1,turn=NULL WHERE agent=? AND sid=?",(agent,sid))
            return None
        old=db.execute("SELECT pos,stopped FROM turns WHERE agent=? AND sid=?",(agent,sid)).fetchone()
        if position is not None:
            if old and position<=old[0]:return None
            if invocation and (not old or not old[1]):return None
        else:
            position=old[0]+1 if old else 0
        if message_id:
            key=digest(agent+"\0"+sid+"\0"+message_id)
            if not db.execute("INSERT OR IGNORE INTO seen VALUES(?,?)",(key,now)).rowcount:return None
        if first is None:first=old[0]==-1 if old else position<=1
        turn=uuid.uuid4().hex
        db.execute("INSERT OR REPLACE INTO turns VALUES(?,?,?,?,0,?,?,NULL,NULL)",(agent,sid,folder,position,now,turn))
        return turn, "first" if first else "follow"


def bind(turn,revision,choice=None):
    with closing(sqlite3.connect(DB,timeout=2)) as db, db:
        return db.execute("UPDATE turns SET revision=?,choice=? WHERE turn=? AND revision IS NULL",
                          (revision,choice,turn)).rowcount==1


def select(agent,turn,revision,choice):
    if type(choice) is not int or choice<1:raise ValueError("Invalid choice")
    with closing(sqlite3.connect(DB,timeout=2)) as db, db:
        if db.execute("UPDATE turns SET choice=? WHERE agent=? AND turn=? AND revision=? "
                      "AND stamp>=? AND (choice IS NULL OR choice=?)",
                      (choice,agent,turn,revision,int(time.time())-3600,choice)).rowcount!=1:
            raise ValueError("Inactive turn or different card")


def resolve(agent,turn,scope,card=None):
    """Re-evaluate the originating scope even if an MCP process has a different cwd."""
    if not isinstance(turn,str) or not re.fullmatch("[0-9a-f]{32}",turn) or not DB.is_file():
        raise ValueError("Invalid turn")
    with closing(sqlite3.connect(DB,timeout=2)) as db:
        row=db.execute("SELECT sid,folder,revision,choice FROM turns WHERE agent=? AND turn=? AND stamp>=?",
                       (agent,turn,int(time.time())-3600)).fetchone()
    if not row or not row[2]:raise ValueError("Inactive turn")
    sid,folder,rev,choice=row
    if agent=="Codex" and digest(os.environ.get("CODEX_THREAD_ID",""))!=sid:
        raise ValueError("Different Codex thread")
    if card is not None and choice is not None and choice!=card:raise ValueError("Different card")
    def match(rules,value):
        return next((k for k in rules if digest(k)==value),"")
    if not card_scope.allows(scope,match(scope["threads"],sid),match(scope["folders"],folder)):
        raise ValueError("Card disabled")
    return rev


def active(snapshot):
    cards=snapshot["cards"]
    return len(cards)>1 and len({c["label"].casefold() for c in cards})==len(cards)

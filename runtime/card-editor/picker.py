"""Ephemeral local web card picker. External transfers need a separate one-time approval."""
import json
import secrets
import time
from http.server import BaseHTTPRequestHandler

import bridge
from editor import LoopbackServer


class PickerServer(LoopbackServer):
    def remaining(self):
        # Count system sleep even when the monotonic clock pauses. A clock
        # rollback must not extend a pending choice or transfer approval.
        return min(self.deadline - time.monotonic(), self.wall - time.time())


class Picker(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(max(.001, min(2, self.server.remaining())))

    def reply(self,status,body):
        content=body.encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if self.command == "GET" else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length",str(len(content)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; frame-ancestors 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path != "/" or self.headers.get("Host") != self.server.host:
            return self.reply(404,"")
        if self.server.remaining() <= 0:
            return self.reply(410,"")
        self.reply(200,"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>选择协作卡片</title>
<style>:root{color-scheme:light dark}body{max-width:680px;margin:auto;padding:32px 16px;font:16px/1.55 system-ui}
button{display:block;font:inherit;width:100%;padding:14px;text-align:left;border:1px solid #8798ac;border-radius:14px;margin-bottom:12px;min-height:48px;overflow-wrap:anywhere}
button:hover,button:focus-visible{outline:3px solid #478ce8}strong{display:block}</style>
<h1>选择协作卡片</h1><p id="title" style="white-space:pre-wrap;overflow-wrap:anywhere"></p>
<p id="note" role="status">正在读取可用卡片…</p>
<div id="cards"></div><script>
const box=document.getElementById('cards'),note=document.getElementById('note')
const key=location.hash.slice(1)
history.replaceState(null,'','/')
async function call(route,number){
 const r=await fetch(route,{method:'POST',headers:{'X-Selection':key},body:JSON.stringify(number)})
 if(!r.ok)throw Error()
 return r.json()
}
function stop(){box.replaceChildren();note.textContent='选择已失效。请返回原会话。'}
call('/menu',0).then(data=>{
 document.getElementById('title').textContent=data.title
 if(data.approval)document.querySelector('h1').textContent='确认发送给外部服务'
 note.textContent=data.approval?'请核对服务和全部待发送内容。可能产生费用，60 秒未选择自动取消。':'60 秒未选择时沿用当前会话。选择只确定分工，外发前仍需确认。'
 const timer=setTimeout(stop,data.remaining)
 data.cards.forEach((entry,i)=>{
  const btn=document.createElement('button'),name=document.createElement('strong')
  name.textContent=entry.label
  btn.append(name,entry.description)
  btn.onclick=async()=>{clearTimeout(timer);box.replaceChildren()
   try{const reply=await call('/select',i+1);note.textContent='已选择 '+reply.label+'。请返回原会话。'}catch{stop()}}
  box.append(btn)
 })
}).catch(stop)
</script></html>""")

    def do_POST(self):
        s=self.server
        if (self.headers.get("Host")!=s.host or self.headers.get("Origin")!="http://"+s.host or
                self.headers.get("X-Selection")!=s.ticket or s.remaining()<=0 or s.selected):
            return self.reply(403,"")
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=12:raise ValueError
            index=json.loads(self.rfile.read(size))
            if s.remaining() <= 0:
                return self.reply(410,"")
            cards=s.snapshot["cards"]
            if self.path=="/menu":
                data=dict(cards=[dict(label=c["label"],description=bridge.describe(c)) for c in cards],
                          title=s.title,approval=s.approval,remaining=int(max(0,s.remaining())*1000))
                return self.reply(200,json.dumps(data))
            if self.path!="/select" or type(index)!=int or not 1<=index<=len(cards):
                raise ValueError
            if s.refresh()["revision"]!=s.snapshot["revision"] or s.remaining()<=0:
                s.selected=cards[0]
                return self.reply(409,"")
            s.selected=cards[index-1]
            self.reply(200,json.dumps(dict(label=s.selected["label"])))
        except ValueError:
            self.reply(400,"")
        except OSError:
            self.close_connection = True


def choose(snapshot=None, *, opener=None, refresh=bridge.menu, title="", approval=False):
    snapshot=snapshot or refresh()
    if len(snapshot["cards"])==1:return snapshot["cards"][0]
    with PickerServer(("127.0.0.1",0),Picker) as server:
        server.host=f"127.0.0.1:{server.server_port}"
        server.snapshot=snapshot
        server.title=title
        server.approval=approval
        server.refresh=refresh
        server.ticket=secrets.token_urlsafe(32)
        server.deadline=time.monotonic()+60
        server.wall=time.time()+60
        server.selected=None
        url=f"http://{server.host}/#{server.ticket}"
        if opener is None:
            print(url, flush=True)
        elif not opener(url):
            return snapshot["cards"][0]
        while not server.selected and (left := server.remaining()) > 0:
            server.timeout = min(.5, left)
            server.handle_request()
        return server.selected or snapshot["cards"][0]


def confirm(message,opener):
    # No task content in URLs, HTML source, logs or browser history.
    snapshot=dict(revision="confirmation",cards=[
        dict(card=1,label="取消",steps=[]),
        dict(card=2,label="仅同意这一次发送",steps=[])])
    return choose(snapshot,opener=opener,refresh=lambda:snapshot,title=message,approval=True)["card"]==2

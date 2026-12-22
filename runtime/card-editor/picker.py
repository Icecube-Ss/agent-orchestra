"""Ephemeral manual web card picker. No prompts, provider calls or cookies."""
import json
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import bridge


class Picker(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(2)

    def reply(self,status,body):
        content=body.encode()
        self.send_response(status)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(content)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; frame-ancestors 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path != "/":return self.reply(404,"")
        self.reply(200,"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>选择协作卡片</title>
<style>:root{color-scheme:light dark}body{max-width:680px;margin:auto;padding:32px 16px;font:16px/1.55 system-ui}
button{display:block;font:inherit;width:100%;padding:14px;text-align:left;border:1px solid #8798ac;border-radius:14px;margin-bottom:12px;min-height:48px;overflow-wrap:anywhere}
button:hover,button:focus-visible{outline:3px solid #478ce8}strong{display:block}</style>
<h1>选择协作卡片</h1><p id="note" role="status">60 秒内选择分工。这里只返回选择结果，不会发送任务。</p>
<div id="cards"></div><script>
const box=document.getElementById('cards'),note=document.getElementById('note')
const key=location.hash.slice(1)
history.replaceState(null,'','/')
async function call(route,number){
 const r=await fetch(route,{method:'POST',headers:{'X-Selection':key},body:JSON.stringify(number)})
 if(!r.ok)throw Error()
 return r.json()
}
function stop(){box.replaceChildren();note.textContent='选择已失效。请回到终端。'}
call('/menu',0).then(data=>{
 const timer=setTimeout(stop,data.remaining)
 data.cards.forEach((entry,i)=>{
  const btn=document.createElement('button'),name=document.createElement('strong')
  name.textContent=entry.label
  btn.append(name,entry.description)
  btn.onclick=async()=>{clearTimeout(timer);box.replaceChildren()
   try{const reply=await call('/select',i+1);note.textContent='已选择 '+reply.label+'。请回到终端。'}catch{stop()}}
  box.append(btn)
 })
}).catch(stop)
</script></html>""")

    def do_POST(self):
        s=self.server
        if (self.headers.get("Host")!=s.host or self.headers.get("Origin")!="http://"+s.host or
                self.headers.get("X-Selection")!=s.ticket or time.monotonic()>=s.deadline or s.selected):
            return self.reply(403,"")
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=12:raise ValueError
            index=json.loads(self.rfile.read(size))
            cards=s.snapshot["cards"]
            if self.path=="/menu":
                data=dict(cards=[dict(label=c["label"],description=bridge.describe(c)) for c in cards],
                          remaining=int(max(0,s.deadline-time.monotonic())*1000))
                return self.reply(200,json.dumps(data))
            if self.path!="/select" or type(index)!=int or not 1<=index<=len(cards):
                raise ValueError
            if bridge.menu()["revision"]!=s.snapshot["revision"] or time.monotonic()>=s.deadline:
                s.selected=cards[0]
                return self.reply(409,"")
            s.selected=cards[index-1]
            self.reply(200,json.dumps(dict(label=s.selected["label"])))
        except (OSError,ValueError):
            self.reply(400,"")


def choose():
    snapshot=bridge.menu()
    if len(snapshot["cards"])==1:return snapshot["cards"][0]
    with HTTPServer(("127.0.0.1",0),Picker) as server:
        server.host=f"127.0.0.1:{server.server_port}"
        server.timeout=.5
        server.snapshot=snapshot
        server.ticket=secrets.token_urlsafe(32)
        server.deadline=time.monotonic()+60
        server.selected=None
        print(f"http://{server.host}/#{server.ticket}", flush=True)
        while not server.selected and time.monotonic()<server.deadline:
            server.handle_request()
        return server.selected or snapshot["cards"][0]

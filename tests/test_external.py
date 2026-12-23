"""No external network, live credentials, model charges or user data."""
import json, sys, tempfile, unittest, io
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime/card-editor'))
import editor,external

class Services(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db=Path(temp.name)/'options.json'
        for obj,key in [(external,'FILE'),(editor,'CONFIG')]:
            m=patch.object(obj,key,self.db)
            m.start()
            self.addCleanup(m.stop)
        editor.write(self.db,editor.defaults(),[])
        self.form=dict(id='acme',name='Acme',url='http://127.0.0.1:9999/v1',protocol='chat',
                       editing=False,models=['sample'],model='sample')
    def do(self,action,**data):
        return external.manage(editor,dict(action=action,rev=editor.revision(),**data))
    def test_lifecycle(self):
        self.do('save',**self.form)
        with self.assertRaises(ValueError):self.do('save',**self.form)
        s='external:acme'
        rows=editor.defaults()
        for i,(a,b,c) in enumerate([(s,s,[]),(editor.C,s,[]),(editor.C,editor.C,[s])]):
            rows.append(dict(label=str(i),lead=a,execute=b,review=c,enabled=i!=1))
        rows.append(dict(label="remaining",lead=editor.Z,execute=editor.Z,review=[],enabled=True))
        editor.write(self.db,rows,[s,editor.Z])
        self.assertEqual(len(editor.menu(*editor.config(),external.status())),3)
        with patch.object(external,'call',return_value='reply'):
            self.assertEqual(external.invoke(s,'test'),'reply')
        with self.assertRaises(ValueError):self.do('remove',service=s)
        self.assertEqual(len(editor.config()[0]),5)
        self.do('remove',service=s,confirm=s)
        self.assertEqual(editor.config(),([rows[0],rows[-1]],[editor.Z]))
        with self.assertRaises(ValueError):external.invoke(s,'test')
    def test_rollback(self):
        rev=editor.revision()
        with patch.object(external,'store',return_value='new-ref'),patch.object(external,'forget') as forget,patch.object(editor,'write',side_effect=OSError):
            with self.assertRaises(OSError):self.do('save',**dict(self.form,key='dummy-value'))
            forget.assert_called_once_with('new-ref')
        self.assertEqual(rev,editor.revision())
        self.do('save',**self.form)
        with self.assertRaises(ValueError):
            external.manage(editor,dict(action='remove',rev=rev,service='external:acme',confirm='external:acme'))
        self.assertIn('external:acme',editor.services())
        with external.writing():
            with self.assertRaises(OSError):self.do('remove',service='external:acme',confirm='external:acme')
        with patch.object(external.http.client,'HTTPConnection') as mock:
            r=mock.return_value.getresponse.return_value
            r.status=200
            r.read.return_value=b'{}'
            with self.assertRaises(ValueError):external.call(self.form,'')
    def test_group(self):
        sub=editor.providers.CLI
        api=editor.providers.API
        rows=editor.defaults()+[dict(label='test',lead=x,execute=x,review=[],enabled=False) for x in (sub,)]
        editor.write(self.db,rows,[api])
        self.do('remove',service=sub,confirm=sub)
        self.assertNotIn(sub,editor.services())
        self.assertNotIn(api,editor.services())
        self.assertEqual(editor.config(),(editor.defaults(),[]))
        self.do('restore',service=sub)
        self.assertIn(api,editor.services())
        self.assertEqual(editor.config(),(editor.defaults(),[]))
    def test_restore_only_missing_builtin_groups(self):
        self.do('save',**self.form)
        choices=editor.defaults()+[dict(label="keep",lead=editor.C,execute="external:acme",
                                         review=[editor.Z],enabled=False)]
        editor.write(self.db,choices,["external:acme",editor.Z])
        sub=editor.providers.CLI
        for who in (sub,editor.A):
            self.do("remove",service=who,confirm=who)
        before=json.loads(self.db.read_bytes())
        rev=editor.revision()
        with self.assertRaises(ValueError):
            external.manage(editor,dict(action="restore",rev="stale",service=sub,allDefaults=True))
        self.assertEqual(editor.revision(),rev)
        with patch.object(editor,'write',wraps=editor.write) as write,patch.object(external,"vault") as vault:
            result=self.do("restore",service=editor.A,allDefaults=True)
            write.assert_called_once()
            vault.assert_not_called()
        self.assertEqual(result["hidden"],[])
        self.assertEqual(result["rev"],editor.revision())
        self.assertEqual(result["services"],editor.services())
        before["directory"]["hidden"]=[]
        self.assertEqual(json.loads(self.db.read_bytes()),before)
        self.assertTrue({editor.A,sub,editor.providers.API,"external:acme"}<=set(editor.services()))

    def test_bigmodel_is_editable_only_for_existing_profiles(self):
        spec=external.CATALOG["bigmodel"]
        form=dict(self.form,**spec,official=True,key="dummy-for-tests")
        with self.assertRaisesRegex(ValueError,"ZCode"):
            self.do("save",**form)
        old={k:spec[k] for k in ("id","name","url","protocol")}
        old.update(models=["sample"],model="sample",ref="a"*32)
        who="external:bigmodel"
        editor.write(self.db,editor.defaults(),[],directory=dict(items={who:old}))
        self.do("save",**dict(form,editing=True,key=""))
        self.assertEqual(external.read()["items"][who],old)

    def test_subscription_status_uses_local_evidence_only(self):
        providers=editor.providers
        record=self.db.with_name("login-record")
        status={k:dict(ok=k=='ZCode') for k in (providers.CLI,'ZCode','Antigravity')}
        with patch.dict(providers.os.environ,{"ZCODE_CREDENTIALS_FILE":str(record)}), \
             patch.object(providers,"detect",return_value=status), \
             patch.object(providers.direct,"claude",return_value=True), \
             patch.object(providers,"probe") as probe:
            for evidence in (None,"","local-sign-in"):
                if evidence is not None:record.write_text(evidence,encoding='utf8')
                result=providers.detail()
                self.assertEqual(result["ZCode"]["loginConfirmed"],bool(evidence))
                self.assertTrue(result[providers.direct.CODE]["loginConfirmed"])
                self.assertNotIn("local-sign-in",str(result))
            probe.assert_not_called()

    def test_credential(self):
        data=dict(self.form,url='https://example.org/v1',key="test-value")
        with patch.object(external,'store',return_value="test-ref"),patch.object(external,'forget') as forget:
            self.do('save',**data)
            self.assertNotIn('test-value',self.db.read_text(encoding='utf8'))
            with self.assertRaises(ValueError):
                self.do('models',**dict(data,key='',editing=True,url='https://example.net/v1'))
            self.do('remove',service='external:acme',confirm='external:acme')
            forget.assert_called_with('test-ref')
    def test_protocols(self):
        for kind,suffix,reply,models,header in [
            ('chat','/chat/completions',{'choices':[{'message':{'content':'ok'}}]},dict(data=[dict(id='sample')]),'Authorization'),
            ('messages','/messages',{'content':[{'text':'ok'}]},dict(data=[dict(id='sample')]),'x-api-key'),
            ('gemini','/models/sample:generateContent',{'candidates':[{'content':{'parts':[{'text':'ok'}]}}]},dict(models=[dict(name='models/sample')]),'x-goog-api-key')]:
            with patch.object(external.http.client,'HTTPConnection') as mock:
                c=mock.return_value
                r=c.getresponse.return_value
                r.status=200
                r.read.side_effect=[json.dumps(models).encode(),json.dumps(reply).encode()]
                cfg=dict(self.form,protocol=kind)
                self.assertEqual(external.call(cfg,'key'),['sample'])
                self.assertEqual(external.call(cfg,'key','hi'),'ok')
                self.assertEqual(c.request.call_args.args[1],'/v1'+suffix)
                self.assertIn(header,c.request.call_args.args[3])
    def test_registry(self):
        for entry in external.CATALOG.values():
            with self.assertRaises(ValueError):
                self.do('save',**dict(self.form,**entry,official=True,key='dummy')|{'url':'https://example.org/v1'})
        with self.assertRaises(ValueError):self.do('save',**dict(self.form,name='OpenAI'))

    def test_local_cli(self):
        import shutil,subprocess,threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        class Local(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):
                assert self.path=='/v1/models'
                self.send_response(200);self.end_headers()
                self.wfile.write(b'{"data":[{"id":"sample"}]}')
            def do_POST(self):
                assert self.path=='/v1/chat/completions'
                payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                assert payload['messages'][0]['content']=='hello'
                assert payload['model']=='sample'
                self.send_response(200);self.end_headers()
                self.wfile.write(b'{"choices":[{"message":{"content":"received"}}]}')
        with HTTPServer(('127.0.0.1',0),Local) as srv:
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                self.form.update(url=f'http://127.0.0.1:{srv.server_port}/v1')
                self.assertEqual(self.do('models',**self.form),['sample'])
                self.do('save',**self.form)
                editor.write(self.db,editor.defaults(),['external:acme'])
                for path in Path(editor.__file__).parent.glob('*.py'):
                    shutil.copyfile(path,self.db.with_name(path.name))
                args=[sys.executable,'-X','utf8','providers.py','--external','external:acme']
                result=subprocess.run(args,cwd=self.db.parent,input=b'hello',capture_output=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(json.loads(result.stdout)['response'],'received')
                self.do('remove',service='external:acme',confirm='external:acme')
                result=subprocess.run(args,cwd=self.db.parent,input=b'hello',capture_output=True,timeout=10)
                self.assertNotEqual(result.returncode,0)
            finally:srv.shutdown()


if __name__=='__main__':unittest.main()

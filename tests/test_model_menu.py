"""Isolated menu preferences and manual Token Plan discovery. No real credentials or network."""
import http.client
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"runtime/card-editor"))
import direct
import external
import model_settings as settings


class ModelMenu(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.prefs=self.folder/"model-menu.json"
        self.inputs=dict(action="listPlanModels",service=direct.ALI_PLAN,
                         url=direct.URLS[direct.ALI_PLAN].removesuffix("/chat/completions"),
                         key="sk-sp-placeholder-only")
        def replace(obj,name,*args,**kwargs):
            handle=patch.object(obj,name,*args,**kwargs)
            self.addCleanup(handle.stop)
            return handle.start()
        replace(settings,"BASE",self.folder)
        replace(external,"FILE",self.folder/"options.json")
        self.read=replace(direct,"read",return_value=({},""))
        self.connect=replace(http.client,"HTTPSConnection")
        self.conn=self.connect.return_value
        self.response=self.conn.getresponse.return_value
        self.response.status=200
        self.response.read.return_value=b'{"data":[{"id":"example"}]}'

    def test_manual_fetch_filters_response_and_makes_one_get(self):
        ids=["example-1.2","example-1.2",None,42,"sk-hidden","other-"+self.inputs["key"],
             "@custom","bad id","<html>","x"*128,"deepseek-v4-pro","ark-code-latest"]
        self.response.read.return_value=json.dumps({"data":[{"id":x} for x in ids]+[{},None]}).encode()
        self.assertEqual(settings.change(self.inputs),{"models":["example-1.2","deepseek-v4-pro"]})
        self.read.assert_not_called()
        self.connect.assert_called_once_with("token-plan.cn-beijing.maas.aliyuncs.com",timeout=12)
        self.conn.request.assert_called_once_with("GET","/compatible-mode/v1/models",
            headers={"Authorization":"Bearer "+self.inputs["key"],"Accept":"application/json"})
        self.conn.close.assert_called_once()
        self.assertEqual(list(self.folder.iterdir()),[])

    def test_no_channel_switch_or_implicit_key_fallback(self):
        for changes in [dict(service=direct.BAILIAN),dict(service=direct.ARK_PLAN),
                        dict(url=direct.URLS[direct.BAILIAN]),dict(url=self.inputs["url"]+"/other"),
                        dict(url="https://example.test/compatible-mode/v1"),
                        dict(key="wrong-key"),dict(key="sk-sp-test\r\nvalue"),dict(key=42)]:
            with self.subTest(fields=list(changes)),self.assertRaises(ValueError):
                settings.change(dict(self.inputs,**changes))
        self.read.assert_not_called()
        self.read.return_value=({"url":direct.URLS[direct.BAILIAN]},self.inputs["key"])
        with self.assertRaises(ValueError):settings.change(dict(self.inputs,key=""))
        self.connect.assert_not_called()
        self.read.return_value=({"url":direct.URLS[direct.ALI_PLAN]},self.inputs["key"])
        self.assertEqual(settings.change(dict(self.inputs,key=""))["models"],["example"])
        self.read.assert_called_with(direct.ALI_PLAN)
        self.conn.request.assert_called_once()

    def test_error_responses_do_not_leak_or_retry(self):
        for status in (302,401,403,404,429,500):
            self.response.status=status
            with self.assertRaisesRegex(ValueError,f"^Token Plan HTTP {status}$"):
                settings.change(self.inputs)
        self.response.read.assert_not_called()
        self.response.status=200
        for body in [b"not JSON",b"null",b'{"data":[]}',b'{"data":"error"}',b"x"*1048577,
                     json.dumps({"data":[dict(id=str(i)) for i in range(1001)]}).encode()]:
            self.response.read.return_value=body
            with self.assertRaisesRegex(ValueError,"^Invalid model list$"):settings.change(self.inputs)
        self.conn.getresponse.side_effect=TimeoutError("demo private payload")
        with self.assertRaisesRegex(ValueError,"^Model list unavailable$"):settings.change(self.inputs)
        self.assertEqual(self.conn.request.call_count,13)
        self.assertEqual(self.conn.close.call_count,13)

    def test_remove_and_restore_are_channel_local_and_do_not_edit_saved_connections(self):
        for name in ["models.json","options.json"]:
            (self.folder/name).write_bytes(b"unchanged")
        for service in (direct.ALI_PLAN,direct.BAILIAN,direct.DEEP,settings.ARK):
            data=dict(action="removeModel",service=service,model="example")
            settings.change(data)
            self.assertEqual(settings.change(data)["hiddenModels"][service],["example"])
        settings.change(dict(action="restoreModels",service=direct.ALI_PLAN))
        self.assertEqual(settings.hidden_models(),{s:["example"] for s in (direct.BAILIAN,direct.DEEP,settings.ARK)})
        for name in ["models.json","options.json"]:
            self.assertEqual((self.folder/name).read_bytes(),b"unchanged")
        self.read.assert_not_called()
        self.connect.assert_not_called()

    def test_invalid_deletions_and_broken_preferences_do_not_overwrite_files(self):
        data=dict(action="removeModel",service=direct.ALI_PLAN,model="example")
        for model in ("","@custom","sk-sp-secret","ark-secret",None,[],42):
            with self.assertRaises(ValueError):settings.change(dict(data,model=model))
        with self.assertRaises(ValueError):settings.change(dict(data,service="unknown"))
        self.assertFalse(self.prefs.exists())
        self.prefs.write_bytes(b"{")
        with self.assertRaises(ValueError):settings.change(data)
        self.assertEqual(self.prefs.read_bytes(),b"{")
        with patch.object(settings,"load",return_value={}),patch.object(settings,"zinfo",return_value={"models":[]}), \
             patch.object(settings.providers.zchannels,"config",return_value={}), \
             patch.object(settings.providers,"credential",return_value=None), \
             patch.object(settings.subscriptions,"catalogs",return_value={}):
            info=settings.public()
        self.assertEqual(info["hiddenModels"],{})
        self.assertTrue(info["menuError"])
        self.assertEqual(self.prefs.read_bytes(),b"{")


if __name__=="__main__":
    unittest.main()

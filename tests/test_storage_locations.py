"""Authenticated location descriptions contain paths and credential names only."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"runtime/card-editor"))
import external
import signin

SAMPLE_VALUE='fixture-only'


class StorageLocations(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        for mock in [patch.object(signin,"ROOT",self.root),
                     patch.object(signin.p,"SKILLS",self.root/"adapters"),
                     patch.dict(os.environ,{"CODEX_HOME":str(self.root),"OPENAI_API_KEY":""})]:
            mock.start()
            self.addCleanup(mock.stop)

    def location(self,service):
        result=signin.handle({"action":"path","service":service})
        self.assertNotIn(SAMPLE_VALUE,json.dumps(result))
        return result

    def test_ark_reports_profile_and_credential_name_without_loading_the_key(self):
        with patch.object(signin.p,"credential",side_effect=AssertionError):
            self.assertTrue(self.location("Ark DeepSeek")["planned"])
            legacy=self.root/"adapters"/"ark-deepseek"/"model.txt"
            legacy.parent.mkdir(parents=True)
            legacy.write_text(SAMPLE_VALUE)
            self.assertEqual(self.location("Ark DeepSeek")["config"],str(legacy))
            model=self.root/"models.json"
            model.write_text(SAMPLE_VALUE)
            info=self.location("Ark DeepSeek")
            self.assertEqual(info,dict(config=str(model),planned=False,kind="vault",
                                       target="AgentOrchestra/Ark-DeepSeek/API",store=sys.platform))

    def test_client_owned_files_and_unsaved_authorization(self):
        info=self.location("Codex CLI")
        self.assertIsNone(info["native"])
        self.assertFalse(info["recorded"])
        native=self.root/"auth.json"
        native.write_text(SAMPLE_VALUE)
        auth=signin.record("Codex CLI")
        auth.parent.mkdir()
        auth.write_text(SAMPLE_VALUE)
        info=self.location("Codex CLI")
        self.assertEqual((info["native"],info["path"],info["recorded"]),(str(native),str(auth),True))
        with patch.dict(os.environ,{"ZCODE_PERSONAL_PROVIDER_CONFIG_FILE":str(native)}):
            self.assertEqual(self.location("ZCode API Key")["target"],str(native))

    def test_env_and_vault_sources_do_not_include_key_values(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":SAMPLE_VALUE}):
            with patch.object(signin.p,"credential",return_value=None):
                self.assertEqual(self.location("OpenAI API"),dict(kind="env",target="OPENAI_API_KEY"))
            with patch.object(signin.p,"credential",return_value={"key":SAMPLE_VALUE}):
                self.assertEqual(self.location("OpenAI API")["target"],signin.p.TARGET)
        for service in ["AliBailian Token Plan","Alibaba Cloud Model Studio","DeepSeek API","Claude API"]:
            self.assertEqual(self.location(service)["target"],signin.p.direct.PREFIX+service)

    def test_external_profile_without_a_key_has_no_fictitious_credential(self):
        directory={"items":{"external:local":{"ref":""},"external:demo":{"ref":"demo-id"}}}
        path=self.root/"options.json"
        path.write_text(SAMPLE_VALUE)
        with patch.object(external,"FILE",path),patch.object(external,"read",return_value=directory):
            self.assertEqual(self.location("external:local"),dict(kind="config",config=str(path),planned=False))
            self.assertEqual(self.location("external:demo")["target"],external.PREFIX+"demo-id")
        with self.assertRaises(ValueError):
            self.location("unregistered")

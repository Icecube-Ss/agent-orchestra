"""Names follow the selected model without changing role, channel or model IDs."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"runtime/card-editor"))
import editor
import model_settings as settings

ARK,ALI="Ark DeepSeek","Alibaba Cloud Model Studio"
PLAN,HOST="AliBailian Token Plan","当前会话区模型"


class CardLabels(unittest.TestCase):
    def setUp(self):
        self.cfg=dict(vendor="Manual",bailianVendor="Qwen",model="deepseek-v4-1-flash-261214",
                      arkBackup="doubao-seed-2.1-lite")
        self.state={ARK:dict(ok=True),PLAN:dict(ok=True,model="qwen4-max",backup="deepseek-v4.1-flash"),
                    ALI:dict(ok=True,model="glm-5.4",backup="kimi-k2.5")}
        patcher=patch.object(settings,"load",return_value=self.cfg)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_model_family(self):
        for model,name in [("DeepSeek V4.1 flash","DeepSeek"),("deepseek-v4-1-flash-261214","DeepSeek"),
                           ("qwen4-max","Qwen4"),("Qwen3.8-Flash","Qwen3.8"),("glm-5.4","GLM"),
                           ("ep-0123456789","Manual"),("ark-code-latest","Manual"),("","Manual")]:
            with self.subTest(model=model):
                self.assertEqual(settings.model_head(model,"Manual"),name)

    def test_labels_use_compiled_channels_and_policies_without_mutating_cards(self):
        row=dict(lead=HOST,execute=ALI,review=[ARK],enabled=True,label=HOST+"主导，"+ALI+"执行，"+ARK+"复核",
                 policies={"execute|"+PLAN:"alt","review|"+ARK:"alt"})
        initial=deepcopy(row)
        for via,expected in [(PLAN,"AliBailian DeepSeek"),(ALI,"AliBailian GLM")]:
            with patch.object(editor.external,"read",return_value={}):
                cards=editor.menu([row],[via,ARK],self.state)
            displayed=next(settings.render(cards,agent="Codex",state=self.state))
            self.assertEqual(displayed,dict(cards[0],label="Codex主导，"+expected+"执行，Ark Doubao复核"))
            self.assertEqual(initial,row)
        self.cfg["model"]="ep-0123456789"
        row.update(policies={})
        self.assertIn("Ark Manual",next(settings.render([row],state=self.state))["label"])
        row["label"]="Custom label"
        self.assertEqual(next(settings.render([row],state=self.state))["label"],"Custom label")

    def test_different_strategies_on_the_same_service(self):
        row=dict(lead=PLAN,execute=PLAN,review=[],label=ALI+"主导并执行",policies={"execute|"+PLAN:"alt"})
        self.assertEqual(next(settings.render([row],state=self.state))["label"],
                         "AliBailian Qwen4 / AliBailian DeepSeek主导并执行")
        row["policies"]={}
        self.assertEqual(next(settings.render([row],state=self.state))["label"],"AliBailian Qwen4主导并执行")

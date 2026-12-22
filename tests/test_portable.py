"""Only synthetic inputs. No browser, network, host access or provider accounts needed."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import portable as lab
from orchestra_core import HOST, CHANNELS, SERVICES, SMART, FIXED, Surface, compile_cards, steps
from tools.package_lab import build


def compile_one(row, enabled, ready=None):
    return next(compile_cards([row], enabled, set(enabled if ready is None else ready)))


class Core(unittest.TestCase):
    def test_catalog_matches_editor(self):
        import editor
        self.assertEqual(SERVICES, set(editor.SERVICES))
        self.assertEqual(SMART, {editor.A, editor.providers.CLI, editor.providers.direct.CODE})
        self.assertEqual(FIXED, {editor.D, *editor.providers.direct.BACKUP_SERVICES})
        self.assertEqual(set(CHANNELS) | set(CHANNELS.values()),
                         SERVICES - {HOST, "Antigravity", "DeepSeek API"})

    def test_route_is_exclusive_and_policy_is_bound_to_actual_channel(self):
        row = lab.example()["rows"][1]
        row.update(review=["Claude Code"], policies={"review|Claude Code": "alt"})
        for service in ["Claude Code", "Claude API"]:
            snap, reason = compile_one(row, [service])
            self.assertEqual(reason, "ready")
            self.assertEqual(snap["review"], [service])
            self.assertEqual("policies" in snap, service == "Claude Code")
        self.assertEqual(row["review"], ["Claude Code"])
        with self.assertRaises(ValueError):
            compile_one(row, ["Claude Code", "Claude API"])

    def test_unavailable_not_replaced(self):
        row = lab.example()["rows"][1]
        self.assertEqual(compile_one(row, ["ZCode"], ["ZCode API Key"]), (None,"unavailable"))
        self.assertEqual(compile_one(row, []), (None,"unbound"))
        row["enabled"] = False
        self.assertEqual(compile_one(row, ["ZCode"]), (None,"disabled"))

    def test_alias_conflict_and_duplicate_reviews(self):
        row = lab.example()["rows"][1]
        row["review"] = ["ZCode", "ZCode API Key"]
        self.assertEqual(compile_one(row, ["ZCode"])[1], "conflict")
        row.update(execute="ZCode", review=["ZCode API Key"])
        self.assertEqual(compile_one(row, ["ZCode"])[1], "conflict")

    def test_same_actor_different_policy(self):
        row = lab.example()["rows"][1]
        row.update(lead="Antigravity", execute="Antigravity", review=[HOST],
                   policies={"lead|Antigravity":"alt","execute|Antigravity":"main"})
        self.assertEqual([s["role"] for s in steps(row)], ["lead","execute","review"])
        row["policies"]["lead|Antigravity"] = "main"
        self.assertEqual([s["role"] for s in steps(row)], ["both","review"])

    def test_trigger(self):
        def show(surface=Surface(True, True, True), trigger="first", **kwargs):
            params=dict(human=True, in_scope=True, trigger=trigger, count=2, switches={})
            return lab.presentation(surface, **dict(params, **kwargs))[0]
        self.assertEqual(show(), "native")
        self.assertEqual(show(Surface(False, True, True)), "web")
        self.assertEqual(show(Surface(terminal=True)), "terminal")
        for case in (dict(human=False), dict(human=None), dict(in_scope=False), dict(count=1),
                     dict(trigger="queue"), dict(trigger="steer"), dict(trigger="unknown"), dict(surface=Surface())):
            self.assertEqual(show(**case), "skip")
        self.assertEqual(show(trigger="queue", switches={"queue":True}), "native")


class Portable(unittest.TestCase):
    def test_export_is_unbound(self):
        data = lab.example()
        data.update(directory={"items":{"external:private":{"key":"do-not-copy","url":"private"}}},
                    scope={"folders":{"private":True},"threads":{"private":False},"default":False})
        data["enabled"].append("external:private")
        data["rows"][1].update(review=["external:private"],label="private")
        plan = lab.normalize(data)
        self.assertEqual(lab.normalize(plan),plan)
        self.assertNotIn("enabled",plan)
        self.assertEqual(plan["omitted"],dict(folders=1,threads=1))
        self.assertEqual(lab.report(plan)["modes"]["desktop"]["first"][1],("skip","scope"))
        for marker in ["private","do-not-copy"]:
            self.assertNotIn(marker,json.dumps(plan))
            self.assertNotIn(marker,json.dumps(lab.report(plan)))

    def test_invalid_config(self):
        for bad in (dict(schema="unknown"),dict(enabled=[HOST]),dict(rows=[]),
                    dict(enabled=["external:<html>"]),dict(scope={"default":1})):
            with self.assertRaises(ValueError):
                lab.normalize(dict(lab.example(),**bad))

    def test_channels_suspended(self):
        data=lab.example()
        data["enabled"].append("ZCode API Key")
        view=lab.report(lab.normalize(data))
        self.assertEqual(view["cards"][1]["status"],"channels")
        self.assertEqual(view["cards"][0]["status"],"ready")
        self.assertNotIn("ZCode",view["services"])

    def test_switch_warning_and_omitted_rules(self):
        data = lab.example()
        data["enabled"].append("Claude API")
        data["rows"][1].update(review=["Claude Code"], policies={"review|Claude Code":"alt"})
        item = lab.report(lab.normalize(data))["cards"][1]
        self.assertEqual(item["otherChannelPolicy"], ["Claude API"])
        self.assertEqual(item["steps"][-1]["policy"], "inherit")
        self.assertEqual(lab.report(lab.normalize(data))["modes"]["web"]["queue"][1], ("skip","timing"))
        with self.assertRaises(ValueError):
            lab.normalize({"rows":[{}]})

    def test_terminal(self):
        data=lab.report(lab.normalize(lab.example()))
        with patch("sys.stderr",io.StringIO()):
            for answer in ("2","0","", "invalid"):
                with patch("sys.stdin",io.StringIO(answer)) as src:
                    src.isatty = lambda: True
                    result=lab.choose(data)
                    self.assertTrue(result["dryRun"])
                    self.assertEqual("selection" in result,answer=="2")

    def test_package_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            app=Path(tmp)/"lab.pyz"
            build(app)
            with zipfile.ZipFile(app) as archive:
                self.assertEqual(set(archive.namelist()),{"__main__.py","orchestra_core.py",lab.PAGE,"LICENSE"})
            def run(*args):
                return subprocess.run([sys.executable,"-I","-X","utf8",str(app),*args],
                                      cwd=tmp,capture_output=True,timeout=10)
            self.assertEqual(run("--demo","--export","plan.json").returncode,0)
            before=(Path(tmp)/"plan.json").read_bytes()
            self.assertEqual(run("--config","plan.json","--export","plan.json").returncode,2)
            self.assertEqual((Path(tmp)/"plan.json").read_bytes(),before)
            result=run("--config","plan.json","--html","preview.html")
            self.assertEqual(result.returncode,0,result.stderr)
            page=(Path(tmp)/"preview.html").read_text(encoding="utf8")
            self.assertIn('"dryRun":true',page)
            self.assertIn('"demo":false',page)
            self.assertNotIn('https://',page)


if __name__ == "__main__":
    unittest.main()

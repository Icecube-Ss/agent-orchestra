"""Offline task routing. No accounts, remote models or paid calls are used."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"runtime/card-editor"))
import bridge
import direct
import editor
import fit_runner
import model_settings
import provider_step
import providers
import subscriptions
import task_fit as fit
from orchestra_core import HOST, steps

PLAN, ALI, AG, ARK = direct.ALI_PLAN, direct.BAILIAN, fit.AG, fit.ARK


def example():
    return dict(lead=HOST, execute=ALI, review=[ARK], enabled=True,
                label=HOST+"主导，"+ALI+"执行，"+ARK+"复核",
                policies={"execute|"+PLAN:"alt", "review|"+ARK:"main"})


def profile():
    return dict(ok=True, model="qwen4-max", effort="high", backup="glm-5.4",
                backupEffort="low", reserve="deepseek-v4.1-flash-1214", taskFit=True)


class Scoring(unittest.TestCase):
    def setUp(self):
        self.pair = dict(candidates=fit.candidates(PLAN, profile()))

    def test_numeric_snapshot_and_all_profiles(self):
        data = fit.catalog()
        self.assertEqual(len(data["axes"]), 6)
        self.assertEqual(data["release"], "2026-12-16")
        self.assertEqual(set(fit.WEIGHTS), {"doc", "code", "build", "research", "data", "reason", "long"})
        for kind, weights in fit.WEIGHTS.items():
            self.assertEqual(len(weights), 6)
            self.assertEqual(sum(weights), 100)
            self.assertGreaterEqual(min(weights), 0)
            for model in data["scores"]:
                self.assertTrue(0 <= fit.score(model, kind) <= 100)

    def test_missing_or_incompatible_scores_require_manual_selection(self):
        for data in (b'broken', b'{"axes": [], "scores": {}}'):
            fit.catalog.cache_clear()
            try:
                with patch.object(Path, "read_bytes", return_value=data):
                    pair = dict(candidates=fit.candidates(PLAN, profile()))
                    self.assertFalse(fit.catalog()["scores"])
                    self.assertTrue(fit.resolve(pair, "doc")["needs_selection"])
                    self.assertEqual(fit.resolve(pair, None, "alt")["policy"], "alt")
            finally:
                fit.catalog.cache_clear()

    def test_task_switch_and_effort(self):
        self.assertEqual(len(self.pair["candidates"]), 2)
        doc = fit.resolve(self.pair, "doc")
        fix = fit.resolve(self.pair, "code")
        self.assertEqual((doc["requested_model"], doc["policy"], doc["effort"]), ("qwen4-max", "main", "high"))
        self.assertEqual((fix["requested_model"], fix["policy"], fix["effort"]), ("glm-5.4", "alt", "low"))
        self.assertEqual(fix["scores"], [58.3, 64.7])
        self.assertEqual(fit.resolve(self.pair, "doc"), doc)

    def test_missing_scores_and_unknown_class_require_a_choice(self):
        pair = self.pair
        self.assertTrue(fit.resolve(pair)["needs_selection"])
        pair["candidates"] = fit.candidates(PLAN, dict(profile(), backup="deepseek-v4-pro"))
        self.assertIsNone(pair["candidates"][1]["benchmark"])
        result = fit.resolve(pair, "doc")
        self.assertTrue(result["needs_selection"])
        self.assertFalse(result["sent"])
        self.assertEqual(fit.resolve(pair, "doc", "alt")["requested_model"], "deepseek-v4-pro")
        for kind, choice in (("no-such-task", None), ("code", "smart"), ("doc", "reserve")):
            with self.assertRaises(ValueError):
                fit.resolve(pair, kind, choice)

    def test_ties_and_single_primary(self):
        pair = self.pair
        pair["candidates"][1]["benchmark"] = "qwen4-max"
        result = fit.resolve(pair, "code")
        self.assertEqual((result["reason"], result["policy"]), ("tie", "main"))
        pair["candidates"] = fit.candidates(ARK, dict(model="ep-custom"))
        self.assertEqual(fit.resolve(pair, "reason")["reason"], "only_primary")
        with self.assertRaises(ValueError):
            fit.resolve(pair, "reason", "alt")

    def test_version_aliases_do_not_cross_model_or_service(self):
        self.assertEqual(fit.benchmark_id(ARK, "deepseek-v4-1-flash-261214"), "deepseek-v4.1-flash-1214")
        self.assertIsNone(fit.benchmark_id(PLAN, "deepseek-v4-1-flash-261214"))
        self.assertIsNone(fit.benchmark_id(ARK, "deepseek-v4.1-flash"))
        self.assertIsNone(fit.benchmark_id(AG, "claude-opus-5-5-preview-high"))
        self.assertIsNone(fit.benchmark_id(ARK, "ep-123"))
        pair = fit.candidates(AG, subscriptions.DEFAULT)
        self.assertEqual([p["benchmark"] for p in pair], ["claude-opus-5.5", "gemini-4-carbon"])
        self.assertEqual(fit.resolve(dict(candidates=pair), "code")["requested_model"], "gemini-4-carbon-medium")

    def test_validation(self):
        self.assertEqual(fit.preferences("ZCode", {}), {})
        self.assertEqual(fit.preferences(PLAN, profile())["reserve"], "deepseek-v4.1-flash-1214")
        self.assertEqual(fit.preferences(AG, {"taskFit":False}), {"taskFit":False})
        for invalid in (dict(taskFit=1), dict(reserve="glm-5.4"), dict(reserve="Qwen4-Max"),
                        dict(backup=""), dict(reserve="bad id"), dict(reserveEffort="other"),
                        dict(reserve="", reserveEffort="high")):
            with self.assertRaises(ValueError):
                fit.preferences(PLAN, dict(profile(), **invalid))
        for service in ("ZCode", "Codex CLI", "OpenAI API", AG, "Ark Plan"):
            with self.assertRaises(ValueError):
                fit.preferences(service, profile())


class Execution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        options = root/"options.json"
        options.write_text("{}", encoding="utf8")
        self.cfg = dict(vendor="DeepSeek", model="deepseek-v4-1-flash-261214", taskFit=True)
        self.state = {PLAN:profile(), ARK:dict(ok=True)}
        self.rows = editor.defaults()+[example()]
        self.enabled = [PLAN, ARK]
        for p in (patch.object(editor, "CONFIG", options), patch.object(model_settings, "BASE", root),
                  patch.object(model_settings, "load", return_value=self.cfg),
                  patch.object(editor.external, "read", return_value={}),
                  patch.object(editor, "config", return_value=(self.rows, self.enabled)),
                  patch.object(providers, "detect", return_value=self.state),
                  patch.dict(os.environ, {"ORCHESTRA_ROLE":""})):
            p.start()
            self.addCleanup(p.stop)

    def card(self):
        menu = editor.menu(self.rows, self.enabled, self.state)
        return list(model_settings.render(menu, "Codex", state=self.state))[1]

    def test_transient_override_keeps_saved_policies_and_reviewer(self):
        old = deepcopy(self.rows)
        card = self.card()
        self.assertEqual(card["label"], "Codex主导，AliBailian执行，Ark DeepSeek复核")
        self.assertEqual([x["policy"] for x in steps(card)], ["inherit", "task_fit", "main"])
        self.assertEqual(self.rows, old)
        self.state[PLAN]["taskFit"] = False
        self.assertNotIn("task_fit", self.card())
        self.assertIn("AliBailian GLM", self.card()["label"])
        self.assertEqual(self.card()["policies"], old[1]["policies"])
        old[1]["policies"]["execute|"+PLAN] = "task_fit"
        with self.assertRaises(ValueError):
            editor.validate(old)

    def test_no_implicit_extra_step_for_single_service(self):
        row = dict(example(), lead=PLAN, execute=PLAN, review=[], policies={})
        self.assertIs(fit.decorate(row, self.cfg, self.state, "r"), row)
        self.assertEqual(steps(row), [dict(role="both", service=PLAN, policy="inherit")])
        for key in ("execute", "lead"):
            self.assertNotIn("task_fit", fit.decorate(dict(row, **{key:HOST}), {}, {}, "r"))

    def test_ark_and_subscription_opt_in_independently(self):
        self.rows[1] = dict(example(), execute=ARK, review=[], label=ARK)
        card = self.card()
        self.assertEqual(card["label"], "Ark")
        self.assertEqual(fit.resolve(card["task_fit"], "doc")["reason"], "only_primary")
        row = dict(example(), execute=AG, review=[])
        routes = {AG: dict(subscriptions.DEFAULT, taskFit=True)}
        ag = fit.decorate(row, dict(routes=routes), {}, "r")
        self.assertEqual(fit.resolve(ag["task_fit"], "code")["policy"], "alt")
        self.assertNotIn("task_fit", fit.decorate(row, {}, {}, "r"))

    def test_preview_never_sends_and_only_executor_may_resolve(self):
        ref = self.card()["task_fit"]["ref"]
        with patch.object(provider_step, "invoke") as invoke:
            self.assertFalse(fit_runner.run(ref, "doc", None, False)["sent"])
            with patch.object(fit_runner, "read_task", return_value="text"):
                self.assertTrue(fit_runner.run(ref, None, None, True)["needs_selection"])
            invoke.assert_not_called()
        for slot in ("lead", "review", "both"):
            with self.assertRaises(ValueError):
                fit.resolve_part(dict(fit_runner.selected(ref), role=slot), "doc")

    def test_changed_cards_and_models_invalidate_reference(self):
        ref = self.card()["task_fit"]["ref"]
        for field in ("effort", "backupEffort", "backup", "model", "url"):
            with patch.dict(self.state[PLAN], {field:"changed"}), self.assertRaises(ValueError):
                fit_runner.selected(ref)
        with patch.dict(os.environ, {"ORCHESTRA_ROLE":"execute"}), self.assertRaises(ValueError):
            fit_runner.selected(ref)
        editor.CONFIG.write_text('{"changed":true}', encoding="utf8")
        with self.assertRaises(ValueError):
            fit_runner.selected(ref)

    def test_one_concrete_invocation_and_no_automatic_retry(self):
        ref = self.card()["task_fit"]["ref"]
        ok = Mock(returncode=0, stdout=json.dumps(dict(response="done")).encode())
        with patch.object(fit_runner, "read_task", return_value="示例"), \
                patch.object(provider_step.subprocess, "run", return_value=ok) as stub:
            result = fit_runner.run(ref, "code", None, True)
            self.assertTrue(result["sent"])
            self.assertFalse(result["fallback"])
            self.assertEqual(stub.call_args.args[0][-3:], ["--bailian-plan", "--card-policy", "alt"])
            self.assertEqual(stub.call_args.kwargs["input"], "示例".encode())
            env = stub.call_args.kwargs["env"]
            self.assertEqual(env["AO_EXECUTION_PIN"], fit.pin(PLAN, "alt", "glm-5.4", "low"))
            self.assertEqual(stub.call_count, 1)
            stub.return_value = Mock(returncode=1)
            with self.assertRaises(ValueError):
                fit_runner.run(ref, "code", None, True)
            self.assertEqual(stub.call_count, 2)

    def test_final_model_guard_at_the_provider(self):
        pin = fit.pin(PLAN, "alt", "glm-5.4", "low")
        with patch.dict(os.environ, {"AO_EXECUTION_PIN":pin}), \
                patch.object(direct, "read", return_value=(profile(),"fixture")), \
                patch.object(direct, "request") as send:
            direct.ask("--bailian-plan", "example", "alt")
            self.assertEqual(send.call_args.args[1]["model"], "glm-5.4")
            with self.assertRaises(ValueError):
                direct.ask("--bailian-plan", "example", "main")
            for changes in (dict(backupEffort="high"), dict(taskFit=False)):
                with patch.object(direct, "read", return_value=(dict(profile(), **changes),"fixture")):
                    with self.assertRaises(ValueError):
                        direct.ask("--bailian-plan", "example", "alt")
            self.assertEqual(send.call_count, 1)

    def test_host_requires_actual_approval_and_refreshes_after_it(self):
        with patch.object(bridge, "ROOT", model_settings.BASE), \
                patch.object(bridge.card_scope, "allows", return_value=True):
            snapshot = bridge.menu(agent="WorkBuddy")
        args = dict(revision=snapshot["revision"], card=2, step=2, text="offline test")
        with patch.object(bridge, "menu", return_value=snapshot) as menu, patch.object(bridge, "invoke") as send:
            approve = Mock(return_value=False)
            self.assertTrue(bridge.send_step(args, approve)["needs_selection"])
            approve.assert_not_called()
            self.assertTrue(bridge.send_step(dict(args, taskKind="code"), approve)["cancelled"])
            self.assertIn("glm-5.4", approve.call_args.args[0])
            with self.assertRaises(ValueError):
                bridge.send_step(dict(args, step=3, taskKind="code"), approve)
            send.assert_not_called()
            approve.return_value = True
            bridge.send_step(dict(args, taskKind="code"), approve)
            self.assertEqual(send.call_args.args[0]["policy"], "alt")
            menu.side_effect = [snapshot, dict(snapshot, revision="changed")]
            with self.assertRaises(ValueError):
                bridge.send_step(dict(args, selection="main"), approve)
            self.assertEqual(send.call_count, 1)


if __name__ == "__main__":
    unittest.main()

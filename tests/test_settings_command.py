"""A direct settings command never asks for a collaboration mode."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "runtime"
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "card-editor")]
import collaboration_card_gate as gate
import host_turns


def user(text, *extra):
    parts = [dict(type="input_text", text=text), *extra]
    return json.dumps(dict(type="response_item", payload=dict(role="user", content=parts)))


def start(trigger="composer"):
    return json.dumps(dict(type="event_msg", payload=dict(
        type="task_started", turn_attribution=dict(turn_trigger=trigger))))


class SettingsCommand(unittest.TestCase):
    enabled = dict(first=True, follow=True, queue=True, steer=True)

    def test_shortcuts_skip_even_when_all_triggers_are_enabled(self):
        for command in ("打开协作设置", "打开协作卡片设置", "打开写作设置",
                        "  打开写作设置。 \n", "## 打开协作设置", "打开协作设置！",
                        "Open collaboration card settings", "OPEN COLLABORATION CARD SETTINGS",
                        "  ## open   collaboration card settings.  ", "Open Collaboration Card Settings!"):
            with self.subTest(command=command):
                self.assertIsNotNone(host_turns.SETTINGS.fullmatch(command.strip()))
                for trigger in ("composer", "queue"):
                    self.assertEqual(gate.decision([user(command), start(trigger)], self.enabled), "SKIP")
                self.assertEqual(gate.decision([user(command), user("task"), start()],
                                               self.enabled, steer=True), "SKIP")

    def test_discussion_and_mixed_requests_still_use_normal_rules(self):
        for text in ("请解释「打开写作设置」", "打开协作设置并修改选项", "打开写作设置？",
                     "打开协作设置\n请检查模型", "打开写作设置这个关键词", "一般任务",
                     "Open collaboration card settings and change the model",
                     "How do I open collaboration card settings?", "Open collaboration\ncard settings",
                     "Open collaboration card settings?", "Open collaboration settings"):
            with self.subTest(text=text):
                self.assertIsNone(host_turns.SETTINGS.fullmatch(text.strip()))
                self.assertEqual(gate.decision([user(text), start()], self.enabled), "SHOW")
        for other in (dict(type="input_text", text="再执行一项任务"), dict(type="input_image")):
            self.assertEqual(gate.decision([user("打开协作设置", other), start()], self.enabled), "SHOW")

    def test_earlier_shortcut_does_not_suppress_later_work(self):
        records = [user("new task"), user("打开协作设置"), start()]
        self.assertEqual(gate.decision(records, self.enabled, steer=True), "SHOW")
        self.assertEqual(gate.decision(records, steer=True), "SKIP")
        self.assertEqual(gate.decision([user("new task"), start(), user("打开写作设置")]), "SHOW")


if __name__ == "__main__":
    unittest.main()

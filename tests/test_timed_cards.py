"""Test the shared choice with synthetic menus and a private temporary directory."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime/card-editor"))
import timed_cards as cards


class TimedCardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        patcher = patch.multiple(cards, ROOT=self.root, PENDING=self.root / ".timed-cards")
        patcher.start()
        self.addCleanup(patcher.stop)
        cards.PENDING.mkdir()
        self.menu = [dict(label="Codex", ui_language="en"),
                     dict(label="Second", review=["Test"], policies={"review|Test": "alt"})]
        self.ref = "b" * 32
        self.create(self.ref)

    def create(self, ref):
        cards.create(ref, "turn-one", self.menu, cards.revision())
        (cards.folder(ref) / "ready").touch()

    def test_one_deadline_no_restart_and_no_authorization_on_timeout(self):
        self.assertEqual(cards.SECONDS, 60)
        initial = cards.menus()[0]
        self.assertEqual(initial["title"], cards.TITLE_EN)
        self.assertEqual(initial["cards"], [{"label":"Codex"}, {"label":"Second"}])
        self.assertNotIn("policies", json.dumps(initial))
        self.assertTrue(59000 < initial["remaining"] <= 60000)
        until = initial["expiresAt"]
        now = time.monotonic()
        with patch.object(cards.time, "monotonic", return_value=now+45):
            late = cards.read(self.ref)
            self.assertEqual(late["expiresAt"], until)
            self.assertTrue(14000 < late["remaining"] <= 15000)
        with patch.object(cards.time, "monotonic", return_value=now+60):
            self.assertEqual(cards.menus(), [])
            with self.assertRaises(ValueError):
                cards.read(self.ref, 2)
            self.assertEqual(cards.wait(self.ref, "turn-one"), "TIMEOUT")

    def test_suspension_or_clock_rollback_cannot_extend_deadline(self):
        start, wall = time.monotonic(), time.time()
        for mono, utc in [(start+61, wall-90), (start, wall+61)]:
            with patch.object(cards.time, "monotonic", return_value=mono), patch.object(cards.time, "time", return_value=utc):
                self.assertEqual(cards.menus(), [])
                with self.assertRaises(ValueError):
                    cards.read(self.ref, 2)
        with patch.object(cards.time, "monotonic", return_value=start), patch.object(cards.time, "time", return_value=wall):
            self.assertEqual(cards.remaining(start, wall + 1), 0)
            self.assertEqual(cards.remaining(start + 1, wall), 0)

    def test_confirmed_before_deadline_delivered_after_it_once_to_same_turn(self):
        with self.assertRaises(ValueError):
            cards.wait(self.ref, "different-turn")
        self.assertEqual(cards.read(self.ref, 2), {"label":"Second"})
        self.assertEqual(cards.menus(), [])
        with patch.object(cards.time, "time", return_value=time.time()+61):
            status, raw = cards.wait(self.ref, "turn-one").splitlines()
            self.assertEqual(status, "SELECTED")
            self.assertEqual(json.loads(raw), self.menu[1])
        with self.assertRaises(ValueError):
            cards.wait(self.ref, "turn-one")

    def test_changed_options_or_models_cannot_authorize_a_different_route(self):
        for i, name in enumerate(("options.json", "models.json")):
            ref = str(i) * 32
            self.create(ref)
            (self.root / name).write_text("{}", encoding="utf8")
            with self.assertRaises(ValueError):
                cards.read(ref, 2)
            self.assertEqual(cards.take(ref, "turn-one"), "CHANGED")

    def test_concurrent_views_cannot_both_choose_or_cross_requests(self):
        other = "c" * 32
        self.create(other)
        barrier = threading.Barrier(2)
        def select(index):
            barrier.wait(timeout=5)
            try:
                cards.read(self.ref, index)
                return index
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            winners = list(filter(None, pool.map(select, (1, 2))))
        self.assertEqual(len(winners), 1)
        self.assertEqual(json.loads(cards.take(self.ref, "turn-one").splitlines()[1]), self.menu[winners[0]-1])
        self.assertEqual([m["id"] for m in cards.menus()], [other])

    def test_invalid_input_is_not_a_choice(self):
        for ref in ["../" + self.ref, self.ref+"x", ".", "", None, 123]:
            with self.assertRaises(ValueError):
                cards.read(ref, 1)
        for choice in (0, -1, 3, True, 1.0, "2", {}, []):
            with self.assertRaises(ValueError):
                cards.read(self.ref, choice)
        self.assertIsNone(cards.take(self.ref, "turn-one"))

    def test_only_one_issuer_per_request_including_steers(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda _: cards.claim("turn-one", 0), range(3)))
        self.assertEqual(results.count(True), 1)
        self.assertFalse(cards.claim("turn-one", 0))
        self.assertTrue(cards.claim("turn-one", 2))
        self.assertFalse(cards.claim("turn-one", 2))
        self.assertTrue(cards.claim("turn-one", 3))
        self.assertTrue(cards.claim("turn-two", 0))

    def test_slow_start_does_not_consume_choice_time(self):
        now = 0
        def tick(seconds):
            nonlocal now
            now += seconds

        def start():
            if now >= 6:
                ref = "d" * 32
                cards.create(ref, "cold-start", self.menu, cards.revision())
                (cards.folder(ref) / "ready").write_text("12345", encoding="ascii")

        with patch.object(cards.time, "monotonic", side_effect=lambda: now), \
             patch.object(cards.time, "sleep", side_effect=tick), \
             patch.object(cards.secrets, "token_hex", return_value="d" * 32), \
             patch.object(cards.subprocess, "Popen") as worker:
            worker.return_value.stdin = io.BytesIO()
            worker.return_value.poll.side_effect = start
            receipt = cards.issue(self.menu, "cold-start", cards.revision())
            self.assertGreaterEqual(now, 6)
            self.assertGreater(cards.read(receipt["id"])["remaining"], 59000)
            tick(60)
            self.assertEqual(cards.take(receipt["id"], "cold-start"), "TIMEOUT")

    def test_local_listeners_do_not_wait_for_reverse_dns(self):
        import editor
        import picker
        with patch("socket.getfqdn", side_effect=AssertionError("Unexpected DNS lookup")):
            for server, handler in [(editor.EditorServer, editor.Handler), (picker.PickerServer, picker.Picker)]:
                with server(("127.0.0.1", 0), handler) as srv:
                    self.assertEqual(srv.server_name, "127.0.0.1")
                    self.assertGreater(srv.server_port, 0)

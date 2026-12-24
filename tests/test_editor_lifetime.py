"""Authenticated page lifetime and first-run prompts. No external calls or visible windows."""
import http.client
import json
from pathlib import Path
import select
import sys
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"runtime/card-editor")]
import editor
import install
import picker
import usage


class LocalServers(unittest.TestCase):
    def test_local_listeners_do_not_wait_for_reverse_dns(self):
        with patch("socket.getfqdn", side_effect=AssertionError("Unexpected DNS lookup")):
            for server, handler in [(editor.EditorServer, editor.Handler), (picker.PickerServer, picker.Picker)]:
                with server(("127.0.0.1", 0), handler) as srv:
                    self.assertEqual(srv.server_name, "127.0.0.1")
                    self.assertGreater(srv.server_port, 0)

    def test_sleep_or_clock_rollback_cannot_extend_web_confirmation(self):
        for elapsed, wall in [(0, 60), (60, -20)]:
            with self.subTest(elapsed=elapsed, wall=wall), \
                    patch.object(picker, "time") as clock, \
                    patch.object(picker.PickerServer, "handle_request", side_effect=AssertionError("Expired")):
                clock.monotonic.return_value = 0
                clock.time.return_value = 100

                def open_page(url):
                    clock.monotonic.return_value += elapsed
                    clock.time.return_value += wall
                    return True

                self.assertFalse(picker.confirm("Sample", open_page))

    def test_sleep_during_web_selection_cannot_grant_approval(self):
        with picker.PickerServer(("127.0.0.1", 0), picker.Picker) as srv:
            srv.host = f"127.0.0.1:{srv.server_port}"
            srv.ticket, srv.selected = "local-test", None
            srv.snapshot = dict(revision="test", cards=[dict(label="Cancel"), dict(label="Approve")])
            srv.deadline, srv.wall = time.monotonic() + 60, time.time() + 60
            srv.timeout = 2

            def refresh():
                srv.wall -= 61
                return srv.snapshot

            srv.refresh = refresh
            client = http.client.HTTPConnection(*srv.server_address, timeout=3)
            self.addCleanup(client.close)
            client.request("POST", "/select", b"2", {"Origin": "http://" + srv.host, "X-Selection": srv.ticket})
            srv.handle_request()
            with client.getresponse() as response:
                self.assertEqual(response.status, 409)
            self.assertIs(srv.selected, srv.snapshot["cards"][0])


class EditorLifetime(unittest.TestCase):
    def setUp(self):
        self.server = editor.EditorServer(("127.0.0.1", 0), editor.Handler)
        self.addCleanup(self.server.server_close)
        self.server.key = "local-test"
        self.server.timeout = 2

    def request(self, path="/presence", key="local-test", method="GET", **headers):
        client = http.client.HTTPConnection(*self.server.server_address, timeout=3)
        self.addCleanup(client.close)
        if key:
            headers["X-Session"] = key
        client.request(method, path, headers=headers)
        self.server.handle_request()
        response = client.getresponse()
        self.addCleanup(response.close)
        return response

    def open_tab(self):
        response = self.request()
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader("Cache-Control"), "no-store")
        self.assertEqual(response.read(5), b"open\n")
        return response

    def close_tab(self, response):
        response.close()
        self.assertTrue(select.select(self.server.pages, [], [], 3)[0])
        self.assertTrue(self.server.active())

    def test_background_tabs_survive_idle_and_close_after_last_page(self):
        first = self.open_tab()
        second = self.open_tab()
        self.server.last = time.monotonic() - 86400
        self.assertTrue(self.server.active())
        self.close_tab(first)
        self.assertEqual(len(self.server.pages), 1)
        self.assertTrue(self.server.active())
        with patch.object(usage, "summary", return_value=[]) as summary:
            # Keeping a page open does not refresh usage or prevent other reads.
            self.assertEqual(json.load(self.request("/usage", **{"X-Usage-Poll":"1"})), [])
            summary.assert_called_once()
        self.close_tab(second)
        self.assertFalse(self.server.pages)
        self.assertEqual(self.server.idle_limit, 120)
        self.server.last -= 60
        reopened = self.open_tab()
        self.server.last -= 86400
        self.assertTrue(self.server.active())
        self.close_tab(reopened)
        self.server.last -= 121
        self.assertFalse(self.server.active())

    def test_no_keepalive_from_anonymous_requests_or_usage_polls(self):
        initial = self.server.last
        for key in (None, "invalid"):
            self.assertEqual(self.request(key=key).status, 403)
        self.assertEqual(self.request(method="POST").status, 403)
        with patch.object(usage, "summary", return_value=[]):
            self.assertEqual(self.request("/usage", **{"X-Usage-Poll":"1"}).status, 200)
        self.assertFalse(self.server.pages)
        self.assertEqual(self.server.last, initial)
        self.server.last -= 3601
        self.assertFalse(self.server.active())

    def test_bounded_open_tabs_leave_room_for_normal_requests(self):
        tabs = [self.open_tab() for _ in range(self.server.max_pages)]
        self.assertEqual(self.request().status, 429)
        self.assertEqual(len(self.server.pages), self.server.max_pages)
        with patch.object(usage, "summary", return_value=[]):
            self.assertEqual(self.request("/usage").status, 200)
        self.close_tab(tabs.pop())
        tabs.append(self.open_tab())
        self.server.server_close()
        for tab in tabs:
            self.assertEqual(tab.read(), b"")


class SettingsPrompt(unittest.TestCase):
    def test_only_open_when_requested_without_relying_on_path(self):
        launch = ROOT/"example folder"/"launch.py"
        with patch("builtins.input", side_effect=["", "n", EOFError, "Y"]), \
             patch.object(install.subprocess, "call", return_value=0) as open_page:
            for _ in range(3):
                install.offer_settings(launch)
            open_page.assert_not_called()
            install.offer_settings(launch)
            open_page.assert_called_once_with([sys.executable, "-X", "utf8", str(launch), "settings"])

    def test_failed_first_open_keeps_install_and_lists_command(self):
        with patch("builtins.input", return_value="y"), patch("builtins.print") as msg, \
             patch.object(install.subprocess, "call", side_effect=OSError):
            install.offer_settings(ROOT/"missing.py")
            self.assertIn("agent-orchestra settings", msg.call_args.args[0])


if __name__ == "__main__":
    unittest.main()

"""Real subprocess pipes, fake agy frames and isolated move targets. Never contact a provider."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from antigravity_fixture import ROOT

spec = importlib.util.spec_from_file_location("google_invoke", ROOT/"runtime/adapters/google-ai/scripts/invoke.py")
ag = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ag)

import agy_monitor as monitor
import agy_moves
import provider_step
import task_input
import usage


def line(**fields):
    return "print(" + repr(json.dumps(fields)) + ", flush=True)\n"


def tool(index, *, name="run_command", state="DONE", output="", error=""):
    info = dict(name=name, parameters={"CommandLine": "private-command"}, output=output)
    if error:
        info["error"] = {"type": "TOOL_ERROR", "message": error}
    return line(event="step_update", step_update=dict(step_index=index, step_type="tool",
                tool_name=name, state=state, tool_info=info))


def final(status="SUCCESS", **fields):
    return line(event="result", result=dict(status=status, **fields))


class MonitorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="AO 监控 ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root)
        self.err = io.StringIO()
        self.commands = []
        self.real_run = monitor.run
        for stub in (patch.object(usage, "DB", self.root/"meter.db"), patch.object(ag, "CLI", "no-real-agy")):
            stub.start()
            self.addCleanup(stub.stop)

    def simulate(self, script, *, moves=(), size=None, backup="", limit=None):
        def dispatch(cmd, progress):
            self.commands.append(cmd)
            if limit is not None:
                progress.timeout = limit
            return self.real_run([sys.executable, "-B", "-u", "-c", "import os,sys,time\n" + script], progress)
        with patch.object(monitor, "run", dispatch), redirect_stderr(self.err):
            return ag.run_task("private-prompt", ag.DEFAULT_MODEL, backup, task_size=size, verify_move=moves)

    def messages(self):
        return [json.loads(s[7:]) for s in self.err.getvalue().splitlines() if s.startswith("AO_AGY ")]

    def prepare(self):
        Path("target").mkdir()
        pairs = []
        for folder in ("资料 A", "资料 B"):
            source = Path(folder)
            (source/"empty").mkdir(parents=True)
            for i in range(13):
                (source/f"sample {i}").write_bytes(str(i).encode())
            pairs.append((folder, str(Path("target")/folder)))
        return pairs

    def test_progress_dedup_errors_no_transcript_and_only_final_usage(self):
        missing = "Get-FileHash: CommandNotFoundException private-detail"
        script = (line(event="init", init=dict(cwd="private-path")) +
                  line(event="step_update", step_update=dict(step_type="agent_response", state="ACTIVE",
                      text_delta="private-text", usage={"total_tokens": 500})) +
                  tool(1, state="ACTIVE") + tool(1, error="Unexpected token '?'") +
                  tool(2, error=missing) * 2 + tool(3, output=missing) + tool(4, error=missing) +
                  tool(5, name="private-tool", output="private-output") +
                  "print('private-diagnostic', file=sys.stderr)\n" +
                  final(response="正常", usage={"total_tokens": 11}))
        data, code = self.simulate(script)
        self.assertEqual((code, data["response"], data["report_status"]), (0, "正常", "received"))
        self.assertEqual(data["execution_status"], "reported_complete")
        self.assertEqual(data["progress"]["tools_done"], 5)
        self.assertEqual(data["progress"]["consecutive"], 0)
        self.assertEqual(usage.summary()[0]["tokens"], 11)
        cmd = self.commands[0]
        self.assertIn("stream-json", cmd)
        self.assertIn("900s", cmd)
        if os.name == "nt":
            self.assertIn("PowerShell 5.1", cmd[-1])
        warnings = [v for v in self.messages() if v["event"] == "repeated_failure"]
        self.assertEqual(len(warnings), 1)
        self.assertEqual((warnings[0]["last_error"], warnings[0]["consecutive"]), ("missing_command", 2))
        self.assertNotIn("private-", self.err.getvalue() + str(data))
        self.assertNotIn(b"private-", usage.DB.read_bytes())
        self.assertIsNone(monitor.control(data["progress"]["run_id"]))

    def test_report_lost_after_both_folders_moved(self):
        moves = self.prepare()
        script = (tool(1, state="ACTIVE") + "".join(f"os.rename({a!r}, {b!r})\n" for a, b in moves) +
                  tool(1, output="MOVED_OK") + "sys.exit(1)\n")
        data, code = self.simulate(script, moves=moves, backup=ag.FALLBACK_MODEL)
        self.assertNotEqual(code, 0)
        self.assertEqual(data["execution_status"], "completed")
        self.assertEqual(data["report_status"], "interrupted")
        self.assertEqual(data["verification"], dict(state="complete", pairs=["moved", "moved"], files=26))
        self.assertNotIn("response", data)
        self.assertNotIn("资料", self.err.getvalue() + str(data))
        self.assertEqual(len(self.commands), 1)
        self.assertIn("180s", self.commands[0])
        row, = usage.summary()
        self.assertEqual((row["interrupted"], row["failures"], row["calls"]), (1, 0, 0))
        self.assertIsNone(row["tokens"])

    def test_false_success_and_partial_change_block_replay(self):
        moves = self.prepare()
        data, code = self.simulate(tool(1, output="MOVED_OK") + final(response="已完成"), moves=moves)
        self.assertNotEqual(code, 0)
        self.assertEqual((data["reason"], data["execution_status"]), ("move_unverified", "unchanged"))
        a, b = moves[0]
        data, code = self.simulate(f"os.rename({a!r}, {b!r})\n" + final("ERROR", error="quota exhausted"),
                                   moves=moves, backup=ag.FALLBACK_MODEL)
        self.assertNotEqual(code, 0)
        self.assertEqual(data["execution_status"], "partial")
        self.assertEqual(data["verification"]["pairs"], ["moved", "unchanged"])
        self.assertEqual(len(self.commands), 2)

    def test_bad_move_never_dispatched_and_mismatched_file_not_verified(self):
        pairs = self.prepare()
        a, b = pairs[0]
        for invalid in (("absent", b), (a, "target"), (a, a+"/inner"), (a, "../outside"),
                        (a, "absent/child"), (".", b)):
            with self.subTest(invalid=invalid):
                result, code = self.simulate("", moves=[invalid])
                self.assertNotEqual(code, 0)
                self.assertEqual(result["execution_status"], "not_started")
                self.assertFalse(usage.DB.exists())
        self.assertEqual(self.commands, [])
        prepared = agy_moves.prepare(pairs)
        os.rename(a, b)
        file = Path(b)/"sample 1"
        file.write_bytes(b"2")
        self.assertEqual(agy_moves.verify(prepared)["pairs"], ["unknown", "unchanged"])
        file.write_bytes(b"1")
        (Path(b)/"empty").rmdir()
        self.assertEqual(agy_moves.verify(prepared)["state"], "unknown")

    def test_quota_in_tool_errors_or_partial_text_cannot_trigger_fallback(self):
        script = (tool(1, error="quota exhausted") + "print('quota exhausted', file=sys.stderr)\n" +
                  "print('not a final result: quota exhausted')\n")
        data, code = self.simulate(script, backup=ag.FALLBACK_MODEL)
        self.assertNotEqual(code, 0)
        self.assertEqual((data["execution_status"], data["reason"]), ("unknown", "missing_result"))
        self.assertEqual(len(self.commands), 1)
        self.assertNotIn("quota exhausted", self.err.getvalue() + str(data))
        result, _ = self.simulate(tool(2) + final("ERROR", error="quota exhausted"), backup=ag.FALLBACK_MODEL)
        self.assertEqual(result["reason"], "quota_exhausted")
        self.assertEqual(len(self.commands), 2)

    def test_silent_timeout_and_controlled_stop(self):
        with patch.object(monitor, "QUIET", 0.1), patch.object(monitor, "HEARTBEAT", 0.2):
            data, code = self.simulate("time.sleep(15)", limit=0.4, backup=ag.FALLBACK_MODEL)
        self.assertNotEqual(code, 0)
        self.assertEqual((data["status"], data["reason"]), ("INTERRUPTED", "timeout"))
        self.assertEqual([m["event"] for m in self.messages()].count("quiet"), 1)
        self.assertIn("heartbeat", [m["event"] for m in self.messages()])
        self.assertLess(data["progress"]["elapsed_s"], 8)
        self.assertEqual(len(self.commands), 1)
        self.assertEqual(usage.summary()[0]["interrupted"], 1)

    def test_stop_by_attempt_only_after_move_while_cli_waits(self):
        moves = self.prepare()
        script = ("".join(f"os.rename({a!r}, {b!r})\n" for a, b in moves) +
                  tool(7, output="private-verify") + "time.sleep(15)\n")
        stopped = []

        def request():
            deadline = time.monotonic() + 6
            while time.monotonic() < deadline:
                events = self.messages()
                if events and events[-1].get("tools_done") == 1:
                    key = events[-1]["run_id"]
                    if monitor.control(key):
                        stopped.append(monitor.control(key, stop=True))
                        return
                time.sleep(0.02)

        self.assertIsNone(monitor.control("0"*32, stop=True))
        thread = threading.Thread(target=request, daemon=True)
        thread.start()
        data, code = self.simulate(script, moves=moves, backup=ag.FALLBACK_MODEL)
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(stopped), 1)
        self.assertTrue(stopped[0]["stop_requested"])
        self.assertNotEqual(code, 0)
        self.assertEqual((data["reason"], data["execution_status"]), ("cancelled", "completed"))
        self.assertLess(data["progress"]["elapsed_s"], 8)
        self.assertIsNone(monitor.control(data["progress"]["run_id"], stop=True))
        self.assertEqual(len(self.commands), 1)
        self.assertNotIn(b"private-verify", usage.DB.read_bytes())

    def test_failures_denial_and_malformed_receipts(self):
        for script, expected in (
                (final("ERROR", error="offline"), "provider_error"),
                (final("CANCELED"), "cancelled"),
                (final("SUCCESS", response="done", denied_actions=[{"action":"command"}]), "permission_denied"),
                (final("SUCCESS", response=""), "incomplete_report"),
                (final(response="ok") * 2, "invalid_result"),
                (line(event="result", result=[]), "invalid_result"),
                (final(response="ok") + "sys.exit(1)", "incomplete_report"),
                (final("ERROR", error="context deadline exceeded"), "timeout")):
            with self.subTest(expected=expected):
                result, code = self.simulate(script)
                self.assertNotEqual(code, 0)
                self.assertEqual(result["reason"], expected)
        row, = usage.summary()
        self.assertEqual((row["failures"], row["interrupted"]), (2, 6))

    def test_installation_flags_and_no_control_request_resends_task(self):
        for flag in ("--status", "--stop"):
            out = io.StringIO()
            with patch.object(sys, "argv", ["test", flag, "0"*32]), patch.object(task_input, "read_task") as read, \
                    patch.object(ag, "run_task") as send, redirect_stdout(out):
                self.assertEqual(ag.main(), 1)
                read.assert_not_called()
                send.assert_not_called()
            self.assertEqual(json.loads(out.getvalue())["status"], "not_active_or_unavailable")

    def test_streamed_credit_error_can_fallback_only_before_write_risk(self):
        credit = "Your AI credits balance is too low to continue."
        diagnostic = 'AGY_ERROR: {"status":"RESOURCE_EXHAUSTED","error_code":429,"detail":"private-debug"}'
        script = (tool(1, name="read_file") + f"print({diagnostic!r}, file=sys.stderr)\n" +
                  final("ERROR", error=credit) + "sys.exit(1)\n")
        scripts = iter((script, final(response="backup-ok", usage={"total_tokens": 5})))

        def dispatch(cmd, progress):
            self.commands.append(cmd)
            return self.real_run([sys.executable, "-B", "-u", "-c", "import sys\n" + next(scripts)], progress)

        with patch.object(monitor, "run", dispatch), redirect_stderr(self.err):
            data, code = ag.run_task("example", ag.DEFAULT_MODEL, ag.FALLBACK_MODEL)
        self.assertEqual((code, data["response"], data["fallback_reason"]), (0, "backup-ok", "quota_exhausted"))
        self.assertEqual([cmd[cmd.index("--model")+1] for cmd in self.commands], [ag.DEFAULT_MODEL, ag.FALLBACK_MODEL])
        self.assertNotIn("private-", self.err.getvalue())
        self.assertEqual(sum(r["failures"] for r in usage.summary()), 1)

    def test_no_quota_injection_from_plain_json_and_both_pipes_drained(self):
        script = ("print('private-log' * 24000, file=sys.stderr)\n"
                  "print('private-noise' * 24000)\n" +
                  line(status="ERROR", error="quota exhausted") + final(response="done"))
        data, code = self.simulate(script, backup=ag.FALLBACK_MODEL)
        self.assertEqual((code, data["response"], len(self.commands)), (0, "done", 1))
        self.assertNotIn("private-", self.err.getvalue() + str(data))

    def test_stop_does_not_address_a_second_attempt_or_recreate_cleared_history(self):
        with usage.Attempt("Antigravity", "one", 20) as first, usage.Attempt("Antigravity", "two", 20) as second:
            self.assertTrue(monitor.control(first.key, stop=True)["stop_requested"])
            self.assertFalse(monitor.control(second.key)["stop_requested"])
            self.assertIsNone(monitor.control("not-an-id", stop=True))
            first.interrupted = True
            usage.summary(clear=True)
            self.assertIsNone(monitor.control(first.key))
        self.assertEqual(usage.summary(), [])

    def test_cli_control_refuses_expired_keys_and_rejects_mixed_actions(self):
        with usage.Attempt("Antigravity", "sample", 15) as meter:
            with patch.object(monitor.time, "time", return_value=2**34):
                self.assertIsNone(monitor.control(meter.key, stop=True))
            self.assertFalse(monitor.control(meter.key)["stop_requested"])
            with patch.object(sys, "argv", ["test", "--status", meter.key, "--card-policy", "alt"]), \
                    redirect_stderr(self.err), self.assertRaises(SystemExit):
                ag.main()

    def test_stop_during_running_tool_allows_it_to_finish_before_verification(self):
        moves = self.prepare()[:1]
        a, b = moves[0]
        script = (tool(1, state="ACTIVE") + "time.sleep(1.4)\n" +
                  f"os.rename({a!r}, {b!r})\n" + tool(1) + "time.sleep(10)\n")
        original = monitor.Progress.emit

        def interrupt(progress, event, message):
            original(progress, event, message)
            if event == "progress" and progress.active:
                monitor.control(progress.key, stop=True)

        with patch.object(monitor.Progress, "emit", interrupt):
            data, code = self.simulate(script, moves=moves)
        self.assertNotEqual(code, 0)
        self.assertEqual((data["execution_status"], data["reason"]), ("completed", "cancelled"))
        self.assertEqual(data["verification"]["pairs"], ["moved"])
        self.assertIn("stopping", [m["event"] for m in self.messages()])
        self.assertTrue(data["progress"]["cleanup_confirmed"])

    def test_nested_children_stop_and_unrelated_sibling_survives(self):
        child = 'import time,pathlib;time.sleep(1.6);pathlib.Path("late").touch()'
        script = ("import subprocess\n" +
                  f"subprocess.Popen([sys.executable, '-c', {child!r}], creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))\n" +
                  tool(1) + "time.sleep(10)\n")
        original = monitor.Progress.emit

        def interrupt(progress, event, message):
            original(progress, event, message)
            if event == "progress":
                monitor.control(progress.key, stop=True)

        with patch.object(monitor.Progress, "emit", interrupt), subprocess.Popen(
                [sys.executable, "-c", child.replace("late", "sibling")],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as sibling:
            data, code = self.simulate(script)
            self.assertNotEqual(code, 0)
            self.assertEqual(sibling.wait(timeout=6), 0)
        self.assertTrue(data["progress"]["cleanup_confirmed"])
        self.assertTrue(Path("sibling").is_file())
        self.assertFalse(Path("late").exists())

    def test_empty_success_stops_descendants_before_handoff(self):
        # The tool redirects both pipes. EOF from the CLI does not mean this writer has exited.
        child = (
            "from pathlib import Path\nimport time\nPath('ready').touch()\n"
            "for _ in range(400):\n"
            "    if Path('handoff').is_file():\n"
            "        Path('late-write').touch()\n"
            "        break\n"
            "    time.sleep(.02)\n"
        )
        script = (
            "import subprocess\nfrom pathlib import Path\n"
            f"subprocess.Popen([sys.executable, '-c', {child!r}], stdin=subprocess.DEVNULL, "
            "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, "
            "creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))\n"
            "for _ in range(300):\n"
            "    if Path('ready').is_file(): break\n"
            "    time.sleep(.02)\n" + final(response="  ")
        )
        data, code = self.simulate(script)
        self.assertTrue(Path("ready").is_file())
        self.assertNotEqual(code, 0)
        self.assertEqual(data["reason"], "incomplete_report")
        self.assertTrue(data["progress"]["cleanup_confirmed"])
        Path("handoff").touch()
        time.sleep(.4)
        self.assertFalse(Path("late-write").exists())

    def test_preserve_background_services_only_on_a_full_success(self):
        for result, stop in ((final(), True), (final(response=1), True),
                             (final(response="done", denied_actions=[{"action":"command"}]), True),
                             (final(response="done"), False)):
            with self.subTest(result=result), patch.object(monitor, "_finish", wraps=monitor._finish) as finish:
                self.simulate(result)
                self.assertEqual(finish.call_args.args[2], stop)
        moves = self.prepare()[:1]
        source, target = moves[0]
        with patch.object(monitor, "_finish", wraps=monitor._finish) as finish:
            data, code = self.simulate(f"os.rename({source!r}, {target!r})\n" + final(response="moved"), moves=moves)
            self.assertTrue(finish.call_args.args[2])
            self.assertEqual((data["execution_status"], code), ("completed", 0))

    def test_nested_step_keeps_interruption_and_single_attempt(self):
        body = dict(status="INTERRUPTED", execution_status="partial", report_status="interrupted",
                    reason="cancelled", response="private-text", verification=dict(pairs=["moved", "unknown"]))
        part = dict(service="Antigravity", role="execute", policy="main")
        result = subprocess.CompletedProcess([], 1, json.dumps(body).encode(), b"")
        with patch.object(subprocess, "run", return_value=result) as run:
            with self.assertRaises(provider_step.AntigravityStopped) as exc:
                provider_step.invoke(part, "example", task_size="simple", verify_move=[("source","target")])
        run.assert_called_once()
        self.assertIsNone(run.call_args.kwargs["stderr"])
        self.assertEqual(run.call_args.args[0][-5:], ["--task-size", "simple", "--verify-move", "source", "target"])
        self.assertEqual(exc.exception.detail["moves"], ["moved", "unknown"])
        self.assertNotIn("private-text", str(exc.exception.detail))


if __name__ == "__main__":
    unittest.main()

"""Read agy's headless event stream. Only fixed labels and counters leave the monitor."""
from contextlib import closing
import json
import os
import queue
import re
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import uuid

import usage

LIMITS = {"simple": 180, "complex": 900}
HEARTBEAT = 20
QUIET = 60
STOP_GRACE = 5
EXIT_GRACE = 3
MAX_LINE = 4 * 1024 * 1024
TOOLS = {
    "run_command": "运行命令", "command_status": "检查命令", "read_file": "读取文件",
    "view_file": "读取文件", "list_dir": "查看目录", "grep_search": "搜索内容",
    "find_by_name": "查找文件", "write_to_file": "写入文件",
    "replace_file_content": "编辑文件", "multi_replace_file_content": "编辑文件",
}
ERRORS = {
    "missing_command": "找不到命令", "shell_syntax": "命令语法错误",
    "permission": "权限不足", "tool_error": "工具执行失败",
}
SIGNATURES = (
    ("missing_command", re.compile(r"CommandNotFoundException|is not recognized as (?:the name|an internal)|"
                                   r"command not found|无法将.{0,160}识别为", re.I)),
    ("shell_syntax", re.compile(r"ParserError|UnexpectedToken|unexpected token|意外的标记|语法错误", re.I)),
    ("permission", re.compile(r"UnauthorizedAccessException|Permission denied|Access is denied|拒绝访问", re.I)),
)


def control(key, *, stop=False, progress=None):
    """Operate only on a known live attempt. Never take a process ID from callers."""
    if not re.fullmatch("[a-f0-9]{32}", key) or not usage.DB.is_file():
        return None
    try:
        with closing(sqlite3.connect(usage.DB, timeout=0.1)) as db, db:
            if stop:
                db.execute("UPDATE agy_active SET stop=1 WHERE id=? AND id IN "
                           "(SELECT id FROM pending WHERE expires>?)", (key, int(time.time())))
            elif progress is not None:
                db.execute("UPDATE agy_active SET progress=? WHERE id=?", (json.dumps(progress), key))
            row = db.execute("SELECT progress,stop FROM agy_active JOIN pending USING(id) "
                             "WHERE id=? AND expires>?", (key, int(time.time()))).fetchone()
            if row:
                return dict(progress=json.loads(row[0] or "{}"), stop_requested=bool(row[1]))
    except (sqlite3.Error, OSError, ValueError):
        pass  # A locked or unavailable local meter must not trigger another request.
    return None


def _failure(info, name):
    error = info.get("error")
    message = error.get("message") if isinstance(error, dict) else None
    if name == "run_command":
        # Some shells exit with 0 after a PowerShell error. Never print their output.
        output = info.get("output")
        for text in (message, output):
            if isinstance(text, str):
                for kind, pattern in SIGNATURES:
                    if pattern.search(text[:8192]):
                        return kind
    return "tool_error" if error else ""


class Progress:
    def __init__(self, key, timeout, *, move_only=False):
        self.key, self.timeout = key, timeout
        self.move_only = move_only
        self.start = self.last = self.sent = time.monotonic()
        self.phase = "启动"
        self.last_tool = self.issue = self.reason = ""
        self.seen = set()
        self.active = set()
        self.possible_write = False
        self.streak = self.alerts = 0
        self.previous = None
        self.stalled = False
        self.stop = False
        self.cleanup_confirmed = None

    def snapshot(self):
        now = time.monotonic()
        return dict(run_id=self.key, phase=self.phase, elapsed_s=int(now - self.start),
                    idle_s=int(now - self.last), limit_s=self.timeout, tools_done=len(self.seen),
                    last_tool=self.last_tool, last_error=self.issue, consecutive=self.streak,
                    alerts=self.alerts, cleanup_confirmed=self.cleanup_confirmed)

    def emit(self, event, message):
        self.sent = time.monotonic()
        data = dict(self.snapshot(), event=event, message=message)
        state = control(self.key, progress=data)
        if state and state["stop_requested"]:
            self.stop = True
        if sys.stderr is None:
            return
        try:
            print("AO_AGY " + json.dumps(data, ensure_ascii=False), file=sys.stderr, flush=True)
        except (OSError, ValueError):
            pass

    def tick(self):
        now = time.monotonic()
        if not self.stalled and now - self.last >= QUIET:
            self.stalled = True
            self.emit("quiet", "持续未收到新进展，请核查当前操作，勿重复下发。")
        elif now - self.sent >= HEARTBEAT:
            self.emit("heartbeat", "等待下一步，尚未收到最终报告。")

    def update(self, frame):
        kind = frame.get("event")
        if kind == "init":
            self.phase = "已启动"
        elif kind == "step_update":
            step = frame.get("step_update")
            if not isinstance(step, dict) or step.get("state") not in ("ACTIVE", "DONE"):
                return
            category = step.get("step_type")
            if category == "tool":
                self.tool(step)
                return
            if category not in ("user_input", "agent_response", "checkpoint"):
                return
            self.phase = {"user_input": "任务已接收", "agent_response": "生成回复",
                          "checkpoint": "保存进度"}[category]
        else:
            return
        self.last, self.stalled = time.monotonic(), False
        if self.last - self.sent >= 2:
            self.emit("progress", self.phase)

    def tool(self, step):
        index = step.get("step_index")
        if type(index) is not int or index < 0 or index in self.seen:
            return
        info = step.get("tool_info")
        info = info if isinstance(info, dict) else {}
        name = step.get("tool_name") or info.get("name")
        name = name if isinstance(name, str) and name in TOOLS else "other"
        if name not in ("read_file", "view_file", "list_dir", "grep_search", "find_by_name"):
            self.possible_write = True
        label = TOOLS.get(name, "调用工具")
        if step["state"] == "ACTIVE":
            if index in self.active:
                return
            self.active.add(index)
            self.phase = label
        else:
            self.active.discard(index)
            self.seen.add(index)
            self.issue = _failure(info, name)
            self.last_tool = label
            self.phase = "等待下一步"
            signature = (name, self.issue)
            self.streak = (self.streak + 1 if signature == self.previous else 1) if self.issue else 0
            self.previous = signature
        self.last, self.stalled = time.monotonic(), False
        if step["state"] == "DONE" and self.issue:
            if self.streak == 2:
                self.alerts += 1
                self.emit("repeated_failure", f"{label}连续两次出现{ERRORS[self.issue]}。请告知用户并核查，勿重复执行。")
            else:
                self.emit("tool_error", label + " · " + ERRORS[self.issue])
        elif self.last - self.sent >= 1 or len(self.seen) <= 1:
            self.emit("progress", label + ("已返回" if step["state"] == "DONE" else "中"))


def _lines(pipe, channel, messages, quit_reading):
    def send(line):
        while not quit_reading.is_set():
            try:
                messages.put((channel, line), timeout=0.2)
                return
            except queue.Full:
                continue

    try:
        with pipe:
            while not quit_reading.is_set():
                line = pipe.readline(MAX_LINE + 1)
                if not line:
                    break
                if len(line) > MAX_LINE:
                    # Drain the entire record. Its tail is never a separate event.
                    while line and not line.endswith(b"\n") and not quit_reading.is_set():
                        line = pipe.readline(MAX_LINE + 1)
                    continue
                send(line)
    except OSError:
        pass
    finally:
        send(None)


def _windows_job(process):
    """Limit cleanup to the embedded CLI and children of this invocation."""
    if os.name != "nt":
        return None
    try:
        import win32api
        import win32job
    except ImportError:
        return None
    try:
        job = win32job.CreateJobObject(None, uuid.uuid4().hex)
        info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
        # Use the actual handle returned by CreateProcess, never reopen a recycled PID.
        win32job.AssignProcessToJobObject(job, int(process._handle))
        return job
    except (win32api.error, AttributeError, TypeError):
        return None  # Nested jobs can be prohibited. Never kill by process name.


def _finish(process, job, stop):
    """Reap the private process group before examining any file evidence."""
    if job is not None:
        import win32job
        import win32api
        try:
            if stop:
                win32job.TerminateJobObject(job, 1)
                end = time.monotonic() + 3
                while win32job.QueryInformationJobObject(job, win32job.JobObjectBasicAccountingInformation)["ActiveProcesses"]:
                    if time.monotonic() >= end:
                        return False
                    time.sleep(0.02)
            else:
                # A *successful* task may intentionally have launched a service.
                info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
                info["BasicLimitInformation"]["LimitFlags"] &= ~win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
                win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
        except win32api.error:
            return False
        finally:
            job.Close()
            process.wait(timeout=5)
        return True
    if not stop:
        return True
    if os.name != "nt":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if process.poll() is None:
        process.kill()
    process.wait(timeout=5)
    return os.name != "nt"  # Without a Windows job, descendants cannot be confirmed stopped.


def complete_response(receipt, returncode):
    """The process supervisor and report parser must agree on completed replies."""
    return bool(returncode == 0 and isinstance(receipt, dict) and receipt.get("status") == "SUCCESS"
                and isinstance(receipt.get("response"), str) and receipt["response"].strip())


def run(command, progress):
    """Drain both pipes concurrently, including when the CLI is completely silent."""
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               env=dict(os.environ, ORCHESTRA_AGY_CHILD="1"),
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), start_new_session=os.name != "nt")
    job = None
    messages = queue.Queue(maxsize=16)
    quit_reading = threading.Event()
    finished = set()
    receipt = None
    diagnostic = bytearray()
    deadline = progress.start + progress.timeout + EXIT_GRACE
    stop_at = None
    next_check = progress.start
    exited = None
    try:
        job = _windows_job(process)
        for stream in ("stdout", "stderr"):
            threading.Thread(target=_lines, args=(getattr(process, stream), stream, messages, quit_reading),
                             daemon=True).start()
        progress.emit("started", "正在等待 Antigravity 进度。")
        while True:
            now = time.monotonic()
            if process.poll() is not None:
                exited = exited or now
                if len(finished) == 2 or (now - exited > 2 and messages.empty()):
                    break
            if now >= next_check:
                state = control(progress.key)
                if state and state["stop_requested"]:
                    progress.stop = True
                next_check = now + 0.5
            if progress.stop and stop_at is None:
                stop_at = now + STOP_GRACE
                progress.emit("stopping", "收到停止请求，正在等待当前工具结束。请勿同时接手。")
            if stop_at is not None and (not progress.active or now >= stop_at):
                progress.reason = "cancelled"
                break
            if now >= deadline:
                progress.reason = "timeout"
                break
            progress.tick()
            try:
                stream, line = messages.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                finished.add(stream)
                continue
            if stream == "stderr":
                if line.lstrip().startswith(b"AGY_ERROR:") and len(diagnostic) + len(line) <= 32768:
                    diagnostic.extend(line)
                continue
            try:
                frame = json.loads(line)
            except (ValueError, UnicodeError, RecursionError):
                continue
            if not isinstance(frame, dict):
                continue
            if frame.get("event") == "result":
                final = frame.get("result")
                if receipt is not None or not isinstance(final, dict):
                    progress.reason = "invalid_result"
                    break
                receipt = final
            else:
                progress.update(frame)
    except KeyboardInterrupt:
        progress.reason = "cancelled"
    finally:
        quit_reading.set()
        # A pure move cannot authorize a background service. Reap any remaining
        # writers before comparing file manifests, even with a complete report.
        stop = bool(progress.reason or progress.stop or progress.move_only
                    or not complete_response(receipt, process.poll()) or receipt.get("denied_actions"))
        progress.cleanup_confirmed = _finish(process, job, stop)
    return subprocess.CompletedProcess([], process.returncode,
                                       json.dumps(receipt).encode() if receipt else b"", bytes(diagnostic))

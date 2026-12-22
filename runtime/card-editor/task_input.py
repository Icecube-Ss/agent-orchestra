"""Fail closed on oversized input or common credential formats. No content logging."""
import re
import sys

SECRET = re.compile(
    r"(?i)(?:\b(?:sk-|ghp_|github_pat_|xox[baprs]-)[\w-]{16,}|"
    r"-----BEGIN [\w ]*PRIVATE KEY-----|"
    r"Bearer\s+[\w./+=-]{12,}|https?://127\.0\.0\.1:\d+/#\S+|"
    r"""(?:api[_-]?key|access[_-]?token|password)['"]?\s*[:=]\s*['"]?[\w./+=-]{8,})"""
)

def read_task():
    raw = sys.stdin.buffer.read(65537)
    if len(raw)>65536:
        sys.exit("Task exceeds 64 KiB. Send only the required context.")
    task=raw.decode("utf-8-sig").strip()
    if SECRET.search(task):
        sys.exit("Possible credential in task. Remove sensitive content before retrying.")
    return task

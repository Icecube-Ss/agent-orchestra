"""Opt-in, read-only verification of exact local move pairs. Manifests stay in RAM."""
import hashlib
import os
from pathlib import Path
import stat
import time


def _check(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Link or reparse point")
    return info


def _exists(path):
    # Check parents even on the second pass: the agent can change the tree.
    parent = Path.cwd()
    for name in path.relative_to(parent).parts[:-1]:
        parent = parent / name
        try:
            if not stat.S_ISDIR(_check(parent).st_mode):
                raise ValueError("Invalid parent")
        except FileNotFoundError as exc:
            raise ValueError("Missing parent") from exc
    try:
        _check(path)
    except FileNotFoundError:
        return False
    return True


def _path(value):
    path = Path(value)
    root = Path.cwd()
    if ".." in path.parts or (path.anchor and not path.is_absolute()):
        raise ValueError("Invalid path")
    path = root / path
    if root not in path.parents or (os.name == "nt" and (
            path.drive.startswith("\\\\") or any(":" in name or name.endswith((" ", ".")) for name in path.parts[1:]))):
        raise ValueError("Outside workspace")
    return path


def _manifest(base, deadline):
    items = {}
    pending = [base]
    while pending:
        path = pending.pop()
        if time.monotonic() >= deadline:
            raise ValueError("Verification deadline")
        info = _check(path)
        name = path.relative_to(base).as_posix()
        if stat.S_ISDIR(info.st_mode):
            items[name] = None  # Include empty directories too.
            for entry in path.iterdir():
                pending.append(entry)
                if len(items) + len(pending) > 10000:
                    raise ValueError("Too many entries")
        elif stat.S_ISREG(info.st_mode):
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                if not os.path.samestat(info, os.fstat(stream.fileno())):
                    raise ValueError("File changed during verification")
                while block := stream.read(1024 * 1024):
                    if time.monotonic() >= deadline:
                        raise ValueError("Verification deadline")
                    digest.update(block)
            items[name] = digest.digest()
        else:
            raise ValueError("Unsupported file")
        after = _check(path)
        if (not os.path.samestat(info, after) or info.st_mtime_ns != after.st_mtime_ns
                or info.st_size != after.st_size):
            raise ValueError("Tree changed during verification")
    return items


def prepare(pairs):
    """Reject ambiguous moves, including pre-existing targets, before dispatch."""
    moves = []
    paths = []
    deadline = time.monotonic() + 30
    for source, target in pairs:
        source, target = _path(source), _path(target)
        for path in (source, target):
            if any(path == p or path in p.parents or p in path.parents for p in paths):
                raise ValueError("Overlapping paths")
            paths.append(path)
        if not _exists(source) or _exists(target):
            raise ValueError("Expected source and absent target")
        moves.append((source, target, _manifest(source, deadline)))
    return moves


def verify(moves):
    """Don't trust command output or a provider's claim of success as evidence."""
    deadline = time.monotonic() + 30
    results = []
    for source, target, original in moves:
        state = "unknown"
        try:
            at_source, at_target = _exists(source), _exists(target)
            if at_source != at_target:
                current = target if at_target else source
                if (_manifest(current, deadline) == original and
                        not _exists(source if at_target else target)):
                    state = "moved" if at_target else "unchanged"
        except (OSError, ValueError):
            pass
        results.append(state)
    if all(s == "moved" for s in results):
        state = "complete"
    elif "moved" in results:
        state = "partial"
    elif all(s == "unchanged" for s in results):
        state = "unchanged"
    else:
        state = "unknown"
    return dict(state=state, pairs=results, files=sum(sum(v is not None for v in m.values()) for _, _, m in moves))

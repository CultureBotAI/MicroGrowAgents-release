"""Terminate only the POSIX session created by a root experimental runner."""

from __future__ import annotations

import os
import signal
import subprocess
import time


class SessionCleanupError(subprocess.SubprocessError):
    """A started execution could not complete its owned-session cleanup."""


def process_snapshot() -> list[tuple[int, str]]:
    """Read process IDs and states without command arguments or environment payloads."""
    result = subprocess.run(["ps", "-axo", "pid=,stat="], capture_output=True, text=True)
    if result.returncode:
        raise OSError("process inspection unavailable before Codex session cleanup")
    rows = []
    for line in result.stdout.splitlines():
        pid, state = line.split()
        rows.append((int(pid), state))
    return rows


def terminate_owned_session(session_id: int) -> None:
    """Stop live groups in an isolated root session and leave other sessions untouched."""
    if session_id <= 0 or session_id == os.getsid(0):
        raise ValueError("refusing to terminate a non-isolated session")
    try:
        os.killpg(session_id, signal.SIGKILL)
    except ProcessLookupError:
        pass
    deadline = time.time() + 5
    while True:
        members = []
        try:
            snapshot = process_snapshot()
        except OSError as exc:
            raise SessionCleanupError("owned-session cleanup cannot inspect processes") from exc
        for pid, state in snapshot:
            if state.startswith("Z"):
                continue  # A zombie cannot perform further work.
            try:
                if os.getsid(pid) == session_id:
                    members.append(pid)
            except (ProcessLookupError, PermissionError):
                continue  # Exited or inaccessible foreign processes cannot be targeted.
        if not members:
            return
        for pid in members:
            try:
                # Recheck identity after the snapshot; do not signal a reused PID
                # that now belongs to a different session.
                if os.getsid(pid) == session_id:
                    os.killpg(os.getpgid(pid), signal.SIGKILL)
            except ProcessLookupError:
                pass
        if time.time() >= deadline:
            raise SessionCleanupError("owned Codex session still has live processes after cleanup")
        time.sleep(0.02)

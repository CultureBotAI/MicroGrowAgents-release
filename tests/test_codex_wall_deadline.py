"""Real subprocess regressions for wall deadlines across host clock jumps."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from codex_runtime import execute  # noqa: E402


def jump_when_ready(monkeypatch, marker: Path) -> None:
    """Model a suspended host's wall clock with the child process still alive."""
    original = time.time
    monkeypatch.setattr(time, "time", lambda: original() + (3600 if marker.exists() else 0))


@pytest.mark.parametrize("child", [False, True])
def test_clock_jump_stops_live_process_before_it_continues(tmp_path, monkeypatch, child):
    (tmp_path / "cwd").mkdir()
    ready, late = tmp_path / "ready", tmp_path / "late"
    jump_when_ready(monkeypatch, ready)
    script = (
        "import pathlib,sys,time; pathlib.Path(sys.argv[1]).touch(); "
        "time.sleep(1.2); pathlib.Path(sys.argv[2]).touch(); time.sleep(120)"
    )
    with pytest.raises(subprocess.TimeoutExpired):
        execute([sys.executable, "-c", script, str(ready), str(late)], "", tmp_path, 2, child=child)
    assert ready.exists()
    assert not late.exists(), "process continued past the absolute wall deadline"


@pytest.mark.parametrize("child", [False, True])
def test_completion_after_clock_jump_is_still_a_timeout(tmp_path, monkeypatch, child):
    (tmp_path / "cwd").mkdir()
    ready = tmp_path / "ready"
    jump_when_ready(monkeypatch, ready)
    script = "import pathlib,sys; pathlib.Path(sys.argv[1]).touch(); print('late completion')"
    with pytest.raises(subprocess.TimeoutExpired):
        execute([sys.executable, "-c", script, str(ready)], "", tmp_path, 5, child=child)
    assert ready.exists()


def test_already_expired_timeout_does_not_launch_a_process(tmp_path):
    (tmp_path / "cwd").mkdir()
    marker = tmp_path / "started"
    script = "import pathlib,sys; pathlib.Path(sys.argv[1]).touch()"
    with pytest.raises(subprocess.TimeoutExpired):
        execute([sys.executable, "-c", script, str(marker)], "", tmp_path, -1)
    assert not marker.exists()


def test_repeated_waits_deliver_complete_stdin_once(tmp_path):
    (tmp_path / "cwd").mkdir()
    prompt = "abcdefghij µ≤\n" * 60000
    script = (
        "import hashlib,json,sys,time\n"
        "data=bytearray()\n"
        "while part:=sys.stdin.buffer.read(2048):\n"
        " data.extend(part); time.sleep(0.002)\n"
        "print(json.dumps({'length':len(data),'sha256':hashlib.sha256(data).hexdigest()}))\n"
    )
    assert execute([sys.executable, "-c", script], prompt, tmp_path, 5) == 0
    result = json.loads((tmp_path / "stream.jsonl").read_text())
    assert result == {
        "length": len(prompt.encode()),
        "sha256": hashlib.sha256(prompt.encode()).hexdigest(),
    }


def test_shared_absolute_deadline_is_not_reset_by_a_relative_timeout(tmp_path):
    (tmp_path / "cwd").mkdir()
    marker = tmp_path / "started"
    script = "import pathlib,sys; pathlib.Path(sys.argv[1]).touch()"
    with pytest.raises(subprocess.TimeoutExpired):
        execute(
            [sys.executable, "-c", script, str(marker)],
            "",
            tmp_path,
            1200,
            deadline=time.time() - 1,
        )
    assert not marker.exists()

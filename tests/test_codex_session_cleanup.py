"""Regression for #873: cleanup includes separate MCP groups in the owned session."""

from __future__ import annotations

import json
import os
import shlex
import signal
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
import codex_runtime  # noqa: E402
from codex_runtime import execute  # noqa: E402


@pytest.mark.parametrize("finish", ["return", "timeout"])
def test_root_cleanup_stops_separately_grouped_mcp_descendant(tmp_path, monkeypatch, finish):
    (tmp_path / "cwd").mkdir()
    ready, late, identity = (tmp_path / name for name in ("ready", "late", "identity.json"))
    probe = tmp_path / "probe"
    server = (
        "import pathlib,sys,time\n"
        "time.sleep(0.35); pathlib.Path(sys.argv[1]).touch()\n"
        "while not pathlib.Path(sys.argv[3]).exists():time.sleep(0.01)\n"
        "pathlib.Path(sys.argv[2]).touch(); time.sleep(120)"
    )
    coordinator = (
        "import json,os,pathlib,subprocess,sys,time\n"
        "p=subprocess.Popen([sys.executable,'-c',sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[6]], "
        "preexec_fn=os.setpgrp,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\n"
        "while not pathlib.Path(sys.argv[2]).exists():time.sleep(0.01)\n"
        "identity=pathlib.Path(sys.argv[4]); pending=identity.with_suffix('.pending')\n"
        "pending.write_text(json.dumps({'pid':p.pid,'pgid':os.getpgid(p.pid),"
        "'sid':os.getsid(p.pid),'root':os.getpid()}))\n"
        "pending.replace(identity)\n"
        "if sys.argv[5]=='timeout':time.sleep(120)\n"
    )
    command = [
        sys.executable,
        "-c",
        coordinator,
        server,
        str(ready),
        str(late),
        str(identity),
        finish,
        str(probe),
    ]
    foreign_late = tmp_path / "foreign_late"
    foreign = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import pathlib,sys,time\n"
            "while not pathlib.Path(sys.argv[2]).exists():time.sleep(0.01)\n"
            "pathlib.Path(sys.argv[1]).touch(); time.sleep(120)",
            str(foreign_late),
            str(probe),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        if finish == "timeout":
            # Start the deadline event only after real process identities exist.
            # Patch only the runner's clock; child and cleanup processes stay real.
            monkeypatch.setattr(
                codex_runtime,
                "time",
                SimpleNamespace(time=lambda: time.time() + (3600 if identity.exists() else 0)),
            )
            with pytest.raises(subprocess.TimeoutExpired):
                execute(command, "", tmp_path, 10)
        else:
            assert execute(command, "", tmp_path, 10) == 0
        ids = json.loads(identity.read_text())
        assert ids["pid"] == ids["pgid"] != ids["root"]
        assert ids["sid"] == ids["root"]
        probe.touch()
        deadline = time.monotonic() + 5
        while not foreign_late.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        snapshot = subprocess.check_output(["ps", "-axo", "pid=,stat="], text=True)
        states = {int(pid): state for pid, state in (line.split() for line in snapshot.splitlines())}
        assert ids["pid"] not in states or states[ids["pid"]].startswith("Z")
        assert not late.exists(), "independent MCP process group survived root cleanup"
        assert foreign_late.exists() and foreign.poll() is None, "unrelated session was terminated"
    finally:
        try:
            os.killpg(foreign.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        foreign.wait()
        if identity.exists():
            pid = json.loads(identity.read_text())["pid"]
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


@pytest.mark.parametrize("finish", ["return", "timeout"])
def test_cleanup_inspection_failure_preserves_execution_failure_class(
    tmp_path, monkeypatch, finish
):
    """A real failing ps executable models an unavailable cleanup dependency."""
    (tmp_path / "cwd").mkdir()
    binaries = tmp_path / "bin"
    binaries.mkdir()
    real_ps = shutil.which("ps")
    assert real_ps is not None
    marker = tmp_path / "inspected"
    fake_ps = binaries / "ps"
    fake_ps.write_text(
        "#!/bin/sh\n"
        f"if [ -e {shlex.quote(str(marker))} ]; then exit 1; fi\n"
        f'touch {shlex.quote(str(marker))}\nexec {shlex.quote(real_ps)} "$@"\n'
    )
    fake_ps.chmod(0o755)
    monkeypatch.setenv("PATH", str(binaries) + os.pathsep + os.environ["PATH"])
    pid_file = tmp_path / "root.pid"
    script = (
        "import os,pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); "
        "time.sleep(120 if sys.argv[2]=='timeout' else 0)"
    )
    expected = subprocess.TimeoutExpired if finish == "timeout" else subprocess.SubprocessError
    try:
        with pytest.raises(expected):
            execute(
                [sys.executable, "-c", script, str(pid_file), finish],
                "",
                tmp_path,
                0.2 if finish == "timeout" else 5,
            )
        assert (tmp_path / "cleanup_failure.json").is_file()
    finally:
        if pid_file.exists():
            pid = int(pid_file.read_text())
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                os.waitpid(pid, 0)
            except ChildProcessError:
                pass

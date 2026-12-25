"""Claude Code CLI runtime for the registered Claude cohorts (native headless mode).

Each trial is one fresh ``claude -p`` session of the pinned 2.1.292 copy, signed in with
the owner's subscription in an explicit CLAUDE_CONFIG_DIR. No provider SDK or API key is
used. Every flag, setting, tool set and environment switch comes from the registered
runtime policy (``provenance/prereg/claude_runtime_policy_v1.json``); this module only
fills in per-session paths, the host-assigned session id and the registered model.

The environment is an explicit allowlist and never a copy of ``os.environ``. HOME is
never overridden, because the subscription login is keyed to the config directory.
The flags and environment switches disable fallbacks where Claude Code allows it, but
they are not the guarantee: ``claude_session_audit`` rejects any trace of one.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from codex_runtime import value_hash

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "provenance/prereg/claude_runtime_policy_v1.json"
POLICY_ID = "claude-code-native-v1"
SERVER = ROOT / "scripts/prereg/claude_evidence_server.py"
ROLES = ("L0", "L1", "L2", "L3", "L3_child")
TOOL_ROLES = frozenset({"L2", "L3", "L3_child"})

__all__ = [
    "POLICY", "ROLES", "TOOL_ROLES", "allowed_tools", "build_environment", "command_session_id",
    "execute",
    "load_policy", "make_command", "model_calls", "read_jsonl", "read_jsonl_partial",
    "retain_native",
    "server_command", "session_role", "value_hash", "write_mcp_config", "write_settings",
]


def terminate_session(session_id: int) -> None:
    """Kill an isolated root session, tolerating macOS's EPERM for a zombie-only group.

    ``codex_process_cleanup.terminate_owned_session`` (shared with the frozen Codex
    cohorts, so unchanged) lets the PermissionError that macOS raises from ``killpg``
    for a group whose members are all zombies escape, which would turn a timeout into a
    launcher-side error (#1363). The session is then verified the same way: every live
    member is killed, and one that survives five seconds is a cleanup failure.
    """
    from codex_process_cleanup import (
        SessionCleanupError,
        process_snapshot,
        terminate_owned_session,
    )

    try:
        terminate_owned_session(session_id)
        return
    except PermissionError:
        pass
    deadline = time.time() + 5
    while True:
        try:
            snapshot = process_snapshot()
        except OSError as exc:
            raise SessionCleanupError("owned-session cleanup cannot inspect processes") from exc
        members = []
        for pid, state in snapshot:
            if state.startswith("Z"):
                continue  # A zombie cannot perform further work.
            try:
                if os.getsid(pid) == session_id:
                    members.append(pid)
            except (ProcessLookupError, PermissionError):
                continue
        if not members:
            return
        for pid in members:
            try:
                if os.getsid(pid) == session_id:  # not a reused PID of another session
                    os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        if time.time() >= deadline:
            raise SessionCleanupError("owned session still has live processes after cleanup")
        time.sleep(0.02)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read a retained stream, transcript or ledger strictly: one JSON object per LF line.

    Node leaves U+2028, U+2029 and the other characters ``str.splitlines`` treats as line
    boundaries unescaped inside JSON strings, so only ``\\n`` separates records (#1341).
    A line that is not a JSON object is refused, as ``read_jsonl_partial`` reports it (#1361).
    """
    records: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text().split("\n"), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError(f"{path.name}: line {number} is not a JSON object")
        records.append(value)
    return records


def read_jsonl_partial(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Read what a session left: the records that can be read and every line that cannot.

    A line ``read_jsonl`` would refuse (not UTF-8, not JSON or not a JSON object) is
    reported and the other records are kept, so that refusal, usage and violation
    evidence survives a half-written line (#1332, #1357). A session with any unread line
    is never VALID: the launcher counts each problem as an audit error.
    """
    if not path.exists():
        return [], [f"{path.name}: missing"]
    records: list[dict[str, Any]] = []
    problems: list[str] = []
    for number, raw in enumerate(path.read_bytes().split(b"\n"), 1):
        try:
            line = raw.decode("utf-8")
            readable = True
        except UnicodeDecodeError:
            line, readable = raw.decode("utf-8", errors="replace"), False
        if not line.strip():
            continue
        if not readable:
            problems.append(f"{path.name}: line {number} is not UTF-8")
        try:
            value = json.loads(line)
        except ValueError:
            problems.append(f"{path.name}: line {number} is not JSON")
            continue
        if isinstance(value, dict):
            records.append(value)
        else:
            problems.append(f"{path.name}: line {number} is not a JSON object")
    return records, problems


def command_session_id(work: Path) -> str | None:
    """The host-assigned session id a retained ``command.json`` passed, or None.

    Lets a session whose ``record.json`` write was cut short still be found (#1357).
    """
    try:
        command = json.loads((work / "command.json").read_text())
        return str(uuid.UUID(command[command.index("--session-id") + 1]))
    except (OSError, ValueError, IndexError, TypeError, AttributeError):
        return None


def load_policy(path: Path = POLICY) -> dict[str, Any]:
    """Read the registered runtime policy and refuse any other policy id."""
    policy: dict[str, Any] = json.loads(path.read_text())
    if policy.get("id") != POLICY_ID:
        raise ValueError("unregistered Claude runtime policy")
    return policy


def session_role(arm: str, *, child: bool) -> str:
    """Map an arm to its registered tool role; a delegated child always runs as L2."""
    if child:
        if arm != "L2":
            raise ValueError("a delegated specialist runs only as an L2 child")
        return "L3_child"
    if arm not in {"L0", "L1", "L2", "L3"}:
        raise ValueError("unregistered arm: " + arm)
    return arm


def allowed_tools(policy: Mapping[str, Any], role: str) -> list[str]:
    """Return the exact registered tool list (StructuredOutput first) for a role."""
    if role not in ROLES:
        raise ValueError("unregistered tool role: " + role)
    tools = list(policy["allowed_tools"][role])
    if tools[:1] != ["StructuredOutput"] or len(set(tools)) != len(tools):
        raise ValueError("registered tool list must start with StructuredOutput, once each")
    return tools


def make_command(
    policy: Mapping[str, Any],
    work: Path,
    *,
    executable: str | Path,
    model: str,
    role: str,
    session_id: str,
    effort: str,
) -> list[str]:
    """Fill the registered flag template for one session; refuse anything unregistered."""
    if effort != policy["model"]["effort"]:
        raise ValueError("effort differs from the registered level")
    if not model or model.startswith("-"):
        raise ValueError("a full registered model id is required")
    if str(uuid.UUID(session_id)) != session_id:
        raise ValueError("session id must be a canonical host-assigned UUID")
    values = {
        "<work>/settings.json": str(work / "settings.json"),
        "<work>/mcp.json": str(work / "mcp.json"),
        "<allowed_tools[role]>": ",".join(allowed_tools(policy, role)),
        "<registered model id>": model,
        "<host-assigned uuid4>": session_id,
        "<work>/system.txt": str(work / "system.txt"),
        "<work>/schema.json contents>": (work / "schema.json").read_text(),
    }
    command = [str(executable)]
    for flag in policy["command"]["flags"]:
        if flag in values:
            command.append(values[flag])
        elif flag.startswith("<"):
            raise ValueError("unregistered command placeholder: " + flag)
        else:
            command.append(flag)
    forbidden = set(policy["command"]["forbidden_flags"])
    if any(arg.split("=", 1)[0] in forbidden for arg in command[1:]):
        raise ValueError("command contains a forbidden flag")
    return command


def build_environment(
    source: Mapping[str, str], config_dir: str | Path, policy: Mapping[str, Any]
) -> dict[str, str]:
    """Build the child environment from the registered keep and set lists only."""
    registered = policy["environment"]
    if registered["inherit_os_environ"] or registered["override_home"]:
        raise ValueError("the registered environment must be an allowlist")
    if not str(config_dir) or not Path(config_dir).is_absolute():
        raise ValueError("CLAUDE_CONFIG_DIR must be an explicit absolute path")
    env = {
        name: source[name]
        for name in registered["keep"]
        if name != "CLAUDE_CONFIG_DIR" and name in source
    }
    env["CLAUDE_CONFIG_DIR"] = str(config_dir)
    env.update(registered["set"])
    if set(registered["unset"]) & env.keys():
        raise ValueError("a registered unset variable reached the environment")
    if "HOME" not in env:
        raise ValueError("HOME is required: the subscription login is keyed to it")
    return env


def write_settings(work: Path, policy: Mapping[str, Any]) -> Path:
    """Write the registered per-session settings file."""
    path = work / "settings.json"
    path.write_text(json.dumps(policy["settings"], indent=2, sort_keys=True) + "\n")
    return path


def server_command(runtime_path: Path) -> list[str]:
    """Launch the registered evidence server for one session's runtime file."""
    return [sys.executable, str(SERVER), "--config", str(runtime_path)]


def write_mcp_config(
    work: Path,
    policy: Mapping[str, Any],
    *,
    role: str,
    server: list[str] | None,
    env: Mapping[str, str],
) -> Path:
    """Write the strict MCP file: no server for L0/L1, only the evidence server otherwise."""
    if role in TOOL_ROLES:
        if not server:
            raise ValueError("tool roles require the registered evidence server")
        servers: dict[str, Any] = {
            "evidence": {
                "type": "stdio",
                "command": server[0],
                "args": list(server[1:]),
                "env": dict(env),
                "timeout": policy["mcp"]["server_timeout_ms"],
            }
        }
    else:
        if server:
            raise ValueError("L0 and L1 run without an MCP server")
        servers = dict(policy["mcp"]["L0_L1_servers"])
    path = work / "mcp.json"
    path.write_text(json.dumps({"mcpServers": servers}, indent=2, sort_keys=True) + "\n")
    return path


def execute(
    command: list[str],
    prompt: str,
    work: Path,
    *,
    env: Mapping[str, str],
    deadline: float,
    child: bool = False,
) -> int:
    """Run one session under the absolute wall deadline, polling every 0.25 s.

    A root session gets its own POSIX session so that the whole process group,
    including MCP servers and delegated children, is killed at the deadline or on
    return. A child runs inside its parent's session and is killed directly.
    """
    from codex_process_cleanup import SessionCleanupError, process_snapshot

    with (
        tempfile.TemporaryFile(mode="w+", encoding="utf-8") as stdin,
        (work / "stream.jsonl").open("x") as stdout,
        (work / "stderr.txt").open("x") as stderr,
    ):
        stdin.write(prompt)
        stdin.seek(0)
        if time.time() >= deadline:
            raise subprocess.TimeoutExpired(command, 0)
        if not child:
            process_snapshot()  # Fail before any model call if cleanup cannot inspect.
        process = subprocess.Popen(
            command,
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            text=True,
            cwd=work / "cwd",
            env=dict(env),
            start_new_session=not child,
        )
        cleaned = False

        def retain_cleanup_failure(exc: SessionCleanupError) -> None:
            with (work / "cleanup_failure.json").open("x") as stream:
                json.dump({"session_id": process.pid, "error": str(exc)}, stream)
                stream.write("\n")

        try:
            while True:
                remaining = deadline - time.time()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, 0)
                try:
                    process.wait(timeout=min(0.25, remaining))
                except subprocess.TimeoutExpired:
                    continue
                if time.time() > deadline:
                    raise subprocess.TimeoutExpired(command, 0)
                break
        except subprocess.TimeoutExpired:
            try:
                if child:
                    process.kill()
                else:
                    terminate_session(process.pid)
                    cleaned = True
            except ProcessLookupError:
                pass
            except SessionCleanupError as exc:
                retain_cleanup_failure(exc)
                cleaned = True
            process.wait()
            raise
        finally:
            if not child and not cleaned:
                try:
                    terminate_session(process.pid)
                except SessionCleanupError as exc:
                    retain_cleanup_failure(exc)
                    raise
    return process.returncode


def retain_native(work: Path, session_id: str, config_dir: str | Path) -> Path:
    """Copy the one native transcript of this session from the explicit config dir.

    The copy is all or nothing: it is written under a temporary name and renamed, so a
    kill mid-copy never leaves a partial ``native.jsonl`` that would read as complete
    (#1365).
    """
    if not Path(config_dir).is_absolute():
        raise ValueError("CLAUDE_CONFIG_DIR must be an explicit absolute path")
    matches = sorted((Path(config_dir) / "projects").glob(f"*/{session_id}.jsonl"))
    if len(matches) != 1:
        raise ValueError(
            f"exactly one native transcript is required; found {len(matches)}"
        )
    target = work / "native.jsonl"
    if target.exists():
        raise FileExistsError("native deposit already exists")
    partial = work / ".native.jsonl.partial"
    try:
        shutil.copyfile(matches[0], partial)
        with partial.open("rb") as stream:
            os.fsync(stream.fileno())
        os.replace(partial, target)
        directory = os.open(work, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return target


def model_calls(native: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One payload-free row per native assistant record (ids, model, effort, usage)."""
    rows = []
    for line, record in enumerate(native, 1):
        if record.get("type") != "assistant":
            continue
        message = record.get("message") or {}
        blocks = [b for b in message.get("content") or [] if isinstance(b, dict)]
        uses = [b for b in blocks if b.get("type") == "tool_use"]
        rows.append(
            {
                "native_line": line,
                "timestamp": record.get("timestamp"),
                "session_id": record.get("sessionId"),
                "request_id": record.get("requestId"),
                "message_id": message.get("id"),
                "api_block_index": record.get("apiBlockIndex"),
                "model": message.get("model"),
                "effort": record.get("effort"),
                "per_turn_effort": record.get("perTurnEffort"),
                "stop_reason": message.get("stop_reason"),
                "content_types": [b.get("type") for b in blocks],
                "tool_use": [b.get("name") for b in uses],
                "tool_use_ids": [b.get("id") for b in uses],
                "tool_use_input_sha256": [value_hash(b.get("input")) for b in uses],
                "usage": message.get("usage"),
            }
        )
    return rows

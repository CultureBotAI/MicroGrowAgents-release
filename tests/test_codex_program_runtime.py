"""Codex trial certification requires native identity and joined receipts (#851)."""

from __future__ import annotations

import copy
import json
import sys
import os
import signal
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from codex_runtime import audit_session, make_command, value_hash, execute  # noqa: E402


def trace():
    """Minimal real wire shapes from the synthetic Codex 0.154.0 echo probe."""
    value = {"echo": "probe-731"}
    call = {
        "id": "item_1",
        "type": "mcp_tool_call",
        "server": "evidence",
        "tool": "echo",
        "arguments": {"text": "probe-731"},
    }
    stream = [
        {"type": "thread.started", "thread_id": "thread-1"},
        {"type": "item.started", "item": {**call, "status": "in_progress"}},
        {
            "type": "item.completed",
            "item": {
                **call,
                "status": "completed",
                "error": None,
                "result": {"content": [{"type": "text", "text": json.dumps(value)}]},
            },
        },
        {
            "type": "item.completed",
            "item": {"id": "item_2", "type": "agent_message", "text": '{"ok":true}'},
        },
        {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2}},
    ]
    native = [
        {
            "type": "session_meta",
            "payload": {
                "id": "thread-1",
                "cli_version": "0.154.0",
                "model_provider": "openai",
                "source": "exec",
            },
        },
        {
            "type": "turn_context",
            "payload": {
                "model": "test-model",
                "effort": "high",
                "approval_policy": "never",
                "sandbox_policy": {"type": "read-only"},
            },
        },
        {
            "type": "response_item",
            "payload": {
                "type": "custom_tool_call",
                "call_id": "call-1",
                "name": "exec",
                "input": "text(await tools.mcp__evidence__echo({text:'probe-731'}));",
            },
        },
        {
            "type": "response_item",
            "payload": {"type": "custom_tool_call_output", "call_id": "call-1", "output": []},
        },
        {
            "type": "response_item",
            "payload": {
                "type": "message",
                "role": "assistant",
                "phase": "final_answer",
                "content": [{"type": "output_text", "text": '{"ok":true}'}],
            },
        },
        {
            "type": "token_usage_record",
            "payload": {
                "thread_id": "thread-1",
                "response_id": "response-1",
                "usage": {"input_tokens": 10, "output_tokens": 2},
            },
        },
        {"type": "event_msg", "payload": {"type": "task_complete"}},
    ]
    receipts = [
        {
            "tool": "echo",
            "input_sha256": value_hash(call["arguments"]),
            "output_sha256": value_hash(value),
        }
    ]
    return stream, native, receipts


def audit(parts, arm="L2"):
    return audit_session(
        *parts,
        model="test-model",
        cli_version="0.154.0",
        arm=arm,
        allowed_tools={"echo"},
        answer={"ok": True},
    )


def test_real_wire_shapes_join_and_record_native_model_usage():
    result = audit(trace())
    assert result["errors"] == []
    assert result["thread_id"] == "thread-1"
    assert result["response_ids"] == ["response-1"]
    assert result["evidence_calls"] == 1


@pytest.mark.parametrize(
    "change",
    [
        "model",
        "provider",
        "native_completion",
        "tool_completion",
        "extra_receipt",
        "result",
        "native_join",
        "final",
        "shell",
        "tokens",
    ],
)
def test_missing_or_contradictory_evidence_cannot_certify_a_trial(change):
    parts = copy.deepcopy(trace())
    stream, native, receipts = parts
    if change == "model":
        native[1]["payload"]["model"] = "fallback-model"
    elif change == "provider":
        native[0]["payload"]["model_provider"] = "other-provider"
    elif change == "native_completion":
        native.pop()
    elif change == "tool_completion":
        stream.pop(2)
    elif change == "extra_receipt":
        receipts.append(copy.deepcopy(receipts[0]))
    elif change == "result":
        receipts[0]["output_sha256"] = value_hash({"echo": "different"})
    elif change == "native_join":
        native[3]["payload"]["call_id"] = "unrelated"
    elif change == "final":
        native[4]["payload"]["content"][0]["text"] = '{"ok":false}'
    elif change == "shell":
        native[2]["payload"]["name"] = "exec_command"
    elif change == "tokens":
        native[5]["payload"]["usage"]["output_tokens"] = 9
    assert audit(parts)["errors"]


def test_no_tool_arm_rejects_even_a_fully_joined_evidence_call():
    assert audit(trace(), arm="L1")["errors"]


def test_no_tool_completion_does_not_require_artificial_calls():
    stream, native, _ = trace()
    result = audit(
        (
            [r for r in stream if r.get("item", {}).get("type") != "mcp_tool_call"],
            [
                r
                for r in native
                if r.get("payload", {}).get("type")
                not in {"custom_tool_call", "custom_tool_call_output"}
            ],
            [],
        ),
        arm="L0",
    )
    assert result["errors"] == []


NO_HOST_DIAGNOSTIC = (
    "Code Mode is unavailable because code-mode host is disabled. Code mode will fail "
    "closed; enable `features.code_mode_host` and install `codex-code-mode-host`."
)


def no_tool_startup_trace():
    """Reproduce the disabled-host startup event from the native Sol schema probe."""
    stream, native, _ = trace()
    stream = [r for r in stream if r.get("item", {}).get("type") != "mcp_tool_call"]
    stream[1:1] = [
        {
            "type": "item.completed",
            "item": {"id": "item_0", "type": "error", "message": NO_HOST_DIAGNOSTIC},
        },
        {"type": "turn.started"},
    ]
    native = [
        r
        for r in native
        if r.get("payload", {}).get("type") not in {"custom_tool_call", "custom_tool_call_output"}
    ]
    return stream, native, []


@pytest.mark.parametrize("arm", ["L0", "L1"])
def test_intentionally_disabled_host_startup_diagnostic_is_retained_for_no_tool_arms(arm):
    result = audit(no_tool_startup_trace(), arm=arm)
    assert result["errors"] == []
    assert result["runtime_diagnostics"] == [NO_HOST_DIAGNOSTIC]
    assert result["evidence_calls"] == 0


@pytest.mark.parametrize(
    "change",
    ["different_error", "after_turn", "duplicate", "tool_arm", "missing_start", "native_tool"],
)
def test_disabled_host_exception_cannot_hide_runtime_or_treatment_failures(change):
    parts = no_tool_startup_trace()
    stream, native, _ = parts
    arm = "L0"
    if change == "different_error":
        stream[1]["item"]["message"] = "Code-mode host crashed during execution"
    elif change == "after_turn":
        stream[1], stream[2] = stream[2], stream[1]
    elif change == "duplicate":
        stream.insert(1, copy.deepcopy(stream[1]))
    elif change == "tool_arm":
        arm = "L2"
    elif change == "missing_start":
        stream.pop(2)
    elif change == "native_tool":
        native.insert(2, trace()[1][2])
    assert audit(parts, arm=arm)["errors"]


@pytest.mark.parametrize("arm", ["L0", "L1", "L2", "L3"])
def test_command_is_codex_only_and_ignores_host_settings(tmp_path, arm):
    command = make_command(
        tmp_path, model="test-model", arm=arm, server=["python", "server.py"], tools=["echo"]
    )
    assert command[:2] == ["codex", "exec"]
    assert "--ignore-user-config" in command and "--ignore-rules" in command
    assert 'model_provider="openai"' in command
    assert command[command.index("--sandbox") + 1] == "read-only"
    assert command[command.index("--model") + 1] == "test-model"
    assert "resume" not in command and "--dangerously-bypass-approvals-and-sandbox" not in command
    assert ('mcp_servers.evidence.tools.echo.approval_mode="auto"' in command) == (
        arm in {"L2", "L3"}
    )
    # tmp_path is caller-supplied and may itself contain "claude" (#950); check only what
    # the runtime contributes.
    contributed = [part for part in command if str(tmp_path) not in part]
    assert not any("anthropic" in part.lower() or "claude" in part.lower() for part in contributed)


def test_authorized_specialists_have_scoped_approval_without_false_readonly_annotation(tmp_path):
    command = make_command(
        tmp_path,
        model="test-model",
        arm="L3",
        server=["python", "server.py"],
        tools=["read_evidence", "delegate_specialist"],
    )
    assert 'mcp_servers.evidence.tools.delegate_specialist.approval_mode="approve"' in command
    assert 'mcp_servers.evidence.tools.read_evidence.approval_mode="auto"' in command


def test_root_completion_terminates_an_unfinished_descendant(tmp_path):
    """A coordinator can exit before its server's child; it must not keep spending quota."""
    (tmp_path / "cwd").mkdir()
    pid_file = tmp_path / "descendant.pid"
    ready, heartbeat = tmp_path / "ready", tmp_path / "heartbeat"
    child_script = "import sys,time,pathlib; pathlib.Path(sys.argv[1]).touch(); time.sleep(0.5); pathlib.Path(sys.argv[2]).touch(); time.sleep(120)"
    script = "import subprocess,sys,pathlib,time; p=subprocess.Popen([sys.executable,'-c',sys.argv[2],sys.argv[3],sys.argv[4]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); pathlib.Path(sys.argv[1]).write_text(str(p.pid))\nwhile not pathlib.Path(sys.argv[3]).exists(): time.sleep(0.01)"
    assert (
        execute(
            [sys.executable, "-c", script, str(pid_file), child_script, str(ready), str(heartbeat)],
            "",
            tmp_path,
            5,
        )
        == 0
    )
    pid = int(pid_file.read_text())
    try:
        time.sleep(0.7)
        assert not heartbeat.exists(), "unfinished model/server descendant survived root completion"
    finally:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

"""The outgoing tool surface must match the registered treatment (#859)."""

from __future__ import annotations

import hashlib
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from codex_runtime import make_command  # noqa: E402
from codex_tool_policy import validate_catalog  # noqa: E402
from codex_dispatch_audit import audit_dispatch  # noqa: E402
from tests.test_codex_dispatch_audit import bundle, write_events  # noqa: E402
from tests.test_codex_program_runtime import trace  # noqa: E402


@pytest.mark.parametrize("arm", ["L0", "L1", "L2", "L3"])
def test_new_policy_selects_tool_mode_by_treatment_and_disables_both_native_agent_versions(
    tmp_path, arm
):
    command = make_command(
        tmp_path,
        model="test-model",
        arm=arm,
        server=["python", "server.py"],
        tools=[],
        catalog=tmp_path / "catalog.json",
        registered_surface=True,
    )
    for name in ("multi_agent", "multi_agent_v2", "multi_agent_mode", "code_mode"):
        assert command[command.index(name) - 1] == "--disable"
    assert command[command.index("code_mode_only") - 1] == (
        "--enable" if arm in {"L2", "L3"} else "--disable"
    )


@pytest.mark.parametrize("arm", ["L0", "L1", "L2", "L3"])
@pytest.mark.parametrize("changed", [None, "tool_mode", "multi_agent_version"])
def test_new_catalog_matches_arm_and_removes_native_delegation(tmp_path, arm, changed):
    tool_mode = "code_mode_only" if arm in {"L2", "L3"} else None
    rows = [
        {
            "slug": model,
            "apply_patch_tool_type": None,
            "shell_type": "disabled",
            "experimental_supported_tools": [],
            "tool_mode": tool_mode,
            "multi_agent_version": None,
        }
        for model in ("gpt-6-astra", "gpt-5.6-sol")
    ]
    if changed:
        rows[0][changed] = (
            (None if tool_mode else "code_mode_only") if changed == "tool_mode" else "v2"
        )
    p = tmp_path / "catalog.json"
    p.write_text(json.dumps({"models": rows}))
    checksum = hashlib.sha256(p.read_bytes()).hexdigest()
    if changed:
        with pytest.raises(ValueError, match="catalog"):
            validate_catalog(p, checksum, "gpt-6-astra", policy_id="codex-isolation-v2.2", arm=arm)
    else:
        validate_catalog(p, checksum, "gpt-6-astra", policy_id="codex-isolation-v2.2", arm=arm)


@pytest.mark.parametrize("arm", ["L1", "L2"])
@pytest.mark.parametrize(
    "change", [None, "collaboration", "exec_in_control", "duplicate", "wrong_kind"]
)
def test_outgoing_declarations_are_checked_even_when_unregistered_tools_are_never_called(
    tmp_path, arm, change
):
    base, rows = bundle(tmp_path)
    stream, native, _ = trace()
    if arm == "L1":
        stream = [r for r in stream if r.get("item", {}).get("type") != "mcp_tool_call"]
        native = [
            r
            for r in native
            if r.get("payload", {}).get("type")
            not in {"custom_tool_call", "custom_tool_call_output"}
        ]
        rows = [
            r for r in rows if not r["payload"]["type"].startswith(("code_cell_", "tool_call_"))
        ]
        for index, row in enumerate(rows, 1):
            row["seq"] = index
        write_events(base, rows)
    functions = {
        "type": "namespace",
        "name": "functions",
        "tools": [
            {"type": "custom", "name": "exec"},
            {"type": "function", "name": "wait"},
        ],
    }
    tools = [functions] if arm == "L2" else []
    if change == "collaboration":
        tools.append(
            {
                "type": "namespace",
                "name": "collaboration",
                "tools": [{"type": "function", "name": "spawn_agent"}],
            }
        )
    elif change == "exec_in_control":
        tools.append(functions)
    elif change == "duplicate":
        tools += [functions, functions]
    elif change == "wrong_kind":
        tools.append({"type": "function", "name": "exec"})
    request = base / rows[0]["payload"]["request_payload"]["path"]
    request.write_text(
        json.dumps(
            {
                "model": "test-model",
                "input": [{"type": "additional_tools", "role": "developer", "tools": tools}],
            }
        )
    )
    result = audit_dispatch(
        tmp_path, stream, native, model="test-model", arm=arm, enforce_surface=True
    )
    assert bool(result["errors"]) == (change is not None)


@pytest.mark.parametrize(
    "change", [None, "unknown_parent", "extra_tools", "empty_replacement", "missing_full_tools"]
)
def test_incremental_requests_inherit_only_a_locally_audited_response(tmp_path, change):
    base, rows = bundle(tmp_path)
    stream, native, _ = trace()
    declared = [
        {
            "type": "namespace",
            "name": "functions",
            "tools": [
                {"type": "custom", "name": "exec"},
                {"type": "function", "name": "wait"},
            ],
        }
    ]
    request = {
        "model": "test-model",
        "input": [
            {"type": "additional_tools", "role": "developer", "tools": declared},
        ],
    }
    (base / rows[0]["payload"]["request_payload"]["path"]).write_text(json.dumps(request))
    delta = {"model": "test-model", "previous_response_id": "response-1", "input": []}
    if change == "unknown_parent":
        delta["previous_response_id"] = "unrecorded-response"
    elif change == "extra_tools":
        delta["input"] = request["input"]
    elif change == "empty_replacement":
        delta["input"] = [{"type": "additional_tools", "role": "developer", "tools": []}]
    elif change == "missing_full_tools":
        del delta["previous_response_id"]
    p = base / "payloads/delta.json"
    p.write_text(json.dumps(delta))
    start, end = copy.deepcopy(rows[:2])
    start["payload"].update(
        inference_call_id="inf-2", request_payload={"path": "payloads/delta.json"}
    )
    end["payload"].update(inference_call_id="inf-2", response_id="response-2")
    rows[-3:-3] = [start, end]
    for index, row in enumerate(rows, 1):
        row["seq"] = index
    write_events(base, rows)
    usage = copy.deepcopy(next(r for r in native if r["type"] == "token_usage_record"))
    usage["payload"]["response_id"] = "response-2"
    native.append(usage)
    result = audit_dispatch(
        tmp_path, stream, native, model="test-model", arm="L2", enforce_surface=True
    )
    assert bool(result["errors"]) == (change is not None)

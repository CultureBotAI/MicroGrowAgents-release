"""No experimental call may precede a clean preregistration or escape its arm (#728)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from run_program import (  # noqa: E402
    check_frozen_protocol,
    classify_result,
    make_command,
    trial_plan,
    trial_blocker,
    audit_tool_coverage,
)


def test_a_success_subtype_with_service_error_is_not_a_completed_experiment():
    value = {
        "type": "result",
        "subtype": "success",
        "is_error": True,
        "result": "You've hit your session limit",
        "modelUsage": {},
    }
    assert classify_result(value) == "BLOCKED_SERVICE"
    assert (
        classify_result({"type": "result", "subtype": "error_max_budget_usd", "is_error": True})
        == "BUDGET_EXHAUSTED"
    )


def test_frozen_protocol_requires_tag_and_detects_worktree_drift(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    path = tmp_path / "rules.txt"
    path.write_text("original rules\n")
    inventory = tmp_path / "protocol_manifest.json"
    inventory.write_text(
        json.dumps(
            {
                "files": [
                    {"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                ]
            }
        )
    )
    with pytest.raises(ValueError, match="tag"):
        check_frozen_protocol(tmp_path, inventory, "agentic-prereg-v1")
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "rules.txt", "protocol_manifest.json"], check=True
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.name=fixture",
            "-c",
            "user.email=fixture@example.org",
            "commit",
            "-qm",
            "freeze fixture",
        ],
        check=True,
    )
    subprocess.run(["git", "-C", str(tmp_path), "tag", "agentic-prereg-v1"], check=True)
    assert check_frozen_protocol(tmp_path, inventory, "agentic-prereg-v1")
    path.write_text("changed after freeze\n")
    with pytest.raises(ValueError, match="drift"):
        check_frozen_protocol(tmp_path, inventory, "agentic-prereg-v1")


@pytest.mark.parametrize("arm", ["L0", "L1", "L2", "L3"])
def test_launcher_removes_host_configuration_and_general_file_tools(tmp_path, arm):
    config = {
        "models": {"primary": "pinned-model"},
        "execution": {"max_budget_usd_per_session": 5},
        "sampling": {"effort": "high"},
    }
    (tmp_path / "schema.json").write_text('{"type":"object"}')
    (tmp_path / "agents.json").write_text("{}")
    command = make_command(config, tmp_path, arm, "primary", "00000000-0000-4000-8000-000000000001")
    assert "--restricted" in command and "--strict-mcp-config" in command
    assert command[command.index("--setting-sources") + 1] == ""
    assert command[command.index("--tools") + 1] == ("Agent" if arm == "L3" else "")
    assert "--resume" not in command and "--continue" not in command
    assert "bypassPermissions" not in command
    assert (
        "StructuredOutput"
        in command[command.index("--allowed-tools") + 1 : command.index("--permission-mode")]
    )


def test_missing_completion_hook_cannot_certify_a_tool_trace():
    assert audit_tool_coverage([{"tool_use": ["mcp__evidence__read_evidence"]}], [])
    calls = [
        {
            "tool_use": ["mcp__evidence__read_evidence"],
            "tool_use_ids": ["call-a"],
            "tool_use_input_sha256": ["sha-a"],
        }
    ]
    hooks = [{"tool_use_id": "call-a", "event": "PreToolUse", "input_sha256": "sha-a"}]
    assert audit_tool_coverage(calls, hooks)
    hooks.append(
        {
            "tool_use_id": "call-a",
            "event": "PostToolUse",
            "input_sha256": "sha-a",
            "output_sha256": "sha-out",
        }
    )
    assert audit_tool_coverage(calls, hooks) == []
    hooks[1]["tool_use_id"] = "different-call-with-same-input"
    assert audit_tool_coverage(calls, hooks)


def test_historical_inventory_includes_two_models_and_preserves_prompt_fidelity():
    config = {
        "models": {"primary": "a", "secondary": "b"},
        "paths": {"historical_activities": "provenance/prereg/historical_activities_v1.json"},
        "sampling": {
            "runs_per_activity_primary": 5,
            "runs_per_activity_secondary": 5,
            "run_order_seed": 731,
        },
    }
    trials = trial_plan(config, "historical")
    assert len(trials) == 50
    assert sum(trial["requires_reconstruction_acceptance"] for trial in trials) == 30
    assert all(trial["arm"] == "L2" for trial in trials)


def test_canary_cannot_be_bypassed_and_invalid_outputs_have_only_one_retry():
    trial = {"phase": "ladder", "arm": "L2", "model_group": "primary", "replicate": 1}
    assert "canary" in trial_blocker(trial, [], 1, False)
    canary = {**trial, "replicate": 0, "status": "VALID"}
    assert trial_blocker(trial, [canary], 1, False) is None
    failed = {**trial, "status": "INVALID_OUTPUT"}
    assert trial_blocker(trial, [canary, failed], 1, False) is None
    assert "retry" in trial_blocker(trial, [canary, failed, failed], 1, False)
    assert "reconstruction" in trial_blocker(
        {**trial, "requires_reconstruction_acceptance": True}, [canary], 1, False
    )
    assert "organization" in trial_blocker({**trial, "arm": "L3", "replicate": 0}, [], 1, False)

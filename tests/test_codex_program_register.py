"""The Codex register must remain separate and enforce L3 completions (#851)."""

from __future__ import annotations

import json
import sys
import subprocess
from pathlib import Path

import pytest
from microgrowagents.analysis.agentic_evidence import digest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from run_codex_program import audit_children, certify_answer, require_config_member  # noqa: E402
from tests.test_codex_program_runtime import trace  # noqa: E402


def test_three_role_names_without_child_native_evidence_are_insufficient(tmp_path):
    for role in ("evidence-specialist", "genome-specialist", "audit-specialist"):
        child = tmp_path / "children" / role
        child.mkdir(parents=True)
        (child / "record.json").write_text(json.dumps({"status": "VALID", "thread_id": role}))
    assert audit_children(tmp_path, {"arm": "L3", "model": "test-model", "cli_version": "0.154.0"})


def test_non_l3_rejects_any_retained_child_session(tmp_path):
    (tmp_path / "children" / "unexpected").mkdir(parents=True)
    assert audit_children(tmp_path, {"arm": "L2"})


def test_trace_failure_takes_precedence_over_retryable_schema_failure(tmp_path):
    stream, native, receipts = trace()
    for event in stream:
        if event.get("item", {}).get("type") == "mcp_tool_call":
            event["item"]["tool"] = "read_evidence"
    receipts[0]["tool"] = "read_evidence"
    native[1]["payload"]["model"] = "fallback-model"
    for name, rows in [
        ("stream.jsonl", stream),
        ("native.jsonl", native),
        ("server_tool_calls.jsonl", receipts),
    ]:
        (tmp_path / name).write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (tmp_path / "answer.json").write_text('{"ok":true}')
    runtime = {"model": "test-model", "cli_version": "0.154.0", "arm": "L2"}
    result = certify_answer(tmp_path, runtime, {"type": "object", "required": ["missing"]})
    assert result["status"] == "INVALID_TRACE"
    assert any("model" in error for error in result["trace_errors"])
    native[1]["payload"]["model"] = "test-model"
    (tmp_path / "native.jsonl").write_text("\n".join(json.dumps(r) for r in native) + "\n")
    result = certify_answer(tmp_path, runtime, {"type": "object", "required": ["missing"]})
    assert result["status"] == "INVALID_OUTPUT" and not result["trace_errors"]


def test_scorer_accepts_an_explicit_cohort_configuration():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/prereg/score_program.py"), "--help"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "--config" in result.stdout


def test_unlisted_or_modified_configuration_cannot_borrow_a_frozen_inventory(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text("harness: Codex CLI\n")
    inventory = tmp_path / "inventory.json"
    inventory.write_text(json.dumps({"files": [{"path": config.name, "sha256": digest(config)}]}))
    require_config_member(tmp_path, inventory, config)
    extra = tmp_path / "outside.yaml"
    extra.write_text(config.read_text())
    with pytest.raises(ValueError, match="configuration"):
        require_config_member(tmp_path, inventory, extra)
    config.write_text("harness: changed\n")
    with pytest.raises(ValueError, match="configuration"):
        require_config_member(tmp_path, inventory, config)

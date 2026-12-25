"""A prospective specialist cannot add roles or reset the call budget (#851)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from microgrowagents.analysis.agentic_evidence import freeze_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from codex_evidence_server import CodexEvidence, ROLES  # noqa: E402


def fixture(tmp_path, arm="L3"):
    source = tmp_path / "table.csv"
    source.write_text("key,value\nexample,1\n")
    bundle = tmp_path / "evidence"
    freeze_files({"table.csv": source}, bundle)
    work = tmp_path / "work"
    work.mkdir()
    return {
        "bundle": str(bundle),
        "work": str(work),
        "arm": arm,
        "max_calls": 1,
        "budget_path": str(tmp_path / "budget.txt"),
        "historical": False,
        "allow_drift": False,
        "model": "test-model",
    }


def test_unregistered_and_premature_audit_delegations_fail_before_model_call(tmp_path):
    server = CodexEvidence(fixture(tmp_path))
    with pytest.raises(ValueError, match="role"):
        server.call("delegate_specialist", {"role": "fourth", "task": "test"})
    with pytest.raises(ValueError, match="completed"):
        server.call("delegate_specialist", {"role": "audit-specialist", "task": "test"})
    assert not list((tmp_path / "work").rglob("command.json"))


def test_evidence_budget_is_shared_and_non_l3_has_no_delegate(tmp_path):
    config = fixture(tmp_path, "L2")
    parent, child = CodexEvidence(config), CodexEvidence(config)
    assert "delegate_specialist" not in {name for name, _, _ in parent.definitions}
    parent.call("list_evidence", {})
    with pytest.raises(ValueError, match="budget"):
        child.call("read_evidence", {"file": "table.csv"})
    with pytest.raises(ValueError, match="L3"):
        parent.call("delegate_specialist", {"role": ROLES[0], "task": "test"})


def test_stdio_annotations_and_result_receipt_are_complete(tmp_path):
    config = fixture(tmp_path, "L2")
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "read_evidence", "arguments": {"file": "table.csv"}},
        },
    ]
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/prereg/codex_evidence_server.py"),
            "--config",
            str(path),
        ],
        input="\n".join(json.dumps(r) for r in requests) + "\n",
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    replies = [json.loads(line) for line in result.stdout.splitlines()]
    assert all(t["annotations"]["readOnlyHint"] for t in replies[0]["result"]["tools"])
    assert "example,1" in json.loads(replies[1]["result"]["content"][0]["text"])["text"]
    receipt = json.loads((tmp_path / "work/server_tool_calls.jsonl").read_text())
    assert receipt["rpc_id"] == 2 and not receipt["failed"]
    assert len(receipt["input_sha256"]) == len(receipt["output_sha256"]) == 64

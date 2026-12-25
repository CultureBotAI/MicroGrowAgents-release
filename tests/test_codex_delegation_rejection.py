"""A rejected oversized task is not a fourth specialist execution (#887)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from codex_runtime import value_hash  # noqa: E402
from run_codex_program import audit_children, audit_work, certify_answer  # noqa: E402
from tests.test_codex_program_runtime import trace  # noqa: E402

ROLES = ("evidence-specialist", "genome-specialist", "audit-specialist")
ERROR = {"status": "ERROR", "reason": "specialist task outside registered bounds"}


def write(path, value):
    path.write_text(json.dumps(value) + "\n")


def write_rows(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


@pytest.fixture
def rejected_task(tmp_path):
    """Retain three minimal real native completions and one pre-launch error."""
    stream, receipts = [], []
    for index, role in enumerate(ROLES):
        child = tmp_path / "children" / role
        child.mkdir(parents=True)
        child_stream, native, _ = trace()
        child_stream = [r for r in child_stream if r.get("item", {}).get("type") != "mcp_tool_call"]
        native = [
            r
            for r in native
            if r.get("payload", {}).get("type")
            not in {"custom_tool_call", "custom_tool_call_output"}
        ]
        child_stream[0]["thread_id"] = role
        native[0]["payload"]["id"] = role
        native[0]["timestamp"] = f"2026-09-14T00:0{index * 2}:00.001Z"
        for row in native:
            if row.get("type") == "token_usage_record":
                row["payload"].update(thread_id=role, response_id=role + "-response")
        record = {
            "status": "VALID",
            "thread_id": role,
            "started_at": f"2026-09-14T00:0{index * 2}:00Z",
            "ended_at": f"2026-09-14T00:0{index * 2 + 1}:00Z",
        }
        write(child / "record.json", record)
        write(child / "answer.json", {"ok": True})
        write_rows(child / "stream.jsonl", child_stream)
        write_rows(child / "native.jsonl", native)
        args = {"role": role, "task": "Review the supplied draft."}
        result = {"role": role, "thread_id": role, "status": "VALID", "answer": {"ok": True}}
        item = {
            "id": role,
            "type": "mcp_tool_call",
            "server": "evidence",
            "tool": "delegate_specialist",
            "arguments": args,
        }
        stream.extend(
            [
                {"type": "item.started", "item": {**item, "status": "in_progress"}},
                {
                    "type": "item.completed",
                    "item": {
                        **item,
                        "status": "completed",
                        "error": None,
                        "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
                    },
                },
            ]
        )
        receipts.append(
            {
                "rpc_id": index + 1,
                "tool": "delegate_specialist",
                "failed": False,
                "timestamp": record["ended_at"],
                "input_sha256": value_hash(args),
                "output_sha256": value_hash(result),
            }
        )
    args = {"role": "audit-specialist", "task": "x" * 30001}
    rejected = {
        "id": "rejected",
        "type": "mcp_tool_call",
        "server": "evidence",
        "tool": "delegate_specialist",
        "arguments": args,
    }
    stream[4:4] = [
        {"type": "item.started", "item": {**rejected, "status": "in_progress"}},
        {
            "type": "item.completed",
            "item": {
                **rejected,
                "status": "failed",
                "error": None,
                "result": {"content": [{"type": "text", "text": json.dumps(ERROR)}]},
            },
        },
    ]
    receipts.insert(
        2,
        {
            "rpc_id": 4,
            "tool": "delegate_specialist",
            "failed": True,
            "timestamp": "2026-09-14T00:03:01Z",
            "input_sha256": value_hash(args),
            "output_sha256": value_hash(ERROR),
        },
    )
    write_rows(tmp_path / "stream.jsonl", stream)
    write_rows(tmp_path / "server_tool_calls.jsonl", receipts)
    runtime = {"arm": "L3", "model": "test-model", "cli_version": "0.154.0"}
    return tmp_path, runtime, stream, receipts


def test_prelaunch_rejection_preserves_exactly_three_valid_specialists(rejected_task):
    work, runtime, _, _ = rejected_task
    for role in ROLES:
        assert audit_work(work / "children" / role, {**runtime, "arm": "L2"})["errors"] == []
    assert audit_children(work, runtime) == []


@pytest.mark.parametrize(
    "change",
    [
        "bounded_task",
        "unregistered_role",
        "extra_argument",
        "wrong_error",
        "error_payload",
        "missing_receipt",
        "wrong_input_hash",
        "wrong_output_hash",
        "wrong_failed_flag",
        "ambiguous_receipt",
        "missing_start",
        "different_start",
        "duplicate_completion",
        "child_already_started",
        "native_already_started",
        "missing_native_timestamp",
        "wrong_completion_status",
        "missing_child",
        "invalid_child",
        "duplicate_child_identity",
        "missing_successful_delivery",
        "extra_successful_delivery",
        "audit_not_last",
    ],
)
def test_rejection_requires_proof_and_does_not_relax_child_requirements(rejected_task, change):
    work, runtime, stream, receipts = rejected_task
    start, completed = stream[4]["item"], stream[5]["item"]
    child = work / "children/audit-specialist"
    if change == "bounded_task":
        completed["arguments"]["task"] = "x" * 30000
    elif change == "unregistered_role":
        completed["arguments"]["role"] = "fourth"
    elif change == "extra_argument":
        completed["arguments"]["extra"] = True
    elif change in {"wrong_error", "error_payload"}:
        value = (
            {**ERROR, "reason": "another error"}
            if change == "wrong_error"
            else {**ERROR, "answer": "partial"}
        )
        completed["result"]["content"][0]["text"] = json.dumps(value)
    elif change == "missing_receipt":
        receipts.pop(2)
    elif change in {"wrong_input_hash", "wrong_output_hash"}:
        receipts[2]["input_sha256" if change == "wrong_input_hash" else "output_sha256"] = "0" * 64
    elif change == "wrong_failed_flag":
        receipts[2]["failed"] = False
    elif change == "ambiguous_receipt":
        receipts.append(copy.deepcopy(receipts[2]))
    elif change == "missing_start":
        stream.pop(4)
    elif change == "different_start":
        start["arguments"] = {"role": "audit-specialist", "task": "another request"}
    elif change == "duplicate_completion":
        stream.insert(6, copy.deepcopy(stream[5]))
    elif change == "child_already_started":
        record = json.loads((child / "record.json").read_text())
        record["started_at"] = "2026-09-14T00:02:59Z"
        write(child / "record.json", record)
    elif change in {"native_already_started", "missing_native_timestamp"}:
        native = [json.loads(line) for line in (child / "native.jsonl").read_text().splitlines()]
        if change == "native_already_started":
            native[0]["timestamp"] = "2026-09-14T00:02:59Z"
        else:
            del native[0]["timestamp"]
        write_rows(child / "native.jsonl", native)
    elif change == "wrong_completion_status":
        completed["status"] = "completed"
    elif change == "missing_child":
        (child / "native.jsonl").unlink()
    elif change in {"invalid_child", "duplicate_child_identity"}:
        record = json.loads((child / "record.json").read_text())
        record["status" if change == "invalid_child" else "thread_id"] = (
            "INVALID_TRACE" if change == "invalid_child" else ROLES[0]
        )
        write(child / "record.json", record)
    elif change == "missing_successful_delivery":
        stream.pop()
    elif change == "extra_successful_delivery":
        stream.extend(copy.deepcopy(stream[-2:]))
    elif change == "audit_not_last":
        stream = stream[2:] + stream[:2]
    write_rows(work / "stream.jsonl", stream)
    write_rows(work / "server_tool_calls.jsonl", receipts)
    assert audit_children(work, runtime)


def test_server_rejects_oversized_task_before_creating_a_child(tmp_path):
    from codex_evidence_server import CodexEvidence
    from tests.test_codex_evidence_server import fixture

    config = fixture(tmp_path)
    server = CodexEvidence(config)
    with pytest.raises(ValueError, match="specialist task outside registered bounds"):
        server.call("delegate_specialist", {"role": "audit-specialist", "task": "x" * 30001})
    assert not (Path(config["work"]) / "children").exists()


@pytest.mark.parametrize(
    "change", ["failed_delivery", "contradictory_receipt", "premature_receipt", "duplicate_rpc"]
)
def test_successful_child_delivery_requires_consistent_transport_receipt(rejected_task, change):
    work, runtime, stream, receipts = rejected_task
    if change == "failed_delivery":
        stream[1]["item"]["status"] = "failed"
    elif change == "contradictory_receipt":
        receipts[0]["failed"] = True
    elif change == "premature_receipt":
        receipts[0]["timestamp"] = "2026-09-14T00:00:30Z"
    elif change == "duplicate_rpc":
        receipts[2]["rpc_id"] = receipts[0]["rpc_id"]
    write_rows(work / "stream.jsonl", stream)
    write_rows(work / "server_tool_calls.jsonl", receipts)
    assert audit_children(work, runtime)


def test_audit_launch_must_follow_both_prerequisite_completions(rejected_task):
    work, runtime, _, receipts = rejected_task
    child = work / "children/genome-specialist/record.json"
    record = json.loads(child.read_text())
    record["ended_at"] = "2026-09-14T00:04:30Z"
    receipts[1]["timestamp"] = record["ended_at"]
    write(child, record)
    write_rows(work / "server_tool_calls.jsonl", receipts)
    assert audit_children(work, runtime)


def test_non_l3_certification_keeps_prior_pinned_witness_shape(rejected_task):
    work, runtime, _, _ = rejected_task
    result = certify_answer(
        work / "children/evidence-specialist", {**runtime, "arm": "L2"}, {"type": "object"}
    )
    assert result["status"] == "VALID"
    assert "delegation_argument_rejections" not in result

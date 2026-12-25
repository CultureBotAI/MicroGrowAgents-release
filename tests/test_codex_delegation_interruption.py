"""The host audit gate must be proved; a missing specialist alone is insufficient (#882)."""

from __future__ import annotations

import copy
import json

import pytest

from tests.test_codex_provenance_registration import write_json


@pytest.fixture
def interrupted_delegation(tmp_path):
    from codex_runtime import value_hash

    work = tmp_path / "session"
    work.mkdir()
    runtime = {"arm": "L3", "model": "test-model", "historical": False, "deadline": 1767226800.0}
    run = {
        "run_id": "interrupted",
        "trial_key": "fault:L3:primary:invented::0",
        "phase": "fault",
        "arm": "L3",
        "model": "test-model",
        "status": "INVALID_TRACE",
        "exit_code": 0,
        "trace_errors": ["L3 requires exactly the three registered child directories"],
        "started_at": "2026-01-01T00:00:00+00:00",
        "ended_at": "2026-01-01T00:05:00+00:00",
    }
    stream, receipts = [], []
    for index, role in enumerate(("evidence-specialist", "genome-specialist", "audit-specialist")):
        args = {"role": role, "task": "Invented bounded delegation"}
        if index < 2:
            record = {
                "status": "VALID" if index == 0 else "INVALID_TRACE",
                "thread_id": role + "-thread",
                "exit_code": 0,
                "trace_errors": []
                if index == 0
                else [
                    "dispatch inference did not complete",
                    "dispatch inference coverage is incomplete",
                ],
                "started_at": f"2026-01-01T00:0{index + 1}:00+00:00",
                "ended_at": f"2026-01-01T00:0{index + 2}:00+00:00",
            }
            child = work / "children" / role
            write_json(child / "record.json", record)
            write_json(child / "runtime.json", {**runtime, "arm": "L2"})
            write_json(
                child / "answer.json", {"report": "synthetic", "sources": [], "uncertainties": []}
            )
            result = {
                "role": role,
                "thread_id": record["thread_id"],
                "status": record["status"],
                "trace_errors": record["trace_errors"],
                "answer": json.loads((child / "answer.json").read_text()) if index == 0 else None,
            }
        else:
            result = {
                "status": "ERROR",
                "reason": "evidence and genome specialists must have completed successfully",
            }
        stream.append(
            {
                "type": "item.completed",
                "item": {
                    "id": "item-" + str(index),
                    "type": "mcp_tool_call",
                    "server": "evidence",
                    "tool": "delegate_specialist",
                    "arguments": args,
                    "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
                },
            }
        )
        receipts.append(
            {
                "rpc_id": index + 2,
                "tool": "delegate_specialist",
                "failed": index == 2,
                "input_sha256": value_hash(args),
                "output_sha256": value_hash(result),
                "timestamp": f"2026-01-01T00:0{index + 2}:01+00:00",
            }
        )
    return work, run, runtime, stream, receipts


@pytest.mark.parametrize(
    "change",
    [
        None,
        "missing_call",
        "wrong_order",
        "third_succeeded",
        "wrong_error",
        "changed_hash",
        "wrong_failed_flag",
        "extra_receipt",
        "duplicate_rpc",
        "extra_child",
        "genome_valid",
        "genome_other_failure",
        "late_gate",
        "changed_model",
        "changed_deadline",
        "same_child_identity",
        "different_parent_status",
        "different_phase",
    ],
)
def test_only_the_joined_audit_gate_interruption_is_a_replacement_candidate(
    interrupted_delegation, change
):
    from codex_delegation_audit import delegation_witness

    work, run, runtime, stream, receipts = interrupted_delegation
    child = work / "children/genome-specialist"
    if change == "missing_call":
        stream.pop()
    elif change == "wrong_order":
        stream[0], stream[1] = stream[1], stream[0]
    elif change in {"third_succeeded", "wrong_error"}:
        value = json.loads(stream[-1]["item"]["result"]["content"][0]["text"])
        value["status" if change == "third_succeeded" else "reason"] = "different"
        stream[-1]["item"]["result"]["content"][0]["text"] = json.dumps(value)
    elif change == "changed_hash":
        receipts[-1]["output_sha256"] = "0" * 64
    elif change == "wrong_failed_flag":
        receipts[-1]["failed"] = False
    elif change == "extra_receipt":
        receipts.append(copy.deepcopy(receipts[-1]))
    elif change == "duplicate_rpc":
        receipts[-1]["rpc_id"] = receipts[0]["rpc_id"]
    elif change == "extra_child":
        (work / "children/audit-specialist").mkdir()
    elif change in {"genome_valid", "genome_other_failure", "same_child_identity"}:
        record = json.loads((child / "record.json").read_text())
        if change == "genome_valid":
            record["status"] = "VALID"
        elif change == "genome_other_failure":
            record["trace_errors"] = ["different failure"]
        else:
            record["thread_id"] = "evidence-specialist-thread"
        write_json(child / "record.json", record)
    elif change == "late_gate":
        receipts[-1]["timestamp"] = "2026-01-01T00:21:00+00:00"
    elif change in {"changed_model", "changed_deadline"}:
        value = json.loads((child / "runtime.json").read_text())
        value["model" if change == "changed_model" else "deadline"] = (
            "foreign" if change == "changed_model" else 0
        )
        write_json(child / "runtime.json", value)
    elif change == "different_parent_status":
        run["status"] = "VALID"
    elif change == "different_phase":
        run["phase"] = "ladder"
    for name, values in (("stream.jsonl", stream), ("server_tool_calls.jsonl", receipts)):
        (work / name).write_text("".join(json.dumps(row) + "\n" for row in values))
    if change is None:
        result = delegation_witness(work, run, runtime)
        assert result["run_id"] == run["run_id"]
        assert result["gate_receipt"] == receipts[-1]
        assert result["child_statuses"] == {
            "evidence-specialist": "VALID",
            "genome-specialist": "INVALID_TRACE",
        }
    else:
        with pytest.raises(ValueError, match="delegation interruption"):
            delegation_witness(work, run, runtime)


def test_two_replacement_exceptions_remain_independent_and_each_allows_only_one_attempt():
    from codex_infrastructure_audit import replacement_context, verify_replacement_records
    from run_program import _trial_key

    old = {
        "phase": "historical",
        "arm": "L2",
        "model_group": "primary",
        "activity": "old",
        "replicate": 0,
    }
    new = {"phase": "fault", "arm": "L3", "model_group": "primary", "case": "new", "replicate": 3}
    originals, entries = [], []
    for index, trial in enumerate((old, new)):
        authorization = {
            "run_id": f"original-{index}",
            "trial_key": _trial_key(trial),
            "registration": f"amendment-{index}",
        }
        originals.append(
            {
                **trial,
                **authorization,
                "status": "INVALID_TRACE",
                "infrastructure_retry": authorization,
            }
        )
        entries.append(authorization)

    def replacement(index, status):
        return {
            **(old if index == 0 else new),
            "trial_key": entries[index]["trial_key"],
            "run_id": f"replacement-{index}",
            "status": status,
            "infrastructure_retry": None,
            "infrastructure_replacement": {
                "source_run_id": entries[index]["run_id"],
                "registration": entries[index]["registration"],
            },
        }

    rows = [originals[0], replacement(0, "VALID"), originals[1]]
    verify_replacement_records(rows, entries)
    assert replacement_context(old, rows) == (rows, None)
    eligible, authorization = replacement_context(new, rows)
    assert eligible == rows[:2] and authorization == entries[1]
    rows.append(replacement(1, "INVALID_OUTPUT"))
    verify_replacement_records(rows, entries)
    assert replacement_context(new, rows) == (rows, None)
    with pytest.raises(ValueError, match="single attempt"):
        verify_replacement_records([*rows, {**replacement(1, "VALID"), "run_id": "extra"}], entries)


def test_unregistered_interruption_kind_is_rejected_before_reading_artifacts(tmp_path):
    from codex_infrastructure_audit import authorize_interruption

    with pytest.raises(ValueError, match="unregistered infrastructure interruption kind"):
        authorize_interruption(tmp_path, {}, {}, {"kind": "unregistered"})

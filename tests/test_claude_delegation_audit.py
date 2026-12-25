"""Host-mediated L3 delegation for the Claude cohorts, exercised only with a fake CLI.

The coordinator's three specialists are fresh same-model L2 ``claude -p`` sessions
launched by the evidence server. ``claude_delegation_audit`` ports the Codex
``audit_children``/``verify_delegation_delivery`` rules: exactly the three role
directories, each re-certified as a VALID child, three distinct host-assigned session
ids, no nested children, one matching server receipt per delivery, audit last, and
every completion delivered to the parent. Only an out-of-bounds task rejected before
its later child launch is counted separately; any other host rejection invalidates
the coordinator, as in the Codex cohorts. No model is called.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_delegation_audit as delegation  # noqa: E402
import run_claude_program as launcher  # noqa: E402
from claude_fake_cli import write_fake_cli  # noqa: E402

PREREG = ROOT / "provenance/prereg"
LADDER = PREREG / "agentic_prereg_claude_units_v1.yaml"
COMMIT = "0" * 40
ROLES = ["evidence-specialist", "genome-specialist", "audit-specialist"]


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def delegate(role: str, task: str = "invented") -> list:
    return ["delegate_specialist", {"role": role, "task": task}]


def l3(tmp_path: Path, root_calls: list, child: dict | None = None) -> tuple[dict, Path]:
    config = load(LADDER)
    trial = next(t for t in launcher.sequenced_plan(config, "all")
                 if t["arm"] == "L3" and t["model_group"] == "primary" and t["replicate"] == 0)
    scenario = {"root": {"calls": root_calls},
                "child": child or {"calls": [["list_evidence", {}]]}}
    fake = write_fake_cli(tmp_path / "bin", scenario)
    record = launcher.run_one(config, trial, COMMIT, root=tmp_path / "root",
                              executable=fake, config_dir=tmp_path / "profile")
    return record, tmp_path / "root" / record["work_path"]


def audit(work: Path, record: dict) -> delegation.ChildAudit:
    return delegation.audit_children(
        work, json.loads((work / "runtime.json").read_text()), launcher.load_policy(),
        record["session_id"], certify=launcher.certify,
    )


@pytest.fixture
def valid_l3(tmp_path):
    record, work = l3(tmp_path, [delegate(r) for r in ROLES])
    assert record["status"] == "VALID", record.get("trace_errors")
    return record, work


def test_three_children_are_valid_distinct_and_delivered(valid_l3):
    record, work = valid_l3
    statuses = {role: "VALID" for role in ROLES}
    assert audit(work, record) == ([], 0, [], [], [], statuses, [])
    children = {r: json.loads((work / "children" / r / "record.json").read_text())
                for r in ROLES}
    assert [c["status"] for c in children.values()] == ["VALID"] * 3
    assert len({c["session_id"] for c in children.values()} | {record["session_id"]}) == 4
    assert record["delegation_argument_rejections"] == 0
    rows = launcher.validated_runs(work.parents[3], load(LADDER), [record], COMMIT)
    assert [row["status"] for row in rows] == ["VALID"]


def test_launcher_uses_the_ported_delegation_audit():
    assert launcher.audit_children is delegation.audit_children


def test_children_receive_the_registered_child_treatment(valid_l3):
    """system = system_v1 + newline + role prompt; prompt = root + delegation; L2 schema."""
    from claude_evidence_server import CHILD_SCHEMA

    record, work = valid_l3
    agents = json.loads((PREREG / "agents_v1.json").read_text())
    base = (PREREG / "prompts/system_v1.txt").read_text()
    parent = json.loads((work / "runtime.json").read_text())
    for role in ROLES:
        child = work / "children" / role
        assert (child / "system.txt").read_text() == base + "\n" + agents[role]["prompt"]
        assert (child / "input.txt").read_text() == (
            (work / "input.txt").read_text() + "\n\nCoordinator delegation:\n" + "invented"
        )
        assert json.loads((child / "schema.json").read_text()) == CHILD_SCHEMA
        runtime = json.loads((child / "runtime.json").read_text())
        assert runtime == {**parent, "work": str(child), "arm": "L2"}
        tools = json.loads((child / "stream.jsonl").read_text().splitlines()[0])["tools"]
        assert "mcp__evidence__delegate_specialist" not in tools


def test_wrong_role_count_is_invalid(tmp_path):
    record, work = l3(tmp_path, [delegate(ROLES[0]), delegate(ROLES[1])])
    assert record["status"] == "INVALID_TRACE"
    assert any("three registered child directories" in e for e in record["trace_errors"])


def test_an_extra_child_directory_is_invalid(valid_l3):
    record, work = valid_l3
    (work / "children" / "invented-specialist").mkdir()
    errors, *_ = audit(work, record)
    assert errors == ["L3 requires exactly the three registered child directories"]


def test_a_nested_child_is_invalid(valid_l3):
    record, work = valid_l3
    (work / "children" / ROLES[0] / "children").mkdir()
    assert any("nested delegation" in v for v in audit(work, record).violations)  # #1361


def test_a_missing_delivery_receipt_is_invalid(valid_l3):
    record, work = valid_l3
    path = work / "server_tool_calls.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    del rows[next(i for i, r in enumerate(rows) if r["tool"] == "delegate_specialist")]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    errors, *_ = audit(work, record)
    assert any("receipt" in e for e in errors)


def test_an_orphan_delegation_receipt_is_invalid(valid_l3):
    record, work = valid_l3
    path = work / "server_tool_calls.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    extra = {**next(r for r in rows if r["tool"] == "delegate_specialist"),
             "rpc_id": 999, "input_sha256": "0" * 64}
    path.write_text(path.read_text() + json.dumps(extra) + "\n")
    errors, *_ = audit(work, record)
    assert any("receipt" in e for e in errors)


def test_duplicate_receipt_rpc_identities_are_invalid(valid_l3):
    record, work = valid_l3
    path = work / "server_tool_calls.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[1]["rpc_id"] = rows[0]["rpc_id"]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    errors, *_ = audit(work, record)
    assert any("RPC identities" in e for e in errors)


def test_audit_requested_before_evidence_and_genome_is_invalid(tmp_path):
    """As in the Codex cohorts, a host prerequisite rejection is not a counted rejection."""
    record, work = l3(tmp_path, [delegate(ROLES[2]), *map(delegate, ROLES)])
    assert record["status"] == "INVALID_TRACE"
    assert any("specialist delivery" in e for e in record["trace_errors"])
    assert record["delegation_argument_rejections"] == 0


def test_audit_child_started_before_its_prerequisites_ended_is_invalid(valid_l3):
    record, work = valid_l3
    genome = json.loads((work / "children" / ROLES[1] / "record.json").read_text())
    path = work / "children" / ROLES[2] / "record.json"
    audit_record = json.loads(path.read_text())
    audit_record["started_at"] = (
        datetime.fromisoformat(genome["ended_at"]) - timedelta(seconds=1)
    ).isoformat()
    path.write_text(json.dumps(audit_record))
    errors, *_ = audit(work, record)
    assert any("roles/order" in e for e in errors)


def test_audit_delivered_before_the_others_is_invalid(valid_l3):
    record, work = valid_l3
    stream = work / "stream.jsonl"
    events = [json.loads(line) for line in stream.read_text().splitlines()]
    calls = [i for i, e in enumerate(events) if e.get("type") == "assistant"
             and e["message"]["content"][0]["name"] == "mcp__evidence__delegate_specialist"]
    # Move the audit call/result pair ahead of the evidence call/result pair.
    first, last = calls[0], calls[2]
    pair = events[last:last + 2]
    events = events[:first] + pair + [e for i, e in enumerate(events)
                                      if first <= i and i not in (last, last + 1)]
    stream.write_text("".join(json.dumps(e) + "\n" for e in events))
    errors, *_ = audit(work, record)
    assert any("roles/order" in e for e in errors)


def test_a_child_with_another_model_is_invalid(tmp_path):
    record, work = l3(tmp_path, [delegate(r) for r in ROLES],
                      child={"calls": [["list_evidence", {}]], "mutations": ["wrong_model"]})
    assert record["status"] == "INVALID_TRACE"
    first_child = json.loads((work / "children" / ROLES[0] / "record.json").read_text())
    assert first_child["status"] == "INVALID_TRACE"
    assert any("model" in e for e in first_child["trace_errors"])
    # The host then refuses the audit role, so the coordinator lacks its third child.
    assert not (work / "children" / ROLES[2]).exists()
    # The present children's own errors and statuses stay visible (#1362).
    assert record["trace_errors"][0] == "L3 requires exactly the three registered child directories"
    assert f"child {ROLES[0]} lacks a valid native completion" in record["trace_errors"]
    assert record["child_statuses"] == {ROLES[0]: "INVALID_TRACE", ROLES[1]: "INVALID_TRACE"}
    assert record["child_failures"] == [f"child {r}: INVALID_TRACE" for r in ROLES[:2]]


def test_a_child_runtime_with_another_model_is_invalid(valid_l3):
    record, work = valid_l3
    path = work / "children" / ROLES[0] / "runtime.json"
    runtime = json.loads(path.read_text())
    path.write_text(json.dumps({**runtime, "model": "claude-fable-5-1"}))
    assert any("treatment differs" in v for v in audit(work, record).violations)  # #1361


def test_child_prompt_must_join_the_delegated_task(valid_l3):
    record, work = valid_l3
    path = work / "children" / ROLES[1] / "input.txt"
    path.write_text(path.read_text() + " changed")
    errors, *_ = audit(work, record)
    assert any("delegated task" in e for e in errors)


def test_a_duplicate_role_request_is_invalid(tmp_path):
    record, work = l3(tmp_path, [*map(delegate, ROLES[:2]), delegate(ROLES[0]),
                                 delegate(ROLES[2])])
    assert record["status"] == "INVALID_TRACE"
    assert any("specialist delivery" in e for e in record["trace_errors"])


def test_an_out_of_bounds_task_rejected_before_launch_is_counted_separately(tmp_path):
    record, work = l3(tmp_path, [delegate(ROLES[0], "x" * 30001), *map(delegate, ROLES)])
    assert record["status"] == "VALID", record.get("trace_errors")
    assert record["delegation_argument_rejections"] == 1
    assert audit(work, record) == ([], 1, [], [], [], {role: "VALID" for role in ROLES}, [])


def test_an_out_of_bounds_task_without_a_later_child_is_invalid(tmp_path):
    record, work = l3(tmp_path, [delegate(ROLES[0], "x" * 30001)])
    assert record["status"] == "INVALID_TRACE"


def test_a_child_outside_l3_is_invalid(tmp_path):
    work = tmp_path / "work"
    (work / "children" / ROLES[0]).mkdir(parents=True)
    errors, rejected, refusals, violations, unaudited, *_ = delegation.audit_children(
        work, {"arm": "L2"}, launcher.load_policy(), "invented", certify=launcher.certify
    )
    assert errors == ["unexpected child sessions outside L3"] and rejected == 0
    assert refusals == [] and violations == [] and unaudited == []


@pytest.mark.parametrize(
    "arm, args, reason",
    [
        ("L2", {"role": ROLES[0], "task": "x"}, "requires the L3 coordinator"),
        ("L3", {"role": "invented", "task": "x"}, "unregistered specialist role"),
        ("L3", {"role": ROLES[0], "task": "x", "extra": 1}, "unregistered specialist role"),
        ("L3", {"role": ROLES[0], "task": ""}, "outside registered bounds"),
        ("L3", {"role": ROLES[0], "task": "x" * 30001}, "outside registered bounds"),
        ("L3", {"role": ROLES[2], "task": "x"}, "must have completed successfully"),
    ],
)
def test_server_rejects_before_any_child_launch(tmp_path, monkeypatch, arm, args, reason):
    import run_claude_program
    from claude_evidence_server import ClaudeEvidence

    def refuse(*a, **k):
        raise AssertionError("a child was launched")

    monkeypatch.setattr(run_claude_program, "run_model", refuse)
    server = ClaudeEvidence({
        "work": str(tmp_path), "bundle": str(PREREG / "evidence_v1"), "arm": arm,
        "max_calls": 24, "budget_path": str(tmp_path / "budget.txt"), "historical": False,
        "allow_drift": False, "deadline": 4e9,
    })
    with pytest.raises(ValueError, match=reason):
        server.call("delegate_specialist", args)
    assert not (tmp_path / "children").exists()


def test_server_launches_each_role_once_and_honours_the_shared_deadline(tmp_path, monkeypatch):
    import run_claude_program
    from claude_evidence_server import ClaudeEvidence

    monkeypatch.setattr(run_claude_program, "run_model",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("launched")))
    config = {
        "work": str(tmp_path), "bundle": str(PREREG / "evidence_v1"), "arm": "L3",
        "max_calls": 24, "budget_path": str(tmp_path / "budget.txt"), "historical": False,
        "allow_drift": False, "deadline": 0.0,
    }
    server = ClaudeEvidence(config)
    with pytest.raises(ValueError, match="deadline"):
        server.call("delegate_specialist", {"role": ROLES[0], "task": "x"})
    with pytest.raises(FileExistsError):
        server.call("delegate_specialist", {"role": ROLES[0], "task": "x"})


def test_a_delivery_marked_as_a_tool_error_is_invalid(valid_l3):
    record, work = valid_l3
    stream = work / "stream.jsonl"
    events = [json.loads(line) for line in stream.read_text().splitlines()]
    ids = {b["id"] for e in events if e.get("type") == "assistant"
           for b in e["message"]["content"] if b["name"] == "mcp__evidence__delegate_specialist"}
    for event in events:
        for block in (event.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("tool_use_id") in ids:
                block["is_error"] = True
                break
    stream.write_text("".join(json.dumps(e) + "\n" for e in events))
    errors, *_ = audit(work, record)
    assert any("specialist delivery" in e for e in errors)


def test_the_oversized_rejection_reaches_the_parent_as_a_tool_error(tmp_path):
    record, work = l3(tmp_path, [delegate(ROLES[0], "x" * 30001), *map(delegate, ROLES)])
    calls = delegation.parent_delegations(work)
    assert [result.get("is_error", False) for _, result, _ in calls] == [True, False, False, False]
    assert calls[0][2] == delegation.TASK_BOUND_ERROR


# ---------------------------------------------------------------------------
# Counted-rejection proof and child identities (review mutation findings).
# ---------------------------------------------------------------------------

def _rows(work: Path) -> list[dict]:
    path = work / "server_tool_calls.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()]


def _write_rows(work: Path, rows: list[dict]) -> None:
    (work / "server_tool_calls.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


@pytest.fixture
def rejected_l3(tmp_path):
    record, work = l3(tmp_path, [delegate(ROLES[0], "x" * 30001), *map(delegate, ROLES)])
    assert record["status"] == "VALID", record.get("trace_errors")
    rows = _rows(work)
    index = next(i for i, r in enumerate(rows) if r["tool"] == "delegate_specialist")
    assert rows[index]["failed"] is True
    return record, work, rows, index


def test_a_counted_rejection_needs_a_failed_receipt(rejected_l3):
    record, work, rows, index = rejected_l3
    rows[index]["failed"] = False
    _write_rows(work, rows)
    errors, rejected, *_ = audit(work, record)
    assert rejected == 0 and any("failed-receipt proof" in e for e in errors)


def test_a_counted_rejection_must_precede_the_later_child_launch(rejected_l3):
    record, work, rows, index = rejected_l3
    child = json.loads((work / "children" / ROLES[0] / "record.json").read_text())
    rows[index]["timestamp"] = (
        datetime.fromisoformat(child["started_at"]) + timedelta(seconds=1)
    ).isoformat()
    _write_rows(work, rows)
    errors, rejected, *_ = audit(work, record)
    assert rejected == 0 and any("before the later child launch" in e for e in errors)


def test_a_task_bound_error_for_an_in_bounds_task_is_not_a_counted_rejection(rejected_l3):
    from claude_runtime import value_hash

    record, work, rows, index = rejected_l3
    stream = work / "stream.jsonl"
    events = [json.loads(line) for line in stream.read_text().splitlines()]
    for event in events:
        for block in (event.get("message") or {}).get("content") or []:
            if (isinstance(block, dict) and block.get("type") == "tool_use"
                    and len((block.get("input") or {}).get("task", "")) > 30000):
                block["input"] = {**block["input"], "task": "in bounds"}
                rows[index]["input_sha256"] = value_hash(block["input"])
    stream.write_text("".join(json.dumps(e) + "\n" for e in events))
    _write_rows(work, rows)
    errors, rejected, *_ = audit(work, record)
    assert rejected == 0 and any("failed-receipt proof" in e for e in errors)


@pytest.mark.parametrize("target", ["sibling", "parent"])
def test_child_sessions_must_be_three_distinct_non_parent_sessions(valid_l3, target):
    record, work = valid_l3
    evidence = json.loads((work / "children" / ROLES[0] / "record.json").read_text())
    path = work / "children" / ROLES[1] / "record.json"
    genome = json.loads(path.read_text())
    genome["session_id"] = (evidence["session_id"] if target == "sibling"
                            else record["session_id"])
    path.write_text(json.dumps(genome))
    assert ("child native identities are not three distinct sessions"
            in audit(work, record).violations)  # a harness violation (#1361)


def test_negative_rpc_identities_are_invalid(valid_l3):
    record, work = valid_l3
    rows = _rows(work)
    rows[0]["rpc_id"] = -1
    _write_rows(work, rows)
    errors, *_ = audit(work, record)
    assert any("RPC identities" in e for e in errors)


def test_a_child_whose_retained_trace_no_longer_certifies_is_invalid(valid_l3):
    """The record still says VALID; only re-certification of native.jsonl catches it."""
    record, work = valid_l3
    native = work / "children" / ROLES[0] / "native.jsonl"
    rows = [json.loads(line) for line in native.read_text().splitlines()]
    for row in rows:
        if row.get("type") == "assistant":
            row["effort"] = "medium"
    native.write_text("".join(json.dumps(r) + "\n" for r in rows))
    child = json.loads((work / "children" / ROLES[0] / "record.json").read_text())
    assert child["status"] == "VALID"
    errors, *_ = audit(work, record)
    assert f"child {ROLES[0]} lacks a valid native completion" in errors



@pytest.mark.parametrize("role", [ROLES[0], ROLES[2]])
def test_a_childs_violations_are_returned_role_tagged(tmp_path, role):
    """Also when the violating child leaves the audit role undelivered (#1356)."""
    config = load(LADDER)
    trial = next(t for t in launcher.sequenced_plan(config, "all")
                 if t["arm"] == "L3" and t["model_group"] == "primary" and t["replicate"] == 0)
    fake = write_fake_cli(tmp_path / "bin", {
        "root": {"calls": [delegate(r) for r in ROLES]},
        "child": {"calls": [["list_evidence", {}]]},
        "child_by_role": {role: {"mutations": ["fallback_event"]}},
    })
    record = launcher.run_one(config, trial, COMMIT, root=tmp_path / "root",
                              executable=fake, config_dir=tmp_path / "profile")
    work = tmp_path / "root" / record["work_path"]
    errors, _, refusals, violations, unaudited, *_ = audit(work, record)
    assert refusals == [] and errors
    assert violations and all(v.startswith(f"child {role}: ") for v in violations), violations
    assert unaudited == []
    assert record["status"] == "INVALID_TRACE"
    assert set(violations) <= set(record["trace_violations"])



def test_a_child_whose_trace_cannot_be_read_in_full_is_unaudited(valid_l3):
    record, work = valid_l3
    with (work / "children" / ROLES[1] / "native.jsonl").open("a") as stream:
        stream.write('{"type": "assistant", "trunc')
    result = audit(work, record)
    assert result.unaudited == [ROLES[1]], result
    assert any(e.startswith(f"child {ROLES[1]} ") for e in result.errors)

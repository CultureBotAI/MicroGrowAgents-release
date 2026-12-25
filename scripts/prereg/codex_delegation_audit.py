"""Verify specialist execution separately from proved pre-launch rejections."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from codex_infrastructure_audit import _pinned, _schema_hash, _stamp
from codex_runtime import read_jsonl, value_hash
from microgrowagents.analysis.agentic_evidence import digest

ROLES = ("evidence-specialist", "genome-specialist", "audit-specialist")
MISSING_CHILD = ["L3 requires exactly the three registered child directories"]
INCOMPLETE_INFERENCE = [
    "dispatch inference did not complete",
    "dispatch inference coverage is incomplete",
]
GATE_ERROR = {
    "status": "ERROR",
    "reason": "evidence and genome specialists must have completed successfully",
}
TASK_BOUND_ERROR = {"status": "ERROR", "reason": "specialist task outside registered bounds"}


def _delivery_receipt(work: Path, call: dict[str, Any], value: Any) -> dict[str, Any]:
    receipts = read_jsonl(work / "server_tool_calls.jsonl")
    identities = [row.get("rpc_id") for row in receipts]
    if any(type(identity) is not int or identity < 1 for identity in identities) or len(
        set(identities)
    ) != len(identities):
        raise ValueError("specialist receipts require unique RPC identities")
    matches = [
        row
        for row in receipts
        if row.get("tool") == "delegate_specialist"
        and row.get("input_sha256") == value_hash(call["arguments"])
        and row.get("output_sha256") == value_hash(value)
    ]
    if len(matches) != 1:
        raise ValueError("specialist delivery lacks a unique matching server receipt")
    return matches[0]


def verify_delegation_delivery(work: Path, call: dict[str, Any]) -> str:
    """Join a successful parent delivery to its child outcome and server receipt."""
    value = json.loads(call["result"]["content"][0]["text"])
    role = call["arguments"]["role"]
    if role not in ROLES:
        raise ValueError("unregistered specialist delivery role")
    receipt = _delivery_receipt(work, call, value)
    child = work / "children" / role
    record = json.loads((child / "record.json").read_text())
    if (
        call.get("type") != "mcp_tool_call"
        or call.get("server") != "evidence"
        or call.get("status") != "completed"
        or call.get("error") is not None
        or call["result"].get("isError", False)
        or receipt.get("failed") is not False
        or value.get("status") != "VALID"
        or value.get("role") != role
        or value.get("thread_id") != record.get("thread_id")
        or value.get("answer") != json.loads((child / "answer.json").read_text())
        or not _stamp(record["started_at"])
        <= _stamp(record["ended_at"])
        <= _stamp(receipt["timestamp"])
    ):
        raise ValueError("parent specialist delivery, server status or completion time disagrees")
    if role == "audit-specialist" and any(
        _stamp(json.loads((work / "children" / other / "record.json").read_text())["ended_at"])
        > _stamp(record["started_at"])
        for other in ROLES[:2]
    ):
        raise ValueError("audit specialist launched before its prerequisites completed")
    return role


def rejected_delegation_tasks(work: Path) -> set[str]:
    """Identify oversized requests rejected before their eventual child launched.

    This admits no failed child or missing completion. Each error must join an
    exact failed server receipt, the out-of-bounds request, and a later child.
    Other delegation errors remain ordinary invalid specialist deliveries.
    """
    from codex_evidence_server import DELEGATE

    stream = read_jsonl(work / "stream.jsonl")
    maximum = DELEGATE[2]["properties"]["task"]["maxLength"]
    rejected: set[str] = set()
    for index, event in enumerate(stream):
        call = event.get("item", {})
        if event.get("type") != "item.completed" or call.get("tool") != "delegate_specialist":
            continue
        value = json.loads(call["result"]["content"][0]["text"])
        if value != TASK_BOUND_ERROR:
            continue
        args = call["arguments"]
        starts = [
            row["item"]
            for row in stream[:index]
            if row.get("type") == "item.started" and row.get("item", {}).get("id") == call["id"]
        ]
        receipt = _delivery_receipt(work, call, value)
        if (
            call.get("type") != "mcp_tool_call"
            or call.get("server") != "evidence"
            or call.get("status") != "failed"
            or call.get("error") is not None
            or set(args) != {"role", "task"}
            or args["role"] not in ROLES
            or not isinstance(args["task"], str)
            or len(args["task"]) <= maximum
            or not call.get("id")
            or call["id"] in rejected
            or len(starts) != 1
            or any(
                starts[0].get(key) != call.get(key)
                for key in ("type", "server", "tool", "arguments")
            )
            or receipt.get("failed") is not True
        ):
            raise ValueError("delegation task rejection lacks unique request/failed-receipt proof")
        child = work / "children" / args["role"]
        record = json.loads((child / "record.json").read_text())
        metas = [
            row for row in read_jsonl(child / "native.jsonl") if row.get("type") == "session_meta"
        ]
        child_start = _stamp(record["started_at"])
        later = [
            row["item"]
            for row in stream[index + 1 :]
            if row.get("type") == "item.completed"
            and row.get("item", {}).get("tool") == "delegate_specialist"
            and row["item"].get("arguments", {}).get("role") == args["role"]
            and row["item"].get("status") == "completed"
        ]
        if (
            record["status"] != "VALID"
            or len(metas) != 1
            or len(later) != 1
            or not _stamp(receipt["timestamp"]) < child_start
            or not child_start <= _stamp(metas[0]["timestamp"]) <= _stamp(record["ended_at"])
        ):
            raise ValueError(
                "delegation task rejection is not before the later native child launch"
            )
        rejected.add(call["id"])
    return rejected


def delegation_witness(work: Path, run: dict[str, Any], runtime: dict[str, Any]) -> dict[str, Any]:
    """Join the two original child outcomes to the host's third-role rejection."""
    if (
        run["status"] != "INVALID_TRACE"
        or run["phase"] != "fault"
        or run["arm"] != "L3"
        or run["exit_code"] != 0
        or run.get("trace_errors") != MISSING_CHILD
        or runtime["arm"] != "L3"
        or runtime["model"] != run["model"]
        or runtime.get("historical", False) is not False
        or {p.name for p in (work / "children").iterdir()} != set(ROLES[:2])
    ):
        raise ValueError("delegation interruption is not the registered incomplete L3 treatment")
    calls = [
        row["item"]
        for row in read_jsonl(work / "stream.jsonl")
        if row.get("type") == "item.completed"
        and row.get("item", {}).get("tool") == "delegate_specialist"
    ]
    receipts = [
        row
        for row in read_jsonl(work / "server_tool_calls.jsonl")
        if row["tool"] == "delegate_specialist"
    ]
    if (
        len(calls) != 3
        or len(receipts) != 3
        or [call["arguments"]["role"] for call in calls] != list(ROLES)
        or len({row["rpc_id"] for row in receipts}) != 3
    ):
        raise ValueError(
            "delegation interruption lacks exactly three ordered requests and receipts"
        )
    records = []
    prior_end = _stamp(run["started_at"])
    for index, (role, call, receipt) in enumerate(zip(ROLES, calls, receipts)):
        value = json.loads(call["result"]["content"][0]["text"])
        at = _stamp(receipt["timestamp"])
        if (
            receipt["input_sha256"] != value_hash(call["arguments"])
            or receipt["output_sha256"] != value_hash(value)
            or receipt.get("failed") is not (index == 2)
            or not prior_end <= at < _stamp(run["ended_at"]) <= runtime["deadline"]
        ):
            raise ValueError("delegation interruption receipt hash, outcome or time differs")
        if index == 2:
            if value != GATE_ERROR:
                raise ValueError("delegation interruption is not the host prerequisite rejection")
            continue
        child = work / "children" / role
        record = json.loads((child / "record.json").read_text())
        child_runtime = json.loads((child / "runtime.json").read_text())
        status, errors = ("VALID", []) if index == 0 else ("INVALID_TRACE", INCOMPLETE_INFERENCE)
        if (
            record["status"] != status
            or record["exit_code"] != 0
            or record.get("trace_errors", []) != errors
            or child_runtime["arm"] != "L2"
            or any(
                child_runtime.get(key) != runtime.get(key)
                for key in ("model", "historical", "deadline", "tool_policy")
            )
            or not prior_end <= _stamp(record["started_at"]) < _stamp(record["ended_at"]) <= at
            or value
            != {
                "role": role,
                "thread_id": record["thread_id"],
                "status": status,
                "trace_errors": errors,
                "answer": json.loads((child / "answer.json").read_text()) if index == 0 else None,
            }
        ):
            raise ValueError("delegation interruption does not join the original child outcome")
        prior_end = _stamp(record["ended_at"])
        records.append(record)
    if len({row["thread_id"] for row in records}) != 2:
        raise ValueError("delegation interruption has duplicate child identities")
    return {
        "run_id": run["run_id"],
        "trial_key": run["trial_key"],
        "child_statuses": {role: row["status"] for role, row in zip(ROLES, records)},
        "child_record_sha256": {
            role: digest(work / "children" / role / "record.json") for role in ROLES[:2]
        },
        "gate_receipt": receipts[-1],
    }


def audited_delegation_witness(
    work: Path, run: dict[str, Any], runtime: dict[str, Any], maximum_calls: int
) -> dict[str, Any]:
    """Re-audit the actual parent and children before certifying the host cause."""
    from run_codex_program import audit_work, certify_answer

    witness = delegation_witness(work, run, runtime)
    parent = audit_work(work, runtime)
    children = {}
    for role in ROLES[:2]:
        child = work / "children" / role
        result = certify_answer(
            child,
            json.loads((child / "runtime.json").read_text()),
            json.loads((child / "schema.json").read_text()),
        )
        record = json.loads((child / "record.json").read_text())
        if result["status"] != "VALID" or result.get("thread_id") != record.get("thread_id"):
            raise ValueError("delegation interruption child fails current native certification")
        children[role] = result
    genome = children["genome-specialist"]
    if (
        parent["errors"]
        or parent["thread_id"] in {r["thread_id"] for r in children.values()}
        or genome.get("dispatch_empty_receive_recoveries") != 1
        or genome.get("dispatch_unreported_usage_inferences") != 1
        or genome.get("dispatch_presend_recoveries") != 0
        or genome.get("dispatch_reasoning_recoveries") != 0
        or run["shared_evidence_calls"] > maximum_calls
        or run["shared_evidence_calls"] != int((work / "evidence_call_budget.txt").read_text())
        or run["shared_evidence_calls"]
        != parent["evidence_calls"] - 3 + sum(r["evidence_calls"] for r in children.values())
    ):
        raise ValueError(
            "delegation interruption lacks the exact receive recovery or shared budget proof"
        )
    return {**witness, "parent_audit": parent, "child_audits": children}


def authorize_delegation_interruption(
    root: Path, config: dict[str, Any], run: dict[str, Any], entry: dict[str, Any]
) -> dict[str, Any]:
    """Permit one pinned fresh attempt while leaving the incomplete parent excluded."""
    from codex_tool_policy import registered_policy

    work = root / run["work_path"]
    runtime = json.loads((work / "runtime.json").read_text())
    registrations = {config["prereg_id"], *(a["id"] for a in config.get("amendments", []))}
    if (
        entry["run_id"] != run["run_id"]
        or entry["trial_key"] != run["trial_key"]
        or entry["registration"] not in registrations
        or type(entry["maximum_replacement_attempts"]) is not int
        or entry["maximum_replacement_attempts"] != 1
        or digest(work / "input.txt") != run["prompt_sha256"]
        or runtime.get("tool_policy")
        != registered_policy(
            root,
            config["paths"]["tool_policy"],
            run["model"],
            "L3",
            expected_id=config["execution"]["tool_policy_id"],
        )
    ):
        raise ValueError("delegation interruption registration or input differs")
    path, evidence = _pinned(root, entry["evidence"])
    if path.resolve().is_relative_to(work.resolve()) or evidence != audited_delegation_witness(
        work, run, runtime, config["execution"]["max_evidence_calls"]
    ):
        raise ValueError("delegation interruption evidence differs from retained native execution")
    return {
        "run_id": run["run_id"],
        "trial_key": run["trial_key"],
        "registration": entry["registration"],
        "prompt_sha256": run["prompt_sha256"],
        "system_sha256": digest(work / "system.txt"),
        "schema_value_sha256": _schema_hash(json.loads((work / "schema.json").read_text())),
    }

"""Verify host-mediated L3 specialists of a Claude Code coordinator (no model call).

A port of ``run_codex_program.audit_children`` and
``codex_delegation_audit.verify_delegation_delivery`` to the Claude stream shapes:

* exactly the three registered role directories, each re-certified as a VALID L2 child
  of the same treatment (same runtime except its own work directory), with no nested
  children;
* three distinct host-assigned session ids, none equal to the coordinator's;
* receipts with unique JSON-RPC identities, one matching receipt per parent delegation
  and no delegation receipt the parent never received;
* each delivery joins its child: VALID status, role, session id, answer, the child prompt
  built from the delegated task, and child start <= child end <= receipt time;
* the audit role is delivered last and started after evidence and genome ended.

As in the Codex cohorts, the only delegation error counted separately is an
out-of-bounds task the host rejected before a later child for that role was launched.
Any other host rejection (unregistered role, premature audit, a repeated role) leaves
the coordinator INVALID_TRACE. A child refusal is returned as role-tagged refusal
evidence, which makes the coordinator a REFUSAL (terminal, reported separately). A
child's violations of the registered treatment are returned role-tagged too; they join
the coordinator's own, so that the canary rule sees them (#1356).
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, NamedTuple

from claude_runtime import command_session_id, read_jsonl, value_hash
from codex_evidence_server import DELEGATE, ROLES

DELEGATE_TOOL = "mcp__evidence__" + DELEGATE[0]
TASK_BOUND_ERROR = {"status": "ERROR", "reason": "specialist task outside registered bounds"}
SEPARATOR = "\n\nCoordinator delegation:\n"
MISSING_CHILD = "L3 requires exactly the three registered child directories"

__all__ = [
    "DELEGATE_TOOL", "ROLES", "ChildAudit", "audit_children", "delegate_receipts",
    "parent_delegations", "verify_delegation_delivery",
]

Certify = Callable[..., dict[str, Any]]
#: A child whose own record ended with one of these, or that finished normally and
#: re-certifies so, is a harness failure in its canary's trace (#1362, #1363).
HARNESS_FAILURES = frozenset({"INVALID_TRACE", "MODEL_ERROR"})


class ChildAudit(NamedTuple):
    """What the coordinator's certification takes from its L3 children."""

    errors: list[str]
    rejected: int
    refusals: list[str]
    violations: list[str]
    #: Roles whose retained trace could not be read and audited in full (#1357).
    unaudited: list[str]
    #: Each present child's own record status (NO_RECORD when none can be read, #1362).
    statuses: dict[str, str]
    #: Children whose own record ended INVALID_TRACE or MODEL_ERROR, or that finished
    #: normally and re-certify so (#1362, #1363).
    failures: list[str]


def _stamp(value: str) -> float:
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("timestamp lacks a timezone")
    return parsed.timestamp()


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if (
        isinstance(content, list)
        and len(content) == 1
        and isinstance(content[0], dict)
        and content[0].get("type") == "text"
        and isinstance(content[0].get("text"), str)
    ):
        return str(content[0]["text"])
    raise ValueError("specialist delivery is not one text result")


def parent_delegations(work: Path) -> list[tuple[dict[str, Any], dict[str, Any], Any]]:
    """Coordinator delegate calls in stream order with their single result and value."""
    stream = read_jsonl(work / "stream.jsonl")
    results: dict[str, list[dict[str, Any]]] = {}
    for event in stream:
        if event.get("type") != "user":
            continue
        for block in (event.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_result":
                results.setdefault(str(block.get("tool_use_id")), []).append(block)
    calls = []
    for event in stream:
        if event.get("type") != "assistant" or event.get("parent_tool_use_id") is not None:
            continue
        for block in (event.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use" and (
                block.get("name") == DELEGATE_TOOL
            ):
                matched = results.get(str(block.get("id")), [])
                if len(matched) != 1:
                    raise ValueError("specialist delivery lacks exactly one tool result")
                value = json.loads(_content_text(matched[0].get("content")))
                calls.append((block, matched[0], value))
    return calls


def delegate_receipts(work: Path) -> list[dict[str, Any]]:
    """Delegation receipts, after requiring unique JSON-RPC identities for every receipt."""
    receipts = read_jsonl(work / "server_tool_calls.jsonl")
    identities = [row.get("rpc_id") for row in receipts]
    if any(type(identity) is not int or identity < 0 for identity in identities) or len(
        set(identities)
    ) != len(identities):
        raise ValueError("specialist receipts require unique RPC identities")
    return [row for row in receipts if row.get("tool") == DELEGATE[0]]


def _receipt(receipts: list[dict[str, Any]], call: dict[str, Any], value: Any) -> dict[str, Any]:
    matches = [
        row
        for row in receipts
        if row.get("input_sha256") == value_hash(call.get("input"))
        and row.get("output_sha256") == value_hash(value)
    ]
    if len(matches) != 1:
        raise ValueError("specialist delivery lacks a unique matching server receipt")
    return matches[0]


def verify_delegation_delivery(
    work: Path,
    call: dict[str, Any],
    result: dict[str, Any],
    value: Any,
    receipt: dict[str, Any],
) -> str:
    """Join a successful parent delivery to its child outcome and server receipt."""
    args = call.get("input") or {}
    role = args.get("role")
    if role not in ROLES:
        raise ValueError("unregistered specialist delivery role")
    child = work / "children" / role
    record = json.loads((child / "record.json").read_text())
    if (
        result.get("is_error") is True
        or receipt.get("failed") is not False
        or not isinstance(value, dict)
        or value.get("status") != "VALID"
        or value.get("role") != role
        or value.get("thread_id") != record.get("session_id")
        or value.get("answer") != json.loads((child / "answer.json").read_text())
        or not _stamp(record["started_at"])
        <= _stamp(record["ended_at"])
        <= _stamp(receipt["timestamp"])
    ):
        raise ValueError("parent specialist delivery, status or completion time differs")
    if (child / "input.txt").read_text() != (
        (work / "input.txt").read_text() + SEPARATOR + str(args.get("task"))
    ):
        raise ValueError("child prompt differs from the delegated task")
    return str(role)


def _is_task_rejection(
    work: Path,
    calls: list[tuple[dict[str, Any], dict[str, Any], Any]],
    index: int,
    receipt: dict[str, Any],
) -> bool:
    """An out-of-bounds task the host refused before a later child for that role ran."""
    call, _, value = calls[index]
    args = call.get("input")
    if value != TASK_BOUND_ERROR:
        return False
    maximum = DELEGATE[2]["properties"]["task"]["maxLength"]
    if (
        not isinstance(args, dict)
        or set(args) != {"role", "task"}
        or args["role"] not in ROLES
        or not isinstance(args["task"], str)
        or len(args["task"]) <= maximum
        or receipt.get("failed") is not True
    ):
        raise ValueError("delegation task rejection lacks failed-receipt proof")
    later = [
        later_value for later_call, _, later_value in calls[index + 1:]
        if (later_call.get("input") or {}).get("role") == args["role"]
        and isinstance(later_value, dict) and later_value.get("status") == "VALID"
    ]
    record = json.loads((work / "children" / args["role"] / "record.json").read_text())
    if len(later) != 1 or not _stamp(receipt["timestamp"]) < _stamp(record["started_at"]):
        raise ValueError("delegation task rejection is not before the later child launch")
    return True


def _left_no_trace(child: Path, session: str | None, config_dir: Any) -> bool:
    """A child the shared deadline cut at launch: no transcript, retained or left in the
    profile, and not one stream line.

    Nothing of it was lost, so it leaves nothing unaudited (#1361). A transcript that
    exists only in the config dir is a lost trace, not an absent one (#1362).
    """
    stream = child / "stream.jsonl"
    if (child / "native.jsonl").exists() or (stream.exists() and stream.read_bytes().strip()):
        return False
    if session is None:  # command.json is written before the CLI is launched
        return True
    return config_dir is not None and not any(
        Path(config_dir).glob(f"projects/*/{session}.jsonl"))


def _children(
    work: Path,
    runtime: dict[str, Any],
    policy: dict[str, Any],
    certify: Certify,
    roles: tuple[str, ...] | list[str] = ROLES,
) -> tuple[list[str], list[str], dict[str, dict[str, Any]], list[str], list[str],
           list[str], dict[str, str], list[str]]:
    """Re-certify each child; return errors, session ids, records, refusal evidence,
    violations, the roles whose trace was not audited in full, each child's own status
    and the children with a harness failure (``HARNESS_FAILURES``, #1362, #1363).

    A child that refused (by its retained trace or, failing that, its record) yields
    role-tagged refusal evidence, so that the coordinator is a REFUSAL and never an
    INVALID_TRACE for it. A child's violations, from its retained trace and its record,
    are role-tagged the same way (#1356), and so are a treatment that differs from the
    coordinator's and nested delegation (#1361). A child whose ``record.json`` cannot be
    read is still certified from its retained trace, by the session id its
    ``command.json`` passed (#1357).
    """
    errors: list[str] = []
    ids: list[str] = []
    records: dict[str, dict[str, Any]] = {}
    refusals: list[str] = []
    violations: list[str] = []
    unaudited: list[str] = []
    statuses: dict[str, str] = {}
    failures: list[str] = []
    for role in roles:
        child = work / "children" / role
        record: dict[str, Any] = {}
        certification: dict[str, Any] = {}
        session: str | None = None
        audited = False
        try:
            try:
                record = json.loads((child / "record.json").read_text())
            except (OSError, ValueError) as exc:
                errors.append(f"child {role} record: {exc}")
            session = record.get("session_id") or command_session_id(child)
            if session is None:
                raise ValueError("no host-assigned session id is retained")
            child_runtime = json.loads((child / "runtime.json").read_text())
            expected = {**runtime, "work": str(Path(runtime["work"]) / "children" / role),
                        "arm": "L2"}
            if child_runtime != expected:
                violations.append(f"child {role}: treatment differs from its coordinator")
            certification = certify(
                child, child_runtime, json.loads((child / "schema.json").read_text()), policy,
                role="L3_child", session_id=session, exit_code=record.get("exit_code"),
            )
            audited = certification.get("trace_audited") is True
            refusals += [f"child {role}: {e}" for e in certification.get("refusal_evidence", [])]
            violations += [f"child {role}: {v}"
                           for v in certification.get("trace_violations", [])]
            if record.get("status") != "VALID" or certification["status"] != "VALID":
                errors.append(f"child {role} lacks a valid native completion")
            if certification.get("session_id") != session:
                errors.append(f"child {role} session identity differs")
            if (child / "children").exists():
                violations.append(f"child {role}: nested delegation is unregistered")
            ids.append(session)
            records[role] = record
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"child {role}: {exc}")
        if not audited and not _left_no_trace(child, session or command_session_id(child),
                                               runtime.get("claude_config_dir")):
            unaudited.append(role)
        own = record.get("status")
        statuses[role] = own if isinstance(own, str) else "NO_RECORD"
        if isinstance(own, str) and own != "STARTED":  # the child's own final record
            # Re-certification cross-checks only a child that finished normally: an
            # interrupted child has no exit code, which certification reads as a CLI
            # failure, so its own record decides (#1363).
            finished = "exit_code" in record and not record.get("interrupted_by")
            failed = own if own in HARNESS_FAILURES else (
                certification.get("status") if finished else None)
            if failed in HARNESS_FAILURES:
                failures.append(f"child {role}: {failed}")
        if record.get("status") == "REFUSAL" and not any(
            e.startswith(f"child {role}: ") for e in refusals
        ):
            refusals.append(f"child {role}: child record status REFUSAL")
        violations += [f"child {role}: {v}" for v in record.get("trace_violations") or []]
    return (errors, ids, records, refusals, list(dict.fromkeys(violations)), unaudited,
            statuses, failures)


def audit_children(
    work: Path,
    runtime: dict[str, Any],
    policy: dict[str, Any],
    parent_session: str,
    *,
    certify: Certify,
) -> ChildAudit:
    """Return the children's errors, counted task-bound rejections, refusal evidence,
    violations, the roles whose trace was not audited in full, each child's own status
    and the children with a harness failure (``ChildAudit``).

    ``certify`` is the launcher's read-only session classifier, applied to each child as
    role ``L3_child``. Every registered role directory that exists is checked for a
    refusal and for violations, including when a missing role already invalidates the
    delegation.
    """
    children = sorted(p for p in (work / "children").glob("*"))
    if runtime["arm"] != "L3":
        return ChildAudit(["unexpected child sessions outside L3"] if children else [], 0,
                          [], [], [], {}, [])
    if {p.name for p in children} != set(ROLES) or len(children) != len(ROLES):
        present = [role for role in ROLES if (work / "children" / role).is_dir()]
        errors, _, _, refusals, violations, unaudited, statuses, failures = _children(
            work, runtime, policy, certify, present)
        return ChildAudit([MISSING_CHILD, *errors], 0, refusals, violations, unaudited,
                          statuses, failures)
    errors, ids, records, refusals, violations, unaudited, statuses, failures = _children(
        work, runtime, policy, certify)
    # A repeated or the coordinator's own id; a child with no retained id is an error of
    # its own above, never a violation (#1362).
    if len(set(ids)) != len(ids) or parent_session in ids:
        violations.append("child native identities are not three distinct sessions")
    rejected = 0
    delivered: list[str] = []
    try:
        receipts = delegate_receipts(work)
        calls = parent_delegations(work)
        if len(receipts) != len(calls):
            raise ValueError("delegation receipts and parent deliveries differ in number")
        for index, (call, result, value) in enumerate(calls):
            receipt = _receipt(receipts, call, value)
            if _is_task_rejection(work, calls, index, receipt):
                rejected += 1
                continue
            delivered.append(verify_delegation_delivery(work, call, result, value, receipt))
        if (
            len(delivered) != len(ROLES)
            or set(delivered) != set(ROLES)
            or delivered[-1] != ROLES[2]
            or any(
                _stamp(records[other]["ended_at"]) > _stamp(records[ROLES[2]]["started_at"])
                for other in ROLES[:2]
            )
        ):
            errors.append("parent specialist completions differ from registered roles/order")
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        errors.append("specialist delivery join: " + str(exc))
    return ChildAudit(errors, rejected, refusals, violations, unaudited, statuses, failures)

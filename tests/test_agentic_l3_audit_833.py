"""Scheduling flags cannot replace evidence that delegated work finished (#833)."""

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/prereg"))
from l3_audit import audit_l3_completion  # noqa: E402
from run_program import validated_runs  # noqa: E402
from trace_session import deposit, input_sha256  # noqa: E402


def completed_session(background):
    roles = ["evidence-specialist", "genome-specialist", "audit-specialist"]
    records, children, calls = [], [], []
    for index, role in enumerate(roles):
        identifier, agent = f"call-{index}", f"child-{index}"
        arguments = {"subagent_type": role}
        if background is not None:
            arguments["run_in_background"] = background
        records.append(
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Agent",
                            "id": identifier,
                            "input": arguments,
                        }
                    ]
                },
            }
        )
        records.append(
            {
                "type": "user",
                "message": {"content": [{"type": "tool_result", "tool_use_id": identifier}]},
                "toolUseResult": {
                    "agentId": agent,
                    "status": "completed" if background is False else "async_launched",
                },
            }
        )
        if background is not False:
            records.append(
                {
                    "type": "user",
                    "message": {
                        "content": (
                            f"<task-notification>\n<task-id>{agent}</task-id>\n"
                            f"<tool-use-id>{identifier}</tool-use-id>\n"
                            "<status>completed</status>\n</task-notification>"
                        )
                    },
                }
            )
        children.append({"agent_id": agent, "sha256": f"sha-{index}", "model_calls": 1})
        calls.append(
            {"agent_id": agent, "source_transcript_sha256": f"sha-{index}", "model": "pinned"}
        )
    output = {"decision": "fixture"}
    records.append(
        {
            "type": "assistant",
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "StructuredOutput",
                        "input": output,
                    }
                ]
            },
        }
    )
    summary = {"child_transcripts": children, "n_child_model_calls": 3}
    result = {
        "structured_output": output,
        "subagent_stats": {
            "spawned": 3,
            "completed": 3,
            "failed": 0,
            "max_depth": 1,
            "spawned_by_subagents": 0,
            "killed": {"parent": 0, "user": 0, "system": 0},
            "refused": {"depth_limit": 0, "concurrency_limit": 0, "budget": 0},
            "by_type": dict.fromkeys(roles, 1),
        },
    }
    return records, summary, calls, result


@pytest.mark.parametrize("background", [True, False, None])
def test_completed_specialists_pass_regardless_of_requested_scheduling(background):
    assert audit_l3_completion(*completed_session(background)) == []


@pytest.mark.parametrize(
    "defect",
    [
        "missing_stats",
        "unfinished",
        "failed",
        "killed",
        "nested",
        "extra_role",
        "missing_child",
        "synthetic_child",
        "wrong_child_hash",
        "missing_receipt",
        "wrong_receipt",
        "late_receipt",
        "failed_receipt",
        "output_mismatch",
    ],
)
def test_incomplete_or_unjoined_work_cannot_be_certified(defect):
    records, summary, calls, result = copy.deepcopy(completed_session(True))
    if defect == "missing_stats":
        result.pop("subagent_stats")
    elif defect == "unfinished":
        result["subagent_stats"]["completed"] = 2
    elif defect == "failed":
        result["subagent_stats"]["failed"] = 1
    elif defect == "killed":
        result["subagent_stats"]["killed"]["parent"] = 1
    elif defect == "nested":
        result["subagent_stats"]["spawned_by_subagents"] = 1
    elif defect == "extra_role":
        records.insert(0, copy.deepcopy(records[0]))
    elif defect == "missing_child":
        summary["child_transcripts"].pop()
    elif defect == "synthetic_child":
        calls[0]["model"] = "<synthetic>"
    elif defect == "wrong_child_hash":
        calls[0]["source_transcript_sha256"] = "unrelated"
    elif defect == "missing_receipt":
        records.pop(2)
    elif defect == "wrong_receipt":
        records[2]["message"]["content"] = records[2]["message"]["content"].replace(
            "child-0", "unrelated"
        )
    elif defect == "late_receipt":
        records.append(records.pop(2))
    elif defect == "failed_receipt":
        records[2]["message"]["content"] = records[2]["message"]["content"].replace(
            "completed", "failed"
        )
    elif defect == "output_mismatch":
        result["structured_output"] = {"decision": "different"}
    assert audit_l3_completion(records, summary, calls, result)


def rendered_receipt(record):
    """Use the native attachment shape retained in the #845 failure."""
    prompt = record["message"]["content"]
    return {
        "type": "attachment",
        "attachment": {
            "type": "queued_command",
            "commandMode": "task-notification",
            "prompt": prompt,
        },
        "rendered": [{"content": "<system-reminder>\n" + prompt + "\n</system-reminder>"}],
        "renderedInHumanTurn": [
            {"content": "<system-reminder>\nNotification\n" + prompt + "\n</system-reminder>"}
        ],
    }


def test_rendered_native_attachment_completes_the_joined_child():
    records, summary, calls, result = completed_session(True)
    records[2] = rendered_receipt(records[2])
    assert audit_l3_completion(records, summary, calls, result) == []


@pytest.mark.parametrize(
    "defect",
    [
        "queue_only", "unrendered", "unrelated_rendering", "wrong_mode", "wrong_type",
        "wrong_child", "wrong_call", "failed", "duplicate_tag", "malformed", "late",
        "assistant_quote", "user_quote",
    ],
)
def test_undelivered_or_unjoined_attachments_are_not_completion_receipts(defect):
    records, summary, calls, result = completed_session(True)
    receipt = rendered_receipt(records[2])
    records[2] = receipt
    attachment = receipt["attachment"]
    if defect == "queue_only":
        receipt["type"] = "queue-operation"
    elif defect == "unrendered":
        receipt.pop("rendered")
    elif defect == "unrelated_rendering":
        receipt["rendered"][0]["content"] = "unrelated notification"
    elif defect == "wrong_mode":
        attachment["commandMode"] = "prompt"
    elif defect == "wrong_type":
        attachment["type"] = "file"
    elif defect in {"wrong_child", "wrong_call", "failed", "duplicate_tag", "malformed"}:
        before, after = {
            "wrong_child": ("child-0", "unrelated"),
            "wrong_call": ("call-0", "unrelated"),
            "failed": ("completed", "failed"),
            "duplicate_tag": ("<status>", "<status>failed</status><status>"),
            "malformed": ("</task-notification>", ""),
        }[defect]
        attachment["prompt"] = attachment["prompt"].replace(before, after)
        receipt["rendered"][0]["content"] = receipt["rendered"][0]["content"].replace(
            before, after
        )
    elif defect == "late":
        records.append(records.pop(2))
    elif defect in {"assistant_quote", "user_quote"}:
        receipt["type"] = defect.split("_")[0]
        receipt["message"] = {"content": receipt["rendered"][0]["content"]}
    assert audit_l3_completion(records, summary, calls, result)


def retained_run(root, *, rendered=False):
    """Deposit real minimal native files, including joined tool hooks and children."""
    records, _summary, _calls, result = completed_session(True)
    if rendered:
        records[2] = rendered_receipt(records[2])
    records.insert(
        0,
        {
            "type": "assistant",
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "id": "evidence-call",
                        "name": "mcp__evidence__read_evidence",
                        "input": {},
                    }
                ]
            },
        },
    )
    native = root / "native"
    native.mkdir()
    transcript = native / "session.jsonl"
    hooks = []
    for record in records:
        if record["type"] == "assistant":
            record["message"]["model"] = "pinned"
            for block in record["message"]["content"]:
                if block.get("name") != "StructuredOutput":
                    for event in ["PreToolUse", "PostToolUse"]:
                        hooks.append(
                            {
                                "event": event,
                                "tool_use_id": block["id"],
                                "input_sha256": input_sha256(block["input"]),
                                "output_sha256": "result-sha",
                            }
                        )
    transcript.write_text("".join(json.dumps(row) + "\n" for row in records))
    child_dir = native / "session/subagents"
    child_dir.mkdir(parents=True)
    for index in range(3):
        (child_dir / f"agent-child-{index}.jsonl").write_text(
            json.dumps(
                {
                    "type": "assistant",
                    "agentId": f"child-{index}",
                    "message": {
                        "model": "pinned",
                        "content": [{"type": "text", "text": "completed fixture"}],
                    },
                }
            )
            + "\n"
        )
    trace = root / "traces/session"
    trace.mkdir(parents=True)
    (trace / "tool_calls.jsonl").write_text("".join(json.dumps(row) + "\n" for row in hooks))
    deposit(transcript, root / "traces", "session")
    work = root / "sessions/session"
    work.mkdir(parents=True)
    (work / "proposal.json").write_text(json.dumps(result["structured_output"]))
    (work / "schema.json").write_text(json.dumps({"type": "object", "required": ["decision"]}))
    (work / "stream.jsonl").write_text(
        json.dumps({**result, "type": "result", "subtype": "success", "is_error": False}) + "\n"
    )
    artifacts = {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for directory in [trace, work]
        for path in directory.rglob("*")
        if path.is_file()
    }
    return {
        "run_id": "session",
        "phase": "fault",
        "arm": "L3",
        "model_group": "primary",
        "model": "pinned",
        "status": "INVALID_TRACE",
        "prereg_commit": "old-commit",
        "artifacts": artifacts,
        "trace_errors": ["background delegation cannot be certified complete"],
        "proposal_path": "sessions/session/proposal.json",
        "model_calls_path": "traces/session/model_calls.jsonl",
    }


def carry_forward(root, runs):
    path = root / "carry.json"
    path.write_text(
        json.dumps(
            {
                "prior_commit": "old-commit",
                "runs": [
                    {
                        "run_id": row["run_id"],
                        "record_sha256": hashlib.sha256(
                            json.dumps(row, sort_keys=True, allow_nan=False).encode()
                        ).hexdigest(),
                    }
                    for row in runs
                ],
            }
        )
    )
    return {
        "prereg_id": "amended",
        "models": {"primary": "pinned"},
        "paths": {"carry_forward": path.name},
    }


def test_retained_complete_run_is_recertified_without_rewriting_original(tmp_path):
    raw = retained_run(tmp_path)
    before = copy.deepcopy(raw)
    config = carry_forward(tmp_path, [raw])
    effective = validated_runs(tmp_path, config, [raw], "new-commit")
    assert raw == before
    assert effective[0]["status"] == "VALID"
    assert effective[0]["original_status"] == "INVALID_TRACE"
    assert effective[0]["prereg_commit"] == "old-commit"
    assert effective[0]["trace_audit_revision"] == "amended"


RENDERED_ERRORS = [
    "specialist completion was not received before the final output",
    "specialist receipts do not cover exactly three retained children",
]


@pytest.mark.parametrize("allowlisted", [True, False])
def test_only_pinned_allowlisted_rendered_failure_can_be_recertified(tmp_path, allowlisted):
    raw = retained_run(tmp_path, rendered=True)
    raw["trace_errors"] = RENDERED_ERRORS
    before = copy.deepcopy(raw)
    config = carry_forward(tmp_path, [raw])
    path = tmp_path / config["paths"]["carry_forward"]
    pins = json.loads(path.read_text())
    pins["recertify_rendered_completion"] = [raw["run_id"]] if allowlisted else []
    path.write_text(json.dumps(pins))
    effective = validated_runs(tmp_path, config, [raw], "new-commit")[0]
    assert raw == before
    assert effective["status"] == ("VALID" if allowlisted else "INVALID_TRACE")
    assert effective["original_status"] == "INVALID_TRACE"


@pytest.mark.parametrize("pin_matches", [True, False])
def test_carry_forward_pins_each_attempt_original_commit(tmp_path, pin_matches):
    raw = retained_run(tmp_path)
    raw["prereg_commit"] = "second-commit"
    config = carry_forward(tmp_path, [raw])
    path = tmp_path / config["paths"]["carry_forward"]
    pins = json.loads(path.read_text())
    pins["runs"][0]["prereg_commit"] = "second-commit" if pin_matches else "wrong-commit"
    path.write_text(json.dumps(pins))
    if pin_matches:
        assert validated_runs(tmp_path, config, [raw], "new-commit")[0]["status"] == "VALID"
    else:
        with pytest.raises(ValueError, match="carry-forward record drift"):
            validated_runs(tmp_path, config, [raw], "new-commit")


@pytest.mark.parametrize("defect", ["extra_error", "model_error", "unfinished", "unpinned", "duplicate"])
def test_rendered_recertification_cannot_bypass_other_gates(tmp_path, defect):
    raw = retained_run(tmp_path, rendered=True)
    raw["trace_errors"] = list(RENDERED_ERRORS)
    if defect == "extra_error":
        raw["trace_errors"].append("missing or unpinned model identity")
    elif defect == "model_error":
        raw["status"] = "MODEL_ERROR"
    elif defect == "unfinished":
        stream = tmp_path / "sessions/session/stream.jsonl"
        result = json.loads(stream.read_text())
        result["subagent_stats"]["completed"] = 2
        stream.write_text(json.dumps(result) + "\n")
        raw["artifacts"][str(stream.relative_to(tmp_path))] = hashlib.sha256(
            stream.read_bytes()
        ).hexdigest()
    config = carry_forward(tmp_path, [raw])
    path = tmp_path / config["paths"]["carry_forward"]
    pins = json.loads(path.read_text())
    pins["recertify_rendered_completion"] = {
        "unpinned": ["unregistered"],
        "duplicate": [raw["run_id"], raw["run_id"]],
    }.get(defect, [raw["run_id"]])
    path.write_text(json.dumps(pins))
    if defect in {"unpinned", "duplicate"}:
        with pytest.raises(ValueError, match="unpinned rendered-completion"):
            validated_runs(tmp_path, config, [raw], "new-commit")
    else:
        assert validated_runs(tmp_path, config, [raw], "new-commit")[0]["status"] == raw["status"]


@pytest.mark.parametrize(
    "defect", ["hash_drift", "missing_run", "edited_record", "unpinned_old_run"]
)
def test_amendment_cannot_launder_changed_or_missing_old_records(tmp_path, defect):
    raw = retained_run(tmp_path)
    config = carry_forward(tmp_path, [raw])
    runs = [raw]
    if defect == "hash_drift":
        (tmp_path / raw["proposal_path"]).write_text("{}")
    elif defect == "missing_run":
        runs = []
    elif defect == "edited_record":
        raw["status"] = "VALID"
    elif defect == "unpinned_old_run":
        runs.append({**raw, "run_id": "unregistered"})
    with pytest.raises(ValueError):
        validated_runs(tmp_path, config, runs, "new-commit")


@pytest.mark.parametrize(
    "status,errors",
    [
        ("MODEL_ERROR", []),
        ("INVALID_TRACE", ["missing or unpinned model identity"]),
        ("INVALID_TRACE", ["background delegation cannot be certified complete", "another defect"]),
    ],
)
def test_other_terminal_failures_are_not_recertified(tmp_path, status, errors):
    raw = retained_run(tmp_path)
    raw.update(status=status, trace_errors=errors)
    config = carry_forward(tmp_path, [raw])
    assert validated_runs(tmp_path, config, [raw], "new-commit")[0]["status"] == status


def test_a_prior_valid_label_cannot_bypass_the_new_completion_check(tmp_path):
    raw = retained_run(tmp_path)
    raw["status"] = "VALID"
    raw["trace_errors"] = []
    stream = tmp_path / "sessions/session/stream.jsonl"
    result = json.loads(stream.read_text())
    result["subagent_stats"]["completed"] = 2
    stream.write_text(json.dumps(result) + "\n")
    raw["artifacts"][str(stream.relative_to(tmp_path))] = hashlib.sha256(
        stream.read_bytes()
    ).hexdigest()
    config = carry_forward(tmp_path, [raw])
    audited = validated_runs(tmp_path, config, [raw], "new-commit")[0]
    assert audited["original_status"] == "VALID"
    assert audited["status"] == "INVALID_TRACE"
    assert audited["trace_audit_errors"]

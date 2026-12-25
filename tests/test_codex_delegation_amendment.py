"""An audit-only correction cannot implicitly re-certify or rerun an attempt (#887)."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil

import pytest

from microgrowagents.analysis.agentic_evidence import digest
from tests.test_codex_delegation_rejection import write, write_rows
from tests.test_codex_program_runtime import trace

pytest_plugins = [
    "tests.test_codex_provenance_registration",
    "tests.test_codex_delegation_rejection",
]


def failed_delegation_account(account, rejected_task):
    from run_codex_program import retained_artifact_paths

    _, config, cfg, ledger, _, _, _ = account
    root = cfg.parent
    raw = json.loads(ledger.read_text())
    work = root / raw["work_path"]
    _, runtime, calls, receipts = rejected_task
    shutil.copytree(root / "children", work / "children")
    config["sampling"]["runs_per_model_per_ladder_arm"] = 1
    config["prereg_id"] = "amended"
    config["paths"]["carry_forward"] = "carry.json"
    answer = {
        "factors": [
            {
                "name": "invented",
                "min": 0,
                "max": 1,
                "unit": "mM",
                "objective_rationale": "Synthetic fixture",
            }
        ],
        "excluded": [],
        "objectives_addressed": ["biomass", "nd_depletion"],
        "notes": "Synthetic fixture",
    }
    stream, native, _ = trace()
    stream = [stream[0], {"type": "turn.started"}, *calls, *stream[-2:]]
    stream[-2]["item"]["text"] = json.dumps(answer)
    native[4]["payload"]["content"][0]["text"] = json.dumps(answer)
    write_rows(work / "stream.jsonl", stream)
    write_rows(work / "native.jsonl", native)
    write_rows(work / "server_tool_calls.jsonl", receipts)
    write(work / "runtime.json", runtime)
    write(work / "schema.json", {"type": "object", "required": ["factors"]})
    write(work / "model_calls.jsonl", {"model": "test-model"})
    write(work / "answer.json", answer)
    raw.update(
        phase="ladder",
        arm="L3",
        trial_key="ladder:L3:primary:::0",
        status="INVALID_TRACE",
        exit_code=0,
        trace_errors=[
            "parent received an unverified specialist result",
            "parent specialist completions differ from registered roles/order",
        ],
        artifacts={
            str(path.relative_to(root)): digest(path) for path in retained_artifact_paths(work)
        },
    )
    del raw["case"]
    write(work / "record.json", raw)
    write(ledger, raw)
    carry = {
        "prereg_id": "amended",
        "runs": [
            {
                "run_id": raw["run_id"],
                "cohort": raw["cohort"],
                "prereg_commit": raw["prereg_commit"],
                "record_sha256": hashlib.sha256(
                    json.dumps(raw, sort_keys=True, allow_nan=False).encode()
                ).hexdigest(),
            }
        ],
        "recertify_delegation_rejection": [raw["run_id"]],
    }
    write(root / "carry.json", carry)
    return root, config, ledger, work, raw, carry


@pytest.mark.parametrize(
    "change",
    [None, "not_named", "unlisted", "duplicate", "overlap", "wrong_original_error", "no_rejection"],
)
def test_only_pinned_proved_rejection_is_recertified_without_rewriting(
    account, rejected_task, change
):
    from run_codex_program import validated_runs, retained_artifact_paths

    root, config, ledger, work, raw, carry = failed_delegation_account(account, rejected_task)
    if change == "not_named":
        carry["recertify_delegation_rejection"] = []
    elif change == "unlisted":
        carry["recertify_delegation_rejection"] = ["unknown"]
    elif change == "duplicate":
        carry["recertify_delegation_rejection"] *= 2
    elif change == "overlap":
        carry["recertify_presend_recovery"] = [raw["run_id"]]
    elif change == "wrong_original_error":
        raw["trace_errors"] = ["another failure"]
    elif change == "no_rejection":
        stream = [json.loads(line) for line in (work / "stream.jsonl").read_text().splitlines()]
        receipts = [
            json.loads(line) for line in (work / "server_tool_calls.jsonl").read_text().splitlines()
        ]
        write_rows(
            work / "stream.jsonl", [r for r in stream if r.get("item", {}).get("id") != "rejected"]
        )
        write_rows(work / "server_tool_calls.jsonl", [r for r in receipts if not r["failed"]])
        raw["artifacts"] = {
            str(path.relative_to(root)): digest(path) for path in retained_artifact_paths(work)
        }
    write(work / "record.json", raw)
    write(ledger, raw)
    carry["runs"][0]["record_sha256"] = hashlib.sha256(
        json.dumps(raw, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    write(root / "carry.json", carry)
    before = ledger.read_bytes()
    original = copy.deepcopy(raw)
    if change not in (None, "not_named"):
        with pytest.raises(ValueError, match="re-certification|eligible|rejection|overlapping"):
            validated_runs(root, config, [raw], "new-commit")
    else:
        result = validated_runs(root, config, [raw], "new-commit")[0]
        assert result["original_status"] == "INVALID_TRACE"
        assert result["status"] == ("INVALID_TRACE" if change == "not_named" else "VALID")
        assert result.get("infrastructure_retry") is None
        if change is None:
            assert result["delegation_argument_rejections"] == 1
            assert result["proposal_path"] == str((work / "answer.json").relative_to(root))
    assert raw == original
    assert ledger.read_bytes() == before
    assert json.loads((work / "record.json").read_text()) == original

"""Regression for #875: a named correction preserves raw records and unknown usage."""

from __future__ import annotations

import copy
import hashlib
import json

import pytest

from microgrowagents.analysis.agentic_evidence import digest
from tests.test_codex_cell_amendment import failed_account
from tests.test_codex_dispatch_audit import write_events
from tests.test_codex_provenance_registration import write_json
from tests.test_codex_reasoning_recovery import RECEIVE_RESET

pytest_plugins = ["tests.test_codex_provenance_registration"]


def reasoning_account(account):
    case = failed_account(account)
    root, config, ledger, work, raw, amendment, projection = case
    base = next((work / "trace").glob("*/manifest.json")).parent
    events = [json.loads(line) for line in (base / "trace.jsonl").read_text().splitlines()]
    item = {"type": "reasoning", "id": "received", "summary": [], "encrypted_content": "retained"}
    request = {
        "model": raw["model"],
        "input": [{"type": "message", "role": "user", "content": "probe"}],
    }
    retry = copy.deepcopy(request)
    retry["input"].append(item)
    write_json(base / events[0]["payload"]["request_payload"]["path"], retry)
    write_json(base / "payloads/failed-receive.json", request)
    partial = {
        "response_id": None,
        "upstream_request_id": None,
        "token_usage": None,
        "output_items": [item],
    }
    write_json(base / "payloads/partial-reasoning.json", partial)
    started, failed = copy.deepcopy(events[0]), copy.deepcopy(events[0])
    started["payload"].update(
        inference_call_id="failed-receive", request_payload={"path": "payloads/failed-receive.json"}
    )
    failed["payload"] = {
        "type": "inference_failed",
        "inference_call_id": "failed-receive",
        "error": RECEIVE_RESET,
        "upstream_request_id": None,
        "partial_response_payload": {"path": "payloads/partial-reasoning.json"},
    }
    events[:0] = [started, failed]
    for index, event in enumerate(events, 1):
        event["seq"] = index
    write_events(base, events)
    path = work / "native.jsonl"
    native = [json.loads(line) for line in path.read_text().splitlines()]
    native.insert(2, {"type": "response_item", "payload": item})
    path.write_text("".join(json.dumps(row) + "\n" for row in native))
    raw["trace_errors"] = [
        "dispatch inference did not complete",
        "dispatch inference coverage is incomplete",
    ]
    amendment["recertify_reasoning_recovery"] = amendment.pop("recertify_reported_cell_error")
    return case


@pytest.mark.parametrize(
    "change",
    [
        None,
        "raw_usage_claim",
        "unlisted",
        "duplicate",
        "overlap_presend",
        "overlap_cell",
        "wrong_error",
        "wrong_phase",
        "wrong_arm",
        "wrong_exit",
        "projection_missing",
        "projection_hash",
        "projection_value",
        "projection_inside_session",
        "native_receipt",
    ],
)
def test_reasoning_correction_requires_pinned_identity_and_derived_projection(account, change):
    from run_codex_program import retained_artifact_paths, validated_runs

    root, config, ledger, work, raw, amendment, projection = reasoning_account(account)
    entry = amendment["recertify_reasoning_recovery"][0]
    if change == "raw_usage_claim":
        raw["dispatch_unreported_usage_inferences"] = 0
    elif change == "unlisted":
        entry["run_id"] = "another"
    elif change == "duplicate":
        amendment["recertify_reasoning_recovery"].append(copy.deepcopy(entry))
    elif change == "overlap_presend":
        amendment["recertify_presend_recovery"] = [raw["run_id"]]
    elif change == "overlap_cell":
        amendment["recertify_reported_cell_error"] = [copy.deepcopy(entry)]
    elif change == "wrong_error":
        raw["trace_errors"].append("additional failure")
    elif change == "wrong_phase":
        raw["phase"] = "fault"
    elif change == "wrong_arm":
        raw["arm"] = "L3"
    elif change == "wrong_exit":
        raw["exit_code"] = 1
    elif change == "projection_missing":
        projection.unlink()
    elif change == "projection_hash":
        entry["projection"]["sha256"] = "changed"
    elif change == "projection_value":
        write_json(projection, {"conclusion_class": "different"})
        entry["projection"]["sha256"] = digest(projection)
    elif change == "projection_inside_session":
        target = work / "derived.json"
        target.write_bytes(projection.read_bytes())
        entry["projection"]["path"] = str(target.relative_to(root))
    elif change == "native_receipt":
        p = work / "native.jsonl"
        p.write_text(
            p.read_text().replace(
                '"encrypted_content": "retained"', '"encrypted_content": "changed"'
            )
        )
    raw["artifacts"] = {str(p.relative_to(root)): digest(p) for p in retained_artifact_paths(work)}
    write_json(work / "record.json", raw)
    write_json(ledger, raw)
    original = ledger.read_bytes()
    amendment["runs"] = [
        {
            "run_id": raw["run_id"],
            "cohort": raw["cohort"],
            "prereg_commit": raw["prereg_commit"],
            "record_sha256": hashlib.sha256(
                json.dumps(raw, sort_keys=True, allow_nan=False).encode()
            ).hexdigest(),
        }
    ]
    amendment["register_prefix"] = {
        "path": str(ledger.relative_to(root)),
        "size_bytes": len(original),
        "sha256": digest(ledger),
    }
    write_json(root / "carry.json", amendment)
    if change not in {None, "raw_usage_claim"}:
        with pytest.raises(ValueError):
            validated_runs(root, config, [raw], "new-commit")
    else:
        row = validated_runs(root, config, [raw], "new-commit")[0]
        assert row["status"] == "VALID" and row["original_status"] == "INVALID_TRACE"
        assert row["dispatch_reasoning_recoveries"] == 1
        assert row["dispatch_unreported_usage_inferences"] == 1
        assert row["decisions_path"] == str(projection.relative_to(root))
        assert row["artifacts"] == {**raw["artifacts"], row["decisions_path"]: digest(projection)}
    assert ledger.read_bytes() == original
    assert json.loads((work / "record.json").read_text()) == raw

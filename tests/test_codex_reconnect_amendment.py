"""Named reconnect recertification preserves the immutable failed record (#904)."""

from __future__ import annotations

import copy
import hashlib
import json

import pytest

from microgrowagents.analysis.agentic_evidence import digest
from tests.test_codex_provenance_registration import write_json
from tests.test_codex_reconnect_diagnostics import chained_account

pytest_plugins = ["tests.test_codex_provenance_registration"]


@pytest.mark.parametrize(
    "change",
    [
        None,
        "raw_usage_claim",
        "unlisted",
        "duplicate",
        "overlap_presend",
        "overlap_reasoning",
        "overlap_rejection",
        "overlap_infrastructure",
        "wrong_error",
        "wrong_phase",
        "wrong_arm",
        "wrong_exit",
        "projection_missing",
        "projection_hash",
        "projection_value",
        "projection_inside_session",
    ],
)
def test_reconnect_recertification_requires_named_pins_and_an_unchanged_projection(account, change):
    from run_codex_program import retained_artifact_paths, validated_runs

    root, config, ledger, work, raw, amendment, projection = chained_account(account)
    entry = amendment["recertify_reconnect_chain"][0]
    if change == "raw_usage_claim":
        raw["dispatch_unreported_usage_inferences"] = 0
    elif change == "unlisted":
        entry["run_id"] = "unlisted"
    elif change == "duplicate":
        amendment["recertify_reconnect_chain"].append(copy.deepcopy(entry))
    elif change == "overlap_presend":
        amendment["recertify_presend_recovery"] = [raw["run_id"]]
    elif change == "overlap_reasoning":
        amendment["recertify_reasoning_recovery"] = [copy.deepcopy(entry)]
    elif change == "overlap_rejection":
        amendment["recertify_delegation_rejection"] = [raw["run_id"]]
    elif change == "overlap_infrastructure":
        amendment["infrastructure_retries"] = [
            {"run_id": raw["run_id"], "trial_key": raw["trial_key"]}
        ]
    elif change == "wrong_error":
        raw["trace_errors"].append("unrelated execution failure")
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
    raw["artifacts"] = {
        str(path.relative_to(root)): digest(path) for path in retained_artifact_paths(work)
    }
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
        assert row["original_trace_errors"] == raw["trace_errors"]
        assert row["dispatch_reasoning_recoveries"] == row["dispatch_empty_receive_recoveries"] == 1
        assert row["dispatch_unreported_usage_inferences"] == 2
        assert len(row["dispatch_reconnect_diagnostics"]) == 1
        assert row["decisions_path"] == str(projection.relative_to(root))
        assert row["artifacts"] == {**raw["artifacts"], row["decisions_path"]: digest(projection)}
    assert ledger.read_bytes() == original
    assert json.loads((work / "record.json").read_text()) == raw

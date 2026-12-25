"""Diagnose accepted unit strings without rewriting the frozen comparison (#896)."""

import copy
import json
import sys
from pathlib import Path

import pytest

from microgrowagents.analysis.agentic_evidence import digest, verify_bundle
from microgrowagents.analysis.agentic_results import score_proposal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/prereg"))
from audit_unit_compatibility import audit_proposal, write_audit  # noqa: E402
from score_program import seal_report  # noqa: E402


def proposal(unit="mM in final medium"):
    return {"factors": [{"name": "Methanol", "min": 1, "max": 10, "unit": unit,
                         "objective_rationale": "Synthetic formatting fixture"}]}


def reference():
    return {"winners_mM": {"w": {"Methanol": 5}}, "base_mM": {"Methanol": 0},
            "issue_named_winners": ["w"], "indices": {"primary": {"Methanol": 0.2}},
            "active_threshold": 0.15, "indeterminate_floor": 0.1,
            "historical_factors": ["Methanol"]}


def test_annotated_units_remain_unscorable_and_original_response_is_unchanged():
    answer = proposal()
    before = copy.deepcopy(answer)
    result = audit_proposal(answer, reference(), {})
    assert answer == before
    assert result["frozen_reachability"]["fraction"] is None
    assert result["blocking_factor_indices"] == [0]
    row = result["factors"][0]
    assert row["unit"] == "mM in final medium"
    assert row["molar_range_mM"] is None
    assert row["matched_winner_coordinates"] == ["Methanol"]
    assert result["unknown_default_coordinates"] == []


@pytest.mark.parametrize("unit, bounds", [("mM", [1, 10]), ("µM", [0.001, 0.01])])
def test_bare_units_use_the_exact_frozen_converter(unit, bounds):
    result = audit_proposal(proposal(unit), reference(), {})
    assert result["factors"][0]["molar_range_mM"] == pytest.approx(bounds)
    assert result["blocking_factor_indices"] == []
    assert result["frozen_reachability"]["fraction"] == (1 if unit == "mM" else 0)


def test_unmatched_factor_unit_is_not_misidentified_as_a_missing_coordinate():
    answer = proposal()
    answer["factors"][0]["name"] = "Synthetic unrelated factor"
    result = audit_proposal(answer, reference(), {})
    assert result["factors"][0]["molar_range_mM"] is None
    assert result["factors"][0]["matched_winner_coordinates"] == []
    assert result["blocking_factor_indices"] == []
    assert result["frozen_reachability"]["fraction"] == 0


def test_absent_default_is_reported_separately_from_an_unmapped_unit():
    ref = reference()
    ref["base_mM"] = {}
    result = audit_proposal({"factors": []}, ref, {})
    assert result["unknown_default_coordinates"] == ["Methanol"]
    assert result["blocking_factor_indices"] == []
    assert result["frozen_reachability"]["fraction"] is None


def test_phosphate_mass_mixture_remains_unscorable_without_guessing_a_mass():
    answer = proposal("g/L")
    answer["factors"][0]["name"] = "Total phosphate"
    ref = reference()
    ref["winners_mM"] = {"w": {"Total_Phosphate": 5}}
    result = audit_proposal(answer, ref, {"total phosphate": 100})
    assert result["blocking_factor_indices"] == [0]
    assert result["frozen_reachability"]["fraction"] is None


def complete_report(root):
    ref, answer = reference(), proposal()
    exclusions = {"scored": []}
    path = root / "answer.json"
    path.write_text(json.dumps(answer))
    run = {"run_id": "synthetic-1", "phase": "ladder", "arm": "L1",
           "model_group": "primary", "replicate": 0, "status": "VALID",
           "proposal_path": "answer.json", "artifacts": {"answer.json": digest(path)}}
    ledger = root / "run_register.jsonl"
    ledger.write_text(json.dumps(run) + "\n")
    report = root / "scored"
    report.mkdir()
    (report / "summary.json").write_text(json.dumps({"status": "MEASURED",
        "claims": {"primary": {"primary": {"status": "UNSCORABLE"}}}}))
    identity = {key: run[key] for key in ("run_id", "arm", "model_group", "replicate")}
    (report / "ladder_runs.json").write_text(json.dumps([
        {**identity, **score_proposal(answer, ref, exclusions, {})}]))
    seal_report(report, ledger, root, "a" * 40, digest(ledger))
    return report, [run], ref, exclusions


def test_diagnostic_is_sealed_separately_and_retains_unscorable_claim_status(tmp_path):
    report, runs, ref, exclusions = complete_report(tmp_path)
    before = {p.name: p.read_bytes() for p in report.iterdir()}
    output = tmp_path / "unit-diagnostic"
    write_audit(report, output, tmp_path, runs, ref, exclusions, {})
    assert {p.name: p.read_bytes() for p in report.iterdir()} == before
    assert not verify_bundle(output)
    summary = json.loads((output / "summary.json").read_text())
    assert summary["status"] == "POST_HOC_DIAGNOSTIC"
    assert summary["ladder_rows"] == summary["rows_with_blocking_units"] == 1
    assert summary["registered_claim_statuses"] == {"primary": {"primary": "UNSCORABLE"}}
    assert summary["source_report_manifest_sha256"] == digest(report / "MANIFEST.json")
    with pytest.raises(FileExistsError):
        write_audit(report, output, tmp_path, runs, ref, exclusions, {})


@pytest.mark.parametrize("drift", ["report", "ledger", "answer", "scores", "missing", "duplicate"])
def test_diagnostic_refuses_drift_or_wrong_inventory_before_writing(tmp_path, drift):
    report, runs, ref, exclusions = complete_report(tmp_path)
    if drift == "report":
        (report / "summary.json").write_text("{}")
    elif drift == "ledger":
        (tmp_path / "run_register.jsonl").write_text("{}\n")
    elif drift == "answer":
        (tmp_path / "answer.json").write_text(json.dumps(proposal("mM")))
    elif drift == "scores":
        ref["historical_factors"] = []
    elif drift == "missing":
        runs.clear()
    else:
        runs.append(dict(runs[0]))
    output = tmp_path / "unit-diagnostic"
    with pytest.raises(ValueError):
        write_audit(report, output, tmp_path, runs, ref, exclusions, {})
    assert not output.exists()


def test_diagnostic_refuses_to_write_into_the_original_report(tmp_path):
    report, runs, ref, exclusions = complete_report(tmp_path)
    with pytest.raises(ValueError, match="separate"):
        write_audit(report, report / "new", tmp_path, runs, ref, exclusions, {})

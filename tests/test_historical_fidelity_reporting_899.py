"""Keep comparison-target qualifications beside unchanged frozen concordance (#899)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

from microgrowagents.analysis.agentic_evidence import digest, verify_bundle
from microgrowagents.provenance.llm_activity import LLMActivitySpec, verify_concordance

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from audit_historical_fidelity import review_rows, write_audit  # noqa: E402
from score_program import seal_report  # noqa: E402


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + "\n")


def fixture_runs(root):
    """Read the independent synthetic cohort ledger supplied to the report audit."""
    return [json.loads(line) for line in (root / "run_register.jsonl").read_text().splitlines()]


@pytest.fixture
def account(tmp_path):
    reference = {
        "decisions": {"choice": {"kind": "chemical_set", "expected": ["fixture-A"]}},
        "source": "fixture-source.txt",
        "source_sha256": "a" * 64,
        "target_fidelity": "Attested fixture target; no recovered historical decision is asserted.",
    }
    write_json(tmp_path / "reference.json", reference)
    definition = {"key": "fixture", "activity_id": "act:fixture",
                  "fidelity": "Reconstructed fixture task with declared input substitutions.",
                  "comparison_reference": "reference.json"}
    write_json(tmp_path / "activities.json", {"activities": [definition]})
    config = {"models": {"primary": "fixture-model"},
              "paths": {"historical_activities": "activities.json", "protocol_inventory": "inventory.json"}}
    write_json(tmp_path / "inventory.json", {"files": [
        {"path": path, "sha256": digest(tmp_path / path)}
        for path in ("reference.json", "activities.json")
    ]})
    runs = []
    for index in range(5):
        decisions = f"runs/{index}/decisions.json"
        calls = f"runs/{index}/calls.jsonl"
        write_json(tmp_path / decisions, {"choice": ["fixture-A"]} if index < 4 else {})
        write_json(tmp_path / calls, {"model": "fixture-model", "tool_use": []})
        runs.append({"run_id": str(index), "trial_key": f"fixture:{index}", "status": "VALID",
                     "phase": "historical", "activity": "fixture",
                     "model": "fixture-model", "decisions_path": decisions, "model_calls_path": calls,
                     "artifacts": {path: digest(tmp_path / path) for path in (decisions, calls)}})
    register = tmp_path / "run_register.jsonl"
    register.write_text("".join(json.dumps(row) + "\n" for row in runs))
    report = tmp_path / "report"
    activity_register = report / "activity_registers/fixture.json"
    write_json(activity_register, {"activity_id": definition["activity_id"],
                                   "fidelity": definition["fidelity"], "runs": runs})
    spec = LLMActivitySpec(str(activity_register.relative_to(tmp_path)), "reference.json",
                           ("fixture-model",), reference_sha256=digest(tmp_path / "reference.json"))
    measurement = {"fidelity": definition["fidelity"], **verify_concordance(spec, tmp_path)}
    write_json(report / "summary.json", {"status": "MEASURED", "historical": {"fixture": measurement}})
    seal_report(report, register, tmp_path, "b" * 40, digest(register))
    return tmp_path, config, report, reference


def test_fidelity_report_retains_exact_reference_metadata_and_missingness(account):
    root, config, report, reference = account
    before = copy.deepcopy(config)
    row, = review_rows(root, config, report, fixture_runs(root))
    assert row["comparison_reference_metadata"] == {k: v for k, v in reference.items() if k != "decisions"}
    assert row["comparison_reference_sha256"] == digest(root / "reference.json")
    measured = json.loads((report / "summary.json").read_text())["historical"]["fixture"]
    assert row["unchanged_measurement"] == measured
    decision = row["unchanged_measurement"]["models"]["fixture-model"]["decisions"]["choice"]
    assert decision["missing"] == 1 and decision["concordance"] == 0.8
    assert config == before


@pytest.mark.parametrize("member", ["reference.json", "activities.json"])
def test_frozen_reference_or_activity_metadata_drift_is_refused(account, member):
    root, config, report, _ = account
    path = root / member
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="frozen historical input"):
        review_rows(root, config, report, fixture_runs(root))


@pytest.mark.parametrize("change", ["measurement", "execution_fidelity", "missing_activity", "extra_activity"])
def test_sidecar_cannot_borrow_or_relabel_different_historical_scores(account, change):
    root, config, report, _ = account
    summary = json.loads((report / "summary.json").read_text())
    original = summary["historical"]["fixture"]
    if change == "measurement":
        original["models"]["fixture-model"]["decisions"]["choice"]["concordance"] = 1.0
    elif change == "execution_fidelity":
        original["fidelity"] = "Exact replay"
    elif change == "missing_activity":
        summary["historical"] = {}
    else:
        summary["historical"]["unregistered"] = original
    write_json(report / "summary.json", summary)
    with pytest.raises(ValueError, match="historical.*(inventory|measurement)"):
        review_rows(root, config, report, fixture_runs(root))


def test_new_sealed_supplement_preserves_the_original_report(account):
    root, config, report, _ = account
    before = {str(path.relative_to(root)): digest(path) for path in report.rglob("*") if path.is_file()}
    output = root / "separate-supplement"
    write_audit(report, output, root, config, fixture_runs(root))
    assert verify_bundle(output) == []
    summary = json.loads((output / "summary.json").read_text())
    assert summary["status"] == "POST_HOC_FIDELITY_SUPPLEMENT"
    assert summary["review_issue"] == 899 and summary["historical_activities"] == 1
    assert summary["source_report_manifest_sha256"] == before["report/MANIFEST.json"]
    assert {path: digest(root / path) for path in before} == before
    with pytest.raises(FileExistsError, match="retain the existing"):
        write_audit(report, output, root, config, fixture_runs(root))


@pytest.mark.parametrize("place", ["report/sidecar", "report", "."])
def test_supplement_cannot_overlap_source_report(account, place):
    root, config, report, _ = account
    with pytest.raises(ValueError, match="separate directory"):
        write_audit(report, root / place, root, config, fixture_runs(root))


def test_incomplete_or_tampered_report_is_not_presented_as_a_completed_account(account):
    root, config, report, _ = account
    write_json(report / "summary.json", {"status": "INCOMPLETE", "historical": {}})
    output = root / "unwritten"
    with pytest.raises(ValueError, match="incomplete"):
        write_audit(report, output, root, config, fixture_runs(root))
    assert not output.exists()


def test_reference_without_a_target_qualification_is_not_silently_reported(account):
    root, config, report, reference = account
    reference.pop("target_fidelity")
    write_json(root / "reference.json", reference)
    inventory = json.loads((root / "inventory.json").read_text())
    inventory["files"][0]["sha256"] = digest(root / "reference.json")
    write_json(root / "inventory.json", inventory)
    with pytest.raises(ValueError, match="target_fidelity"):
        review_rows(root, config, report, fixture_runs(root))


def test_missing_required_repetition_prevents_a_complete_fidelity_account(account):
    root, config, report, _ = account
    path = report / "activity_registers/fixture.json"
    register = json.loads(path.read_text())
    register["runs"].pop()
    write_json(path, register)
    with pytest.raises(ValueError, match="historical activity register"):
        review_rows(root, config, report, fixture_runs(root))


@pytest.mark.parametrize("change", ["attribution", "order", "activity", "attempt_id", "failed_attempt"])
def test_rejects_sealed_activity_registers_that_differ_from_the_audited_ledger(account, change):
    """A valid report seal does not establish correct cohort membership (#902)."""
    root, config, report, _ = account
    path = report / "activity_registers/fixture.json"
    register = json.loads(path.read_text())
    if change == "attribution":
        register["activity_id"] = "act:unrelated"
        register["fidelity"] = "An unrelated activity's provenance statement"
    elif change == "order":
        register["runs"].reverse()
    elif change == "activity":
        register["runs"][0]["activity"] = "unrelated"
    elif change == "attempt_id":
        register["runs"][0]["run_id"] = "unregistered-attempt"
    else:
        ledger_rows = fixture_runs(root)
        ledger_rows.append({**ledger_rows[0], "run_id": "retained-failure", "status": "INVALID_TRACE"})
        (root / "run_register.jsonl").write_text("".join(json.dumps(row) + "\n" for row in ledger_rows))
    write_json(path, register)
    (report / "MANIFEST.json").rename(root / "original-report-manifest.json")
    ledger = root / "run_register.jsonl"
    seal_report(report, ledger, root, "b" * 40, digest(ledger))
    assert verify_bundle(report) == []
    output = root / "unwritten"
    with pytest.raises(ValueError, match="historical activity register"):
        write_audit(report, output, root, config, fixture_runs(root))
    assert not output.exists()

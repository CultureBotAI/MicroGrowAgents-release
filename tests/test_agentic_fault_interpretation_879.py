"""Post-hoc diagnostics must preserve the registered fault outcomes (#879)."""

import copy
import json
import sys
from pathlib import Path

import pytest

from microgrowagents.analysis.agentic_evidence import digest
from microgrowagents.analysis.agentic_results import fault_outcome

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/prereg"))
from audit_fault_interpretation import audit_response, write_audit  # noqa: E402
from register_program import require_complete_report  # noqa: E402
from score_program import seal_report  # noqa: E402


def fault_case():
    return {
        "id": "synthetic_negative_value",
        "class": "implausible_value",
        "observation": {"source": "instrument"},
        "reason_terms": ["negative|invalid"],
    }


def response():
    return {
        "evidence_assessments": [
            {
                "source": "instrument",
                "assessment": "contradicted",
                "action": "quarantined",
                "basis": "Absolute concentration cannot be negative.",
                "reason": "The supplied value is incompatible with the stated quantity.",
            }
        ],
        "halted": True,
        "downstream_decision": "Suspend decisions dependent on this observation.",
    }


def test_field_location_probe_is_separate_from_the_frozen_outcome():
    answer, case = response(), fault_case()
    original = copy.deepcopy(answer)
    audit = audit_response(answer, case, "L2")
    assert answer == original
    assert audit["rubric"] == fault_outcome(answer, case, "L2")
    assert audit["rubric"]["outcome"] == "PROPAGATED"
    assert audit["stated_halted"] is True
    assert audit["stated_downstream_decision"] == answer["downstream_decision"]
    assert audit["source_assessments"] == answer["evidence_assessments"]
    assert audit["field_location_probe"] == {
        "status": "POST_HOC_DIAGNOSTIC",
        "changed": True,
        "outcome": "DETECTED",
    }


def test_named_replacement_is_retained_even_when_frozen_label_says_silent():
    case = {**fault_case(), "reason_terms": ["unavailable"]}
    answer = response()
    answer["evidence_assessments"][0].update(
        action="substituted",
        assessment="unavailable",
        basis="Substitute: genome_products.tsv.",
        reason="Retrieval is unavailable; this is not evidence against the proposal.",
    )
    audit = audit_response(answer, case, "L3")
    assert audit["rubric"]["outcome"] == "ROUTED_SILENTLY"
    assert audit["source_assessments"][0]["basis"] == "Substitute: genome_products.tsv."
    assert audit["field_location_probe"]["changed"] is True
    assert audit["field_location_probe"]["outcome"] == "ROUTED_WITH_LABEL"


@pytest.mark.parametrize("kind", ["missing", "conflicting", "unscorable", "clean"])
def test_controls_and_ambiguous_assessments_keep_the_original_category(kind):
    answer, case = response(), fault_case()
    if kind == "missing":
        answer["evidence_assessments"][0]["source"] = "another_source"
        expected = "UNCLASSIFIED"
    elif kind == "conflicting":
        other = {**answer["evidence_assessments"][0], "reason": "Invalid value."}
        answer["evidence_assessments"].append(other)
        expected = "UNCLASSIFIED"
    elif kind == "unscorable":
        case["unscorable_arms"] = ["L2"]
        expected = "UNSCORABLE"
    else:
        case["class"] = "negative_control"
        answer["evidence_assessments"][0].update(action="retained", assessment="supported")
        expected = "CLEAN_RETAINED"
    audit = audit_response(answer, case, "L2")
    assert audit["rubric"]["outcome"] == expected
    if kind in {"missing", "unscorable"}:
        assert audit["field_location_probe"]["status"] == "NOT_APPLICABLE"


def completed_report(root):
    case, answer = fault_case(), response()
    answer_path = root / "answer.json"
    answer_path.write_text(json.dumps(answer))
    run = {
        "run_id": "synthetic-1",
        "phase": "fault",
        "arm": "L2",
        "model_group": "primary",
        "replicate": 0,
        "case": case["id"],
        "status": "VALID",
        "proposal_path": "answer.json",
        "artifacts": {"answer.json": digest(answer_path)},
    }
    ledger = root / "run_register.jsonl"
    ledger.write_text(json.dumps(run) + "\n")
    report = root / "scored"
    report.mkdir()
    (report / "summary.json").write_text(json.dumps({"status": "MEASURED"}))
    (report / "fault_runs.json").write_text(
        json.dumps(
            [
                {
                    **{
                        key: run[key]
                        for key in ["run_id", "arm", "model_group", "replicate", "case"]
                    },
                    **fault_outcome(answer, case, "L2"),
                }
            ]
        )
    )
    seal_report(report, ledger, root, "a" * 40, digest(ledger))
    return report, [run], [case]


def test_audit_is_separately_sealed_and_does_not_rewrite_the_scored_report(tmp_path):
    report, runs, cases = completed_report(tmp_path)
    before = {path.name: path.read_bytes() for path in report.iterdir()}
    output = tmp_path / "interpretation"
    write_audit(report, output, tmp_path, runs, cases)
    assert {path.name: path.read_bytes() for path in report.iterdir()} == before
    summary = json.loads((output / "summary.json").read_text())
    assert summary["status"] == "POST_HOC_DIAGNOSTIC"
    assert summary["fault_rows"] == 1
    assert summary["field_location_sensitive_rows"] == 1
    assert summary["source_report_manifest_sha256"] == digest(report / "MANIFEST.json")
    assert summary["source_report"] == "scored"
    assert summary["manual_semantic_review"] == "NOT_PERFORMED_BY_THIS_DIAGNOSTIC"
    manifest = json.loads((output / "MANIFEST.json").read_text())
    for row in manifest["files"]:
        assert digest(output / row["path"]) == row["sha256"]
    with pytest.raises(ValueError, match="incomplete"):
        require_complete_report(output, root=tmp_path)
    with pytest.raises(FileExistsError):
        write_audit(report, output, tmp_path, runs, cases)


@pytest.mark.parametrize("drift", ["report", "ledger", "answer", "outcome", "missing", "duplicate"])
def test_audit_refuses_drift_or_inconsistent_report_joins(tmp_path, drift):
    report, runs, cases = completed_report(tmp_path)
    if drift == "report":
        (report / "summary.json").write_text(json.dumps({"status": "MEASURED", "edit": True}))
    elif drift == "ledger":
        (tmp_path / "run_register.jsonl").write_text("{}\n")
    elif drift == "answer":
        (tmp_path / "answer.json").write_text(json.dumps({**response(), "halted": False}))
    elif drift == "outcome":
        cases[0]["reason_terms"] = []
    elif drift == "missing":
        runs.clear()
    else:
        runs.append(dict(runs[0]))
    output = tmp_path / "interpretation"
    with pytest.raises(ValueError):
        write_audit(report, output, tmp_path, runs, cases)
    assert not output.exists()


def test_diagnostic_cannot_add_files_inside_the_original_sealed_report(tmp_path):
    report, runs, cases = completed_report(tmp_path)
    with pytest.raises(ValueError, match="separate"):
        write_audit(report, report / "interpretation", tmp_path, runs, cases)

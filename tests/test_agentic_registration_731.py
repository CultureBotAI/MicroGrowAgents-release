"""Incomplete prospective trials cannot acquire a completed provenance account (#731)."""

import json
import sys
from pathlib import Path

import pytest
from microgrowagents.analysis.agentic_evidence import digest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/prereg"))
from register_program import require_complete_report  # noqa: E402
from score_program import audit_trial_inventory, seal_report  # noqa: E402


def test_missing_or_incomplete_program_is_not_registered_complete(tmp_path):
    with pytest.raises(FileNotFoundError):
        require_complete_report(tmp_path)
    (tmp_path / "summary.json").write_text(json.dumps({"status": "INCOMPLETE"}))
    with pytest.raises(ValueError, match="incomplete"):
        require_complete_report(tmp_path)


def test_a_completion_label_without_a_pinned_snapshot_is_not_sufficient(tmp_path):
    (tmp_path / "summary.json").write_text(json.dumps({"status": "MEASURED"}))
    with pytest.raises(ValueError, match="snapshot"):
        require_complete_report(tmp_path)


def test_unregistered_repetitions_cannot_replace_a_missing_model_arm():
    trials = [
        {"phase": "ladder", "arm": arm, "model_group": "primary", "replicate": 0}
        for arm in ["L1", "L2"]
    ]
    runs = [
        {
            **trial,
            "trial_key": f"ladder:{trial['arm']}:primary:::0",
            "run_id": str(index),
            "status": "VALID",
        }
        for index, trial in enumerate(trials)
    ]
    assert audit_trial_inventory(trials, runs)["status"] == "MEASURED"
    missing = audit_trial_inventory(trials, runs[:1])
    assert missing["status"] == "INCOMPLETE" and len(missing["missing"]) == 1
    replacement = {**runs[0], "run_id": "extra", "replicate": 1}
    replacement["trial_key"] = "ladder:L1:primary:::1"
    with pytest.raises(ValueError, match="unregistered"):
        audit_trial_inventory(trials, [runs[0], replacement])
    with pytest.raises(ValueError, match="inconsistent"):
        audit_trial_inventory(trials, [{**runs[0], "arm": "L2"}])
    with pytest.raises(ValueError, match="duplicate valid trial"):
        audit_trial_inventory(trials, [runs[0], {**runs[0], "run_id": "another"}])


def test_snapshot_rejects_report_or_source_register_drift(tmp_path):
    register = tmp_path / "run_register.jsonl"
    register.write_text("{}\n")
    report = tmp_path / "report"
    report.mkdir()
    summary = report / "summary.json"
    summary.write_text(json.dumps({"status": "MEASURED"}))
    source_sha = digest(register)
    seal_report(report, register, tmp_path, "a" * 40, source_sha)
    assert require_complete_report(report, root=tmp_path)["status"] == "MEASURED"
    register.write_text("{}\n{}\n")
    with pytest.raises(ValueError, match="run register"):
        require_complete_report(report, root=tmp_path)
    register.write_text("{}\n")
    summary.write_text(json.dumps({"status": "MEASURED", "edited": True}))
    with pytest.raises(ValueError, match="snapshot"):
        require_complete_report(report, root=tmp_path)


def test_scoring_cannot_seal_a_register_changed_since_it_was_read(tmp_path):
    register = tmp_path / "register.jsonl"
    register.write_text("{}\n")
    source_sha = digest(register)
    report = tmp_path / "report"
    report.mkdir()
    register.write_text("{}\n{}\n")
    with pytest.raises(ValueError, match="changed while scoring"):
        seal_report(report, register, tmp_path, "a" * 40, source_sha)
    assert not (report / "MANIFEST.json").exists()

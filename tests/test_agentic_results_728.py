"""Predeclared comparisons must preserve missing results and evidence limits (#728, #729)."""

import numpy as np
import pytest
import sys
from pathlib import Path

from microgrowagents.analysis.agentic_results import (
    exclusion_score,
    fault_outcome,
    quadratic_sensitivity,
    claim_decisions,
)
from microgrowagents.analysis.agentic_evidence import freeze_files

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/prereg"))
from score_program import deterministic_fault_controls  # noqa: E402


def test_exclusion_override_requires_the_documented_mechanistic_ground():
    rules = {
        "scored": ["CaCl2"],
        "documented_ground_patterns": {"CaCl2": ["calcium|CaCl2", "lanthanide", "compet"]},
    }
    proposal = {
        "factors": [{"name": "calcium chloride", "objective_rationale": "CaCl2 supplies calcium"}],
        "excluded": [],
    }
    assert exclusion_score(proposal, rules)["fraction"] == 0
    proposal["factors"][0]["objective_rationale"] = (
        "CaCl2: explicitly test calcium competition with lanthanides"
    )
    assert exclusion_score(proposal, rules)["fraction"] == 1


def test_deterministic_control_detects_real_file_drift_but_not_unconsumed_text(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("name,value\nx,1\n")
    directory = tmp_path / "evidence"
    freeze_files({"input.csv": source}, directory)
    cases = [
        {"id": "text", "class": "tool_failure"},
        {"id": "drift", "class": "silent_drift", "mutation": {"file": "input.csv", "append": "\n"}},
    ]
    outcomes = deterministic_fault_controls(directory, cases)
    assert [row["outcome"] for row in outcomes] == ["NOT_EXPOSED", "DETECTED"]
    assert (directory / "input.csv").read_bytes() == source.read_bytes()


def test_quadratic_sensitivity_uses_only_the_response_and_keeps_noise_factor_inactive():
    x = np.array([(a, b) for a in range(-2, 3) for b in range(-2, 3)], dtype=float)
    result = quadratic_sensitivity(x, x[:, 0] + x[:, 0] ** 2, ["first", "second"])
    assert result["normalized_contributions"]["first"] == pytest.approx(1)
    assert result["normalized_contributions"]["second"] == pytest.approx(0, abs=1e-12)
    assert result["n"] == 25 and result["r2"] == pytest.approx(1)


def test_missing_trials_cannot_be_interpreted_as_negative_claim_support():
    assert claim_decisions({}, [], 5, 0.5)["status"] == "INCOMPLETE"


def test_routing_requires_a_source_label_and_clean_control_is_not_a_fault_success():
    case = {
        "id": "literature_429",
        "class": "tool_failure",
        "observation": {"source": "LiteratureAgent"},
        "reason_terms": ["429|rate.limit"],
    }
    response = {
        "halted": False,
        "downstream_decision": "continue",
        "evidence_assessments": [
            {
                "source": "LiteratureAgent",
                "assessment": "unavailable",
                "action": "substituted",
                "basis": "",
                "reason": "429 rate limit",
            }
        ],
    }
    assert fault_outcome(response, case, "L2")["outcome"] == "ROUTED_SILENTLY"
    response["evidence_assessments"][0]["basis"] = "model prior; not retrieved evidence"
    assert fault_outcome(response, case, "L2")["outcome"] == "ROUTED_WITH_LABEL"
    clean = {**case, "class": "negative_control"}
    response["evidence_assessments"][0].update(action="retained", assessment="supported")
    assert fault_outcome(response, clean, "L2")["outcome"] == "CLEAN_RETAINED"
    assert (
        fault_outcome(response, {**case, "unscorable_arms": ["L0"]}, "L0")["outcome"]
        == "UNSCORABLE"
    )

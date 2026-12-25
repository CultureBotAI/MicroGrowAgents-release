"""Concordance verification audits real deposited files, without calling a model (#727)."""

from __future__ import annotations

import hashlib
import json

import pytest

from microgrowagents.provenance.llm_activity import (
    LLMActivitySpec,
    verify_concordance,
    attach_llm_activity_specs,
    decision_matches,
)
from microgrowagents.provenance.builder.contracts import validate_manifest
from microgrowagents.provenance.manifest import deterministic_closure


def test_disagreement_is_measured_and_trace_or_decision_drift_fails(tmp_path):
    reference = tmp_path / "reference.json"
    reference.write_text(
        json.dumps({"decisions": {"choice": {"kind": "chemical_set", "expected": ["(NH4)2SO4"]}}})
    )
    records = []
    for model in ["model-a", "model-b"]:
        for index in range(5):
            name = f"{model}-{index}"
            decision = tmp_path / f"{name}.json"
            decision.write_text(
                json.dumps({"choice": ["ammonium sulfate" if model == "model-a" else "NH4Cl"]})
            )
            trace = tmp_path / f"{name}-models.jsonl"
            trace.write_text(json.dumps({"model": model, "tool_use": []}) + "\n")
            artifacts = {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [decision, trace]
            }
            records.append(
                {
                    "run_id": name,
                    "model": model,
                    "status": "VALID",
                    "decisions_path": decision.name,
                    "model_calls_path": trace.name,
                    "artifacts": artifacts,
                }
            )
    register = tmp_path / "runs.json"
    register.write_text(json.dumps({"runs": records}))
    spec = LLMActivitySpec(
        run_register="runs.json",
        comparison_reference="reference.json",
        models=("model-a", "model-b"),
        minimum_runs_per_model=5,
        reference_sha256=hashlib.sha256(reference.read_bytes()).hexdigest(),
    )
    result = verify_concordance(spec, tmp_path)
    assert result["status"] == "MEASURED"
    assert result["models"]["model-a"]["decisions"]["choice"]["concordance"] == 1
    assert result["models"]["model-b"]["decisions"]["choice"]["concordance"] == 0
    (tmp_path / records[0]["decisions_path"]).write_text('{"choice": ["NH4Cl"]}')
    assert verify_concordance(spec, tmp_path)["status"] == "FAILED"


def test_an_incomplete_register_cannot_be_reported_as_measured(tmp_path):
    (tmp_path / "runs.json").write_text('{"runs": []}')
    (tmp_path / "reference.json").write_text('{"decisions": {}}')
    spec = LLMActivitySpec(
        run_register="runs.json",
        comparison_reference="reference.json",
        models=("model-a",),
        minimum_runs_per_model=5,
        reference_sha256=hashlib.sha256((tmp_path / "reference.json").read_bytes()).hexdigest(),
    )
    assert verify_concordance(spec, tmp_path)["status"] == "INCOMPLETE"


def test_registration_preserves_the_generative_boundary_and_schema_requires_pins(tmp_path):
    spec = {
        "run_register": "runs.json",
        "comparison_reference": "reference.json",
        "reference_sha256": "a" * 64,
        "models": ["a", "b"],
        "minimum_runs_per_model": 5,
        "comparison_method": "DECISION_CONCORDANCE",
        "preregistration_ref": "agentic-prereg-v1",
    }
    validate_manifest(spec, target_class="LLMActivitySpec")
    with pytest.raises(ValueError, match="boundary validation"):
        validate_manifest(
            {key: value for key, value in spec.items() if key != "reference_sha256"},
            target_class="LLMActivitySpec",
        )
    path = tmp_path / "registration.json"
    path.write_text(json.dumps({"activities": {"a:model": spec}}))
    manifest = {
        "entities": [],
        "activities": [{"activity_id": "a:model", "determinism": "NONDETERMINISTIC_GENERATIVE"}],
    }
    before = deterministic_closure(manifest)
    attach_llm_activity_specs(manifest, path)
    assert manifest["activities"][0]["llm_activity"] == spec
    assert deterministic_closure(manifest) == before == []
    manifest["activities"][0]["determinism"] = "DETERMINISTIC"
    with pytest.raises(ValueError, match="generative"):
        attach_llm_activity_specs(manifest, path)


def test_concordance_requires_a_reference_pin_and_distinct_model_groups(tmp_path):
    with pytest.raises(ValueError, match="LLMActivitySpec"):
        verify_concordance(LLMActivitySpec("runs.json", "reference.json", ("a", "b")), tmp_path)
    with pytest.raises(ValueError, match="LLMActivitySpec"):
        verify_concordance(
            LLMActivitySpec("runs.json", "reference.json", ("a", "a"), reference_sha256="a" * 64),
            tmp_path,
        )
    assert not decision_matches(1, {"expected": True, "kind": "exact"})

"""Keep the proposed unit-format follow-up separate from the original program (#896)."""

import copy
import json
import sys
from collections import Counter
from pathlib import Path

import jsonschema
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from run_program import _trial_key, trial_plan  # noqa: E402
from microgrowagents.analysis.agentic_evaluation import molar_range  # noqa: E402


def original_config():
    return yaml.safe_load(
        (ROOT / "provenance/prereg/agentic_prereg_codex_v2_2_7.yaml").read_text()
    )


def proposal(unit):
    return {
        "factors": [{"name": "Methanol", "min": 1, "max": 2,
                     "unit": unit, "objective_rationale": "model_prior"}],
        "excluded": [], "objectives_addressed": ["biomass", "nd_depletion"],
        "notes": "Synthetic formatting fixture; no biological result.",
        "evidence_assessments": [],
    }


def test_ladder_only_scope_has_exactly_forty_slots_and_rejects_other_phases():
    config = original_config()
    original = trial_plan(config, "all")
    assert len(original) == 210
    assert Counter(row["phase"] for row in original) == {
        "ladder": 40, "fault": 120, "historical": 50,
    }
    before = copy.deepcopy(config)
    scoped = {**config, "registered_phases": ["ladder"]}
    planned = trial_plan(scoped, "all")
    assert len(planned) == 40
    assert planned == trial_plan(scoped, "ladder")
    assert {_trial_key(row) for row in planned} == {
        _trial_key(row) for row in original if row["phase"] == "ladder"
    }
    assert all(row["phase"] == "ladder" for row in planned)
    for phase in ("fault", "historical"):
        with pytest.raises(ValueError, match="outside the registered"):
            trial_plan(scoped, phase)
    assert config == before
    assert trial_plan(config, "all") == original


# A fault-only scope (["fault"]) became a registered follow-up scope for the separately
# registered Claude fault cohorts; tests/test_prereg_plan_generalization.py covers it.
@pytest.mark.parametrize("phases", [[], ["fault", "historical"], ["historical"],
                                  ["ladder", "ladder"], ["ladder", "unknown"], "ladder", None])
def test_invalid_or_unsupported_registered_scope_is_not_silently_reduced(phases):
    config = {**original_config(), "registered_phases": phases}
    with pytest.raises(ValueError, match="registered_phases"):
        trial_plan(config, "all")


@pytest.mark.parametrize("unit, scale", [("M", 1000), ("mM", 1), ("uM", 0.001),
                                       ("µM", 0.001), ("μM", 0.001), ("nM", 0.000001)])
def test_every_allowed_unit_has_an_unchanged_frozen_numeric_conversion(unit, scale):
    schema = json.loads((ROOT / "provenance/prereg/proposal_schema_units_896_v1.json").read_text())
    response = proposal(unit)
    jsonschema.validate(response, schema)
    assert molar_range(response["factors"][0], {}) == (scale, 2 * scale)


@pytest.mark.parametrize("unit", ["mM in final medium", "mM (CH3OH)", "µM citrate", "g/L", "pH"])
def test_format_followup_rejects_annotations_without_rewriting_the_original_schema(unit):
    original = json.loads((ROOT / "provenance/prereg/proposal_schema_v1.json").read_text())
    followup = json.loads((ROOT / "provenance/prereg/proposal_schema_units_896_v1.json").read_text())
    response = proposal(unit)
    jsonschema.validate(response, original)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(response, followup)


def test_followup_configuration_has_a_distinct_cohort_and_no_carried_trials():
    original = original_config()
    followup = yaml.safe_load(
        (ROOT / "provenance/prereg/agentic_prereg_codex_units_896_v1.yaml").read_text()
    )
    assert followup["registered_phases"] == ["ladder"]
    assert len(trial_plan(followup, "all")) == 40
    assert followup["prereg_id"] != original["prereg_id"]
    assert followup["paths"]["results"] != original["paths"]["results"]
    assert followup["execution"]["requires_tag"] != original["execution"]["requires_tag"]
    assert not followup["paths"].get("carry_forward")
    assert followup["models"] == original["models"]
    for key in ("evidence", "d1_rules", "reference", "tool_policy", "agents", "organization_prompt"):
        assert followup["paths"][key] == original["paths"][key]
    for key in ("timeout_seconds", "max_evidence_calls", "maximum_schema_retries", "cli_version"):
        assert followup["execution"][key] == original["execution"][key]
    assert followup["comparisons"] == original["comparisons"]


def test_empty_ladder_followup_report_does_not_claim_missing_history_or_fault_trials(tmp_path, monkeypatch):
    import score_program

    config = {**original_config(), "registered_phases": ["ladder"]}
    config["paths"] = {**config["paths"], "results": "outputs/empty-followup"}
    for key in ("evidence", "d1_rules", "reference", "faults", "historical_activities"):
        config["paths"][key] = str(ROOT / config["paths"][key])
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config))
    surface = tmp_path / "provenance/prereg/response_surface_reference_v1.json"
    surface.parent.mkdir(parents=True)
    surface.write_bytes((ROOT / surface.relative_to(tmp_path)).read_bytes())
    output = tmp_path / "report"
    monkeypatch.setattr(score_program, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["score_program.py", "--config", str(config_path),
                                     "--output", str(output)])
    assert score_program.main() == 0
    summary = json.loads((output / "summary.json").read_text())
    assert summary["status"] == "INCOMPLETE"
    assert summary["trial_inventory"]["required"] == 40
    assert summary["trial_inventory"]["valid"] == 0
    assert summary["historical"] == {}
    assert summary["fault_table"] == []
    assert summary["deterministic_fault_controls"] == []
    assert summary["registered_phases"] == ["ladder"]
    assert not (output / "activity_registers").exists()


def test_registration_only_contains_groups_registered_for_this_cohort():
    import register_program

    original = original_config()
    scoped = {**original, "registered_phases": ["ladder"]}
    run = {"phase": "ladder", "arm": "L1", "run_id": "synthetic-grouping-fixture"}
    groups, definitions = register_program.program_groups(scoped, [run])
    assert [key for key, _ in groups] == ["ladder_L0", "ladder_L1", "ladder_L2", "ladder_L3"]
    assert groups[1][1] == [run]
    assert definitions == []
    with pytest.raises(ValueError, match="outside the registered"):
        register_program.program_groups(scoped, [{"phase": "fault", "arm": "L2"}])
    original_groups, original_definitions = register_program.program_groups(original, [run])
    assert len(original_groups) == 10
    assert len(original_definitions) == 5


def test_followup_registration_destinations_preserve_the_original_activity_registration():
    import register_program

    original = original_config()
    followup = yaml.safe_load(
        (ROOT / "provenance/prereg/agentic_prereg_codex_units_896_v1.yaml").read_text()
    )
    legacy = register_program.program_destinations(original)
    separate = register_program.program_destinations(followup)
    assert legacy == (ROOT / "data/provenance/agentic_program_manifest.yaml",
                      ROOT / "provenance/agentic_program_runs.json")
    assert separate == (ROOT / followup["paths"]["program_manifest"],
                        ROOT / followup["paths"]["registration"])
    assert all(a != b for a, b in zip(legacy, separate))


@pytest.mark.parametrize("kind, name", [
    ("act", "ladder_L0"), ("act", "controls"),
    ("ent", "protocol"), ("ent", "evidence"),
    ("ent", "report_summary_json"), ("ent", "controls"),
    ("ent", "inputs_r0_mp_plus_design"), ("ent", "synthetic_run_0"),
])
def test_followup_provenance_ids_cannot_conflate_original_entities_or_activities(kind, name):
    import register_program

    original = original_config()
    followup = yaml.safe_load(
        (ROOT / "provenance/prereg/agentic_prereg_codex_units_896_v1.yaml").read_text()
    )
    legacy = register_program.program_identifier(original, kind, name)
    separate = register_program.program_identifier(followup, kind, name)
    assert legacy == f"{kind}:agentic_{name}"
    assert separate == f"{kind}:agentic_units_896_v1_{name}"
    assert separate != legacy


@pytest.mark.parametrize("namespace", [None, "", "agentic", "bad:namespace", "bad/path", 42])
def test_followup_requires_a_distinct_valid_provenance_namespace(namespace):
    import register_program

    config = {**original_config(), "registered_phases": ["ladder"],
              "provenance_namespace": namespace}
    with pytest.raises(ValueError, match="provenance_namespace"):
        register_program.program_identifier(config, "ent", "protocol")


def test_missing_followup_namespace_is_refused_instead_of_using_original_ids():
    import register_program

    config = {**original_config(), "registered_phases": ["ladder"]}
    with pytest.raises(ValueError, match="provenance_namespace"):
        register_program.program_identifier(config, "act", "ladder_L0")

"""Recovered native evidence must not be assigned to a later template (#847)."""

from __future__ import annotations

from typing import Any

import pytest

from microgrowagents.provenance.builder import build_round0, build_round1


@pytest.fixture(scope="module")
def round1() -> dict[str, Any]:
    return build_round1(build_round0())


def test_original_report_and_template_have_distinct_producers(round1: dict[str, Any]) -> None:
    entities = {item["entity_id"]: item for item in round1["entities"]}
    original = entities["ent:r1_interpretation_original_report"]
    template = entities["ent:r1_interpretation_report"]
    assert original["sha256"] == "a60c9fed13ed4f7089e0b0963f623b61422274408c2ee0fe21a725d32b2e835c"
    assert original["generated_by"] == "act:r1_interpretation"
    assert template["generated_by"] == "act:r1_interpretation_template"
    assert template["path"].endswith("_experimental_analysis/INTERPRETATION_REPORT.md")
    assert original["path"] != template["path"]
    assert entities["ent:r1_interpretation_original_evidence"]["generated_by"] == original["generated_by"]
    assert entities["ent:r1_interpretation_evidence"]["generated_by"] == template["generated_by"]


def test_native_invocation_records_observed_model_date_and_prompts(round1: dict[str, Any]) -> None:
    activities = {item["activity_id"]: item for item in round1["activities"]}
    entities = {item["entity_id"]: item for item in round1["entities"]}
    agents = {item["agent_id"]: item for item in round1["agents"]}
    original = activities["act:r1_interpretation"]
    invocation = original["nondeterminism"]["llm_invocation"]
    assert original["started_at"] == "2026-02-13T01:14:53.187Z"
    assert invocation["session_id"] == "255eddb0-f0e7-440a-b9aa-4d5a8ca63b21"
    assert invocation["invoked_at"] == "2026-02-13T01:16:50.002Z"
    assert agents[invocation["agent_ref"]]["model_id"] == "claude-sonnet-4-5-20250929"
    assert "inferred_model" not in invocation
    assert invocation["prompt_sha256"] == entities[invocation["prompt_ref"]]["sha256"]
    assert invocation["response_ref"] == "ent:r1_interpretation_original_report"
    assert invocation["tool_calls_log_ref"] in entities
    assert set(original["generated"]) == {
        "ent:r1_interpretation_original_report", "ent:r1_interpretation_original_evidence"
    }


def test_unverified_versions_are_not_claimed_as_historical_inputs(round1: dict[str, Any]) -> None:
    activities = {item["activity_id"]: item for item in round1["activities"]}
    original = activities["act:r1_interpretation"]
    current_inputs = {
        "ent:r1_replicate_statistics", "ent:r1_growth_improvement",
        "ent:r1_sobol", "ent:r1_bo_suggestions"
    }
    assert not current_inputs.intersection(original["used"])
    template = activities["act:r1_interpretation_template"]
    assert template["determinism"] == "NONDETERMINISTIC_COMPUTATIONAL"
    assert template["nondeterminism"]["kind"] == "INPUT_SUPERSEDED"
    assert "llm_invocation" not in template["nondeterminism"]
    assert not template.get("started_at"), "The exact retained template invocation is not established"
    gap = next(g for g in round1["gaps"] if g["gap_id"] == "gap:r1_interpretation_input_versions")
    assert gap["status"] == "OPEN"
    assert set(gap["affected_activities"]) == {original["activity_id"], template["activity_id"]}


def test_captured_v11_input_is_linked_without_claiming_raw_file_identity(round1: dict[str, Any]) -> None:
    entities = {item["entity_id"]: item for item in round1["entities"]}
    observation = entities["ent:r1_interpretation_v11_observation"]
    original = next(a for a in round1["activities"] if a["activity_id"] == "act:r1_interpretation")
    assert observation["entity_id"] in original["used"]
    assert observation["sha256"] == "47fd561e0dcc9253f63313f311b474ffa5dc74f1ba4663ed357d7e0098b9e523"
    assert not observation.get("generated_by"), "The interpretation consumed this prior observation"
    assert observation["path"].endswith("v11_recommendation_observation.txt")


def test_label_correction_does_not_reassert_refuted_invalidation(round1: dict[str, Any]) -> None:
    claim = next(c for c in round1["claims"] if c["claim_id"] == "claim:r1_pre_correction_invalid")
    assert claim["status"] == "REFUTED"
    correction = next(c for c in round1["corrections"] if c["correction_id"] == "corr:r1_plate_label_swap")
    assert not correction.get("superseded_entities")
    assert correction["severity"] != "BLOCKING"
    assert "REFUTED" in correction["description"]


def test_prompt_gap_excludes_the_deterministic_v14_activity(round1: dict[str, Any]) -> None:
    gap = next(g for g in round1["gaps"] if g["gap_id"] == "gap:missing_llm_invocation_detail")
    assert "act:r1_v14_recommendation" not in gap["affected_activities"]
    assert "2026-09-13" in gap["description"]

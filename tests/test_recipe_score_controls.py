"""Controls for the registered complete-recipe score, and why every stored response scored 0.

scripts/adhoc/record_recipe_score_controls_20261203.py writes the record. The controls are recomputed
from tracked registration files. The 40 stored responses are local; with MGA_DATA_ROOT set to a checkout
that holds them, the whole record is recomputed.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import pytest

from scripts.adhoc import record_recipe_score_controls_20261203 as recorder

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("MGA_DATA_ROOT", ROOT))
RECORD = json.loads((ROOT / "provenance/reproduction/recipe_score_controls_2026-12-03.json").read_text(encoding="utf-8"))
ACCOUNT = json.loads((ROOT / "provenance/agentic_program_units_v1_1_execution_account.json").read_text(encoding="utf-8"))
SIX = ["(NH4)2SO4", "CoCl2", "PQQ", "methanol", "phosphate", "succinate"]


def test_controls_recompute_from_tracked_registration_files() -> None:
    assert recorder.controls() == RECORD["controls"]


def test_positive_control_scores_one_and_every_removal_scores_zero() -> None:
    controls = RECORD["controls"]
    assert controls["positive"]["recipe_score"] == 1.0
    assert sorted(controls["one_factor_removed"]) == SIX
    assert set(controls["one_factor_removed"].values()) == {0.0}
    by_size = controls["every_subset_by_number_of_factors"]
    assert [by_size[str(size)]["answers"] for size in range(1, 7)] == [6, 15, 20, 15, 6, 1]
    assert [by_size[str(size)]["highest_score"] for size in range(1, 7)] == [0.0] * 5 + [1.0]
    assert controls["targets_with_a_factor_at_its_starting_level"] == []


def test_positive_control_has_the_registered_response_format() -> None:
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((ROOT / "provenance/prereg/proposal_schema_units_896_v1.json").read_text(encoding="utf-8"))
    jsonschema.validate(recorder.positive_control(), schema)


def test_comparators_match_the_registered_scores() -> None:
    for name in ("H", "D1"):
        assert RECORD["controls"]["comparators"][name]["recipe_score"] == ACCOUNT["deterministic_scores"][name]["admissibility"]


def test_every_response_is_explained() -> None:
    rows = RECORD["responses"]["rows"]
    assert len(rows) == 40 and {row["registered_recipe_score"] for row in rows} == {0.0}
    assert Counter((row["arm"], row["model_group"]) for row in rows) == {
        (arm, group): 5 for arm in ("L0", "L1", "L2", "L3") for group in ("primary", "secondary")}
    for row in rows:
        assert sorted(row["design_factors_selected"] + row["design_factors_missing"]) == SIX
        assert row["design_factors_missing"] or row["targets_outside_a_selected_range"]
    counts = Counter(len(row["design_factors_selected"]) for row in rows)
    assert RECORD["responses"]["responses_by_number_of_design_factors_selected"] == {str(k): counts[k] for k in sorted(counts)}


def test_factor_scores_and_classes_match_the_registration() -> None:
    reference = json.loads((ROOT / "provenance/prereg/reference_v1.json").read_text(encoding="utf-8"))
    surfaces = json.loads((ROOT / "provenance/prereg/response_surface_reference_v1.json").read_text(encoding="utf-8"))
    scores = reference["indices"] | {name: row["normalized_contributions"] for name, row in surfaces["endpoints"].items()}
    registered = ACCOUNT["deterministic_scores"]["H"]["empirical"]
    assert set(RECORD["factor_references"]) == set(scores) == set(registered)
    for name, record in RECORD["factor_references"].items():
        assert {factor: row["score"] for factor, row in record["factors"].items()} == scores[name]
        classes = {kind: sorted(recorder.canonical_factor(factor) for factor, row in record["factors"].items() if row["class"] == kind)
                   for kind in ("active", "uncertain")}
        assert classes == {"active": registered[name]["active"], "uncertain": registered[name]["indeterminate"]}


def test_response_totals_follow_from_the_rows() -> None:
    responses = RECORD["responses"]
    rows = responses["rows"]
    assert responses["responses_missing_each_factor"] == {name: sum(name in row["design_factors_missing"] for row in rows) for name in SIX}
    assert responses["responses_with_a_selected_range_that_excludes_a_target"] == sum(
        bool(row["targets_outside_a_selected_range"]) for row in rows)
    register = responses["sources"][0]
    assert register["availability"] == "tracked" and recorder.sha256(ROOT / register["path"]) == register["sha256"]


def test_every_design_factor_name_is_counted() -> None:
    """A name the registered scorer misses must not make a response look as if it lacked the factor."""
    answer = recorder.positive_control()
    for factor in answer["factors"]:
        factor["name"] = {"Methanol": "CH\u2083OH", "Total_Phosphate": "H2PO4\u2212 + HPO4^2\u2212"}.get(factor["name"], factor["name"])
    assert len({recorder.canonical_factor(factor["name"]) for factor in answer["factors"]} & recorder.DESIGN.keys()) == 4
    assert recorder.explain(answer)["design_factors_missing"] == []


def test_other_forms_are_names_the_scorer_takes_for_another_factor() -> None:
    for name, forms in recorder.OTHER_FORMS.items():
        assert all(recorder.canonical_factor(form) != recorder.canonical_factor(name) for form in forms)
        assert recorder.canonical_factor(recorder.recognised({"factors": [{"name": forms[0]}]})["factors"][0]["name"]) == recorder.canonical_factor(name)


def test_low_agreement_comes_from_names_and_decisions_depend_only_on_calcium() -> None:
    names = RECORD["responses"]["factor_names"]
    for group in names["summary"].values():
        for arm in ("L0", "L1", "L2", "L3"):
            assert group[arm]["with_names_recognised"]["agreement_between_runs"] > names["agreement_threshold"]
        for row in group["decisions"].values():
            assert not any(row["with_names_recognised"][key] or row["registered"][key] for key in ("C2", "C3", "program_C2"))
            assert not row["with_calcium_kept_apart"]["program_C2"]
    apart = [row["with_calcium_kept_apart"]["C2"] for row in names["summary"]["secondary"]["decisions"].values()]
    assert sorted(apart) == [False, True, True, True]


def test_withheld_data_checks_match_the_registration() -> None:
    surfaces = json.loads((ROOT / recorder.SURFACES).read_text(encoding="utf-8"))["endpoints"]
    for name, surface in surfaces.items():
        check = RECORD["factor_references"][name]["check_on_withheld_conditions"]
        assert check == {"leave_one_condition_out_q2": surface["loocv_q2"], "conditions": surface["n"]}


@pytest.mark.skipif(not (DATA_ROOT / recorder.SEALED).is_file(), reason="the stored responses are not in the repository")
def test_record_recomputes_from_the_stored_responses() -> None:
    assert recorder.record(DATA_ROOT) == RECORD

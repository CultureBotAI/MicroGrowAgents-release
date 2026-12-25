"""A gap acknowledges only the kinds of integrity error it names (#2250).

Before #2250 an open gap excused every integrity error on the activities and entities it
named, whatever the gap was about. In a checkout with no data files, 25 of 44
UNFROZEN_BOUNDARY_OUTPUT errors were excused that way by gaps about instrument detail,
model invocation detail and the like. A gap now states the error codes it acknowledges
in ``acknowledges``; a gap that states none acknowledges none.

Synthetic manifests only, so this runs without data/ and in the pull-request tier.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
import yaml

from microgrowagents.provenance import manifest as manifest_module
from microgrowagents.provenance.manifest import (
    INTEGRITY_ERROR_CODES,
    check_manifest_integrity,
    unacknowledged_errors,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = REPO_ROOT / "src" / "microgrowagents" / "schema" / "provenance_manifest.yaml"
UNFROZEN = "UNFROZEN_BOUNDARY_OUTPUT"


def _manifest_with_an_unfrozen_output(gap: dict | None) -> dict:
    """One boundary activity whose output is not frozen: exactly one UNFROZEN error."""
    manifest = {
        "manifest_id": "test:manifest",
        "schema_version": "1.0.0",
        "round_id": "TEST",
        "campaign": {"campaign_id": "test:campaign", "title": "test"},
        "entities": [{"entity_id": "ent:model", "generated_by": "act:external_model"}],
        "activities": [
            {
                "activity_id": "act:external_model",
                "activity_type": "MODELING",
                "determinism": "NONDETERMINISTIC_COMPUTATIONAL",
                "used": [],
                "generated": ["ent:model"],
                "nondeterminism": {"kind": "UNSEEDED_STOCHASTIC", "verification_strategy": "x"},
            }
        ],
    }
    if gap is not None:
        manifest["gaps"] = [
            {
                "gap_id": "gap:fixture",
                "gap_type": "UNAVAILABLE_ARTIFACT",
                "severity": "BLOCKING",
                "description": "fixture",
                "remediation": "fixture",
                "status": "OPEN",
                **gap,
            }
        ]
    return manifest


def _unfrozen_errors(manifest: dict) -> list:
    return [issue for issue in check_manifest_integrity(manifest) if issue.code == UNFROZEN]


def test_the_fixture_raises_exactly_one_unfrozen_error():
    errors = _unfrozen_errors(_manifest_with_an_unfrozen_output(None))
    assert len(errors) == 1 and not errors[0].acknowledged


@pytest.mark.parametrize(
    "named",
    [
        {"affected_activities": ["act:external_model"]},
        {"affected_entities": ["ent:model"]},
    ],
    ids=["names-the-activity", "names-the-output"],
)
def test_a_gap_that_states_no_code_acknowledges_nothing(named):
    manifest = _manifest_with_an_unfrozen_output(named)
    assert not _unfrozen_errors(manifest)[0].acknowledged
    assert [issue.code for issue in unacknowledged_errors(manifest)] == [UNFROZEN]


@pytest.mark.parametrize(
    "named",
    [
        {"affected_activities": ["act:external_model"]},
        {"affected_entities": ["ent:model"]},
    ],
    ids=["names-the-activity", "names-the-output"],
)
def test_a_gap_acknowledges_the_code_it_states(named):
    manifest = _manifest_with_an_unfrozen_output({**named, "acknowledges": [UNFROZEN]})
    assert _unfrozen_errors(manifest)[0].acknowledged
    assert unacknowledged_errors(manifest) == []


def test_a_gap_does_not_acknowledge_a_code_it_does_not_state():
    manifest = _manifest_with_an_unfrozen_output(
        {"affected_activities": ["act:external_model"], "acknowledges": ["MISSING_SEED"]}
    )
    assert not _unfrozen_errors(manifest)[0].acknowledged


def test_a_gap_that_names_another_subject_acknowledges_nothing_here():
    manifest = _manifest_with_an_unfrozen_output(
        {"affected_activities": ["act:something_else"], "acknowledges": [UNFROZEN]}
    )
    assert not _unfrozen_errors(manifest)[0].acknowledged


def test_a_closed_gap_acknowledges_nothing():
    manifest = _manifest_with_an_unfrozen_output(
        {"affected_activities": ["act:external_model"], "acknowledges": [UNFROZEN], "status": "CLOSED"}
    )
    assert not _unfrozen_errors(manifest)[0].acknowledged


def test_two_gaps_do_not_pool_a_subject_from_one_with_a_code_from_the_other():
    """The code and the subject must come from the same gap."""
    manifest = _manifest_with_an_unfrozen_output({"affected_activities": ["act:external_model"]})
    manifest["gaps"].append(
        {
            "gap_id": "gap:other",
            "gap_type": "UNAVAILABLE_ARTIFACT",
            "severity": "MINOR",
            "description": "fixture",
            "remediation": "fixture",
            "status": "OPEN",
            "affected_activities": ["act:something_else"],
            "acknowledges": [UNFROZEN],
        }
    )
    assert not _unfrozen_errors(manifest)[0].acknowledged


def _error_codes_in_source() -> set[str]:
    """Every code passed to the integrity check's `error(...)` helper, read from source."""
    tree = ast.parse(Path(manifest_module.__file__).read_text(encoding="utf-8"))
    codes: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "error"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            codes.add(node.args[0].value)
    return codes


def test_the_declared_error_codes_are_the_ones_the_check_raises():
    assert _error_codes_in_source() == set(INTEGRITY_ERROR_CODES)


def test_the_schema_enum_is_the_set_of_error_codes():
    """A gap can state exactly the codes the check raises as errors; the two cannot drift."""
    schema = yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))
    slot = schema["classes"]["ProvenanceGap"]["attributes"]["acknowledges"]
    assert slot["multivalued"] is True and slot["range"] == "IntegrityErrorCodeEnum"
    assert not slot.get("required")
    enum = schema["enums"]["IntegrityErrorCodeEnum"]["permissible_values"]
    assert set(enum) == set(INTEGRITY_ERROR_CODES)

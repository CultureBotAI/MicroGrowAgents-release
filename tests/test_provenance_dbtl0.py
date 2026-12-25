"""DBTL0 — the MP_plus design that produced ctrl_media, formalized as a round (#518).

ctrl_media is not a naive baseline: it is the standard point of MP_plus, an
agent-driven medium design that precedes DBTL1. This round records that Design
step so the campaign provenance begins where the design actually did, and so the
~70%-over-published-MP growth gain has a round to attribute it to. These tests
assert the round exists, its single Design activity freezes its output, and it is
wired as DBTL1's predecessor — the shape #518 asked for.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_provenance_manifest as builder  # noqa: E402

#: The recipe's frozen source lives under gitignored data/ (local-only policy),
#: so the sha256 can only be hashed where that file is present — not on a fresh
#: CI checkout. Structural assertions run everywhere; the checksum one skips.
_NEEDS_LOCAL_ARTIFACTS = pytest.mark.skipif(
    not (REPO_ROOT / "data" / "designs" / "MP_plus" / "VERSION_HISTORY.md").exists(),
    reason="requires the local MP_plus design file to hash (data/ is local-only, #87)",
)


@pytest.fixture(scope="module")
def built() -> dict:
    return dict(builder.build_all())


@pytest.fixture(scope="module")
def round0(built) -> dict:
    return built["round0_manifest.yaml"]


def test_round0_is_a_design_only_round(round0):
    assert round0["round_id"] == "DBTL0"
    assert round0["round"]["round_number"] == 0
    assert round0["round"]["phases_covered"] == ["DESIGN"]
    assert round0["round"]["design_version"] == "MP_plus"


def test_the_design_activity_produces_ctrl_media_and_freezes_it(round0):
    acts = {a["activity_id"]: a for a in round0["activities"]}
    assert "act:r0_mp_plus_design" in acts
    design = acts["act:r0_mp_plus_design"]
    assert design["activity_type"] == "DESIGN_GENERATION"
    assert design["dbtl_phase"] == "DESIGN"
    # Generative → boundary class, and its outputs must be frozen (schema rule).
    assert design["determinism"] == "NONDETERMINISTIC_GENERATIVE"
    assert "ent:ctrl_media_recipe" in design["generated"]
    assert "ent:ctrl_media_recipe" in design["nondeterminism"]["frozen_outputs"]


def test_ctrl_media_recipe_is_a_frozen_design_entity(round0):
    ents = {e["entity_id"]: e for e in round0["entities"]}
    recipe = ents["ent:ctrl_media_recipe"]
    assert recipe["entity_role"] == "DESIGN"
    assert recipe["frozen"] is True
    assert recipe["generated_by"] == "act:r0_mp_plus_design"
    # It derives FROM published MP — the medium DBTL0 enriched.
    assert recipe["derived_from"] == ["ent:published_mp_reference"]


@_NEEDS_LOCAL_ARTIFACTS
def test_ctrl_media_recipe_is_pinned_under_a_checksum(round0):
    """The freeze contract: a boundary output must carry a sha256 so downstream
    stays replayable. Only checkable where the local source file exists."""
    ents = {e["entity_id"]: e for e in round0["entities"]}
    assert ents["ent:ctrl_media_recipe"].get("sha256"), (
        "the designed recipe must be pinned under a checksum"
    )


def test_dbtl0_has_no_replayable_activities_by_construction(round0):
    """A Design-only round: nothing data-driven, so an empty deterministic
    closure is correct, not a coverage failure."""
    summary = round0["reproducibility"]
    assert summary["closure_coverage_fraction"] == 0.0
    assert len(summary["boundary_activities"]) == 1


def test_dbtl0_precedes_dbtl1(built):
    round0, round1 = built["round0_manifest.yaml"], built["round1_manifest.yaml"]
    preds = round1.get("derived_from_manifests") or []
    dbtl0_ref = [p for p in preds if p["round_id"] == "DBTL0"]
    assert dbtl0_ref, "DBTL1 must name DBTL0 as a preceding round"
    assert dbtl0_ref[0]["relationship"] == "PRECEDING_ROUND"
    # The pin must be the ACTUAL round-0 hash, or the linkage is unverifiable.
    assert dbtl0_ref[0]["sha256"] == builder.canonical_manifest_sha256(round0)


def test_campaign_index_lists_dbtl0_first(built):
    index = built["campaign_index.yaml"]
    ids = [r["round_id"] for r in index["round_manifests"]]
    assert ids == ["DBTL0", "DBTL1", "DBTL2"]


def test_the_unrepresented_gap_is_now_closed(round0):
    gaps = {g["gap_id"]: g for g in round0["gaps"]}
    gap = gaps["gap:dbtl0_design_step_unrepresented"]
    assert gap["status"] == "CLOSED"
    # A CLOSED gap must say how it was resolved (audit_closed_gaps enforces this too).
    assert "DBTL0" in gap["description"]

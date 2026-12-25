"""ent:r1_v15_ranges claimed the wrong v14 ancestor (#585).

Investigating #585 (act:r1_v14_recommendation's verified replay consumes the same
all-zero Sobol table #176 already documented) found the degenerate automated output was
never actually executed: repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md §2.8 and
outputs/recommendations/proposed_ranges_v14.yaml (plate_design_status: NOT YET GENERATED)
independently establish that a separate, hand-derived design — informed by real v10
results and literature (Lumpe et al. 2020), not the degenerate Sobol table — is what v15
actually revises (proposed_ranges_v15.yaml: "supersedes: v14", "Evidence-grounded revision
of v14 addressing Codex adversarial review findings... traceable to v10 experimental data
(non-asezuran replicate statistics)"; its own sobol_ST: 0.326 for phosphate matches the
NON-degenerate growth table, not the 0.0 asezuran one).

But ent:r1_v15_ranges.derived_from named ent:r1_v14_recommendations — the automated,
never-executed output — because the hand-derived file was never registered as its own
entity at all. This module pins the fix: the hand-derived file gets its own entity/activity
and act:r1_v15_plan's real input.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_provenance_manifest as builder  # noqa: E402


@pytest.fixture(scope="module")
def round1() -> dict:
    return builder.build_round1(builder.build_round0())


def _by_id(items, key):
    return {i[key]: i for i in items}


def test_v14_proposed_ranges_is_registered(round1):
    ents = _by_id(round1["entities"], "entity_id")
    assert "ent:r1_v14_proposed_ranges" in ents
    e = ents["ent:r1_v14_proposed_ranges"]
    assert e["path"] == "outputs/recommendations/proposed_ranges_v14.yaml"
    assert e["generated_by"] == "act:r1_v14_proposed_ranges"


def test_v14_proposed_ranges_activity_is_human_judgement_and_supersedes_the_automated_run(round1):
    acts = _by_id(round1["activities"], "activity_id")
    assert "act:r1_v14_proposed_ranges" in acts
    a = acts["act:r1_v14_proposed_ranges"]
    assert a["determinism"] == "HUMAN_JUDGEMENT"
    assert "ent:r1_v14_proposed_ranges" in a["generated"]
    assert a["supersedes"] == "act:r1_v14_recommendation"


def test_v15_ranges_derives_from_the_hand_derived_file_not_the_automated_one(round1):
    ents = _by_id(round1["entities"], "entity_id")
    e = ents["ent:r1_v15_ranges"]
    assert "ent:r1_v14_proposed_ranges" in e["derived_from"]
    assert "ent:r1_v14_recommendations" not in e["derived_from"], (
        "ent:r1_v14_recommendations is the degenerate, never-executed automated output "
        "(repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md #2.8); v15 revises the hand-derived "
        "proposed_ranges_v14.yaml instead, per that file's own 'supersedes: v14' metadata"
    )


def test_v15_plan_activity_uses_the_hand_derived_file(round1):
    acts = _by_id(round1["activities"], "activity_id")
    a = acts["act:r1_v15_plan"]
    assert "ent:r1_v14_proposed_ranges" in a["used"]
    assert "ent:r1_v14_recommendations" not in a["used"]


def test_expand_ranges_claim_is_evidenced_by_the_file_that_actually_expands_ranges(round1):
    """claim:r1_expand_ranges said 'expand ranges upward', citing ent:r1_v14_table as
    evidence — but that automated file's own adjustment_type is CONTRACT (narrow) for
    all six factors, with boundary_effect: NONE throughout (verified directly against
    the real outputs/recommendations/recommendations_v14.yaml). The genuine upward
    expansions this claim describes (e.g. phosphate 50->75 mM, "v10 boundary effect")
    are in proposed_ranges_v15.yaml's own change_from_v14 list instead.
    """
    claims = _by_id(round1["claims"], "claim_id")
    c = claims["claim:r1_expand_ranges"]
    assert c["evidence"][0]["entity_ref"] != "ent:r1_v14_table", (
        "ent:r1_v14_table's adjustment_type is CONTRACT for all six factors, the "
        "opposite of 'expand ranges upward'"
    )
    assert c["evidence"][0]["entity_ref"] == "ent:r1_v15_ranges"
    assert c["asserted_by"] == "act:r1_v15_plan"

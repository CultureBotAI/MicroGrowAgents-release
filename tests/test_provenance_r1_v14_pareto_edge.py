"""act:r1_v14_recommendation asserted a Pareto input its own record contradicts (#577).

An external audit found the round-1 v14 recommendation's provenance edges named
ent:r1_pareto_frontier as an input, when the script's own contemporaneous record
(v14_generation_provenance.json's data_sources) names exactly one directory — holding no
Pareto artifact at all. Investigating further found the same unevidenced edge on
act:r1_interpretation (its report never mentions "pareto" anywhere), and that
ent:r1_v14_provenance was misattributed to act:r1_interpretation when it is actually
written by the mechanical recommend_v14_design.py script. This module pins all four fixes,
plus the determinism reclassification the audit's own verification (bytewise-reproducible
from one input, no LLM call) supports.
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


def test_v14_recommendations_entity_does_not_claim_pareto_input(round1):
    ents = _by_id(round1["entities"], "entity_id")
    assert "ent:r1_pareto_frontier" not in ents["ent:r1_v14_recommendations"]["derived_from"]


def test_v14_provenance_is_generated_by_the_script_not_the_interpretation(round1):
    ents = _by_id(round1["entities"], "entity_id")
    e = ents["ent:r1_v14_provenance"]
    # v14_generation_provenance.json is written by recommend_v14_design.py's own
    # generate_provenance_json() — a plain json.dump, no LLM call — not by the separate,
    # LLM-authored act:r1_interpretation (ent:r1_interpretation_original_report).
    assert e["generated_by"] == "act:r1_v14_recommendation"
    assert "ent:r1_pareto_frontier" not in e["derived_from"]


def test_interpretation_report_does_not_claim_pareto_input(round1):
    ents = _by_id(round1["entities"], "entity_id")
    e = ents["ent:r1_interpretation_report"]
    assert "ent:r1_pareto_frontier" not in e["derived_from"]


def test_interpretation_activity_does_not_claim_pareto_input(round1):
    acts = _by_id(round1["activities"], "activity_id")
    a = acts["act:r1_interpretation"]
    assert "ent:r1_pareto_frontier" not in a["used"]
    # ent:r1_v14_provenance moved to act:r1_v14_recommendation's generated=; an activity
    # cannot claim to generate an entity it does not actually write.
    assert "ent:r1_v14_provenance" not in a["generated"]
    if "nondeterminism" in a:
        assert "ent:r1_v14_provenance" not in a["nondeterminism"].get("frozen_outputs", [])


def test_v14_recommendation_is_a_deterministic_code_path_whose_inputs_were_superseded(round1):
    """History, because two reclassifications pull in opposite directions and both were right.

    #577 (2026-08-19) moved this activity FROM NONDETERMINISTIC_GENERATIVE/LLM_GENERATION
    TO DETERMINISTIC: the "agentic judgement" premise was refuted by a bytewise replay
    with no LLM call. That finding stands -- the script is a fixed threshold formula.

    #754 (2026-09-10) moved it back to a boundary class, for a different reason: on
    2026-08-27, #638 regenerated the entire input directory after the replay had been
    verified, and the February inputs no longer exist. A deterministic code path cannot
    be repeated against inputs that are gone, and a ReplaySpec that can never pass is
    not a record but a promise. The schema's INPUT_SUPERSEDED kind is exactly this case.
    """
    acts = _by_id(round1["activities"], "activity_id")
    a = acts["act:r1_v14_recommendation"]
    assert a["determinism"] == "NONDETERMINISTIC_COMPUTATIONAL"
    assert not a.get("replay"), "inputs superseded: a replay against them is impossible"
    nd = a["nondeterminism"]
    assert nd["kind"] == "INPUT_SUPERSEDED"
    # NOT LLM_GENERATION: #577's refutation of the agentic premise is preserved, not undone.
    assert "LLM" not in nd["kind"]
    assert "ent:r1_pareto_frontier" not in a["used"]
    # CORRECTED 2026-08-20 (#588): was {"ent:r1_sobol", "ent:r1_bo_suggestions"} -- the
    # GROWTH directory's optimization outputs, not the asezuran ones the script reads.
    assert set(a["used"]) == {"ent:r1_nd_sobol", "ent:r1_nd_bo_suggestions"}
    # ent:r1_v14_provenance is this activity's OWN output, not an input -- and now frozen
    # with the other two, since nothing can regenerate them.
    assert "ent:r1_v14_provenance" in a["generated"]
    assert set(nd["frozen_outputs"]) == set(a["generated"])

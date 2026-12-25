"""Regression coverage for the primary-estimator mismatch in issue #591."""

from __future__ import annotations

import pytest

from microgrowagents.provenance import builder


@pytest.fixture(scope="module")
def round2() -> dict:
    """Build the round-2 manifest through its public builder boundary."""
    return builder.build_round2(builder.build_round1(builder.build_round0()))


def _claim(round2: dict) -> dict:
    claims = {claim["claim_id"]: claim for claim in round2["claims"]}
    return claims["claim:r2_nd_no_condition_beats_control"]


def test_headline_evidence_uses_the_declared_primary_estimator(round2: dict) -> None:
    """Headline evidence must agree with the claim's primary model designation."""
    evidence = _claim(round2)["evidence"][0]
    assert evidence["statistic_name"] == "benjamini_hochberg_q_plate_local"
    assert evidence["statistic_value"] == pytest.approx(0.7370, abs=1e-4)


def test_headline_evidence_preserves_estimator_sensitivity(round2: dict) -> None:
    """The corrected evidence keeps both estimators visibly distinguished."""
    description = _claim(round2)["evidence"][0]["description"]
    for condition_id in ("MPOB_008", "MPOB_058", "MPOB_019"):
        assert condition_id in description
    assert "0.7370" in description
    assert "0.7591" in description


def test_claim_summary_matches_its_headline_evidence(round2: dict) -> None:
    """The human-readable claim summary must cite the primary evidence value."""
    claim_text = _claim(round2)["claim_text"]
    assert "0.7370" in claim_text or "0.74" in claim_text

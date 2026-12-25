"""Scoring must not reward leakage, unknown units, or a different ammonium salt (#728)."""

from __future__ import annotations

import pytest

from microgrowagents.analysis.agentic_evaluation import (
    canonical_factor,
    empirical_score,
    dominates,
    molar_range,
    validate_proposal,
    winner_admissibility,
    pairwise_stability,
)


def factor(name, low=1, high=100, unit="mM"):
    return {
        "name": name,
        "min": low,
        "max": high,
        "unit": unit,
        "objective_rationale": "test fixture",
    }


def test_untested_compounds_are_reported_without_false_positives():
    result = empirical_score(
        ["Methanol", "ammonium chloride", "unmeasured"],
        {"methanol": 0.3, "(NH4)2SO4": 0.2, "PQQ": 0.01, "CoCl2": 0.12},
    )
    assert result["precision"] == 1
    assert result["recall"] == 0.5
    assert result["unscorable"] == ["NH4Cl", "unmeasured"]
    assert result["false_positives"] == []
    assert canonical_factor("(NH₄)₂SO₄") != canonical_factor("NH4Cl")


def test_indeterminate_band_and_boundary_values():
    result = empirical_score(["A", "B", "C"], {"A": 0.15, "B": 0.10, "C": 0.099})
    assert result["true_positives"] == ["a"]
    assert result["false_positives"] == ["c"]
    assert result["indeterminate"] == ["b"]


def test_unknown_molar_mass_and_aggregate_phosphate_mass_are_unscorable():
    assert molar_range(factor("Total_Phosphate", unit="g/L"), {}) is None
    assert molar_range(factor("unmeasured", unit="g/L"), {}) is None
    assert molar_range(factor("PQQ", 50, 5000, "nM"), {}) == pytest.approx((0.00005, 0.005))
    assert molar_range(factor("NH4Cl", 0.05349, 0.5349, "g/L"), {"nh4cl": 53.49}) == pytest.approx(
        (1, 10)
    )


def test_unvaried_factors_stay_at_base_not_anywhere_in_design_envelope():
    winners = {"w": {"Methanol": 125, "PQQ": 0.001}}
    base = {"Methanol": 150, "PQQ": 0.001}
    assert winner_admissibility([], winners, base, {})["fraction"] == 0
    assert winner_admissibility([factor("Methanol", 1, 500)], winners, base, {})["fraction"] == 1
    assert (
        winner_admissibility([factor("Methanol", 1, 500, "unmapped")], winners, base, {})[
            "fraction"
        ]
        is None
    )
    assert (
        winner_admissibility([factor("PQQ", 1, 50, "nM")], {"w": {"PQQ": 0.00005}}, {}, {})[
            "fraction"
        ]
        == 1
    )


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1, True])
def test_invalid_numeric_ranges_are_rejected(bad):
    with pytest.raises(ValueError):
        validate_proposal(
            {
                "factors": [factor("Methanol", bad)],
                "excluded": [],
                "objectives_addressed": ["biomass", "nd_depletion"],
                "notes": "",
            }
        )


def test_alias_duplicates_are_not_two_design_factors():
    with pytest.raises(ValueError, match="duplicate"):
        validate_proposal(
            {
                "factors": [factor("NH4Cl"), factor("ammonium chloride")],
                "excluded": [],
                "objectives_addressed": ["biomass", "nd_depletion"],
                "notes": "",
            }
        )


def test_dominance_requires_no_regression_and_strict_lower_quartile_gain():
    reference = [{"f1": 0.5, "exclusion": 1, "admissibility": 0.2}]
    better = [{"f1": x, "exclusion": 1, "admissibility": 0.2} for x in [0.5, 0.6, 0.6, 0.7, 0.9]]
    assert dominates(better, reference)
    assert not dominates(reference, better)
    assert not dominates([{**row, "exclusion": 0.5} for row in better], reference)
    assert not dominates([{**row, "admissibility": None} for row in better], reference)
    assert pairwise_stability([["NH4Cl"], ["ammonium chloride"], ["(NH4)2SO4"]]) == pytest.approx(
        1 / 3
    )

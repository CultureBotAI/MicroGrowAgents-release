"""Decision extraction must not put the historical answer into the run prompt (#727)."""

from __future__ import annotations

import pytest

from microgrowagents.analysis.agentic_evaluation import extract_historical_decisions


def test_ranges_and_anchor_total_are_derived_from_emitted_choices():
    response = {
        "decisions": {
            "factor_choices": [
                {"name": "PQQ", "selection": "varied", "min": 80, "max": 5000, "unit": "nM"},
                {"name": "CoCl2", "selection": "fixed", "min": 75, "max": 75, "unit": "uM"},
            ],
            "parameters": [],
            "anchor_allocations": [
                {"condition": "a", "replicates": 4},
                {"condition": "b", "replicates": 3},
            ],
        }
    }
    result = extract_historical_decisions(response, {})
    assert result["pqq_range_mM"] == pytest.approx([0.00008, 0.005], rel=1e-12)
    assert result["fixed_cobalt_mM"] == 0.075
    assert result["anchor_total"] == 7
    assert result["varied_factors"] == ["PQQ"]
    assert "methanol_range_mM" not in result


def test_parameter_projection_does_not_invent_missing_decisions():
    response = {
        "decisions": {
            "factor_choices": [],
            "parameters": [
                {"name": "correlation threshold", "value_json": "0.25"},
                {"name": "quintile_binning", "value_json": "5"},
            ],
            "anchor_allocations": [],
        }
    }
    result = extract_historical_decisions(response, {})
    assert result["correlation_threshold"] == 0.25 and result["quantile_bins"] == 5
    assert "objective_weights" not in result

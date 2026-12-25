"""Test growth_analysis utility functions."""

from microgrowagents.utils.growth_analysis import (
    calculate_cub_fba_ratio,
    categorize_limitation,
    identify_bottlenecks,
    suggest_media_optimization,
    compare_growth_conditions,
    estimate_yield_improvement,
)


def test_calculate_cub_fba_ratio():
    """Test CUB/FBA ratio calculation."""
    assert calculate_cub_fba_ratio(0.5, 0.4) == 0.8
    assert calculate_cub_fba_ratio(0.5, 0.5) == 1.0
    assert calculate_cub_fba_ratio(0.5, 0.0) == 0.0


def test_calculate_cub_fba_ratio_zero_cub():
    """Test ratio calculation with zero CUB rate."""
    ratio = calculate_cub_fba_ratio(0.0, 0.4)
    assert ratio == 0.0


def test_categorize_limitation():
    """Test limitation categorization."""
    assert categorize_limitation(0.9) == "optimal"
    assert categorize_limitation(0.6) == "moderate"
    assert categorize_limitation(0.3) == "strong"
    assert categorize_limitation(0.1) == "severe"


def test_identify_bottlenecks_optimal():
    """Test bottleneck identification for optimal growth."""
    result = identify_bottlenecks(0.9, "optimal")
    assert result["category"] == "optimal"
    assert "No major bottlenecks" in result["primary_bottlenecks"][0]


def test_identify_bottlenecks_severe():
    """Test bottleneck identification for severe limitations."""
    result = identify_bottlenecks(0.1, "severe")
    assert result["category"] == "severe"
    assert len(result["primary_bottlenecks"]) > 0
    assert len(result["recommendations"]) > 0


def test_suggest_media_optimization():
    """Test media optimization suggestions."""
    bottlenecks = {"category": "optimal"}
    suggestions = suggest_media_optimization(bottlenecks)
    assert len(suggestions) > 0
    assert "optimal" in suggestions[0].lower()


def test_compare_growth_conditions():
    """Test comparison across multiple conditions."""
    conditions = [
        {"media": "MP", "cub_fba_ratio": 0.8, "fba_rate": 0.4},
        {"media": "LB", "cub_fba_ratio": 0.6, "fba_rate": 0.3},
    ]
    result = compare_growth_conditions(conditions)
    assert result["best_medium"] == "MP"
    assert result["best_ratio"] == 0.8


def test_estimate_yield_improvement():
    """Test yield improvement estimation."""
    improvement, interpretation = estimate_yield_improvement(0.4, 0.8)
    assert improvement == 2.0
    assert "2" in interpretation

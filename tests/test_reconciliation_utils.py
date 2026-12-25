"""
Tests for reconciliation_utils.

Test utility functions for ReconcileAgent.
"""

import numpy as np
import pandas as pd
import pytest

from microgrowagents.utils.reconciliation_utils import (
    calculate_agreement_score,
    calculate_confidence_score,
    classify_discrepancy,
    classify_growth,
    convert_fba_to_od,
    generate_rationale,
    load_experimental_data,
)


def test_calculate_agreement_score_perfect_match():
    """Test agreement calculation with perfect match."""
    predicted = [True, True, False, False]
    observed = [True, True, False, False]

    scores = calculate_agreement_score(predicted, observed)

    assert scores["agreement_rate"] == 1.0
    assert scores["precision"] == 1.0
    assert scores["recall"] == 1.0
    assert scores["f1_score"] == 1.0
    assert scores["true_positives"] == 2
    assert scores["true_negatives"] == 2
    assert scores["false_positives"] == 0
    assert scores["false_negatives"] == 0


def test_calculate_agreement_score_partial_match():
    """Test agreement calculation with partial match."""
    predicted = [True, True, False, False]
    observed = [True, False, False, True]

    scores = calculate_agreement_score(predicted, observed)

    assert scores["agreement_rate"] == 0.5
    assert scores["true_positives"] == 1
    assert scores["true_negatives"] == 1
    assert scores["false_positives"] == 1
    assert scores["false_negatives"] == 1


def test_calculate_agreement_score_numpy_arrays():
    """Test agreement calculation with numpy arrays."""
    predicted = np.array([True, True, False, False])
    observed = np.array([True, True, False, False])

    scores = calculate_agreement_score(predicted, observed)

    assert scores["agreement_rate"] == 1.0


def test_calculate_agreement_score_length_mismatch():
    """Test agreement calculation raises error on length mismatch."""
    predicted = [True, True, False]
    observed = [True, False]

    with pytest.raises(ValueError, match="Length mismatch"):
        calculate_agreement_score(predicted, observed)


def test_classify_discrepancy_predicted_growth_no_observed():
    """Test discrepancy classification: false positive."""
    disc_type, severity = classify_discrepancy(True, False)

    assert disc_type == "predicted_growth_observed_no_growth"
    assert severity == "high"


def test_classify_discrepancy_predicted_no_growth_observed():
    """Test discrepancy classification: false negative."""
    disc_type, severity = classify_discrepancy(False, True)

    assert disc_type == "predicted_no_growth_observed_growth"
    assert severity == "high"


def test_classify_discrepancy_quantitative_mismatch():
    """Test discrepancy classification: quantitative mismatch."""
    disc_type, severity = classify_discrepancy(
        True, True, predicted_value=0.35, observed_value=0.95
    )

    assert disc_type == "quantitative_mismatch"
    assert severity == "medium"


def test_classify_discrepancy_agreement():
    """Test discrepancy classification: agreement."""
    disc_type, severity = classify_discrepancy(True, True)

    assert disc_type == "agreement"
    assert severity == "low"


def test_classify_discrepancy_agreement_no_growth():
    """Test discrepancy classification: both no growth."""
    disc_type, severity = classify_discrepancy(False, False)

    assert disc_type == "agreement"
    assert severity == "low"


def test_generate_rationale_high_ammonia():
    """Test rationale generation for high ammonia concentration."""
    context = {
        "condition_id": "MPOB_015",
        "media_composition": {"NH4": 120},
        "data_source": "FBA",
        "organism": "SAMN31331780"
    }

    rationale, solution = generate_rationale(
        "predicted_growth_observed_no_growth",
        context
    )

    assert "ammonium" in rationale.lower() or "ammonia" in rationale.lower()
    assert "toxicity" in rationale.lower() or "pH" in rationale.lower()
    assert "constraint" in solution.lower() or "measure" in solution.lower()


def test_generate_rationale_high_methanol():
    """Test rationale generation for high methanol concentration."""
    context = {
        "condition_id": "MPOB_020",
        "media_composition": {"Methanol_mM": 150},
        "data_source": "FBA",
    }

    rationale, solution = generate_rationale(
        "predicted_growth_observed_no_growth",
        context
    )

    assert "methanol" in rationale.lower()
    assert "formaldehyde" in rationale.lower()


def test_generate_rationale_unexpected_growth():
    """Test rationale generation for unexpected growth."""
    context = {
        "condition_id": "MPOB_010",
        "media_composition": {},
        "data_source": "GapMind",
    }

    rationale, solution = generate_rationale(
        "predicted_no_growth_observed_growth",
        context
    )

    assert "auxotrophy" in rationale.lower() or "pathway" in rationale.lower()
    assert "alternative" in rationale.lower() or "salvage" in rationale.lower()


def test_generate_rationale_quantitative_mismatch():
    """Test rationale generation for quantitative mismatch."""
    context = {
        "condition_id": "MPOB_005",
        "media_composition": {},
        "data_source": "FBA",
    }

    rationale, solution = generate_rationale(
        "quantitative_mismatch",
        context
    )

    assert "growth rate" in rationale.lower() or "biomass" in rationale.lower()
    assert "refine" in solution.lower() or "adjust" in solution.lower()


def test_convert_fba_to_od_zero():
    """Test FBA to OD conversion with zero growth rate."""
    od = convert_fba_to_od(0.0)
    assert od == 0.0


def test_convert_fba_to_od_normal():
    """Test FBA to OD conversion with normal growth rate."""
    od = convert_fba_to_od(0.35, max_growth_rate=0.5)
    assert od == pytest.approx(0.7, abs=0.01)


def test_convert_fba_to_od_negative():
    """Test FBA to OD conversion with negative growth rate (should clamp to 0)."""
    od = convert_fba_to_od(-0.1)
    assert od == 0.0


def test_convert_fba_to_od_exceeds_max():
    """Test FBA to OD conversion when rate exceeds max (should clamp to 1)."""
    od = convert_fba_to_od(0.8, max_growth_rate=0.5)
    assert od == 1.0


def test_calculate_confidence_score_high():
    """Test confidence score calculation with high agreement."""
    confidence = calculate_confidence_score(
        agreement_rate=0.85,
        cross_validation_scores={"FBA": 0.80, "Genome": 0.75}
    )

    assert 0.8 <= confidence <= 0.9


def test_calculate_confidence_score_no_cross_validation():
    """Test confidence score with no cross-validation."""
    confidence = calculate_confidence_score(
        agreement_rate=0.75,
        cross_validation_scores={}
    )

    assert confidence == 0.75


def test_classify_growth_above_threshold():
    """Test growth classification above threshold."""
    assert classify_growth(0.15) is True
    assert classify_growth(0.5) is True


def test_classify_growth_below_threshold():
    """Test growth classification below threshold."""
    assert classify_growth(0.05) is False
    assert classify_growth(0.08) is False


def test_classify_growth_at_threshold():
    """Test growth classification at exact threshold."""
    assert classify_growth(0.1, threshold=0.1) is False
    assert classify_growth(0.1001, threshold=0.1) is True


def test_load_experimental_data_file_path(tmp_path):
    """Test loading experimental data from direct file path."""
    # Create test data
    test_data = pd.DataFrame({
        "Condition_ID": ["MPOB_001", "MPOB_002"],
        "max_OD600_norm": [0.05, 0.95],
        "Total_Phosphate_mM_first": [40.0, 20.0]
    })

    file_path = tmp_path / "test_replicate_statistics.tsv"
    test_data.to_csv(file_path, sep="\t", index=False)

    # Load data
    df = load_experimental_data(file_path)

    assert len(df) == 2
    assert "Condition_ID" in df.columns
    assert df["Condition_ID"].iloc[0] == "MPOB_001"


def test_load_experimental_data_directory_with_source_id(tmp_path):
    """Test loading experimental data from directory with source_data_id."""
    # Create test data
    test_data = pd.DataFrame({
        "Condition_ID": ["MPOB_001"],
        "max_OD600_norm": [0.5]
    })

    source_id = "v10_maxprooptblock_long__results"
    file_path = tmp_path / f"{source_id}_replicate_statistics.tsv"
    test_data.to_csv(file_path, sep="\t", index=False)

    # Load data
    df = load_experimental_data(tmp_path, source_data_id=source_id)

    assert len(df) == 1
    assert "Condition_ID" in df.columns


def test_load_experimental_data_directory_without_source_id(tmp_path):
    """Test loading experimental data from directory without source_data_id."""
    # Create test data
    test_data = pd.DataFrame({
        "Condition_ID": ["MPOB_001"],
        "max_OD600_norm": [0.5]
    })

    file_path = tmp_path / "any_replicate_statistics.tsv"
    test_data.to_csv(file_path, sep="\t", index=False)

    # Load data
    df = load_experimental_data(tmp_path)

    assert len(df) == 1


def test_load_experimental_data_file_not_found(tmp_path):
    """Test loading experimental data raises error when file not found."""
    with pytest.raises(FileNotFoundError):
        load_experimental_data(tmp_path / "nonexistent.tsv")


def test_load_experimental_data_directory_no_files(tmp_path):
    """Test loading from empty directory raises error."""
    with pytest.raises(FileNotFoundError, match="No replicate_statistics.tsv"):
        load_experimental_data(tmp_path)
